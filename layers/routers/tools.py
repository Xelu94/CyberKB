from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from models import Tool
from models import Command
from datetime import datetime
import json
import claude_service as ai


from layers.routers_functions import _tool_dict, _cmd_dict, ToolUpdate, ToolCreate


router = APIRouter()


@router.get("/api/tools")
def list_tools(db: Session = Depends(get_db)):
    # Favoritas primero; dentro de cada grupo, las más mencionadas
    tools = db.query(Tool).order_by(Tool.favorite.desc(), Tool.mention_count.desc()).all()
    return [_tool_dict(t) for t in tools]


@router.get("/api/tools/{tool_id}")
def get_tool(tool_id: int, db: Session = Depends(get_db)):
    t = db.query(Tool).filter(Tool.id == tool_id).first()
    if not t:
        raise HTTPException(404, "Tool not found")
    d = _tool_dict(t)
    d["notes"] = [{"id": note.id, "title": note.title, "category": note.category} for note in t.tools]
    d["commands"] = [_cmd_dict(command) for command in db.query(Command).filter(Command.tool_name.ilike(t.name)).all()]
    return d


@router.put("/api/tools/{tool_id}")
def update_tool(tool_id: int, data: ToolUpdate, db: Session = Depends(get_db)):
    t = db.query(Tool).filter(Tool.id == tool_id).first()
    if not t:
        raise HTTPException(404, "Tool not found")
    if data.url is not None:
        t.url = data.url
    if data.description is not None:
        t.description = data.description
    if data.category is not None:
        t.category = data.category
    if data.use_cases is not None:
        t.use_cases = json.dumps(data.use_cases, ensure_ascii=False)
    if data.requires_api is not None:
        t.requires_api = data.requires_api
    if data.api_info is not None:
        t.api_info = data.api_info
    if data.tool_type is not None:
        t.tool_type = ai.normalize_tool_type(t.name, data.tool_type)
    if data.favorite is not None:
        t.favorite = data.favorite
    if data.ficha is not None:
        t.ficha = json.dumps(data.ficha, ensure_ascii=False)
    db.commit()
    db.refresh(t)
    return _tool_dict(t)


@router.post("/api/tools", status_code=201)
def create_tool(data: ToolCreate, db: Session = Depends(get_db)):
    """Crea una herramienta a mano. Si ya existe una con ese nombre, sube su
    contador de menciones en vez de duplicarla (upsert por nombre)."""
    name = (data.name or "").strip()
    if not name:
        raise HTTPException(400, "El nombre es obligatorio")
    existing = db.query(Tool).filter(Tool.name.ilike(name)).first()
    if existing:
        existing.mention_count = (existing.mention_count or 0) + 1
        db.commit()
        db.refresh(existing)
        return {"created": False, **_tool_dict(existing)}
    t = Tool(
        name=name,
        url=data.url or None,
        description=data.description or None,
        category=data.category or None,
        tool_type=ai.normalize_tool_type(data.name, data.tool_type),
        requires_api=bool(data.requires_api),
        api_info=data.api_info or None,
        mention_count=1,
    )
    db.add(t)
    db.commit()
    db.refresh(t)
    return {"created": True, **_tool_dict(t)}


@router.delete("/api/tools/{tool_id}", status_code=204)
def delete_tool(tool_id: int, db: Session = Depends(get_db)):
    """Borra una herramienta (p. ej. un falso positivo del análisis por IA)."""
    t = db.query(Tool).filter(Tool.id == tool_id).first()
    if not t:
        raise HTTPException(404, "Tool not found")
    db.delete(t)
    db.commit()
    return




@router.post("/api/tools/{tool_id}/ficha")
def generate_ficha(tool_id: int, db: Session = Depends(get_db)):
    """Genera (o regenera) con IA la ficha ampliada de una herramienta.

    Si es de terminal, sus comandos se guardan también en el módulo Comandos
    con tool_name = nombre de la herramienta, para que aparezcan agrupados allí.
    Al regenerar, los comandos que puso la IA la vez anterior (etiqueta
    "ficha-ia") se sustituyen; los que guardó el usuario no se tocan.
    """
    t = db.query(Tool).filter(Tool.id == tool_id).first()
    if not t:
        raise HTTPException(404, "Tool not found")
    all_cmds = db.query(Command).filter(Command.tool_name.ilike(t.name)).all()
    previos_ia = [c for c in all_cmds if "ficha-ia" in json.loads(c.tags or "[]")]
    existing = [c for c in all_cmds if c not in previos_ia]
    try:
        ficha = ai.generate_tool_ficha(
            t.name, t.description, t.category, t.url, [c.command for c in existing],
            json.loads(t.use_cases or "[]"),
        )
    except ValueError as e:
        raise HTTPException(502, str(e))
    except Exception as e:
        raise HTTPException(502, f"Error llamando a la IA: {e}")

    ficha["fecha"] = datetime.utcnow().isoformat(timespec="seconds")
    t.tool_type = ai.normalize_tool_type(t.name, ficha.get("interfaz"))
    # Casos de uso: se añaden a los que vienen de las notas, sin repetir
    usos = json.loads(t.use_cases or "[]")
    vistos = {u.strip().lower() for u in usos}
    for u in ficha.pop("casos_uso", []):
        if u.lower() not in vistos:
            usos.append(u)
            vistos.add(u.lower())
    t.use_cases = json.dumps(usos, ensure_ascii=False)
    if ficha.pop("requiere_api", False):
        t.requires_api = True
    if not t.category and ficha["fases"]:
        t.category = ficha["fases"][0]
    if ficha["que_es"]:
        t.description = ficha["que_es"]  # la tarjeta y la ficha muestran el mismo texto
    t.ficha = json.dumps(ficha, ensure_ascii=False)
    for c in previos_ia:
        db.delete(c)

    ya = {c.command.strip() for c in existing}
    added = 0
    for c in ficha["comandos"]:
        if c["command"] in ya:
            continue
        db.add(Command(
            command=c["command"],
            description=c["description"] or None,
            tool_name=t.name,
            os=c["os"],
            category=t.category,
            tags=json.dumps(["ficha-ia"]),
            flags="[]",
            examples="[]",
        ))
        ya.add(c["command"])
        added += 1
    db.commit()
    db.refresh(t)
    return {**_tool_dict(t), "commands_added": added}
