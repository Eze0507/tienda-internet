# config/settings/production.py

# 1. Importamos TODA la configuración base
from .base import *

# 2. Configuraciones exclusivas de producción (Seguridad al máximo)
DEBUG = False

# Aquí pondrás el dominio real de tu sistema cuando lo compres
ALLOWED_HOSTS = ['tudominio.com', 'www.tudominio.com'] 

# (Aquí en el futuro configurarás la base de datos de producción, 
# contraseñas encriptadas, y herramientas como Gunicorn/Sentry)