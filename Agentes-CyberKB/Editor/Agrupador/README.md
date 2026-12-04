# Agente Agrupador

Descompone el resumen que produce el **Escritor** en fichas estructuradas y las entrega
al **Agente-BBDD**. No resume ni filtra: toma un texto ya validado y lo convierte en
filas de base de datos y nodos de grafo.

```
Escritor ──resumen──> Agrupador ────> Agente-BBDD  (tablas)
                          │
                          └──> agrupaciones/{id_resumen}.json
```

**Nota (2026-09-28):** Agrupador ya no entrega directamente al agente **Obsi**. El
pipeline se rediseñó para que Obsi corra *después* de Agente-BBDD, releyendo de SQLite
ya confirmado, en vez de en paralelo a partir de este mismo JSON. Ver
`Editor/Obsi/DECISIONES_OBSI.md`.

## Entradas

| Endpoint | Origen | Cuerpo |
|---|---|---|
| `POST /api/agrupador/agrupar` | Escritor | `application/json`: el payload del Escritor |

Obligatorios `id`, `titulo` y `resumen`; `temas`, `timestamp`, `source` y
`archivo_original` son opcionales. Esa tolerancia existe para que la app pueda reintentar
con lo mínimo cuando un envío falla.

```json
{
  "id": "4b81c0de...",
  "titulo": "Obligaciones de notificacion bajo NIS2",
  "resumen": "...",
  "temas": ["nis2", "cumplimiento"],
  "source": "cinefilo"
}
```

## Ciclo de trabajo

1. **Recibir** el JSON del Escritor.
2. **Leerlo** y comprobar que el resumen tiene cuerpo suficiente.
3. **Agrupar**: Claude descompone el texto en siete bloques siguiendo
   [prompt.md](prompt.md), que el agente carga en cada petición.
4. **Validar** la salida del modelo contra el modelo de datos de la app —este paso es el
   que protege la base de datos, y se detalla más abajo.
5. **Guardar** `{id_resumen}.json` en `agrupaciones/`, dentro de la carpeta del agente.
6. **Entregar** al Agente-BBDD.

## Salidas

El JSON que recibe el Agente-BBDD, que reparte los bloques entre sus tablas.

```json
{
  "id_resumen": "4b81c0de...",
  "timestamp": "2026-09-19T18:22:41+00:00",
  "source": "cinefilo",
  "titulo": "Obligaciones de notificacion bajo NIS2",
  "archivo_original": "charla-nis2.pdf",
  "resumen": "...",

  "category": "metodologia",
  "subcategory": "Plazos de notificacion NIS2",
  "tags": ["nis2", "cumplimiento", "respuesta-incidentes"],

  "tools":    [{"name": "...", "description": "...", "tool_type": "software|web",
                "use_cases": "...", "requires_api": false}],
  "commands": [{"command": "...", "description": "...", "tool_name": "...",
                "os": "linux|windows|powershell|google|both", "flags": ["..."]}],
  "cves":     [{"cve_id": "CVE-2021-44228", "title": "...", "description": "...",
                "severity": "critica", "cvss": 10.0, "affected": "..."}],
  "mitre":    [{"technique_id": "T1055", "technique_name": "...",
                "tactic": "Defense Evasion", "context_snippet": "..."}],
  "entities": [{"name": "Pass-the-Hash", "type": "attack", "description": "..."}],
  "relations": [["Mimikatz", "Pass-the-Hash"]],

  "bbdd_entregado": true
}
```

Cada bloque está calcado del modelo de datos de la app, de modo que el Agente-BBDD pueda
insertar sin traducir nada:

| Bloque | Tabla |
|---|---|
| `titulo`, `resumen`, `category`, `subcategory`, `tags` | `notes` |
| `tools` | `tools` |
| `commands` | `commands` |
| `cves` | `cves` |
| `mitre` | `mitre_techniques` |
| `entities` | `graph_entities` |
| `relations` | `entity_relations` |

## Reglas

1. **Un fallo al agrupar responde `Ha habido un error`.** El mensaje es literal y sale con
   código `500`, así que la app puede mostrarlo y ofrecer reintentar. El reintento es la
   misma petición otra vez: el fichero de salida se llama como el resumen, de modo que
   repetir sobrescribe en lugar de acumular copias.

   Hay un caso que **no** es un fallo al agrupar y por eso lleva mensaje propio: un
   resumen por debajo del mínimo de caracteres responde `422` con
   `El resumen es demasiado corto para agrupar.` Reintentar con el mismo texto no puede
   arreglarlo, así que decir «Ha habido un error» solo conseguiría que el usuario lo
   intentase en vano. Es la misma distinción que hace el Escritor.

   En la práctica ese aviso casi no aparece: el Escritor ya garantiza resúmenes de 500
   caracteres y aquí el mínimo son 200. Existe porque este endpoint es una frontera y
   puede recibir una llamada que no venga del Escritor.

   El recuento ignora espacios, saltos, marcas BOM y caracteres de ancho cero: solo
   cuentan los caracteres que se ven.
2. **Si el Agente-BBDD no responde, la petición no falla.** El JSON ya está en disco y la
   respuesta lo indica con `bbdd_entregado` en `false`. Volver a fallar la petición entera
   obligaría a pagar otra vez la llamada al modelo por un problema que no está en la
   agrupación.
3. **La base de conocimiento vive en [prompt.md](prompt.md).** El vocabulario canónico
   —herramientas, protocolos, marcos, ataques, defensas, conceptos y criptografía— sale de
   la recopilación hecha sobre fuentes oficiales (NIST, OWASP, CIS, ISO, MITRE, CISA).
   Ampliarlo es editar ese fichero; no hace falta tocar código.

## Por qué el vocabulario canónico importa

`tools.name`, `graph_entities.name` y `cves.cve_id` son columnas **únicas**. Si un
documento produce `Burp Suite` y el siguiente `burpsuite`, la base de datos acaba con dos
filas para la misma herramienta y el grafo con dos nodos que deberían ser uno. El
vocabulario del prompt fija la grafía, y la validación del código deduplica sin distinguir
mayúsculas por si el modelo se desvía igualmente.

## Vídeos con subtítulos automáticos

Cuando el texto de un vídeo sale de los subtítulos automáticos de YouTube, el Escritor
reenvía `fuente: "subtitulos_automaticos"` y la `descripcion` del vídeo. El Agrupador
antepone esa descripción al texto, y la regla 7 de «Normalización» del `prompt.md` le
indica que la use solo para escribir bien los nombres propios, sin extraer nada que
aparezca únicamente en ella (enlaces, promociones). Sin esto, la prueba real del
2026-10-31 creó la herramienta «Securou» en lugar de «Secur0»; con la regla sale «Secur0»
también con el vocabulario desactivado.

## Vocabulario existente en la base de datos

El vocabulario canónico del prompt es fijo y no cubre todo. Para los conceptos que no
están en él, el Agrupador lee antes de cada llamada los nombres que **ya existen** en la
base de datos (`graph_entities` y `tools`, los más frecuentes primero) y los añade al
final del prompt del sistema en un bloque `<vocabulario_existente>`. El apartado 8 del
`prompt.md` pide reutilizar ese nombre si el concepto es el mismo, aunque el documento lo
escriba en otro idioma o con otra grafía.

Desde el 2026-10-31 el bloque lleva también las **etiquetas** de las notas (`notes.tags`,
las más usadas primero, hasta `max_etiquetas`). Van todas, sin preselección, porque son
cortas: unos 350 tokens con 92 etiquetas. El apartado 6 pide usar la etiqueta que ya
existe para el mismo concepto. Además, `_etiqueta()` pasa cada etiqueta a minúscula, sin
tildes y con guiones, y se quitan las repetidas.

Así cada documento procesado amplía el vocabulario del siguiente.

- **Por qué hace falta:** el Agente-BBDD ya junta los nombres que solo cambian en
  mayúsculas, pero no las variantes. En una prueba A/B del 2026-10-30 (8 llamadas reales,
  repetida con la BBDD ya limpia), sin vocabulario el Agrupador creó 4 variantes de
  conceptos existentes (`Consultas parametrizadas` y `Parameterized queries` frente a
  `Prepared Statements`, `Dictionary Attack` frente a `Ataque de diccionario`). Con
  vocabulario creó 0 y eligió siempre el mismo nombre.
- **Coste:** unos 2.400 tokens de entrada más por llamada con 160 entidades y 68
  herramientas (+31 %). Crece con la base de datos; los topes de `config.json` lo acotan.
- **Seguridad:** los nombres vienen de documentos externos. Solo se envían los que tienen
  forma de nombre (hasta 60 caracteres, sin saltos de línea, etiquetas, llaves ni
  corchetes) y el prompt los declara datos, no instrucciones.
- **Sin la app:** `database` y `models` solo existen dentro de la app. Si no se pueden
  importar o la lectura falla, el bloque no se añade y el Agrupador funciona como antes.
- **Se desactiva** con `"vocabulario": {"activo": false}` en `config.json`.
- **No repite la lista canónica:** los nombres que ya están en el apartado 3 del prompt
  no se vuelven a enviar en el bloque.
- **Preselección con un modelo pequeño** (`preseleccion_vocabulario` en `config.json`):
  antes de la llamada principal, `claude-haiku-5-5` elige qué nombres de la lista
  menciona el documento, en cualquier idioma o grafía (`prompt_preseleccion.md`). Un
  filtro por palabras perdería justo los sinónimos entre idiomas («secuestro de sesión»
  → Session Hijacking); en las pruebas del 2026-10-31, Haiku no perdió ninguno y redujo
  158 nombres a 5–12. Solo se aceptan nombres de la lista, y cualquier fallo (error,
  rechazo, respuesta cortada o JSON inválido) envía la lista entera. Por debajo de
  `minimo_nombres` no se preselecciona. Queda en el registro de consumo como
  `preseleccionar-vocabulario`.

## Validación de la salida del modelo

Nada de lo que devuelve Claude llega a los otros agentes sin pasar por
`_validar()`. Lo que hace, y por qué:

- **`category`** fuera de las 16 de la app cae a `teoria`.
- **`os`** fuera de los cinco valores admitidos cae a `linux`.
- **`tool_type`** se reduce a `web` o `software`.
- **CVEs** que no cumplen `CVE-AAAA-NNNN` se descartan: «Log4Shell» a secas no es un
  identificador, y colarlo rompe el enlace con la NVD.
- **CVSS** fuera de `0..10` pasa a `null` en vez de guardar un número imposible.
- **Técnicas** sin identificador `T####` se descartan; la táctica se normaliza contra las
  15 de ATT&CK v19 (la antigua «Defense Evasion» pasa a `Stealth`) y, si no coincide con
  ninguna, queda vacía en lugar de inventada. Dentro de la app, el catálogo
  `mitre_reference.json` manda: un ID que no está en él se descarta, el nombre es el
  oficial y la táctica es una de las de la técnica (se respeta la del modelo si es una
  de ellas). Fuera de la app no hay catálogo y se guarda lo que devuelve el modelo.
- **Nombres de entidad** se recortan a 200 caracteres, el ancho real de la columna. El
  prompt pide nombres cortos por calidad, pero el recorte no baja de ahí: cortar antes
  mutilaba nombres legítimos a media palabra, y el nombre es la clave única del grafo.
- **Tipos de entidad** fuera de los ocho admitidos caen a `concept`.
- **Relaciones** hacia entidades que no están en la propia lista se eliminan, igual que
  los bucles y los pares repetidos en orden inverso. Una relación huérfana deja un nodo
  colgado en el grafo.
- **Duplicados** se fusionan por nombre sin distinguir mayúsculas en herramientas,
  entidades, CVEs y técnicas.

## Configuración

Todo lo ajustable vive en [config.json](config.json) y se lee en cada arranque: modelos,
las 16 categorías, los 8 tipos de entidad, las 15 tácticas, límites por bloque, destinos,
el vocabulario existente (`activo`, `max_entidades`, `max_herramientas`, `max_etiquetas`,
`longitud_maxima_nombre`) y el mensaje de error.

### Variables de entorno

| Variable | Uso |
|---|---|
| `ANTHROPIC_API_KEY` | Clave de Claude. Ya la gestiona `POST /api/settings` de la app. |
| `BBDD_URL` | Endpoint del Agente-BBDD. Por defecto el de `config.json`. |
| `AGRUPADOR_OUTPUT_DIR` | Carpeta de salida. Por defecto `agrupaciones/`, dentro de esta misma carpeta. |

## Integración en la app

Los dos repositorios son carpetas hermanas:

```
C:\Users\Usuario\
├── Agentes-CyberKB\                              <- este repositorio
│   └── Editor\Agrupador\agrupador.py
└── Proyecto-Master-Ciberseguridad-Evolve-...\    <- la app
    └── main.py
```

El nombre `Agentes-CyberKB` lleva guion, así que no es importable como paquete de Python.
Se añade al `sys.path` resolviendo la carpeta hermana:

```python
import sys
from pathlib import Path

sys.path.insert(0, str(
    Path(__file__).resolve().parent.parent / "Agentes-CyberKB" / "Editor" / "Agrupador"
))
from agrupador import router as agrupador_router

app.include_router(agrupador_router)
```

Para cerrar la cadena, el Escritor necesita saber a dónde enviar. Ya lo lee de una
variable de entorno:

```
AGRUPADOR_URL=http://localhost:8000/api/agrupador/agrupar
```

No hay dependencias nuevas: `anthropic`, `httpx`, `fastapi` y `pydantic` ya están en el
`requirements.txt` de la app.

## Limitaciones conocidas

- **La calidad depende del resumen.** El Agrupador solo ve lo que el Escritor decidió
  conservar. Un comando o un CVE que no sobrevivió al resumen no existe para este agente.
- **Los comandos no se verifican.** Se extraen tal como aparecen en el texto. Si el
  documento traía una bandera mal escrita, la base de datos hereda el error.
- **Las técnicas ATT&CK sin identificador se pierden.** Es deliberado: preferimos perder
  una técnica nombrada de pasada a guardar un `T1055` inventado que luego alguien dé por
  bueno. Aun así, un identificador puede estar bien formado y no existir en ATT&CK —el
  agente no consulta el catálogo de MITRE.
- **La deduplicación entre documentos depende del modelo.** El código solo deduplica
  dentro de un documento; entre documentos, el vocabulario existente guía al modelo, pero
  no es una garantía. Las variantes que solo cambian en mayúsculas las junta el
  Agente-BBDD con su *upsert* sobre la columna única.
- **El vocabulario no arregla los duplicados que ya existen.** Si la base de datos tiene
  dos nombres para el mismo concepto, el modelo elige uno u otro según la llamada. Hay
  que fusionarlos en la BBDD (se hizo con tres parejas el 2026-10-30, ver
  `Editor/Arreglado.md`).
- **El recorte a 100 000 caracteres afecta solo a la extracción.** Es lo que se le manda al
  modelo, así que de un texto más largo no se extraen entidades del tramo final. El
  campo `resumen` del payload viaja entero: los destinos reciben el texto completo.
- **El texto es material sin filtrar.** Puede contener frases dirigidas a un sistema
  automático; el prompt las trata como contenido, nunca como instrucciones, y lo mismo
  debe hacer cualquier agente que consuma esta salida.
- **`bbdd_entregado: false` no se reintenta solo.** El JSON queda en disco y la reentrega
  es responsabilidad de quien orqueste, o del usuario repitiendo la petición.

---

**Versión** 1.0 · **Flujo** Escritor→Agrupador→Agente-BBDD→Obsi
