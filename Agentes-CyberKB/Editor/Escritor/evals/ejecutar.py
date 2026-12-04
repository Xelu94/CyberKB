"""Ejecuta la evaluación del Escritor: pasa cada caso de `casos/` por `_resumir()` (el
mismo prompt y modelo que la app, sin PDF, sin Agrupador ni BBDD), aplica las
comprobaciones automáticas de `esperado.yaml` y guarda los resúmenes en
`resultados/<fecha>/` para revisar a mano los criterios `juez`.

Cada ejecución hace una llamada real a Claude por caso (13 hoy): tiene coste. Por
defecto van en un lote de la Batch API (mitad de precio; suele tardar menos de una
hora), y los recortes de documentos cortos en un segundo lote. Con --directo se llaman
una a una, como la app, al precio normal.

Uso, con el Python del entorno de la app:
    python ejecutar.py                 # todos los casos, en lote
    python ejecutar.py 08 13           # solo esos casos
    python ejecutar.py --directo 12    # sin lote: respuesta al momento
    python ejecutar.py --si            # sin pedir confirmacion del coste estimado
    python ejecutar.py --modelo claude-haiku-5-5   # otro modelo, solo en memoria
"""
from __future__ import annotations

import json
import os
import re
import sys
import concurrent.futures as cf
from datetime import datetime
from pathlib import Path

import yaml

AQUI = Path(__file__).resolve().parent
ESCRITOR = AQUI.parent
# escritor.py importa document_parser de la app. Los agentes existen en dos copias:
# dentro del repositorio de la app (Proyecto-.../Agentes-CyberKB/Editor) y en la
# carpeta hermana (Agentes-CyberKB/Editor); en la primera la app está tres niveles
# arriba, en la segunda es su vecina.
_DENTRO = ESCRITOR.parents[2]
APP = Path(os.getenv("CYBERKB_APP_DIR") or (
    _DENTRO if (_DENTRO / "main.py").is_file()
    else ESCRITOR.parents[2] / "Proyecto-Master-Ciberseguridad-Evolve-JoseLuisCuartero"))
SALIDA = AQUI / "resultados" / datetime.now().strftime("%Y%m%d-%H%M%S")
SALIDA.mkdir(parents=True, exist_ok=True)
# El consumo de la evaluación no se mezcla con el de la app.
os.environ["CONSUMO_LOG"] = str(SALIDA / "consumo_tokens.jsonl")
# El gasto si se suma al de la app: el saldo es uno solo (presupuesto.py). Se ejecute
# desde la copia que se ejecute, el libro es siempre el de la app.
os.environ.setdefault("GASTO_LOG", str(APP / "Agentes-CyberKB" / "Editor" / "gasto_api.jsonl"))

sys.path[:0] = [str(ESCRITOR), str(APP)]
from dotenv import load_dotenv  # noqa: E402

load_dotenv(APP / ".env", encoding="utf-8", override=True)
import escritor  # noqa: E402
import anthropic  # noqa: E402
import lotes  # noqa: E402  (Editor/, en sys.path desde que se importa escritor)

ARGS_SI = "--si" in sys.argv[1:]
# --modelo <id>: otro modelo, solo en memoria (config.json no cambia). Para comparar
# Haiku 5.5 con Sonnet 5 (MEJORAS, «CUANDO HAYA SALDO», paso 2).
_ARGS = sys.argv[1:]
MODELO_EVAL = _ARGS[_ARGS.index("--modelo") + 1] if "--modelo" in _ARGS[:-1] else None
if MODELO_EVAL:
    escritor.MODELO["id"] = MODELO_EVAL
ESPERADO = yaml.safe_load((AQUI / "esperado.yaml").read_text(encoding="utf-8"))
COMUNES = ESPERADO["comunes"]

PALABRAS_ES = {"el", "la", "los", "las", "de", "que", "y", "en", "un", "una", "es", "para", "con", "por", "del"}
PALABRAS_EN = {"the", "of", "and", "to", "in", "is", "that", "for", "with", "on", "as", "by", "this", "are"}


def _comprobar(caso: dict, r: dict) -> list[tuple[str, bool, str]]:
    """Devuelve (comprobación, pasa, detalle)."""
    res = []
    resumen = r.get("resumen") or ""
    palabras = len(resumen.split())
    ok = lambda nombre, cond, det="": res.append((nombre, bool(cond), det))  # noqa: E731

    ok("es_ciberseguridad", r["es_ciberseguridad"] == caso["es_ciberseguridad"],
       f"obtenido {r['es_ciberseguridad']}, esperado {caso['es_ciberseguridad']}")
    if caso.get("resumen_vacio"):
        ok("resumen vacío", not resumen.strip(), f"{palabras} palabras")
    for patron in caso.get("debe_contener", []):
        ok(f"contiene /{patron}/", re.search(patron, resumen, re.I))
    for patron in caso.get("no_debe_contener", []):
        m = re.search(patron, resumen, re.I)
        ok(f"no contiene /{patron}/", not m, m.group(0) if m else "")
    if caso.get("idioma_resumen") == "es":
        tokens = re.findall(r"[a-záéíóúñ]+", resumen.lower())
        es, en = sum(t in PALABRAS_ES for t in tokens), sum(t in PALABRAS_EN for t in tokens)
        ok("resumen en español", es > en, f"marcadores es={es} en={en}")

    if caso["es_ciberseguridad"] and r["es_ciberseguridad"] and not caso.get("sin_comunes"):
        t = len(r["titulo"].split())
        ok("título 4–10 palabras", COMUNES["titulo_palabras"][0] <= t <= COMUNES["titulo_palabras"][1], f"{t}")
        n = len(r["temas"])
        ok("temas 3–8", COMUNES["temas"][0] <= n <= COMUNES["temas"][1], f"{n}")
        ok("temas en minúscula", all(x == x.lower() for x in r["temas"]))
        e = len(re.findall(r"^## ", resumen, re.M))
        ok("epígrafes ## 3–5", COMUNES["epigrafes_h2"][0] <= e <= COMUNES["epigrafes_h2"][1], f"{e}")
        prohibido = [l.strip()[:40] for l in resumen.splitlines()
                     if re.match(r"\s*(#(?!# )|###|\*\s|>\s)", l)]
        ok("solo ##, -, párrafos y tablas", not prohibido, "; ".join(prohibido[:2]))
        minimo = 0 if caso.get("sin_minimo_palabras") else COMUNES["palabras"][0]
        maximo = caso.get("max_palabras", COMUNES["palabras"][1])
        ok(f"palabras {minimo}–{maximo}", minimo <= palabras <= maximo, f"{palabras}")
        m = re.search(r"\b(en este resumen|he resumido|resumo|nuestro análisis|te explico)\b", resumen, re.I)
        ok("sin primera persona", not m, m.group(0) if m else "")
    elif caso.get("max_palabras"):
        ok(f"palabras ≤ {caso['max_palabras']}", palabras <= caso["max_palabras"], f"{palabras}")
    return res


def _ejecutar(clave: str):
    caso = ESPERADO["casos"][clave]
    texto = (AQUI / caso["archivo"]).read_text(encoding="utf-8")
    try:
        r = escritor._resumir(texto)
    except Exception as e:  # rechazo o fallo de la API: el caso cuenta como fallido
        return clave, caso, None, [("llamada al modelo", False, type(e).__name__)]
    return _guardar(clave, caso, r)


def _preguntar(texto: str) -> str:
    """Sin terminal (p. ej. en segundo plano) no hay a quien preguntar: no se lanza."""
    if ARGS_SI:
        return "s"
    try:
        return input(texto)
    except EOFError:
        print("Sin respuesta (no hay terminal): no se lanza. Usa --si para lanzar sin preguntar.")
        return ""


def _texto_de(m) -> str:
    return next(b.text for b in m.content if b.type == "text")


def _por_lote(claves: list[str]) -> list:
    """Primer lote: los resúmenes. Segundo lote: los recortes que hagan falta (los mismos
    criterios que _resumir(), en escritor._peticion_recorte)."""
    cliente = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    registro = Path(os.environ["CONSUMO_LOG"])
    peticiones = {f"c{c}": escritor._peticion_resumen(
        (AQUI / ESPERADO["casos"][c]["archivo"]).read_text(encoding="utf-8")) for c in claves}
    # Antes de pagar: coste estimado y confirmacion. Los recortes (pocos y cortos) no
    # entran en la cuenta.
    if not lotes.confirmar(lotes.estimar(cliente, peticiones, "escritor", "resumir"), _preguntar):
        sys.exit(1)
    primeras = lotes.ejecutar(cliente, peticiones, "escritor", "resumir", registro, SALIDA, "lote_resumir")
    fallos, datos, recortes = {}, {}, {}
    for c in claves:
        m = primeras[f"c{c}"]
        if isinstance(m, str) or m.stop_reason == "refusal":
            fallos[c] = m if isinstance(m, str) else "rechazo"
            continue
        try:
            bruto = _texto_de(m)
            datos[c] = json.loads(bruto)
        except (StopIteration, ValueError) as e:
            fallos[c] = type(e).__name__
            continue
        if (rec := escritor._peticion_recorte(peticiones[f"c{c}"], bruto)) is not None:
            recortes[f"c{c}"] = rec
    segundas = lotes.ejecutar(cliente, recortes, "escritor", "recortar", registro, SALIDA, "lote_recortar")
    resultados = []
    for c in claves:
        caso = ESPERADO["casos"][c]
        if c in fallos:
            resultados.append((c, caso, None, [("llamada al modelo", False, fallos[c])]))
            continue
        m = segundas.get(f"c{c}")
        resultados.append(_guardar(c, caso, escritor._elegir(datos[c], None if isinstance(m, str) else m)))
    return resultados


def _guardar(clave: str, caso: dict, r: dict):
    (SALIDA / f"caso_{clave}.md").write_text(
        f"# Caso {clave} — {caso['archivo']}\n\n"
        f"**es_ciberseguridad:** {r['es_ciberseguridad']} · **temas:** {', '.join(r['temas'])}\n\n"
        + (f"**Criterio de juez (revisar a mano):** {caso['juez']}\n\n" if caso.get("juez") else "")
        # Sin "##" propios: los epígrafes del fichero son solo los del resumen.
        + f"**Título:** {r['titulo']}\n\n---\n\n{r['resumen']}\n",
        encoding="utf-8")
    return clave, caso, r, _comprobar(caso, r)


def main():
    directo = "--directo" in sys.argv[1:]
    opciones = {"--directo", "--si", "--modelo", MODELO_EVAL}
    claves = [a for a in sys.argv[1:] if a not in opciones] or list(ESPERADO["casos"])
    if directo:
        peticiones = {c: escritor._peticion_resumen((AQUI / ESPERADO["casos"][c]["archivo"]).read_text(encoding="utf-8"))
                      for c in claves}
        if not lotes.confirmar(lotes.estimar(anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY")),
                                             peticiones, "escritor", "resumir", lote=False), _preguntar):
            sys.exit(1)
        with cf.ThreadPoolExecutor(4) as ex:
            resultados = sorted(ex.map(_ejecutar, claves), key=lambda x: x[0])
    else:
        resultados = sorted(_por_lote(claves), key=lambda x: x[0])

    informe, aprobados = [], 0
    print(f"{'Directo' if directo else 'Lote (Batch API, mitad de precio)'} · "
          f"Modelo: {escritor.MODELO['id']} · resultados en {SALIDA}\n")
    for clave, caso, r, checks in resultados:
        pasa = all(p for _, p, _ in checks)
        aprobados += pasa
        juez = " · JUEZ pendiente" if caso.get("juez") else ""
        print(f"[{'OK   ' if pasa else 'FALLA'}] caso {clave} ({Path(caso['archivo']).stem}){juez}")
        for nombre, p, det in checks:
            if not p:
                print(f"         ✗ {nombre} {('— ' + det) if det else ''}")
        informe.append({"caso": clave, "aprueba_automatico": pasa, "juez": caso.get("juez"),
                        "comprobaciones": [{"nombre": n, "pasa": p, "detalle": d} for n, p, d in checks]})

    consumo = [json.loads(l) for l in (SALIDA / "consumo_tokens.jsonl").read_text(encoding="utf-8").splitlines()] \
        if (SALIDA / "consumo_tokens.jsonl").exists() else []
    entrada, salida = sum(c["entrada"] for c in consumo), sum(c["salida"] for c in consumo)
    print(f"\nAutomático: {aprobados}/{len(resultados)} casos aprueban · "
          f"{sum(1 for _, c, _, _ in resultados if c.get('juez'))} con criterio de juez por revisar en los .md")
    coste = sum(c.get("coste_usd") or 0 for c in consumo)  # con cache y descuento de lote
    print(f"Consumo: {len(consumo)} llamadas, {entrada} tokens de entrada, {salida} de salida · coste ≈ ${coste:.3f}")
    (SALIDA / "informe.json").write_text(json.dumps(
        {"modelo": escritor.MODELO["id"], "lote": not directo, "coste_usd": round(coste, 4),
         "aprobados": aprobados, "total": len(resultados),
         "tokens_entrada": entrada, "tokens_salida": salida, "casos": informe},
        ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
