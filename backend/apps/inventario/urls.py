from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    CategoriaViewSet,
    MarcaViewSet,
    ProductoViewSet,
    InventarioViewSet,
    TipoMovimientoViewSet,
    MovimientoViewSet,
    AjusteInventarioView,
)

router = DefaultRouter()
router.register(r"categorias",        CategoriaViewSet,       basename="categorias")
router.register(r"marcas",            MarcaViewSet,           basename="marcas")
router.register(r"productos",         ProductoViewSet,        basename="productos")
router.register(r"inventario",        InventarioViewSet,      basename="inventario")
router.register(r"tipos-movimiento",  TipoMovimientoViewSet,  basename="tipos-movimiento")
router.register(r"movimientos",       MovimientoViewSet,      basename="movimientos")

urlpatterns = [
    path("", include(router.urls)),
    path("ajuste/", AjusteInventarioView.as_view(), name="ajuste-inventario"),
]
