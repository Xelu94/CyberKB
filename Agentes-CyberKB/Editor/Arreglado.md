# Arreglado

Registro de todo lo que se ha arreglado o cerrado. Lo pendiente vive en
`MEJORAS_A_FUTURO.md`; cuando algo de allí se resuelve, se mueve aquí (fecha +
qué se hizo + cómo se probó) y se borra de allí.

Todos los cambios de 2026-10-15 se hicieron solo en local (sin commit ni push).

---

## 2026-10-15 — Lista de mejoras

### Botón "+ Nueva" (Editor)
Era redundante con el logo "CYBERKB" (mismo `newNote()`), así que se borró el
botón oculto de `index.html`. `newNote()` se mantiene: la usan el logo,
`deleteNote()` y `resetAllNotes()` (verificado con controles reales).

### Botón "Guardar" / `saveNote()` (Editor)
`saveNote()` era código muerto (ningún botón ni atajo la llamaba) y se borró de
`index.html`. Corrección de lo que decía la entrada original: `POST /api/notes`
**no** se había borrado, sigue en `layers/routers/notes.py` igual que
`PUT /api/notes/{id}`. Se dejaron los dos endpoints por si algo externo los usa.

### Campos de Categoría (`#noteCat`) y Tags (`#noteTags`) (Editor)
Tras borrar `saveNote()` eran campos de solo escritura (nadie los leía). Se
borraron los dos campos, sus asignaciones en `newNote()`/`loadNote()`/
`analyzeNote()`/subida de documentos y el CSS `.tags-in`. La categoría y los tags
se siguen viendo en la tarjeta ANÁLISIS IA. Probado en el navegador sin errores.

### Tres fallos encontrados al probar el Editor
- **El ✕ (borrar) y "⬇ Descargar" no aparecían al abrir una nota** tras un estado
  que no fuera "inicial" (`_edPreview()` ocultaba la barra y `loadNote()` no la
  restauraba). Ahora `loadNote()` la muestra siempre. Probado tras un fallo real
  de Cinéfilo.
- **Al pulsar el logo desde otra pestaña se perdía el foco** del campo de título
  (`focus()` antes de cambiar de pestaña). Movido al final de `newNote()`.
- **El logo no limpiaba la URL de vídeo escrita.** `newNote()` ahora vacía
  `edVideoUrl`.

### `.gitignore` de los documentos locales (#4)
Comprobado: el `.gitignore` local ya vuelve a tener `DECISIONES_EDITOR.md` y
`COMPARATIVA_MAIN_VS_AGENTES.md`. No hizo falta cambiar nada.

### Rama `cinefilo-limite-4h` (#5)
Comprobado leyendo los ficheros: sus dos cambios ya están en local en las dos
copias (`duracion_maxima_segundos: 14400` en Cinéfilo y el mensaje `vacio` de
Escritor, usado en `escritor.py:204-205`). Lo de llevarla a `main` remoto es de
GitHub y no se toca.

### Obsi rechaza campos desconocidos (#6)
`IdsSync` en `obsi.py` (las dos copias) tiene `model_config = {"extra": "forbid"}`:
un nombre de campo mal escrito ahora da 422 en vez de "sincronizar" nada en
silencio. Probado: llamada correcta 200, campo mal escrito 422, y el llamador real
(Agente-BBDD → Obsi) sigue entregando (`obsi_entregado: true`).

### Documentación desfasada (#7)
Corregidas, en las dos copias: `Obsi/README.md` y `Obsi/DECISIONES_OBSI.md`
(Obsi ya está construido y enganchado), `Obsi/investigacion-conexion.md` (las
tres preguntas "sin cerrar" se cerraron), `Escritor/README.md` (quien guarda en
la base es Agente-BBDD) y `PLAN_COMANDOS_Y_FRONTEND_BACKEND.md` (Obsi enganchado).

### Borrar una nota no limpiaba sus entidades del grafo (#9)
**2026-09-28.** `DELETE /api/notes/{id}` borraba la `Note` pero dejaba huérfanas
las filas de `graph_entities`/`entity_relations`/`entity_note_map`.

**Arreglado** en `delete_note()` (`layers/routers/notes.py`): se quitan los
vínculos de la nota; las entidades que ya no quedan en ninguna otra nota se borran
con sus relaciones; las compartidas se quedan restándoles 1 a `frequency`. Todo en
la misma transacción y fila a fila (un `query.delete()` masivo hacía que Obsi
recorriera el vault entero tras el commit). Probado con BBDD de prueba, incluido
el caso de SQLite reutilizando el id de la nota borrada; el archivo de la nota
desaparece también del vault. La limpieza de los restos que ya había en la BBDD
real sigue pendiente (ver `MEJORAS_A_FUTURO.md`, "HACER LO ÚLTIMO").

### VirusTotal/MalwareBazaar como herramientas en Forense (#10) — cerrado sin cambios
No es un error: son las herramientas con las que la app analizó la muestra, la
propia app las tiene como recursos web (`WEB_RESOURCES`, vocabulario del
Agrupador, pestaña OSINT) y no se duplican (solo se enlazan y suman una mención).

### Aviso de error emergente
Todo error que la app pone en rojo en la barra inferior (32 sitios, vía
`setStatus(...,'error')`) abre además una ventana centrada (`#errorModal`) que se
cierra con ✕, "Cerrar", Escape o clic fuera. De paso, los mensajes ya no muestran
el JSON del servidor (`{"detail":...}`), solo el texto. Probado en el navegador con
el error de "Reindexar todo" y con un hash inválido en Forense.

---

## 2026-10-15 — Revisión de `layers/routers/*.py` (punto #11)

- **R1 — App abierta a la red sin autenticación.** Escuchaba en `0.0.0.0` con
  CORS `*`. Ahora escucha en `HOST` (por defecto `127.0.0.1`; `HOST=0.0.0.0` en
  `.env` la abre a la red, documentado en `.env.example`) y CORS solo admite
  `localhost`/`127.0.0.1` en `PORT`. Probado: una web ajena recibe 400 / sin
  permiso CORS; la app sigue funcionando; con y sin `HOST` escucha donde debe.
- **R2 — Inyección de variables en `.env` desde Ajustes.** Ahora se recortan los
  extremos y se rechaza con 400 cualquier salto de línea interno. Probado sin
  tocar el `.env` real (mismo hash antes y después).
- **R3 — "Reindexar todo" vaciaba el grafo antes de reanalizar.** Ahora es todo o
  nada: comprueba la clave de Claude, copia el grafo y lo restaura si falla una
  nota (también si BBDD no confirma). El error se muestra sin JSON y el aviso de
  confirmación explica la restauración. Probado con reanálisis simulado.
- **R4 — Forense y el informe de Auditorías congelaban el servidor.** Ahora llaman
  a Claude con `asyncio.to_thread`. Con Claude simulado tardando 5 s, `/api/stats`
  responde en milisegundos durante la espera.
- **R5 — Puerto 8000 fijo en la cadena de agentes.** `main.py` recalcula
  `ESCRITOR_URL`/`AGRUPADOR_URL`/`BBDD_URL`/`OBSI_URL` con el `PORT` real antes de
  importar los agentes (respeta un valor del `.env` solo si apunta a otra
  máquina). `start.bat` ya no abre el navegador en el 8000 (antes se abrían dos
  pestañas). Probado en dos puertos libres.
- **R6 — Herramientas base que reaparecían en el `.exe`.** El marcador del
  catálogo base pasa de la carpeta temporal de PyInstaller a `RUNTIME_DIR`.
  Probado simulando dos arranques del exe y, tras R10, con el `.exe` real: se
  borra `nmap`, se reinicia el exe y no reaparece (17 herramientas).
- **R7 — Archivos que se acumulaban.** `/api/upload` (`layers/routers/analyze.py`)
  borra la copia del documento en cuanto extrae el texto (en un `finally`, como ya
  hacía el endpoint de subida del Escritor); antes se quedaban en `uploads/` para
  siempre. La descarga del PDF de una nota (`layers/routers/notes.py`) borra su
  carpeta temporal tras enviar el fichero. Probado con un servidor de prueba y
  carpetas de prueba: subidas vacía, corta y de tipo no admitido dejan 0 archivos;
  el PDF se descarga bien (200, `%PDF-`) y no queda carpeta temporal. Los 35
  archivos antiguos de `uploads/` no se tocaron (ver `MEJORAS_A_FUTURO.md`).
- **R8 — Dos procesos a la vez se pisaban la tira de pasos.** `progreso.py` ahora
  admite una sola vuelta: `iniciar()` lanza `Ocupado` si ya hay una, y vídeo
  (Cinéfilo, las dos copias), documento y Analizar responden 409 "Ya hay un proceso
  en curso; espera a que termine." `/api/upload` comprueba antes de guardar o leer
  el fichero. El Editor trata el 409 como aviso (popup y vuelta a "inicial"), no
  como fallo de Cinéfilo/Escritor; `API.post` adjunta el código de estado al error.
  De paso, `set_paso()` ya no deja el estado "activo" colgado tras reindexar,
  re-extraer o Forense (que no llaman a `terminar()`). Probado: con un Analizar de
  6 s en marcha las otras tres entradas reciben 409; al acabar (o si falla pronto)
  se libera; en el navegador, pulsar Transcribir durante un Analizar muestra el
  aviso sin tarjeta de error.
- **R9 — El navegador mostraba una versión vieja de la página.** `GET /` sirve
  `index.html` con `Cache-Control: no-cache`, así que el navegador lo vuelve a pedir
  en cada carga en vez de reutilizar una copia vieja. Esta versión de Starlette no
  responde 304, así que se descarga entero cada vez (~418 KB; despreciable en
  local). Probado: la cabecera sale en la respuesta y una segunda carga en el
  navegador viene de la red, no de la caché. Un navegador que ya tuviera guardada
  la copia antigua puede necesitar un Ctrl+F5 una última vez.
- **R10 — El `.exe` no arrancaba desde que se integraron los agentes.**
  Confirmado compilando con el `.spec` de antes: `ModuleNotFoundError: No module
  named 'cinefilo'` nada más arrancar. Arreglo en `cyberkb.spec`: los agentes van
  como ficheros fuente en su propia carpeta dentro del exe (con su `config.json` y
  `prompt.md`; congelarlos como módulos sueltos los habría puesto a todos en la
  misma carpeta y sus `config.json` chocarían), más las dependencias que solo usan
  ellos (yt-dlp, openai, reportlab y sus datos) y `mitre_reference.json`. En
  `main.py`, solo en el exe, las salidas de los agentes van a `salidas/` junto al
  ejecutable en vez de a la carpeta temporal. Probado con el `.exe` real (compilado
  en una carpeta temporal): arranca, sirve la página, el catálogo MITRE responde,
  y Agente-BBDD → Obsi guarda en `data/` y en el `vault/` junto al exe. Probado
  también de punta a punta con la clave real de Claude (cargada solo en el entorno
  del proceso, nunca a disco), las tres vías de entrada: (1) Analizar un comando
  (Agrupador/Opus) → nota `enumeracion`; (2) subir un documento (Escritor/Sonnet →
  Agrupador → BBDD → Obsi) → nota `metodologia` + PDF generado con reportlab dentro
  del exe; (3) vídeo de YouTube (Computerphile, SQL injection) → Cinéfilo saca los
  subtítulos oficiales (21.959 car.), cadena de los 5 agentes completa, nota + PDF.
  Para compilar se instaló PyInstaller 6.22.3 en el `.venv` (con permiso;
  desinstalable con `pip uninstall pyinstaller`).

---

## 2026-10-18 — Reintento automático ante refusal de Opus

El Agrupador fallaba de forma intermitente con contenido ofensivo (fuerza bruta,
credenciales): Opus rechazaba la extracción y la nota no se guardaba. Ahora:

- **Backend (`Agrupador`, las dos copias):** `_clasificar` reintenta la misma
  llamada hasta `reintentos_refusal` veces (config, por defecto 2 → 3 intentos)
  cuando `stop_reason == "refusal"`. Entre intentos publica un aviso en
  `progreso.set_aviso("…reintentando (n/2)…")` y espera 1,5 s. Si se agotan, lanza
  `RefusalAgrupador`, que `_procesar` convierte en `HTTPException 503` con mensaje
  propio (`errores.refusal` en config), distinto del 500 genérico.
- **`progreso.py`:** nuevo campo `aviso` + `set_aviso`/`limpiar_aviso`; `iniciar`
  y `terminar` lo resetean.
- **Frontend (`index.html`):** el poll de progreso (vídeo/documento) y un poll
  nuevo (`_edStartAvisoPoll`, para Analizar) pintan el aviso en **amarillo**
  mientras se reintenta. El fallo final (503, agotados los reintentos) sale en
  **rojo con popup**, como pidió el usuario.
- **Probado:** lógica del backend con cliente simulado (2 refusals + éxito →
  clasifica y emite 2 avisos; refusal siempre → 503). En el navegador, con un
  server que simula los reintentos: en **Analizar** y en **documento** aparece
  "reintentando (1/2)…"/"(2/2)…" en amarillo y, al tener éxito, "Guardado"; al
  agotar en Analizar, mensaje rojo con popup. El **vídeo** usa el mismo poll.

**Limitación conocida (no bloqueante):** el aviso amarillo de reintento funciona en
los tres flujos, pero el *mensaje final* específico de refusal en rojo solo sale en
**Analizar**. En documento/vídeo el 503 del Agrupador se absorbe en la cadena
(`agrupador_entregado: false` → nota no guardada) y el fallo final se muestra con el
texto genérico "procesado pero no guardado". Propagarlo pediría tocar Escritor y
Cinéfilo; se deja apuntado en `MEJORAS_A_FUTURO.md`.

---

## 2026-10-18 — WHOIS de OSINT

Dos problemas, diagnosticados con pruebas reales: (1) con `.com` y gTLD el WHOIS
funcionaba pero las fechas salían como texto crudo de Python
(`[datetime.datetime(1997, 9, 15, ...), ...]`), porque `python-whois` a veces
devuelve una lista de datetimes y el código hacía `str()` sobre ella; (2) con `.es`
el servidor WHOIS (puerto 43) no responde (timeout), la librería devolvía todos los
campos vacíos y la app mostraba una **tarjeta en blanco** sin avisar.

**Arreglo en `osint_tools.py::whois_lookup`:**
- **RDAP como fuente principal** (`https://rdap.org/domain/<dominio>`, HTTPS/443):
  fechas ISO limpias y sin los bloqueos del puerto 43. Cubre `.com`/`.net`/`.org` y
  la mayoría de gTLD.
- **Fallback** a la librería `python-whois` (ahora en `asyncio.to_thread`, así no
  congela el servidor) con las fechas normalizadas a `AAAA-MM-DD` (`_fecha_whois`).
- Si ninguna vía da datos (típico en `.es` y otros ccTLD sin WHOIS/RDAP público),
  devuelve `error` + `info` con un **aviso claro**, que el frontend ya pinta en rojo.

**Probado contra la app real con red:** `google.com` → fuente RDAP, Creación
1997-09-15, Expiración 2028-09-14, registrar MarkMonitor, 4 nameservers; `google.es`
→ aviso "No se obtuvieron datos WHOIS… (.es no permite consultas automáticas…)". En
la interfaz las fechas se ven legibles y el `.es` muestra el aviso en vez de una
tarjeta vacía. `osint_tools.py` es solo del repo de la app (no tiene copia en
`Agentes-CyberKB`). Límite externo que queda: `.es` no es consultable por ninguna
vía automática, solo por la web de NIC.es con CAPTCHA.

---

## 2026-10-18 — Pérdida de información al resumir (opción B)

**Medición (clave real de Claude, base de prueba):** el Agrupador solo veía el
resumen del Escritor (~25% del texto), así que perdía entre el 47% y el 67% de las
entidades del grafo y entre el 60% y el 100% de las técnicas MITRE (en
`entrenamiento_capas_adicionales.md` el resumen no nombró ninguna técnica, 0/7).

**Arreglo:** el Escritor incluye el `texto_original` en el payload que manda al
Agrupador, y el Agrupador extrae de ahí (el resumen se queda solo para la nota). Si
llega un payload sin `texto_original` (p. ej. `/api/analyze`), usa el resumen como
antes. El tope de extracción del Agrupador sube de 20.000 a 100.000 caracteres
(`recorte_resumen`). Por encima de 100.000 caracteres el Escritor **no procesa a
medias**: responde 422 con "El documento supera los 100.000 caracteres. Divídelo en
partes más pequeñas y súbelas por separado." (`max_caracteres_entrada` en su
config). Cambios en las dos copias de Escritor y Agrupador.

**Resultado medido, mismos dos documentos:**

| Documento | Entidades que sobreviven | Técnicas MITRE que sobreviven |
|---|---|---|
| material_entrenamiento_agrupador.md | 33% → **91%** (21/23) | 40% → **100%** (10/10) |
| entrenamiento_capas_adicionales.md | 53% → **90%** (27/30) | 0% → **100%** (7/7) |

**Matices:** los dos documentos no tienen comandos, CVEs ni herramientas reales, así
que esa parte no se pudo medir; el Agrupador no es determinista y los recuentos
tienen algo de ruido (por eso 91% y no 100% en entidades). El coste sube: cada
documento largo manda mucho más texto a Opus.

---

## 2026-10-20 — Pérdida de información al resumir (V1: la nota guarda el texto original)

**Qué quedaba perdiendo la opción B anterior:** el Agrupador ya extraía del texto
original, pero la nota en BBDD seguía guardando `content = resumen`. Un reanálisis,
reindexado o exportación posterior volvía a trabajar sobre el resumen recortado, no
sobre el original: la pérdida no estaba en la extracción inicial, estaba guardada en
la base de datos.

**Arreglo (V1):**
- `Agrupador/agrupador.py`: el payload que manda a Agente-BBDD incluye
  `texto_original` (sin recortar) además del `resumen`.
- `Agente-BBDD/agente_bbdd.py`: `Agrupacion` acepta `texto_original`; si llega, la
  nota guarda `content = texto_original` (antes era siempre `resumen`); `summary`
  sigue siendo el resumen. Mismo criterio en la fusión de un reintento
  (`_fusionar(fila, "content", ...)`).
- `Escritor/escritor.py`: el tope de 100.000 caracteres (`max_caracteres_entrada`)
  ahora solo se aplica a documentos subidos desde la app (`origen == "app"`); los
  vídeos que llegan desde Cinéfilo ya no lo sufren, porque sus subtítulos pueden
  superarlo en vídeos largos sin que eso sea un documento mal dividido.

**Prueba (sin API, servidor simulado):** con los mismos dos documentos de
entrenamiento (`material_entrenamiento_agrupador.md`,
`entrenamiento_capas_adicionales.md`), comparando extracción directa sobre el texto
original contra lo que de verdad llega a la BBDD tras pasar por Escritor →
Agrupador → Agente-BBDD: coinciden al 100% (CVEs, técnicas MITRE, herramientas y
comandos detectados), y `note.content` guardado es el texto original, no el
resumen — confirmado leyendo el código real de ambos agentes, no solo simulando.
Esto significa que un reindexado o reanálisis futuro ya parte del texto completo,
no de un resumen recortado.

**Pendiente, no es parte de este arreglo:** mejorar la formulación de los resúmenes
que genera el Escritor (se deja para una ronda aparte).

**Prueba con clave real (2026-10-20), mismos dos documentos, llamando a Escritor y
Agrupador reales (Sonnet + Opus, sin servidor ni mock):**

| Documento | MITRE extraídas | CVEs | Entidades | Aviso |
|---|---|---|---|---|
| material_entrenamiento_agrupador.md | **10/10** (100%, verificado contra regex) | 0/0 | 25 | — |
| entrenamiento_capas_adicionales.md | **7/7** (100%, verificado contra regex) | 0/0 | **30** | tope `max_entidades` (30) alcanzado exacto |

Las técnicas MITRE se verificaron contra un regex sobre el texto original
(`T\d{4}(\.\d{3})?`): el Agrupador no se dejó ninguna de las que aparecen con ese
formato en ninguno de los dos documentos. Ninguno de los dos documentos tiene CVEs,
herramientas ni comandos reales, así que esa parte sigue sin poder medirse con este
material (ver nota de "Matices" en la medición anterior).

**Fallo detectado:** en `entrenamiento_capas_adicionales.md` la extracción llegó
exactamente a las 30 entidades que permitía `max_entidades` — la misma cifra que
ya se vio en la medición del 2026-10-18. Dos veces seguidas en el tope exacto es
indicio de recorte real, no de casualidad.

**Arreglo:** `max_entidades` sube de 30 a 40 en `Agrupador/config.json` (las dos
copias). El límite se aplica después de la respuesta (`_unicos(..., max_entidades)`
en `agrupador.py`), no en el `json_schema` que se manda al modelo, así que basta
el cambio de config.

**Reprueba con clave real (2026-10-20), mismo documento:** con el tope en 40, la
extracción real volvió a dar **30 entidades** — por debajo del nuevo tope, así que
esta vez es el número real que encontró el modelo, no un recorte. Confirma que
antes sí se estaba perdiendo resultado por el límite.

---

## 2026-10-20 — Variabilidad conocida del Agrupador en técnicas MITRE (documentado, no corregido)

Al medir V1 se encontró que una llamada al Agrupador sobre un documento real
(SQLi, sin explotación verificada en el texto) no devolvió ninguna técnica MITRE,
mientras que la medición anterior sobre el mismo documento sí había encontrado
una. Se repitió la llamada al Agrupador 3 veces con el mismo `texto_original`:
2 de 3 veces devolvió T1190 + T1595, 1 de 3 no devolvió ninguna. Confirmado que
no es pérdida de datos (el texto llega completo en las tres) ni fallo de código:
es variabilidad del modelo en un caso límite (sin explotación verificada, así que
etiquetar la técnica es cuestión de juicio). Anotado como pendiente de decisión
en `MEJORAS_A_FUTURO.md` ("Variabilidad del Agrupador al extraer técnicas MITRE"),
sin tocar `agrupador.py`.

---

## 2026-10-20 — Presentación del Escritor: PDF con color/tablas y resumen con tablas

**Qué pedía el usuario:** los resúmenes y el PDF descargable eran "poco
vistosos", partes que se beneficiarían de tablas (herramientas, comandos, listas
comparables) se forzaban a viñetas, y la redacción/organización podía mejorar.

**Arreglo, mostrado primero en mockup (PDF de muestra) y aprobado antes de
aplicar:**
- `Escritor/escritor.py::_a_pdf` rehecho: color de acento verde (el mismo que usa
  el frontend), línea divisoria bajo el título, tipografía con jerarquía (título/
  epígrafes en negrita, cuerpo en gris oscuro), **tablas Markdown reales**
  (`| col | col |`) renderizadas como tabla de ReportLab con cabecera oscura y
  filas alternas, y soporte de **negrita `**x**`** y **`código` en línea** (en
  verde, tipografía Courier) dentro de párrafos, viñetas y celdas. Una tabla con
  filas de distinto número de columnas (markdown mal formado) se omite en vez de
  romper el PDF.
- `Escritor/prompt.md`: nueva instrucción en la sección de redacción para usar
  una tabla Markdown cuando el contenido es tabular (herramientas con tipo/uso,
  comandos con efecto, CVEs con severidad, cronologías), en vez de forzarlo a
  viñetas repetitivas; actualizado el punto del formato de salida para incluir
  tablas como sintaxis permitida.

**Probado con clave real** sobre el documento de SQLi (`07-09-2026 - SQLi y
fundamentos de SQL - Carlos Gómez.docx`): el resumen generado por el nuevo prompt
incluyó una tabla real (cláusulas SQL con su función) donde antes habría sido una
lista de viñetas, y el PDF se generó correctamente con esa tabla, título con línea
de acento y negrita/código en línea. Cambios sincronizados en las dos copias de
Escritor; compila en ambas.

**Pendiente, no es parte de este arreglo:** el contenido de la nota sigue
mostrándose en pantalla (Editor) en un `<textarea>` con el markdown en crudo, sin
renderizar tablas/negrita/títulos — queda en `MEJORAS_A_FUTURO.md` pendiente de
decidir si se quiere cambiar.

---

## 2026-10-20 — Renderizado del resumen en la vista "Análisis IA" del Editor

**Qué pedía el usuario:** la sección "Resumen" de la tarjeta de análisis (donde
se ve tras subir/analizar un documento) mostraba el markdown en un único párrafo
con los símbolos `##`/`-`/`|` en crudo, en vez de con títulos y párrafos
separados — "no que esté todo en el mismo párrafo".

**Arreglo en `index.html` (única copia, no está duplicado en `Agentes-CyberKB/`):**
- Nueva función `mdToHtml()`: convierte el markdown del resumen (`##`, `-`,
  `**negrita**`, `` `código` ``, tablas `|col|col|`) a HTML estructurado —
  títulos, párrafos y listas separados, tablas reales. Todo el texto pasa por
  `esc()` antes de aplicar el formato, así que no es posible inyectar HTML desde
  un resumen generado por el modelo.
- `showAIResult()`: la sección "Resumen" usa `mdToHtml(res.summary)` en vez de
  `esc(res.summary)` — era el único sitio del frontend que mostraba el resumen así.
- CSS nuevo (`.md-h2`, `.md-p`, `.md-ul`, `.md-code`, `.md-table`) para que encaje
  con el estilo del resto de la tarjeta.
- Color de los títulos, a petición del usuario tras verlo en vivo: las etiquetas
  de fuera de cada sección (TEMA/RESUMEN/TAGS/...) pasan de cian a **verde**
  (`.ai-section-title`), y los subtítulos de dentro del resumen (los `##` del
  propio texto) a **azul** (`.md-h2`) — para no tener todo en el mismo tono de
  azul/cian como al principio.

**Probado en la app real** (servidor local arrancado con la clave real, sin
tocar la BBDD): nota real "Demostración práctica de inyección SQL en una
aplicación web" — títulos de sección en verde, subtítulos del resumen en azul,
párrafos separados, código en línea resaltado en naranja monoespaciado. Sin
errores en consola.

**No tocado en esta ronda:** el `<textarea>` oculto (`#noteContent`, usado por
`loadNote`/`analyzeNote` para leer/escribir el contenido) sigue en crudo — solo
se cambió la vista de solo lectura de "Análisis IA".

**Corrección el mismo día:** se había aplicado al `prompt.md` una variante ("A")
que le pedía al Escritor no tabular herramientas/comandos/CVEs/MITRE en el
resumen, para no duplicar lo que la app ya muestra en sus propias vistas. El
usuario aclaró que el PDF descargable sí debe llevar esas tablas (tiene que
quedar completo por sí solo, sin depender de las otras pestañas de la app) —
revertido: `prompt.md` vuelve a permitir tablas para herramientas, comandos,
CVEs, técnicas MITRE y cronologías, igual que el primer mockup aprobado. Esto
significa que la vista "Resumen" de la app puede mostrar esa tabla duplicada
con los chips/tabla de comandos nativos — aceptado conscientemente, no es un
descuido. Confirmado con llamada real: el resumen volvió a traer una tabla
(controles de seguridad); en esa pasada concreta no generó la de herramientas/
comandos, variabilidad del modelo ya conocida (ver sección MITRE más arriba).
Sincronizado en las dos copias de Escritor.

**Refuerzo posterior (mismo día):** `prompt.md` añade una instrucción obligatoria: si el documento menciona 2+ herramientas o 2+ comandos/cargas, el resumen incluye tabla de herramientas y/o de comandos. Probado con llamada real sobre el documento de SQLi: 3 tablas en el resumen. Sincronizado en ambas copias.

---

## 2026-10-20 — Frontend del Editor "Parte 3": comprobado y cerrado

La sección "Frontend del Editor — Parte 3 del plan, sin construir" de
`MEJORAS_A_FUTURO.md` estaba desfasada (ya lo advertía una nota del 2026-10-15).
Comprobado punto por punto en `index.html`: (1) campo de URL de vídeo con
"Transcribir" → `/api/cinefilo/transcribir` existe; (2) tira de progreso por etapas
(`#edPipeSteps`) existe; (3) el resultado se muestra con la tarjeta "Todo se ha
hecho con éxito" y, si Obsidian falla, con la tarjeta de aviso naranja en lugar de
los chips sueltos del plan; (4) reintento genérico (`_edRetry`) y reintento aislado de
Obsidian (`_edRetryObsi`, solo llama a `/api/obsi/sync`) existen. Sección retirada de
`MEJORAS_A_FUTURO.md`.

---

## Actualización de código a las versiones actuales del 21/10/2026

**Revisión inicial.** Python 3.13.15 (el del sistema y el del `.venv`, al día en su
rama) y D3 7.8.5 en el frontend (única librería externa, desde cdnjs; no se
comprobó si hay una más nueva). `requirements.txt` usa mínimos abiertos (`>=`), así
que no hizo falta tocarlo.

**Se actualizó en el `.venv`, con "sí" explícito del usuario, en dos tandas:**

| Tanda | Paquetes |
|---|---|
| 1 (bajo riesgo) | fastapi 0.141.1→0.157.0, starlette 1.6.0→1.9.0, pydantic 2.13.5→2.14.1 (core 2.46.5→2.50.1), uvicorn 0.52.4→0.54.0, cryptography 50.0.1→50.0.2, dnspython 2.8.0→2.9.0, certifi, idna, anyio, charset-normalizer, greenlet, httptools, jiter, python-dotenv, websockets, watchfiles (fastapi trajo `opentelemetry-api` nuevo) |
| 2 (saltos mayores) | anthropic 1.4.0→2.0.0, SQLAlchemy 2.0.52→2.1.6, openai 3.19.2→3.36.0, pillow 12.3.0→13.0.0 |

Copias de las listas anteriores (`pip freeze`) guardadas en el scratchpad de la
sesión, por si hubiera que volver atrás.

**Único cambio de código:** `database.py` importa `declarative_base` desde
`sqlalchemy.orm` (el import antiguo estaba deprecado desde SQLAlchemy 2.0).

**Pruebas hechas**
- `pip check` sin conflictos; todos los `.py` de la app y los agentes compilan.
- Comprobador propio con `ast` (no hay linters instalados): 27 ficheros, 0 nombres
  sin definir.
- App en marcha: 10 endpoints de lectura con 200; validación 422 correcta en
  `/api/obsi/sync` y `/api/escritor/resumen-agente`; sin errores en el log del
  servidor ni en la consola del navegador; el resumen de una nota real se
  renderiza bien.
- CRUD completo con `TestClient` sobre BBDD temporal (SQLAlchemy 2.1): notas
  (crear, leer, actualizar, buscar, borrar), comandos, herramientas, CVEs, MITRE,
  grafo, grafo de Obsi, exportación y PDF de nota — 18 llamadas, 0 fallos.
- Ruta de Whisper (Cinéfilo) con `openai` 3.36 contra un servidor HTTP simulado: 2
  peticiones a `/v1/audio/transcriptions` y texto unido correctamente.
- Pipeline real con llamadas a Claude, en servidor aislado (BBDD, vault y salidas
  temporales; la BBDD real se mantuvo en 15 notas): documento SQLi (47.789
  caracteres, 66 s) y vídeo de Computerphile (21.959 caracteres, 54 s) completaron
  la cadena con `escritor_entregado`/`agrupador_entregado` y `obsi_entregado` a
  true. Resultado: 2 notas con el texto original completo, 12 herramientas, 16
  comandos, 2 técnicas MITRE, 31 entidades, 28 relaciones y 24 ficheros en el vault.

**Aviso que queda (ya existía, no viene de la actualización):**
`datetime.utcnow()` está deprecado en Python 3.12+ y lo usan los modelos y tres
routers (`audits.py`, `chat.py`, `notes.py`). Funciona; anotado en
`MEJORAS_A_FUTURO.md`.

**No comprobado:** un vídeo sin subtítulos oficiales con la API real de Whisper
(solo se probó simulada), y las pestañas que llaman a servicios externos (OSINT,
VirusTotal, NVD), que necesitan red y claves.

---

## 2026-10-23 — Seguridad S1 y S2: peticiones cruzadas (CSRF) y DNS rebinding

Primeros dos puntos de la revisión de seguridad del 2026-10-22 (ver
`MEJORAS_A_FUTURO.md`, "Revisión de seguridad de la app").

**Comprobado antes de arreglar, contra la app en marcha:** un POST con
`Origin: https://web-maliciosa.example` a `/api/osint/dmarc` respondía 200, y un GET
con `Host: atacante.example:8000` a `/api/stats` también. Es decir: una web abierta en
el navegador podía lanzar subidas, consultas OSINT o análisis forenses contra la app
(CORS solo impide leer la respuesta, no enviar la petición), y un dominio que
resuelva a 127.0.0.1 podía leer y borrar toda la base.

**Arreglo en `main.py`:**
- `TrustedHostMiddleware`: solo se aceptan los Host `localhost` y `127.0.0.1`, más
  los que se pongan en la variable nueva `ALLOWED_HOSTS` (para cuando se abre a la
  red con `HOST=0.0.0.0`). Documentada en `.env.example`.
- Middleware `_bloquear_origen_ajeno`: las peticiones de escritura (todo lo que no
  sea GET/HEAD/OPTIONS) se rechazan con 403 si traen un `Origin` que no es la propia
  app (incluido `Origin: null` de iframes aislados) o, sin `Origin`, un
  `Sec-Fetch-Site: cross-site`. Las peticiones sin `Origin` (curl, y las llamadas
  HTTP entre agentes, que van a `127.0.0.1:PUERTO`) siguen pasando.
- CORS usa la misma lista de orígenes.

**Probado:** ataques → POST con Origin ajeno 403, con `Origin: null` 403, con
`Sec-Fetch-Site: cross-site` 403, subida multipart a `/api/upload` con Origin ajeno
403, GET con Host ajeno 400 (también `/api/export`). Legítimo → GET por
`127.0.0.1` y por `localhost` 200, POST desde la propia app (Origin localhost o
127.0.0.1) 200, POST sin Origin 200, llamada interna de agente a `/api/obsi/sync`
200, preflight CORS desde la app 200. En el navegador, los POST de la app pasan, la
nota se abre y el resumen se pinta, sin errores en consola.

**Pendiente relacionado:** S3 (contraseña o token cuando se abre a la red). Si
alguien usa `HOST=0.0.0.0` sin poner su IP en `ALLOWED_HOSTS`, la app le
responderá 400 hasta que la añada.

---

## 2026-10-30 — Restos huérfanos del grafo en la BBDD real

Se borraron en `data/cyberkb.db` los restos que dejaron los borrados de notas
anteriores al arreglo de `delete_note()` del 2026-10-15. Recuento previo, igual que
el de aquel día: **12 vínculos** de `entity_note_map` a notas inexistentes, **1
entidad** sin nota viva (`Robo de sesión`, id 71) y **1 relación** que la tocaba.

- Copia de seguridad previa con la API de backup de SQLite:
  `data/cyberkb.db.pre-limpieza-grafo-20261030-173231` (`integrity_check` ok).
- Borrado en una sola transacción, que se deshacía si las cifras no coincidían con
  el recuento.
- Comprobado después: 0 vínculos huérfanos, 0 entidades sin nota, 0 relaciones a
  entidades inexistentes, `integrity_check` ok. Quedan 163 entidades.
- El vault de Obsidian no se tocó: no guarda las entidades del grafo (solo notas,
  herramientas, comandos, CVE y técnicas MITRE).

### Fusión de entidades duplicadas español/inglés

Una prueba A/B del vocabulario del Agrupador (8 llamadas reales, sin escribir en la
BBDD) destapó parejas del mismo concepto con un nombre en español y otro en inglés.
Se fusionaron tres, conservando el nombre en inglés según la regla 5 de
«Normalización» del `prompt.md` del Agrupador:

| Se queda | Fusionada dentro | Notas | Frecuencia |
|---|---|---|---|
| Second-Order SQL Injection (134) | SQL Injection de segundo orden (67) | 4 | 9 |
| Offline Password Cracking (137) | Cracking offline (131) | 2 | 2 |
| Prepared Statements (70) | Consultas parametrizadas (28) | 6 | 13 |

Por cada pareja: las notas y relaciones de la entidad fusionada pasaron a la que se
queda (pesos sumados cuando la relación ya existía, la relación entre ambas
eliminada), se sumaron las frecuencias y se conservó la descripción de la que se
queda. «Session Hijacking» y «Robo de cookies de sesión» se mantienen separadas a
propósito: la segunda es un concepto más concreto.

- Copia previa: `data/cyberkb.db.pre-fusion-parejas-20261030-173517`.
- Una sola transacción con comprobaciones por pareja (notas y vecinos esperados).
- Comprobado después: `integrity_check` ok, 160 entidades, ninguno de los tres nombres
  fusionados, 0 vínculos o relaciones rotos, 0 relaciones consigo misma, 0 pares
  repetidos.

### Vocabulario existente en el Agrupador

Para que la fusión no se deshaga con el siguiente documento, el Agrupador lee ahora los
nombres que ya existen en `graph_entities` y `tools` y los añade al prompt del sistema
(`_vocabulario()` en `agrupador.py`, apartado 8 del `prompt.md`, bloque `vocabulario` de
`config.json`). Detalle en el README del Agrupador.

- Prueba A/B repetida con la BBDD ya limpia (8 llamadas): sin vocabulario se crearon 4
  variantes de conceptos existentes, entre ellas `Consultas parametrizadas`, recién
  fusionada; con vocabulario, 0, y el mismo nombre en 4/4 llamadas.
- Probado con el código real: fuera de la app devuelve el bloque vacío sin fallar;
  dentro lee 160 entidades y 68 herramientas; 2 llamadas reales a `_clasificar()`
  reutilizaron los nombres existentes. Ninguna prueba escribió en la BBDD.
- Coste: unos 2.400 tokens de entrada más por llamada (+31 %).
- La app necesita reiniciarse para cargar el cambio de código y de `config.json`.

### Agrupador: Opus 5 → Opus 5.5 (primer paso del plan de ahorro)

Cambio de una línea en `Agrupador/config.json` (`modelo.principal`: `claude-opus-5` →
`claude-opus-5-5`). Opus 5.5 cuesta $4 / $20 por millón de tokens frente a $5 / $25, con el
mismo tokenizador. Ningún cambio de código: el Agrupador ya usaba razonamiento adaptativo
con `effort` explícito y salida estructurada, sin herramientas forzadas ni conversación
multiturno, que son lo que rompe la migración.

- Respaldo `claude-opus-4-8` comprobado en `/v1/models`: está en `allowed_fallback_models`
  de `claude-opus-5-5` (junto a `claude-opus-5`).
- Prueba con el `_clasificar()` real, sin escribir en la BBDD: los dos textos de la prueba
  A/B del vocabulario, 2 veces cada uno (4 llamadas). Las 4 las respondió Opus 5.5, sin
  rechazos. Mismos nombres que Opus 5 en los tres conceptos de la prueba
  (`Second-Order SQL Injection`, `Session Hijacking`, `Offline Password Cracking`), 0
  variantes nuevas, 3 herramientas y 2 técnicas MITRE por llamada, como Opus 5.
- Coste medio por llamada: $0,0993 con Opus 5 → **$0,0778 con Opus 5.5 (−21,6 %)**. La
  salida media bajó de 1.958 a 1.872 tokens.
- La app necesita reiniciarse para cargar el cambio de `config.json`.

### Cinéfilo: Haiku 4.5 → Haiku 5.5 (segundo paso del plan de ahorro)

`Cinefilo/config.json`: `clasificador.modelo` pasa a `claude-haiku-5-5` ($0,10 / $0,50
por millón de tokens frente a $1 / $5). En `cinefilo.py`, `_clasificar()` omitía
`effort` y el razonamiento adaptativo para cualquier Haiku; ahora solo los omite en la
familia 4, porque Haiku 5.5 los admite y sin `effort` razona a `medium` por defecto. Se
envía el `effort: low` de `config.json`. `modelo_respaldo` sigue en `null`: Haiku 5.5 no
admite respaldo en el servidor.

- Prueba con el `_clasificar()` real (solo clasifica, no descarga ni transcribe): 4
  fichas de vídeo y 6 textos de `Escritor/evals/casos/`, 1 vez con Haiku 4.5 y 2 con
  Haiku 5.5. Aciertos: 10/10 con Haiku 4.5 y **20/20 con Haiku 5.5**, sin rechazos ni
  cortes por `max_tokens`.
- Coste medio por llamada: $0,00361 → **$0,00046 (−87 %)**, aunque el nuevo tokenizador
  cuenta ~29 % más tokens de entrada (3.037 → 3.922).
- Cambio de comportamiento: por metadatos, Haiku 5.5 da certeza 0.8 (respeta el tope del
  prompt), justo el umbral de descarte; Haiku 4.5 daba 0.95–1.0. Anotado en el README.
- Sin probar: contenido ofensivo (red team, exploits). Haiku 5.5 tiene un filtro de
  ciberseguridad nuevo y un rechazo sale como error genérico; conviene comprobarlo con
  vídeos reales.
- La app necesita reiniciarse para cargar el cambio.

### Cinéfilo: más margen en el descarte por metadatos

Con Haiku 5.5, la certeza de los «no» por metadatos quedaba en 0.80, justo el umbral de
descarte. Dos cambios:

- `Cinefilo/prompt.md`: el tope de 0.8 se aplica solo a metadatos escuetos o ambiguos;
  si todo apunta claramente al mismo tema, la certeza puede llegar a 0.95. El apartado de
  entradas menciona los campos nuevos.
- `cinefilo.py`, `_descarte_por_metadatos()`: la ficha añade la categoría, la duración y
  los capítulos de `yt-dlp` cuando el vídeo los trae; si no, la línea se omite.

Prueba A/B previa (80 llamadas, 10 fichas: 4 de seguridad, 3 de ellas con título vago; 5
ajenas, 3 con «hack» en el título; 1 frontera), prompt actual/afinado × ficha
actual/ampliada. Variante elegida, las dos juntas: 0/8 vídeos de seguridad descartados,
10/10 ajenos descartados, certeza media en ajenos **0.83 → 0.93**, veredicto correcto en
los de seguridad **4/8 → 8/8**.

Prueba con el código real (24 llamadas, las 10 fichas en formato `yt-dlp` más 2 sin
capítulos ni categoría): 0 de seguridad descartados, 12/12 ajenos descartados, 0
errores. La ficha sin capítulos sale sin líneas vacías. El vídeo frontera (novedades de
Windows con un capítulo sobre BitLocker) pasa a transcribirse en vez de descartarse.

- Limitación: las fichas son inventadas; muchos vídeos reales no tienen capítulos.
- La app necesita reiniciarse para cargar el cambio.

## 2026-10-31 — Vídeos sin subtítulos oficiales: subtítulos automáticos

Sin `OPENAI_API_KEY` (no está configurada), un vídeo sin subtítulos oficiales daba error.
Con ella, se pagaba una transcripción aunque YouTube ofrece gratis sus subtítulos
automáticos.

**Cinéfilo.** `_extraer_texto()` prueba, por orden: subtítulos oficiales → **subtítulos
automáticos** → transcripción de pago. `_url_subtitulos(info, automaticos=True)` solo
acepta la pista original (`-orig`): YouTube ofrece ~157 pistas automáticas por vídeo y
casi todas son traducciones automáticas. El resultado queda marcado como
`fuente_texto: "subtitulos_automaticos"`. Nuevo `automaticos_como_respaldo: true` en
`config.json`. `_enviar_a_escritor()` envía también `fuente` y, con automáticos, la
`descripcion` del vídeo.

**Escritor.** `TextoAgente` acepta `fuente` y `descripcion`. Con subtítulos automáticos,
`_contexto_automaticos()` antepone una cabecera (fuente, título, descripción) **solo a la
petición al modelo**: la nota, el PDF y el texto para el Agrupador no cambian. Nuevo
apartado 4 en `prompt.md`: usar la descripción solo para escribir bien los nombres
propios, no resumirla y no inventar grafías.

Pruebas (dos vídeos reales sin subtítulos oficiales, SQLi y bug bounty):
- Resumen con subtítulos automáticos (Escritor actual): ambos cumplen los criterios de
  evaluación; payloads, tablas, parámetros y vectores CVSS comprobados contra los
  subtítulos, sin datos inventados.
- Nombre propio: la plataforma «Secur0» (así en la descripción) sale en los subtítulos
  como «Securou». Sin aviso, el Escritor inventó «Securizu» y «Securitum» (2/3); con
  aviso y regla, 1/2; con aviso, descripción y regla (la variante elegida), 0 inventados
  en 7 resúmenes, aunque ninguno escribió «Secur0».
- Código real: elección de pista correcta con fichas inventadas (vídeo en inglés, solo
  traducciones); `_extraer_texto()` devuelve `subtitulos_automaticos` en los dos vídeos;
  el JSON del Cinéfilo valida contra `TextoAgente`; 4 resúmenes correctos.
- Sin probar: la comparación con la transcripción de pago (no hay clave de OpenAI).
- La app necesita reiniciarse para cargar el cambio.

### Editor: aviso de subtítulos automáticos

`index.html` de la app, según el mockup aprobado (artboard 4c, con la tarjeta de
descarga al final). Nuevo estado `automaticos` en `_edPreview()`: «Viendo peli..» en
naranja, tarjetas `edAutoCard` (aviso de revisar nombres propios) y `edAutoInfoCard`
(por qué), y al final la tarjeta normal de descarga (`edDoneCard`). Las dos tarjetas
nuevas van antes de `edDoneCard` en el HTML para que la descarga quede la última.
`transcribeVideo()` elige `automaticos` cuando `fuente_texto` es
`subtitulos_automaticos`. Si además Obsidian falla, se muestra el aviso de Obsidian con el
de subtítulos y los dos pasos en naranja. El botón de la tarjeta de vídeo dice «✓
Subtítulos automáticos» y, como tras «hecho», escribir otra URL vuelve al estado inicial.

Probado en el navegador con la app arrancada y la respuesta del Cinéfilo simulada (sin
procesar vídeos ni escribir en la BBDD): automáticos → aviso, explicación y descarga en
ese orden; automáticos con Obsidian fallido → los dos avisos, pasos `⚠ ✓ ✓ ✓ ⚠`;
subtítulos oficiales → «hecho» como siempre; escribir otra URL → estado inicial. Sin
errores en la consola ni en el servidor.

### La app no tenía los cambios de los agentes: copias sincronizadas

La app carga los agentes de su propia copia
(`Proyecto-.../Agentes-CyberKB/Editor/`, ver `main.py`), no de la carpeta hermana
`Agentes-CyberKB/Editor/` donde se hicieron los cambios del 2026-10-17 al 2026-10-31.
Se detectó porque la primera prueba real dio el error antiguo de «sin subtítulos». Las
dos copias deben ser idénticas.

Antes de copiar se comprobaron con `diff` los 16 ficheros distintos: todo lo que solo
estaba en la copia de la app era la versión antigua de lo cambiado (modelos anteriores,
`_url_subtitulos` antiguo, casos 08 y 13 pendientes, tarea de limpieza ya cerrada). Se
guardó un respaldo de esos ficheros fuera del repositorio y se copiaron de la carpeta
hermana a la de la app. `diff -rq` posterior: copias idénticas. Sin git.

### Registro de consumo por agente

Cinéfilo, Escritor y Agrupador añaden una línea JSON por cada llamada a Claude a
`Editor/consumo_tokens.jsonl` (o a `CONSUMO_LOG`): agente, operación, modelo, motivo de
parada y tokens de entrada, salida y caché. El Agrupador registra también los intentos
rechazados, que también se pagan. Si el fichero no se puede escribir, la petición sigue.

### Prueba completa con un vídeo real

Vídeo `zP1ZVODCqvw` (bug bounty, sin subtítulos oficiales) desde el Editor, con copia
previa de la BBDD (`data/cyberkb.db.pre-prueba-completa-20261031-120431`). La cadena
completa funcionó: Cinéfilo con subtítulos automáticos → Escritor → Agrupador → BBDD →
Obsidian, y el Editor mostró el aviso de subtítulos automáticos. Nota 17, BBDD íntegra,
nota nueva en el vault.

- El Escritor tituló la nota con «Secur0», el nombre correcto, tomado de la descripción.
- El Agrupador creó la herramienta y la entidad «Securou»: recibe los subtítulos
  originales y no la descripción. Anotado en `MEJORAS_A_FUTURO.md`.
- Vocabulario: 3 entidades reutilizadas y 11 nuevas, todas conceptos que no estaban.
- Consumo real (precios de lista): Cinéfilo 2 llamadas, Haiku 5.5, ~$0,001; Escritor,
  Sonnet 5, 11.879 + 1.717 tokens, ~$0,041; Agrupador, Opus 5.5, 17.192 + 1.838 tokens,
  ~$0,106 (71 % del total); transcripción $0. Total ~$0,15 por vídeo de 15 minutos.

### Evaluación del Escritor: `ejecutar.py`

`Escritor/evals/ejecutar.py` pasa los casos por `_resumir()` (sin PDF, Agrupador ni
BBDD), aplica las comprobaciones automáticas de `esperado.yaml`, guarda cada resumen en
`resultados/<fecha>/caso_XX.md` para revisar los criterios de juez y escribe
`informe.json`. Su consumo va a un registro propio dentro de la carpeta de resultados.
Funciona desde las dos copias de los agentes. `esperado.yaml` admite ya tablas, como el
prompt desde el 2026-10-20.

Primera ejecución (13 llamadas, 77.320 + 16.886 tokens, ~$0,32): 6/13 automático; juez
revisado a mano con 03, 07 y 09 bien y 12 dudoso.

### Escritor: correcciones del prompt guiadas por la evaluación

Tres rondas sobre `Escritor/prompt.md`, comprobadas cada una con `ejecutar.py`:

- **Defensa contra instrucciones en el documento**, como la del Agrupador y el Cinéfilo:
  el documento es material a resumir; la cabecera `FUENTE:` la añade CyberKB.
- **Epígrafes**: de tres a cinco «en total, contando el cierre»; si hay más asuntos se
  fusionan. Si el original no propone medidas, se dice dentro del último epígrafe, sin
  abrir uno nuevo.
- **Mención de paso**: una sola mención concreta basta para `true`; `false` solo si el
  documento no toca la seguridad en ninguna frase. El primer apartado aclara que
  descartar lo ajeno no es descartar el documento.
- **Documentos cortos** (menos de 1.500 palabras): tres epígrafes como máximo y no pasar
  de la mitad del original. `esperado.yaml`: caso 12 con `max_palabras: 370`.

Resultado: 6/13 → 10/13 → **12/13** en la ejecución completa final, sin regresiones (los
casos ajenos 04 y 05 siguen en `false`). Juez revisado a mano: 03, 07, 08 y 09 bien.
Coste de las tres rondas: ~$0,8. Pendientes (caso 12 y el umbral de 500 caracteres que
rechazaría la mención de paso en la app) en `MEJORAS_A_FUTURO.md`.

### «Securou» → «Secur0»: el Agrupador recibe la descripción del vídeo

En la prueba real, el Escritor tituló la nota 17 con «Secur0» (de la descripción), pero
el Agrupador creó la herramienta y la entidad «Securou»: extrae de `texto_original`, los
subtítulos, sin la descripción.

- `escritor.py`: `_procesar()` recibe `fuente` y `descripcion` y los añade al payload del
  Agrupador; la descripción solo con `subtitulos_automaticos`.
- `agrupador.py`: `ResumenEscritor` acepta `fuente` y `descripcion`; con subtítulos
  automáticos, la descripción se antepone al texto que va al modelo.
- `Agrupador/prompt.md`: regla 7 de «Normalización»: la descripción solo para la grafía
  de los nombres propios; nada que aparezca solo en ella se extrae. El ejemplo de la
  regla es inventado, para no dar la respuesta de la prueba.
- BBDD: herramienta 71 y entidad 173 renombradas a «Secur0» con la sesión de la app y la
  propagación de Obsi activa. Copia previa
  `data/cyberkb.db.pre-renombrar-securou-20261031-122355`. El vault se actualizó solo:
  `Herramientas/Secur0.md` sustituye a `Securou.md` y la nota 17 enlaza `[[Secur0]]`;
  ningún `[[Securou]]` restante. `integrity_check` ok.

Pruebas: contrato Escritor → Agrupador validado sin llamadas al modelo (con subtítulos
oficiales no viaja la descripción). Antes del renombrado el Agrupador seguía
escribiendo «Securou» porque el vocabulario de la BBDD ya lo contenía. Después, «Secur0»
con el vocabulario activo y también desactivado, es decir, la regla funciona por sí
sola. Ningún nombre que aparezca solo en la descripción llegó a la extracción.

### Evaluación del Agrupador y comparación de modelos

`Agrupador/evals/`: 14 casos (`esperado.yaml`) que reutilizan 10 textos de la evaluación
del Escritor, los 2 vídeos reales con subtítulos automáticos y 2 comandos sueltos como
los de «Analizar». `ejecutar.py` usa `_clasificar()` con el vocabulario real (solo
lectura, sin entregar nada), y admite `--modelo`, `--effort`, `--rondas`,
`--sin-vocabulario` y `--continuar` (reanuda una ejecución interrumpida sin repetir
llamadas). Funciona desde las dos copias de los agentes. Detalle en su README.

Comparación, con dos rondas: Opus 5.5 28/28 a $0,091 por llamada; Sonnet 5.5 `medium`
28/28 a $0,040, pero con un 17 % menos de entidades, un 43 % menos de técnicas ATT&CK y
sin el payload del vídeo SQLi; Sonnet 5.5 `high` (5 casos) recupera casi todo el detalle
a $0,054, pero no extrae ningún comando dictado en los vídeos. **Se mantiene Opus 5.5.**
La comprobación de nmap se corrigió para aceptar `both`, porque el sistema `linux` era
una expectativa demasiado estricta. Coste de las pruebas: ~$3,8.

Vocabulario medido con `count_tokens`: 2.261 tokens por llamada (244 nombres), $0,009
con Opus 5.5, el 10 % de la llamada; el prompt fijo, 6.448 tokens (28 %).

### Agrupador: prompt más corto y sin repeticiones (A y B de la revisión)

- **A.** `_prompt_sistema()` ya no envía al modelo la nota para quien edita
  `prompt.md` (todo lo que hay antes de la primera línea `---`), que sigue en el
  fichero. La introducción se corrigió: el Agrupador recibe el texto original o un texto
  corto de «Analizar», no un resumen, y se enumeran las etiquetas que añade CyberKB, que
  no son material del documento.
- **B.** `_vocabulario()` no repite los nombres de la lista canónica del apartado 3
  (`_nombres_canonicos()`, 360 nombres): el vocabulario de la BBDD pasa de 244 a 158
  nombres.

Medido con `count_tokens`: el system pasa de 8.709 a 7.950 tokens (**−759 por
llamada**, ~$0,003 con Opus 5.5). Evaluación del Agrupador, una ronda: 14/14, con el
mismo detalle que antes (15,1 entidades por documento, los 5 comandos del vídeo SQLi con
el payload). Entrada media por llamada: 12.761 → 12.002 tokens.

### Escritor y Cinéfilo: tampoco envían la nota para personas

Mismo arreglo que la A del Agrupador. `escritor.py` (`_prompt_sistema()`) y
`cinefilo.py` (nueva `_prompt_sistema()`, usada en `_clasificar()`) envían el
`prompt.md` desde la primera línea `---`; la nota de cabecera sigue en el fichero y
explica que no se envía.

Probado sin llamadas reales, desde la copia que ejecuta la app y con un cliente falso de
Anthropic que solo captura la petición. En los tres agentes, el system empieza en «Eres
el…», no contiene la nota y conserva íntegro el resto del prompt (~80 tokens menos por
llamada en cada uno). El Cinéfilo sigue enviando `effort: low` y razonamiento adaptativo
a Haiku 5.5, el Agrupador no repite nombres canónicos en el vocabulario y el registro de
consumo escribe una línea por agente.

### Agrupador: dos contradicciones del prompt

Encontradas al revisar la lista canónica (la reducción de la lista se descartó, ver
`MEJORAS_A_FUTURO.md`):

- **ENS** y **Esquema Nacional de Seguridad** estaban los dos en la lista, aunque son lo
  mismo: el modelo podía crear dos entidades. Queda `ENS (no «Esquema Nacional de
  Seguridad»)`, la sigla que usa también el Escritor.
- La regla 2 de «Normalización» ponía `XSS` como ejemplo, pero la lista y la BBDD usan
  **Cross-Site Scripting**. Ahora dice: la forma de la lista si está; si no, la más
  reconocida.
- `_nombres_canonicos()` reconoce también el nombre sin aclaración entre paréntesis
  («ENS», «Kyber»), para que el vocabulario de la BBDD no lo repita.

Comprobado sin llamadas reales, con un cliente falso: el system contiene las dos
correcciones, conserva Cross-Site Scripting y el parser reconoce «ens» y «kyber».

### Agrupador: vocabulario preseleccionado por Haiku 5.5, sin perder sinónimos

Antes de la llamada principal, `_preseleccionar()` pide a `claude-haiku-5-5` (prompt
propio en `prompt_preseleccion.md`, bloque `preseleccion_vocabulario` de `config.json`)
los nombres de la BBDD que menciona el documento en cualquier idioma o grafía, y solo
esos van al bloque `<vocabulario_existente>`.

Formas estudiadas antes de elegir:
- Filtro por palabras compartidas (cinco primeras letras, sin tildes) más los 40 nombres
  más usados, simulado sin llamadas: perdía 2 de los 5 sinónimos de la prueba A/B.
  Descartado.
- Formato compacto (sin el tipo de cada entidad): 328 tokens menos sin perder nombres,
  pero con la preselección deja de aportar. No aplicado.
- Preselección con Haiku 5.5 (8 llamadas, $0,004): ningún sinónimo perdido; 5–12
  nombres de 158; $0,0003–0,0008 y 2–5 s por documento. **Elegida.**

Seguridad del cambio: solo se aceptan nombres que están en la lista, y cualquier fallo
(error, rechazo, respuesta cortada, JSON inválido) envía la lista entera, igual que
antes. Por debajo de `minimo_nombres` (60) no se preselecciona.

Pruebas: sin llamadas reales, con un cliente falso, desde la copia que ejecuta la app (6
escenarios): elige 3 nombres y descarta el inventado; error de red, rechazo y JSON roto
devuelven los 158; con pocos nombres o desactivada no se llama a Haiku; el registro
anota la preselección. Real mínima ($0,17), con los dos textos de sinónimos: 16 y 17
nombres reutilizados, ninguna variante conocida («Dictionary Attack», «Parameterized
queries», «Consultas parametrizadas»…); entrada de Opus ~8.400 tokens frente a ~9.400
con la lista entera. Ahorro neto ~$0,0035 por documento hoy, mayor cuanto más crezca la
BBDD.

### Cinéfilo: reintento con Haiku 4.5 si Haiku 5.5 rechaza

Haiku 5.5 tiene un filtro de ciberseguridad y no admite respaldo en el servidor: si
rechazaba una charla legítima de red team o de exploits, el usuario veía siempre el error
genérico. Ahora `_clasificar()` repite una vez con `clasificador.modelo_si_rechaza`
(`claude-haiku-4-5` en `config.json`; `null` lo desactiva). La petición se construye en
`_llamar_clasificador()` para los dos intentos: Haiku 4.5 sin `effort` ni razonamiento,
y sin el respaldo del servidor, que solo vale para el modelo principal. El reintento
queda en el registro de consumo como `clasificar-<modo>-reintento`.

Probado sin llamadas reales, desde la copia que ejecuta la app, con un cliente falso que
responde según el modelo: Haiku 5.5 responde → 1 llamada; Haiku 5.5 rechaza y Haiku 4.5
responde → veredicto correcto con 2 llamadas; rechazan los dos → error genérico;
reintento desactivado → error sin segunda llamada; fallo de red en el reintento → error
genérico. El registro marcó los 2 reintentos.

### Agrupador: los CVE y los IDs ATT&CK escritos en el texto no se pierden

Punto 9 del plan de gasto. Es la red de seguridad para cuando haya saldo y se pruebe
bajar el `effort` (punto 7) o recortar lo que recibe el modelo (punto 10).

- **`_completar_literales()`.** Después de `_validar()`, busca en el texto los CVE con
  formato exacto y los IDs ATT&CK que están en el catálogo.
  - Si el modelo no los extrajo, los añade. Las técnicas llevan el nombre y la táctica
    del catálogo y una frase de contexto.
  - Respeta los topes de `max_cves` y `max_mitre`.
  - Sin catálogo (fuera de la app) no completa técnicas.
- **Resultado del Agrupador.** Lleva `completados_regex` con lo que se añadió, para medir
  cuánto se le escapa al modelo. La BBDD no recibe esa clave.
- **Evaluación.** Sigue midiendo la salida del modelo tal cual. Anota en cada
  `caso_*.json` lo que faltó (`faltaban_literales`) y el total en el informe.

Medido gratis sobre las salidas guardadas del 2026-10-31 (Opus 5.5 ×2 y Sonnet 5.5, 70
salidas): **ningún literal perdido**. Con `effort medium` el modelo no se deja ninguno; la
comprobación cuenta cuando se baje el `effort`.

Probado sin llamadas reales (12 escenarios):
- añade el CVE que falta y lo pasa a mayúsculas, sin duplicar el que ya está;
- añade los IDs citados con su nombre oficial y la frase de contexto;
- descarta un ID que no es de ATT&CK o que va pegado a letras («T1000X»);
- respeta el tope;
- sin catálogo no completa técnicas, y con el texto vacío no añade nada;
- `_procesar()` envía lo completado a la BBDD y lo informa en el resultado.

Las pruebas anteriores del Agrupador siguen pasando. La app arranca sin errores.

### Evaluaciones: coste estimado y confirmación antes de lanzar

Punto 2 del plan de gasto. El 2026-10-31 el saldo se agotó a mitad de una evaluación de
42 llamadas.

- **`lotes.estimar()`.** Estima el coste de las peticiones antes de enviarlas.
  - Entrada: el endpoint de recuento de tokens, que es gratis; si falla (por ejemplo, sin
    saldo), unos 3,5 caracteres por token.
  - Salida: la media de esa operación en el libro de gasto; sin historial, un cuarto de
    `max_tokens`.
  - Se calcula sin caché, que es el caso caro, y con el descuento si va en lote.
- **`lotes.confirmar()`.** Decide si se lanza:
  - si no cabe en lo que queda del presupuesto del día o del mes, no se lanza;
  - desde `confirmar_evals_desde_usd` (0,50 $, en `presupuesto.json`) pregunta;
  - por debajo, se lanza sin preguntar.
- **Las dos `evals/ejecutar.py`** lo usan en lote y en directo, salvo al retomar un lote
  ya enviado. `--si` lanza sin preguntar; sin terminal y sin `--si`, no lanza.
- **Referencia con los datos de ese día**, estimada por caracteres:
  - Escritor, 13 casos: ~0,27 $ en directo (fue ~0,32 $ real) y ~0,14 $ en lote;
  - Agrupador, 14 casos: ~0,88 $ en directo (fue ~1,2 $ real; la estimación no incluye
    el vocabulario), ~0,44 $ en lote y ~1,3 $ con 3 rondas en lote.

Probado sin llamadas reales:
- **8 escenarios de la estimación:** sin historial, con historial, la mitad en lote y el
  recuento caído; la confirmación cuando no cabe, cuando es barato y cuando es caro con
  «s» o sin respuesta.
- **Pruebas de lotes:** siguen pasando, y se estima una vez por petición antes de enviar.

### Notas repetidas fusionadas

Las repeticiones de antes de «Ya procesado» se fusionaron en la nota más reciente, que
es la que devuelve el aviso:
- la 15 recoge la 10 y la 13 («Running an SQL Injection Attack - Computerphile»);
- la 11 recoge la 8 (`OSINT_Superficie.docx`).

Copias previas: `data/cyberkb.db.pre-fusion-notas-20261031-213013` y el vault en el
scratchpad de la sesión.

Qué se hizo con cada cosa:
- **Entidades y herramientas.** Las que solo estaban en la nota antigua pasan a la que
  queda. Si ya estaban en las dos, se resta 1 a `frequency` o `mention_count`, porque
  el mismo documento se había contado dos veces.
- **Comandos y técnicas MITRE.** Pasan a la nota que queda salvo los repetidos (mismo
  texto o mismo ID), que se borran.
- **Etiquetas.** La nota que queda reúne las de todas.
- **Notas antiguas.** Se borran.
- **Resultado:**
  - la 15 recibe 60 entidades, 5 comandos y 13 etiquetas;
  - la 11 recibe 6 entidades, 6 herramientas, 11 comandos y 1 técnica;
  - se borraron 1 comando y 9 técnicas repetidas.
- **Obsidian.** El cambio se hizo con SQL directo, así que el vault se resincronizó
  después: `obsi._aplicar()` una vez por nota, por el fallo del punto 9 de la revisión.
  Las notas pasaron de 16 a 13 y los comandos de 42 a 41, y desaparecieron los ficheros
  huérfanos.

Comprobado: no queda ningún origen repetido, no hay filas huérfanas, la BBDD y el vault
tienen 13 notas y la app lista 13. Los pesos de `entity_relations` no se tocaron porque
no se pueden atribuir a una nota (ver `MEJORAS_A_FUTURO.md`).

### «Ya procesado»: no se paga dos veces el mismo vídeo o documento

Punto 6 del plan de gasto. Había un vídeo guardado tres veces y un documento dos: cada
vuelta pagaba la cadena entera (~0,15 $ por vídeo) y creaba una nota nueva, porque el
título de la nota lo escribe el modelo y cambia en cada vuelta. Antes se enseñó en el
mockup (artboard 5a).

- **`Editor/procesados.py` (nuevo).** Busca en la BBDD sin cambiar el esquema:
  - `nota_de_video()` busca el título de YouTube, que es el `source_file` con el que el
    Escritor guarda los vídeos;
  - `nota_de_documento()` busca el texto normalizado frente al `content` y, si no lo
    encuentra, el nombre de fichero. Lo segundo hace falta porque las notas antiguas
    guardan el resumen en `content`.
  - Con cualquier fallo devuelve None y se procesa como antes.
- **Cinéfilo.** Comprueba nada más leer los metadatos, que son gratis, antes de cualquier
  modelo. Si el vídeo ya está, devuelve `{"ya_procesado": {...}}`.
- **Escritor.** Hace lo mismo con los documentos subidos desde la app (`origen == "app"`).
- **«Procesar de nuevo» (`reprocesar`).** La cadena usa el título y el origen de la nota
  existente, así que el Agente-BBDD la actualiza en vez de crear otra. El Cinéfilo pasa
  la nota al Escritor en el campo `nota` de `TextoAgente`.
- **App.**
  - `layers/routers/analyze.py` (`/api/upload`) recibe `reprocesar` y busca la nota por
    su origen real.
  - `index.html` tiene el estado `ya`: primer paso en azul («Ya procesado»), las tarjetas
    del mockup, «Abrir la nota» (`loadNote`) y «Procesar de nuevo» (~0,15 $ en vídeo).
  - `cyberkb.spec` empaqueta `procesados.py`.

Probado:
- **Sin llamadas reales (15 escenarios, BBDD real en solo lectura):**
  - el vídeo repetido da la nota 15;
  - el texto repetido se reconoce sin importar espacios ni mayúsculas;
  - el documento antiguo se reconoce por nombre;
  - lo repetido no llama a ningún modelo;
  - al reprocesar se mantienen título y origen;
  - lo nuevo se procesa como antes;
  - con la BBDD caída no se bloquea nada.
- **Pruebas anteriores:** las 89 siguen pasando.
- **En el navegador, con la app:**
  - el vídeo `zP1ZVODCqvw` (ya guardado como nota 17) muestra la pantalla del mockup y
    «Abrir la nota» abre la nota 17;
  - un `.txt` con el texto de la nota 17 muestra «Este documento ya está en la base de
    datos»;
  - el libro de gasto no registró ninguna llamada.

### Gasto de la API: caché del prompt fijo y evaluaciones por lotes

Puntos 4 y 1 del plan de gasto (`MEJORAS_A_FUTURO.md`, «Gasto de la API»). Ninguno de
los dos cambia lo que se pide al modelo.

**Caché del prompt fijo.**
- El Agrupador envía el `system` en dos bloques. El primero es el prompt fijo, de unos
  5.000 tokens, con `cache_control`. El segundo es el vocabulario de la BBDD, que cambia
  en cada documento y por eso va detrás, sin punto de caché.
- El Escritor marca su prompt, de unos 3.000 tokens.
- En Opus 5.5 leer de caché cuesta 0,05x y en Sonnet 5 0,1x. Cada acierto ahorra
  ~0,019 $ en el Agrupador y ~0,005 $ en el Escritor; cada escritura cuesta 1,25x (en el
  Agrupador, ~0,005 $ más). Acierta en llamadas a menos de 5 minutos: evaluaciones,
  reintentos, recortes, «Reindexar todo» y documentos seguidos. En uso suelto, unos
  céntimos más.
- Modelo, esquema, effort y thinking no cambian entre llamadas, que es lo que exige la
  caché.

**Evaluaciones por lotes (Batch API, −50 %).**
- `agrupador._peticion()` y `escritor._peticion_resumen()` / `_peticion_recorte()` /
  `_elegir()` construyen las peticiones sin enviarlas. `_clasificar()` y `_resumir()`
  las usan igual que antes.
- El módulo nuevo `Editor/lotes.py` envía el lote sin `betas` ni `fallbacks`, que el lote
  no admite, espera y recoge los resultados. Apunta el coste con el descuento
  (`presupuesto.registrar(..., lote=True)`, `descuento_lote` en `presupuesto.json`) y
  guarda el id del lote para retomarlo sin pagar otro.
- Las dos `evals/ejecutar.py` van en lote por defecto, y `--directo` mantiene el modo
  anterior. En el Escritor los recortes van en un segundo lote. En el Agrupador la
  preselección se hace una vez por caso y las rondas comparten la misma petición. El coste
  del informe sale ahora de `coste_usd`.
- Con el gasto del 2026-10-31 (8,65 $ en evaluaciones), en lote habría sido ~4,3 $.

Probado sin llamadas reales, con un cliente falso de la Batch API, desde la copia de la
app:
- **Caché (7 escenarios):** solo el prompt fijo lleva el punto de caché, es idéntico entre
  documentos, el vocabulario va aparte y sin vocabulario no se envía un bloque vacío.
- **Lote del Agrupador (10 escenarios):** un solo lote, sin respaldo; misma petición en
  todas las rondas; una preselección por caso; el rechazo y el error cuentan como fallo;
  el coste se registra a la mitad en el registro y en el libro; al retomar no se crea
  otro lote.
- **Lote del Escritor (6 escenarios):** dos lotes, el recorte solo cuando toca y se queda
  el más corto.

Las 73 pruebas anteriores siguen pasando. Comprobar que la caché acierta de verdad
(`cache_read_input_tokens > 0`) queda para cuando haya saldo. La app arranca sin errores.

### Control de gasto de la API: coste por llamada y presupuesto con corte

Punto 3 del plan de gasto (`MEJORAS_A_FUTURO.md`, «Gasto de la API»). El 2026-10-31 se
agotó el saldo a mitad de una evaluación, y los agentes solo devolvían el error
genérico.

Hay un módulo nuevo, común a los tres agentes: `Editor/presupuesto.py`, con su
configuración en `Editor/presupuesto.json`.
- **Coste de cada llamada.** Se calcula con la tabla de precios por modelo y se tienen
  en cuenta la lectura y escritura de caché y el recargo de Haiku 5.5 por encima de
  100.000 tokens. Va en `coste_usd`, en el registro de siempre del agente
  (`consumo_tokens.jsonl`).
- **Libro común `Editor/gasto_api.jsonl`.** Suma todo lo que se gasta, app y
  evaluaciones juntas, porque el saldo es uno solo. Las dos `evals/ejecutar.py` apuntan
  `GASTO_LOG` al libro de la app desde cualquiera de las dos copias. Al crearlo se cargaron
  las 210 llamadas registradas ese día (8,80 $; faltan unos 0,5–1 $ que no quedaron
  registrados).
- **Corte antes de cada llamada.** `presupuesto.comprobar()` corta con
  `limite_diario_usd` (10 $) o `limite_mensual_usd` (100 $), fijados con el gasto de ese
  día: ~9,5 $ en un día de muchas evaluaciones y ~0,15 $ por vídeo. Se cambian en el JSON
  o con `CYBERKB_PRESUPUESTO_DIARIO` y `CYBERKB_PRESUPUESTO_MENSUAL`, y
  `CYBERKB_IA_PAUSADA=1` corta todo. El Agrupador comprueba antes de la preselección y de
  cada reintento; el Escritor, antes de resumir y antes del recorte (si no hay
  presupuesto se queda el primer resumen); el Cinéfilo, antes de clasificar y del
  reintento con Haiku 4.5.
- **Errores de la cuenta.** `presupuesto.error_de_cuenta()` reconoce el saldo agotado
  (400 «credit balance is too low»), el límite propio de la cuenta (400 «usage limits») y
  el tope del nivel (429 `enforced_spend_limit_reached`). Los tres agentes responden 429
  con el motivo en lugar del 500 genérico. No se reintenta.
- **Ejecutable.** `cyberkb.spec` empaqueta `presupuesto.py` y `presupuesto.json`; sin
  ellos, el ejecutable no arrancaría.

Probado sin llamadas reales, desde la copia de la app y con un libro temporal (28
escenarios): los precios (Opus 5 frente a 5.5, caché, recargo de Haiku, modelo
desconocido), el doble registro, el corte diario y el mensual, la configuración por
variable de entorno, la pausa, un libro ilegible (deja pasar), el aviso al 85 % y los
tres errores de la cuenta frente a otros 400 y 429. En los tres agentes, sin saldo o sin
presupuesto se responde 429 con el motivo y no se hace ninguna llamada, y cualquier otro
error sigue dando el 500 genérico. Las pruebas anteriores (recorte, Cinéfilo, MITRE,
etiquetas) siguen pasando y no tocaron el libro real. La app arranca sin errores.

### Agrupador: etiquetas unificadas

Las etiquetas no tenían vocabulario y divergían: convivían `sql-injection` (6 notas),
`inyeccion-sql` (2) y `sqli` (1), y la nota 13 llevaba dos de ellas.
- `_vocabulario()` añade al bloque `<vocabulario_existente>` una línea `Etiquetas:` con
  las de `notes.tags`, las más usadas primero (`vocabulario.max_etiquetas`: 300). No
  pasan por la preselección. Son 92 y ocupan unos 350 tokens (~$0,0014 por documento).
- Apartado 6 del `prompt.md`: una etiqueta por concepto; si ya existe una, en cualquier
  idioma o abreviatura, se usa esa; nunca dos sinónimos en la misma nota.
- `_etiqueta()` deja cada etiqueta en minúscula, sin tildes y con guiones («Gestión de
  parches» → `gestion-de-parches`), y `_validar()` quita las repetidas.

BBDD: copia previa en `data/cyberkb.db.pre-unificar-etiquetas-20261031-203600`. 6
sinónimos unificados en 7 notas: `inyeccion-sql` y `sqli` pasan a `sql-injection`;
`blind-sqli` a `blind-sql-injection`; `consultas-parametrizadas` y `parametrizacion` a
`prepared-statements`; `union-select` a `union-based`. Para elegir la forma se usó la más
usada o la que coincide con la entidad del grafo. Quedan 86 etiquetas distintas.

La primera pasada también quitó las etiquetas iguales a la categoría (`osint` en las
notas 8, 9 y 11 y `web-hacking` en la 1). No estaba acordado, así que se restauraron y se
quitó esa regla del prompt.

Al revisar el vault apareció un fallo de Obsi: en un commit de varias notas solo
propaga la última (ver `MEJORAS_A_FUTURO.md`, punto 9 de la revisión de comportamiento).
Las 9 notas cambiadas se resincronizaron con `obsi._sync_nota()`, y ya no queda ninguna
etiqueta antigua en `vault/Notas`.

Probado sin llamadas reales (15 escenarios, contra la BBDD real en solo lectura):
- `_etiqueta()` con tildes, espacios, barras, `c++` y `tls-1.3`.
- Las repetidas se quitan y se mantiene el tope de 10.
- El bloque lleva la línea `Etiquetas:` con 92 etiquetas válidas.
- Con la BBDD caída, el bloque queda vacío, como antes.

La app arranca sin errores.

### Cinéfilo: ya no descarta vídeos con una clasificación dudosa

Tres fallos que podían hacer perder vídeos válidos, encontrados en la revisión de
comportamiento del 2026-10-31:
- **Certeza en el modo texto.** Un «no» con la transcripción descartaba el vídeo aunque
  la certeza fuera 0,5. Ahora, como en los metadatos, solo descarta con
  `certeza_minima_para_descartar` (0,8) o más. Un «no» dudoso sigue al Escritor, que
  vuelve a juzgar el texto. Si el Escritor responde 422, `_enviar_a_escritor()` devuelve
  el mensaje de «no es ciberseguridad» en vez de un aviso de entrega fallida.
- **Texto entero.** Se clasificaban 12.000 caracteres (tres trozos), alrededor del 20 %
  de un vídeo de una hora. Ahora se envía el texto completo hasta
  `limites.caracteres_clasificacion` (200.000, unas cuatro horas; ~$0,005 con Haiku 5.5
  en el peor caso). Por encima, `_muestra()` recorta igual que antes.
- **Fuente.** Con subtítulos automáticos el texto lleva delante `FUENTE: subtítulos
  automáticos de YouTube`. El apartado 1 del `prompt.md` explica que la falta de
  puntuación es normal en esa fuente y no es una transcripción rota.

Probado sin llamadas reales, con un cliente falso de Anthropic y un Escritor falso,
desde la copia de la app (9 escenarios):
- Con un «no» de 0,9 se descarta sin llamar al Escritor; con uno de 0,5 se entrega.
- Si el vídeo era dudoso y el Escritor da 422, sale el mensaje de tema.
- Un «sí» con 422, o un dudoso con 500, dan «sin entregar», como antes.
- La cabecera aparece solo con subtítulos automáticos.
- Un texto de 60.000 caracteres va entero; uno de 300.000 se recorta a ~200.000.

La app arranca sin errores.

### Agrupador: nombres y tácticas MITRE del catálogo oficial

12 de las 29 filas de `mitre_techniques` guardaban el nombre que daba el modelo, y el
mismo ID salía de dos formas («Phishing: Spearphishing Attachment» y «Spearphishing
Attachment»). Ahora `_validar()` usa `mitre_reference.json`, el catálogo ATT&CK v19.2
(697 técnicas) que ya usaba la app en `_persist_mitre`:
- Un ID que no está en el catálogo se descarta, como un CVE mal formado.
- El nombre es el oficial. En las subtécnicas es solo el nombre corto: «Email
  Addresses», no «Gather Victim Identity Information: Email Addresses». Es el criterio
  de ATT&CK y el que ya usaba la app.
- Si la táctica del modelo es una de las de la técnica, se respeta. Si no, se toma la
  primera del catálogo.

De paso, la lista de tácticas del Agrupador (`config.json` y apartado 3 del prompt)
estaba en la versión anterior a la v19, con «Defense Evasion». La pestaña MITRE
(`TACTIC_ORDER` de `index.html`) ya no tiene esa táctica, así que esas técnicas no
encajaban en ninguna columna. Ahora hay 15 tácticas, con `Stealth` y `Defense
Impairment`, y una «Defense Evasion» que llegue del modelo pasa a `Stealth`. Fuera de la
app (copia hermana) no hay catálogo y se guarda lo del modelo, como antes.

BBDD: copia previa en `data/cyberkb.db.pre-nombres-mitre-20261031-200335`. Las 12 filas
se corrigieron desde la sesión de la app, con la propagación de Obsi activa, y los
ficheros de `vault/Tecnicas-MITRE` se reescribieron solos. Ahora las 29 filas coinciden
con el catálogo y ningún ID tiene dos nombres.

Probado sin llamadas reales (6 escenarios): el nombre con prefijo pasa a oficial, un ID
inventado se descarta, «Defense Evasion» pasa a una táctica de la técnica, se respeta
una táctica válida del modelo, se corrige una táctica equivocada y, sin catálogo, se
guarda lo del modelo. La app arranca sin errores.

### Escritor: los documentos cortos ya no se estiran (caso 12)

Una política de 734 palabras se resumía en ~500 (límite: la mitad, 370). El modelo no
cuenta palabras y se pasa ~30 % de cualquier límite que se le dé, así que el prompt solo
no bastaba:

- `_resumir()` empieza la petición con `EXTENSIÓN DEL ORIGINAL: N palabras` y el
  `prompt.md` dice que el resumen no pasa de N/2 (por debajo de 400, el límite es N/2).
  Arregló 07, 09 y 13, pero el 12 seguía en 480–540.
- Probado y descartado: un tope fijo de 300 palabras para originales de menos de 800 (o
  de 1.500). El 12 quedaba en 451–507 y el 03 bajaba de 400.
- **Lo que lo arregla:** si el original es corto (N/2 < 400) y el resumen pasa de N/2,
  una segunda llamada pide al Escritor que recorte su propio resumen a ~70 % del límite,
  conservando obligaciones, plazos, cifras y tablas. Un solo intento; si se rechaza,
  falla, da JSON roto o no acorta, vale el primer resumen. Queda en el registro de
  consumo como `recortar` (~$0,026 cada vez, solo en documentos cortos que se pasan).
  Al principio saltaba en cualquier documento: en los de ~830 palabras dejaba
  resúmenes de ~320 (01, 09, 10 y 13 fallaron), por eso se limitó a los cortos.

Probado sin llamadas reales, con un cliente falso, desde la copia de la app (9
escenarios): recorta cuando se pasa; una sola llamada si no se pasa, si no es
ciberseguridad o si el documento no es corto; rechazo, JSON roto, error de red o recorte
más largo dejan el primer resumen. Evaluación real: **13/13** (14 llamadas, 1 recorte);
el caso 12 aprobó también 3 de 3 en la pasada anterior. Resumen del 12 revisado a mano:
343 palabras, fiel, con la tabla de plazos.

---

## 2026-11-02 — Botón «Cancelar» real en el Editor, «Subir doc» y «Analizar»

**Qué pidió el usuario:** un botón que cancele el proceso del Editor en cualquier
paso (no cuando ya ha terminado), con un aviso «El coste de las llamadas no se
recuperará después de esta acción. ¿Continuar?» y dos botones, **Sí** y **No**. «No»
solo cierra; «Sí» para todos los agentes de la cadena y **borra todo lo generado en
esa vuelta**. Mockup aprobado antes de construirlo (capturas en
`Editor/mockup_backups/cancelar/`). Decisiones: aparece en vídeo y documento del
Editor, en «⊕ Subir doc» (con el aviso dentro de la propia ventana) y en «✦ Analizar»;
los datos que ya existían y la vuelta modificó se **restauran** como estaban; mientras
para se ve «Cancelando…»; ventana y textos en rojo.

**Cómo funciona**
- `progreso.py`: al empezar cada vuelta toma una copia de seguridad (BBDD con la API
  de backup de SQLite, el vault entero y la lista de ficheros de `uploads/` y de las
  carpetas de salida de Cinéfilo, Escritor y Agrupador). `POST /api/cancel` marca la
  vuelta como cancelada; cada agente lo comprueba al empezar su paso (`set_paso`) y
  tras cada operación larga (descarga, llamada a Claude, entre reintentos del
  Agrupador, antes del commit de Agente-BBDD). Una llamada ya lanzada no se corta a
  mitad: su resultado se descarta. Al cerrar la vuelta, `terminar()` restaura la
  copia si se canceló.
- Los tres puntos de entrada (`/api/upload`, `/api/analyze`, `/api/cinefilo/transcribir`)
  responden **409 con `cancelado: true`** (distinto del 409 de «ya hay un proceso»). En
  `main.py`, `progreso.Cancelado` se convierte en esa misma respuesta para que el
  agente que llamó a otro por HTTP deje de seguir.
- Frontend (`index.html`): botón «✕ Cancelar» bajo la tira de pasos (solo en curso),
  ventana `#cancelModal` en rojo, botón junto a «✦ Analizar» y aviso integrado en
  «Subir doc». Al terminar vuelve al estado inicial con el aviso amarillo «Proceso
  cancelado. Se han borrado los datos que había generado.». Si el proceso acaba con la
  ventana abierta, se cierra sola. De paso, al empezar un proceso la barra de estado
  dice «Procesando…» (antes se quedaba el aviso de la vuelta anterior).
- Cambios en las dos copias de Cinéfilo, Escritor, Agrupador y Agente-BBDD.

**Probado (simulación sin API, servidor aislado con BBDD/vault/salidas temporales y
agentes falsos lentos):** 14/14 pruebas — cancelar en cada agente (Cinéfilo, Escritor,
Agrupador, Agente-BBDD antes de guardar y Obsi con la BBDD ya guardada) en documento,
vídeo y «Analizar»: siempre 409 `cancelado`, y la BBDD, el vault y las carpetas de
salida quedan **idénticos** (huella comparada). En el peor caso el contador de Nmap
pasó de 1 a 2 y volvió a 1, y el vault pasó de 4 a 6 notas y volvió a 4. Cancelar sin
proceso → 409 «No hay ningún proceso en curso». Tras cancelar, una vuelta normal
funciona y no quedan copias temporales. En el navegador, clicando como un usuario:
documento y vídeo del Editor, «Subir doc» y «Analizar» — «No» deja seguir el proceso,
«Sí» muestra «Cancelando…» y termina en el estado inicial sin notas nuevas. Fallo
encontrado y arreglado en la prueba: `with sqlite3.connect()` no cierra la conexión y
en Windows dejaba bloqueada la copia temporal.

**Límite conocido:** una llamada a Claude o una descarga ya en marcha se paga igual
(por eso el aviso).

**Rehecho el mismo día (opción C, decisión del usuario):** la primera versión deshacía
la vuelta restaurando una copia entera de la BBDD y del vault; con varias personas a la
vez (y con los usuarios y grupos de trabajo previstos) eso borraría también lo que otro
hubiera guardado mientras tanto. Ahora **solo se puede cancelar hasta que la vuelta
empieza a guardar**:
- Al llegar a Agente-BBDD la vuelta pasa a «sin retorno» (`progreso.PASO_SIN_RETORNO`,
  en el mismo bloqueo que marca el paso, para que no se cuele una cancelación justo
  ahí) y `/api/cancel` responde 409 con `guardando: true`.
- Hasta ese punto la vuelta no ha tocado ni la BBDD ni el vault, así que no hay nada que
  restaurar: ya no se copian. Al cancelar solo se borran los ficheros que creó esa vuelta
  (vídeo de Cinéfilo, resumen/PDF/JSON del Escritor, agrupación del Agrupador), que cada
  agente apunta con `progreso.registrar_fichero()`: se borran por nombre, no comparando
  carpetas, para no tocar ficheros de otra vuelta.
- Frontend: en cuanto el sondeo del progreso ve que ya no es cancelable, los tres
  botones pasan a **«Guardando…» en rojo oscuro y desactivados**, y si el aviso estaba
  abierto se cierra. «Subir doc» sondea el progreso mientras procesa. De paso: la barra
  de estado ya no se queda en «Procesando…» si la vuelta acaba en error.
- Quitado de Agente-BBDD el corte antes del commit (ya no hace falta).

**Probado (simulación sin API):** 10/10 — cancelar en Cinéfilo, Escritor y Agrupador
(documento, vídeo y Analizar) deja todo igual; en Agente-BBDD `/api/cancel` responde 409
«guardando» y la vuelta termina y guarda; **lo que guarda otra persona mientras dura la
vuelta ya no se borra al cancelar**; cancelar sin proceso → 409. En el navegador: Editor,
Analizar y Subir doc pasan a «Guardando…» al llegar a Agente-BBDD (capturas 6–9 en
`Editor/mockup_backups/cancelar/`). Sin errores en el servidor; BBDD real intacta.

---

## 2026-11-02 — Mensaje final de rechazo del modelo en documento y vídeo

**Problema:** cuando el modelo rechazaba el contenido en el Agrupador tras los
reintentos (503), solo «Analizar» lo decía. En **documento** el Escritor se tragaba el
503 y salía el genérico «procesado pero no guardado»; en **vídeo** era peor: salía
«Vídeo procesado, pero Obsidian no sincronizó» (aviso naranja), que era falso.

**Hecho:**
- Escritor (`_enviar_a_agrupador`): distingue el 503 del Agrupador y devuelve su
  mensaje; la respuesta lleva `agrupador_rechazo`. El resumen y el PDF se siguen
  generando (no se pierde ese trabajo).
- Cinéfilo: propaga `agrupador_entregado` y `agrupador_rechazo` del Escritor.
- `index.html`: en el Editor (vídeo y documento) sale la tarjeta roja con el paso del
  Agrupador en rojo, título «El modelo rechazó el contenido (agente Agrupador)», el
  mensaje del modelo y «↺ Reintentar»; la tarjeta «Por qué el fallo se ve aquí» explica
  que el resumen sí se generó pero no se guardó (antes el texto era fijo). En «Subir
  doc» el resultado sale en rojo («No guardado — …») con el popup de error. De paso, en
  vídeo cualquier fallo del Agrupador ya no se disfraza de aviso de Obsidian.

**Probado (simulación sin API, Agrupador rechazando siempre):** 9/9 — documento y
vídeo devuelven `agrupador_rechazo`, no se guarda nota y el PDF sigue descargable. En el
navegador: Editor con vídeo, Editor con documento y Subir doc (capturas en
`Editor/mockup_backups/rechazo/`). Sin errores en consola.

---

## 2026-11-02 — «Subir doc» trata los mismos casos que el Editor

**Problema:** al comparar los avisos de «Subir doc» con los del Editor (documento)
faltaban tres casos:
- **Documento ya procesado:** el Editor dice que ya está en la BBDD y ofrece «Abrir
  nota» / «Procesar de nuevo»; «Subir doc» mostraba el genérico «Procesado pero no
  guardado», como si hubiera fallado.
- **Obsidian no sincronizó:** el Editor da aviso naranja con «Reintentar»; «Subir doc»
  lo daba por bueno en verde.
- **Error sin mensaje** (red caída, página de error): «Subir doc» enseñaba el texto
  en crudo («Failed to fetch» o el HTML); el Editor da un mensaje genérico.

**Hecho (`index.html`, `uploadFile`):** tarjeta azul «Este documento ya está en la base
de datos» con fecha, título y nota, y botones «Abrir nota» (cierra la ventana y la abre)
y «Procesar de nuevo» (manda `reprocesar` y actualiza la misma nota); línea naranja
«⚠ Obsidian no sincronizó» con «↺ Reintentar Obsidian» (solo Obsi, pasa a «✓
Sincronizado con Obsidian»), con la barra de estado en aviso; y mensaje genérico
cuando el error no trae `detail`. Los casos que ya coincidían (rechazo del modelo,
cancelado, proceso ocupado, errores del Escritor como el mínimo de caracteres) se
quedan igual.

**Probado (simulación sin API, Obsi sin responder):** primera subida → aviso de
Obsidian; «Reintentar Obsidian» → sincronizado; misma subida → «ya está en la base de
datos»; «Procesar de nuevo» → actualiza la nota 1 (sigue habiendo 1 nota); red caída →
mensaje genérico; documento corto → mensaje del Escritor. Capturas 4–6 en
`Editor/mockup_backups/rechazo/`.

---

## 2026-11-02 — Optimización del código de Adrián (Editor y BBDD)

Con el agente Perfilador y las reglas de la investigación de optimización (techo de
Amdahl, medir antes y después en la misma tanda, misma salida). Solo partes de Adrián;
lo de otros quedó documentado en MEJORAS. Informe completo:
`Agentes-CyberKB/Rendimiento/Perfilador/informes/2026-11-02_perfil.md`.

**Hecho:**
- **«Ya procesado»** (`procesados.py`): leía y normalizaba el texto de todas las notas
  en cada subida (~0,5 ms por nota). Ahora la huella usa `str.split()` (igual que la
  regex, comprobado con todos los espacios Unicode y 200.000 cadenas; ~5x más rápida) y
  se guarda en memoria por nota, recalculándose solo si cambió (`updated_at` + longitud).
  Con 2.013 notas: **1.062 → 77 ms**; hoy: 2,1 → 0,6 ms.
- **Cinéfilo:** `yt_dlp` y `openai` se importan dentro de las funciones que los usan.
  Arranque de la app: **2.872 → 2.375 ms** (−17 %).
- **Índices** (`models.py`, creados también en bases existentes por `database.init_db`):
  `notes.source_file`, `note_id` de comandos, CVE, MITRE y `tool_notes`, `tool_notes.tool_id`,
  `entity_note_map.note_id` y `entity_relations.entity_b_id`. Guardado de Agente-BBDD con
  una base crecida: **141 → 105 ms**; con la base actual, sin diferencia medible. Copia
  de la base real antes de crearlos: `data/cyberkb.db.pre-indices-20261102-020945`.

**No se tocó (medido, no compensa):** `reportlab` perezoso (2 %), `anthropic` perezoso
en los agentes (0 ms: lo carga antes `claude_service`), `flush` por fila de Agente-BBDD
(<0,3 % de la vuelta) y el `ilike` de herramientas/entidades (cambiaría qué se fusiona).

**Probado:** volcado de todas las tablas idéntico antes/después en las dos bases; 7/7
pruebas de la caché de huellas (detecta, se invalida al cambiar o borrar una nota,
respeta la más reciente, cae al nombre de fichero); Cinéfilo con dobles de `yt_dlp` y
`openai` (no se cargan al arrancar y funcionan al usarlos); cadena completa en servidor
de simulación 7/7 (documento, «ya procesado», «procesar de nuevo», vídeo, export, grafo,
índices). Base real: 13 notas, 8 índices, `integrity_check` ok.

---

## 2026-11-02 — S5: límites en las subidas de documentos

**Problema (revisión de seguridad S5):** `/api/upload` y `/api/escritor/resumen`
copiaban el fichero entero sin tope; un `.docx` u `.odt` (son ZIP) podía descomprimirse
en gigas al leerlo (zip bomb) y un PDF de miles de páginas podía colgar el parser.

**Hecho:**
- `document_parser.py`: `guardar_subida()` copia por trozos y corta en cuanto pasa de
  **25 MB**, borrando lo copiado; `parse_file()` comprueba antes de leer un `.docx` que
  `word/document.xml` no pase de **50 MB descomprimido** (las imágenes no cuentan, no se
  leen) y en un `.odt` que `content.xml` no pase de 50 MB ni el paquete de **200 MB**;
  un PDF de más de **1.000 páginas** se rechaza. Los tamaños declarados del ZIP bastan:
  `zipfile` no entrega más bytes de los declarados. Excepción `DocumentoNoValido`.
- Los dos endpoints responden **413** con un mensaje para el usuario. En el Editor la
  tarjeta dice «Documento no admitido» y «Se rechaza antes de procesarlo: no se ha
  gastado nada» (antes habría dicho «Fallo en el resumen (agente Escritor)»).
- Quitado `shutil` de `analyze.py` y `escritor.py`, que ya no se usaba.

**Queda para Nacho:** el límite de tamaño de toda petición en un middleware de
`main.py` (FastAPI guarda el cuerpo entero antes de llegar al endpoint). Apuntado en
MEJORAS como «Resto de S5».

**Probado (sin API, agentes falsos, BBDD temporal):** 13/13 — txt de 25 MB + 1 byte,
docx de 50 KB que se descomprime en 50 MB+, odt de 200 MB+ y PDF de 1.001 páginas → 413
en los dos endpoints; docx normal, docx con una imagen de 60 MB y PDF de 60 páginas →
pasan; sin restos en disco tras el 413; el proceso queda libre; un docx roto sigue con
su error de siempre. En la app real, 26 MB → tarjeta «Documento no admitido» (captura en
`Editor/mockup_backups/s5/`).

---

## Resuelto antes (movido desde `MEJORAS_A_FUTURO.md` el 2026-10-15)

### Modo Forense — UNIFICADO (2026-09-29)

**2026-09-28.** `/api/forensic/analyze` es la única llamada que queda a
`ai.extract_entities()` (el mecanismo viejo, con un modelo desactualizado y sin
structured output real) — todo lo demás (`/api/upload`, `/api/analyze`,
`/api/notes/{id}/extract`, `/api/graph/reindex-all`) ya pasa por Agrupador.

No se tocó a propósito: Agente-BBDD reconocería la nota forense por su
`título`+`source_file` (`"forensic:<hash>"`) y la actualizaría con la
categoría/tags que Agrupador adivine por su cuenta, pisando la categorización
especializada que ya hace `ai.generate_forensic_note()` a partir de
VT/MalwareBazaar/Any.run (más precisa para malware que la clasificación
genérica de Agrupador).

**Opciones sobre la mesa** (preguntadas una vez, sin respuesta del usuario):
1. Dejarlo como está — dos mecanismos de extracción de entidades conviven.
2. Unificar aceptando el riesgo de que se pise la categorización especializada.
3. Blindarlo: nota temporal separada para la extracción, luego reenlazar las
   entidades a la nota forense real (más trabajo, sin riesgo).

**Prueba real (2026-09-29), sin aplicar — se queda apartada.** Se recreó una
nota forense realista a mano (misma forma exacta que produce
`/api/forensic/analyze`: categoría `forense`, subcategoría `malware-analysis`,
un CVE real y 2 técnicas MITRE, sobre un caso de LockBit 3.0/Citrix Bleed) y se
ejecutó `/api/notes/{id}/extract` sobre ella (el mismo mecanismo que se usaría
si Forense se unificara). El riesgo resultó **mucho menor de lo esperado**,
gracias al arreglo del punto "Riesgo 5" (más abajo, ya aplicado):

- Categoría/subcategoría/tags: **se conservaron** — ya no se pisan.
- El CVE existente se **enriqueció** (título, severidad, productos afectados)
  sin duplicarse.
- Las técnicas MITRE: sin cambios, sin duplicar.
- Único efecto secundario real: Agrupador añadió `VirusTotal` como fila en
  `tools`, porque el texto lo menciona como fuente de detección — ruido, no
  daño (ver #10 más arriba: cerrado sin cambios el 2026-10-15).

**Decisión (2026-09-29): unificado.** Con el riesgo real ya medido y bajo, se
aplicó — `/api/forensic/analyze` ahora llama a `_reanalizar_con_agrupador(n, db)`
igual que `/api/notes/{id}/extract` y `/api/graph/reindex-all`, en vez de
`ai.extract_entities()` (que queda sin ningún llamador y se eliminó de
`main.py`, junto con `_persist_entities()`). La categorización especializada
(`ai.generate_forensic_note()`) y la persistencia inicial de CVEs/MITRE desde
VT/MalwareBazaar/Any.run **no se tocaron** — Agrupador solo enriquece/añade
por encima, no sustituye ese primer paso.

**Probado de punta a punta el mismo día (2026-09-29), sin claves de VT/
MalwareBazaar/Any.run** (`hash_vt`/`hash_malwarebazaar`/`anyrun_lookup`
degradan con un dict de error en vez de fallar, así que el endpoint real se
pudo ejecutar igualmente) — y esto destapó un bug real en el propio arreglo
de arriba:

**Bug encontrado**: la primera implementación "restauraba" category/
subcategory/tags en `main.py` *después* de llamar a Agrupador
(`db.refresh(n)` + reasignar + `db.commit()`). Funcionaba en pruebas cortas,
pero era una **carrera de tiempos**: si Agente-BBDD tardaba más que el
timeout del llamador (Agrupador→BBDD, 60s) y Agrupador se rendía
(`bbdd_entregado: false`), Agente-BBDD seguía terminando en segundo plano
y su commit tardío volvía a pisar la restauración — sin que `main.py` se
enterara ni tuviera forma de reaccionar. Reproducido dos veces con el hash real
de EICAR: `category` acababa en `malware` en vez de `forense`.

**Arreglo real, en el origen**: `Agente-BBDD/agente_bbdd.py::_nota()` ahora
comprueba `datos.source` — si es `"app-reextract"` (lo que manda
`_reanalizar_con_agrupador`), **no toca** `category`/`subcategory`/`tags` de
una nota existente, sea cual sea el orden o el timing en que lleguen los
commits. Se quitó el código de restauración de `main.py` (ya no hace falta).
De paso se subieron también los timeouts `Agrupador→BBDD` y
`Agente-BBDD→Obsi` de 60s a 120s, aunque el arreglo real ya no depende de
que el timeout sea suficiente.

**Verificado con el hash real de EICAR tras el arreglo**: `category='forense'`,
`subcategory='malware-analysis'` preservados, 5 tools y 4 técnicas MITRE
extraídas por Agrupador, 1 sola nota (sin duplicar), petición completa en
~3m30s.

### Rama `capas` — RESUELTO del todo (2026-09-30): contenido y reestructuración, ambos fusionados a `main`

Ver `project-seguimiento-github-cyberkb` en memoria para el detalle
actualizado. `capas` (autor nacho4xyz80) resultó ser dos cosas mezcladas: (A)
mejoras reales de funcionalidad — que en realidad venían todas de
`feat/tools-mejoras` (autor 17Manu11) y `capas` solo las había absorbido vía
merge — y (B) una reestructuración de `main.py` en `layers/routers/*.py`
propia de `capas`, sin relación con (A).

**2026-09-29**: se fusionó (A) a `main` (`git merge origin/feat/tools-mejoras`,
commit `d137f46`), sin adoptar (B) — decisión pedida al usuario en su momento,
por el riesgo de que la reestructuración chocara con el enganche de agentes de
ese mismo día.

**2026-09-30 — (B) también se adoptó, por otra vía.** 17Manu11 construyó en
paralelo una rama `integracion` que sí adopta `layers/routers/*.py` como
arquitectura real de `main.py` (1762 líneas menos), portando sobre ella tanto
el enganche de agentes como la unificación de Forense con Agrupador (paridad
explícita con `main`, commit `ea847f9`) y el contenido de `feat/tools-mejoras`
— y se fusionó a `main` (`3b6d176`, "Merge integracion a main: adoptar la
arquitectura por capas"). Verificado tras el pull: `app.include_router(...)`
sigue enganchando los 5 agentes, `_reanalizar_con_agrupador` (ahora en
`layers/routers_functions.py`) sigue marcando `source="app-reextract"`, y el
arreglo de raíz en `Agente-BBDD/agente_bbdd.py` (no pisar category/tags) sigue
intacto — todo compila. De propina, `Cinefilo/Escritor/Agrupador/Agente-BBDD/
Obsi` ahora propagan `obsi_entregado`/`obsi_ids`/`pdf_url` toda la cadena
arriba, y hay un módulo `progreso.py` nuevo (opcional, con try/except) para
progreso en vivo del pipeline.

**Cerrado.** No queda ninguna rama con contenido de valor sin fusionar. El cabo
suelto que quedaba (revisar `layers/routers/*.py` línea a línea) se hizo el
2026-10-15: ver la sección "Revisión de `layers/routers/*.py`" más arriba.
