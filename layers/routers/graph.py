from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from database import get_db
from models import GraphEntity, EntityRelation, entity_note_map, Note


from layers.routers_functions import _reanalizar_con_agrupador
from layers.workspace_auth import get_current_workspace_id


router = APIRouter()


@router.get("/api/graph")
def get_graph(
    db: Session = Depends(get_db),
    workspace_id: int = Depends(get_current_workspace_id),
):
    from sqlalchemy import select as sqsel

    entities = (
        db.query(GraphEntity)
        .filter(GraphEntity.workspace_id == workspace_id)
        .order_by(GraphEntity.frequency.desc())
        .limit(120)
        .all()
    )
    if not entities:
        return {"nodes": [], "edges": []}

    entity_ids = [e.id for e in entities]

    # Bulk-fetch entity→note mappings
    enm_rows = db.execute(
        sqsel(entity_note_map).where(
            entity_note_map.c.workspace_id == workspace_id,
            entity_note_map.c.entity_id.in_(entity_ids),
        )
    ).fetchall()
    note_map: dict[int, list[int]] = {}
    for row in enm_rows:
        note_map.setdefault(row.entity_id, []).append(row.note_id)

    # Fetch note titles
    all_note_ids = list({nid for nids in note_map.values() for nid in nids})
    note_titles: dict[int, str] = {}
    if all_note_ids:
        for n in db.query(Note.id, Note.title).filter(
            Note.workspace_id == workspace_id,
            Note.id.in_(all_note_ids),
        ).all():
            note_titles[n.id] = n.title

    nodes = []
    for e in entities:
        note_ids = note_map.get(e.id, [])
        nodes.append({
            "id": e.id,
            "name": e.name,
            "type": e.entity_type,
            "description": e.description,
            "frequency": e.frequency,
            "notes": [{"id": nid, "title": note_titles.get(nid, "?")} for nid in note_ids],
        })

    rels = db.query(EntityRelation).filter(
        EntityRelation.workspace_id == workspace_id,
        EntityRelation.entity_a_id.in_(entity_ids),
        EntityRelation.entity_b_id.in_(entity_ids),
    ).all()

    return {
        "nodes": nodes,
        "edges": [{"a": r.entity_a_id, "b": r.entity_b_id, "weight": r.weight} for r in rels],
    }


@router.post("/api/notes/{note_id}/extract")
def extract_note_entities(
    note_id: int,
    request: Request,
    db: Session = Depends(get_db),
    workspace_id: int = Depends(get_current_workspace_id),
):
    """Re-analiza una nota existente a traves del Agrupador (tools/commands/
    cves/mitre/entidades), no solo el grafo."""
    n = db.query(Note).filter(Note.id == note_id, Note.workspace_id == workspace_id).first()
    if not n:
        raise HTTPException(404, "Note not found")
    resultado = _reanalizar_con_agrupador(
        n,
        db,
        workspace_id,
        request.headers.get("cookie"),
    )
    return {"agrupador": resultado, "extracted": len(resultado.get("entities", []))}


@router.post("/api/graph/reindex-all")
def reindex_all_entities(
    request: Request,
    db: Session = Depends(get_db),
    workspace_id: int = Depends(get_current_workspace_id),
):
    """Reanaliza todas las notas a traves del Agrupador y reconstruye el grafo."""
    # Wipe existing graph data
    db.execute(
        entity_note_map.delete().where(entity_note_map.c.workspace_id == workspace_id)
    )
    db.query(EntityRelation).filter(
        EntityRelation.workspace_id == workspace_id
    ).delete(synchronize_session=False)
    db.query(GraphEntity).filter(
        GraphEntity.workspace_id == workspace_id
    ).delete(synchronize_session=False)
    db.commit()

    notes = db.query(Note).filter(Note.workspace_id == workspace_id).all()
    total_entities = 0
    errors = 0
    for n in notes:
        try:
            resultado = _reanalizar_con_agrupador(
                n,
                db,
                workspace_id,
                request.headers.get("cookie"),
            )
            total_entities += len(resultado.get("entities", []))
        except Exception as e:
            errors += 1
            print(f"[reindex] Note {n.id} failed: {e}")

    return {"notes_processed": len(notes), "entities_extracted": total_entities, "errors": errors}