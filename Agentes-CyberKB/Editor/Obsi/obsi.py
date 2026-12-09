"""Agente Obsi de CyberKB.

Ultimo eslabon de la cadena de ingesta: recibe de Agente-BBDD los ids de las
filas que acaba de confirmar en SQLite, las relee directamente de la base de
datos y sincroniza el vault de Obsidian con ellas (crea, actualiza o borra
notas huerfanas), agrupando cada nota en la carpeta que le corresponde segun
el tipo de entidad.

Ruta de la cadena: Agrupador -> Agente-BBDD -> Obsi -> vault de Obsidian.
Ver Editor/Obsi/DECISIONES_OBSI.md para el porque de cada decision de diseno.

Para engancharlo en main.py. El repositorio de agentes es hermano del de la app y su
nombre lleva guion, asi que no se puede importar como paquete:

    import sys
    from pathlib import Path
    sys.path.insert(0, str(
        Path(__file__).resolve().parent.parent / "Agentes-CyberKB" / "Editor" / "Obsi"
    ))
    from obsi import router as obsi_router
    app.include_router(obsi_router)
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

# Modulos de la aplicacion. Estan en sys.path porque main.py los carga primero,
# igual que el agente Agente-BBDD importa database/models.
import database
from database import SessionLocal
from models import CVE, Command, MitreTechnique, Note, Tool

# vault_lib.py vive en esta misma carpeta: no hace falta sys.path extra.
import vault_lib as vl

BASE_DIR = Path(__file__).resolve().parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
ERRORES = CFG["errores"]

# database.py ya resuelve la raiz real de la app (y contempla el caso de un
# build empaquetado con PyInstaller, ver `_runtime_dir()` ahi mismo) -- se
# reutiliza esa misma ancla en vez de recalcularla con Path(__file__), que
# apuntaria al repo de agentes (hermano), no al de la app.
PROJECT_ROOT = database.RUNTIME_DIR
VAULT_DIR = Path(
    os.getenv("OBSIDIAN_VAULT_DIR") or (PROJECT_ROOT / CFG["vault"]["directorio_por_defecto"])
).resolve()

router = APIRouter(prefix="/api/obsi", tags=["obsi"])


class IdsSync(BaseModel):
    """Lo que envia Agente-BBDD (o el frontend, en un reintento aislado).

    Los tipos de id no son homogeneos a proposito: herramientas/comandos usan el
    id numerico de fila; cves/mitre usan cve_id/technique_id (texto), que es como
    el vault ya identifica a esos dos tipos (una nota por identificador unico, no
    por fila — ver vault_lib.py).
    """

    # Un nombre de campo mal escrito se ignoraria y la llamada "sincronizaria" nada.
    model_config = {"extra": "forbid"}

    nota_id: int | None = None
    herramientas_ids: list[int] = []
    comandos_ids: list[int] = []
    cves_ids: list[str] = []
    mitre_ids: list[str] = []


# --------------------------------------------------------------- construccion


def _relacionadas_de_nota(nota: Note) -> list[str]:
    rel = [vl.wl(vl.sanitize(t.name, f"Herramienta-{t.id}")) for t in nota.tools]
    rel += [vl.wl(vl.sanitize(c.cve_id, f"CVE-{c.id}")) for c in nota.cves]
    tecnicas_vistas: set[str] = set()
    for m in nota.mitre_techniques:
        tid = (m.technique_id or "").strip()
        if tid and tid not in tecnicas_vistas:
            tecnicas_vistas.add(tid)
            rel.append(vl.wl(f"Tecnica-MITRE-{vl.sanitize(tid, tid)}"))
    rel += [vl.wl(f"Comando-{c.id}") for c in nota.commands]
    return rel


def _sync_nota(db: Session, nota_id: int, resultado: dict, index=None) -> None:
    nota = db.get(Note, nota_id)
    if nota is None:
        return

    fields = {
        "id": nota.id,
        "title": nota.title,
        "category": nota.category,
        "subcategory": nota.subcategory,
        "tags": vl.parse_tags(nota.tags),
        "source_file": nota.source_file,
        "summary": nota.summary,
        "content": nota.content,
        "fecha_actualizacion": nota.updated_at or nota.created_at,
    }
    base, body = vl.build_nota(fields, _relacionadas_de_nota(nota))
    _escribir(resultado, "nota", f"nota-{nota.id}", base, body, index)


def _sync_herramientas(db: Session, ids: list[int], resultado: dict, index=None) -> None:
    for tid in ids:
        tool = db.get(Tool, tid)
        if tool is None:
            continue
        related = [vl.wl(vl.sanitize(n.title, f"Nota-{n.id}")) for n in tool.tools]
        fields = {
            "id": tool.id,
            "name": tool.name,
            "url": tool.url,
            "category": tool.category,
            "tool_type": tool.tool_type,
            "description": tool.description,
            "use_cases": tool.use_cases,
            "fecha_actualizacion": tool.updated_at or tool.created_at,
        }
        base, body = vl.build_herramienta(fields, related)
        _escribir(resultado, "herramienta", f"herramienta-{tool.id}", base, body, index)


def _sync_comandos(db: Session, ids: list[int], resultado: dict, index=None) -> None:
    for cid in ids:
        cmd = db.get(Command, cid)
        if cmd is None:
            continue
        related = []
        if cmd.note_id:
            nota = db.get(Note, cmd.note_id)
            if nota is not None:
                related.append(vl.wl(vl.sanitize(nota.title, f"Nota-{nota.id}")))
        if cmd.tool_name:
            tool = db.execute(select(Tool).where(Tool.name.ilike(cmd.tool_name))).scalars().first()
            if tool is not None:
                related.append(vl.wl(vl.sanitize(tool.name, f"Herramienta-{tool.id}")))

        fields = {
            "id": cmd.id,
            "command": cmd.command,
            "os": cmd.os,
            "category": cmd.category,
            "tool_name": cmd.tool_name,
            "description": cmd.description,
            "flags": vl.parse_tags(cmd.flags),
            "fecha_actualizacion": cmd.created_at,
        }
        base, body = vl.build_comando(fields, related)
        _escribir(resultado, "comando", f"comando-{cmd.id}", base, body, index)


def _sync_cves(db: Session, ids: list[str], resultado: dict, index=None) -> None:
    for cve_id in ids:
        cve = db.execute(select(CVE).where(CVE.cve_id == cve_id)).scalars().first()
        if cve is None:
            continue
        related = []
        if cve.note_id:
            nota = db.get(Note, cve.note_id)
            if nota is not None:
                related.append(vl.wl(vl.sanitize(nota.title, f"Nota-{nota.id}")))

        fields = {
            "id": cve.cve_id,
            "title": cve.title,
            "severity": cve.severity,
            "cvss": cve.cvss,
            "affected": cve.affected,
            "description": cve.description,
            "fecha_actualizacion": cve.created_at,
        }
        base, body = vl.build_cve(fields, related)
        _escribir(resultado, "cve", f"cve-{cve.cve_id}", base, body, index)


def _sync_mitre(db: Session, ids: list[str], resultado: dict, index=None) -> None:
    for tecnica_id in ids:
        filas = db.execute(
            select(MitreTechnique).where(MitreTechnique.technique_id == tecnica_id)
        ).scalars().all()
        if not filas:
            continue

        nombre = next((f.technique_name for f in filas if f.technique_name), None)
        tactica = next((f.tactic for f in filas if f.tactic), None)
        snippets = [f.context_snippet for f in filas if f.context_snippet]
        note_ids = {f.note_id for f in filas if f.note_id}

        related = []
        for nid in note_ids:
            nota = db.get(Note, nid)
            if nota is not None:
                related.append(vl.wl(vl.sanitize(nota.title, f"Nota-{nota.id}")))

        fields = {
            "id": tecnica_id,
            "name": nombre,
            "tactic": tactica,
            "snippets": snippets,
            "fecha_actualizacion": None,
        }
        base, body = vl.build_tecnica_mitre(fields, related)
        _escribir(resultado, "tecnica-mitre", f"tecnica-mitre-{tecnica_id}", base, body, index)


def _escribir(resultado: dict, tipo: str, entity_id: str, base: str, body: str,
              index: "vl.VaultIndex | None" = None) -> None:
    relativa, accion, borrada = vl.write_synced(VAULT_DIR, tipo, entity_id, base, body, index=index)
    if accion == "creada":
        resultado["notas_creadas"].append(relativa)
    else:
        resultado["notas_actualizadas"].append(relativa)
    if borrada:
        resultado["notas_borradas"].append(borrada)


# ----------------------------------------------------------------- orquestacion


try:
    import progreso  # progreso en vivo del pipeline (opcional: solo dentro de la app)
except Exception:
    progreso = None


def _procesar(datos: IdsSync) -> dict:
    if progreso:
        progreso.set_paso("obsi")
    resultado: dict = {"notas_creadas": [], "notas_actualizadas": [], "notas_borradas": []}
    db = SessionLocal()
    try:
        # Un solo escaneo del vault para toda la pasada (antes se re-escaneaba
        # la carpeta por cada entidad → ~1,2 s por guardado en vaults grandes).
        index = vl.build_index(VAULT_DIR)
        if datos.nota_id is not None:
            _sync_nota(db, datos.nota_id, resultado, index)
        _sync_herramientas(db, datos.herramientas_ids, resultado, index)
        _sync_comandos(db, datos.comandos_ids, resultado, index)
        _sync_cves(db, datos.cves_ids, resultado, index)
        _sync_mitre(db, datos.mitre_ids, resultado, index)
    except Exception:
        # No se toca la BBDD en ningun momento (solo lectura): el vault puede
        # haber quedado con una escritura parcial, pero eso no arriesga los
        # datos de la app. El mensaje es el que pidio el usuario para que el
        # frontend pueda ofrecer "Reintentar" sobre el grafo especificamente.
        raise HTTPException(500, ERRORES["generico"])
    finally:
        db.close()

    return {"sincronizado": True, **resultado}


@router.post("/sync")
async def sync(datos: IdsSync):
    """Entrada de Agente-BBDD (o de un reintento aislado desde el frontend):
    ids ya confirmados en SQLite que hay que reflejar en el vault de Obsidian.
    """
    return _procesar(datos)


# Carpeta del vault -> tipo de nodo que ya entiende la pestana GRAFO de la app.
_TIPO_CARPETA = {
    "Notas": "concept",
    "Herramientas": "tool",
    "CVEs": "vuln",
    "Tecnicas-MITRE": "mitre",
    "Comandos": "protocol",
}
_WIKILINK = re.compile(r"\[\[([^\]|#]+)")


@router.get("/graph")
def grafo_vault():
    """Grafo del vault leido de los .md (nodos = archivos, aristas = [[wikilinks]]).
    Misma forma que /api/graph para que la pestana GRAFO lo dibuje igual."""
    archivos = {}
    for carpeta, tipo in _TIPO_CARPETA.items():
        for ruta in sorted((VAULT_DIR / carpeta).glob("*.md")):
            archivos[ruta.stem] = (carpeta, tipo, ruta)
    ids = {nombre: i for i, nombre in enumerate(archivos, 1)}

    pares = {}
    for nombre, (_, _, ruta) in archivos.items():
        try:
            texto = ruta.read_text(encoding="utf-8")
        except OSError:
            continue
        for destino in {d.strip() for d in _WIKILINK.findall(texto)}:
            if destino in ids and destino != nombre:
                clave = tuple(sorted((ids[nombre], ids[destino])))
                pares[clave] = pares.get(clave, 0) + 1

    grado = {}
    for a, b in pares:
        grado[a] = grado.get(a, 0) + 1
        grado[b] = grado.get(b, 0) + 1

    nodos = [
        {
            "id": ids[nombre],
            "name": nombre.replace("-", " ") if carpeta != "Notas" else nombre,
            "type": tipo,
            "description": f"{carpeta}/{nombre}.md",
            "frequency": max(grado.get(ids[nombre], 0), 1),
            "notes": [],
        }
        for nombre, (carpeta, tipo, _) in archivos.items()
    ]
    return {
        "nodes": nodos,
        "edges": [{"a": a, "b": b, "weight": w} for (a, b), w in pares.items()],
    }


# ------------------------------------- propagacion de cambios de la BBDD al vault
#
# Cualquier borrado o modificacion de una fila (nota, herramienta, comando, CVE,
# tecnica MITRE) hecha por la app se refleja en el vault tras el commit. Se engancha
# a los eventos de SQLAlchemy en vez de a cada endpoint, asi tambien cubre los
# borrados en cascada (borrar una nota arrastra sus comandos, CVE y tecnicas).
#
# Las filas nuevas NO se tocan aqui: las crea la cadena de agentes y Obsi las
# sincroniza por ids (ver /sync). Un fallo de esta propagacion nunca rompe el
# commit de la app: el dato ya esta guardado, el vault se puede reconciliar luego.

from sqlalchemy import event

_PEND = "obsi_pend"
_registrado = False


def _clave(obj):
    """(tipo del vault, id de frontmatter, referencia para releer la fila) o None."""
    if isinstance(obj, Note):
        return ("nota", f"nota-{obj.id}", obj.id)
    if isinstance(obj, Tool):
        return ("herramienta", f"herramienta-{obj.id}", obj.id)
    if isinstance(obj, Command):
        return ("comando", f"comando-{obj.id}", obj.id)
    if isinstance(obj, CVE):
        return ("cve", f"cve-{obj.cve_id}", obj.cve_id)
    if isinstance(obj, MitreTechnique):
        return ("tecnica-mitre", f"tecnica-mitre-{obj.technique_id}", obj.technique_id)
    return None


def _pend(session) -> dict:
    return session.info.setdefault(_PEND, {"cambiadas": {}, "borradas": {}, "masivo": False})


def _tras_flush(session, _contexto) -> None:
    for obj in list(session.deleted):
        c = _clave(obj)
        if c:
            _pend(session)["borradas"][(c[0], c[1])] = c[2]
    for obj in list(session.dirty):
        c = _clave(obj)
        if c and session.is_modified(obj, include_collections=True):
            _pend(session)["cambiadas"][(c[0], c[1])] = c[2]


def _tras_borrado_masivo(contexto) -> None:
    # query.delete() no pasa por los eventos por fila (p. ej. DELETE /api/notes/all).
    _pend(contexto.session)["masivo"] = True


def _tras_commit(session) -> None:
    pend = session.info.pop(_PEND, None)
    if not pend or not (pend["cambiadas"] or pend["borradas"] or pend["masivo"]):
        return
    try:
        _aplicar(pend)
    except Exception as exc:  # el vault es secundario: nunca rompe el commit
        print(f"[obsi] no se pudo propagar el cambio al vault: {exc!r}")


def _tras_rollback(session) -> None:
    session.info.pop(_PEND, None)


def _existe(db: Session, tipo: str, entity_id: str) -> bool:
    if tipo == "cve":
        ref = entity_id.removeprefix("cve-")
        return db.execute(select(CVE.id).where(CVE.cve_id == ref)).first() is not None
    if tipo == "tecnica-mitre":
        ref = entity_id.removeprefix("tecnica-mitre-")
        return db.execute(
            select(MitreTechnique.id).where(MitreTechnique.technique_id == ref)
        ).first() is not None
    modelo = {"nota": Note, "herramienta": Tool, "comando": Command}[tipo]
    try:
        return db.get(modelo, int(entity_id.rsplit("-", 1)[1])) is not None
    except (ValueError, IndexError):
        return True  # id que no entendemos: no se borra nada por si acaso


def _quitar_backlinks(nombres: set[str]) -> None:
    """Quita de los .md que sobreviven las lineas que son solo `[[nombre]]`
    apuntando a un archivo ya borrado (la relacion se escribe una por linea)."""
    if not nombres:
        return
    objetivos = {f"[[{n}]]" for n in nombres}
    for ruta in VAULT_DIR.rglob("*.md"):
        try:
            texto = ruta.read_bytes().decode("utf-8")
        except OSError:
            continue
        lineas = texto.splitlines(keepends=True)
        nuevas = [l for l in lineas if l.strip() not in objetivos]
        if len(nuevas) != len(lineas):
            ruta.write_bytes("".join(nuevas).encode("utf-8"))


def _borrar_del_vault(tipo: str, entity_id: str, borrados: set[str]) -> None:
    archivo = vl.find_by_id(VAULT_DIR, tipo, entity_id)
    if archivo is not None:
        archivo.unlink(missing_ok=True)
        borrados.add(archivo.stem)


def _reconciliar_huerfanas(db: Session, borrados: set[str]) -> None:
    """Tras un borrado masivo: quita del vault todo archivo cuya fila ya no existe."""
    for tipo, carpeta in vl.SUBFOLDERS.items():
        for ruta in list((VAULT_DIR / carpeta).glob("*.md")):
            entity_id = None
            try:
                with ruta.open("r", encoding="utf-8") as f:
                    for i, linea in enumerate(f):
                        if i > 6:
                            break
                        m = vl._ID_LINE.match(linea)
                        if m:
                            entity_id = m.group(1)
                            break
            except OSError:
                continue
            if entity_id and not _existe(db, tipo, entity_id):
                ruta.unlink(missing_ok=True)
                borrados.add(ruta.stem)


def _aplicar(pend: dict) -> None:
    db = SessionLocal()
    resultado: dict = {"notas_creadas": [], "notas_actualizadas": [], "notas_borradas": []}
    borrados: set[str] = set()
    try:
        cambiadas = dict(pend["cambiadas"])
        for (tipo, eid), ref in pend["borradas"].items():
            if _existe(db, tipo, eid):
                # Otra fila sigue ahi (p. ej. la misma tecnica MITRE en otra nota):
                # el archivo se queda y se reescribe sin la fila borrada.
                cambiadas[(tipo, eid)] = ref
            else:
                _borrar_del_vault(tipo, eid, borrados)

        ids = IdsSync()
        for (tipo, _eid), ref in cambiadas.items():
            if tipo == "nota":
                nota = db.get(Note, ref)
                if nota is None:
                    continue
                ids.nota_id = ref
                # Sus hijos enlazan a la nota por titulo: si cambia, hay que reescribirlos.
                ids.herramientas_ids += [t.id for t in nota.tools]
                ids.comandos_ids += [c.id for c in nota.commands]
                ids.cves_ids += [c.cve_id for c in nota.cves]
                ids.mitre_ids += [m.technique_id for m in nota.mitre_techniques]
            elif tipo == "herramienta":
                ids.herramientas_ids.append(ref)
                tool = db.get(Tool, ref)
                if tool is not None:
                    # Las notas enlazan a la herramienta por nombre.
                    for n in tool.tools:
                        _sync_nota(db, n.id, resultado)
            elif tipo == "comando":
                ids.comandos_ids.append(ref)
            elif tipo == "cve":
                ids.cves_ids.append(ref)
            elif tipo == "tecnica-mitre":
                ids.mitre_ids.append(ref)

        _sync_herramientas(db, sorted(set(ids.herramientas_ids)), resultado)
        _sync_comandos(db, sorted(set(ids.comandos_ids)), resultado)
        _sync_cves(db, sorted(set(ids.cves_ids)), resultado)
        _sync_mitre(db, sorted(set(ids.mitre_ids)), resultado)
        if ids.nota_id is not None:
            _sync_nota(db, ids.nota_id, resultado)

        if pend["masivo"]:
            _reconciliar_huerfanas(db, borrados)
        for ruta in resultado["notas_borradas"]:  # archivos con titulo anterior
            borrados.add(Path(ruta).stem)
        _quitar_backlinks(borrados)
    finally:
        db.close()


def registrar_propagacion_a_vault() -> None:
    """Engancha la propagacion BBDD -> vault. Idempotente; llamar una vez al arrancar."""
    global _registrado
    if _registrado:
        return
    event.listen(Session, "after_flush", _tras_flush)
    event.listen(Session, "after_bulk_delete", _tras_borrado_masivo)
    event.listen(Session, "after_commit", _tras_commit)
    event.listen(Session, "after_rollback", _tras_rollback)
    _registrado = True
