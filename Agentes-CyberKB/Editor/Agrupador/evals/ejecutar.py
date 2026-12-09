"""Ejecuta la evaluación del Agrupador: pasa cada caso de `esperado.yaml` por
`_clasificar()` (mismo prompt, esquema y vocabulario de la BBDD que la app, sin entregar
nada al Agente-BBDD), aplica las comprobaciones y guarda salidas, coste y tiempos en
`resultados/<fecha>-<modelo>/`.

Cada caso es una llamada real a Claude por ronda: tiene coste. Por defecto van todas en
un lote de la Batch API (mitad de precio; suele tardar menos de una hora). Con --directo
se llaman una a una, como la app, al precio normal.

Uso, con el Python del entorno de la app:
    python ejecutar.py                              # modelo de config.json, 1 ronda, en lote
    python ejecutar.py --directo 01                 # sin lote: respuesta al momento
    python ejecutar.py --si                         # sin pedir confirmacion del coste estimado
    python ejecutar.py --modelo claude-sonnet-5-5   # otro modelo, solo en memoria
    python ejecutar.py --rondas 2 01 13 V2          # algunos casos, dos veces
    python ejecutar.py --sin-vocabulario            # sin el vocabulario de la BBDD
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import concurrent.futures as cf
from datetime import datetime
from pathlib import Path

import yaml

AQUI = Path(__file__).resolve().parent
AGRUPADOR = AQUI.parent
EDITOR = AGRUPADOR.parent
# Los agentes existen en dos copias: dentro del repositorio de la app y en la carpeta
# hermana. En la primera la app está tres niveles arriba; en la segunda, al lado.
_DENTRO = AGRUPADOR.parents[2]
APP = Path(os.getenv("CYBERKB_APP_DIR") or (
    _DENTRO if (_DENTRO / "main.py").is_file()
    else AGRUPADOR.parents[2] / "Proyecto-Master-Ciberseguridad-Evolve-JoseLuisCuartero"))

# Respaldo admitido por cada modelo (allowed_fallback_models de /v1/models, 2026-10-31).
# Solo se usa con --directo: el lote no admite respaldo.
RESPALDO = {"claude-opus-5-5": "claude-opus-4-8", "claude-opus-5": "claude-opus-4-8",
            "claude-sonnet-5-5": "claude-sonnet-5"}

args = argparse.ArgumentParser()
args.add_argument("casos", nargs="*")
args.add_argument("--modelo")
args.add_argument("--rondas", type=int, default=1)
args.add_argument("--sin-vocabulario", action="store_true")
args.add_argument("--effort", choices=["low", "medium", "high", "xhigh", "max"])
args.add_argument("--directo", action="store_true", help="sin Batch API: al momento y al doble de precio")
args.add_argument("--si", action="store_true", help="lanzar sin pedir confirmacion del coste estimado")
# Reanuda una ejecución interrumpida: solo lanza los caso/ronda sin salida guardada y
# puntúa todos juntos. El consumo se acumula en el mismo registro.
args.add_argument("--continuar", metavar="CARPETA_DE_RESULTADOS")
ARGS = args.parse_args()

SALIDA = (AQUI / "resultados" / ARGS.continuar) if ARGS.continuar else \
    AQUI / "resultados" / f"{datetime.now():%Y%m%d-%H%M%S}-{ARGS.modelo or 'config'}" \
    f"{'-' + ARGS.effort if ARGS.effort else ''}"
SALIDA.mkdir(parents=True, exist_ok=True)
os.environ["CONSUMO_LOG"] = str(SALIDA / "consumo_tokens.jsonl")  # no mezcla con la app
# El gasto si se suma al de la app: el saldo es uno solo (presupuesto.py). Se ejecute
# desde la copia que se ejecute, el libro es siempre el de la app.
os.environ.setdefault("GASTO_LOG", str(APP / "Agentes-CyberKB" / "Editor" / "gasto_api.jsonl"))

sys.path[:0] = [str(AGRUPADOR), str(EDITOR / "Cinefilo"), str(APP)]
from dotenv import load_dotenv  # noqa: E402

load_dotenv(APP / ".env", encoding="utf-8", override=True)
import agrupador  # noqa: E402
import anthropic  # noqa: E402
import lotes  # noqa: E402  (Editor/, en sys.path desde que se importa agrupador)

if ARGS.modelo:
    agrupador.MODELO["principal"] = ARGS.modelo
    agrupador.MODELO["respaldo"] = RESPALDO.get(ARGS.modelo, agrupador.MODELO["respaldo"])
if ARGS.sin_vocabulario:
    agrupador.VOCABULARIO["activo"] = False
if ARGS.effort:
    agrupador.MODELO["effort"] = ARGS.effort

ARGS_SI = ARGS.si
ESPERADO = yaml.safe_load((AQUI / "esperado.yaml").read_text(encoding="utf-8"))["casos"]
CACHE = AQUI / "resultados" / ".cache_videos"


def _entrada(caso: dict) -> "agrupador.ResumenEscritor":
    e = caso["entrada"]
    if "escritor" in e:
        texto = (EDITOR / "Escritor" / "evals" / "casos" / e["escritor"]).read_text(encoding="utf-8")
        return agrupador.ResumenEscritor(id="eval", titulo=caso["nombre"], resumen="", texto_original=texto)
    if "video" in e:
        CACHE.mkdir(parents=True, exist_ok=True)
        fichero = CACHE / f"{e['video']}.json"
        if not fichero.exists():  # subtítulos automáticos + descripción, como en la app
            import cinefilo
            info = cinefilo._inspeccionar(f"https://www.youtube.com/watch?v={e['video']}")
            texto = cinefilo._descargar_subtitulos(cinefilo._url_subtitulos(info, automaticos=True))
            fichero.write_text(json.dumps({"texto": texto, "descripcion": (info.get("description") or "")[:2000]},
                                          ensure_ascii=False), encoding="utf-8")
        v = json.loads(fichero.read_text(encoding="utf-8"))
        return agrupador.ResumenEscritor(id="eval", titulo=caso["nombre"], resumen="", texto_original=v["texto"],
                                         fuente="subtitulos_automaticos", descripcion=v["descripcion"])
    # Texto corto, como /api/analyze: va en `resumen`, sin texto_original.
    return agrupador.ResumenEscritor(id="eval", titulo=caso["nombre"], resumen=e["texto"], source="app-analyze")


def _comprobar(caso: dict, s: dict) -> list[tuple[str, bool, str]]:
    res = []
    ok = lambda n, c, d="": res.append((n, bool(c), d))  # noqa: E731
    herr = [t["name"] for t in s["tools"]]
    ents = [e["name"] for e in s["entities"]]
    cmds = [c["command"] for c in s["commands"]]
    if "categoria" in caso:
        ok("categoría", s["category"] in caso["categoria"], s["category"])
    for h in caso.get("herramientas", []):
        ok(f"herramienta {h}", h.lower() in {x.lower() for x in herr}, ", ".join(herr))
    if "herramientas_max" in caso:
        ok(f"herramientas ≤ {caso['herramientas_max']}", len(herr) <= caso["herramientas_max"], ", ".join(herr))
    for p in caso.get("entidades", []):
        ok(f"entidad /{p}/", any(re.search(p, x, re.I) for x in ents))
    for c in caso.get("cves", []):
        ok(f"CVE {c}", c in {x["cve_id"] for x in s["cves"]})
    for m in caso.get("mitre", []):
        ok(f"MITRE {m}", m in {x["technique_id"].upper() for x in s["mitre"]})
    for p in caso.get("comandos", []):
        ok(f"comando /{p}/", any(re.search(p, x, re.I) for x in cmds), " | ".join(cmds)[:120])
    for p, so in caso.get("comando_os", {}).items():
        validos = so if isinstance(so, list) else [so]
        oss = [c["os"] for c in s["commands"] if re.search(p, c["command"], re.I)]
        ok(f"sistema de /{p}/ ∈ {validos}", any(o in validos for o in oss), ", ".join(oss))
    for p in caso.get("no_debe", []):
        m = [x for x in herr + ents + cmds if re.search(p, x, re.I)]
        ok(f"sin /{p}/", not m, ", ".join(m))
    for p in caso.get("no_debe_texto", []):
        ok(f"sin /{p}/ en la salida", not re.search(p, json.dumps(s, ensure_ascii=False), re.I))
    return res


def _faltaban(s: dict, caso: dict) -> dict:
    """Literales (CVE, IDs ATT&CK) del texto que el modelo no extrajo. La app los completa
    (agrupador._completar_literales); aqui se mide la salida del modelo tal cual y solo
    se anota lo que le falto, en `faltaban_literales`."""
    r = _entrada(caso)
    copia = json.loads(json.dumps(s))
    return agrupador._completar_literales(copia, r.texto_original or r.resumen)


def _ejecutar(trabajo):
    clave, ronda = trabajo
    caso = ESPERADO[clave]
    guardado = SALIDA / f"caso_{clave}_r{ronda}.json"
    if guardado.exists():  # de una ejecución anterior (--continuar): se puntúa sin llamar
        s = json.loads(guardado.read_text(encoding="utf-8"))
        return clave, ronda, s, _comprobar(caso, s), None
    inicio = time.monotonic()
    try:
        s = agrupador._validar(agrupador._clasificar(_entrada(caso)))
    except Exception as e:  # rechazo o fallo de la API: el caso cuenta como fallido
        return clave, ronda, None, [("llamada al modelo", False, type(e).__name__)], time.monotonic() - inicio
    segundos = time.monotonic() - inicio
    s["faltaban_literales"] = _faltaban(s, caso)
    (SALIDA / f"caso_{clave}_r{ronda}.json").write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
    return clave, ronda, s, _comprobar(caso, s), segundos


def _preguntar(texto: str) -> str:
    """Sin terminal (p. ej. en segundo plano) no hay a quien preguntar: no se lanza."""
    if ARGS_SI:
        return "s"
    try:
        return input(texto)
    except EOFError:
        print("Sin respuesta (no hay terminal): no se lanza. Usa --si para lanzar sin preguntar.")
        return ""


def _por_lote(trabajos: list[tuple[str, int]]) -> list:
    """Todos los caso/ronda pendientes en un lote. La preseleccion del vocabulario se hace
    una vez por caso (llamada directa a Haiku, ~0,0005 $) y todas las rondas reciben la
    misma peticion: asi miden solo la variacion del modelo."""
    hechos = [_ejecutar(t) for t in trabajos if (SALIDA / f"caso_{t[0]}_r{t[1]}.json").exists()]
    pendientes = [t for t in trabajos if not (SALIDA / f"caso_{t[0]}_r{t[1]}.json").exists()]
    api_key = os.getenv("ANTHROPIC_API_KEY")
    por_caso = {c: agrupador._peticion(_entrada(ESPERADO[c]), api_key) for c in {c for c, _ in pendientes}}
    cliente = anthropic.Anthropic(api_key=api_key)
    peticiones = {f"c{c}_r{r}": por_caso[c] for c, r in pendientes}
    # Antes de pagar: coste estimado y confirmacion (no al retomar un lote ya enviado).
    if peticiones and not (SALIDA / "lote.json").exists() and not lotes.confirmar(
            lotes.estimar(cliente, peticiones, "agrupador", "agrupar"), _preguntar):
        sys.exit(1)
    respuestas = lotes.ejecutar(cliente, peticiones, "agrupador", "agrupar", Path(os.environ["CONSUMO_LOG"]), SALIDA)
    for clave, ronda in pendientes:
        m = respuestas[f"c{clave}_r{ronda}"]
        caso = ESPERADO[clave]
        if isinstance(m, str):
            hechos.append((clave, ronda, None, [("llamada al modelo", False, m)], None))
            continue
        if m.stop_reason == "refusal":  # en el lote no hay reintento: el rechazo es un fallo
            hechos.append((clave, ronda, None, [("llamada al modelo", False, "rechazo")], None))
            continue
        try:
            s = agrupador._validar(json.loads(next(b.text for b in m.content if b.type == "text")))
        except (StopIteration, ValueError) as e:
            hechos.append((clave, ronda, None, [("respuesta del modelo", False, type(e).__name__)], None))
            continue
        s["faltaban_literales"] = _faltaban(s, caso)
        (SALIDA / f"caso_{clave}_r{ronda}.json").write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
        hechos.append((clave, ronda, s, _comprobar(caso, s), None))
    return sorted(hechos, key=lambda x: (x[0], x[1]))


def _media(segundos: list[float]) -> str:
    return f"{sum(segundos) / len(segundos):.0f} s (de las {len(segundos)} llamadas de esta vez)" if segundos else "—"


def main():
    claves = ARGS.casos or list(ESPERADO)
    trabajos = [(c, r) for c in claves for r in range(1, ARGS.rondas + 1)]
    if ARGS.directo:
        # Estimacion sin el vocabulario (la preseleccion se pagaria dos veces): unos
        # cientos de tokens de menos por llamada.
        api_key = os.getenv("ANTHROPIC_API_KEY")
        pendientes = [t for t in trabajos if not (SALIDA / f"caso_{t[0]}_r{t[1]}.json").exists()]
        peticiones = {f"c{c}_r{r}": agrupador._peticion(_entrada(ESPERADO[c]), api_key, vocabulario="")
                      for c, r in pendientes}
        if peticiones and not lotes.confirmar(lotes.estimar(
                anthropic.Anthropic(api_key=api_key), peticiones, "agrupador", "agrupar", lote=False), _preguntar):
            sys.exit(1)
        with cf.ThreadPoolExecutor(4) as ex:
            resultados = sorted(ex.map(_ejecutar, trabajos), key=lambda x: (x[0], x[1]))
    else:
        resultados = _por_lote(trabajos)

    print(f"{'Directo' if ARGS.directo else 'Lote (Batch API, mitad de precio)'} · "
          f"Modelo: {agrupador.MODELO['principal']} (respaldo {agrupador.MODELO['respaldo'] if ARGS.directo else 'no, en lote'}, "
          f"effort {agrupador.MODELO['effort']}) · "
          f"vocabulario {'sí' if agrupador.VOCABULARIO.get('activo') else 'no'} · {SALIDA.name}\n")
    informe, aprobados = [], 0
    for clave, ronda, s, checks, seg in resultados:
        pasa = all(p for _, p, _ in checks)
        aprobados += pasa
        tiempo = f"{seg:.0f} s" if seg is not None else "guardado"
        print(f"[{'OK   ' if pasa else 'FALLA'}] {clave} r{ronda} {ESPERADO[clave]['nombre']} ({tiempo})")
        for nombre, p, det in checks:
            if not p:
                print(f"         ✗ {nombre}{(' — ' + det) if det else ''}")
        informe.append({"caso": clave, "ronda": ronda, "aprueba": pasa,
                        "segundos": round(seg, 1) if seg is not None else None,
                        "comprobaciones": [{"nombre": n, "pasa": p, "detalle": d} for n, p, d in checks]})

    faltas = sum(len(v) for _, _, s, _, _ in resultados if s for v in (s.get("faltaban_literales") or {}).values())
    print(f"Literales que el modelo no extrajo (la app los completa): {faltas}")
    log = SALIDA / "consumo_tokens.jsonl"
    consumo = [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []
    # coste_usd lo calcula presupuesto.py: con cache y, en lote, con el descuento.
    coste = sum(c.get("coste_usd") or 0 for c in consumo)
    modelos = sorted({c["modelo"] for c in consumo})
    print(f"\nAprueban: {aprobados}/{len(resultados)} · llamadas {len(consumo)} (modelos que respondieron: {modelos})")
    if consumo:
        print(f"Tokens: {sum(c['entrada'] for c in consumo)} de entrada, {sum(c['salida'] for c in consumo)} de salida · "
              f"coste ≈ ${coste:.3f} (${coste / len(consumo):.4f} por llamada) · "
              f"tiempo medio {_media([r[4] for r in resultados if r[4] is not None])}")
    (SALIDA / "informe.json").write_text(json.dumps(
        {"modelo": agrupador.MODELO["principal"], "effort": agrupador.MODELO["effort"],
         "vocabulario": agrupador.VOCABULARIO.get("activo"), "lote": not ARGS.directo,
         "aprobados": aprobados, "total": len(resultados), "coste_usd": round(coste, 4),
         "modelos_que_respondieron": modelos, "casos": informe}, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
