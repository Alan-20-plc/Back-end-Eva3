from datetime import date
from django.contrib.auth.models import User
from rest_framework import serializers
from .models import Contratista, Herramienta, Mantenimiento, Prestamo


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
        # Las reglas de disponibilidad y morosidad aplican al crear un nuevo préstamo
        if self.instance is None:
            contratista = data.get('contratista')
            herramienta = data.get('herramienta')

            # REGLA 1: Validar si la herramienta está disponible
            if herramienta and herramienta.estado != 'DISPONIBLE':
                raise serializers.ValidationError(
                    "Error: La herramienta no está disponible para préstamo."
                )

            # REGLA 2: Bloqueo Automático por Morosidad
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
