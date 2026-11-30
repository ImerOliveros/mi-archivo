# 📁 Mi Archivo

Tu biblioteca personal en local: fotos, videos, música y documentos, sin suscripciones.

Todo queda guardado en tu PC. La app corre en tu navegador y también la puedes abrir desde tu celular si está en la misma WiFi.

## Cómo correrla

```bash
# 1. Entra a la carpeta
cd mi-archivo

# 2. Crea el entorno (solo la primera vez)
python -m venv .venv

# En Windows:
.venv\Scripts\activate
# En Mac / Linux:
source .venv/bin/activate

# 3. Instala Flask
pip install -r requirements.txt

# 4. Corre la app
python app.py
```

Abre en el navegador: **http://localhost:5000**

Desde el celular (misma WiFi): **http://IP-de-tu-PC:5000**
Para saber tu IP en Windows: `ipconfig` — busca IPv4.

## Qué hace

- Subir varios archivos a la vez: fotos, videos, música, documentos
- Filtros: Todo / Fotos / Videos / Música / Documentos / Otros
- Buscador por nombre
- Ver fotos, reproducir video y música sin salir de la página
- Ver PDF y archivos de texto (TXT) directamente en la página, sin descargarlos; los demás documentos (Word, Excel, etc.) se descargan porque el navegador no los puede mostrar solo
- Favoritos: marca cualquier archivo con ★, cada usuario tiene sus propios favoritos, y filtrar por ⭐ Favoritos
- Ordenar por más recientes, nombre A-Z, más grandes o más pequeños
- Arrastrar y soltar archivos sobre la zona de subida para subirlos más rápido
- Importar por enlace: pega un enlace directo a un MP3, foto o PDF y se descarga y se guarda en tu archivo (límite 100 MB, sin YouTube ni páginas web)
- En la portada se ve cuánto espacio llevas usado en tus archivos
- En música: botones Aleatorio y Repetir en la lista y en toda tu música
- Descargar y eliminar archivos
- Listas de reproducción: crea listas, agrega canciones y quítalas cuando quieras
- Reproducción continua: al terminar una canción suena la siguiente sola, en una lista o en el filtro de Música

## Cuentas

Cada persona se registra con nombre, correo y contraseña (mínimo 6 caracteres) e inicia sesión para entrar. **Cada quien ve solo sus archivos y sus listas**: nadie ve ni puede borrar lo de otro.

- La **primera cuenta** que se registra es la del **administrador**. Si ya tenías archivos subidos antes de las cuentas, quedan como suyos.
- El administrador tiene **Administrar usuarios** arriba: ve quiénes usan la app y puede eliminar a un usuario (se borran también todos sus archivos y sus listas). No puede eliminarse a sí mismo.
- Si entras sin sesión, la app te manda a iniciar sesión.

Las contraseñas se guardan con hash (nunca en texto claro).

## Compartir archivos

Cada archivo es privado por defecto: solo lo ve su dueño.

- Al subir, marca **"Compartir con todos los usuarios"** si quieres que los demás lo vean, lo escuchen, lo vean o lo descarguen.
- En cada tarjeta de un archivo tuyo tienes el botón **Compartir / Dejar de compartir** para cambiarlo cuando quieras.
- Los archivos compartidos de otros se ven con el nombre de quién los subió ("De ... · Compartido contigo") y se pueden agregar a tus propias listas de música.
- Solo el dueño puede eliminar su archivo o cambiar si se comparte. Los archivos viejos, de antes de esta función, quedan privados.

## Para ponerla en internet

Con el plan gratis de **PythonAnywhere** (sin gastar dinero):

1. Sube el código a GitHub y clónalo en PythonAnywhere (o sube los archivos con la pestaña Files).
2. Crea un virtualenv e instala las dependencias:
   ```bash
   mkvirtualenv mi-archivo --python=/usr/bin/python3.10
   pip install -r requirements.txt
   ```
3. En la pestaña **Web**, crea una app Flask y edita el **archivo WSGI** para que apunte a este proyecto, con esta línea:
   ```python
   from wsgi import application
   ```
4. En la misma pestaña Web, agrega la variable de entorno **SECRET_KEY** con una clave larga y secreta (inventada por ti). Sin ella las sesiones usan la clave local y no son seguras.
5. Recarga la app.

La app en internet **empieza vacía**: los archivos de tu PC no se suben solos. Si quieres tu música ahí, súbela de nuevo desde la página. El plan gratis tiene poco espacio y la app se duerme si nadie la usa un rato (tarda unos segundos en despertar).

## Dónde se guardan las cosas

- Archivos: carpeta `uploads/`
- Datos (nombre, tipo, tamaño, fecha): `archivo.db` (SQLite)

Esos dos no se suben a GitHub: son tus archivos personales, quedan solo en tu PC.

## Stack

Python + Flask + SQLite + HTML/CSS. Sin frameworks raros, para aprender y modificar fácil en VS Code.
