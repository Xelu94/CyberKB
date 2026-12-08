"""Agente-BBDD de CyberKB.

Recibe la agrupacion del agente Agrupador y la reparte entre las tablas de la
aplicacion: notas, herramientas, comandos, CVEs, tecnicas ATT&CK y grafo de
entidades. Todo ocurre en una sola transaccion: o entra entero o no entra nada.

Para engancharlo en main.py. El repositorio de agentes es hermano del de la app y su
nombre lleva guion, asi que no se puede importar como paquete:

    import sys
    from pathlib import Path
    sys.path.insert(0, str(
        Path(__file__).resolve().parent.parent / "Agentes-CyberKB" / "Editor" / "Agente-BBDD"
    ))
    from agente_bbdd import router as bbdd_router
    app.include_router(bbdd_router)
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

# Modulos de la aplicacion. Estan en sys.path porque main.py los carga primero,
# igual que el agente Escritor importa document_parser.
import claude_service as ai
from database import SessionLocal
from models import (
    CVE,
    Command,
    EntityRelation,
    GraphEntity,
    MitreTechnique,
    Note,
    Tool,
    entity_note_map,
)
from layers.workspace_auth import get_current_workspace_id

BASE_DIR = Path(__file__).resolve().parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))

LONGITUDES = CFG["longitudes"]
INCREMENTAR = CFG["comportamiento"]["incrementar_contadores"]
CONSERVAR = CFG["comportamiento"]["conservar_valor_si_el_nuevo_esta_vacio"]
ERRORES = CFG["errores"]

OBSI_URL = os.getenv("OBSI_URL", CFG["obsi"]["url"])
OBSI_TIMEOUT = CFG["obsi"]["timeout_segundos"]

router = APIRouter(prefix="/api/bbdd", tags=["bbdd"])


class Agrupacion(BaseModel):
    """Lo que envia el Agrupador."""

    id_resumen: str
    titulo: str
    resumen: str
    category: str = "teoria"
    subcategory: str | None = None
    tags: list[str] = []
    archivo_original: str | None = None
    source: str | None = None
    timestamp: str | None = None
    tools: list[dict] = []
    commands: list[dict] = []
    cves: list[dict] = []
    mitre: list[dict] = []
    entities: list[dict] = []
    relations: list[list[str]] = []


# ------------------------------------------------------------------- utilidades


def _texto(valor, limite: int | None = None) -> str:
    limpio = str(valor or "").strip()
    return limpio[:limite] if limite else limpio


def _usos_json(valor) -> str | None:
    """`Tool.use_cases` se lee en main.py como `json.loads(...)` (lista de
    strings, ver ToolCreate/_tool_dict): Agrupador solo entrega una frase, asi
    que se envuelve en una lista de un elemento en vez de guardar texto plano,
    que rompia esa lectura con un JSONDecodeError (visto en un simulacro real,
    2026-09-28)."""
    texto = _texto(valor)
    return json.dumps([texto], ensure_ascii=False) if texto else None


def _fusionar(fila, campo: str, valor) -> None:
    """Escribe el valor nuevo sobre la fila existente.

    Un valor nuevo vacio no borra lo que ya habia: un documento que menciona una
    herramienta de pasada no debe vaciar la descripcion que aporto otro mejor.
    """
    if valor in (None, "", []) and CONSERVAR:
        return
    setattr(fila, campo, valor)


# ----------------------------------------------------------------------- tablas


def _nota(db: Session, datos: Agrupacion, workspace_id: int) -> Note:
    """Crea o actualiza la nota. Es la fila de la que cuelga todo lo demas."""
    titulo = _texto(datos.titulo, LONGITUDES["note_title"]) or "Sin titulo"
    fichero = _texto(datos.archivo_original, 500) or None
    etiquetas = json.dumps(datos.tags, ensure_ascii=False)

    # notes no tiene restriccion UNIQUE, asi que la identidad se reconstruye con
    # titulo y fichero de origen: es lo que hace idempotente un reintento.
    fila = db.execute(
        select(Note).where(
            Note.workspace_id == workspace_id,
            Note.title == titulo,
            Note.source_file == fichero,
        )
    ).scalars().first()

    if fila is None:
        fila = Note(
            workspace_id=workspace_id,
            title=titulo,
            content=datos.resumen,
            category=_texto(datos.category, LONGITUDES["note_category"]) or "teoria",
            subcategory=_texto(datos.subcategory, LONGITUDES["note_subcategory"]) or None,
            summary=datos.resumen,
            tags=etiquetas,
            source_file=fichero,
        )
        db.add(fila)
    else:
        _fusionar(fila, "content", datos.resumen)
        _fusionar(fila, "summary", datos.resumen)
        # Un reanalisis (extract/reindex-all/forense) no debe pisar la
        # categoria/tags de una nota que ya existia -- pudo haberse curado a
        # mano, o venir de una clasificacion especializada (Forense). Solo se
        # actualizan en una ingesta nueva real (source distinto de
        # "app-reextract"). Antes esto se "arreglaba" restaurando el valor
        # desde main.py despues de esta llamada, pero era una carrera de
        # tiempos: si esta peticion tardaba mas que el timeout del llamador,
        # el commit de aqui llegaba tarde y pisaba la restauracion igualmente
        # (visto con datos reales, 2026-09-29). Arreglado en el origen.
        if datos.source != "app-reextract":
            _fusionar(fila, "category", _texto(datos.category, LONGITUDES["note_category"]))
            _fusionar(fila, "subcategory", _texto(datos.subcategory, LONGITUDES["note_subcategory"]))
            _fusionar(fila, "tags", etiquetas)

    db.flush()
    return fila


def _catalogo(nombre: str, tipo_propuesto: str) -> tuple[str | None, str]:
    """Consulta el catalogo curado de la app: URL y tipo de una herramienta conocida.

    La URL nunca la propone el Agrupador. Pedirle enlaces a un modelo produce
    direcciones verosimiles e inexistentes, y aqui hay 96 verificadas a mano.
    El tipo si acepta lo que diga el Agrupador cuando el catalogo no conoce la
    herramienta, porque ahi su criterio alcanza mas que una lista cerrada.
    """
    clave = nombre.lower()
    url = _texto(ai.KNOWN_TOOLS.get(clave), LONGITUDES["tool_url"]) or None
    if clave in ai.WEB_RESOURCES:
        return url, "web"
    return url, "web" if tipo_propuesto == "web" else "software"


def _herramientas(db: Session, nota: Note, datos: Agrupacion) -> list[int]:
    """tools.name es UNIQUE: hay que buscar sin distinguir mayusculas.

    Devuelve los ids de las filas tocadas (no solo el recuento): Obsi los
    necesita para releer exactamente esas filas y sincronizar el vault.
    """
    ids: list[int] = []
    for bruto in datos.tools:
        nombre = _texto(bruto.get("name"), LONGITUDES["tool_name"])
        if not nombre:
            continue

        url, tipo = _catalogo(nombre, _texto(bruto.get("tool_type")))

        fila = db.execute(
            select(Tool).where(
                Tool.workspace_id == nota.workspace_id,
                Tool.name.ilike(nombre),
            )
        ).scalars().first()

        if fila is None:
            fila = Tool(
                workspace_id=nota.workspace_id,
                name=nombre,
                url=url,
                description=_texto(bruto.get("description")) or None,
                tool_type=tipo,
                use_cases=_usos_json(bruto.get("use_cases")),
                requires_api=bool(bruto.get("requires_api")),
                category=_texto(datos.category, LONGITUDES["tool_category"]) or None,
                mention_count=1,
            )
            db.add(fila)
        else:
            # url va por _fusionar: si el catalogo no la conoce devuelve None y
            # no debe borrar la que ya hubiera.
            _fusionar(fila, "url", url)
            _fusionar(fila, "description", _texto(bruto.get("description")))
            _fusionar(fila, "use_cases", _usos_json(bruto.get("use_cases")))
            if bruto.get("requires_api"):
                fila.requires_api = True
            if INCREMENTAR:
                fila.mention_count = (fila.mention_count or 0) + 1

        db.flush()
        if fila not in nota.tools:
            nota.tools.append(fila)
        ids.append(fila.id)
    return ids


def _comandos(db: Session, nota: Note, datos: Agrupacion) -> list[int]:
    """commands no tiene UNIQUE: sin este filtro, cada reintento duplicaria filas.

    Devuelve los ids de las filas tocadas (no solo el recuento): Obsi los
    necesita para releer exactamente esas filas y sincronizar el vault.
    """
    categoria = _texto(datos.category, LONGITUDES["command_category"]) or None
    etiquetas = json.dumps(datos.tags, ensure_ascii=False)
    ids: list[int] = []

    for bruto in datos.commands:
        linea = _texto(bruto.get("command"))
        if not linea:
            continue

        fila = db.execute(
            select(Command).where(
                Command.workspace_id == nota.workspace_id,
                Command.command == linea,
                Command.note_id == nota.id,
            )
        ).scalars().first()

        banderas = json.dumps(bruto.get("flags") or [], ensure_ascii=False)

        if fila is None:
            fila = Command(
                workspace_id=nota.workspace_id,
                command=linea,
                description=_texto(bruto.get("description")) or None,
                tool_name=_texto(bruto.get("tool_name"), LONGITUDES["command_tool_name"]) or None,
                os=_texto(bruto.get("os"), LONGITUDES["command_os"]) or "linux",
                flags=banderas,
                tags=etiquetas,
                category=categoria,
                note_id=nota.id,
            )
            db.add(fila)
        else:
            _fusionar(fila, "description", _texto(bruto.get("description")))
            _fusionar(fila, "tool_name", _texto(bruto.get("tool_name"), LONGITUDES["command_tool_name"]))
            _fusionar(fila, "os", _texto(bruto.get("os"), LONGITUDES["command_os"]))
            _fusionar(fila, "flags", banderas)

        db.flush()
        ids.append(fila.id)

    return ids


def _cves(db: Session, nota: Note, datos: Agrupacion) -> list[str]:
    """cves.cve_id es UNIQUE y global: el mismo CVE lo citan varios documentos.

    Devuelve los `cve_id` tocados (no ids numericos ni recuento): es la clave
    con la que el vault identifica a un CVE (`migrate_to_obsidian.py` usa
    `cve_id`, no el id de fila, como identidad de la nota), asi que es lo que
    Obsi necesita para localizar/crear la nota correcta.
    """
    ids: list[str] = []
    for bruto in datos.cves:
        identificador = _texto(bruto.get("cve_id"), LONGITUDES["cve_id"]).upper()
        if not identificador:
            continue

        puntos = bruto.get("cvss")
        puntos = puntos if isinstance(puntos, (int, float)) and 0 <= puntos <= 10 else None

        fila = db.execute(
            select(CVE).where(
                CVE.workspace_id == nota.workspace_id,
                CVE.cve_id == identificador,
            )
        ).scalars().first()

        if fila is None:
            fila = CVE(
                workspace_id=nota.workspace_id,
                cve_id=identificador,
                title=_texto(bruto.get("title"), LONGITUDES["cve_title"]) or None,
                description=_texto(bruto.get("description")) or None,
                severity=_texto(bruto.get("severity"), LONGITUDES["cve_severity"]) or None,
                cvss=puntos,
                affected=_texto(bruto.get("affected")) or None,
                note_id=nota.id,
            )
            db.add(fila)
        else:
            _fusionar(fila, "title", _texto(bruto.get("title"), LONGITUDES["cve_title"]))
            _fusionar(fila, "description", _texto(bruto.get("description")))
            _fusionar(fila, "severity", _texto(bruto.get("severity"), LONGITUDES["cve_severity"]))
            _fusionar(fila, "cvss", puntos)
            _fusionar(fila, "affected", _texto(bruto.get("affected")))
            # Un CVE huerfano se adopta: sin esto queda atado solo al primer
            # documento que lo cito y los demas lo pierden de vista.
            if fila.note_id is None:
                fila.note_id = nota.id

        db.flush()
        ids.append(fila.cve_id)

    return ids


def _mitre(db: Session, nota: Note, datos: Agrupacion) -> list[str]:
    """Devuelve los `technique_id` tocados (no ids numericos ni recuento): es la
    clave con la que el vault identifica a una tecnica MITRE (una nota agrega
    todas las filas que comparten `technique_id`, ver `migrate_to_obsidian.py`),
    asi que es lo que Obsi necesita para localizar/crear la nota correcta.
    """
    ids: list[str] = []
    for bruto in datos.mitre:
        identificador = _texto(bruto.get("technique_id"), LONGITUDES["mitre_technique_id"]).upper()
        if not identificador:
            continue

        fila = db.execute(
            select(MitreTechnique).where(
                MitreTechnique.workspace_id == nota.workspace_id,
                MitreTechnique.technique_id == identificador,
                MitreTechnique.note_id == nota.id,
            )
        ).scalars().first()

        nombre = _texto(bruto.get("technique_name"), LONGITUDES["mitre_technique_name"])
        tactica = _texto(bruto.get("tactic"), 100)
        contexto = _texto(bruto.get("context_snippet"))

        if fila is None:
            fila = MitreTechnique(
                workspace_id=nota.workspace_id,
                note_id=nota.id,
                technique_id=identificador,
                technique_name=nombre or None,
                tactic=tactica or None,
                context_snippet=contexto or None,
            )
            db.add(fila)
        else:
            _fusionar(fila, "technique_name", nombre)
            _fusionar(fila, "tactic", tactica)
            _fusionar(fila, "context_snippet", contexto)

        db.flush()
        ids.append(fila.technique_id)

    return ids


def _entidades(db: Session, nota: Note, datos: Agrupacion) -> dict[str, GraphEntity]:
    """graph_entities.name es UNIQUE. Devuelve el mapa que necesitan las relaciones."""
    mapa: dict[str, GraphEntity] = {}

    for bruto in datos.entities:
        nombre = _texto(bruto.get("name"), LONGITUDES["entity_name"])
        if not nombre:
            continue

        fila = db.execute(
            select(GraphEntity).where(
                GraphEntity.workspace_id == nota.workspace_id,
                GraphEntity.name.ilike(nombre),
            )
        ).scalars().first()

        if fila is None:
            fila = GraphEntity(
                workspace_id=nota.workspace_id,
                name=nombre,
                entity_type=_texto(bruto.get("type"), LONGITUDES["entity_type"]) or "concept",
                description=_texto(bruto.get("description")) or None,
                frequency=1,
            )
            db.add(fila)
        else:
            _fusionar(fila, "description", _texto(bruto.get("description")))
            _fusionar(fila, "entity_type", _texto(bruto.get("type"), LONGITUDES["entity_type"]))
            if INCREMENTAR:
                fila.frequency = (fila.frequency or 0) + 1

        db.flush()

        vinculo = db.execute(
            select(entity_note_map).where(
                entity_note_map.c.workspace_id == nota.workspace_id,
                entity_note_map.c.entity_id == fila.id,
                entity_note_map.c.note_id == nota.id,
            )
        ).first()
        if vinculo is None:
            db.execute(
                entity_note_map.insert().values(
                    workspace_id=nota.workspace_id,
                    entity_id=fila.id,
                    note_id=nota.id,
                )
            )

        mapa[nombre.lower()] = fila

    return mapa


def _relaciones(
    db: Session,
    mapa: dict[str, GraphEntity],
    pares: list[list[str]],
    workspace_id: int,
) -> int:
    """El UNIQUE es (entity_a_id, entity_b_id), que no es simetrico: hay que
    ordenar el par por id o la misma arista entra dos veces del reves."""
    tocadas = 0
    # Un par ya tratado en esta misma llamada no esta aun en la base (falta el
    # flush), asi que el select no lo ve y se intentaria insertar dos veces.
    vistos: set[tuple[int, int]] = set()

    for par in pares:
        if not isinstance(par, list) or len(par) != 2:
            continue
        a = mapa.get(_texto(par[0]).lower())
        b = mapa.get(_texto(par[1]).lower())
        if (
            a is None
            or b is None
            or a.id == b.id
            or a.workspace_id != workspace_id
            or b.workspace_id != workspace_id
        ):
            continue

        menor, mayor = min(a.id, b.id), max(a.id, b.id)
        if (menor, mayor) in vistos:
            continue
        vistos.add((menor, mayor))

        fila = db.execute(
            select(EntityRelation).where(
                EntityRelation.workspace_id == workspace_id,
                EntityRelation.entity_a_id == menor,
                EntityRelation.entity_b_id == mayor,
            )
        ).scalars().first()

        if fila is None:
            db.add(
                EntityRelation(
                    workspace_id=workspace_id,
                    entity_a_id=menor,
                    entity_b_id=mayor,
                    weight=1,
                )
            )
        elif INCREMENTAR:
            fila.weight = (fila.weight or 0) + 1
        tocadas += 1

    db.flush()
    return tocadas


# ---------------------------------------------------------------------- entrega


def _entregar_obsi(payload: dict, workspace_id: int, cookie_header: str | None) -> bool:
    """Avisa a Obsi de que hay filas nuevas/actualizadas que sincronizar en el
    vault. Fallo blando (ver Editor/Obsi/DECISIONES_OBSI.md §7): la BBDD ya esta
    guardada, que Obsi no responda no invalida el trabajo de este agente ni debe
    obligar a repetir la cadena entera desde el Agrupador.
    """
    if not OBSI_URL:
        return False
    try:
        headers = {}
        if cookie_header and httpx.URL(OBSI_URL).host in {"localhost", "127.0.0.1", "::1"}:
            headers["cookie"] = cookie_header
        respuesta = httpx.post(
            OBSI_URL,
            params={"workspace_id": workspace_id},
            json=payload,
            headers=headers,
            timeout=OBSI_TIMEOUT,
        )
        respuesta.raise_for_status()
        return True
    except httpx.HTTPError:
        return False


# ----------------------------------------------------------------- orquestacion


try:
    import progreso  # progreso en vivo del pipeline (opcional: solo dentro de la app)
except Exception:
    progreso = None


def _procesar(
    datos: Agrupacion,
    workspace_id: int,
    cookie_header: str | None = None,
) -> dict:
    if progreso:
        progreso.set_paso("bbdd", workspace_id)
    db = SessionLocal()
    try:
        nota = _nota(db, datos, workspace_id)
        herramientas_ids = _herramientas(db, nota, datos)
        comandos_ids = _comandos(db, nota, datos)
        cves_ids = _cves(db, nota, datos)
        mitre_ids = _mitre(db, nota, datos)
        mapa = _entidades(db, nota, datos)
        relaciones = _relaciones(db, mapa, datos.relations, workspace_id)

        db.commit()
        # Capturado como valor plano ANTES de cerrar la sesion: tras el commit,
        # SQLAlchemy expira los atributos del objeto, y leer `nota.id` despues
        # de `db.close()` dispara `DetachedInstanceError`, no un `int`.
        nota_id = nota.id
    except Exception:
        # Una escritura a medias deja la base incoherente y el reintento no
        # tendria forma de saber por donde se quedo.
        db.rollback()
        raise HTTPException(500, ERRORES["generico"])
    finally:
        db.close()

    # Ids ademas del recuento: Obsi los necesita para releer exactamente estas
    # filas (ya confirmadas en SQLite) y sincronizar el vault sin tener que
    # recalcular relaciones el solo. Se le pasan justo despues del commit, nunca
    # antes: Obsi no debe releer una fila que todavia no esta confirmada.
    ids_obsi = {
        "nota_id": nota_id,
        "herramientas_ids": herramientas_ids,
        "comandos_ids": comandos_ids,
        "cves_ids": cves_ids,
        "mitre_ids": mitre_ids,
    }

    return {
        "id_resumen": datos.id_resumen,
        "guardado": True,
        **ids_obsi,
        "herramientas": len(herramientas_ids),
        "comandos": len(comandos_ids),
        "cves": len(cves_ids),
        "mitre": len(mitre_ids),
        "entidades": len(mapa),
        "relaciones": relaciones,
        "obsi_entregado": _entregar_obsi(ids_obsi, workspace_id, cookie_header),
    }


@router.post("/ingesta")
def ingesta(
    datos: Agrupacion,
    request: Request,
    workspace_id: int = Depends(get_current_workspace_id),
):
    """Entrada del Agrupador: la agrupacion lista para repartir entre tablas.

    Sincrono: llama de vuelta a Obsi en este mismo servidor. Ver la nota en
    `cinefilo.transcribir` sobre por que no puede ser `async def`.
    """
    return _procesar(datos, workspace_id, request.headers.get("cookie"))
