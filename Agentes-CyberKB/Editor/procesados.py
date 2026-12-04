"""Reconoce un video o un documento que ya esta en la BBDD, antes de gastar en procesarlo.

El 2026-10-31 habia un video guardado tres veces y un documento dos: cada vuelta pagaba
la cadena entera (~0,15 $ por video) y creaba una nota nueva, porque el titulo de la nota
lo escribe el modelo y cambia en cada vuelta. Ver el informe «Reducir gasto APIs en
CyberKB», punto 6, y el mockup (artboard 5a, «Ya procesado»).

- Video: por su titulo de YouTube, que es el `source_file` con el que el Escritor guarda
  las notas de video. Se sabe gratis, en cuanto el Cinefilo lee los metadatos.
- Documento: por su texto, normalizado (sin diferencias de espacios ni mayusculas),
  frente al `content` de las notas (el texto original), o por su nombre de fichero.

Con «Procesar de nuevo» la cadena reutiliza titulo y origen de la nota encontrada, asi el
Agente-BBDD (que identifica la nota por titulo y origen) actualiza esa misma nota.

Lee la BBDD de la app (database/models solo existen dentro de ella). Cualquier fallo
devuelve None: en el peor caso se procesa como antes.
"""

from __future__ import annotations

import hashlib

# Huella del `content` de cada nota, por id, con la clave (updated_at, longitud) con la
# que se calculo: solo se recalcula si la nota cambio. Sin esto, cada subida leia y
# normalizaba el texto entero de todas las notas (~0,5 ms por nota: 1 s con 2.000).
_HUELLAS: dict[int, tuple[tuple, str]] = {}


def _huella(texto: str | None) -> str:
    # Igual que re.sub(r"\s+", " ", texto).strip().lower() —str.split() usa la misma
    # definicion de espacio que \s, comprobado con todos los espacios Unicode— y ~5x
    # mas rapido (perfil del 2026-11-02).
    plano = " ".join((texto or "").split()).lower()
    return hashlib.sha256(plano.encode("utf-8")).hexdigest() if plano else ""


def _ficha(nota) -> dict:
    return {
        "nota_id": nota.id,
        "titulo": nota.title,
        "origen": nota.source_file,
        "fecha": nota.created_at.strftime("%d-%m-%Y") if getattr(nota, "created_at", None) else None,
    }


def nota_de_video(titulo_video: str | None) -> dict | None:
    """La nota mas reciente guardada desde un video con ese titulo, o None."""
    if not titulo_video:
        return None
    try:
        from database import SessionLocal
        from models import Note
        from sqlalchemy import select

        with SessionLocal() as db:
            nota = db.execute(
                select(Note).where(Note.source_file == titulo_video).order_by(Note.id.desc())
            ).scalars().first()
            return _ficha(nota) if nota else None
    except Exception:
        return None


def nota_de_documento(texto: str | None, nombre: str | None) -> dict | None:
    """La nota mas reciente de este documento, o None: la que tiene su mismo texto o, si
    no hay, la que se guardo con su mismo nombre de fichero. Lo segundo hace falta porque
    las notas antiguas guardan en `content` el resumen, no el texto original."""
    huella = _huella(texto)
    try:
        from database import SessionLocal
        from models import Note
        from sqlalchemy import func, select

        with SessionLocal() as db:
            if huella:
                filas = db.execute(
                    select(Note.id, Note.updated_at, func.length(Note.content)).order_by(Note.id.desc())
                ).all()
                # Solo se lee el texto de las notas nuevas o cambiadas desde la ultima vez.
                pendientes = [i for i, act, largo in filas if _HUELLAS.get(i, ((),))[0] != (act, largo)]
                claves = {i: (act, largo) for i, act, largo in filas}
                for desde in range(0, len(pendientes), 500):
                    for i, contenido in db.execute(
                        select(Note.id, Note.content).where(Note.id.in_(pendientes[desde:desde + 500]))
                    ):
                        _HUELLAS[i] = (claves[i], _huella(contenido))
                for i, _act, _largo in filas:  # de la mas reciente a la mas antigua
                    if i in _HUELLAS and _HUELLAS[i][1] == huella:
                        return _ficha(db.get(Note, i))
            if nombre:
                nota = db.execute(
                    select(Note).where(Note.source_file == nombre).order_by(Note.id.desc())
                ).scalars().first()
                return _ficha(nota) if nota else None
    except Exception:
        return None
    return None
