# Mejoras a futuro

Cosas que se han identificado, discutido o encontrado durante el trabajo del
Editor/agentes pero que se han dejado conscientemente para más adelante — no
son bugs urgentes, son decisiones o trabajo pendiente. Añadir aquí (fecha +
contexto) en vez de perderlo en el historial de conversación.

**Solo pendientes.** Cuando algo se resuelve se mueve a `Arreglado.md` (con fecha,
qué se hizo y cómo se probó) y se borra de aquí.

---

# Reparto del equipo

*Reparto por persona (2026-10-28, ajustado el mismo día para equilibrar carga), sustituye al índice de grupos G1–G9. Cada mejora
sigue con su detalle en su sitio, más abajo (seguridad, Carlos o código); aquí se
dice quién la lleva. Cada mejora tiene un solo responsable; donde otra persona tiene
que colaborar se indica con «con …».*

**Responsabilidades**
- **Adrián:** el Editor (Cinéfilo, Escritor, Agrupador y la pestaña Editor), la BBDD
  y los agentes nuevos.
- **Manu:** las herramientas de la app (OSINT, Enumeración, Vuln Web, CVEs, MITRE,
  Forense, Auditorías y Comandos): crear nuevas y mejorar las existentes.
- **Nacho:** el backend global, sus mejoras, los ajustes y las conexiones con otros
  servicios.
- **Xelu:** el frontend y lo que se derive de él, Obsidian (agente Obsi y vault) y el
  asistente del chat.

## Adrián — Editor, BBDD y agentes nuevos

*Editor*
- Segunda ventana de herramientas para notas (reanálisis roto, notas obsoletas al
  cambiar de versión, pipelines distintas) — con Xelu en lo visual si hace falta
- Restos de R7 (`uploads/` y carpetas de salida de los agentes)
- Textarea oculto del Editor (`#noteContent`)
- Retoques del mockup del Editor
- Textos de ayuda del Editor (mínimos de longitud)
- S13 — Errores del parser que llegan como texto
- «↺ Reintentar» del error repite la cadena entera y vuelve a pagar lo hecho (ver
  «Reintentar sin volver a pagar lo ya hecho») — antes, al mockup
- `reindex-all` todo o nada: un fallo tira las llamadas a Opus ya pagadas (misma sección)

*Agentes (calidad y nuevos)*
- Evaluación del Escritor (`ejecutar.py`)
- Variabilidad del Agrupador con MITRE
- Cinéfilo y Escritor tratan distinto las menciones de paso
- Cinéfilo: cifras mal transcritas sin subtítulos y anti-SSRF sin redirecciones
- Categoría de seguridad de la IA en el esquema del Agrupador
- Agrupador no puede bajar de Opus (coste)
- Agente nuevo «Tutorial de la herramienta» — con Manu
- S12 — Prompt injection

*BBDD*
- Identidad de la nota por título + fichero (notas duplicadas)
- Contadores que suben en cada reintento
- Comando corregido que deja huérfano al anterior
- Descripciones de entidades que no se fusionan
- Correlacionar información más compleja

*Repositorio*
- Pendientes que dependen de git (subir el trabajo local, rama `cinefilo-limite-4h`)

## Manu — Herramientas

- En herramientas, que den más información útil, sin pasarse
- Organizar la información de OSINT
- Checklists configurables para máquinas o auditorías
- Guías de forense y sus checklists
- Comprobar que el informe forense se ve bien dentro de la app — con Xelu
- Fichas PrivEsc solo en `localStorage` (pasarlas a la BBDD)
- Reducir el número de APIs con las herramientas de las IAs — con Nacho
- Clasificación de incidentes (INCIBE/ATT&CK/CSF/ISO/normativa) — con Adrián (se
  implementa en el Agrupador)
- S4 — SSRF en OSINT
- S10 — `ssl_cert` bloquea el servidor
- DNS síncrono en OSINT que congela el servidor (ver «Rendimiento: perfil del 2026-11-02»)
- S17 — Shodan y Hunter sin codificar y con la clave en la URL
- S23 — Errores con `str(e)` al cliente
- S15 (parte de herramientas) — validar los IDs de CVE y MITRE que guarda el forense

## Nacho — Backend global, ajustes y conexiones

*Backend y seguridad de plataforma*
- Usuarios, inicio de sesión, plantillas de inicio de sesión, grupos de trabajo y
  conectividad entre usuarios — con Xelu (pantallas de inicio de sesión y grupos)
- S3 — Token al abrir la app a la red (quedaría sustituida por las cuentas de usuario)
- Revisar de nuevo S1 y S2
- S6 — Documentos privados que podrían acabar en GitHub (`.gitignore`)
- S7 — Cabeceras de seguridad
- S16 — Límites de tamaño y de gasto en Claude
- Resto de S5 — límite de tamaño de toda petición en un middleware
- S21 — Comodines de LIKE
- S24 — Código muerto en `claude_service`
- Rendimiento: N+1 de `/api/export` y `anthropic` al arrancar (ver «Rendimiento: perfil
  del 2026-11-02»)
- Un solo worker de Uvicorn
- `datetime.utcnow()` deprecado
- Timeouts incoherentes entre agentes
- Agente-BBDD no revalida lo que recibe y S19 (endpoints internos expuestos) — con
  Adrián (toca su agente)

*Ajustes y mantenimiento*
- S11 — `pip-audit` y versiones fijadas de las dependencias

*Conexiones*
- Conexiones con otras apps (Telegram)
- Integración con Kali — con Manu
- Mirar para instalar MCPs

## Xelu — Frontend, Obsidian y asistente

*Frontend*
- Mejoras del frontend (las del Editor las lleva Adrián)
- Mejoras de accesibilidad
- S14 — Enlaces `javascript:`
- S15 (parte de frontend) — `esc()` sin la comilla simple
- S9 — Campos sin escapar
- S18 — Informe con `document.write`
- S8 — D3 sin comprobación de integridad
- S22 — `target="_blank"` sin `noopener`

*Obsidian*
- Obsi solo propaga la última nota de cada commit
- Propagación al vault lenta: ~1,2 s en cada guardado (ver «Rendimiento: perfil del
  2026-11-02»)
- Smart Connections y su servidor MCP
- S20 — Nombres reservados de Windows en el vault

*Asistente*
- Asistente del chat con Claude, no con la API
- Búsqueda semántica del chat
- Globalizar la app y que el asistente cite el origen
- Que la app añada información por su cuenta

*Fuera del reparto:* la investigación de optimización de código (proyecto aparte) y
las ideas descartadas (solo referencia).

---

# Mejoras de seguridad

## Revisión de seguridad de la app (2026-10-22 y 2026-10-23)

Revisión de código defensiva de la app y los agentes (sin pruebas de intrusión).
No hay SQL injection (todo pasa por el ORM o es SQL fijo), ni `eval`/`pickle`/
`shell=True`; el `.env` y la BBDD real están en el `.gitignore`; `GET /api/settings`
enmascara las claves y `POST /api/settings` filtra claves y saltos de línea; la
descarga de PDF y los nombres de fichero subidos están protegidos contra path
traversal; la mayor parte del frontend escapa con `esc()`. Lo pendiente, por
prioridad:

*Dentro de cada nivel, de más a menos importante (2026-10-26).*

### Alta
- **S3 — `HOST=0.0.0.0` lo abre todo sin contraseña.** Al abrirla a la red local,
  cualquiera en esa red puede cambiar las claves API, exportar o borrar todas las
  notas y gastar la cuenta de Claude. Arreglo: exigir un token (`APP_TOKEN`) cuando
  `HOST` no sea local, y ocultar `/docs` y `/openapi.json` en ese caso.
(S1 y S2 arreglados el 2026-10-23, ver `Arreglado.md`. **Pendiente: revisarlos de nuevo más adelante**, a petición del usuario.)

### Media
- **S6 — Documentos privados que podrían acabar en GitHub.** Desde la V1,
  `Escritor/resumenes/*.json` y `Agrupador/agrupaciones/*.json` guardan el texto
  original completo, y el vault genera `.md` con datos reales. El `.gitignore` no
  cubre esas carpetas ni `vault/**/*.md`: un `git add -A` los subiría al repo
  público. Arreglo: añadirlas al `.gitignore` (es editar un fichero, no tocar git).
- **S14 — Enlaces `javascript:` desde datos de terceros.** `esc()` escapa
  `<>&"` pero no filtra el esquema de las URL. Los sitemaps del `robots.txt` del
  dominio investigado (`osint_tools.robots_txt`, los copia tal cual) se pintan como
  enlace: un `Sitemap: javascript:...` en un dominio malicioso ejecutaría código
  dentro de la app al pulsarlo, con acceso total a la base. Lo mismo con la URL de
  herramientas creadas a mano y, en menor medida, las referencias de NVD/Exploit-DB.
  Arreglo: permitir solo `http(s):` en todo `href`.
- **S15 — `esc()` no escapa la comilla simple.** Varios `onclick="f('${esc(x)}')"`
  (CVEs ~3813/3900/3909, búsqueda ~3887, MITRE ~4282) rompen la cadena JS si el dato
  lleva `'`. El forense guarda IDs de CVE y técnicas MITRE que devuelve la IA **sin
  validar formato** (`forensic.py` y `_persist_mitre`), y esa IA lee datos de
  VirusTotal/MalwareBazaar que puede controlar quien sube la muestra: cadena posible
  hasta XSS almacenado. Arreglo: escapar `'` y validar los IDs como en el resto.
- **S16 — Sin límites de tamaño ni de frecuencia en lo que va a Claude.**
  `/api/chat`, `/api/analyze`, `/api/audit/generate-report`, `/api/commands/cheatsheet`
  y `reindex-all` no limitan longitud ni número de llamadas: gasto ilimitado de la
  cuenta (peor combinado con S1/S3).
- **S4 — SSRF en OSINT.** `headers`, `robots`, `wayback` y `ssl` piden cualquier URL
  o host que se les pase, incluida la red interna, `127.0.0.1` o
  `169.254.169.254`, y siguen redirecciones. Arreglo: reutilizar la validación de
  Cinéfilo (solo IPs públicas) y revalidar cada redirección. (El caso de Cinéfilo
  con redirecciones ya está anotado más abajo.)
- **Resto de S5 — Límite de tamaño de toda petición.** S5 se arregló el 2026-11-02 en
  los endpoints de subida (ver `Arreglado.md`), pero FastAPI recibe el cuerpo entero, y
  lo guarda en un temporal, antes de llegar a ellos: una petición enorme sigue llenando
  disco. Arreglo: middleware en `main.py` que rechace por `Content-Length` (y corte el
  flujo si no lo trae) por encima de ~30 MB. Lo lleva Nacho (junto a S16).
- **S7 — Sin cabeceras de seguridad.** No hay CSP, `X-Frame-Options`,
  `X-Content-Type-Options` ni `Referrer-Policy`: la app se puede incrustar en un
  iframe ajeno (clickjacking sobre botones como "Reset notas"). Arreglo: middleware
  que las añada.
- **S8 — D3 desde CDN sin integridad.** `index.html` carga D3 7.8.5 de cdnjs sin
  atributo `integrity` (SRI): si el CDN sirviera otro fichero, se ejecutaría con
  acceso total a la app. Arreglo: añadir SRI o servirlo desde la propia app.


### Baja
- **S19 — Endpoints internos de los agentes expuestos.** `/api/bbdd/ingesta`,
  `/api/agrupador/agrupar`, `/api/escritor/resumen-agente` y `/api/obsi/sync` aceptan
  llamadas de cualquiera con acceso a la API; `bbdd/ingesta` escribe sin la validación
  del Agrupador (relacionado con "Agente-BBDD no revalida").
- **S9 — Campos sin escapar en el frontend.** `cat-${n.category}` y
  `catLabel(n.category)` (y `${t.tag}` en la línea ~5874) se pintan sin `esc()`.
  `POST`/`PUT /api/notes` aceptan cualquier categoría, así que es XSS almacenado
  posible para quien pueda llamar a la API. Arreglo: escaparlos y validar la
  categoría en el servidor contra la lista fija.
- **S17 — Parámetros sin codificar en Shodan y Hunter.** La consulta se
  mete a mano en la URL (`?key=...&query={query}`), así que puede añadir parámetros a
  la llamada hecha con tu clave; además la clave va en la URL, donde puede acabar en
  logs o proxies. Arreglo: `params=` de httpx.
- **S12 — Prompt injection.** Un documento subido puede llevar instrucciones para el
  modelo. La salida estructurada y la validación del Agrupador lo limitan, y el
  chat escapa sus respuestas (sin XSS), pero el contenido de las notas va como
  contexto al chat y podría sesgar respuestas. Documentarlo; sin arreglo de código
  inmediato.
- **S11 — Sin auditoría de vulnerabilidades de dependencias.** No hay `pip-audit`
  instalado. Arreglo: instalarlo (con permiso) y pasarlo tras cada actualización.
- **S10 — `ssl_cert` bloquea el servidor.** Abre un socket síncrono dentro de una
  función `async`: mientras dura (hasta 8 s) congela todas las peticiones.
  Arreglo: `asyncio.to_thread`.
- **S13 — Detalles internos en errores del parser.** `document_parser` devuelve el
  texto de la excepción (`[Error parsing PDF: …]`) como si fuera el documento, y ese
  texto llega al modelo y a la nota. Arreglo: devolver error y no texto.
- **S18 — Informe ejecutivo con `document.write`.** El informe de auditoría se
  convierte de markdown a HTML a mano y se escribe en una ventana nueva; escapa
  `<>&`, pero conviene revisarlo con el mismo criterio que S14/S15.
- **S23 — Errores con `str(e)` al cliente** en OSINT y CVEs, que además se
  guardan en el historial OSINT.
- **S20 — Nombres reservados de Windows en el vault.** `vault_lib.sanitize` no
  evita `CON`, `NUL`, `AUX`, `COM1`…: una entidad con ese nombre hace fallar la
  escritura.
- **S21 — Comodines de LIKE sin escapar.** Búsquedas de notas, comandos, MITRE
  y herramientas usan `ilike(f"%{x}%")` sin escapar `%` y `_` (parametrizado, sin
  inyección SQL; solo resultados inesperados o consultas lentas).
- **S22 — `target="_blank"` sin `rel="noopener"`** en 40 enlaces. Los
  navegadores actuales lo aplican por defecto; riesgo residual.
- **S24 — Código muerto con modelo antiguo.** `claude_service.analyze_content`
  y `extract_entities` siguen ahí (modelo `claude-sonnet-4-6`) aunque ya no se usan:
  superficie innecesaria.
---

# Mejoras Carlos

*Ordenadas por importancia (2026-10-26): primero lo que hoy falla, luego mejoras de lo que ya existe y al final las funciones nuevas.*

Propuestas de Carlos (2026-10-25), sin estudiar todavía. Las que se solapaban con
mejoras ya existentes se añadieron aquí manteniendo también las antiguas, que
siguen en su sitio.

- **Generar una segunda ventana de herramientas que solo se abra en la app al abrir
  notas, que pueda actualizar, descargar y borrar la nota. Poner la que usa
  actualmente en la ventana desplegable y que esté vacía para analizarla de forma
  normal.** (El usuario ya tiene pensado cómo hacer la parte del botón.)
  - **Fallo actual:** al seleccionar una nota, `loadNote` copia su **título** al campo
    de texto del Editor (`index.html:2517`) y «✦ Analizar» manda a `/api/analyze`
    solo ese título (`analyzeNote`). El Agrupador recibe el título y devuelve un
    resultado casi vacío; además, como la nota se identifica por título + fichero de
    origen y el análisis llega sin fichero, lo más probable es que cree una nota
    nueva en vez de actualizar la existente (deducido del código, sin probar).
  - El reanálisis real (`POST /api/notes/{id}/extract`, que pasa la nota entera por el
    Agrupador) existe en el backend, pero **ningún botón de la app lo llama**. No tiene
    que ver con «Reindexar todo».
  - **Al actualizar a una versión distinta, las notas pueden quedar obsoletas**: lo
    extraído con una versión anterior de los agentes no se rehace solo. Reanalizar
    una nota debería traerla a la versión actual.
  - Estudiar si conviene tener pipelines distintas que reutilicen los mismos agentes
    (p. ej. una de reanálisis que salte Cinéfilo y Escritor).
- **Comprobar que el informe de forense se ve bien dentro de la app.**
- **Mejoras del frontend.** Por hacer (el detalle de cada una sigue en «Mejoras
  código»):
  - **Textarea oculto del Editor (`#noteContent`):** sigue mostrando el markdown en
    crudo; solo cambiaría algo si se decide mostrarlo.
  - **Retoques del mockup del Editor:** falta la variante «Aviso» para documentos, las
    11 pestañas reales del topbar, las pills de Tools/CVEs y el botón 🔑 API Keys;
    `--orange` solo está definida en un artboard.
  - **Textos de ayuda del Editor:** dejar clara la diferencia de mínimos («Analizar»
    sin mínimo; un documento necesita 4.000 caracteres visibles).
  - Relacionadas en esta misma lista: la segunda ventana de herramientas para notas,
    las mejoras de accesibilidad y comprobar cómo se ve el informe forense.
- **Mejoras de accesibilidad.**
- **En herramientas, que den más información útil**, sin pasarse.
- **Organizar la información de OSINT.**
- **Checklists configurables** para máquinas o auditorías (probarlo como mejora del
  módulo de auditorías).
- **Guías de forense**, y generar checklists y derivados a partir de ellas.
- **Globalizar la app y que el asistente indique de dónde viene cada comando o
  herramienta que hayas usado, para poder buscarlo bien.** Que el asistente cite el
  origen (nota, documento o vídeo) de cada comando o herramienta. Relacionada con
  «Chat de la app (`/api/chat`) — búsqueda semántica» en «Mejoras código», que se
  mantiene aparte: hoy el asistente solo ve las 20 últimas notas.
- **Correlacionar información más compleja.** Que la app sea capaz de relacionar
  información más compleja entre notas, herramientas, CVEs y técnicas.
- **Agente "Tutorial de la herramienta".** Un agente que analice cada herramienta y
  añada información extra: los comandos más usados aunque no salgan en los
  ejemplos del documento, y genere un tutorial de la herramienta.
- **Que la app añada información de forma propia** mirando las conexiones (probarlo
  con el asistente).
- **Mirar para instalar MCPs.** Estudiar qué servidores MCP aportarían a la app o al
  trabajo (de herramientas de seguridad, o que la propia app exponga uno para que un
  asistente consulte la base).
- **Smart Connections (plugin de Obsidian) y su servidor MCP.** Búsqueda semántica
  sobre el vault sin código propio. Estaba en «Ideas descartadas» porque no sirve
  para el chat de la app (que lee SQLite, no el vault); se recupera aquí para
  conectar un asistente externo (p. ej. Claude Desktop) al vault.
- **Conexiones con otras apps (p. ej. Telegram)** para una ingesta de información
  más compleja.
- **Integración con Kali** para compartir información según se hacen los movimientos.
---

# Mejoras código

*Ordenadas por importancia (2026-10-26): primero lo que puede romper datos o dar resultados falsos, luego fallos que ve el usuario, después calidad, costes, funciones nuevas, y al final lo bloqueado, lo aparte y la referencia.*

## Pendientes recogidos de los documentos de trabajo (2026-10-15)

Sacados del plan del Editor, del registro de decisiones del mockup, de los README
de los agentes (limitaciones conocidas) y de la memoria del proyecto, para que
estén todos aquí.

### Cadena de agentes
- **Timeouts incoherentes entre saltos.** Hoy todos valen 120 s
  (Cinéfilo→Escritor, Escritor→Agrupador, Agrupador→BBDD, BBDD→Obsi), pero cada
  salto espera a toda la cadena que tiene debajo: el de arriba debería ser mayor
  que la suma de los de abajo. Con un documento largo (Agrupador en Opus tarda
  minutos) el de arriba se rinde y marca `*_entregado: false` mientras la cadena
  sigue y acaba guardando: un falso negativo que ya se vio el 2026-09-28.
- **Un solo worker de Uvicorn.** La cadena es una única petición síncrona que puede
  durar minutos; con un solo proceso, dos usuarios a la vez se encolan. Aceptable
  para uso personal/equipo pequeño, a vigilar si escala. (Desde R8 la app ya solo
  admite un proceso del Editor a la vez y avisa al segundo.)

### Agente-BBDD (de su README y de las simulaciones del 2026-09-28)
- **La identidad de una nota es `title` + `source_file`.** Si una nota se reanaliza
  con un título distinto, se crea una fila nueva en vez de actualizar (dos notas
  para el mismo documento). Arreglarlo bien pide una columna `id_resumen` en
  `notes` (cambio de esquema de la app).
- **Los contadores suben en cada reintento o reindexado** (`mention_count`,
  `frequency`, `weight`): cuentan procesamientos, no documentos distintos.
- **Un comando corregido deja huérfano al anterior** (la búsqueda es por texto
  exacto dentro de la nota).
- **Las descripciones de entidades compartidas no se fusionan:** queda la del
  último documento que la describió.
- **No revalida lo que recibe:** confía en que el Agrupador ya validó CVE, táctica
  y tipo de entidad; una llamada directa a `/api/bbdd/ingesta` escribiría datos
  sin validar hasta el vault.

### Cinéfilo (de su README)
- **La comprobación de URL (anti-SSRF) no cubre redirecciones:** se rechazan
  esquemas raros y hosts privados, pero una redirección posterior escapa al
  control. Pensado para URLs que teclea una persona, no para ingesta automática.
- **Las cifras se transcriben mal** (CVE, versiones, plazos) cuando no hay
  subtítulos oficiales: lo que sale de un vídeo merece verificarse.

### Comandos — fichas PrivEsc
- **Las técnicas PrivEsc creadas a mano viven solo en `localStorage`**
  (`cyberkb_privesc`), nunca en SQLite: se pierden al limpiar el navegador o cambiar
  de máquina, y los agentes y el chat no las ven. Solo llegan a la BBDD los
  comandos sueltos que se guardan con "💾 Guardar en KB".

### Chat de la app (`/api/chat`) — búsqueda semántica
- Hoy el chat usa solo las **20 últimas notas por fecha**. Diseño cerrado el
  2026-09-26, sin construir: indexar `notes` (v1); un chunk con el `summary` más
  trozos del `content` de ~1200 caracteres con ~150 de solape; tabla `embeddings`
  (`id`, `note_id`, `chunk_index`, `chunk_text`, `vector` como JSON, `created_at`);
  similitud coseno en Python sobre todas las filas (no hace falta extensión de
  vectores a esta escala). Proveedor: OpenAI `text-embedding-3-small` con la
  `OPENAI_API_KEY` que ya usa Cinéfilo (se descartaron Voyage AI y un modelo local).

### Mockup del Editor (retoques cosméticos, aplazados)
- No existe la variante "Aviso" (entrega parcial) para el flujo de documento.
- Los artboards no tienen las 11 pestañas reales del topbar (faltan VULN WEB,
  GRAFO, AUDITORÍAS, MITRE en unos y más en otros), ni las pills de Tools/CVEs ni
  el botón 🔑 API Keys.
- `--orange` solo está definida en el artboard de Aviso.

### Textos de ayuda del Editor
- Los ejemplos de contenido del Editor son cortos (30–50 caracteres): solo
  funcionan por "Analizar" (`/api/analyze`, sin mínimo). Un documento necesita
  4000 caracteres visibles (mínimo de Escritor). Conviene que la interfaz deje
  clara esa diferencia de umbrales.

---

## Revisión de `layers/routers/*.py` (2026-10-15) — pendientes

R1–R10 ya están arreglados (ver `Arreglado.md`). Queda:

- **Restos de R7 — pendiente de decidir.** Desde el arreglo ya no se acumulan
  archivos, pero `uploads/` conserva **35 archivos antiguos (19 MB, sep–oct 2026)**
  con el texto íntegro de documentos subidos y nombres aleatorios. Decidir si se
  borran. Aparte, sin revisar: las carpetas de salida de los agentes (`videos/` de
  Cinéfilo, `resumenes/` de Escritor, `agrupaciones/` de Agrupador) también crecen
  con cada proceso; el PDF de `resumenes/` es el que descarga el Editor tras
  procesar, así que no se pueden borrar sin pensar qué se conserva.

---

## Refusal de Opus — ideas sin decidir

El reintento automático y el mensaje final de rechazo en los tres flujos (Analizar,
documento y vídeo) ya están hechos (ver `Arreglado.md`, 2026-10-18 y 2026-11-02).
Quedan ideas sin decidir: medir la frecuencia real de refusals; suavizar el framing
del `prompt.md` del Agrupador para que el clasificador de seguridad salte menos.

---

## Agrupador: revisión del prompt fijo (6.448 tokens, 28 % de cada llamada)

**2026-10-31.** Revisión sin cambios; tokens medidos con `count_tokens` por apartado.

| Apartado | Tokens |
|---|---|
| Cabecera e introducción | 329 |
| 1. Qué produces · 2. Categorías | 571 |
| **3. Vocabulario canónico** (357 nombres) | **2.932 (46 %)** |
| 4. Reglas de extracción | 1.534 |
| 5. Normalización · 6. Etiquetas · 7. Salida · 8. Vocabulario de la BBDD | 1.029 |

Hallazgos:

1. **Texto para personas enviado al modelo.** Las primeras líneas («Este fichero es el
   system prompt que `agrupador.py` carga…») son una nota para quien edita el fichero,
   pero se envían en cada llamada. El Escritor y el Cinéfilo tienen la misma cabecera.
2. **Introducción desactualizada.** Dice «recibes un resumen ya validado por el
   Escritor», pero desde el 2026-10-20 el Agrupador recibe el texto original completo, y
   por «Analizar» le llega texto que no ha pasado por el Escritor. «Lo que llega después
   de la cabecera» es ambiguo ahora que existe la cabecera `FUENTE:`.
3. **Nombres repetidos.** 72 de los 357 nombres canónicos (20 %) ya están en la BBDD, así
   que también llegan en el bloque `<vocabulario_existente>`: se envían dos veces.
4. **Lista canónica larga para lo que aporta.** Muchos nombres los escribe bien el modelo
   sin ayuda (Burp Suite, Wireshark, Ghidra). Lo que de verdad fija la lista son las
   grafías dudosas: siglas, guiones y el idioma (`SQL Injection`, no `SQLi`;
   `Pass-the-Hash`; `crt.sh`; `Have I Been Pwned`).
5. **«7. Salida» redundante.** El formato JSON ya lo impone la salida estructurada.

Propuesta, de menos a más riesgo. **A y B, hechas el 2026-10-31** (ver `Arreglado.md`):

- ~~A. Quitar la nota para personas del texto que se envía y corregir la introducción.~~
- ~~B. Que `_vocabulario()` no repita nombres que ya están en la lista canónica.~~
- **C. Reducir la lista canónica — descartado el 2026-10-31.** Probada una versión con
  179 nombres en lugar de 360 (solo grafías dudosas): el ahorro neto fue de **917
  tokens por llamada** (~4 %, $0,0037 por documento), no ~2.000, porque 33 nombres
  quitados vuelven a entrar por el vocabulario de la BBDD. Medir las variantes costaba
  ~$2,6, que solo se recuperarían tras unos 700 documentos. No se aplicó; la versión
  reducida está descrita aquí por si cambia el volumen. Sí se arreglaron las dos
  contradicciones que encontró (ver `Arreglado.md`).

**Filtrar el vocabulario de la BBDD por relevancia — hecho con preselección por modelo
pequeño** (ver `Arreglado.md`). El filtro por palabras se descartó: simulado sin
llamadas, perdía 2 de los 5 sinónimos entre idiomas de la prueba A/B.

---

## Subtítulos automáticos frente a transcripción de pago

**2026-10-31.** El Cinéfilo usa los subtítulos automáticos de YouTube cuando un vídeo no
tiene oficiales, y el Editor avisa de revisar los nombres propios (ver `Arreglado.md`).
En la prueba, la plataforma «Secur0» salió como «Securou».

Pendiente: cuando haya `OPENAI_API_KEY`, comparar con la transcripción de pago de los
mismos dos vídeos (`qLeeLRn9Z78`, `zP1ZVODCqvw`) para saber si acierta mejor los nombres
propios. Si lo hace, valorar usar la transcripción antes que los automáticos cuando haya
clave.

---

## Escritor: pendiente de la evaluación

**2026-10-31.** Tras corregir el `prompt.md` y añadir el recorte de documentos cortos, la
evaluación pasa 13/13 (ver `Arreglado.md` y `Escritor/evals/README.md`). Queda una
decisión tomada:

- **Mención de paso y umbral de 500 caracteres — decidido: se mantiene el umbral.**
  El modelo ya conserva la mención de paso (caso 08), pero su resumen ronda los 400
  caracteres visibles y `_procesar()` exige 500 (`MIN_CARACTERES // 8` en
  `escritor.py`). El usuario decidió el 2026-10-31 **no bajar el umbral**. En la práctica,
  una mención de paso solo se guarda si da para un resumen de 500 caracteres o más; si
  no, la app responde «El resumen no llega al mínimo…». No volver a proponer el cambio
  salvo que el usuario lo pida.

---

## Gasto de la API: plan del 2026-10-31

Sale del informe `Agentes/reports/Reducir gasto APIs en CyberKB.md` (investigación del
2026-10-31; notas en `Agentes/research_notes/Reducir gasto APIs en CyberKB/`). El día de
la investigación se gastaron ~9,5 $ y se agotó el saldo a mitad de una prueba: 8,65 $
fueron evaluaciones y 0,15 $ uso real (un vídeo ≈ 0,15 $, Agrupador ≈ 71 %). Por eso el
orden empieza por medir y proteger, y sigue por abaratar las evaluaciones.

| # | Cambio | Dónde | Ahorro esperado | Riesgo |
|---|---|---|---|---|
| 1 | Evaluaciones con la Batch API (−50 %); los rechazos cuentan como fallo | evals | ~50 % del gasto en evals | Nulo; resultados en minutos u horas |
| 2 | Estimar el coste antes de lanzar las evals (`count_tokens`) y confirmar por encima de un umbral; workspace de evals con límite propio | evals | Evita agotar el saldo | Nulo |
| 3 | `coste_usd` en cada llamada, presupuesto diario y mensual con corte, y no reintentar los errores de saldo o límite | los tres agentes | Protección | Bajo |
| 4 | Caché del prompt fijo del Agrupador (~6.500 tokens), con el vocabulario por documento detrás | Agrupador | ~0,025 $ por llamada que lee de caché | Nulo en calidad; solo compensa con ≥21 % de aciertos |
| 5 | En evals, preselección congelada por caso y segundo punto de caché tras el documento | evals Agrupador | La mayor parte de la entrada de las rondas 2 y siguientes | Nulo |
| 6 | No procesar dos veces el mismo vídeo o documento (ID de vídeo, hash) y caché exacta de resultados | toda la cadena | 100 % de cada repetición | Bajo |
| 7 | Barrido de `effort` low/medium en el Agrupador (low con reintento en high si falta un CVE o MITRE detectado por regex) | Agrupador | ~30–50 % de razonamiento y salida | Medio |
| 8 | Longitud objetivo en el prompt principal para evitar la llamada «recortar»; `effort: low` en esa llamada | Escritor | ~0,026 $ por documento corto | Bajo-medio |
| 9 | Regex de CVE, IDs MITRE e IOC para comprobar la salida | Agrupador | Casi nulo; protege 7 y 10 | Bajo |
| 10 | Agrupador con resumen + fragmentos técnicos en vez del texto entero | Agrupador | ~70–90 % de su entrada | Alto |
| 11 | Si se configura `OPENAI_API_KEY`: proyecto con límite duro, `languages` y `keywords` | Cinéfilo | Pequeño | Bajo |
| 12 | Probar `claude-sonnet-5-5` en el Escritor | Escritor | Solo en lecturas de caché | Medio |

Qué no hacer, según el informe: compresión con LLMLingua, caché semántica, routers
aprendidos, apretar `max_tokens`, trocear con map-reduce, Batch en el procesado en vivo,
e instalar LiteLLM, Helicone, Langfuse o faster-whisper sin un «sí» explícito.

**Punto 2 hecho el 2026-10-31** (ver `Arreglado.md`): las evaluaciones estiman su coste
y piden confirmación antes de lanzarse. Falta la parte de la consola: un workspace de
evaluaciones con límite propio, que tiene que hacer el usuario.

### CUANDO HAYA SALDO: pruebas en este orden

El saldo de Anthropic se agotó el 2026-10-31. Al recargar, hacer esto **antes de seguir
con cambios nuevos**. Cada paso es la base del siguiente. Las evaluaciones van en lote y
piden confirmación del coste y no tocan la BBDD; el paso 2 sí, porque prueba la app real.

1. **Comprobar lo hecho sin saldo.** Unos 0,15 $.
   - `Escritor/evals`: `python ejecutar.py` (13 casos, en lote, ~0,14 $). Debe dar 13/13
     como el 2026-10-31.
   - El lote debe terminar bien y el informe debe sacar un coste aproximadamente a mitad
     de precio.
   - En `consumo_tokens.jsonl` de esa carpeta, alguna llamada con `cache_lectura > 0`:
     la caché acierta.
2. **Probar en la app, con llamadas reales, todo lo que solo se probó sin saldo.** Unos
   0,30 $ (un vídeo ≈ 0,15 $ y un documento ≈ 0,12 $). Todo lo hecho del 2026-10-31 al
   2026-11-02 se probó con clientes falsos o en un servidor de simulación (ver
   `Arreglado.md`). En la app real (puerto 8000), con un documento y un vídeo de
   ciberseguridad que no estén ya en la BBDD:
   - **Documento por el Editor.** De una vez comprueba:
     - Escritor: ya no envía la nota para personas del `prompt.md`; si el documento es
       corto, el resumen no se estira (caso 12).
     - Agrupador: las dos contradicciones del prompt corregidas, el vocabulario
       preseleccionado por Haiku 5.5, los CVE e IDs ATT&CK completados por regex, las
       etiquetas unificadas y los nombres y tácticas MITRE del catálogo oficial.
     - Gasto: `coste_usd` en `consumo_tokens.jsonl` y en `gasto_api.jsonl`, presupuesto
       sin cortar y, si se procesa otro documento antes de 5 minutos, `cache_lectura > 0`.
     - BBDD: la nota se guarda (con los índices nuevos y su texto original) y sin errores.
   - **El mismo documento otra vez** → «ya procesado» sin gastar nada (caché de huellas
     nueva) y «Procesar de nuevo» actualiza la misma nota en vez de crear otra.
   - **Vídeo por el Editor:**
     - Cinéfilo con los imports perezosos: `yt_dlp` y `openai` se cargan al usarlos.
     - Ya no envía la nota para personas y no descarta un vídeo por una clasificación
       dudosa.
     - El Agrupador recibe la descripción del vídeo: nombres propios bien escritos (caso
       «Secur0»).
     - Si usa subtítulos automáticos, sale su aviso.
   - **Botón Cancelar:** cancelar un documento mientras está en Escritor o Agrupador (se
     paga lo hecho hasta ahí y no se guarda nada) y comprobar que al llegar a Agente-BBDD
     el botón pasa a «Guardando…». Cuesta parte de una vuelta.
   - **«Subir doc»:** un documento nuevo por la ventana muestra el resultado y el PDF.
   - **Solo se ven si el modelo rechaza** (no provocarlos; mirar si salen solos):
     - reintento de Cinéfilo con Haiku 4.5;
     - mensaje final de rechazo del Agrupador en documento, vídeo y «Subir doc».
   - **Solo probados en simulación, sin forma de provocarlos con la API:** el aviso de
     Obsidian en «Subir doc» y el error de red.
   - Si algo falla, se apunta aquí y se arregla antes del paso 3.
3. **Escritor con Haiku 5.5 en lugar de Sonnet 5.** Unos 0,05 $. Decidido el
   2026-11-02: hace falta saber la calidad antes de cambiarlo. La alternativa sin IA
   (resumen extractivo) se descartó: no traduce, no estructura y con subtítulos
   automáticos no puede separar frases.
   - Ahorro estimado con los tokens medios del 2026-10-31 (6.350 de entrada y 1.216 de
     salida): de 0,025 $ a 0,0012 $ por documento, −95 % del Escritor (~16 % de un vídeo).
   - `Escritor/evals`: `python ejecutar.py --modelo claude-haiku-5-5` (13 casos en lote,
     ~0,01 $). Repetirlo 3 veces o más, porque una sola ronda de 13 casos no basta para
     decidir.
   - Comparar con la ejecución de Sonnet del paso 1, caso a caso:
     - comprobaciones automáticas (debe seguir en 13/13);
     - **a mano**, los criterios de juez (03, 07, 08, 09, 12) y la calidad del resumen:
       fidelidad a las cifras y plazos, tablas de herramientas y comandos, traducción
       del caso 13 y que no se cuele la instrucción escondida del caso 10;
     - **rechazos**: Haiku 5.5 tiene un filtro de ciberseguridad propio (ya pasó en el
       Cinéfilo). Cuentan como fallo y hay que mirar con qué casos ocurren.
   - Si aguanta: `modelo.id` a `claude-haiku-5-5` en `Escritor/config.json`. Ojo: si
     rechaza contenido ofensivo, haría falta un reintento con otro modelo, como en el
     Cinéfilo.
4. **Regla MITRE** (revisión de comportamiento, punto 4). Unos 1,3 $.
   - `Agrupador/evals`: `python ejecutar.py --rondas 3` (14 casos × 3, en lote).
   - La regla ya está en el prompt. Comparar la estabilidad con
     `Agrupador/evals/estabilidad_mitre.py <carpetas de resultados>`; el punto de partida es 0,81, con vaivenes en los
     casos 11 y V1.
   - Que el caso 13 siga con sus 6 técnicas. Si empeora, quitar la regla.
5. **Punto 7: Agrupador con `effort: low`.** Unos 1,3 $.
   - `python ejecutar.py --rondas 3 --effort low` y comparar con el paso 4.
   - Ahorro estimado con los datos del 2026-10-31: 0,012–0,020 $ por vídeo (8–13 %).
     La salida es el 44 % del coste del Agrupador.
   - Pista sin medir: con Sonnet 5.5, `high` casi duplicó la salida frente a `medium`
     sin aprobar más casos.
   - Mirar a mano las técnicas MITRE, los comandos literales y las relaciones. Contar
     los rechazos como fallo.
   - Mirar también la línea «Literales que el modelo no extrajo» del informe, y
     `faltaban_literales` en cada `caso_*.json`. Con `medium` fue 0 en las tres
     ejecuciones del 2026-10-31; en la app, la regex los completa igualmente (punto 9).
   - Si aguanta, `effort: low` en `Agrupador/config.json`.
6. **Punto 10: Agrupador sin el texto entero.** Solo si el paso 5 (punto 7) sale bien.
   - Ahorro estimado: 0,021–0,027 $ por vídeo (14–18 %).
   - Riesgo alto. El punto 9 ya está hecho, pero solo protege los CVE e IDs ATT&CK
     escritos: comandos y entidades no tienen red. Antes hay que ampliar los casos con
     vídeos de comandos ofensivos.

**Baja prioridad, según la estimación del 2026-10-31:**
- **8, evitar la llamada «recortar» del Escritor.** 0,027 $, pero solo en documentos de
  650–800 palabras que se pasan de largo, que son raros. El 8,6 % de recortes de ese día
  eran pruebas repetidas del caso 12.
- **12, Sonnet 5.5 en el Escritor.** Mismo precio; solo ahorra en la lectura de caché,
  unos 0,0003 $ por resumen.

Probarlos solo si sobra saldo tras los pasos 1–5.

**Punto 6 hecho el 2026-10-31** (ver «Ya procesado» en `Arreglado.md`): no se paga dos
veces el mismo vídeo o documento. No se hizo la caché exacta de resultados, porque con el
aviso no hace falta.

**Puntos 1, 4 y 5 hechos el 2026-10-31** (ver `Arreglado.md`): caché del prompt fijo y
evaluaciones por lotes, con la preselección congelada por caso. Falta el segundo punto
de caché tras el documento en evals, que no merece la pena porque las rondas van en
paralelo. **Pendiente de comprobar con saldo:** que la caché acierte
(`cache_read_input_tokens > 0`) y que un lote real termine bien.

**Punto 3 hecho el 2026-10-31** (ver `Arreglado.md`). Quedan dos partes que no se han
hecho:
- **Aviso en el Editor al 80 %.** `presupuesto.estado()` ya da el dato, pero falta un
  endpoint y la parte visual. Antes de programarlo hay que enseñarlo en el mockup.
- **Workspaces separados para la app y las evaluaciones, con límite propio.** Se hace en
  la consola de Anthropic; es tarea del usuario.

Encontrado de paso: `cyberkb.spec` solo empaqueta el `prompt.md` de cada agente, así
que en el ejecutable no entra `Agrupador/prompt_preseleccion.md`. La preselección falla
en silencio y se envía el vocabulario entero, el mismo resultado que sin ella.

---

## Reintentar sin volver a pagar lo ya hecho (revisión del 2026-11-02)

Cuando la cadena falla a mitad, lo que ya se pagó se tira y se vuelve a pagar. Cada paso
guarda su salida en disco antes de entregarla al siguiente
(`Escritor/resumenes/<id>.json` y `Agrupador/agrupaciones/<id>.json`), pero nada vuelve
a leer esos ficheros. Coste medio por llamada según `gasto_api.jsonl`: Agrupador
0,069 $ y Escritor 0,025 $.

- **«↺ Reintentar» de la tarjeta de error repite la cadena entera.** `_edRetry()`
  (`index.html`) vuelve a llamar a `transcribeVideo()` o `uploadDocPipeline()`.
  - Si falló Agente-BBDD, se vuelven a pagar el Escritor y el Agrupador (unos 0,09 $),
    aunque la agrupación ya estaba en disco.
  - Si falló el Agrupador, se vuelve a pagar el Escritor y, en un vídeo sin subtítulos,
    también la transcripción de Whisper.
  - «Ya procesado» no lo evita, porque la nota nunca llegó a guardarse.
- **`reindex-all` es todo o nada.** Si falla la nota 12 de 13, el grafo se restaura y
  las 11 llamadas a Opus que salieron bien (unos 0,75 $) se tiran. Al relanzarlo, se
  vuelven a pagar todas. Con el corte por presupuesto es más probable que pase a mitad.
- **Propuesta:**
  - un endpoint que reentregue el JSON guardado al paso que falló (`agrupaciones/<id>.json`
    → Agente-BBDD, `resumenes/<id>.json` → Agrupador), sin llamar al modelo. El
    Reintentar del error de paso 2 lo usaría, igual que ya hace `_edRetryObsi()` con Obsi;
  - en `reindex-all`, guardar las agrupaciones que salgan bien y, al relanzar, saltar las
    notas cuya agrupación ya está en disco y es más nueva que la nota.
- **Ojo:**
  - si el fallo fue un rechazo del modelo, reentregar no sirve: hay que mantener el
    camino actual;
  - los JSON de disco se borran al cancelar (`progreso.registrar_fichero`), así que solo
    quedan los de fallos reales;
  - tocar `index.html` pide enseñarlo antes en el mockup.

---

## Comportamiento de los agentes del Editor: revisión del 2026-10-31

Revisión sin cambios de código: prompts, código y la BBDD real en solo lectura (16 notas,
73 herramientas, 171 entidades, 29 técnicas MITRE). Ordenado de más a menos valor.

### ~~1. Agrupador: nombres MITRE distintos para el mismo ID~~ — hecho el 2026-10-31 (ver `Arreglado.md`)

### ~~2. Cinéfilo: descartes con clasificación dudosa~~ — hecho el 2026-10-31 (ver `Arreglado.md`)

Sigue abierto lo relacionado: «Cinéfilo y Escritor tratan distinto las menciones de
paso», más abajo.

### ~~3. Agrupador: etiquetas sin normalizar~~ — hecho el 2026-10-31 (ver `Arreglado.md`)

### 4. Agrupador: criterio para etiquetar técnicas MITRE

Más pruebas de la variabilidad descrita en la sección siguiente: el mismo vídeo de
Computerphile sobre SQLi, procesado tres veces, dio 0, 2 y 2 técnicas. De cuatro
documentos de demostración de SQLi, uno tiene T1190 y tres ninguna. El prompt no dice
cuándo una técnica cuenta: si se nombra, si se describe o si se demuestra.

Propuesta: una regla de cuándo se incluye la técnica, por ejemplo «cuando el documento
describe o demuestra cómo se ejecuta, también en un laboratorio». Se mide con la
evaluación del Agrupador (`--rondas`, ~1–2 $). Es más barata que llamar varias veces y
fusionar.

### 5. Agrupador: plataformas y software objetivo guardados como herramientas

En `tools` hay MySQL, Apache, PowerShell, NVD, HackerOne, YesWeHack, crAPI, OWASP Juice
Shop, Google Hacking Database y Tor. Son bases de datos, servidores, plataformas de bug
bounty o laboratorios vulnerables, no herramientas de seguridad. El prompt solo pide
«herramientas con nombre propio».

Por decidir: si `tools` es solo para herramientas de seguridad, en cuyo caso lo demás iría
como entidad `concept` o `protocol`, o si se aceptan también plataformas.

### 6. Agrupador: `subcategory` cortada a mitad de palabra

`agrupador.py` corta `subcategory` a 100 caracteres. La nota 17 acaba en «…reporte de
vulnerabilidad de lógi». El prompt da ejemplos cortos, pero no pone límite.

Propuesta: pedir como máximo ocho palabras y cortar por palabra en el código.

### ~~7. Notas repetidas del mismo origen~~ — hecho el 2026-10-31 (ver «Ya procesado» y «Notas repetidas fusionadas» en `Arreglado.md`)

Queda un resto: los pesos de `entity_relations` se sumaron una vez por cada repetición y
no se pueden atribuir a una nota concreta, así que no se han tocado. Algunas relaciones
de SQL Injection pesan algo más de lo que deberían.

### 8. Escritor: `temas` con otro formato que las etiquetas

El Escritor devuelve temas con espacios, tildes y barras («gestión de parches», «ics/ot»),
y el Agrupador etiquetas en minúscula con guiones. Los temas se pasan al Agrupador como
`TEMAS DETECTADOS`. El impacto es bajo: alinear el ejemplo del prompt del Escritor con el
formato de las etiquetas.

### 9. Obsi solo propaga la última nota de cada commit (lo lleva Xelu)

Encontrado al unificar las etiquetas. En `Obsi/obsi.py`, `_aplicar()` guarda la nota en
`ids.nota_id`, un solo valor que cada nota pisa en el bucle. Si un commit cambia varias
notas, solo se reescribe en el vault la última; las otras se quedan con lo de antes.
Herramientas, comandos, CVEs y técnicas sí van en listas y se propagan todas. El flujo
normal (una nota por documento) no lo nota; sí cualquier cambio masivo de notas en un
solo commit. El 2026-10-31 hubo que volver a sincronizar a mano las 9 notas cambiadas
con `obsi._sync_nota()`.

Propuesta: que `IdsSync` guarde una lista de notas y `_aplicar()` sincronice todas.

### Otros detalles

- `Velociraptor` aparece dos veces en el apartado 3 del prompt del Agrupador (Forense y
  SIEM).
- Las notas creadas con «Analizar» desde un comando (1, 12 y 16) tienen como título el
  propio comando.

---

## Variabilidad del Agrupador al extraer técnicas MITRE (no determinista)

**2026-10-20.** Prueba sobre un documento real (`07-09-2026 - SQLi y fundamentos
de SQL - Carlos Gómez.docx`, 47.789 caracteres): se llamó 3 veces al Agrupador con
el mismo `texto_original`, mismo prompt y mismo esquema. Resultado en `mitre`:

| Llamada | Técnicas MITRE devueltas |
|---|---|
| 1ª | ninguna |
| 2ª | T1190 (Exploit Public-Facing Application), T1595 (Active Scanning) |
| 3ª | T1190, T1595 |

No es pérdida de datos ni fallo de código — el texto llega entero a las tres
llamadas, se verificó leyendo el mismo `texto_original` en las tres. Es que el
documento describe una demo de SQLi **sin explotación verificada** (el propio
resumen lo dice: "no constituye una explotación demostrada"), así que etiquetar
T1190/T1595 es un caso límite de juicio del modelo, y Opus no es consistente en
ese borde entre llamadas.

Pendiente: decidir si merece la pena mitigarlo (p. ej. llamar al Agrupador 2-3
veces y fusionar las técnicas MITRE que aparezcan en más de una, en vez de fiarse
de una sola llamada) o dejarlo como variabilidad conocida y aceptable. No se ha
tocado `agrupador.py` para esto.

---

## Cinéfilo y Escritor tratan distinto las menciones de paso

**2026-10-22.** Se decidió que el Escritor **conserva** los documentos que solo
mencionan la ciberseguridad de pasada y resume únicamente esa parte (regla añadida a
`Escritor/prompt.md`, caso 08 de la evaluación). El Cinéfilo hace lo contrario: su
`prompt.md` dice que un vídeo «cuenta si la materia de seguridad es sustancial y no
una mención de paso». Consecuencia: un vídeo con una sola mención se descarta antes de
llegar al Escritor, y un documento con esa misma mención sí se guarda.

Pendiente: decidir si se alinea el Cinéfilo con el criterio del Escritor o si se deja
así a propósito (filtrar más los vídeos para no pagar transcripciones de material
casi vacío). No se ha tocado `Cinefilo/prompt.md`.

---

## `datetime.utcnow()` deprecado en los modelos

**2026-10-21.** `models.py` usa `default=datetime.utcnow` (y `onupdate`), deprecado
desde Python 3.12 y programado para retirarse. Funciona con Python 3.13 y SQLAlchemy
2.1, pero sale como `DeprecationWarning` en cada arranque. Arreglarlo bien (fechas
con zona horaria) toca todas las tablas con fecha y puede mezclar valores con y sin
zona en la BBDD ya existente, así que se deja pendiente de decidir.

---

## Asistente del chat con Claude, no con la API

**2026-10-26.** Que el asistente del chat de la app (`/api/chat`) funcione con Claude
directamente en vez de con la API. Hoy usa la clave `ANTHROPIC_API_KEY` del `.env` a
través de `claude_service.chat_with_context` (pago por uso y con un modelo antiguo,
`claude-sonnet-4-6`). Pendiente: estudiar cómo hacerlo y si las condiciones de uso
de Claude lo permiten para una app así. Relacionada con la búsqueda semántica del
chat (más abajo) y con «Globalizar la app» en «Mejoras Carlos».

---

## Reducir el número de APIs probando la clonación de herramientas de las IAs

**2026-10-26.** La app depende de muchas claves de API de terceros (VirusTotal,
Shodan, AbuseIPDB, MalwareBazaar, Hunter, URLScan, HIBP, LeakRadar, Any.run, además
de Anthropic y OpenAI). Probar si parte de lo que dan esas APIs se puede sustituir
con las herramientas que ya traen las IAs (por ejemplo búsqueda o lectura web desde
el modelo), para necesitar menos claves y cuentas. Pendiente: ver para cada API qué
se perdería (datos propios, límites, fiabilidad) y qué coste tendría hacerlo con la IA.

---

## Usuarios, inicio de sesión y grupos de trabajo

**2026-10-26.** Generar inicio de sesión para usuarios, plantillas de inicio de
sesión, creación de grupos de trabajo y conectividad entre usuarios del mismo grupo.
Hoy la app no tiene ningún concepto de usuario: no hay cuentas, ni inicio de sesión,
ni permisos, y toda la base es común a quien acceda. Todo es nuevo.

Relacionadas: S3 (el token al abrir la app a la red quedaría sustituido por las
cuentas de usuario), el worker único de Uvicorn (varios usuarios a la vez se
encolan) y S16 (límites de gasto, que podrían ir por usuario o por grupo). Lo lleva Nacho
(ver «Reparto del equipo»).

---

## Agrupador no puede bajar de Opus — coste de `reindex-all`

**2026-09-28.** `POST /api/graph/reindex-all` (botón "Reindexar todo") ahora
reanaliza cada nota entera vía Agrupador (Opus, con thinking activado, 8000
tokens de salida) en vez de solo entidades con el `ai.extract_entities()` viejo
(Sonnet-4-6, sin thinking, 2000 tokens). Es la operación más cara de toda la
app en tokens, y escala con el número de notas.

Se probó bajar Agrupador a Sonnet (con y sin `fallbacks`) contra contenido
técnico real (Kerberoasting: Impacket/Hashcat/CrackMapExec) — **Sonnet rechazó
la tarea por completo** (`stop_reason: refusal`) mientras que Opus la resolvió
sin problema. Además, `claude-sonnet-5` **no admite el parámetro `fallbacks`**
en esta cuenta (`allowed_fallback_models: []`, confirmado por la API real) —
ni siquiera se le puede poner una red de seguridad.

**Decisión (2026-09-28): se queda en Opus.** Revisar en el futuro solo si
aparece un modelo intermedio (más barato que Opus) que no sufra este problema
de refusal con comandos de explotación reales — probarlo con el mismo
contenido de Kerberoasting antes de aplicarlo a producción.

---

## Ampliar Agrupador con clasificación de incidentes (INCIBE/ATT&CK/CSF/ISO/normativa)

**2026-09-25, sin terminar.** Hay una actualización planeada para que Agrupador
sepa clasificar y organizar *incidentes* de seguridad (no solo extraer tools/
comandos/CVEs/entidades de documentos), conectando varios marcos a la vez:

- **Taxonomía INCIBE** (10 clases + tipos de incidente, basada en RSIT).
- **MITRE ATT&CK** (15 tácticas, más allá de las técnicas puntuales que ya
  extrae hoy).
- **NIST CSF 2.0** (6 funciones, 22 categorías).
- **ISO/IEC 27002:2022** (93 controles).
- **Normativa**: GDPR (cuándo aplica y notificación a AEPD en 72h), LSSI-CE,
  NIS2 (si afecta a "operador esencial"), ENS (categoría BÁSICA/MEDIA/ALTA si
  es AAPP).

Material de entrenamiento ya preparado (en la raíz de `Agentes-CyberKB/`, no
dentro de `Editor/`, sin terminar — checklists sin marcar):
- `material_entrenamiento_agrupador.md` — la base de conocimiento (qué es
  cada marco, cómo conectan, 5 ejemplos reales).
- `prompt_entrenamiento_agrupador.md` — el prompt de instrucción base para
  esta capa de clasificación.
- `entrenamiento_capas_adicionales.md` — capa 4, ISO 27002 + normativa.
- `INICIO_RAPIDO_AGRUPADOR.md` — guía de cómo usar los tres anteriores para
  entrenar/validar al agente.

Pendiente: decidir cómo encaja esto con el Agrupador real que ya está
construido y en producción (`Editor/Agrupador/agrupador.py`) — si es una
ampliación del mismo esquema (`ESQUEMA`/`prompt.md`), un modo/endpoint
distinto, o un agente nuevo aparte. Ninguno de los 4 ficheros está
referenciado hoy desde `Editor/` ni desde el código real.

---

## Esquema de Agrupador sin categoría de "seguridad de la IA"

**2026-09-24.** Las 16 categorías fijas de Agrupador y las 14 tácticas MITRE
ATT&CK que extrae son del pentesting/red-team clásico. Existe un campo paralelo,
ya consolidado y con autoridades propias, que hoy no tiene representación en el
esquema — un documento sobre prompt injection o jailbreaks de un modelo, por
ejemplo, no tiene categoría ni técnica MITRE propia donde encajar bien.

Investigado a fondo (fuentes primarias), pero **sin decidir nada** — es
información para decidir más adelante si se amplía el esquema, no una
recomendación de hacerlo ya. (Aparte y ya resuelto: Cinéfilo/Escritor sí tienen
desde el 24-09 una categoría "Seguridad de la IA" en su propio filtro de "qué
cuenta como ciberseguridad" — eso es solo el filtro de entrada, no toca el
esquema fijo de 16 categorías/14 tácticas de Agrupador.)

Resumen de la investigación (el documento completo sigue en `INVESTIGACION_IA_CIBERSEGURIDAD.md`, con tabla OWASP LLM01–10 y las fuentes):
- **La IA y la ciberseguridad son tres relaciones distintas**, y cada una pediría
  un tratamiento distinto en el esquema: (1) IA como herramienta defensiva (SOC,
  priorización de alertas, detección de anomalías, respuesta automatizada); (2) IA
  como objetivo de ataque (asegurar los propios sistemas de IA); (3) IA como
  herramienta de ataque (phishing generado, deepfakes, malware polimórfico,
  identidades sintéticas).
- **OWASP Top 10 for LLM Applications** (genai.owasp.org/llm-top-10): LLM01 Prompt
  Injection, LLM02 Sensitive Information Disclosure, LLM03 Supply Chain, LLM04 Data
  and Model Poisoning, LLM05 Improper Output Handling, LLM06 Excessive Agency, LLM07
  System Prompt Leakage, LLM08 Vector and Embedding Weaknesses, LLM09
  Misinformation, LLM10 Unbounded Consumption.
- **MITRE ATLAS** (atlas.mitre.org): el equivalente de ATT&CK para sistemas de
  IA/ML, con su propia numeración — 16 tácticas y 84 técnicas (v5.1.0, nov. 2025);
  cubre evasión, envenenamiento, privacidad y abuso, y desde 2025 RAG, prompts
  maliciosos y cadena de suministro de IA. Hoy el Agrupador no lo soporta.
- **NIST AI RMF** (nist.gov/itl/ai-risk-management-framework): gestión de riesgo de
  sistemas de IA en cuatro funciones — Gobernar, Mapear, Medir, Gestionar.
- **IA como herramienta defensiva (SOC)**: priorización de alertas, detección de
  anomalías, enriquecimiento de threat intel, respuesta automatizada, caza de
  amenazas y priorización de vulnerabilidades (Fortinet).
- **IA como herramienta de ataque (datos de 2026)**: Microsoft (abril 2026) la
  describe ya como parte de la superficie de ataque, usada por actores estatales,
  cibercrimen y hacktivistas; IBM cifra en ~1 M$ el sobrecoste medio de una brecha
  "asistida por IA" (deepfakes y malware asistido como causas principales).
- Otras fuentes usadas: Microsoft Security Blog (abuso de IA por actores, abril
  2026), Fortinet (IA en ciberseguridad), CrowdStrike (qué es MITRE ATLAS).

---

## Textarea oculto del Editor (`#noteContent`) sigue mostrando markdown en crudo

**2026-10-20.** La tarjeta "Análisis IA" ya renderiza el resumen con títulos,
párrafos, listas y tablas (ver `Arreglado.md`). Lo único que sigue en crudo es el
`<textarea>` `#noteContent`, oculto a propósito y usado solo por `loadNote`/
`analyzeNote` para leer y escribir contenido. No hay nada visible que cambiar salvo
que el usuario decida mostrarlo; se deja anotado por si se decide.

---

## Pendientes que dependen de git (no se tocan hasta orden expresa)

Recogidos de la memoria del proyecto (`project_seguimiento_github_cyberkb`). Por
la regla "GitHub no se toca" no se han comprobado; estado a 2026-10-01:

- **Rama `cinefilo-limite-4h`** (commits `598ae5e` y `52f0b8f`): límite de Cinéfilo
  de 5400 → 14400 s y mensaje "Añade un texto con algo escrito al menos..." en
  Escritor. Quedó pendiente de PR/merge a `main`. Comprobar si ya se fusionó.
- **`.gitignore` más flojo:** el de 17Manu11 quitó las entradas de
  `DECISIONES_EDITOR.md` y `COMPARATIVA_MAIN_VS_AGENTES.md`, que el usuario decidió
  mantener solo locales (2026-09-26). Nunca llegaron a trackearse, pero un
  `git add -A` sin mirar podría subirlos. Volver a añadirlas al `.gitignore`
  cuando se autorice tocar git.
- **Todo lo hecho desde el 2026-10-15** (revisión de `layers/routers`, reintento
  de refusal, WHOIS, V1 del texto original, presentación del Escritor...) está
  solo en el disco local, sin commit ni push.

---

## Rendimiento: perfil del 2026-11-02 (partes de otros)

Al optimizar las partes de Adrián (ver `Arreglado.md`) el Perfilador encontró cuellos en
código de otros, que no se tocaron. Informe con cifras y método:
`Agentes-CyberKB/Rendimiento/Perfilador/informes/2026-11-02_perfil.md` (y el del
2026-10-17 en la misma carpeta).

- **Xelu — propagación al vault de Obsi (~1,2 s por guardado).** El `after_commit` que
  Obsi engancha a todas las sesiones reescribe el vault dentro de la petición de
  Agente-BBDD, y por cada fila cambiada `vault_lib.find_by_id` abre todos los `.md` de
  la carpeta: 4.471 aperturas en un guardado típico, 0,7 de 0,95 s en `cProfile`. Crece
  con filas × ficheros del vault (hoy 137). Propuesta: recorrer la carpeta una vez por
  pasada y construir un mapa `id → ruta`. Del informe anterior sigue `obsi.sync`, que es
  `async def` con trabajo síncrono (bloquea el servidor mientras sincroniza).
- **Nacho — `/api/export` con N+1:** 43 consultas con 13 notas (4 + 3 por nota);
  `selectinload` de `commands`, `cves` y `tools` lo deja en 7 (~2,4x, mismo JSON).
- **Nacho (o Xelu, si se queda con el asistente) — `claude_service` importa `anthropic`
  al arrancar:** 1,6 s de los 2,4 s de arranque. Importarlo dentro de las funciones lo
  quitaría; entonces también compensaría hacerlo en los agentes del Editor.
- **Manu — DNS síncrono en OSINT:** `dns_lookup`, `dmarc_spf`, `reverse_dns` y
  `email_verify` llaman a `dns.resolver.resolve` dentro de `async def`: mientras esperan,
  nadie más es atendido. Con `asyncio.to_thread` + `gather`, `dns_lookup` pasa de 2,1 s a
  0,3 s con 300 ms por consulta (medido el 2026-10-17). `ssl_cert` ya está como S10.

---

## Investigación de optimización de código (proyecto aparte, pausado)

De la memoria `project_research_optimizacion_codigo`. Informes en
`Agentes/reports/` y notas en `Agentes/research_notes/` (solo local). Base del
agente `Rendimiento/Perfilador/`. Pausado el 2026-10-17 en la ronda 20. Pendiente
al retomar: comprobar que existe el informe v21 y que `Resumen ejecutivo...` lo
cita; patrones de E/S en disco en Python (búfer, fsync, ficheros pequeños, listado
de directorios). Sin medir: páginas grandes (necesita `SeLockMemoryPrivilege`),
contadores hardware, AMD/Arm, AVX-512, N+1 contra un servidor real (PostgreSQL no
instalado; no instalar sin un "sí"), BOLT/Propeller y GCC. No reanudar los
microbenchmarks de bajo nivel salvo petición. "Harry" solo cierra si no se retira.

---

## Ideas descartadas, guardadas como referencia (Obsi y vault)

- **Plugin "Local REST API" / MCP de Obsidian** (`PATCH` por heading, bloque o
  frontmatter): se descartó porque exige Obsidian abierto en el momento de la
  llamada y Obsi corre en segundo plano. Solo reconsiderar si algún día hiciera
  falta parchear una sección de una nota en vez de reescribirla entera
  (`investigacion-conexion.md`).
- **"Agente 4" (Indexer de embeddings)**: descartado el 2026-09-26; la búsqueda
  semántica iría sobre SQLite (ver "Chat de la app" más arriba), no sobre el vault.
- **Plugin Smart Connections (Obsidian) y su servidor MCP**: hacen la búsqueda
  semántica sobre el vault sin código propio. No sirven para el chat de la app
  (lee SQLite, no el vault); solo valdrían para conectar un asistente EXTERNO
  (p. ej. Claude Desktop de una persona) al vault. *(Recuperada el 2026-10-25 como
  mejora en «Mejoras Carlos».)*
- **Vault dentro del repo de la app**, con la raíz del vault = raíz del repo
  (decidido 2026-09-26 porque el vault del compañero se creó solo para este
  proyecto). Si ese vault empezara a usarse para otras cosas, reconsiderar y aislar
  CyberKB en una subcarpeta. `.obsidian/` es config local de cada máquina y no debe
  compartirse.
- **Mockup**: de los tres avisos de entrega parcial solo se conserva el de
  Obsidian (decidido 2026-09-29); las variantes BBDD y "ambos" se descartaron.