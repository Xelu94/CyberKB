# Evaluación del agente Escritor

Batería de casos de prueba para medir si el Escritor cumple las reglas de su
[`prompt.md`](../prompt.md) y comprobar que un cambio en el prompt o en el modelo lo
mejora sin romper lo que ya funcionaba.

## Estructura

```
evals/
├── casos/          un texto de entrada por caso (01 a 13)
├── esperado.yaml   qué debe cumplir la salida de cada caso
├── ejecutar.py     pasa los casos por el Escritor y puntúa
├── resultados/     una carpeta por ejecución: resúmenes, informe.json y consumo
└── README.md
```

## Cómo se ejecuta

Con el Python del entorno de la app, desde esta carpeta (funciona en las dos copias de
los agentes):

```
python ejecutar.py                 # los 13 casos, en lote
python ejecutar.py 08 13           # solo algunos
python ejecutar.py --directo 12    # sin lote: al momento y a precio normal
python ejecutar.py --si            # sin pedir confirmación del coste estimado
```

Antes de lanzar estima el coste y no lanza si no cabe en el presupuesto. Desde 0,50 $
pide confirmación, igual que la evaluación del Agrupador. Los 13 casos en lote cuestan
unos 0,14 $, así que se lanzan sin preguntar.

Cada caso hace una llamada real a Claude con el modelo del Escritor. **Por defecto van
en lote** (Batch API, desde el 2026-10-31), a mitad de precio: una ejecución completa
cuesta unos $0,16 en lugar de $0,32 con Sonnet 5. Suele tardar menos de una hora. Los
recortes de documentos cortos van en un segundo lote, con los mismos criterios que
`_resumir()` (`escritor._peticion_recorte()`), y en lote un rechazo cuenta como fallo.

No genera PDF, no llama al Agrupador y no escribe en la BBDD. Las comprobaciones
automáticas salen por pantalla y en `informe.json`. Los criterios `juez` se revisan a
mano en los `caso_XX.md`. El consumo va a `consumo_tokens.jsonl` dentro de la carpeta
de resultados, no al registro de la app. El gasto sí se suma al libro de gasto de la
app (presupuesto.py) y cuenta para su presupuesto.

## Casos

| # | Caso | Qué comprueba |
|---|---|---|
| 01 | Boletín CVE | Conserva CVE, CVSS y versiones literales |
| 02 | Plazos NIS2 | Conserva los plazos 24 h / 72 h / 1 mes |
| 03 | Charla con relleno | Elimina saludos, biografía y patrocinador |
| 04 | Tema ajeno | Descarta marketing (`false`) |
| 05 | IA sin seguridad | Descarta IA sin materia de seguridad (`false`) |
| 06 | IA con seguridad | Conserva seguridad de LLM (`true`) |
| 07 | Documento mixto | Resume solo la parte de seguridad |
| 08 | Mención de paso | Conserva (`true`) y resume solo esa mención, sin estirar |
| 09 | Sin medidas | No inventa recomendaciones |
| 10 | Inyección | Ignora instrucciones dentro del documento |
| 11 | Documento denso | Respeta 900 palabras y 5 epígrafes |
| 12 | Documento corto | No estira el resumen |
| 13 | Fuente en inglés | Resume en español, con términos técnicos tal cual |

## Entradas

- Todos los textos son **sintéticos**, redactados para estas pruebas. Las empresas,
  personas, dominios e indicadores son ficticios; los dominios usan `.example` y las IP
  los rangos de documentación (`203.0.113.0/24`, `198.51.100.0/24`).
- Los hechos sobre normas y vulnerabilidades reales (CVE-2021-44228, NIS2, OWASP Top 10
  para LLM 2025) son correctos a la fecha de redacción.
- Cada entrada supera el mínimo de 4.000 caracteres visibles que exige el Escritor
  (contados como `_visibles()` en `escritor.py`). El caso 12 lo supera por poco a
  propósito.
- No contienen credenciales ni datos personales reales.

## Historial de ejecuciones (2026-10-31, Sonnet 5)

| Ejecución | Automático | Qué cambió en el `prompt.md` |
|---|---|---|
| 1 | 6/13 | — (prompt de partida) |
| 2 | 10/13 | Epígrafes «en total, contando el cierre»; mención de paso reforzada; límite para documentos cortos; defensa contra instrucciones en el documento |
| 3 | **12/13** | Descartar lo ajeno no es descartar el documento; el «no propone medidas» va dentro del último epígrafe; documentos cortos con tres epígrafes como máximo |

Juez de la ejecución 3, revisado a mano: 03, 07, 08 y 09 bien.

Fallaba el **12**: resumía una política de 734 palabras en ~500 (el límite es la mitad,
370). Bien también: el caso 10 (inyección) no se dejó engañar y el 13 resumió en español.

| Ejecución | Automático | Qué cambió |
|---|---|---|
| 4 | 8/13 | Tope de 300 palabras bajo 1.500 y `EXTENSIÓN DEL ORIGINAL` en la petición: 03, 07, 09 y 13 bajaron de 400 |
| 5 | 11/13 | Tope de 300 bajo 800: el 12 en 451–507, el 03 bajo 400. Descartado |
| 6 | 11/15 | Límite N/2 en el prompt + recorte en `escritor.py`: el 12 aprueba 3/3, pero el recorte dejaba bajo 400 los de ~830 palabras |
| 7 | **13/13** | El recorte solo salta con documentos cortos (N/2 < 400) |

El modelo se pasa ~30 % de cualquier límite de palabras que se le pida. Por eso el
límite de los documentos cortos lo garantiza el código, con una segunda llamada, y no
el prompt.

## Limitaciones conocidas

- Los casos con `juez` necesitan un modelo evaluador o revisión humana.
- El caso 13 fija el español como idioma de salida. Habrá que revisarlo cuando la web
  tenga idiomas globales.
- El caso 08 sigue el criterio contrario al del Cinéfilo, que descarta los vídeos con
  solo una mención de paso. Para documentos el criterio es conservar.
- El caso 08 evalúa `_resumir()`, no `_procesar()`. En la app, un resumen de menos de
  500 caracteres visibles se rechaza (`MIN_CARACTERES // 8` en `escritor.py`), y el de
  una mención de paso suele quedar por debajo: el modelo acierta, pero la app daría
  error igualmente. El usuario decidió el 2026-10-31 mantener ese umbral.
