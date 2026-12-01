from datetime import date
from django.contrib.auth.models import User
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from .models import Contratista, ContratoArriendo, Herramienta, Mantenimiento, Prestamo


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Incluye username e is_staff en la respuesta del login JWT."""

    def validate(self, attrs):
        data = super().validate(attrs)
        data['username'] = self.user.username
        data['is_staff'] = self.user.is_staff or self.user.is_superuser
        return data


class RegistroUsuarioSerializer(serializers.ModelSerializer):
    """Serializer para registro de usuarios con hasher seguro PBKDF2 de Django."""

    password = serializers.CharField(write_only=True, min_length=6)
    email = serializers.EmailField(required=True)

    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'password')

    def create(self, validated_data):
        return User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password'],
        )


class ContratistaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Contratista
        fields = '__all__'


class HerramientaSerializer(serializers.ModelSerializer):
    fecha_adquisicion = serializers.DateField(default=date.today)

    class Meta:
        model = Herramienta
        fields = '__all__'


class MantenimientoSerializer(serializers.ModelSerializer):
    fecha_inicio = serializers.DateField(default=date.today)
    herramienta_nombre = serializers.CharField(source='herramienta.nombre', read_only=True)
    herramienta_codigo = serializers.CharField(source='herramienta.codigo_inventario', read_only=True)

    class Meta:
        model = Mantenimiento
        fields = '__all__'


class PrestamoSerializer(serializers.ModelSerializer):
    fecha_entrega = serializers.DateField(default=date.today)
    herramienta_nombre = serializers.CharField(source='herramienta.nombre', read_only=True)
    herramienta_codigo = serializers.CharField(source='herramienta.codigo_inventario', read_only=True)
    contratista_nombre = serializers.CharField(source='contratista.nombre_completo', read_only=True)
    contratista_rut = serializers.CharField(source='contratista.rut', read_only=True)

    class Meta:
        model = Prestamo
        fields = '__all__'

    def validate(self, data):
        if self.instance is None:
            contratista = data.get('contratista')
            herramienta = data.get('herramienta')

            if herramienta and herramienta.estado != 'DISPONIBLE':
                raise serializers.ValidationError(
                    "Error: La herramienta no está disponible para préstamo."
                )

            if contratista:
                prestamos_atrasados = Prestamo.objects.filter(
                    contratista=contratista,
                    fecha_devolucion_real__isnull=True,
                    fecha_devolucion_esperada__lt=date.today(),
                )
                if prestamos_atrasados.exists():
                    contratista.bloqueado_por_morosidad = True
                    contratista.save()
                    raise serializers.ValidationError(
                        "OPERACIÓN DENEGADA: El contratista está bloqueado por morosidad (tiene préstamos atrasados)."
                    )

                if contratista.bloqueado_por_morosidad:
                    raise serializers.ValidationError(
                        "OPERACIÓN DENEGADA: El contratista se encuentra bloqueado en el sistema."
                    )

        return data


class ContratoArriendoSerializer(serializers.ModelSerializer):
    herramienta_nombre = serializers.CharField(source='herramienta.nombre', read_only=True)
    herramienta_codigo = serializers.CharField(source='herramienta.codigo_inventario', read_only=True)
    herramienta_precio_diario = serializers.IntegerField(source='herramienta.precio_diario', read_only=True)
    herramienta_imagen = serializers.ImageField(source='herramienta.imagen', read_only=True)
    usuario_username = serializers.CharField(source='usuario.username', read_only=True)

    class Meta:
        model = ContratoArriendo
        fields = '__all__'
        read_only_fields = ('usuario', 'dias_totales', 'total_pagar', 'fecha_creacion')

    def validate(self, data):
        fecha_inicio = data.get('fecha_inicio', getattr(self.instance, 'fecha_inicio', None))
        fecha_fin = data.get('fecha_fin', getattr(self.instance, 'fecha_fin', None))
        if fecha_inicio and fecha_fin and fecha_fin < fecha_inicio:
            raise serializers.ValidationError(
                "La fecha de término no puede ser anterior a la fecha de inicio."
            )

        if self.instance is None:
            herramienta = data.get('herramienta')
            contratista = data.get('contratista')
            if herramienta and herramienta.estado != 'DISPONIBLE':
                raise serializers.ValidationError(
                    f"La maquinaria '{herramienta.nombre}' no está disponible (estado actual: {herramienta.estado})."
                )
            if contratista and contratista.bloqueado_por_morosidad:
                raise serializers.ValidationError(
                    "OPERACIÓN DENEGADA: El contratista se encuentra bloqueado por morosidad."
                )
        return data
