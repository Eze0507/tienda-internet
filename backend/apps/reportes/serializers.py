from rest_framework import serializers
from .models import Sucursal

class ListaSucursalSerializer(serializers.Serializer):
    class Meta:
        model = Sucursal
        fields = ['codigo', 'estado', 'telefono']

class DetalleSucursalSerializer(serializers.Serializer):
    class Meta:
        model = Sucursal
        fields = '__all__'

class CrearSucursalSerializer(serializers.Serializer):
    class Meta:
        model = Sucursal
        fields = ['cireccion', 'telefono', 'estado']
        