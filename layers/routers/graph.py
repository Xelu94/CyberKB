from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from models import GraphEntity, EntityRelation, entity_note_map, Note


from layers.routers_functions import _reanalizar_con_agrupador


router = APIRouter()


@router.get("/api/graph")
def get_graph(db: Session = Depends(get_db)):
    from sqlalchemy import select as sqsel

    entities = (
        db.query(GraphEntity)
        .order_by(GraphEntity.frequency.desc())
        .limit(120)
        .all()
    )
    if not entities:
        return {"nodes": [], "edges": []}

    entity_ids = [e.id for e in entities]

    # Bulk-fetch entity→note mappings
    enm_rows = db.execute(
        sqsel(entity_note_map).where(entity_note_map.c.entity_id.in_(entity_ids))
    ).fetchall()
    note_map: dict[int, list[int]] = {}
    for row in enm_rows:
        note_map.setdefault(row.entity_id, []).append(row.note_id)

    # Fetch note titles
    all_note_ids = list({nid for nids in note_map.values() for nid in nids})
    note_titles: dict[int, str] = {}
    if all_note_ids:
        for n in db.query(Note.id, Note.title).filter(Note.id.in_(all_note_ids)).all():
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
        EntityRelation.entity_a_id.in_(entity_ids),
        EntityRelation.entity_b_id.in_(entity_ids),
    ).all()

    return {
        "nodes": nodes,
        "edges": [{"a": r.entity_a_id, "b": r.entity_b_id, "weight": r.weight} for r in rels],
    }


@router.post("/api/notes/{note_id}/extract")
def extract_note_entities(note_id: int, db: Session = Depends(get_db)):
    """Re-analiza una nota existente a traves del Agrupador (tools/commands/
    cves/mitre/entidades), no solo el grafo."""
    n = db.query(Note).filter(Note.id == note_id).first()
    if not n:
        raise HTTPException(404, "Note not found")
    resultado = _reanalizar_con_agrupador(n, db)
    return {"agrupador": resultado, "extracted": len(resultado.get("entities", []))}


_TABLAS_GRAFO = (GraphEntity.__table__, EntityRelation.__table__, entity_note_map)


def _vaciar_grafo(db: Session) -> None:
    for tabla in reversed(_TABLAS_GRAFO):
        db.execute(tabla.delete())
    db.commit()


@router.post("/api/graph/reindex-all")
def reindex_all_entities(db: Session = Depends(get_db)):
    """Reanaliza todas las notas a traves del Agrupador y reconstruye el grafo.

    Todo o nada: si una nota falla, se restaura el grafo tal como estaba (las
    herramientas/comandos/CVEs que ya hubiera actualizado BBDD no se deshacen)."""
    import os
    from sqlalchemy import select
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise HTTPException(400, "Falta ANTHROPIC_API_KEY: configúrala en Ajustes antes de reindexar.")

    copia = {t: [dict(r._mapping) for r in db.execute(select(t))] for t in _TABLAS_GRAFO}
    _vaciar_grafo(db)

    notes = db.query(Note).all()
    total_entities = 0
    for n in notes:
        titulo = n.title
        try:
            resultado = _reanalizar_con_agrupador(n, db)
            # Sin bbdd_entregado el Agrupador respondio pero no se guardo nada.
            fallo = None if resultado.get("bbdd_entregado") else "la base de datos no confirmó el guardado"
        except Exception as e:
            fallo = getattr(e, "detail", None) or str(e) or type(e).__name__
        if fallo:
            _vaciar_grafo(db)
            for tabla in _TABLAS_GRAFO:
                if copia[tabla]:
                    db.execute(tabla.insert(), copia[tabla])
            db.commit()
            print(f"[reindex] Nota {n.id} fallo ({fallo}); grafo restaurado")
            raise HTTPException(
                502,
                f"Reindexado cancelado en la nota «{titulo}»: {fallo}. "
                "El grafo se ha restaurado tal como estaba.",
            )
        total_entities += len(resultado.get("entities", []))

    return {"notes_processed": len(notes), "entities_extracted": total_entities, "errors": 0}