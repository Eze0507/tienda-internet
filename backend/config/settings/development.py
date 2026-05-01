# config/settings/development.py

# 1. Importamos TODA la configuración base
from .base import *

# 2. Configuraciones exclusivas de desarrollo
DEBUG = True

ALLOWED_HOSTS = ['localhost', '127.0.0.1', '0.0.0.0']

# Aquí en el futuro puedes agregar apps exclusivas de desarrollo
# por ejemplo, django-debug-toolbar