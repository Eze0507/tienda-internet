from django.db import models
from django.db.models import Q, F
from core.models import BaseModel
from django.conf import settings

class UserSucursal(BaseModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    sucursal = models.ForeignKey('reportes.Sucursal', on_delete=models.CASCADE)
    estado = models.BooleanField(default=True)
    
    def __str__(self):
        return f"usuario {self.user.first_name} de la sucursal {self.Sucursal.codigo}"
    
    class Meta:
        db_table="usuario_sucursal"
        verbose_name="usuario de la sucursal"
        verbose_name_plural="usuarios de las sucursal"
        constraints=[
            models.UniqueConstraint(
                fields=['user', 'sucursal'],
                name="una_sucursal_por_usuario",
                violation_error_message="un usuario solo puede ser asignado a una sucursal"
            )
        ]