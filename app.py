"""
Mi Archivo - tu biblioteca personal en local.
Guarda fotos, videos, música y documentos en tu PC
y míralos / escúchalos desde el navegador, sin suscripciones.

Listas de reproducción: crea listas, agrega canciones
y al terminar una suena la siguiente sola.

Cuentas: cada persona se registra, inicia sesión y ve
sus archivos y sus listas, más los archivos que otros
usuarios marcaron como compartidos. Solo el dueño
puede eliminar un archivo o cambiar si se comparte.
El primer usuario registrado es el administrador y
hereda los archivos que ya existían sin dueño.

Para correrla:
    pip install -r requirements.txt
    python app.py

Luego abre http://localhost:5000
Desde el celular (misma WiFi): http://<IP-de-tu-PC>:5000

En internet (PythonAnywhere): ver wsgi.py y el README.
"""
import ipaddress
import os
import re
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, send_from_directory, flash, session, abort
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
DATABASE = os.path.join(BASE_DIR, "archivo.db")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024 * 1024  # 1 GB por archivo
# En producción se pone con la variable de entorno SECRET_KEY.
# El valor de aquí es solo el fallback para uso local.
app.secret_key = os.environ.get("SECRET_KEY", "mi-archivo-local")

EXTENSIONES = {
    "foto": {"jpg", "jpeg", "png", "gif", "webp", "heic"},
    "video": {"mp4", "mov", "webm", "mkv", "avi"},
    "musica": {"mp3", "wav", "flac", "ogg", "m4a"},
    "documento": {"pdf", "doc", "docx", "txt", "xls", "xlsx", "ppt", "pptx", "zip", "rar"},
}

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def detectar_tipo(nombre):
    ext = nombre.rsplit(".", 1)[-1].lower() if "." in nombre else ""
    for tipo, exts in EXTENSIONES.items():
        if ext in exts:
            return tipo
    return "otro"


# --- Importar por enlace directo ---
# Solo enlaces directos a un archivo (por ejemplo un MP3 de Pixabay
# Music o Jamendo). No se aceptan páginas web ni YouTube: bajar de
# YouTube va contra sus reglas y esos enlaces no son archivos directos.
LIMITE_IMPORTAR = 100 * 1024 * 1024  # 100 MB por importación
DOMINIOS_BLOQUEADOS = {
    "youtube.com", "www.youtube.com", "m.youtube.com",
    "music.youtube.com", "youtu.be", "www.youtu.be",
}
EXTENSIONES_POR_CONTENT_TYPE = {
    "audio/mpeg": "mp3", "audio/mp3": "mp3", "audio/wav": "wav",
    "audio/x-wav": "wav", "audio/flac": "flac", "audio/ogg": "ogg",
    "audio/mp4": "m4a", "audio/x-m4a": "m4a",
    "image/jpeg": "jpg", "image/png": "png", "image/gif": "gif",
    "image/webp": "webp", "video/mp4": "mp4", "video/webm": "webm",
    "application/pdf": "pdf", "text/plain": "txt",
}
EXTENSIONES_PERMITIDAS = set().union(*EXTENSIONES.values())


def _validar_url_importacion(url):
    """Revisa esquema, dominio y que no sea una dirección interna.
    Devuelve el resultado de urlparse o lanza ValueError con el motivo."""
    url = (url or "").strip()
    if not url:
        raise ValueError("Pega un enlace.")
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("El enlace debe empezar con http:// o https://")
    host = (parsed.hostname or "").lower()
    if not host:
        raise ValueError("Ese enlace no tiene un dominio válido.")
    if host in DOMINIOS_BLOQUEADOS or host.endswith(".youtube.com"):
        raise ValueError(
            "Los enlaces de YouTube no se pueden importar. "
            "Usa un enlace directo a un archivo MP3, por ejemplo de Pixabay Music o Jamendo."
        )
    if host in ("localhost",) or host.endswith(".localhost"):
        raise ValueError("No se pueden importar enlaces locales.")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ValueError("No se pueden importar enlaces a direcciones internas.")
    except ValueError as e:
        # Si el mensaje es el nuestro, se propaga; si no es una IP,
        # ip_address lanza ValueError y se ignora (es un dominio normal).
        if "No se pueden importar" in str(e):
            raise
    return parsed


def _extension_desde_url_o_tipo(parsed, content_type):
    ext = ""
    base = os.path.basename(parsed.path or "")
    if "." in base:
        posible = base.rsplit(".", 1)[-1].lower()
        if posible in EXTENSIONES_PERMITIDAS:
            ext = posible
    if not ext and content_type:
        tipo = content_type.split(";")[0].strip().lower()
        ext = EXTENSIONES_POR_CONTENT_TYPE.get(tipo, "")
    return ext


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def _tiene_columna(conn, tabla, columna):
    filas = conn.execute(f"PRAGMA table_info({tabla})").fetchall()
    return any(f["name"] == columna for f in filas)


def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            es_admin INTEGER NOT NULL DEFAULT 0,
            fecha TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS archivos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre_original TEXT NOT NULL,
            nombre_guardado TEXT NOT NULL,
            tipo TEXT NOT NULL,
            tamano INTEGER NOT NULL,
            fecha TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS playlists (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            fecha TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS playlist_items (
            playlist_id INTEGER NOT NULL,
            archivo_id INTEGER NOT NULL,
            orden INTEGER NOT NULL,
            PRIMARY KEY (playlist_id, archivo_id)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS favoritos (
            usuario_id INTEGER NOT NULL,
            archivo_id INTEGER NOT NULL,
            PRIMARY KEY (usuario_id, archivo_id)
        )
    """)
    # Migración: las bases viejas no tienen usuario_id. Se agrega
    # solo si falta; las filas viejas quedan con NULL hasta que el
    # primer usuario se registra y las adopta.
    if not _tiene_columna(conn, "archivos", "usuario_id"):
        conn.execute("ALTER TABLE archivos ADD COLUMN usuario_id INTEGER")
    if not _tiene_columna(conn, "playlists", "usuario_id"):
        conn.execute("ALTER TABLE playlists ADD COLUMN usuario_id INTEGER")
    # Archivos compartidos: 1 = lo ven todos los usuarios, 0 = solo el dueño.
    # Las bases viejas no tienen la columna; se agrega solo si falta.
    if not _tiene_columna(conn, "archivos", "compartido"):
        conn.execute("ALTER TABLE archivos ADD COLUMN compartido INTEGER NOT NULL DEFAULT 0")
    conn.commit()
    conn.close()


init_db()


def tamano_legible(n):
    for unidad in ["B", "KB", "MB", "GB"]:
        if n < 1024:
            return f"{n:.1f} {unidad}" if unidad != "B" else f"{n} B"
        n /= 1024
    return f"{n:.1f} TB"


# --- Sesión ---

def usuario_actual():
    uid = session.get("usuario_id")
    if not uid:
        return None
    conn = get_db()
    usuario = conn.execute("SELECT * FROM usuarios WHERE id = ?", (uid,)).fetchone()
    conn.close()
    return usuario


def login_requerido(f):
    @wraps(f)
    def decorada(*args, **kwargs):
        if not usuario_actual():
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorada


@app.before_request
def exigir_sesion():
    # Rutas públicas: acceso, registro y archivos estáticos.
    # Todo lo demás exige sesión con un usuario que exista:
    # si la sesión quedó con un usuario eliminado, se limpia
    # y se manda a iniciar sesión en vez de romper con un 500.
    if request.endpoint in ("login", "registro", "static"):
        return
    if request.endpoint is None:
        return redirect(url_for("login"))
    if not usuario_actual():
        session.clear()
        return redirect(url_for("login"))


# --- Acceso y registro ---

@app.route("/registro", methods=["GET", "POST"])
def registro():
    if usuario_actual():
        return redirect(url_for("index"))
    session.pop("usuario_id", None)  # sesión obsoleta (usuario eliminado)
    if request.method == "POST":
        nombre = (request.form.get("nombre") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        contrasena = request.form.get("contrasena") or ""
        if not nombre:
            flash("Escribe tu nombre.")
        elif not EMAIL_RE.match(email):
            flash("Escribe un correo válido.")
        elif len(contrasena) < 6:
            flash("La contraseña debe tener al menos 6 caracteres.")
        else:
            conn = get_db()
            existe = conn.execute("SELECT 1 FROM usuarios WHERE email = ?", (email,)).fetchone()
            if existe:
                conn.close()
                flash("Ese correo ya tiene cuenta. Inicia sesión.")
                return render_template("registro.html")
            total = conn.execute("SELECT COUNT(*) AS n FROM usuarios").fetchone()["n"]
            es_admin = 1 if total == 0 else 0
            cur = conn.execute(
                "INSERT INTO usuarios (nombre, email, password_hash, es_admin, fecha) VALUES (?, ?, ?, ?, ?)",
                (nombre, email, generate_password_hash(contrasena), es_admin,
                 datetime.now().strftime("%Y-%m-%d %H:%M")),
            )
            nuevo_id = cur.lastrowid
            if es_admin:
                # El primer usuario es el dueño: hereda los archivos
                # y listas que ya existían sin usuario.
                conn.execute("UPDATE archivos SET usuario_id = ? WHERE usuario_id IS NULL", (nuevo_id,))
                conn.execute("UPDATE playlists SET usuario_id = ? WHERE usuario_id IS NULL", (nuevo_id,))
            conn.commit()
            conn.close()
            session["usuario_id"] = nuevo_id
            if es_admin:
                flash(f"Bienvenido, {nombre}. Eres el administrador.")
            else:
                flash(f"Bienvenido, {nombre}. Tu archivo es solo tuyo.")
            return redirect(url_for("index"))
    return render_template("registro.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if usuario_actual():
        return redirect(url_for("index"))
    session.pop("usuario_id", None)  # sesión obsoleta (usuario eliminado)
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        contrasena = request.form.get("contrasena") or ""
        conn = get_db()
        usuario = conn.execute("SELECT * FROM usuarios WHERE email = ?", (email,)).fetchone()
        conn.close()
        if not usuario or not check_password_hash(usuario["password_hash"], contrasena):
            flash("Correo o contraseña incorrectos.")
            return render_template("login.html")
        session["usuario_id"] = usuario["id"]
        flash(f"Qué bueno verte, {usuario['nombre']}.")
        return redirect(url_for("index"))
    return render_template("login.html")


@app.route("/salir")
def salir():
    session.clear()
    flash("Sesión cerrada.")
    return redirect(url_for("login"))


# --- Página principal (solo lo del usuario actual) ---

@app.route("/")
def index():
    usuario = usuario_actual()
    if not usuario:
        return redirect(url_for("login"))
    uid = usuario["id"]
    filtro = request.args.get("filtro", "todos")
    q = request.args.get("q", "").strip()
    playlist_id = request.args.get("playlist", type=int)
    orden = request.args.get("orden", "recientes")
    if orden not in ("recientes", "nombre", "tamano_desc", "tamano_asc"):
        orden = "recientes"
    orden_sql = {
        "recientes": "a.fecha DESC, a.id DESC",
        "nombre": "a.nombre_original COLLATE NOCASE ASC",
        "tamano_desc": "a.tamano DESC",
        "tamano_asc": "a.tamano ASC",
    }[orden]

    conn = get_db()
    playlists = conn.execute(
        """SELECT p.*, COUNT(i.archivo_id) AS total
           FROM playlists p
           LEFT JOIN playlist_items i ON i.playlist_id = p.id
           WHERE p.usuario_id = ?
           GROUP BY p.id ORDER BY p.id DESC""",
        (uid,),
    ).fetchall()

    playlist_actual = None
    if playlist_id:
        playlist_actual = conn.execute(
            "SELECT * FROM playlists WHERE id = ? AND usuario_id = ?",
            (playlist_id, uid),
        ).fetchone()
        if not playlist_actual:
            conn.close()
            return redirect(url_for("index"))
        archivos = conn.execute(
            """SELECT a.*, u.nombre AS dueno_nombre,
               (f.archivo_id IS NOT NULL) AS es_favorito FROM archivos a
               LEFT JOIN usuarios u ON u.id = a.usuario_id
               LEFT JOIN favoritos f ON f.archivo_id = a.id AND f.usuario_id = ?
               JOIN playlist_items i ON i.archivo_id = a.id
               WHERE i.playlist_id = ? AND (a.usuario_id = ? OR a.compartido = 1)
               ORDER BY i.orden ASC""",
            (uid, playlist_id, uid),
        ).fetchall()
    elif q:
        archivos = conn.execute(
            f"""SELECT a.*, u.nombre AS dueno_nombre,
               (f.archivo_id IS NOT NULL) AS es_favorito FROM archivos a
               LEFT JOIN usuarios u ON u.id = a.usuario_id
               LEFT JOIN favoritos f ON f.archivo_id = a.id AND f.usuario_id = ?
               WHERE (a.usuario_id = ? OR a.compartido = 1)
               AND a.nombre_original LIKE ? ORDER BY {orden_sql}""",
            (uid, uid, f"%{q}%"),
        ).fetchall()
    else:
        solo_fav = "AND f.archivo_id IS NOT NULL" if filtro == "favoritos" else ""
        archivos = conn.execute(
            f"""SELECT a.*, u.nombre AS dueno_nombre,
               (f.archivo_id IS NOT NULL) AS es_favorito FROM archivos a
               LEFT JOIN usuarios u ON u.id = a.usuario_id
               LEFT JOIN favoritos f ON f.archivo_id = a.id AND f.usuario_id = ?
               WHERE (a.usuario_id = ? OR a.compartido = 1) {solo_fav}
               ORDER BY {orden_sql}""", (uid, uid)
        ).fetchall()

    total = conn.execute(
        "SELECT COUNT(*) AS n FROM archivos WHERE usuario_id = ? OR compartido = 1", (uid,)
    ).fetchone()["n"]
    total_musica = conn.execute(
        "SELECT COUNT(*) AS n FROM archivos WHERE (usuario_id = ? OR compartido = 1) AND tipo = 'musica'",
        (uid,),
    ).fetchone()["n"]
    total_tamano = conn.execute(
        "SELECT COALESCE(SUM(tamano), 0) AS n FROM archivos WHERE usuario_id = ?", (uid,)
    ).fetchone()["n"]
    total_favoritos = conn.execute(
        "SELECT COUNT(*) AS n FROM favoritos WHERE usuario_id = ?", (uid,)
    ).fetchone()["n"]
    conn.close()

    if not playlist_actual and filtro not in ("todos", "favoritos"):
        archivos = [a for a in archivos if a["tipo"] == filtro]

    return render_template(
        "index.html",
        archivos=archivos,
        filtro=filtro,
        q=q,
        orden=orden,
        playlists=playlists,
        playlist_actual=playlist_actual,
        total=total,
        total_musica=total_musica,
        total_tamano=total_tamano,
        total_favoritos=total_favoritos,
        tamano_legible=tamano_legible,
        usuario=usuario,
    )


@app.route("/subir", methods=["POST"])
def subir():
    archivos = request.files.getlist("archivos")
    if not archivos or all(f.filename == "" for f in archivos):
        flash("Elige al menos un archivo para subir.")
        return redirect(url_for("index"))

    uid = session["usuario_id"]
    # Casilla "Compartir con todos" del formulario de subida.
    compartido = 1 if request.form.get("compartir") else 0
    conn = get_db()
    subidos = 0
    for f in archivos:
        if f.filename == "":
            continue
        original = secure_filename(f.filename)
        unico = f"{uuid.uuid4().hex[:8]}_{original}"
        ruta = os.path.join(app.config["UPLOAD_FOLDER"], unico)
        f.save(ruta)
        tamano = os.path.getsize(ruta)
        conn.execute(
            "INSERT INTO archivos (nombre_original, nombre_guardado, tipo, tamano, fecha, usuario_id, compartido) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (original, unico, detectar_tipo(original), tamano, datetime.now().strftime("%Y-%m-%d %H:%M"), uid, compartido),
        )
        subidos += 1
    conn.commit()
    conn.close()
    if compartido:
        flash(f"Se subieron {subidos} archivo(s) y se compartieron con todos.")
    else:
        flash(f"Se subieron {subidos} archivo(s). Solo tú los ves.")
    return redirect(url_for("index"))


@app.route("/importar-url", methods=["POST"])
def importar_url():
    url = (request.form.get("url") or "").strip()
    nombre_dado = (request.form.get("nombre") or "").strip()
    compartido = 1 if request.form.get("compartir") else 0
    uid = session["usuario_id"]
    try:
        parsed = _validar_url_importacion(url)
    except ValueError as e:
        flash(str(e))
        return redirect(url_for("index"))

    peticion = urllib.request.Request(url, headers={"User-Agent": "MiArchivo/1.0"})
    try:
        respuesta = urllib.request.urlopen(peticion, timeout=30)
    except (urllib.error.URLError, OSError, ValueError):
        flash("No se pudo descargar ese enlace. Revisa que sea un enlace directo a un archivo.")
        return redirect(url_for("index"))

    with respuesta:
        # Si el servidor redirigió a otro dominio, se vuelve a validar.
        try:
            _validar_url_importacion(respuesta.geturl())
        except ValueError as e:
            flash(str(e))
            return redirect(url_for("index"))
        content_type = respuesta.headers.get("Content-Type", "")
        if content_type.split(";")[0].strip().lower() in ("text/html", "application/xhtml+xml"):
            flash("Ese enlace es una página web, no un archivo directo. Usa el enlace directo al MP3.")
            return redirect(url_for("index"))
        largo = respuesta.headers.get("Content-Length")
        if largo is not None:
            try:
                if int(largo) > LIMITE_IMPORTAR:
                    flash("Ese archivo pesa más de 100 MB, no se puede importar.")
                    return redirect(url_for("index"))
            except ValueError:
                pass
        ext = _extension_desde_url_o_tipo(
            urllib.parse.urlparse(respuesta.geturl()), content_type
        )
        if not ext:
            flash("No se pudo saber qué tipo de archivo es. Usa un enlace que termine en .mp3, .jpg, .pdf, etc.")
            return redirect(url_for("index"))
        base_url = secure_filename(os.path.basename(urllib.parse.urlparse(respuesta.geturl()).path or ""))
        if nombre_dado:
            original = secure_filename(nombre_dado)
            if "." not in original:
                original = f"{original}.{ext}"
        elif base_url:
            original = base_url
            if not original.lower().endswith(f".{ext}"):
                original = f"{original}.{ext}"
        else:
            original = f"archivo.{ext}"
        unico = f"{uuid.uuid4().hex[:8]}_{original}"
        ruta = os.path.join(app.config["UPLOAD_FOLDER"], unico)
        tamano = 0
        try:
            with open(ruta, "wb") as destino:
                while True:
                    trozo = respuesta.read(8192)
                    if not trozo:
                        break
                    tamano += len(trozo)
                    if tamano > LIMITE_IMPORTAR:
                        raise ValueError("demasiado grande")
                    destino.write(trozo)
        except (OSError, ValueError):
            if os.path.exists(ruta):
                os.remove(ruta)
            flash("Ese archivo pesa más de 100 MB, no se puede importar.")
            return redirect(url_for("index"))
        if tamano == 0:
            os.remove(ruta)
            flash("Ese enlace no trajo ningún archivo.")
            return redirect(url_for("index"))

    conn = get_db()
    conn.execute(
        "INSERT INTO archivos (nombre_original, nombre_guardado, tipo, tamano, fecha, usuario_id, compartido) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (original, unico, detectar_tipo(original), tamano, datetime.now().strftime("%Y-%m-%d %H:%M"), uid, compartido),
    )
    conn.commit()
    conn.close()
    if compartido:
        flash(f"Se importó “{original}” y se compartió con todos.")
    else:
        flash(f"Se importó “{original}”. Ya quedó guardado en tu archivo.")
    return redirect(url_for("index"))


@app.route("/archivos/<nombre>")
def servir_archivo(nombre):
    conn = get_db()
    # Se puede ver/descargar/reproducir si es propio o está compartido.
    propio = conn.execute(
        "SELECT 1 FROM archivos WHERE nombre_guardado = ? AND (usuario_id = ? OR compartido = 1)",
        (nombre, session.get("usuario_id")),
    ).fetchone()
    conn.close()
    if not propio:
        abort(404)
    return send_from_directory(app.config["UPLOAD_FOLDER"], nombre)


@app.route("/compartir/<int:id>", methods=["POST"])
def compartir(id):
    # Solo el dueño puede cambiar si su archivo se comparte.
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM archivos WHERE id = ? AND usuario_id = ?",
        (id, session["usuario_id"]),
    ).fetchone()
    if not row:
        conn.close()
        flash("No se encontró ese archivo.")
        return redirect(url_for("index"))
    nuevo = 0 if row["compartido"] else 1
    conn.execute("UPDATE archivos SET compartido = ? WHERE id = ?", (nuevo, id))
    conn.commit()
    conn.close()
    if nuevo:
        flash(f"“{row['nombre_original']}” ahora lo ven todos los usuarios.")
    else:
        flash(f"“{row['nombre_original']}” ya no se comparte. Solo tú lo ves.")
    return redirect(request.form.get("next") or url_for("index"))


@app.route("/favorito/<int:id>", methods=["POST"])
def favorito(id):
    # Cada usuario marca sus propios favoritos, también en
    # archivos compartidos de otros. No cambia nada para los demás.
    uid = session["usuario_id"]
    conn = get_db()
    visible = conn.execute(
        "SELECT nombre_original FROM archivos WHERE id = ? AND (usuario_id = ? OR compartido = 1)",
        (id, uid),
    ).fetchone()
    if not visible:
        conn.close()
        flash("No se encontró ese archivo.")
        return redirect(url_for("index"))
    ya = conn.execute(
        "SELECT 1 FROM favoritos WHERE usuario_id = ? AND archivo_id = ?", (uid, id)
    ).fetchone()
    if ya:
        conn.execute("DELETE FROM favoritos WHERE usuario_id = ? AND archivo_id = ?", (uid, id))
        flash(f"“{visible['nombre_original']}” ya no es favorito.")
    else:
        conn.execute("INSERT INTO favoritos (usuario_id, archivo_id) VALUES (?, ?)", (uid, id))
        flash(f"“{visible['nombre_original']}” marcado como favorito.")
    conn.commit()
    conn.close()
    return redirect(request.form.get("next") or url_for("index"))


@app.route("/eliminar/<int:id>", methods=["POST"])
def eliminar(id):
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM archivos WHERE id = ? AND usuario_id = ?",
        (id, session["usuario_id"]),
    ).fetchone()
    if not row:
        conn.close()
        flash("No se encontró ese archivo.")
        return redirect(url_for("index"))
    ruta = os.path.join(app.config["UPLOAD_FOLDER"], row["nombre_guardado"])
    if os.path.exists(ruta):
        os.remove(ruta)
    conn.execute("DELETE FROM playlist_items WHERE archivo_id = ?", (id,))
    conn.execute("DELETE FROM favoritos WHERE archivo_id = ?", (id,))
    conn.execute("DELETE FROM archivos WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    flash(f"Se eliminó {row['nombre_original']}.")
    return redirect(request.form.get("next") or url_for("index"))


# --- Listas de reproducción ---

@app.route("/playlists/crear", methods=["POST"])
def crear_playlist():
    nombre = (request.form.get("nombre") or "").strip()
    if not nombre:
        flash("Ponle un nombre a la lista.")
        return redirect(url_for("index"))
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO playlists (nombre, fecha, usuario_id) VALUES (?, ?, ?)",
        (nombre, datetime.now().strftime("%Y-%m-%d %H:%M"), session["usuario_id"]),
    )
    conn.commit()
    playlist_id = cur.lastrowid
    conn.close()
    flash(f"Lista “{nombre}” creada. Ahora agrega canciones.")
    return redirect(url_for("index", playlist=playlist_id))


@app.route("/playlists/agregar", methods=["POST"])
def agregar_a_playlist():
    playlist_id = request.form.get("playlist_id", type=int)
    archivo_id = request.form.get("archivo_id", type=int)
    siguiente = request.form.get("next") or url_for("index")
    if not playlist_id or not archivo_id:
        flash("Elige una lista para agregar la canción.")
        return redirect(siguiente)
    uid = session["usuario_id"]
    conn = get_db()
    lista = conn.execute(
        "SELECT 1 FROM playlists WHERE id = ? AND usuario_id = ?", (playlist_id, uid)
    ).fetchone()
    if not lista:
        conn.close()
        flash("Esa lista no es tuya.")
        return redirect(siguiente)
    existe = conn.execute(
        "SELECT 1 FROM archivos WHERE id = ? AND (usuario_id = ? OR compartido = 1) AND tipo = 'musica'",
        (archivo_id, uid),
    ).fetchone()
    if not existe:
        conn.close()
        flash("Solo se pueden agregar canciones a una lista.")
        return redirect(siguiente)
    ultimo = conn.execute(
        "SELECT COALESCE(MAX(orden), 0) AS m FROM playlist_items WHERE playlist_id = ?",
        (playlist_id,),
    ).fetchone()["m"]
    conn.execute(
        "INSERT OR IGNORE INTO playlist_items (playlist_id, archivo_id, orden) VALUES (?, ?, ?)",
        (playlist_id, archivo_id, ultimo + 1),
    )
    conn.commit()
    nombre = conn.execute(
        "SELECT nombre FROM playlists WHERE id = ?", (playlist_id,)
    ).fetchone()
    conn.close()
    flash(f"Canción agregada a “{nombre['nombre']}”." if nombre else "Canción agregada.")
    return redirect(siguiente)


@app.route("/playlists/<int:playlist_id>/quitar/<int:archivo_id>", methods=["POST"])
def quitar_de_playlist(playlist_id, archivo_id):
    conn = get_db()
    lista = conn.execute(
        "SELECT 1 FROM playlists WHERE id = ? AND usuario_id = ?",
        (playlist_id, session["usuario_id"]),
    ).fetchone()
    if not lista:
        conn.close()
        flash("Esa lista no es tuya.")
        return redirect(url_for("index"))
    conn.execute(
        "DELETE FROM playlist_items WHERE playlist_id = ? AND archivo_id = ?",
        (playlist_id, archivo_id),
    )
    conn.commit()
    conn.close()
    return redirect(url_for("index", playlist=playlist_id))


@app.route("/playlists/<int:playlist_id>/eliminar", methods=["POST"])
def eliminar_playlist(playlist_id):
    conn = get_db()
    row = conn.execute(
        "SELECT nombre FROM playlists WHERE id = ? AND usuario_id = ?",
        (playlist_id, session["usuario_id"]),
    ).fetchone()
    if not row:
        conn.close()
        flash("Esa lista no es tuya.")
        return redirect(url_for("index"))
    conn.execute("DELETE FROM playlist_items WHERE playlist_id = ?", (playlist_id,))
    conn.execute("DELETE FROM playlists WHERE id = ?", (playlist_id,))
    conn.commit()
    conn.close()
    flash(f"Se eliminó la lista “{row['nombre']}”. Las canciones siguen en tu archivo.")
    return redirect(url_for("index"))


# --- Administración (solo el primer usuario) ---

@app.route("/admin")
def admin():
    usuario = usuario_actual()
    if not usuario or not usuario["es_admin"]:
        flash("Solo el administrador puede entrar ahí.")
        return redirect(url_for("index"))
    conn = get_db()
    usuarios = conn.execute(
        "SELECT id, nombre, email, es_admin, fecha FROM usuarios ORDER BY id ASC"
    ).fetchall()
    conn.close()
    return render_template("admin.html", usuarios=usuarios, usuario=usuario)


@app.route("/admin/eliminar/<int:usuario_id>", methods=["POST"])
def admin_eliminar_usuario(usuario_id):
    usuario = usuario_actual()
    if not usuario or not usuario["es_admin"]:
        flash("Solo el administrador puede entrar ahí.")
        return redirect(url_for("index"))
    if usuario_id == usuario["id"]:
        flash("No puedes eliminarte a ti mismo.")
        return redirect(url_for("admin"))
    conn = get_db()
    victima = conn.execute("SELECT * FROM usuarios WHERE id = ?", (usuario_id,)).fetchone()
    if not victima:
        conn.close()
        flash("Ese usuario no existe.")
        return redirect(url_for("admin"))
    for a in conn.execute(
        "SELECT nombre_guardado FROM archivos WHERE usuario_id = ?", (usuario_id,)
    ).fetchall():
        ruta = os.path.join(app.config["UPLOAD_FOLDER"], a["nombre_guardado"])
        if os.path.exists(ruta):
            os.remove(ruta)
    conn.execute(
        "DELETE FROM playlist_items WHERE playlist_id IN (SELECT id FROM playlists WHERE usuario_id = ?)",
        (usuario_id,),
    )
    conn.execute(
        "DELETE FROM playlist_items WHERE archivo_id IN (SELECT id FROM archivos WHERE usuario_id = ?)",
        (usuario_id,),
    )
    conn.execute(
        "DELETE FROM favoritos WHERE archivo_id IN (SELECT id FROM archivos WHERE usuario_id = ?)",
        (usuario_id,),
    )
    conn.execute("DELETE FROM favoritos WHERE usuario_id = ?", (usuario_id,))
    conn.execute("DELETE FROM archivos WHERE usuario_id = ?", (usuario_id,))
    conn.execute("DELETE FROM playlists WHERE usuario_id = ?", (usuario_id,))
    conn.execute("DELETE FROM usuarios WHERE id = ?", (usuario_id,))
    conn.commit()
    conn.close()
    flash(f"Se eliminó a {victima['nombre']} y todos sus archivos.")
    return redirect(url_for("admin"))


if __name__ == "__main__":
    print("Mi Archivo corriendo en http://localhost:5000")
    print("Desde el celular (misma WiFi): http://<IP-de-tu-PC>:5000")
    app.run(host="0.0.0.0", port=5000, debug=os.environ.get("FLASK_DEBUG") == "1")
