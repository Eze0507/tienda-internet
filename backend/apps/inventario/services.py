"""
inventario/services.py

Capa de servicio del módulo de inventario.
Contiene la lógica de negocio compleja desacoplada de las vistas.
Cada función es atómica y recibe datos ya validados.
"""

from django.db import transaction

from apps.inventario.models import (
    Producto, Presentacion, Inventario,
    TipoMovimiento, MovimientoInventario, DetalleMovimiento,
)
from apps.reportes.models import Sucursal


# ---------------------------------------------------------------------------
# Excepciones propias del servicio
# ---------------------------------------------------------------------------

class ConfiguracionFaltanteError(Exception):
    """Se lanza cuando un dato de configuración requerido no existe en la BD."""


# ---------------------------------------------------------------------------
# RF-I02 / RF-I03 / RF-I04: Creación de producto
# ---------------------------------------------------------------------------

@transaction.atomic
def crear_producto_con_presentaciones(data: dict, usuario) -> Producto:
    """
    Crea un Producto junto con sus Presentaciones e Inventarios de forma atómica.

    Pasos:
      1. Crea el Producto.
      2. Crea cada Presentación enlazada al Producto.
      3. Crea un registro Inventario (stock=0, estado=False) por cada
         Sucursal activa existente.
      4. Si hay stock_inicial > 0, activa el inventario de la sucursal
         indicada y genera el Kardex de "Apertura de Inventario" (RF-I04).
      5. Activa los inventarios de las sucursales_activas adicionales.

    Args:
        data:    validated_data del CrearProductoConPresentacionSerializer.
        usuario: request.user — se asigna como usuario_creador.

    Returns:
        Producto recién creado.

    Raises:
        ConfiguracionFaltanteError: si el TipoMovimiento "Apertura de Inventario"
                                    no existe en la base de datos.
    """
    # 1. Producto
    producto = Producto.objects.create(
        nombre=data["nombre"],
        descripcion=data.get("descripcion", ""),
        categoria=data["categoria"],
        marca=data["marca"],
        usuario_creador=usuario,
    )

    # 2. Presentaciones
    presentaciones_creadas = []
    for pres_data in data["presentaciones"]:
        p = Presentacion.objects.create(
            producto=producto,
            usuario_creador=usuario,
            **pres_data,
        )
        presentaciones_creadas.append(p)

    # 3. Inventario inactivo por cada sucursal activa
    sucursales = Sucursal.objects.filter(estado=True)
    inventarios: dict[int, Inventario] = {}
    for s in sucursales:
        inv = Inventario.objects.create(
            producto=producto,
            sucursal=s,
            stock=0,
            estado=False,
        )
        inventarios[s.id] = inv

    # 4. Stock inicial + Kardex de apertura (RF-I03 / RF-I04)
    stock_inicial = data.get("stock_inicial") or 0
    if stock_inicial > 0:
        sucursal_ini = data["sucursal_inicial"]
        inv_ini = inventarios.get(sucursal_ini.id)

        if not inv_ini:
            # Sucursal que no estaba activa en el paso 3 (caso borde)
            inv_ini = Inventario.objects.create(
                producto=producto,
                sucursal=sucursal_ini,
                stock=0,
                estado=True,
            )
        else:
            inv_ini.estado = True
            inv_ini.save(update_fields=["estado"])

        _registrar_kardex_apertura(
            producto=producto,
            sucursal=sucursal_ini,
            presentacion=presentaciones_creadas[0],
            cantidad=stock_inicial,
            usuario=usuario,
        )

    # 5. Activar sucursales adicionales seleccionadas por el Admin
    sucursales_activas = data.get("sucursales_activas") or []
    if sucursales_activas:
        ids = [s.id for s in sucursales_activas]
        Inventario.objects.filter(
            producto=producto, sucursal__id__in=ids
        ).update(estado=True)

    return producto


def _registrar_kardex_apertura(
    producto: Producto,
    sucursal,
    presentacion: Presentacion,
    cantidad: int,
    usuario,
) -> None:
    """
    Genera el primer movimiento del Kardex (Apertura de Inventario).
    DetalleMovimiento.save() se encarga de actualizar el stock en Inventario.

    Raises:
        ConfiguracionFaltanteError: si el tipo "Apertura de Inventario" no existe.
    """
    tipo_apertura = TipoMovimiento.objects.filter(
        nombre="Apertura de Inventario"
    ).first()

    if not tipo_apertura:
        raise ConfiguracionFaltanteError(
            'El tipo de movimiento "Apertura de Inventario" no existe. '
            "Cárguelo mediante el fixture inicial: "
            "python manage.py loaddata tipos_movimiento"
        )

    movimiento = MovimientoInventario.objects.create(
        tipo=tipo_apertura,
        sucursal_origen=sucursal,
        descripcion=f"Apertura de inventario — {producto.nombre}",
        usuario_creador=usuario,
    )
    DetalleMovimiento.objects.create(
        movimiento=movimiento,
        presentacion=presentacion,
        cantidad=cantidad,
    )


# ---------------------------------------------------------------------------
# Activar / desactivar producto en sucursales
# ---------------------------------------------------------------------------

def actualizar_sucursales_producto(producto: Producto, sucursales_data: list) -> list:
    """
    Cambia el estado (activo/inactivo) del inventario de un Producto
    en una o varias sucursales.

    Args:
        producto:       instancia de Producto.
        sucursales_data: lista de dicts con keys 'sucursal_id' y 'estado'.

    Returns:
        Lista de resultados: [{"sucursal_id": int, "actualizado": bool}, ...]
    """
    resultados = []
    for item in sucursales_data:
        updated = Inventario.objects.filter(
            producto=producto,
            sucursal_id=item["sucursal_id"],
        ).update(estado=item["estado"])
        resultados.append({"sucursal_id": item["sucursal_id"], "actualizado": updated > 0})
    return resultados


# ---------------------------------------------------------------------------
# RF-I12: Revalorización de costo promedio
# ---------------------------------------------------------------------------

def revalorizar_costo_producto(producto: Producto, costo_nuevo, motivo: str) -> dict:
    """
    Actualiza el costo_promedio del catálogo sin alterar registros históricos (RF-I12.2).

    Args:
        producto:    instancia de Producto.
        costo_nuevo: nuevo valor decimal para costo_promedio.
        motivo:      texto de justificación (mínimo 10 caracteres, validado en serializer).

    Returns:
        Dict con costo_anterior, costo_nuevo y motivo.
    """
    costo_anterior = producto.costo_promedio
    Producto.objects.filter(pk=producto.pk).update(costo_promedio=costo_nuevo)
    return {
        "costo_anterior": str(costo_anterior),
        "costo_nuevo": str(costo_nuevo),
        "motivo": motivo,
    }


# ---------------------------------------------------------------------------
# RF-I06 / RF-I07 / RF-I08 / RF-I09: Ajuste manual de inventario
# ---------------------------------------------------------------------------

@transaction.atomic
def registrar_ajuste_inventario(data: dict, usuario) -> dict:
    """
    Registra un ajuste manual de inventario.

    Si el tipo de movimiento tiene es_traspaso=True genera dos movimientos
    independientes (salida en origen + entrada en destino). En cualquier otro
    caso genera un único movimiento.

    Args:
        data:    validated_data del AjusteManualSerializer.
        usuario: request.user.

    Returns:
        Dict de respuesta listo para enviar al cliente.

    Raises:
        ConfiguracionFaltanteError: si no existe el tipo "Traspaso Recepcion"
                                    en la base de datos.
    """
    tipo            = data["tipo_movimiento"]
    sucursal_origen = data["sucursal_origen"]
    descripcion     = data.get("descripcion", "")
    items           = data["items"]

    if tipo.es_traspaso:
        return _registrar_traspaso(
            tipo_salida=tipo,
            sucursal_origen=sucursal_origen,
            sucursal_destino=data["sucursal_destino"],
            descripcion=descripcion,
            items=items,
            usuario=usuario,
        )

    return _registrar_movimiento_simple(
        tipo=tipo,
        sucursal_origen=sucursal_origen,
        descripcion=descripcion,
        items=items,
        usuario=usuario,
    )


def _registrar_traspaso(
    tipo_salida,
    sucursal_origen,
    sucursal_destino,
    descripcion: str,
    items: list,
    usuario,
) -> dict:
    """
    Crea dos movimientos independientes para un traspaso (RF-I08 / RF-I09):
      - Salida en sucursal origen.
      - Entrada en sucursal destino.
    """
    tipo_entrada = TipoMovimiento.objects.filter(
        es_traspaso=True, tipo="entrada"
    ).first()

    if not tipo_entrada:
        raise ConfiguracionFaltanteError(
            'El tipo de movimiento "Traspaso Recepcion" no existe. '
            "Cárguelo mediante el fixture inicial: "
            "python manage.py loaddata tipos_movimiento"
        )

    # Movimiento 1: Salida desde la sucursal origen
    mov_salida = MovimientoInventario.objects.create(
        tipo=tipo_salida,
        sucursal_origen=sucursal_origen,
        sucursal_destino=sucursal_destino,   # campo informativo
        descripcion=descripcion,
        usuario_creador=usuario,
    )
    _crear_detalles(mov_salida, items)

    # Movimiento 2: Entrada en la sucursal destino (independiente)
    mov_entrada = MovimientoInventario.objects.create(
        tipo=tipo_entrada,
        sucursal_origen=sucursal_destino,    # el destino ahora actúa como origen
        sucursal_destino=None,
        descripcion=descripcion,
        usuario_creador=usuario,
    )
    _crear_detalles(mov_entrada, items)

    return {
        "movimiento_salida_id": mov_salida.id,
        "movimiento_entrada_id": mov_entrada.id,
        "mensaje": (
            f"Traspaso registrado: "
            f"{sucursal_origen.codigo} → {sucursal_destino.codigo}"
        ),
    }


def _registrar_movimiento_simple(
    tipo,
    sucursal_origen,
    descripcion: str,
    items: list,
    usuario,
) -> dict:
    """Crea un único movimiento de inventario (Merma, Consumo Interno, etc.)."""
    movimiento = MovimientoInventario.objects.create(
        tipo=tipo,
        sucursal_origen=sucursal_origen,
        descripcion=descripcion,
        usuario_creador=usuario,
    )
    _crear_detalles(movimiento, items)
    return {"movimiento_id": movimiento.id, "mensaje": "Ajuste registrado correctamente."}


def _crear_detalles(movimiento: MovimientoInventario, items: list) -> None:
    """Helper: crea los DetalleMovimiento de un movimiento."""
    for item in items:
        DetalleMovimiento.objects.create(
            movimiento=movimiento,
            presentacion=item["presentacion"],
            cantidad=item["cantidad"],
        )
