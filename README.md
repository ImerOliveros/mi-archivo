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
- Descargar y eliminar archivos
- Listas de reproducción: crea listas, agrega canciones y quítalas cuando quieras
- Reproducción continua: al terminar una canción suena la siguiente sola, en una lista o en el filtro de Música

## Dónde se guardan las cosas

- Archivos: carpeta `uploads/`
- Datos (nombre, tipo, tamaño, fecha): `archivo.db` (SQLite)

Esos dos no se suben a GitHub: son tus archivos personales, quedan solo en tu PC.

## Stack

Python + Flask + SQLite + HTML/CSS. Sin frameworks raros, para aprender y modificar fácil en VS Code.
