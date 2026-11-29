from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from . import views
from .api_views import (
    ContratistaViewSet,
    HerramientaViewSet,
    MantenimientoViewSet,
    PrestamoViewSet,
    RegistroUsuarioView,
)

# El DefaultRouter crea automáticamente todas las rutas GET, POST, PUT, PATCH y DELETE
router = DefaultRouter()
router.register(r'contratistas', ContratistaViewSet)
router.register(r'herramientas', HerramientaViewSet)
router.register(r'prestamos', PrestamoViewSet)
router.register(r'mantenimientos', MantenimientoViewSet)

urlpatterns = [
    path('', include(router.urls)),
    # Autenticación JWT y Registro
    path('token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('registro/', RegistroUsuarioView.as_view(), name='api_registro'),
    # Rutas legacy SSR (opcionales, mantenidas por compatibilidad)
    path('inventario/', views.inventario_view, name='inventario'),
    path('personal/', views.personal_view, name='personal'),
    path('mantenimientos-web/', views.mantenimientos_view, name='mantenimientos'),
    path('reportes/', views.reportes_view, name='reportes'),
]
