from rest_framework import serializers
from apps.inventario.models import (
    Categoria, Marca, Producto, Inventario, Presentacion,
    HistoricoPrecios,
    TipoMovimiento, DetalleMovimiento, MovimientoInventario,
)
from apps.reportes.models import Sucursal


# =============================================================================
# HISTORICO DE PRECIOS (RF-I11)
# =============================================================================

class ListaHistoricoPreciosSerializer(serializers.ModelSerializer):
    codigo_presentacion = serializers.CharField(source="presentacion.codigo", read_only=True)
    factor_presentacion = serializers.IntegerField(source="presentacion.factor", read_only=True)
    nombre_producto     = serializers.CharField(source="presentacion.producto.nombre", read_only=True)

    class Meta:
        model  = HistoricoPrecios
        fields = [
            "id", "nombre_producto", "codigo_presentacion", "factor_presentacion",
            "precio_anterior", "precio_nuevo", "fecha_creacion",
        ]


class DetalleHistoricoPreciosSerializer(serializers.ModelSerializer):
    codigo_presentacion = serializers.CharField(source="presentacion.codigo", read_only=True)
    nombre_producto     = serializers.CharField(source="presentacion.producto.nombre", read_only=True)
    factor_presentacion = serializers.IntegerField(source="presentacion.factor", read_only=True)
    usuario_creador     = serializers.SerializerMethodField()

    class Meta:
        model  = HistoricoPrecios
        fields = [
            "id", "nombre_producto", "codigo_presentacion", "factor_presentacion",
            "precio_anterior", "precio_nuevo", "usuario_creador", "fecha_creacion",
        ]

    def get_usuario_creador(self, obj):
        if obj.usuario_creador:
            return obj.usuario_creador.get_full_name() or obj.usuario_creador.username
        return None


# =============================================================================
# INVENTARIO
# =============================================================================

class ListaInventarioSerializer(serializers.ModelSerializer):
    nombre_producto = serializers.CharField(source="producto.nombre", read_only=True)
    codigo_sucursal = serializers.CharField(source="sucursal.codigo", read_only=True)

    class Meta:
        model  = Inventario
        fields = ["id", "nombre_producto", "codigo_sucursal", "stock", "estado"]


class DetalleInventarioSerializer(serializers.ModelSerializer):
    nombre_producto = serializers.CharField(source="producto.nombre", read_only=True)
    codigo_sucursal = serializers.CharField(source="sucursal.codigo", read_only=True)

    class Meta:
        model  = Inventario
        fields = [
            "id", "nombre_producto", "codigo_sucursal",
            "stock", "stock_minimo", "stock_maximo",
            "estado", "usuario_creador", "fecha_creacion",
        ]


class InventarioSerializer(serializers.ModelSerializer):
    """Solo actualización de parámetros de control (sin tocar stock directamente)."""
    class Meta:
        model  = Inventario
        fields = ["id", "stock_minimo", "stock_maximo", "estado"]

    def validate(self, data):
        minimo = data.get("stock_minimo", self.instance.stock_minimo)
        maximo = data.get("stock_maximo", self.instance.stock_maximo)
        if maximo < minimo:
            raise serializers.ValidationError(
                "El stock máximo no puede ser menor al stock mínimo."
            )
        return data


# RF-I10
class AlertaStockSerializer(serializers.ModelSerializer):
    nombre_producto = serializers.CharField(source="producto.nombre", read_only=True)
    codigo_sucursal = serializers.CharField(source="sucursal.codigo", read_only=True)
    tipo_alerta     = serializers.SerializerMethodField()

    class Meta:
        model  = Inventario
        fields = [
            "id", "nombre_producto", "codigo_sucursal",
            "stock", "stock_minimo", "stock_maximo",
            "tipo_alerta",
        ]

    def get_tipo_alerta(self, obj):
        if obj.stock_minimo > 0 and obj.stock <= obj.stock_minimo:
            return "stock_minimo"
        if obj.stock_maximo > 0 and obj.stock >= obj.stock_maximo:
            return "stock_maximo"
        return None


# =============================================================================
# CATEGORIA (RF-I01)
# =============================================================================

class CategoriaSerializer(serializers.ModelSerializer):
    class Meta:
        model  = Categoria
        fields = ["id", "nombre", "estado"]

    def validate_nombre(self, value):
        query = Categoria.objects.filter(nombre__iexact=value, estado=True)
        if self.instance:
            query = query.exclude(pk=self.instance.pk)
        if query.exists():
            raise serializers.ValidationError("Este nombre ya está en uso por otra categoría.")
        return value


# =============================================================================
# MARCA (RF-I01)
# =============================================================================

class MarcaSerializer(serializers.ModelSerializer):
    class Meta:
        model  = Marca
        fields = ["id", "nombre", "estado"]

    def validate_nombre(self, value):
        query = Marca.objects.filter(nombre__iexact=value, estado=True)
        if self.instance:
            query = query.exclude(pk=self.instance.pk)
        if query.exists():
            raise serializers.ValidationError("Este nombre ya está en uso por otra marca.")
        return value


# =============================================================================
# TIPO MOVIMIENTO (RF-I07)
# =============================================================================

class TipoMovimientoSerializer(serializers.ModelSerializer):
    class Meta:
        model  = TipoMovimiento
        fields = ["id", "nombre", "tipo", "editable", "es_traspaso"]

    def validate_nombre(self, value):
        query = TipoMovimiento.objects.filter(nombre__iexact=value)
        if self.instance:
            query = query.exclude(pk=self.instance.pk)
        if query.exists():
            raise serializers.ValidationError(
                "Este nombre ya está en uso en otro tipo de movimiento."
            )
        return value


# =============================================================================
# PRESENTACION
# =============================================================================

class ListaPresentacionSerializer(serializers.ModelSerializer):
    class Meta:
        model  = Presentacion
        fields = ["id", "codigo", "nombre", "factor", "precio_unitario", "estado"]


class DetallePresentacionSerializer(serializers.ModelSerializer):
    class Meta:
        model  = Presentacion
        fields = "__all__"


class PresentacionSerializer(serializers.ModelSerializer):
    class Meta:
        model  = Presentacion
        fields = ["id", "codigo", "nombre", "factor", "precio_unitario", "estado", "producto"]

    def validate_precio_unitario(self, value):
        if value < 0:
            raise serializers.ValidationError("El precio no puede ser negativo.")
        return value

    def validate_factor(self, value):
        if value < 1:
            raise serializers.ValidationError("El factor no puede ser menor a 1.")
        return value


# RF-I05: Agregar presentación secundaria a un producto existente
class AgregarPresentacionSerializer(serializers.ModelSerializer):
    class Meta:
        model  = Presentacion
        fields = ["id", "codigo", "nombre", "factor", "precio_unitario"]

    def validate_precio_unitario(self, value):
        if value < 0:
            raise serializers.ValidationError("El precio no puede ser negativo.")
        return value

    def validate_factor(self, value):
        if value < 1:
            raise serializers.ValidationError("El factor no puede ser menor a 1.")
        return value


# =============================================================================
# PRODUCTO
# =============================================================================

class ListaProductoSerializer(serializers.ModelSerializer):
    nombre_categoria = serializers.CharField(source="categoria.nombre", read_only=True)
    nombre_marca     = serializers.CharField(source="marca.nombre",     read_only=True)

    class Meta:
        model  = Producto
        fields = ["id", "nombre", "descripcion", "nombre_categoria", "nombre_marca", "estado"]


class DetalleProductoSerializer(serializers.ModelSerializer):
    nombre_categoria  = serializers.CharField(source="categoria.nombre", read_only=True)
    nombre_marca      = serializers.CharField(source="marca.nombre",     read_only=True)
    presentaciones    = ListaPresentacionSerializer(
                            source="presentacion_set", many=True, read_only=True
                        )

    class Meta:
        model  = Producto
        fields = [
            "id", "nombre", "descripcion",
            "categoria", "nombre_categoria",
            "marca", "nombre_marca",
            "ultimo_costo_compra", "costo_promedio",
            "estado", "presentaciones",
            "fecha_creacion",
        ]


class ActualizarProductoSerializer(serializers.ModelSerializer):
    class Meta:
        model  = Producto
        fields = ["nombre", "descripcion", "categoria", "marca"]

    def validate_nombre(self, value):
        query = Producto.objects.filter(nombre__iexact=value, estado=True)
        if self.instance:
            query = query.exclude(pk=self.instance.pk)
        if query.exists():
            raise serializers.ValidationError("Ya existe un producto con ese nombre.")
        return value


# RF-I02 / RF-I03: Presentación inline para creación junto con el producto
class PresentacionCrearInlineSerializer(serializers.Serializer):
    codigo         = serializers.CharField(max_length=10)
    nombre         = serializers.CharField(max_length=50)
    factor         = serializers.IntegerField(min_value=1, default=1)
    precio_unitario = serializers.DecimalField(max_digits=10, decimal_places=2, default=0)

    def validate_codigo(self, value):
        if Presentacion.objects.filter(codigo=value).exists():
            raise serializers.ValidationError("Este código de barra ya está en uso.")
        return value

    def validate_precio_unitario(self, value):
        if value < 0:
            raise serializers.ValidationError("El precio no puede ser negativo.")
        return value


# RF-I02 / RF-I03 / RF-I04: Crear producto con al menos una presentación + stock inicial
class CrearProductoConPresentacionSerializer(serializers.Serializer):
    nombre         = serializers.CharField(max_length=50)
    descripcion    = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    categoria      = serializers.PrimaryKeyRelatedField(queryset=Categoria.objects.filter(estado=True))
    marca          = serializers.PrimaryKeyRelatedField(queryset=Marca.objects.filter(estado=True))
    presentaciones = PresentacionCrearInlineSerializer(many=True)

    # RF-I03: opcionales
    stock_inicial       = serializers.IntegerField(min_value=0, default=0, required=False)
    sucursal_inicial    = serializers.PrimaryKeyRelatedField(
                            queryset=Sucursal.objects.filter(estado=True),
                            required=False, allow_null=True, default=None,
                        )
    # Sucursales adicionales a activar (RF-I01/RF-I03)
    sucursales_activas  = serializers.PrimaryKeyRelatedField(
                            queryset=Sucursal.objects.filter(estado=True),
                            many=True, required=False, default=list,
                        )

    def validate_nombre(self, value):
        if Producto.objects.filter(nombre__iexact=value, estado=True).exists():
            raise serializers.ValidationError("Ya existe un producto con ese nombre.")
        return value

    def validate_presentaciones(self, value):
        if not value:
            raise serializers.ValidationError(
                "Debes registrar al menos una presentación."
            )
        return value

    def validate(self, attrs):
        # RF-I03: si hay stock inicial, la sucursal es obligatoria
        if attrs.get("stock_inicial", 0) > 0 and not attrs.get("sucursal_inicial"):
            raise serializers.ValidationError({
                "sucursal_inicial": (
                    "Debes indicar la sucursal a la que pertenece el stock inicial."
                )
            })
        return attrs


# RF-I12: Revalorizar costo promedio (solo Admin)
class RevalorizacionCostoSerializer(serializers.Serializer):
    costo_nuevo = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=0)
    motivo      = serializers.CharField(
                    min_length=10, max_length=500,
                    error_messages={"min_length": "El motivo debe tener al menos 10 caracteres."},
                )


# =============================================================================
# AJUSTE MANUAL DE INVENTARIO (RF-I06 / RF-I07 / RF-I08 / RF-I09)
# =============================================================================

class ItemAjusteSerializer(serializers.Serializer):
    presentacion = serializers.PrimaryKeyRelatedField(
        queryset=Presentacion.objects.filter(estado=True)
    )
    cantidad = serializers.IntegerField(min_value=1)


class AjusteManualSerializer(serializers.Serializer):
    tipo_movimiento  = serializers.PrimaryKeyRelatedField(queryset=TipoMovimiento.objects.all())
    sucursal_origen  = serializers.PrimaryKeyRelatedField(queryset=Sucursal.objects.filter(estado=True))
    sucursal_destino = serializers.PrimaryKeyRelatedField(
                        queryset=Sucursal.objects.filter(estado=True),
                        required=False, allow_null=True, default=None,
                    )
    descripcion      = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    items            = ItemAjusteSerializer(many=True)

    def validate_tipo_movimiento(self, value):
        # RF-I06: bloquear tipos no editables (Venta, Compra, Apertura, Traspaso Recepción)
        if not value.editable:
            raise serializers.ValidationError(
                "Este tipo de movimiento no está disponible para ajustes manuales."
            )
        return value

    def validate_items(self, value):
        if not value:
            raise serializers.ValidationError("Debes incluir al menos un ítem.")
        return value

    def validate(self, attrs):
        tipo = attrs["tipo_movimiento"]
        # RF-I08: Traspaso exige sucursal destino y que sea diferente a origen
        if tipo.es_traspaso:
            if not attrs.get("sucursal_destino"):
                raise serializers.ValidationError({
                    "sucursal_destino": "El traspaso requiere una sucursal destino."
                })
            if attrs["sucursal_origen"] == attrs["sucursal_destino"]:
                raise serializers.ValidationError({
                    "sucursal_destino": "La sucursal destino debe ser diferente a la sucursal origen."
                })
        return attrs


# =============================================================================
# DETALLE MOVIMIENTO
# Bloque base reutilizado en todos los serializers de movimiento.
# =============================================================================

class DetalleMovimientoSerializer(serializers.ModelSerializer):
    nombre_presentacion = serializers.CharField(source="presentacion.nombre",         read_only=True)
    codigo_presentacion = serializers.CharField(source="presentacion.codigo",          read_only=True)
    nombre_producto     = serializers.CharField(source="presentacion.producto.nombre", read_only=True)
    factor              = serializers.IntegerField(source="presentacion.factor",       read_only=True)

    class Meta:
        model  = DetalleMovimiento
        fields = [
            "id",
            "nombre_producto",
            "nombre_presentacion",
            "codigo_presentacion",
            "factor",
            "cantidad",
            "stock_anterior",
            "stock_nuevo",
        ]


# =============================================================================
# MOVIMIENTO INVENTARIO — VISTA GENERAL (todos los productos)
# =============================================================================

class ListaMovimientoSerializer(serializers.ModelSerializer):
    tipo_nombre      = serializers.CharField(source="tipo.nombre", read_only=True)
    tipo_movimiento  = serializers.CharField(source="tipo.tipo",   read_only=True)
    sucursal_origen  = serializers.CharField(source="sucursal_origen.codigo",  read_only=True)
    sucursal_destino = serializers.CharField(source="sucursal_destino.codigo", read_only=True)
    total_items      = serializers.SerializerMethodField()

    class Meta:
        model  = MovimientoInventario
        fields = [
            "id", "tipo_nombre", "tipo_movimiento",
            "descripcion", "referencia_id",
            "sucursal_origen", "sucursal_destino",
            "total_items", "fecha_creacion",
        ]

    def get_total_items(self, obj):
        return obj.detalles.count()


class DetalleMovimientoCompletoSerializer(serializers.ModelSerializer):
    tipo_nombre      = serializers.CharField(source="tipo.nombre", read_only=True)
    tipo_movimiento  = serializers.CharField(source="tipo.tipo",   read_only=True)
    sucursal_origen  = serializers.CharField(source="sucursal_origen.codigo",  read_only=True)
    sucursal_destino = serializers.CharField(source="sucursal_destino.codigo", read_only=True)
    usuario_creador  = serializers.SerializerMethodField()
    detalles         = DetalleMovimientoSerializer(many=True, read_only=True)

    class Meta:
        model  = MovimientoInventario
        fields = [
            "id", "tipo_nombre", "tipo_movimiento",
            "descripcion", "referencia_id",
            "sucursal_origen", "sucursal_destino",
            "usuario_creador", "fecha_creacion", "fecha_modificacion",
            "detalles",
        ]

    def get_usuario_creador(self, obj):
        if obj.usuario_creador:
            return obj.usuario_creador.get_full_name() or obj.usuario_creador.username
        return None


# =============================================================================
# MOVIMIENTO INVENTARIO — VISTA POR PRODUCTO ESPECÍFICO
#
# Requieren 'producto_id' en el contexto del serializer:
#   context={'request': request, 'producto_id': pk}
# =============================================================================

class ListaMovimientoProductoSerializer(serializers.ModelSerializer):
    tipo_nombre      = serializers.CharField(source="tipo.nombre", read_only=True)
    tipo_movimiento  = serializers.CharField(source="tipo.tipo",   read_only=True)
    sucursal_origen  = serializers.CharField(source="sucursal_origen.codigo",  read_only=True)
    sucursal_destino = serializers.CharField(source="sucursal_destino.codigo", read_only=True)
    detalle_producto = serializers.SerializerMethodField()

    class Meta:
        model  = MovimientoInventario
        fields = [
            "id", "tipo_nombre", "tipo_movimiento",
            "descripcion", "referencia_id",
            "sucursal_origen", "sucursal_destino",
            "fecha_creacion", "detalle_producto",
        ]

    def get_detalle_producto(self, obj):
        producto_id = self.context.get("producto_id")
        qs = obj.detalles.filter(presentacion__producto_id=producto_id)
        return DetalleMovimientoSerializer(qs, many=True).data


class DetalleMovimientoProductoSerializer(serializers.ModelSerializer):
    tipo_nombre      = serializers.CharField(source="tipo.nombre", read_only=True)
    tipo_movimiento  = serializers.CharField(source="tipo.tipo",   read_only=True)
    sucursal_origen  = serializers.CharField(source="sucursal_origen.codigo",  read_only=True)
    sucursal_destino = serializers.CharField(source="sucursal_destino.codigo", read_only=True)
    usuario_creador  = serializers.SerializerMethodField()
    detalle_producto = serializers.SerializerMethodField()

    class Meta:
        model  = MovimientoInventario
        fields = [
            "id", "tipo_nombre", "tipo_movimiento",
            "descripcion", "referencia_id",
            "sucursal_origen", "sucursal_destino",
            "usuario_creador", "fecha_creacion", "fecha_modificacion",
            "detalle_producto",
        ]

    def get_usuario_creador(self, obj):
        if obj.usuario_creador:
            return obj.usuario_creador.get_full_name() or obj.usuario_creador.username
        return None

    def get_detalle_producto(self, obj):
        producto_id = self.context.get("producto_id")
        qs = obj.detalles.filter(presentacion__producto_id=producto_id)
        return DetalleMovimientoSerializer(qs, many=True).data


# =============================================================================
# ACTIVAR / DESACTIVAR SUCURSAL PARA UN PRODUCTO
# =============================================================================

class ItemActivarSucursalSerializer(serializers.Serializer):
    sucursal_id = serializers.IntegerField()
    estado      = serializers.BooleanField()


class ActivarSucursalSerializer(serializers.Serializer):
    sucursales = ItemActivarSucursalSerializer(many=True)

    def validate_sucursales(self, value):
        if not value:
            raise serializers.ValidationError(
                "Debes indicar al menos una sucursal."
            )
        return value
