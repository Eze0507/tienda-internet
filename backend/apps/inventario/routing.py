from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    re_path(r"ws/alertas/(?P<sucursal_id>\d+)/$", consumers.AlertaStockConsumer.as_asgi()),
]
