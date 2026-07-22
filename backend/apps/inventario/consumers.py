import json
from channels.generic.websocket import AsyncWebsocketConsumer


class AlertaStockConsumer(AsyncWebsocketConsumer):
    """
    Consumer WebSocket para alertas de stock en tiempo real (RF-I10).

    Conexión:  ws://<host>/ws/alertas/<sucursal_id>/
    El cliente se une al grupo de su sucursal y recibe notificaciones
    cada vez que un producto cruza su límite de stock mínimo o máximo.

    Formato del mensaje enviado al cliente:
    {
        "tipo_alerta":    "stock_minimo" | "stock_maximo",
        "producto_id":    <int>,
        "producto_nombre": "<str>",
        "stock_actual":   <int>,
        "stock_minimo":   <int>,
        "stock_maximo":   <int>,
        "sucursal_id":    <int>,
        "sucursal_codigo": "<str>"
    }
    """

    async def connect(self):
        if not self.scope["user"].is_authenticated:
            await self.close()
            return

        self.sucursal_id = self.scope["url_route"]["kwargs"]["sucursal_id"]
        self.group_name = f"alertas_sucursal_{self.sucursal_id}"

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.group_name, self.channel_name)

    # Handler llamado por group_send desde DetalleMovimiento.save()
    async def alerta_stock(self, event):
        await self.send(text_data=json.dumps(event["data"]))
