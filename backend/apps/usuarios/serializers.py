from rest_framework import serializers
from django.contrib.auth.models import User, Group, Permission
from django.contrib.auth.password_validation import validate_password

# serializers para visualizar la lista de permisos
class PermisoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Permission
        fields = ['id', 'name', 'codename', 'content_type_id']

# serializers para ver la lista de roles
class RolListaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Group
        fields = ['id', 'name']

# serializers para la creacion de nuevos roles y 
# para editar los permisos asignados a un rol ya existente
class RolGuardarSerializer(serializers.ModelSerializer):
    class Meta:
        model = Group
        fields = ['id', 'name', 'permissions']

# serializers para visualizar la lista de usuaios
class UsuarioListaSerializer(serializers.ModelSerializer):
    nombre_completo = serializers.SerializerMethodField()
    class Meta:
        model = User
        fields = ['id','nombre_completo', 'email', 'username']
    
    def get_nombre_completo (self, obj):
        return f"{obj.first_name} {obj.last_name}".strip()

# serializers para visualizar la informacion detallada de un usuario en especifico
class UsuarioDetalleSerializer(serializers.ModelSerializer):
    groups = serializers.SlugRelatedField(slug_field='name', many=True, read_only=True)
    class Meta:
        model = User
        fields = ['id', 'first_name', 'last_name', 'username', 'email', 'groups', 'is_active', 'date_joined']

# serializers para crear un usuario
class UsuarioCrearSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'first_name', 'last_name', 'username', 'email', 'groups']
    
    def validate_email(self, value):
        correo_limpio = value.lower()
        if User.objects.filter(email=correo_limpio).exists():
            raise serializers.ValidationError("Este correo electronico ya esta registrado en el sistema")
        return correo_limpio
    
    def create(self, validated_data):
        groups = validated_data.pop('groups', [])
        password_default = "12345678"
        user = User.objects.create_user(password=password_default, **validated_data)
        user.groups.set(groups)
        return user

# serializers para editar la informacion de un usuario
class UsuarioEditarSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'first_name', 'last_name', 'username', 'groups', 'email', 'is_active']
    
    def validate(self, attrs):
        request = self.context.get('request')
        if attrs.get('is_active') is False:
            if self.instance and request.user.id == self.instance.id:
                raise serializers.ValidationError({
                    "is_active": "Por medidas de seguridad no puedes desactivar tu propia cuenta."
                })
        return attrs
    
    def validate_email(self, value):
        correo_limpio = value.lower()
        if User.objects.filter(email=correo_limpio).exists():
            raise serializers.ValidationError("Este correo electronico ya esta registrado en el sistema")
        return correo_limpio

# serializers para la validacion de las contraseñas en el cambio de contraseña por parte de la cajera
class CambiarPasswordSerializer(serializers.Serializer):
    password_antigua = serializers.CharField(required=True)
    password_nueva = serializers.CharField(required=True)
    
    def validate_password_antigua(self, value):
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError("La contraseña actual es incorrecta.")
        return value
    
    def validate_password_nueva(self, value):
        validate_password(value)
        return value

