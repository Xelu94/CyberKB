from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from database import get_db
from pathlib import Path
from models import Note
import os
import uuid
import document_parser as parser
import progreso  # progreso en vivo del pipeline de agentes (lo lee GET /api/progress)

from layers.routers_functions import AnalyzeIn, _note_dict, _runtime_dir

# Cadena de agentes del Editor (Escritor -> Agrupador -> Agente-BBDD -> Obsi).
# main.py deja las carpetas de los agentes en sys.path al arrancar, antes de
# importar este router, asi que estos imports resuelven.
from escritor import _procesar as _escritor_procesar, MSG_VACIO
from agrupador import _procesar as _agrupador_procesar, ResumenEscritor


router = APIRouter()


RUNTIME_DIR = _runtime_dir()
UPLOAD_DIR = RUNTIME_DIR / os.getenv("UPLOAD_DIR", "uploads")
UPLOAD_DIR.mkdir(exist_ok=True)


@router.get("/api/progress")
def get_progress():
    """Paso actual del pipeline de agentes, para que el frontend lo pinte en vivo.
    Se sirve en paralelo a la peticion larga (los endpoints del pipeline son `def`
    sincronos y corren en el threadpool, asi que el event loop queda libre)."""
    return progreso.get()


def _respuesta_cancelado():
    """409 con `cancelado: true`: el frontend lo distingue de "ya hay un proceso
    en curso" (también 409) y vuelve al estado inicial con un aviso."""
    return JSONResponse(status_code=409, content={"detail": progreso.MSG_CANCELADO, "cancelado": True})


@router.post("/api/cancel")
def cancelar_proceso():
    """Botón «Cancelar» del Editor, de «Subir doc» y de «Analizar»: pide parar la
    vuelta en curso. Responde enseguida; la petición larga que la lanzó es la que
    termina con 409 «cancelado» cuando el agente que está trabajando llega a su
    siguiente punto de corte y se han borrado los ficheros que la vuelta había
    creado. Desde Agente-BBDD (ya guardando) no se puede cancelar."""
    estado = progreso.solicitar_cancelacion()
    if estado == "sin_proceso":
        raise HTTPException(409, progreso.MSG_SIN_PROCESO)
    if estado == "guardando":
        return JSONResponse(status_code=409, content={"detail": progreso.MSG_GUARDANDO, "guardando": True})
    return {"cancelando": True}


@router.post("/api/analyze")
def analyze_text(data: AnalyzeIn, db: Session = Depends(get_db)):
    """Texto pegado directamente en el editor (sin fichero): va derecho a
    Agrupador, sin pasar por Escritor -- pensado para contenido corto y ya
    concreto (un comando, una CVE, una ficha), no para documentos largos que
    necesiten resumen previo."""
    resumen = ResumenEscritor(
        id=uuid.uuid4().hex,
        titulo=(data.title or "").strip() or "Sin titulo",
        resumen=data.text,
        source="app-analyze",
    )
    try:
        progreso.iniciar()
    except progreso.Ocupado:
        raise HTTPException(409, progreso.MSG_OCUPADO)
    cancelado = False
    try:
        resultado = _agrupador_procesar(resumen)
    except Exception:
        # Al cancelar, el agente corta con un error: no es un fallo, es lo pedido.
        if not progreso.cancelado():
            raise
    finally:
        cancelado = progreso.terminar()  # si se canceló, deshace todo lo hecho
    if cancelado:
        return _respuesta_cancelado()

    nota = None
    if resultado.get("bbdd_entregado"):
        nota = (
            db.query(Note)
            .filter(Note.title == resultado["titulo"])
            .order_by(Note.id.desc())
            .first()
        )

    return {"agrupador": resultado, "note": _note_dict(nota, full=True) if nota else None}


@router.post("/api/upload")
def upload_document(file: UploadFile = File(...), reprocesar: bool = Form(False),
                    db: Session = Depends(get_db)):
    """Documento subido desde el editor: va a Escritor, que encadena a Agrupador
    -> Agente-BBDD -> Obsi. Sin auto_save: la cadena decide por si sola si guarda."""
    ext = Path(file.filename).suffix.lower()
    if ext not in (".pdf", ".odt", ".docx", ".html", ".htm", ".txt", ".md", ".log"):
        raise HTTPException(400, f"Unsupported file type: {ext}")

    # Antes de guardar o leer nada: si ya hay un proceso en marcha no se empieza.
    try:
        progreso.iniciar()
    except progreso.Ocupado:
        raise HTTPException(409, progreso.MSG_OCUPADO)
    cancelado = False
    try:
        # La copia solo hace falta para extraer el texto: se borra al acabar, como
        # hace el endpoint de subida del Escritor (antes se acumulaban en uploads/).
        dest = UPLOAD_DIR / f"{uuid.uuid4()}{ext}"
        try:
            # Con tope de tamaño, de descompresión y de páginas (S5).
            parser.guardar_subida(file.file, dest)
            text = parser.parse_file(str(dest), file.filename)
        except parser.DocumentoNoValido as e:
            raise HTTPException(413, str(e))
        finally:
            dest.unlink(missing_ok=True)
        if not text.strip():
            raise HTTPException(422, MSG_VACIO)
        # reprocesar: «Procesar de nuevo» desde el aviso de documento ya procesado.
        resultado = _escritor_procesar(text, "app", file.filename, reprocesar=reprocesar)
    except Exception:
        # Al cancelar, el agente corta con un error: no es un fallo, es lo pedido.
        if not progreso.cancelado():
            raise
    finally:
        cancelado = progreso.terminar()  # si se canceló, deshace todo lo hecho
    if cancelado:
        return _respuesta_cancelado()

    nota = None
    if resultado.get("agrupador_entregado"):
        nota = (
            db.query(Note)
            # Al reprocesar, la nota conserva su origen, que puede no ser este nombre.
            .filter(Note.title == resultado["titulo"],
                    Note.source_file == resultado.get("archivo_original", file.filename))
            .order_by(Note.id.desc())
            .first()
        )

    return {
        "filename": file.filename,
        "text_length": len(text),
        "escritor": resultado,
        "note": _note_dict(nota, full=True) if nota else None,
    }
