"""Agente Agrupador de CyberKB.

Recibe el resumen que produce el agente Escritor, lo descompone en fichas
estructuradas —herramientas, comandos, CVEs, tecnicas ATT&CK y entidades del grafo—
y entrega el resultado al Agente-BBDD.

Para engancharlo en main.py. El repositorio de agentes es hermano del de la app y su
nombre lleva guion, asi que no se puede importar como paquete:

    import sys
    from pathlib import Path
    sys.path.insert(0, str(
        Path(__file__).resolve().parent.parent / "Agentes-CyberKB" / "Editor" / "Agrupador"
    ))
    from agrupador import router as agrupador_router
    app.include_router(agrupador_router)
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import anthropic
import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

# Coste y presupuesto, comun a los agentes del Editor: vive en la carpeta de arriba.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import presupuesto  # noqa: E402

# Progreso en vivo del pipeline (opcional: solo existe dentro de la app). Se importa
# aqui arriba, no mas abajo, porque _clasificar lo usa para avisar de los reintentos.
try:
    import progreso
except Exception:
    progreso = None

BASE_DIR = Path(__file__).resolve().parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))

MODELO = CFG["modelo"]
CATEGORIAS = set(CFG["categorias"])
TIPOS_ENTIDAD = set(CFG["tipos_entidad"])
TACTICAS = {t.lower(): t for t in CFG["tacticas_mitre"]}
# ATT&CK v19 dividio "Defense Evasion" en Stealth y Defense Impairment; el modelo aun
# puede devolver la antigua, y la pestana MITRE ya no la tiene (index.html, TACTIC_ORDER).
TACTICAS.setdefault("defense evasion", "Stealth")
SISTEMAS = set(CFG["sistemas_comando"])
LIMITES = CFG["limites"]
ERRORES = CFG["errores"]
REINTENTOS_REFUSAL = CFG.get("reintentos_refusal", 2)
VOCABULARIO = CFG.get("vocabulario", {})
PRESELECCION = CFG.get("preseleccion_vocabulario", {})


def _catalogo_mitre() -> dict[str, dict]:
    """El catalogo ATT&CK de la app (mitre_reference.json, en su raiz o junto al
    ejecutable empaquetado), por ID. Fuera de la app no esta: diccionario vacio y las
    tecnicas se guardan como las devuelve el modelo, igual que antes."""
    raices = [BASE_DIR.parents[2]]
    if getattr(sys, "frozen", False):
        raices.insert(0, Path(sys._MEIPASS))
    for raiz in raices:
        try:
            datos = json.loads((raiz / "mitre_reference.json").read_text(encoding="utf-8"))
            return {t["id"].upper(): t for t in datos if t.get("id")}
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            continue
    return {}


# El mismo ID llegaba con dos nombres ("Phishing: Spearphishing Attachment" y
# "Spearphishing Attachment": 12 de 29 filas, revision del 2026-10-31). Con el catalogo
# el nombre y la tactica salen de ATT&CK, no del modelo.
CATALOGO_MITRE = _catalogo_mitre()


class RefusalAgrupador(Exception):
    """El modelo rechazó la extracción incluso tras los reintentos. Es un rechazo
    del clasificador de seguridad (intermitente con contenido ofensivo), no un
    fallo de la app: se distingue del error genérico para avisar y reintentar."""

# Cuelga de la carpeta del agente, no del directorio desde el que se arranque el
# proceso: asi las agrupaciones viven siempre junto al Agrupador.
SALIDA_DIR = Path(
    os.getenv("AGRUPADOR_OUTPUT_DIR") or BASE_DIR / CFG["salida"]["directorio"]
).resolve()
SALIDA_DIR.mkdir(parents=True, exist_ok=True)

BBDD_URL = os.getenv("BBDD_URL", CFG["bbdd"]["url"])

RE_CVE = re.compile(r"^CVE-\d{4}-\d{4,7}$", re.IGNORECASE)
RE_MITRE = re.compile(r"^T\d{4}(\.\d{3})?$", re.IGNORECASE)
# Un nombre con saltos de linea, etiquetas o llaves no tiene forma de nombre: puede
# arrastrar instrucciones de un documento anterior y no se reenvia al modelo.
RE_NOMBRE_VOCABULARIO = re.compile(r"^[^\n\r<>{}\[\]`]+$")
RE_ETIQUETA = re.compile(r"^[a-z0-9][a-z0-9.+-]{0,59}$")


def _etiqueta(valor) -> str:
    """Forma de etiqueta del apartado 6 del prompt: minuscula, sin tildes y con guiones.
    El modelo a veces devuelve espacios o tildes ("gestión de parches"), y entonces la
    misma etiqueta existe dos veces."""
    sin_tildes = unicodedata.normalize("NFKD", _texto(valor).lower()).encode("ascii", "ignore").decode()
    return re.sub(r"-{2,}", "-", re.sub(r"[^a-z0-9.+]+", "-", sin_tildes)).strip("-")

router = APIRouter(prefix="/api/agrupador", tags=["agrupador"])


class ResumenEscritor(BaseModel):
    """Lo que envia el Escritor. Solo el nucleo es obligatorio: asi un reintento
    manual desde la app puede repetir la peticion con lo minimo."""

    id: str
    titulo: str
    resumen: str
    texto_original: str | None = None
    temas: list[str] = []
    timestamp: str | None = None
    source: str | None = None
    archivo_original: str | None = None
    # Solo con videos: de donde salio el texto. Con "subtitulos_automaticos" llega
    # tambien la descripcion del video para escribir bien los nombres propios.
    fuente: str | None = None
    descripcion: str | None = None


def _objeto(propiedades: dict) -> dict:
    return {
        "type": "object",
        "properties": propiedades,
        "required": list(propiedades),
        "additionalProperties": False,
    }


def _lista(propiedades: dict) -> dict:
    return {"type": "array", "items": _objeto(propiedades)}


TEXTO = {"type": "string"}

ESQUEMA = _objeto({
    "category": TEXTO,
    "subcategory": TEXTO,
    "tags": {"type": "array", "items": TEXTO},
    "tools": _lista({
        "name": TEXTO,
        "description": TEXTO,
        "tool_type": TEXTO,
        "use_cases": TEXTO,
        "requires_api": {"type": "boolean"},
    }),
    "commands": _lista({
        "command": TEXTO,
        "description": TEXTO,
        "tool_name": TEXTO,
        "os": TEXTO,
        "flags": {"type": "array", "items": TEXTO},
    }),
    "cves": _lista({
        "cve_id": TEXTO,
        "title": TEXTO,
        "description": TEXTO,
        "severity": TEXTO,
        "cvss": {"type": ["number", "null"]},
        "affected": TEXTO,
    }),
    "mitre": _lista({
        "technique_id": TEXTO,
        "technique_name": TEXTO,
        "tactic": TEXTO,
        "context_snippet": TEXTO,
    }),
    "entities": _lista({
        "name": TEXTO,
        "type": TEXTO,
        "description": TEXTO,
    }),
    # Un par [a, b] como array de 2 elementos no es representable: la API de
    # Claude rechaza minItems/maxItems distintos de 0 o 1 en arrays de un
    # json_schema de salida. Se modela como objeto {a, b} en su lugar.
    "relations": _lista({"a": TEXTO, "b": TEXTO}),
})


# ------------------------------------------------------------------------- claude


def _prompt_sistema(fichero: str = "prompt.md") -> str:
    """Un prompt sin la nota para quien lo edita: lo que hay hasta la primera linea
    `---` no se envia al modelo (revision del 2026-10-31)."""
    texto = (BASE_DIR / fichero).read_text(encoding="utf-8")
    partes = re.split(r"(?m)^---\s*$", texto, maxsplit=1)
    return partes[1].lstrip() if len(partes) == 2 else texto


ESQUEMA_PRESELECCION = {
    "type": "object",
    "properties": {"nombres": {"type": "array", "items": {"type": "string"}}},
    "required": ["nombres"],
    "additionalProperties": False,
}


def _preseleccionar(nombres: list[str], texto: str, api_key: str) -> set[str]:
    """Nombres del vocabulario que el documento menciona, en cualquier idioma o grafia.

    Lo decide un modelo pequeño (prompt_preseleccion.md): un filtro por palabras
    perderia justo los sinonimos entre idiomas («secuestro de sesion» -> Session
    Hijacking) que el vocabulario debe atrapar. En la prueba del 2026-10-31 no perdio
    ninguno y redujo 158 nombres a 5-12. Cualquier fallo devuelve la lista entera: en el
    peor caso se envia lo mismo que sin preseleccion.
    """
    todos = set(nombres)
    if not PRESELECCION.get("activa") or len(nombres) < PRESELECCION.get("minimo_nombres", 0):
        return todos
    try:
        respuesta = anthropic.Anthropic(api_key=api_key).messages.create(
            model=PRESELECCION["modelo"],
            max_tokens=PRESELECCION["max_tokens"],
            system=_prompt_sistema("prompt_preseleccion.md"),
            messages=[{"role": "user", "content": f"LISTA:\n{'; '.join(nombres)}\n\nDOCUMENTO:\n{texto}"}],
            output_config={
                "effort": PRESELECCION["effort"],
                "format": {"type": "json_schema", "schema": ESQUEMA_PRESELECCION},
            },
        )
        _registrar_consumo(respuesta, "preseleccionar-vocabulario")
        if respuesta.stop_reason != "end_turn":  # rechazo o corte: mejor la lista entera
            return todos
        elegidos = json.loads(next(b.text for b in respuesta.content if b.type == "text"))["nombres"]
        # Solo nombres que estan en la lista: el modelo pequeño no puede colar ninguno.
        return todos & set(elegidos)
    except Exception:
        return todos


def _nombres_canonicos(prompt: str) -> set[str]:
    """Nombres del apartado 3 del prompt (vocabulario canonico), en minuscula. Ya los
    ve el modelo: _vocabulario() no los repite."""
    m = re.search(r"(?ms)^## 3\..*?(?=^## 4\.)", prompt)
    if not m:
        return set()
    nombres = set()
    for linea in m.group(0).splitlines():
        if linea.startswith("#"):
            continue
        linea = re.sub(r"^\*\*[^*]+\*\*:\s*", "", linea)
        for n in (n.strip().lower() for n in linea.split("·") if n.strip()):
            # «ENS (no «Esquema…»)», «Kyber (ML-KEM)»: tambien el nombre sin aclaracion.
            nombres.update({n, n.split(" (")[0]})
    return nombres


def _vocabulario(excluir: set[str] = frozenset(), texto: str | None = None,
                 api_key: str | None = None) -> str:
    """Nombres de herramientas y entidades, y etiquetas, que ya existen en la BBDD.

    Se pasan al modelo para que reutilice el nombre existente en vez de crear una
    variante (otro idioma, otra grafia): sin esto, "Consultas parametrizadas" y
    "Prepared Statements" acababan como dos nodos del grafo (prueba A/B del
    2026-10-30). Se lee en cada peticion porque crece con cada documento.

    database y models son de la app y solo estan en sys.path dentro de ella. Fuera,
    o si la lectura falla, devuelve cadena vacia y el Agrupador sigue como antes.
    """
    if not VOCABULARIO.get("activo"):
        return ""
    try:
        from database import SessionLocal
        from models import GraphEntity, Note, Tool
        from sqlalchemy import select

        with SessionLocal() as db:
            filas_etiquetas = db.execute(select(Note.tags)).scalars().all()
            entidades = db.execute(
                select(GraphEntity.name, GraphEntity.entity_type)
                .order_by(GraphEntity.frequency.desc())
                .limit(VOCABULARIO["max_entidades"])
            ).all()
            herramientas = db.execute(
                select(Tool.name)
                .order_by(Tool.mention_count.desc())
                .limit(VOCABULARIO["max_herramientas"])
            ).scalars().all()
    except Exception:
        return ""

    tope = VOCABULARIO["longitud_maxima_nombre"]

    def valido(nombre: str | None) -> bool:
        return (bool(nombre) and len(nombre) <= tope and bool(RE_NOMBRE_VOCABULARIO.match(nombre))
                and nombre.lower() not in excluir)

    entidades = [(n, t) for n, t in entidades if valido(n)]
    herramientas = [n for n in herramientas if valido(n)]
    if texto and api_key:
        elegidos = _preseleccionar([n for n, _ in entidades] + herramientas, texto, api_key)
        entidades = [(n, t) for n, t in entidades if n in elegidos]
        herramientas = [n for n in herramientas if n in elegidos]

    # Las etiquetas no tenian vocabulario y divergian: sql-injection, inyeccion-sql y
    # sqli convivian (revision del 2026-10-31). Van todas, sin preseleccion: son cortas
    # y unas decenas, y una etiqueta nueva debe parecerse a las que ya hay.
    uso: dict[str, int] = {}
    for fila in filas_etiquetas:
        try:
            lista = json.loads(fila or "[]")
        except ValueError:
            continue
        for etiqueta in lista if isinstance(lista, list) else []:
            if isinstance(etiqueta, str) and RE_ETIQUETA.match(etiqueta):
                uso[etiqueta] = uso.get(etiqueta, 0) + 1
    etiquetas = sorted(uso, key=lambda e: (-uso[e], e))[: VOCABULARIO.get("max_etiquetas", 300)]

    if not entidades and not herramientas and not etiquetas:
        return ""
    return (
        "\n\n<vocabulario_existente>\n"
        f"Entidades: {'; '.join(f'{n} ({t})' for n, t in entidades)}\n"
        f"Herramientas: {'; '.join(herramientas)}\n"
        f"Etiquetas: {', '.join(etiquetas)}\n"
        "</vocabulario_existente>\n"
    )


CONSUMO_LOG = Path(os.getenv("CONSUMO_LOG") or BASE_DIR.parent / "consumo_tokens.jsonl")


def _registrar_consumo(respuesta, operacion: str) -> None:
    """Apunta tokens y coste de la llamada (ver presupuesto.py). Nunca rompe la peticion."""
    presupuesto.registrar("agrupador", operacion, respuesta, CONSUMO_LOG)


def _peticion(resumen: ResumenEscritor, api_key: str, vocabulario: str | None = None) -> dict:
    """Los parametros de la llamada principal, sin enviarla. Los usa _clasificar() y la
    evaluacion por lotes (evals/ejecutar.py), que no admite el respaldo del servidor.
    `vocabulario`: el bloque ya calculado; si es None se calcula (con preseleccion)."""
    cuerpo = (
        f"TITULO: {resumen.titulo}\n"
        f"TEMAS DETECTADOS: {', '.join(resumen.temas) or 'ninguno'}\n\n"
        f"RESUMEN:\n{resumen.resumen[:LIMITES['recorte_resumen']]}"
        if not resumen.texto_original else
        f"TEXTO ORIGINAL:\n{resumen.texto_original[:LIMITES['recorte_resumen']]}"
    )
    if resumen.fuente == "subtitulos_automaticos":
        # Regla 7 de «Normalizacion» del prompt: la descripcion solo sirve para la
        # grafia de los nombres propios.
        cuerpo = (
            "FUENTE: subtítulos automáticos de YouTube\n"
            f"DESCRIPCIÓN DEL VÍDEO (escrita por su autor):\n{(resumen.descripcion or '')[:2000]}\n\n"
            + cuerpo
        )
    prompt = _prompt_sistema()
    # Cache del prompt fijo (~5.000 tokens): leerlo de cache cuesta 0,05x en Opus 5.5.
    # El punto de cache va al final del prompt fijo, no al final del system: el
    # vocabulario cambia en cada documento y, si quedara dentro, no acertaria nunca
    # (informe «Reducir gasto APIs en CyberKB», 2026-10-31). Para acertar, modelo,
    # esquema, effort y thinking tienen que ser identicos entre llamadas: lo son.
    system = [{"type": "text", "text": prompt, "cache_control": {"type": "ephemeral"}}]
    if vocabulario is None:
        vocabulario = _vocabulario(_nombres_canonicos(prompt), cuerpo, api_key)
    if vocabulario:
        system.append({"type": "text", "text": vocabulario})
    return dict(
        model=MODELO["principal"],
        max_tokens=MODELO["max_tokens"],
        system=system,
        messages=[{"role": "user", "content": cuerpo}],
        thinking={"type": "adaptive"},
        output_config={
            "effort": MODELO["effort"],
            "format": {"type": "json_schema", "schema": ESQUEMA},
        },
        # El reintento en el modelo de respaldo ya absorbe parte de los refusals.
        betas=["server-side-fallback-2026-06-01"],
        fallbacks=[{"model": MODELO["respaldo"]}],
    )


def _clasificar(resumen: ResumenEscritor) -> dict:
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY no configurada")
    # Antes de la preseleccion: sin presupuesto no se paga ni la llamada pequena.
    presupuesto.comprobar()
    cliente = anthropic.Anthropic(api_key=api_key)
    argumentos = _peticion(resumen, api_key)

    # El refusal del clasificador de seguridad es intermitente con contenido
    # ofensivo (fuerza bruta, credenciales...): el mismo texto a veces se procesa
    # y a veces se rechaza. Reintentamos la misma peticion unas cuantas veces antes
    # de rendirnos; el frontend pinta "reintentando..." en amarillo via progreso.
    total = REINTENTOS_REFUSAL + 1
    for intento in range(1, total + 1):
        if intento > 1:
            presupuesto.comprobar()
            if progreso:
                progreso.comprobar()  # no pagar un reintento si ya se pidió cancelar
        respuesta = cliente.beta.messages.create(**argumentos)
        # Cada intento se paga, tambien los rechazados: se registran todos.
        _registrar_consumo(respuesta, "agrupar" if intento == 1 else f"agrupar-reintento-{intento}")
        if respuesta.stop_reason != "refusal":
            if progreso:
                progreso.limpiar_aviso()
            return json.loads(next(b.text for b in respuesta.content if b.type == "text"))
        if intento < total:
            if progreso:
                progreso.set_aviso(f"El modelo rechazó el contenido, reintentando ({intento}/{REINTENTOS_REFUSAL})…")
            time.sleep(1.5)

    raise RefusalAgrupador("el modelo declino agrupar el documento tras los reintentos")


# -------------------------------------------------------------------- validacion


def _visibles(texto: str) -> int:
    """Cuenta solo caracteres con contenido.

    Descarta separadores (Z*) y caracteres de control o invisibles (C*), que
    suman longitud sin aportar nada que se pueda agrupar.
    """
    return sum(1 for c in texto if unicodedata.category(c)[0] not in "ZC")


def _texto(valor, limite: int | None = None) -> str:
    limpio = str(valor or "").strip()
    return limpio[:limite] if limite else limpio


def _unicos(filas: list[dict], clave: str, tope: int) -> list[dict]:
    """Deduplica por clave sin distinguir mayusculas. La columna es UNIQUE en la
    base de datos, asi que un duplicado aqui es una insercion perdida alli."""
    vistos: set[str] = set()
    salida: list[dict] = []
    for fila in filas:
        marca = fila[clave].lower()
        if marca not in vistos:
            vistos.add(marca)
            salida.append(fila)
    return salida[:tope]


def _validar(bruto: dict) -> dict:
    categoria = _texto(bruto.get("category")).lower()

    herramientas = [
        {
            "name": _texto(t.get("name"), 200),
            "description": _texto(t.get("description")),
            "tool_type": "web" if _texto(t.get("tool_type")).lower() == "web" else "software",
            "use_cases": _texto(t.get("use_cases")),
            "requires_api": bool(t.get("requires_api")),
        }
        for t in bruto.get("tools") or []
        if _texto(t.get("name"))
    ]

    comandos = [
        {
            "command": _texto(c.get("command")),
            "description": _texto(c.get("description")),
            "tool_name": _texto(c.get("tool_name"), 200),
            "os": sistema if (sistema := _texto(c.get("os")).lower()) in SISTEMAS else "linux",
            "flags": [_texto(f) for f in (c.get("flags") or []) if _texto(f)],
        }
        for c in bruto.get("commands") or []
        if _texto(c.get("command"))
    ]

    cves = [
        {
            "cve_id": _texto(v.get("cve_id")).upper(),
            "title": _texto(v.get("title"), 500),
            "description": _texto(v.get("description")),
            "severity": _texto(v.get("severity")).lower() or None,
            "cvss": puntos if isinstance(puntos := v.get("cvss"), (int, float)) and 0 <= puntos <= 10 else None,
            "affected": _texto(v.get("affected")),
        }
        for v in bruto.get("cves") or []
        if RE_CVE.match(_texto(v.get("cve_id")))
    ]

    mitre = [
        {
            "technique_id": _texto(m.get("technique_id")).upper(),
            "technique_name": _texto(m.get("technique_name"), 300),
            "tactic": TACTICAS.get(_texto(m.get("tactic")).lower(), ""),
            "context_snippet": _texto(m.get("context_snippet"), 200),
        }
        for m in bruto.get("mitre") or []
        if RE_MITRE.match(_texto(m.get("technique_id")))
    ]
    if CATALOGO_MITRE:
        # Un ID que no esta en ATT&CK es inventado: fuera, como un CVE mal formado.
        mitre = [m for m in mitre if m["technique_id"] in CATALOGO_MITRE]
        for m in mitre:
            ref = CATALOGO_MITRE[m["technique_id"]]
            m["technique_name"] = ref["name"]
            # Varias tecnicas tienen mas de una tactica: se respeta la del modelo si es
            # una de ellas, porque depende del contexto del documento.
            if m["tactic"] not in ref.get("tactics", []):
                m["tactic"] = (ref.get("tactics") or [m["tactic"]])[0]

    entidades = [
        {
            "name": _texto(e.get("name"), LIMITES["longitud_nombre_entidad"]),
            "type": tipo if (tipo := _texto(e.get("type")).lower()) in TIPOS_ENTIDAD else "concept",
            "description": _texto(e.get("description")),
        }
        for e in bruto.get("entities") or []
        if _texto(e.get("name"))
    ]

    herramientas = _unicos(herramientas, "name", LIMITES["max_herramientas"])
    cves = _unicos(cves, "cve_id", LIMITES["max_cves"])
    mitre = _unicos(mitre, "technique_id", LIMITES["max_mitre"])
    entidades = _unicos(entidades, "name", LIMITES["max_entidades"])

    # Una relacion hacia una entidad que no existe deja un nodo huerfano en el grafo.
    # El modelo entrega cada par como {"a": ..., "b": ...} (ver ESQUEMA), pero de
    # aqui hacia abajo (validacion, Agente-BBDD, documentacion) se sigue tratando
    # como el par [a, b] de siempre -- el cambio de forma queda aislado aqui.
    nombres = {e["name"].lower(): e["name"] for e in entidades}
    relaciones: list[list[str]] = []
    for par in bruto.get("relations") or []:
        if not isinstance(par, dict):
            continue
        a, b = nombres.get(_texto(par.get("a")).lower()), nombres.get(_texto(par.get("b")).lower())
        if a and b and a != b and [a, b] not in relaciones and [b, a] not in relaciones:
            relaciones.append([a, b])

    return {
        "category": categoria if categoria in CATEGORIAS else "teoria",
        "subcategory": _texto(bruto.get("subcategory"), 100) or None,
        # dict.fromkeys: sin repetidas y en el orden del modelo.
        "tags": list(dict.fromkeys(e for t in (bruto.get("tags") or []) if (e := _etiqueta(t))))[
            : LIMITES["max_etiquetas"]
        ],
        "tools": herramientas,
        "commands": comandos[: LIMITES["max_comandos"]],
        "cves": cves,
        "mitre": mitre,
        "entities": entidades,
        "relations": relaciones[: LIMITES["max_relaciones"]],
    }


# ---------------------------------------------------------------------- entrega


def _entregar(url: str, timeout: float, payload: dict) -> dict | None:
    """Devuelve la respuesta de Agente-BBDD (lleva `obsi_entregado` y los ids ya
    confirmados en SQLite), o None si no llego."""
    if not url:
        return None
    try:
        respuesta = httpx.post(url, json=payload, timeout=timeout)
        respuesta.raise_for_status()
        return respuesta.json()
    except (httpx.HTTPError, ValueError):
        # La agrupacion ya esta escrita en disco: que el destino este caido no
        # invalida el trabajo hecho ni obliga a repetir la llamada al modelo.
        return None


_RE_CVE_EN_TEXTO = re.compile(r"\bCVE-\d{4}-\d{4,7}\b", re.IGNORECASE)
_RE_MITRE_EN_TEXTO = re.compile(r"\bT\d{4}(?:\.\d{3})?\b")


def _completar_literales(agrupacion: dict, texto: str) -> dict:
    """Anade los CVE y los IDs ATT&CK que el texto cita literalmente y el modelo no
    extrajo. Devuelve lo anadido, {"cves": [...], "mitre": [...]}.

    Es la comprobacion del punto 9 del plan de gasto: un identificador escrito no puede
    perderse, tampoco si se baja el effort o se recorta lo que recibe el modelo. Solo
    toca literales: un CVE con el formato exacto y un ID que existe en el catalogo
    ATT&CK (sin catalogo no se completa ninguna tecnica)."""
    anadidos = {"cves": [], "mitre": []}
    texto = texto or ""

    def frase(m: re.Match) -> str:
        return " ".join(texto[max(0, m.start() - 100):m.end() + 100].split())[:200]

    vistos = {c["cve_id"] for c in agrupacion["cves"]}
    for m in _RE_CVE_EN_TEXTO.finditer(texto):
        cve = m.group(0).upper()
        if cve not in vistos and len(agrupacion["cves"]) < LIMITES["max_cves"]:
            agrupacion["cves"].append({"cve_id": cve, "title": "", "description": "", "severity": None,
                                       "cvss": None, "affected": ""})
            vistos.add(cve)
            anadidos["cves"].append(cve)

    vistos = {t["technique_id"] for t in agrupacion["mitre"]}
    for m in _RE_MITRE_EN_TEXTO.finditer(texto):
        tid = m.group(0)
        ref = CATALOGO_MITRE.get(tid)
        if ref and tid not in vistos and len(agrupacion["mitre"]) < LIMITES["max_mitre"]:
            agrupacion["mitre"].append({"technique_id": tid, "technique_name": ref["name"],
                                        "tactic": (ref.get("tactics") or [""])[0], "context_snippet": frase(m)})
            vistos.add(tid)
            anadidos["mitre"].append(tid)
    return anadidos


# ----------------------------------------------------------------- orquestacion


def _procesar(resumen: ResumenEscritor) -> dict:
    if progreso:
        progreso.set_paso("agrupador")
    # Sin minimo de caracteres a proposito: la app tambien manda aqui texto corto
    # y concreto (un comando, una CVE, una ficha de herramienta) via /api/analyze,
    # que no tiene por que llegar a ningun umbral de longitud (2026-09-28).
    try:
        agrupacion = _validar(_clasificar(resumen))
    except RefusalAgrupador:
        # 503 + mensaje propio: el frontend lo distingue del fallo real y lo trata
        # como aviso (amarillo), no como error rojo.
        raise HTTPException(503, ERRORES.get("refusal", ERRORES["generico"]))
    except Exception as e:
        # Saldo o presupuesto agotados: el usuario ve el motivo, no el error generico.
        if corte := presupuesto.error_de_cuenta(e):
            raise HTTPException(429, str(corte))
        raise HTTPException(500, ERRORES["generico"])
    if progreso:
        progreso.comprobar()  # cancelado mientras extraía: se descarta la extracción
    completados = _completar_literales(agrupacion, resumen.texto_original or resumen.resumen)

    payload = {
        "id_resumen": resumen.id,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": resumen.source or "escritor",
        "titulo": resumen.titulo,
        "archivo_original": resumen.archivo_original,
        # Viaja entero y sin recortar: es el cuerpo de la nota en ambos destinos
        # —notes.content no admite nulo— y el recorte de arriba solo afecta a lo
        # que se le manda al modelo.
        "resumen": resumen.resumen,
        # Texto completo (sin recortar): BBDD lo guarda como cuerpo de la nota.
        "texto_original": resumen.texto_original,
        **agrupacion,
    }

    if progreso:
        progreso.registrar_fichero(SALIDA_DIR / f"{resumen.id}.json")  # se borra si se cancela
    try:
        # El nombre es el id del resumen: reintentar sobrescribe en vez de acumular.
        (SALIDA_DIR / f"{resumen.id}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except OSError:
        raise HTTPException(500, ERRORES["generico"])

    if progreso:
        progreso.comprobar()  # último punto de corte: a partir de Agente-BBDD ya no se cancela
    bbdd = _entregar(BBDD_URL, CFG["bbdd"]["timeout_segundos"], payload)
    # Lo que el modelo no extrajo y se anadio por el texto: mide cuanto se le escapa.
    resultado = {**payload, "bbdd_entregado": bbdd is not None, "completados_regex": completados}
    if bbdd is not None:
        # Se propaga hacia arriba lo que BBDD sabe del ultimo eslabon (Obsi) y los
        # ids ya guardados, para que el frontend distinga "completado" de
        # "completado con aviso" y pueda reintentar solo la sincronizacion con Obsi.
        resultado["obsi_entregado"] = bbdd.get("obsi_entregado", False)
        resultado["obsi_ids"] = {
            k: bbdd.get(k)
            for k in ("nota_id", "herramientas_ids", "comandos_ids", "cves_ids", "mitre_ids")
        }
    return resultado


@router.post("/agrupar")
def agrupar(resumen: ResumenEscritor):
    """Entrada del Escritor: el resumen ya validado como ciberseguridad.

    Sincrono: llama de vuelta a Agente-BBDD en este mismo servidor. Ver la
    nota en `cinefilo.transcribir` sobre por que no puede ser `async def`.
    """
    return _procesar(resumen)
