"""Estabilidad de las técnicas MITRE entre rondas de la evaluación del Agrupador.

Para cada caso compara los conjuntos de IDs de todas las rondas (Jaccard medio entre
pares; 1 = siempre las mismas) y marca los «vaivenes»: casos que unas veces dan técnicas
y otras ninguna. Sin llamadas a la API: lee las salidas guardadas.

Uso, desde esta carpeta:
    python estabilidad_mitre.py <carpeta de resultados> [otra carpeta ...]

Punto de partida del 2026-10-31 (tres ejecuciones con Opus 5.5, antes de la regla MITRE):
estabilidad media 0,81, vaivenes en los casos 11 y V1.
"""
import collections
import glob
import itertools
import json
import os
import sys

RESULTADOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resultados")

filas = collections.defaultdict(list)
for d in sys.argv[1:]:
    base = d if os.path.isabs(d) else os.path.join(RESULTADOS, d)
    for f in sorted(glob.glob(os.path.join(base, "caso_*.json"))):
        s = json.load(open(f, encoding="utf-8"))
        if isinstance(s, dict) and "mitre" in s:
            filas[os.path.basename(f).rsplit("_r", 1)[0][5:]].append(frozenset(m["technique_id"] for m in s["mitre"]))


def jaccard(a, b):
    return 1.0 if not a and not b else len(a & b) / len(a | b)


medias, vaivenes = [], 0
for caso in sorted(filas):
    v = filas[caso]
    pares = [jaccard(a, b) for a, b in itertools.combinations(v, 2)]
    j = sum(pares) / len(pares) if pares else 1.0
    medias.append(j)
    vaiven = len({bool(x) for x in v}) > 1
    vaivenes += vaiven
    print(f"{caso:4} {j:.2f} {'VAIVEN' if vaiven else '      '} {[len(x) for x in v]}  {sorted(set().union(*v))}")
if medias:
    print(f"\nestabilidad media {sum(medias) / len(medias):.2f} · casos que pasan de nada a algo: {vaivenes}")
