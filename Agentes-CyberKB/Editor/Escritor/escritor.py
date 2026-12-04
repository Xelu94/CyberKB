"""Agente Escritor de CyberKB.

Filtra y resume documentos de ciberseguridad. Expone dos entradas: una para ficheros
subidos desde la app y otra para texto enviado por el agente Cinefilo. El endpoint por
el que entra la peticion determina el origen.

Para engancharlo en main.py. El repositorio de agentes es hermano del de la app y su
nombre lleva guion, asi que no se puede importar como paquete:

    import sys
    from pathlib import Path
    sys.path.insert(0, str(
        Path(__file__).resolve().parent.parent / "Agentes-CyberKB" / "Editor" / "Escritor"
    ))
    from escritor import router as escritor_router
    app.include_router(escritor_router)
"""

from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from xml.sax.saxutils import escape

import anthropic
import httpx
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

import document_parser as parser

# Coste y presupuesto, comun a los agentes del Editor: vive en la carpeta de arriba.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import presupuesto  # noqa: E402
import procesados  # noqa: E402

BASE_DIR = Path(__file__).resolve().parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))

MODELO = CFG["modelo"]
LIMITES = CFG["limites"]
MENSAJES = CFG["mensajes"]

MIN_CARACTERES = LIMITES["min_caracteres_entrada"]
MAX_CARACTERES = LIMITES["max_caracteres_entrada"]
EXTENSIONES = tuple(LIMITES["extensiones"])
MSG_MIN_CARACTERES = MENSAJES["min_caracteres"]
MSG_MAX_CARACTERES = MENSAJES["max_caracteres"]
MSG_VACIO = MENSAJES["vacio"]
MSG_ERROR = MENSAJES["error"]
MSG_RECHAZO_AGRUPADOR = MENSAJES.get(
    "rechazo_agrupador", "El modelo rechazó este contenido tras varios intentos; vuelve a intentarlo."
)
# Cuelga de la carpeta del agente, no del directorio desde el que se arranque el
# proceso: asi los resumenes viven siempre junto al Escritor.
SALIDA_DIR = Path(os.getenv("ESCRITOR_OUTPUT_DIR") or BASE_DIR / "resumenes").resolve()
SALIDA_DIR.mkdir(parents=True, exist_ok=True)

AGRUPADOR_URL = os.getenv("AGRUPADOR_URL", "")

router = APIRouter(prefix="/api/escritor", tags=["escritor"])


class TextoAgente(BaseModel):
    texto: str
    titulo: str | None = None
    origen_id: str | None = None
    # De donde saco el Cinefilo el texto: "subtitulos", "subtitulos_automaticos" o
    # "transcripcion". La descripcion solo llega con subtitulos automaticos.
    fuente: str | None = None
    descripcion: str | None = None
    # «Procesar de nuevo» un video ya guardado: la nota que hay que actualizar
    # ({titulo, origen}, de procesados.nota_de_video), para no crear otra.
    nota: dict | None = None


ESQUEMA_RESUMEN = {
    "type": "object",
    "properties": {
        "titulo": {"type": "string"},
        "resumen": {"type": "string"},
        "temas": {"type": "array", "items": {"type": "string"}},
        "es_ciberseguridad": {"type": "boolean"},
    },
    "required": ["titulo", "resumen", "temas", "es_ciberseguridad"],
    "additionalProperties": False,
}


def _visibles(texto: str) -> int:
    """Cuenta solo caracteres con contenido.

    Descarta separadores (Z*) y caracteres de control o invisibles (C*): un PDF
    escaneado o mal extraido llega con miles de saltos de linea, marcas BOM o
    espacios de ancho cero que suman longitud sin decir nada, y bastaban para
    superar el minimo y pagar una llamada al modelo.
    """
    return sum(1 for c in texto if unicodedata.category(c)[0] not in "ZC")


def _prompt_sistema() -> str:
    """El prompt.md sin la nota para quien lo edita: lo que hay hasta la primera linea
    `---` no se envia al modelo (revision del 2026-10-31)."""
    texto = (BASE_DIR / "prompt.md").read_text(encoding="utf-8")
    partes = re.split(r"(?m)^---\s*$", texto, maxsplit=1)
    return partes[1].lstrip() if len(partes) == 2 else texto


def _cliente() -> anthropic.Anthropic:
    # Se construye por peticion: la app permite cambiar la clave en caliente
    # desde POST /api/settings.
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY no configurada")
    return anthropic.Anthropic(api_key=api_key)


CONSUMO_LOG = Path(os.getenv("CONSUMO_LOG") or BASE_DIR.parent / "consumo_tokens.jsonl")


def _registrar_consumo(respuesta, operacion: str) -> None:
    """Apunta tokens y coste de la llamada (ver presupuesto.py). Nunca rompe la peticion."""
    presupuesto.registrar("escritor", operacion, respuesta, CONSUMO_LOG)


def _peticion_resumen(texto: str) -> dict:
    """Los parametros de la llamada de resumen, sin enviarla. Los usa _resumir() y la
    evaluacion por lotes (evals/ejecutar.py), que no admite el respaldo del servidor."""
    # El modelo no cuenta palabras: sin este dato no sabe si debe aplicar la regla de
    # documentos cortos del prompt, y estiraba sus resumenes (caso 12 de la evaluacion).
    palabras = len(texto.split())
    argumentos = dict(
        model=MODELO["id"],
        max_tokens=MODELO["max_tokens"],
        # Cache del prompt (~3.000 tokens): 0,1x al leerlo. Acierta en la llamada de
        # recorte, en las evaluaciones y en documentos seguidos (5 minutos).
        system=[{"type": "text", "text": _prompt_sistema(), "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": f"EXTENSIÓN DEL ORIGINAL: {palabras} palabras\n\n{texto}"}],
        thinking={"type": "adaptive"},
        output_config={
            "effort": MODELO["effort"],
            "format": {"type": "json_schema", "schema": ESQUEMA_RESUMEN},
        },
    )
    # No todos los modelos tienen un modelo de respaldo valido (verificado via
    # GET /v1/models/<id> con el beta de fallback, 2026-09-28) -- el parametro
    # solo se manda si hay uno configurado.
    if MODELO.get("respaldo"):
        argumentos["betas"] = ["server-side-fallback-2026-06-01"]
        argumentos["fallbacks"] = [{"model": MODELO["respaldo"]}]
    return argumentos


def _peticion_recorte(argumentos: dict, bruto: str) -> dict | None:
    """La llamada de recorte, o None si el resumen no la necesita.

    El prompt pide no pasar de la mitad del original, pero el modelo se excede ~30 %
    aunque se le de N (caso 12 de la evaluacion). Solo aqui se puede garantizar: si se
    pasa, una segunda llamada recorta su propio resumen. Se pide un 30 % menos del
    limite por ese mismo exceso. Solo con documentos cortos (limite por debajo de las
    400 palabras del prompt): en uno de ~850 el recorte dejaba resumenes de ~320, por
    debajo del minimo."""
    datos = json.loads(bruto)
    palabras = int(re.match(r"EXTENSIÓN DEL ORIGINAL: (\d+)", argumentos["messages"][0]["content"]).group(1))
    limite = palabras // 2
    largo = len(datos.get("resumen", "").split())
    if not (datos.get("es_ciberseguridad") and limite < 400 and largo > limite):
        return None
    objetivo = int(limite * 0.7)
    return {**argumentos, "messages": argumentos["messages"] + [
        {"role": "assistant", "content": bruto},
        {"role": "user", "content": (
            f"RECORTE: el resumen tiene {largo} palabras y no puede pasar de {limite}, "
            f"la mitad del original. Reescríbelo en unas {objetivo} palabras: conserva "
            "obligaciones, plazos, cifras y tablas, y quita detalle secundario. "
            "No añadas nada nuevo. Devuelve el mismo JSON."
        )},
    ]}


def _elegir(datos: dict, respuesta) -> dict:
    """El recorte si llego bien y es mas corto; si no, el primer resumen."""
    try:
        if respuesta is not None and respuesta.stop_reason == "end_turn":
            recorte = json.loads(next(b.text for b in respuesta.content if b.type == "text"))
            if len(recorte.get("resumen", "").split()) < len(datos.get("resumen", "").split()):
                return recorte
    except (StopIteration, ValueError, AttributeError):
        pass
    return datos


def _resumir(texto: str) -> dict:
    argumentos = _peticion_resumen(texto)
    presupuesto.comprobar()
    respuesta = _cliente().beta.messages.create(**argumentos)
    _registrar_consumo(respuesta, "resumir")

    if respuesta.stop_reason == "refusal":
        raise RuntimeError("el modelo declino resumir el documento")

    bruto = next(b.text for b in respuesta.content if b.type == "text")
    datos = json.loads(bruto)
    recorte = _peticion_recorte(argumentos, bruto)
    if recorte is None:
        return datos
    # Un solo intento: si falla, vale el primer resumen.
    try:
        presupuesto.comprobar()  # sin presupuesto se queda el primer resumen
        respuesta = _cliente().beta.messages.create(**recorte)
        _registrar_consumo(respuesta, "recortar")
    except (anthropic.APIError, presupuesto.PresupuestoAgotado):
        return datos
    return _elegir(datos, respuesta)


# Colores de la identidad visual del PDF -- el verde es el mismo acento que usa
# el frontend del Editor (var(--green)), para que el PDF no desentone con la app.
_VERDE = colors.HexColor("#00c853")
_GRIS_TEXTO = colors.HexColor("#333333")
_GRIS_CLARO = colors.HexColor("#888888")
_FONDO_TABLA_CABECERA = colors.HexColor("#1b1f1d")
_FONDO_TABLA_ALTERNA = colors.HexColor("#f4f6f5")

_RE_INLINE_BOLD = re.compile(r"\*\*(.+?)\*\*")
_RE_INLINE_CODE = re.compile(r"`([^`]+)`")


def _inline(texto: str) -> str:
    """Negrita **x** y `codigo` en linea del markdown del resumen, convertidos al
    markup de ReportLab. Se escapa primero: lo que venga del modelo no es HTML."""
    texto = escape(texto)
    texto = _RE_INLINE_CODE.sub(r'<font face="Courier" color="#0a5c36">\1</font>', texto)
    texto = _RE_INLINE_BOLD.sub(r"<b>\1</b>", texto)
    return texto


def _es_fila_tabla(linea: str) -> bool:
    l = linea.strip()
    return l.startswith("|") and l.endswith("|") and len(l) > 1


def _es_separador_tabla(linea: str) -> bool:
    l = linea.strip()
    return bool(re.match(r"^\|?[\s:\-|]+\|?$", l)) and "-" in l


def _parsear_tabla(lineas_tabla: list[str]) -> list[list[str]]:
    filas = []
    for l in lineas_tabla:
        if _es_separador_tabla(l):
            continue
        celdas = [c.strip() for c in l.strip().strip("|").split("|")]
        filas.append(celdas)
    return filas


def _tabla_a_flowable(filas: list[list[str]], estilo_celda: ParagraphStyle) -> Table | None:
    # Una tabla con filas de distinto numero de columnas (markdown mal formado del
    # modelo) no se intenta renderizar: mejor omitirla que romper el PDF entero.
    n_cols = len(filas[0])
    if not all(len(f) == n_cols for f in filas):
        return None
    datos = [[Paragraph(_inline(c), estilo_celda) for c in fila] for fila in filas]
    ancho_total = 166 * mm
    tabla = Table(datos, colWidths=[ancho_total / n_cols] * n_cols, repeatRows=1)
    estilos = [
        ("BACKGROUND", (0, 0), (-1, 0), _FONDO_TABLA_CABECERA),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ]
    for i in range(1, len(datos)):
        if i % 2 == 0:
            estilos.append(("BACKGROUND", (0, i), (-1, i), _FONDO_TABLA_ALTERNA))
    tabla.setStyle(TableStyle(estilos))
    return tabla


def _a_pdf(destino: Path, titulo: str, resumen: str, origen: str, fecha: str) -> None:
    hojas = getSampleStyleSheet()
    titulo_estilo = ParagraphStyle(
        "titulo_ck", parent=hojas["Title"], textColor=_GRIS_TEXTO, fontSize=20, spaceAfter=2
    )
    meta_estilo = ParagraphStyle(
        "meta_ck", parent=hojas["Italic"], textColor=_GRIS_CLARO, fontSize=9
    )
    cuerpo = ParagraphStyle(
        "cuerpo_ck", parent=hojas["BodyText"], textColor=_GRIS_TEXTO,
        leading=15, spaceAfter=7, fontSize=10.5,
    )
    epigrafe = ParagraphStyle(
        "epigrafe_ck", parent=hojas["Heading2"], textColor=colors.HexColor("#0a5c36"),
        fontSize=13, spaceBefore=14, spaceAfter=4,
    )
    vineta = ParagraphStyle("vineta_ck", parent=cuerpo, leftIndent=14, bulletIndent=4)
    celda = ParagraphStyle("celda_ck", parent=cuerpo, fontSize=9, spaceAfter=0, leading=12)

    doc = SimpleDocTemplate(
        str(destino),
        pagesize=A4,
        title=titulo,
        author="CyberKB - Agente Escritor",
        leftMargin=22 * mm,
        rightMargin=22 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )

    piezas = [
        Paragraph(escape(titulo), titulo_estilo),
        Paragraph(f"Origen: {escape(origen)} &nbsp;|&nbsp; {escape(fecha)}", meta_estilo),
        Spacer(1, 3 * mm),
        HRFlowable(width="100%", thickness=1.2, color=_VERDE, spaceAfter=8),
    ]

    lineas = resumen.splitlines()
    i = 0
    while i < len(lineas):
        linea = lineas[i].strip()
        if not linea:
            i += 1
            continue
        if _es_fila_tabla(linea):
            bloque = []
            while i < len(lineas) and _es_fila_tabla(lineas[i].strip()):
                bloque.append(lineas[i].strip())
                i += 1
            filas = _parsear_tabla(bloque)
            tabla = _tabla_a_flowable(filas, celda) if filas else None
            if tabla is not None:
                piezas.append(Spacer(1, 2 * mm))
                piezas.append(tabla)
                piezas.append(Spacer(1, 4 * mm))
            continue
        if linea.startswith("#"):
            piezas.append(Paragraph(_inline(linea.lstrip("# ").strip()), epigrafe))
        elif linea.startswith(("- ", "* ")):
            piezas.append(Paragraph(_inline(linea[2:].strip()), vineta, bulletText="•"))
        else:
            piezas.append(Paragraph(_inline(linea), cuerpo))
        i += 1

    doc.build(piezas)


def _enviar_a_agrupador(payload: dict) -> tuple[dict | None, str | None]:
    """Devuelve la respuesta del Agrupador (que ya trae propagado `obsi_entregado`
    y los ids), o None si no llego; y, si el modelo rechazo el contenido (503), el
    mensaje de rechazo para que el usuario sepa por que no se guardo."""
    if not AGRUPADOR_URL:
        return None, None
    try:
        respuesta = httpx.post(
            AGRUPADOR_URL, json=payload, timeout=LIMITES["timeout_agrupador_segundos"]
        )
        if respuesta.status_code == 503:
            try:
                return None, respuesta.json().get("detail") or MSG_RECHAZO_AGRUPADOR
            except ValueError:
                return None, MSG_RECHAZO_AGRUPADOR
        respuesta.raise_for_status()
        return respuesta.json(), None
    except (httpx.HTTPError, ValueError):
        # El resumen ya existe y el PDF es descargable: que el Agrupador este caido
        # no invalida el trabajo hecho.
        return None, None


try:
    import progreso  # progreso en vivo del pipeline (opcional: solo dentro de la app)
except Exception:
    progreso = None


def _contexto_automaticos(data: TextoAgente) -> str | None:
    """Cabecera que solo ve el modelo cuando el texto son subtitulos automaticos de
    YouTube (apartado 4 del prompt). No entra en la nota, el PDF ni el Agrupador."""
    if data.fuente != "subtitulos_automaticos":
        return None
    return (
        "FUENTE: subtítulos automáticos de YouTube\n"
        f"TÍTULO DEL VÍDEO: {data.titulo or ''}\n"
        f"DESCRIPCIÓN DEL VÍDEO (escrita por su autor):\n{(data.descripcion or '')[:2000]}\n\n"
        "SUBTÍTULOS:\n"
    )


def _procesar(
    texto: str,
    origen: Literal["app", "cinefilo"],
    nombre: str,
    contexto: str | None = None,
    fuente: str | None = None,
    descripcion: str | None = None,
    reprocesar: bool = False,
    nota: dict | None = None,
) -> dict:
    if progreso:
        progreso.set_paso("escritor")
    # El recuento va sobre el texto sin espacios: un PDF que solo tiene saltos de
    # linea suma miles de caracteres y llegaria a pagar una llamada al modelo.
    visibles = _visibles(texto)
    if visibles == 0:
        raise HTTPException(422, MSG_VACIO)
    if visibles < MIN_CARACTERES:
        raise HTTPException(422, MSG_MIN_CARACTERES)
    # Por encima del tope no se procesa a medias: se avisa para dividir el documento.
    # El tope solo rige para documentos subidos; los videos largos entran enteros.
    if origen == "app" and len(texto) > MAX_CARACTERES:
        raise HTTPException(422, MSG_MAX_CARACTERES)

    # Un documento que ya esta en la BBDD no se vuelve a pagar (procesados.py). Con
    # «Procesar de nuevo» se procesa, pero actualizando esa misma nota.
    if origen == "app" and nota is None:
        existente = procesados.nota_de_documento(texto, nombre)
        if existente and not reprocesar:
            return {"ya_procesado": existente, "agrupador_entregado": False}
        nota = existente

    try:
        analisis = _resumir((contexto or "") + texto)
    except HTTPException:
        raise
    except Exception as e:
        # Saldo o presupuesto agotados: el usuario ve el motivo, no el error generico.
        if corte := presupuesto.error_de_cuenta(e):
            raise HTTPException(429, str(corte))
        raise HTTPException(500, MSG_ERROR)
    if progreso:
        progreso.comprobar()  # cancelado mientras resumía: se descarta el resumen

    if not analisis["es_ciberseguridad"] or _visibles(analisis["resumen"]) < MIN_CARACTERES // 8:
        raise HTTPException(422, MSG_MIN_CARACTERES)

    resumen_id = uuid.uuid4().hex
    fecha = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if progreso:
        # Se apuntan antes de escribirlos: si la vuelta se cancela, se borran.
        for ext in ("txt", "pdf", "json"):
            progreso.registrar_fichero(SALIDA_DIR / f"{resumen_id}.{ext}")

    try:
        (SALIDA_DIR / f"{resumen_id}.txt").write_text(
            f"{analisis['titulo']}\n\n{analisis['resumen']}\n", encoding="utf-8"
        )
        _a_pdf(
            SALIDA_DIR / f"{resumen_id}.pdf",
            analisis["titulo"],
            analisis["resumen"],
            origen,
            fecha,
        )
    except Exception:
        raise HTTPException(500, MSG_ERROR)

    payload = {
        "id": resumen_id,
        "timestamp": fecha,
        "source": origen,
        # El Agente-BBDD identifica la nota por titulo y origen: al reprocesar se usan
        # los de la nota que ya existe para que la actualice en vez de crear otra.
        "archivo_original": (nota or {}).get("origen") or nombre,
        "titulo": (nota or {}).get("titulo") or analisis["titulo"],
        "resumen": analisis["resumen"],
        # Texto original: el Agrupador extrae de aqui (no del resumen) para no perder
        # comandos, CVEs, herramientas y tecnicas que el resumen descarta.
        "texto_original": texto,
        "temas": analisis["temas"],
        "caracteres_originales": len(texto),
        "caracteres_resumen": len(analisis["resumen"]),
        # Con subtitulos automaticos, el Agrupador tambien necesita la descripcion del
        # video: extrae de texto_original, donde los nombres raros llegan mal
        # reconocidos («Secur0» -> «Securou», prueba real del 2026-10-31).
        "fuente": fuente,
        "descripcion": descripcion if fuente == "subtitulos_automaticos" else None,
    }
    (SALIDA_DIR / f"{resumen_id}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    if progreso:
        progreso.comprobar()
    agr, rechazo = _enviar_a_agrupador(payload)
    if progreso:
        progreso.comprobar()  # el Agrupador se cortó por la cancelación: no seguir
    resultado = {
        **payload,
        "pdf_url": f"/api/escritor/pdf/{resumen_id}",
        "agrupador_entregado": agr is not None,
    }
    if rechazo:
        resultado["agrupador_rechazo"] = rechazo
    if agr is not None:
        # Propagado desde el Agrupador (que a su vez lo trae de Agente-BBDD).
        resultado["obsi_entregado"] = agr.get("obsi_entregado", False)
        resultado["obsi_ids"] = agr.get("obsi_ids")
    return resultado


@router.post("/resumen")
def resumir_desde_app(file: UploadFile = File(...), titulo: str | None = Form(None),
                      reprocesar: bool = Form(False)):
    """Entrada de la app: el usuario sube un documento."""
    ext = Path(file.filename).suffix.lower()
    if ext not in EXTENSIONES:
        raise HTTPException(400, f"Tipo de fichero no soportado: {ext}")

    destino = SALIDA_DIR / f"entrada_{uuid.uuid4().hex}{ext}"
    try:
        # Con tope de tamaño, de descompresión y de páginas (S5).
        parser.guardar_subida(file.file, destino)
        texto = parser.parse_file(str(destino), file.filename)
    except parser.DocumentoNoValido as e:
        raise HTTPException(413, str(e))
    except Exception:
        raise HTTPException(500, MSG_ERROR)
    finally:
        destino.unlink(missing_ok=True)

    return _procesar(texto, "app", titulo or file.filename, reprocesar=reprocesar)


@router.post("/resumen-agente")
def resumir_desde_cinefilo(data: TextoAgente):
    """Entrada del agente Cinefilo: texto ya extraido.

    Sincrono: llama de vuelta a Agrupador en este mismo servidor. Ver la nota
    en `cinefilo.transcribir` sobre por que no puede ser `async def`.
    """
    return _procesar(
        data.texto,
        "cinefilo",
        data.titulo or data.origen_id or "cinefilo",
        _contexto_automaticos(data),
        data.fuente,
        data.descripcion,
        nota=data.nota,
    )


@router.get("/pdf/{resumen_id}")
async def descargar_pdf(resumen_id: str):
    ruta = SALIDA_DIR / f"{resumen_id}.pdf"
    if not resumen_id.isalnum() or not ruta.is_file():
        raise HTTPException(404, "Resumen no encontrado")
    return FileResponse(ruta, media_type="application/pdf", filename=f"resumen_{resumen_id}.pdf")
