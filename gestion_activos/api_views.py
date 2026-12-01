from datetime import date
from django.db import transaction
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView
from .models import Contratista, ContratoArriendo, Herramienta, Mantenimiento, Prestamo
from .serializers import (
    ContratistaSerializer,
    ContratoArriendoSerializer,
    CustomTokenObtainPairSerializer,
    HerramientaSerializer,
    MantenimientoSerializer,
    PrestamoSerializer,
    RegistroUsuarioSerializer,
)


def _desbloquear_contratista_si_corresponde(contratista):
    """Desbloquea al contratista si no mantiene préstamos vencidos sin devolver."""
    prestamos_atrasados = Prestamo.objects.filter(
        contratista=contratista,
        fecha_devolucion_real__isnull=True,
        fecha_devolucion_esperada__lt=date.today(),
    )
    if not prestamos_atrasados.exists() and contratista.bloqueado_por_morosidad:
        contratista.bloqueado_por_morosidad = False
        contratista.save()


class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer


class RegistroUsuarioView(APIView):
    """Endpoint público para crear usuarios utilizando el hasher PBKDF2 de Django."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegistroUsuarioSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            return Response(
                {
                    "message": "Usuario registrado exitosamente.",
                    "id": user.id,
                    "username": user.username,
                    "email": user.email,
                },
                status=status.HTTP_201_CREATED,
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ContratistaViewSet(viewsets.ModelViewSet):
    queryset = Contratista.objects.all().order_by('id')
    serializer_class = ContratistaSerializer
    permission_classes = [IsAuthenticated]


class HerramientaViewSet(viewsets.ModelViewSet):
    queryset = Herramienta.objects.all().order_by('id')
    serializer_class = HerramientaSerializer
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]


class MantenimientoViewSet(viewsets.ModelViewSet):
    queryset = Mantenimiento.objects.select_related('herramienta').all().order_by('-fecha_inicio', '-id')
    serializer_class = MantenimientoSerializer
    permission_classes = [IsAuthenticated]


class PrestamoViewSet(viewsets.ModelViewSet):
    queryset = Prestamo.objects.select_related('herramienta', 'contratista').all().order_by('-fecha_entrega', '-id')
    serializer_class = PrestamoSerializer
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        """Al crear un préstamo, la herramienta pasa automáticamente a EN_USO."""
        with transaction.atomic():
            prestamo = serializer.save()
            herramienta = prestamo.herramienta
            herramienta.estado = 'EN_USO'
            herramienta.save()

    def perform_update(self, serializer):
        """Si se registra fecha_devolucion_real vía PUT/PATCH, libera la herramienta."""
        with transaction.atomic():
            prestamo = serializer.save()
            if prestamo.fecha_devolucion_real and prestamo.herramienta.estado == 'EN_USO':
                herramienta = prestamo.herramienta
                herramienta.estado = 'DISPONIBLE'
                herramienta.save()
                _desbloquear_contratista_si_corresponde(prestamo.contratista)

    @action(detail=True, methods=['post'])
    def devolver(self, request, pk=None):
        """Endpoint dedicado para registrar la devolución y firma digital."""
        prestamo = self.get_object()

        if prestamo.fecha_devolucion_real:
            return Response(
                {"error": "Esta herramienta ya fue devuelta."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            prestamo.fecha_devolucion_real = date.today()
            prestamo.firma_digital_devolucion = True
            prestamo.save()

            herramienta = prestamo.herramienta
            herramienta.estado = 'DISPONIBLE'
            herramienta.save()

            _desbloquear_contratista_si_corresponde(prestamo.contratista)

        return Response(
            {"status": "Herramienta devuelta exitosamente. Estado actualizado a DISPONIBLE."},
            status=status.HTTP_200_OK,
        )


class ContratoArriendoViewSet(viewsets.ModelViewSet):
    serializer_class = ContratoArriendoSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = ContratoArriendo.objects.select_related(
            'herramienta', 'usuario', 'contratista'
        ).all().order_by('-fecha_creacion', '-id')
        if self.request.user.is_staff or self.request.user.is_superuser:
            return qs
        return qs.filter(usuario=self.request.user)

    def create(self, request, *args, **kwargs):
        """Soporta creación individual o múltiple (desde el carro de arriendo)."""
        raw_items = request.data.get('items') if isinstance(request.data, dict) and 'items' in request.data else request.data
        is_batch = isinstance(raw_items, list)
        items = raw_items if is_batch else [raw_items]

        if not items:
            return Response({"error": "No se enviaron equipos para arrendar."}, status=status.HTTP_400_BAD_REQUEST)

        created_contracts = []
        with transaction.atomic():
            for item_data in items:
                serializer = self.get_serializer(data=item_data)
                serializer.is_valid(raise_exception=True)
                contrato = serializer.save(usuario=request.user)
                contrato.calcular_totales()
                contrato.save()

                if contrato.estado in ('Activo', 'Pendiente'):
                    herramienta = contrato.herramienta
                    herramienta.estado = 'EN_ARRIENDO'
                    herramienta.save()

                created_contracts.append(contrato)

        output_serializer = self.get_serializer(created_contracts if is_batch else created_contracts[0], many=is_batch)
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)

    def perform_update(self, serializer):
        with transaction.atomic():
            contrato = serializer.save()
            contrato.calcular_totales()
            contrato.save()

            herramienta = contrato.herramienta
            if contrato.estado in ('Finalizado', 'Cancelado'):
                herramienta.estado = 'DISPONIBLE'
                herramienta.save()
            elif contrato.estado in ('Activo', 'Pendiente'):
                herramienta.estado = 'EN_ARRIENDO'
                herramienta.save()

    @action(detail=True, methods=['post'])
    def finalizar(self, request, pk=None):
        """Finaliza el contrato y libera la maquinaria a DISPONIBLE."""
        contrato = self.get_object()
        if contrato.estado == 'Finalizado':
            return Response({"error": "El contrato ya está finalizado."}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            contrato.estado = 'Finalizado'
            contrato.save()
            herramienta = contrato.herramienta
            herramienta.estado = 'DISPONIBLE'
            herramienta.save()

        return Response(self.get_serializer(contrato).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'])
    def cancelar(self, request, pk=None):
        """Cancela el contrato y libera la maquinaria a DISPONIBLE."""
        contrato = self.get_object()
        if contrato.estado in ('Finalizado', 'Cancelado'):
            return Response({"error": "El contrato no puede ser cancelado en su estado actual."}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            contrato.estado = 'Cancelado'
            contrato.save()
            herramienta = contrato.herramienta
            herramienta.estado = 'DISPONIBLE'
            herramienta.save()

        return Response(self.get_serializer(contrato).data, status=status.HTTP_200_OK)
