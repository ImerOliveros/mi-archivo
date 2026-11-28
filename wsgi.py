# Punto de entrada WSGI para PythonAnywhere (o cualquier hosting WSGI).
# En PythonAnywhere, el archivo WSGI debe importar la app así:
#   from wsgi import application
# Y la variable de entorno SECRET_KEY debe estar configurada
# en la pestaña Web de PythonAnywhere.
from app import app as application
