"""
Mi Archivo - tu biblioteca personal en local.
Guarda fotos, videos, música y documentos en tu PC
y míralos / escúchalos desde el navegador, sin suscripciones.

Para correrla:
    pip install -r requirements.txt
    python app.py

Luego abre http://localhost:5000
Desde el celular (misma WiFi): http://<IP-de-tu-PC>:5000
"""
import os
import sqlite3
import uuid
from datetime import datetime

from flask import Flask, render_template, request, redirect, url_for, send_from_directory, flash
from werkzeug.utils import secure_filename

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
DATABASE = os.path.join(BASE_DIR, "archivo.db")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024 * 1024  # 1 GB por archivo
app.secret_key = "mi-archivo-local"  # solo para mensajes flash, app local

EXTENSIONES = {
    "foto": {"jpg", "jpeg", "png", "gif", "webp", "heic"},
    "video": {"mp4", "mov", "webm", "mkv", "avi"},
    "musica": {"mp3", "wav", "flac", "ogg", "m4a"},
    "documento": {"pdf", "doc", "docx", "txt", "xls", "xlsx", "ppt", "pptx", "zip", "rar"},
}


def detectar_tipo(nombre):
    ext = nombre.rsplit(".", 1)[-1].lower() if "." in nombre else ""
    for tipo, exts in EXTENSIONES.items():
        if ext in exts:
            return tipo
    return "otro"


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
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
    conn.commit()
    conn.close()


init_db()


def tamano_legible(n):
    for unidad in ["B", "KB", "MB", "GB"]:
        if n < 1024:
            return f"{n:.1f} {unidad}" if unidad != "B" else f"{n} B"
        n /= 1024
    return f"{n:.1f} TB"


@app.route("/")
def index():
    filtro = request.args.get("filtro", "todos")
    q = request.args.get("q", "").strip()

    conn = get_db()
    if q:
        archivos = conn.execute(
            "SELECT * FROM archivos WHERE nombre_original LIKE ? ORDER BY fecha DESC",
            (f"%{q}%",),
        ).fetchall()
    else:
        archivos = conn.execute("SELECT * FROM archivos ORDER BY fecha DESC").fetchall()
    conn.close()

    if filtro != "todos":
        archivos = [a for a in archivos if a["tipo"] == filtro]

    # Contadores por tipo
    conteo = {"todos": len(archivos)}
    return render_template(
        "index.html",
        archivos=archivos,
        filtro=filtro,
        q=q,
        tamano_legible=tamano_legible,
    )


@app.route("/subir", methods=["POST"])
def subir():
    archivos = request.files.getlist("archivos")
    if not archivos or all(f.filename == "" for f in archivos):
        flash("Elige al menos un archivo para subir.")
        return redirect(url_for("index"))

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
            "INSERT INTO archivos (nombre_original, nombre_guardado, tipo, tamano, fecha) VALUES (?, ?, ?, ?, ?)",
            (original, unico, detectar_tipo(original), tamano, datetime.now().strftime("%Y-%m-%d %H:%M")),
        )
        subidos += 1
    conn.commit()
    conn.close()
    flash(f"Se subieron {subidos} archivo(s).")
    return redirect(url_for("index"))


@app.route("/archivos/<nombre>")
def servir_archivo(nombre):
    return send_from_directory(app.config["UPLOAD_FOLDER"], nombre)


@app.route("/eliminar/<int:id>", methods=["POST"])
def eliminar(id):
    conn = get_db()
    row = conn.execute("SELECT * FROM archivos WHERE id = ?", (id,)).fetchone()
    if row:
        ruta = os.path.join(app.config["UPLOAD_FOLDER"], row["nombre_guardado"])
        if os.path.exists(ruta):
            os.remove(ruta)
        conn.execute("DELETE FROM archivos WHERE id = ?", (id,))
        conn.commit()
        flash(f"Se eliminó {row['nombre_original']}.")
    conn.close()
    return redirect(url_for("index"))


if __name__ == "__main__":
    print("Mi Archivo corriendo en http://localhost:5000")
    print("Desde el celular (misma WiFi): http://<IP-de-tu-PC>:5000")
    app.run(host="0.0.0.0", port=5000, debug=True)
