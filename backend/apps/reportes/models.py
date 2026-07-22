from django.db import models
from core.models import BaseModel
from django.db.models import Q, F
from datetime import time
# Create your models here.
class Sucursal(BaseModel):
    codigo = models.CharField(max_length=10, unique=True)
    direccion = models.CharField(max_length=50, blank=True, verbose_name='ubicacion de la sucursal')
    estado = models.BooleanField(default=True)
    telefono = models.CharField(max_length=10, blank=True)
    
    def __str__(self):
        return f"Sucursal {self.codigo}"
    
    def delete(self, *args, **kwargs):
        self.estado=False
        self.save()
    
    class Meta:
        db_table="sucursal"
        verbose_name="sucursal"
        verbose_name_plural="sucursales"

class HorarioAtencion(BaseModel):
    class DiaSemana(models.IntegerChoices):
        LUNES = 0, 'lunes'
        MARTES = 1, 'martes'
        MIERCOLES = 2, 'miercoles'
        JUEVES = 3, 'jueves'
        VIERNES = 4, 'viernes'
        SABADO = 5, 'sabado'
        DOMINGO = 6, 'domingo'
    
    dia = models.IntegerField(choices=DiaSemana.choices, verbose_name='dia de las semana')
    estado = models.BooleanField(default=True)
    hora_apertura = models.TimeField(default=time(8, 0), verbose_name='horario de apertura')
    hora_cierre = models.TimeField(default=time(23, 0), verbose_name='horario de cierre')
    sucursal = models.ForeignKey('reportes.Sucursal', on_delete=models.CASCADE)
    
    def __str__(self):
        return f"sucursal {self.sucursal.codigo}: {self.dia} de {self.hora_apertura}-{self.hora_cierre}"
    
    def delete(self, *args, **kwargs):
        self.estado = False
        self.save()
    
    class Meta:
        db_table="horario_atencion"
        verbose_name = "horario de atención"
        verbose_name_plural = "horarios de atención"
        constraints = [
            #verificar que no se repita un combinacion de sucursal- dia, en otras palabra
            models.UniqueConstraint(
                fields=['sucursal', 'dia'],
                name="unico_dia_por_sucursal",
                violation_error_message =  "¡Error! la sucursal ya tiene asignado ese dia"
            ),
            #verificar que la hora de cierre sea mayor a la hora de apertura
            models.CheckConstraint(
                condition=Q(hora_cierre__gt=F("hora_apertura")),
                name="cierre_mayor_apertura",
                violation_error_message = "¡Error! la hora de cierre no puede ser menor o igual a la hora de apertura"
            )
        ]