from django.db import models
from core.models import BaseModel
from django.db.models.functions import Lower
from django.db.models import Q, F
from django.conf import settings
from rest_framework.exceptions import NotFound, ValidationError


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _enviar_alerta_stock(inv, producto, sucursal):
    """
    Envía una notificación WebSocket cuando el stock cruza el límite
    mínimo o máximo. Los imports se hacen dentro de la función para
    evitar ciclos y para que el fallo no aborte la transacción.
    """
    try:
        from channels.layers import get_channel_layer
        from asgiref.sync import async_to_sync

        channel_layer = get_channel_layer()
        if not channel_layer:
            return

        tipo_alerta = None
        if inv.stock_minimo > 0 and inv.stock <= inv.stock_minimo:
            tipo_alerta = "stock_minimo"
        elif inv.stock_maximo > 0 and inv.stock >= inv.stock_maximo:
            tipo_alerta = "stock_maximo"

        if tipo_alerta:
            async_to_sync(channel_layer.group_send)(
                f"alertas_sucursal_{sucursal.id}",
                {
                    "type": "alerta_stock",
                    "data": {
                        "tipo_alerta": tipo_alerta,
                        "producto_id": producto.id,
                        "producto_nombre": str(producto),
                        "stock_actual": inv.stock,
                        "stock_minimo": inv.stock_minimo,
                        "stock_maximo": inv.stock_maximo,
                        "sucursal_id": sucursal.id,
                        "sucursal_codigo": sucursal.codigo,
                    },
                },
            )
    except ImportError:
        pass  # channels no instalado aún
    except Exception:
        pass  # no abortar la transacción por un fallo de notificación


# ---------------------------------------------------------------------------
# Catálogo
# ---------------------------------------------------------------------------

class Categoria(BaseModel):
    nombre = models.CharField(max_length=50)
    estado = models.BooleanField(default=True)

    class Meta:
        db_table = "categoria"
        verbose_name = "categoria"
        verbose_name_plural = "categorias"
        constraints = [
            models.UniqueConstraint(
                Lower("nombre"),
                name="nombre_unico_de_categoria",
                violation_error_message="¡Error! ya existe una categoria con ese nombre",
            )
        ]

    def __str__(self):
        return self.nombre


class Marca(BaseModel):
    nombre = models.CharField(max_length=50)
    estado = models.BooleanField(default=True)

    class Meta:
        db_table = "marca"
        verbose_name = "marca"
        verbose_name_plural = "marcas"
        constraints = [
            models.UniqueConstraint(
                Lower("nombre"),
                name="nombre_unico_de_marca",
                violation_error_message="¡Error! ya existe una marca con ese nombre",
            )
        ]

    def __str__(self):
        return self.nombre


class Producto(BaseModel):
    nombre = models.CharField(max_length=50)
    descripcion = models.TextField(max_length=150, blank=True)
    ultimo_costo_compra = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    costo_promedio = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    categoria = models.ForeignKey("inventario.Categoria", on_delete=models.PROTECT)
    marca = models.ForeignKey("inventario.Marca", on_delete=models.PROTECT)
    estado = models.BooleanField(default=True)

    def __str__(self):
        return self.nombre

    def delete(self, *args, **kwargs):
        self.estado = False
        self.save()

    class Meta:
        db_table = "producto"
        verbose_name = "producto"
        verbose_name_plural = "productos"
        constraints = [
            models.UniqueConstraint(
                Lower("nombre"),
                name="nombre_unico_producto",
                violation_error_message="¡Error! ya existe un producto con ese nombre",
            )
        ]


# ---------------------------------------------------------------------------
# Inventario (stock por sucursal)
# ---------------------------------------------------------------------------

class Inventario(models.Model):
    stock = models.IntegerField(default=0)
    stock_minimo = models.IntegerField(default=0)
    stock_maximo = models.IntegerField(default=0)
    producto = models.ForeignKey("inventario.Producto", on_delete=models.CASCADE)
    sucursal = models.ForeignKey("reportes.Sucursal", on_delete=models.CASCADE)
    # estado=False → producto registrado pero NO activo en esa sucursal
    estado = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.producto.nombre} — {self.sucursal.codigo}"

    class Meta:
        db_table = "inventario"
        verbose_name = "inventario"
        verbose_name_plural = "inventarios"
        constraints = [
            models.UniqueConstraint(
                fields=["producto", "sucursal"],
                name="producto_unico_por_sucursal",
                violation_error_message="¡Error! el producto ya tiene un inventario en esa sucursal",
            ),
            models.CheckConstraint(
                condition=Q(stock__gte=0),
                name="stock_mayor_igual_cero",
                violation_error_message="¡Error! el stock no puede ser negativo",
            ),
            models.CheckConstraint(
                condition=Q(stock_maximo__gte=F("stock_minimo")),
                name="stockmaximo_mayor_stock_minimo",
                violation_error_message="¡Error! el stock maximo no puede ser menor al stock minimo",
            ),
        ]


# ---------------------------------------------------------------------------
# Presentaciones y Precios
# ---------------------------------------------------------------------------

class Presentacion(BaseModel):
    codigo = models.CharField(max_length=10, unique=True, verbose_name="codigo de barra")
    producto = models.ForeignKey("inventario.Producto", on_delete=models.CASCADE)
    nombre = models.CharField(max_length=50)
    factor = models.IntegerField(
        default=1,
        verbose_name="unidades físicas que representa esta presentación",
    )
    precio_recomendado = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    precio_unitario = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    estado = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.codigo} — {self.producto.nombre}"

    def delete(self, *args, **kwargs):
        self.estado = False
        self.save()

    def save(self, *args, **kwargs):
        # RF-I11: registrar cambio de precio automáticamente
        if self.pk is not None:
            original = Presentacion.objects.get(pk=self.pk)
            if original.precio_unitario != self.precio_unitario:
                HistoricoPrecios.objects.create(
                    presentacion=self,
                    precio_anterior=original.precio_unitario,
                    precio_nuevo=self.precio_unitario,
                    usuario_creador=self.usuario_modificador,
                )
        super().save(*args, **kwargs)

    class Meta:
        db_table = "presentacion"
        verbose_name = "presentacion"
        verbose_name_plural = "presentaciones"
        constraints = [
            models.CheckConstraint(
                condition=Q(factor__gte=1),
                name="factor_mayor_igual_uno",
                violation_error_message="¡Error! el factor debe ser mayor o igual a 1",
            )
        ]


class HistoricoPrecios(models.Model):
    """RF-I11: Registro inalterable de cambios de precio en presentaciones."""
    precio_anterior = models.DecimalField(max_digits=10, decimal_places=2)
    precio_nuevo = models.DecimalField(max_digits=10, decimal_places=2)
    # FK corregida: presentacion en minúsculas, null=True, blank=True en usuario
    presentacion = models.ForeignKey(
        "inventario.Presentacion",
        on_delete=models.CASCADE,
        related_name="historico_precios",
    )
    fecha_creacion = models.DateTimeField("fecha de creacion", auto_now_add=True)
    usuario_creador = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="%(app_label)s_%(class)s_creacion",
    )

    def __str__(self):
        return (
            f"Cambio precio {self.presentacion.codigo}: "
            f"{self.precio_anterior} → {self.precio_nuevo}"
        )

    class Meta:
        db_table = "historico_precios"
        verbose_name = "historico de precios"
        verbose_name_plural = "historicos de precios"
        ordering = ["-fecha_creacion"]



# ---------------------------------------------------------------------------
# Movimientos de inventario (Kardex)
# ---------------------------------------------------------------------------

class TipoMovimiento(models.Model):
    class Tipo(models.TextChoices):
        ENTRADA = "entrada", "Entrada"
        SALIDA = "salida", "Salida"

    nombre = models.CharField(max_length=30)
    editable = models.BooleanField(
        default=True,
        help_text="False = tipo de uso interno (Venta, Compra, Apertura). "
                "No aparece en el formulario de ajuste manual.",
    )
    tipo = models.CharField(
        max_length=10,
        choices=Tipo.choices,
        verbose_name="tipo de movimiento",
    )
    # RF-I08: identifica el tipo especial Traspaso
    es_traspaso = models.BooleanField(
        default=False,
        help_text="True = requiere sucursal destino y genera doble movimiento.",
    )

    def __str__(self):
        return self.nombre

    class Meta:
        db_table = "tipo_movimiento"
        verbose_name = "tipo de movimiento"
        verbose_name_plural = "tipos de movimientos"
        constraints = [
            models.UniqueConstraint(
                Lower("nombre"),
                name="nombre_unico_tipo_movimiento",
                violation_error_message="¡Error! ya existe un tipo de movimiento con ese nombre",
            )
        ]


class MovimientoInventario(BaseModel):
    """Cabecera de un movimiento de inventario (Kardex)."""
    referencia_id = models.IntegerField(
        null=True,
        blank=True,
        help_text="Referencia vaga a una compra o venta futura.",
    )
    descripcion = models.CharField(max_length=100, null=True, blank=True)
    tipo = models.ForeignKey("inventario.TipoMovimiento", on_delete=models.PROTECT)
    sucursal_origen = models.ForeignKey(
        "reportes.Sucursal",
        on_delete=models.PROTECT,
        related_name="movimientos_como_origen",
    )
    # Campo informativo: solo se usa en Traspaso para registrar el destino en la cabecera
    sucursal_destino = models.ForeignKey(
        "reportes.Sucursal",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="movimientos_como_destino",
    )

    class Meta:
        db_table = "movimiento_inventario"
        verbose_name = "movimiento de inventario"
        verbose_name_plural = "movimientos de inventario"
        ordering = ["-fecha_creacion"]


class DetalleMovimiento(models.Model):
    """
    Línea de detalle de un movimiento.
    El método save() calcula el impacto en stock y actualiza Inventario
    automáticamente, además de disparar la notificación WebSocket.
    """
    cantidad = models.IntegerField()
    stock_anterior = models.IntegerField(default=0)
    stock_nuevo = models.IntegerField(default=0)
    presentacion = models.ForeignKey(
        "inventario.Presentacion",
        on_delete=models.PROTECT,
    )
    movimiento = models.ForeignKey(
        "inventario.MovimientoInventario",
        on_delete=models.CASCADE,
        related_name="detalles",   # permite: movimiento.detalles.all()
    )

    def save(self, *args, **kwargs):
        producto = self.presentacion.producto
        factor = self.presentacion.factor
        sucursal = self.movimiento.sucursal_origen
        tipo_mov = self.movimiento.tipo.tipo  # 'entrada' | 'salida'

        try:
            inv = Inventario.objects.get(producto=producto, sucursal=sucursal)

            self.stock_anterior = inv.stock
            if tipo_mov == "entrada":
                self.stock_nuevo = inv.stock + (self.cantidad * factor)
            else:
                self.stock_nuevo = inv.stock - (self.cantidad * factor)

            # Persistir el detalle primero
            super().save(*args, **kwargs)

            # Actualizar el stock físico real en Inventario
            inv.stock = self.stock_nuevo
            inv.save(update_fields=["stock"])

            # RF-I10: enviar alerta WebSocket si se cruza un límite
            _enviar_alerta_stock(inv, producto, sucursal)

        except Inventario.DoesNotExist:
            raise NotFound(
                {
                    "error_code": "INVENTARIO_NO_ENCONTRADO",
                    "mensaje": "El producto no está registrado en esa sucursal.",
                }
            )
        except Inventario.MultipleObjectsReturned:
            raise ValidationError(
                {
                    "error_code": "MULTIPLES_REGISTROS",
                    "mensaje": "El producto tiene más de un inventario en la sucursal.",
                }
            )
        except (NotFound, ValidationError):
            raise
        except Exception as e:
            raise ValidationError(
                {
                    "error_code": "ERROR_AL_REGISTRAR",
                    "mensaje": f"Error al registrar el movimiento: {str(e)}",
                }
            )

    class Meta:
        db_table = "detalle_movimiento"
        verbose_name = "detalle de movimiento"
        verbose_name_plural = "detalles de movimiento"