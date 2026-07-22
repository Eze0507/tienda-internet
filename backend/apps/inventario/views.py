from django.db.models import F
from django.utils import timezone

from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import (
    IsAuthenticated, IsAdminUser,DjangoModelPermissions
)
from rest_framework.views import APIView

from apps.inventario.models import (
    Categoria, Marca, Producto, Inventario,
    TipoMovimiento, MovimientoInventario,
)
from apps.inventario.services import (
    ConfiguracionFaltanteError,
    crear_producto_con_presentaciones,
    actualizar_sucursales_producto,
    revalorizar_costo_producto,
    registrar_ajuste_inventario,
)
from apps.inventario.serializers import (
    CategoriaSerializer,
    MarcaSerializer,
    ListaProductoSerializer,
    DetalleProductoSerializer,
    ActualizarProductoSerializer,
    CrearProductoConPresentacionSerializer,
    AgregarPresentacionSerializer,
    DetallePresentacionSerializer,
    ActivarSucursalSerializer,
    RevalorizacionCostoSerializer,
    ListaInventarioSerializer,
    DetalleInventarioSerializer,
    InventarioSerializer,
    AlertaStockSerializer,
    TipoMovimientoSerializer,
    ListaMovimientoSerializer,
    DetalleMovimientoCompletoSerializer,
    ListaMovimientoProductoSerializer,
    DetalleMovimientoProductoSerializer,
    AjusteManualSerializer,
)


# ---------------------------------------------------------------------------
# RF-I01: Categorías
# ---------------------------------------------------------------------------

class CategoriaViewSet(viewsets.ModelViewSet):
    serializer_class   = CategoriaSerializer
    permission_classes = [IsAuthenticated, DjangoModelPermissions]

    def get_queryset(self):
        return Categoria.objects.filter(estado=True).order_by("nombre")

    def perform_create(self, serializer):
        serializer.save(usuario_creador=self.request.user)

    def perform_update(self, serializer):
        serializer.save(usuario_modificador=self.request.user)

    def destroy(self, request, *args, **kwargs):
        obj = self.get_object()
        obj.estado = False
        obj.fecha_eliminacion = timezone.now()
        obj.usuario_eliminador = request.user
        obj.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# RF-I01: Marcas
# ---------------------------------------------------------------------------

class MarcaViewSet(viewsets.ModelViewSet):
    serializer_class   = MarcaSerializer
    permission_classes = [IsAuthenticated, DjangoModelPermissions]

    def get_queryset(self):
        return Marca.objects.filter(estado=True).order_by("nombre")

    def perform_create(self, serializer):
        serializer.save(usuario_creador=self.request.user)

    def perform_update(self, serializer):
        serializer.save(usuario_modificador=self.request.user)

    def destroy(self, request, *args, **kwargs):
        obj = self.get_object()
        obj.estado = False
        obj.fecha_eliminacion = timezone.now()
        obj.usuario_eliminador = request.user
        obj.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# RF-I02/03/04/05/12: Productos
# ---------------------------------------------------------------------------

class ProductoViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        write_actions = {
            "create", "update", "partial_update", "destroy",
            "agregar_presentacion", "activar_sucursal", "revalorizar_costo",
        }
        if self.action in write_actions:
            return [IsAuthenticated(), IsAdminUser()]
        return [IsAuthenticated()]

    def get_queryset(self):
        return (
            Producto.objects.filter(estado=True)
            .select_related("categoria", "marca")
            .order_by("nombre")
        )

    def get_serializer_class(self):
        mapping = {
            "create":          CrearProductoConPresentacionSerializer,
            "retrieve":        DetalleProductoSerializer,
            "update":          ActualizarProductoSerializer,
            "partial_update":  ActualizarProductoSerializer,
            "agregar_presentacion": AgregarPresentacionSerializer,
            "activar_sucursal":     ActivarSucursalSerializer,
            "revalorizar_costo":    RevalorizacionCostoSerializer,
            "movimientos":          ListaMovimientoProductoSerializer,
        }
        return mapping.get(self.action, ListaProductoSerializer)

    # ------------------------------------------------------------------ #
    #  RF-I02 / RF-I03 / RF-I04: Creación atómica                        #
    # ------------------------------------------------------------------ #
    def create(self, request, *args, **kwargs):
        serializer = CrearProductoConPresentacionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            producto = crear_producto_con_presentaciones(
                data=serializer.validated_data,
                usuario=request.user,
            )
        except ConfiguracionFaltanteError as e:
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        return Response(
            DetalleProductoSerializer(producto).data,
            status=status.HTTP_201_CREATED,
        )

    def perform_update(self, serializer):
        serializer.save(usuario_modificador=self.request.user)

    def destroy(self, request, *args, **kwargs):
        producto = self.get_object()
        producto.estado = False
        producto.fecha_eliminacion = timezone.now()
        producto.usuario_eliminador = request.user
        producto.save()
        return Response(status=status.HTTP_204_NO_CONTENT)

    # ------------------------------------------------------------------ #
    #  RF-I05: Agregar presentación secundaria                            #
    # ------------------------------------------------------------------ #
    @action(detail=True, methods=["post"], url_path="agregar-presentacion")
    def agregar_presentacion(self, request, pk=None):
        producto = self.get_object()
        serializer = AgregarPresentacionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        presentacion = serializer.save(producto=producto, usuario_creador=request.user)
        return Response(
            DetallePresentacionSerializer(presentacion).data,
            status=status.HTTP_201_CREATED,
        )

    # ------------------------------------------------------------------ #
    #  Activar / desactivar producto en sucursales                        #
    # ------------------------------------------------------------------ #
    @action(detail=True, methods=["patch"], url_path="activar-sucursal")
    def activar_sucursal(self, request, pk=None):
        producto = self.get_object()
        serializer = ActivarSucursalSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        resultados = actualizar_sucursales_producto(
            producto=producto,
            sucursales_data=serializer.validated_data["sucursales"],
        )
        return Response({"resultados": resultados})

    # ------------------------------------------------------------------ #
    #  Historial de movimientos filtrado por producto                     #
    # ------------------------------------------------------------------ #
    @action(detail=True, methods=["get"])
    def movimientos(self, request, pk=None):
        producto = self.get_object()
        qs = (
            MovimientoInventario.objects
            .filter(detalles__presentacion__producto=producto)
            .distinct()
            .select_related("tipo", "sucursal_origen", "sucursal_destino")
        )

        movimiento_id = request.query_params.get("movimiento_id")
        if movimiento_id:
            movimiento = qs.filter(pk=movimiento_id).first()
            if not movimiento:
                return Response(
                    {"error": "Movimiento no encontrado para este producto."},
                    status=status.HTTP_404_NOT_FOUND,
                )
            return Response(
                DetalleMovimientoProductoSerializer(
                    movimiento,
                    context={"request": request, "producto_id": producto.id},
                ).data
            )

        return Response(
            ListaMovimientoProductoSerializer(
                qs,
                many=True,
                context={"request": request, "producto_id": producto.id},
            ).data
        )

    # ------------------------------------------------------------------ #
    #  RF-I12: Revalorización manual de costo promedio (solo Admin)       #
    # ------------------------------------------------------------------ #
    @action(detail=True, methods=["post"], url_path="revalorizar-costo")
    def revalorizar_costo(self, request, pk=None):
        producto = self.get_object()
        serializer = RevalorizacionCostoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        resultado = revalorizar_costo_producto(
            producto=producto,
            costo_nuevo=data["costo_nuevo"],
            motivo=data["motivo"],
        )
        return Response({"mensaje": "Costo promedio actualizado correctamente.", **resultado})


# ---------------------------------------------------------------------------
# RF-I10: Inventario por sucursal + alertas
# ---------------------------------------------------------------------------

class InventarioViewSet(
    viewsets.GenericViewSet,
    viewsets.mixins.ListModelMixin,
    viewsets.mixins.RetrieveModelMixin,
    viewsets.mixins.UpdateModelMixin,
):
    """
    Solo lista, detalle y actualización de parámetros (stock_min/max, estado).
    El stock físico se modifica ÚNICAMENTE a través de DetalleMovimiento.
    """
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Inventario.objects.select_related("producto", "sucursal").all()

    def get_serializer_class(self):
        if self.action == "retrieve":
            return DetalleInventarioSerializer
        if self.action in ("update", "partial_update"):
            return InventarioSerializer
        return ListaInventarioSerializer

    @action(detail=False, methods=["get"])
    def alertas(self, request):
        bajo_minimo = Inventario.objects.filter(
            estado=True, stock_minimo__gt=0, stock__lte=F("stock_minimo")
        ).select_related("producto", "sucursal")

        sobre_maximo = Inventario.objects.filter(
            estado=True, stock_maximo__gt=0, stock__gte=F("stock_maximo")
        ).select_related("producto", "sucursal")

        return Response({
            "bajo_minimo":  AlertaStockSerializer(bajo_minimo,  many=True).data,
            "sobre_maximo": AlertaStockSerializer(sobre_maximo, many=True).data,
        })


# ---------------------------------------------------------------------------
# RF-I07: Tipos de movimiento
# ---------------------------------------------------------------------------

class TipoMovimientoViewSet(viewsets.ModelViewSet):
    serializer_class = TipoMovimientoSerializer

    def get_permissions(self):
        """Lectura: cualquier usuario autenticado. Escritura: solo Admin."""
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated()]
        return [IsAuthenticated(), IsAdminUser()]

    def get_queryset(self):
        return TipoMovimiento.objects.all().order_by("nombre")

    def destroy(self, request, *args, **kwargs):
        tipo = self.get_object()
        if not tipo.editable:
            return Response(
                {"detalle": "No puedes eliminar tipos de movimiento del sistema."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return super().destroy(request, *args, **kwargs)


# ---------------------------------------------------------------------------
# Historial de movimientos (solo lectura)
# ---------------------------------------------------------------------------

class MovimientoViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return (
            MovimientoInventario.objects
            .select_related("tipo", "sucursal_origen", "sucursal_destino", "usuario_creador")
            .prefetch_related("detalles__presentacion__producto")
            .order_by("-fecha_creacion")
        )

    def get_serializer_class(self):
        if self.action == "retrieve":
            return DetalleMovimientoCompletoSerializer
        return ListaMovimientoSerializer


# ---------------------------------------------------------------------------
# RF-I06/07/08/09: Ajuste manual de inventario
# ---------------------------------------------------------------------------

class AjusteInventarioView(APIView):
    """
    POST /api/inventario/ajuste/

    Delega toda la lógica a `services.registrar_ajuste_inventario`.
    - Tipos con editable=False son rechazados en el serializer (RF-I06).
    - Tipos con es_traspaso=True generan doble movimiento (RF-I08/09).
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = AjusteManualSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            resultado = registrar_ajuste_inventario(
                data=serializer.validated_data,
                usuario=request.user,
            )
        except ConfiguracionFaltanteError as e:
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        return Response(resultado, status=status.HTTP_201_CREATED)
