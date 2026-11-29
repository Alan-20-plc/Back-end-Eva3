from datetime import date
from django.db import transaction
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Contratista, Herramienta, Mantenimiento, Prestamo
from .serializers import (
    ContratistaSerializer,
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
