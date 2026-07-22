from django.db import models
from django.conf import settings

class BaseModel(models.Model):
    fecha_creacion = models.DateTimeField('fecha de creacion', auto_now_add=True)
    fecha_modificacion = models.DateTimeField('fecha de actualizacion', auto_now=True)
    fecha_eliminacion = models.DateTimeField('fecha de eliminacion', blank=True, null=True)
    usuario_creador = models.ForeignKey(settings.AUTH_USER_MODEL, 
                                        on_delete=models.SET_NULL, 
                                        null=True, 
                                        blank=True, 
                                        related_name='%(app_label)s_%(class)s_creacion')
    usuario_modificador = models.ForeignKey(settings.AUTH_USER_MODEL,
                                            on_delete=models.SET_NULL,
                                            null=True,
                                            blank=True,
                                            related_name='%(app_label)s_%(class)s_modificacion')
    usuario_eliminador = models.ForeignKey(settings.AUTH_USER_MODEL,
                                            on_delete=models.SET_NULL,
                                            null=True,
                                            blank=True,
                                            related_name='%(app_label)s_%(class)s_eliminacion')
    
    class Meta:
        abstract = True