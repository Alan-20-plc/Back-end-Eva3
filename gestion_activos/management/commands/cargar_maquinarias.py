from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand
from gestion_activos.models import Herramienta


MAQUINARIAS_DEMO = [
    {
        'codigo_inventario': 'MAQ-001',
        'nombre': 'Retroexcavadora CAT 416F2',
        'marca': 'Caterpillar',
        'precio_diario': 145000,
        'descripcion': 'Retroexcavadora cargadora 4x4 ideal para excavación, zanjeo y movimiento de tierra en faenas.',
        'foto': 'maquina_fix_1.jpg',
    },
    {
        'codigo_inventario': 'MAQ-002',
        'nombre': 'Mini Cargador Bobcat S570',
        'marca': 'Bobcat',
        'precio_diario': 98000,
        'descripcion': 'Minicargador compacto de alta maniobrabilidad para espacios reducidos y carga de áridos.',
        'foto': 'maquina_fix_2.jpg',
    },
    {
        'codigo_inventario': 'MAQ-003',
        'nombre': 'Excavadora Hidráulica Komatsu PC200',
        'marca': 'Komatsu',
        'precio_diario': 220000,
        'descripcion': 'Excavadora sobre orugas de 20 toneladas para obras civiles y minería de mediana escala.',
        'foto': 'maquina_fix_3.jpg',
    },
    {
        'codigo_inventario': 'MAQ-004',
        'nombre': 'Rodillo Compactador Vibromax',
        'marca': 'JCB',
        'precio_diario': 115000,
        'descripcion': 'Rodillo vibratorio autopropulsado para compactación de suelos, bases granulares y asfalto.',
        'foto': 'maquina_fix_6.jpg',
    },
    {
        'codigo_inventario': 'MAQ-005',
        'nombre': 'Grúa Horquilla 3.5 Toneladas',
        'marca': 'Toyota',
        'precio_diario': 75000,
        'descripcion': 'Grúa horquilla diésel para carga, descarga y estiba de materiales paletizados en obra.',
        'foto': 'maquina_fix_8.jpg',
    },
]


class Command(BaseCommand):
    help = 'Asocia fotos de media/maquinarias/ y precios diarios a maquinarias de prueba.'

    def handle(self, *args, **options):
        media_dir = Path(settings.MEDIA_ROOT) / 'maquinarias'
        fotos_disponibles = sorted(
            [p.name for p in media_dir.glob('*.jpg')] + [p.name for p in media_dir.glob('*.png')]
        )

        # 1. Crear o actualizar maquinarias demo
        for idx, item in enumerate(MAQUINARIAS_DEMO):
            herramienta, created = Herramienta.objects.get_or_create(
                codigo_inventario=item['codigo_inventario'],
                defaults={
                    'nombre': item['nombre'],
                    'marca': item['marca'],
                    'precio_diario': item['precio_diario'],
                    'descripcion': item['descripcion'],
                    'estado': 'DISPONIBLE',
                },
            )
            if not herramienta.precio_diario:
                herramienta.precio_diario = item['precio_diario']
            if not herramienta.descripcion:
                herramienta.descripcion = item['descripcion']

            foto_rel = f"maquinarias/{item['foto']}"
            if (media_dir / item['foto']).exists() and not herramienta.imagen:
                herramienta.imagen = foto_rel
            herramienta.save()
            accion = 'Creada' if created else 'Actualizada'
            self.stdout.write(self.style.SUCCESS(f"{accion}: {herramienta.codigo_inventario} - {herramienta.nombre}"))

        # 2. Asociar fotos y precios por defecto a cualquier herramienta existente sin foto
        if fotos_disponibles:
            sin_foto = Herramienta.objects.filter(imagen='') | Herramienta.objects.filter(imagen__isnull=True)
            for idx, h in enumerate(sin_foto):
                foto = fotos_disponibles[idx % len(fotos_disponibles)]
                h.imagen = f"maquinarias/{foto}"
                if not h.precio_diario:
                    h.precio_diario = 35000
                if not h.descripcion:
                    h.descripcion = f"Equipo profesional marca {h.marca} listo para faena."
                h.save()
                self.stdout.write(f"Foto asignada a existente: {h.codigo_inventario} -> {foto}")
