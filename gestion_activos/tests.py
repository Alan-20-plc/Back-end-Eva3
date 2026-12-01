from datetime import date, timedelta
from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.test import APITestCase
from .models import Herramienta


class ContratoArriendoAPITests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='cliente_test',
            email='cliente@buildcorp.cl',
            password='Password123!',
        )
        self.maquina = Herramienta.objects.create(
            codigo_inventario='MAQ-TEST-01',
            nombre='Retroexcavadora Test',
            marca='CAT',
            estado='DISPONIBLE',
            precio_diario=100000,
            descripcion='Maquinaria de prueba',
        )
        resp = self.client.post(
            '/api/token/',
            {'username': 'cliente_test', 'password': 'Password123!'},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {resp.data['access']}")

    def test_crear_y_finalizar_contrato_desde_carro(self):
        inicio = date.today()
        fin = inicio + timedelta(days=3)
        resp = self.client.post(
            '/api/contratos/',
            {
                'items': [
                    {
                        'herramienta': self.maquina.id,
                        'fecha_inicio': inicio.isoformat(),
                        'fecha_fin': fin.isoformat(),
                        'estado': 'Activo',
                    }
                ]
            },
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(resp.data), 1)
        contrato_id = resp.data[0]['id']
        self.assertEqual(resp.data[0]['dias_totales'], 3)
        self.assertEqual(resp.data[0]['total_pagar'], 300000)

        self.maquina.refresh_from_db()
        self.assertEqual(self.maquina.estado, 'EN_ARRIENDO')

        # Intentar arrendar la misma máquina mientras está EN_ARRIENDO debe fallar
        resp_dup = self.client.post(
            '/api/contratos/',
            {
                'herramienta': self.maquina.id,
                'fecha_inicio': inicio.isoformat(),
                'fecha_fin': fin.isoformat(),
            },
            format='json',
        )
        self.assertEqual(resp_dup.status_code, status.HTTP_400_BAD_REQUEST)

        # Finalizar contrato debe liberar la máquina a DISPONIBLE
        resp_fin = self.client.post(f'/api/contratos/{contrato_id}/finalizar/')
        self.assertEqual(resp_fin.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_fin.data['estado'], 'Finalizado')

        self.maquina.refresh_from_db()
        self.assertEqual(self.maquina.estado, 'DISPONIBLE')
