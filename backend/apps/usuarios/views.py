from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, DjangoModelPermissions
from rest_framework import viewsets, status
from django.contrib.auth.models import Group, User, Permission

from .serializers import (RolListaSerializer, PermisoSerializer, RolGuardarSerializer, 
                        UsuarioListaSerializer, UsuarioCrearSerializer, 
                        UsuarioEditarSerializer, UsuarioDetalleSerializer, CambiarPasswordSerializer)

class PermisoViewSet(viewsets.ModelViewSet):
    queryset = Permission.objects.all()
    serializer_class = PermisoSerializer
    permission_classes = [IsAuthenticated, DjangoModelPermissions]

class RolViewSet(viewsets.ModelViewSet):
    queryset = Group.objects.all()
    permission_classes = [IsAuthenticated, DjangoModelPermissions]
    
    def get_serializer_class(self):
        if self.action == 'list':
            return RolListaSerializer
        return RolGuardarSerializer
    
    def destroy(self, request, *args, **kwargs):
        rol = self.get_object()
        if rol.user_set.exists():
            return Response(
                {"detalle": "No puedes eliminar este rol porque hay usuarios usandolo"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        return super().destroy(request, *args, **kwargs)

class UsuarioViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all()
    permission_classes = [IsAuthenticated, DjangoModelPermissions]
    
    def get_serializer_class(self):
        if self.action == 'create':
            return UsuarioCrearSerializer 
        elif self.action in ['update', 'partial_update']:
            return UsuarioEditarSerializer
        elif self.action == 'retrieve':
            return UsuarioDetalleSerializer
        else:
            return UsuarioListaSerializer
    
    
    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def perfil(self, request):
        """Devuelve los datos del usuario autenticado. El frontend lo usa para saber el rol."""
        user = request.user
        return Response({
            'id':         user.id,
            'username':   user.username,
            'email':      user.email,
            'first_name': user.first_name,
            'last_name':  user.last_name,
            'is_staff':   user.is_staff,
        })

    @action(detail=False, methods=['post'])
    def cambiar_password(self, request):
        serializer = CambiarPasswordSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            clave_nueva = serializer.validated_data['password_nueva']
            request.user.set_password(clave_nueva)
            request.user.save()
            return Response(
                {"mensaje": "Contraseña actualizada con éxito"}, 
                status=status.HTTP_200_OK
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
# Create your views here.
