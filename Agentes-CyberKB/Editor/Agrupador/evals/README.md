# Evaluación del Agrupador

Batería de casos para medir si el Agrupador extrae bien (herramientas, CVE, técnicas
ATT&CK, comandos y entidades) y no extrae lo que no debe, y para comparar modelos o
cambios del `prompt.md` antes de llevarlos a la app.

## Estructura

```
evals/
├── esperado.yaml   los 14 casos y lo que debe cumplir cada salida
├── ejecutar.py     pasa los casos por el Agrupador y puntúa
├── resultados/     una carpeta por ejecución: salidas, informe.json y consumo
└── README.md
```

## Casos

Para no inventar textos, reutilizan material ya existente:

| Origen | Casos | Qué se comprueba sobre todo |
|---|---|---|
| Textos de `Escritor/evals/casos/` | 01–03, 06, 07, 09–13 | CVE y técnicas ATT&CK literales, entidades clave, que no se cuele el relleno (patrocinador, ventas) ni la instrucción escondida del caso 10 |
| Vídeos reales con subtítulos automáticos | V1 (SQLi), V2 (bug bounty) | Herramientas del vídeo; en V2, «Secur0» de la descripción y nada del patrocinador ni de los enlaces |
| Texto corto, como «Analizar» | C1 (nmap), C2 (PowerShell) | Comando literal y su sistema (`linux`, `powershell`) |

Los subtítulos y la descripción de los vídeos se descargan la primera vez y se guardan
en `resultados/.cache_videos/`.

## Cómo se ejecuta

Con el Python del entorno de la app, desde esta carpeta (funciona en las dos copias de
los agentes):

```
python ejecutar.py                              # modelo de config.json, en lote
python ejecutar.py --modelo claude-sonnet-5-5   # otro modelo, solo en memoria
python ejecutar.py --rondas 3 01 13 V2          # algunos casos, varias veces
python ejecutar.py --sin-vocabulario            # sin el vocabulario de la BBDD
python ejecutar.py --directo 01                 # sin lote: al momento y a precio normal
```

**Antes de lanzar, estima el coste** (`lotes.estimar()`: recuento de tokens gratuito y
la salida media del libro de gasto). No lanza si no cabe en el presupuesto del día o del
mes, y desde 0,50 $ (`confirmar_evals_desde_usd` en `Editor/presupuesto.json`) pide
confirmación. `--si` lanza sin preguntar; en segundo plano y sin `--si`, no lanza.
Referencia del 2026-10-31: 14 casos ≈ 0,44 $ en lote, y 3 rondas ≈ 1,3 $.

**Por defecto va en lote** (Batch API, desde el 2026-10-31), a mitad de precio. Suele
tardar menos de una hora y caduca a las 24 h. El id del lote se guarda en
`resultados/<carpeta>/lote.json`, y `--continuar <carpeta>` recoge ese mismo lote en vez
de pagar otro. En lote:
- no hay respaldo del servidor ni reintento ante un rechazo: el rechazo cuenta como fallo;
- la preselección del vocabulario se hace una vez por caso y todas las rondas reciben la
  misma petición, así que las rondas miden solo la variación del modelo.

Usa la misma petición que `_clasificar()` (`agrupador._peticion()`), con el vocabulario
real de la BBDD (solo lectura): no entrega nada al Agente-BBDD ni a Obsidian. Con
`--directo` y `--modelo`, el respaldo se ajusta al que admite ese modelo
(`claude-sonnet-5-5` → `claude-sonnet-5`; Opus → `claude-opus-4-8`). El coste del
informe sale de `coste_usd` (presupuesto.py), con caché y descuento de lote. También se
suma al libro de gasto de la app y cuenta para su presupuesto.

Otras opciones: `--effort high` (cambia el esfuerzo, solo en memoria) y
`--continuar <carpeta>` (reanuda una ejecución interrumpida: solo lanza lo que falta y
puntúa todo junto).

## Comparación de modelos (2026-10-31)

Dos rondas de los 14 casos por modelo, con el vocabulario real:

| | Opus 5.5 (actual) | Sonnet 5.5 `medium` | Sonnet 5.5 `high`* |
|---|---|---|---|
| Comprobaciones | 28/28 | 28/28 | 10/10 |
| Coste por llamada | $0,091 | $0,040 | $0,054 |
| Tiempo medio | 16 s | 9 s | 18 s |
| Entidades / ATT&CK / relaciones* | 18,1 / 3,9 / 14,8 | 15,2 / 3,1 / 11,8 | 16,9 / 3,5 / 13,9 |
| Comandos del vídeo SQLi (payload `1=1`) | 2/2 | 0/2 | 0/2 (ningún comando) |

\* Sonnet `high` solo en los 5 casos más exigentes (07, 09, 11, 13, V1); la fila de
entidades compara esos mismos 5 casos.

Decisión: se mantiene Opus 5.5. Sonnet acierta lo esencial y es más barato, pero en los
vídeos no extrae los comandos dictados en voz alta, que Opus sí reconstruye. Cambiarlo
exigiría reescribir la regla de comandos del prompt.

## Limitaciones conocidas

- Las comprobaciones miran lo esencial de cada caso, no toda la salida: dos salidas que
  aprueban pueden diferir en entidades secundarias o relaciones.
- El vocabulario sale de la BBDD real en cada ejecución, así que los resultados pueden
  cambiar a medida que crece.
- El Agrupador no siempre responde igual (técnicas ATT&CK sobre todo): para comparar,
  mejor dos rondas o más.
