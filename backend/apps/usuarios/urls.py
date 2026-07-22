from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import PermisoViewSet, RolViewSet, UsuarioViewSet

router = DefaultRouter()

router.register(r'permisos', PermisoViewSet, basename='permisos')
router.register(r'roles', RolViewSet, basename='roles')
router.register(r'usuarios', UsuarioViewSet, basename='usuarios')

urlpatterns = [
    path('', include(router.urls)),
]