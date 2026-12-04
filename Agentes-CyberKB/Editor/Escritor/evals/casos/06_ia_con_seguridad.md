# Guía interna: seguridad del asistente corporativo basado en LLM

**Ámbito:** asistente conversacional interno conectado a la intranet, al gestor documental y al sistema de tickets
**Responsable:** Oficina de Seguridad de la Información

## 1. Por qué esta guía

La organización va a desplegar un asistente basado en un gran modelo de lenguaje (LLM) que responde preguntas de los empleados usando documentos internos mediante recuperación aumentada (RAG) y que puede ejecutar acciones limitadas, como abrir tickets o consultar el estado de un pedido. Un asistente así amplía la superficie de ataque: recibe texto no confiable, accede a datos sensibles y tiene capacidad de actuar. Esta guía fija los controles mínimos antes de su puesta en producción, tomando como referencia el OWASP Top 10 para aplicaciones LLM, edición 2025.

## 2. La amenaza principal: inyección de prompt

La inyección de prompt (LLM01) ocurre cuando un texto introducido en el modelo altera su comportamiento previsto. El modelo no distingue de forma fiable entre las instrucciones del sistema y los datos que procesa: para él todo es texto.

Hay dos variantes:

- **Directa:** el propio usuario escribe instrucciones para saltarse las reglas, por ejemplo pidiendo al asistente que ignore sus instrucciones y revele información restringida.
- **Indirecta:** las instrucciones maliciosas están escondidas en un contenido que el asistente procesa: un documento del gestor documental, una página web, un correo o la descripción de un ticket. El usuario legítimo ni siquiera las ve. Un atacante que pueda escribir en cualquiera de esas fuentes puede intentar manipular al asistente de todos los usuarios que las consulten.

La inyección indirecta es especialmente peligrosa en este despliegue, porque el asistente lee documentos que pueden haber sido subidos por proveedores o terceros.

No existe hoy una defensa completa contra la inyección de prompt. Por eso el enfoque de esta guía es limitar el daño posible aunque la inyección tenga éxito.

## 3. Resto de riesgos relevantes del OWASP Top 10 para LLM

- **LLM02 — Divulgación de información sensible:** el asistente puede revelar datos personales, credenciales o información confidencial presentes en los documentos indexados o en el historial.
- **LLM03 — Cadena de suministro:** modelos, bibliotecas o complementos de terceros comprometidos o con vulnerabilidades.
- **LLM04 — Envenenamiento de datos y del modelo:** contenido manipulado en los datos de ajuste o en la base documental para sesgar las respuestas.
- **LLM05 — Gestión inadecuada de la salida:** usar la respuesta del modelo sin validar, por ejemplo insertándola en una página web (riesgo de XSS) o en una consulta a base de datos.
- **LLM06 — Agencia excesiva:** dar al asistente más permisos, herramientas o autonomía de los necesarios.
- **LLM07 — Fuga del prompt del sistema:** exposición de las instrucciones internas, que no deben contener secretos.
- **LLM08 — Debilidades en vectores y embeddings:** acceso indebido a fragmentos de documentos a través de la base vectorial del RAG.
- **LLM09 — Desinformación:** respuestas incorrectas presentadas con seguridad, que el usuario puede tomar como ciertas.
- **LLM10 — Consumo no acotado:** peticiones masivas o muy largas que disparan costes o degradan el servicio.

## 4. Controles obligatorios

### 4.1 Permisos y agencia

- El asistente actúa **con los permisos del usuario que lo usa**, nunca con una cuenta de servicio con acceso global. Si el usuario no puede leer un documento, el asistente tampoco.
- Las herramientas disponibles se limitan a las imprescindibles: consultar estado de pedidos y abrir tickets. No podrá enviar correos, borrar registros ni modificar permisos.
- Toda acción con efectos (abrir un ticket, modificar un dato) requiere **confirmación explícita del usuario** en la interfaz.

### 4.2 Datos y RAG

- La base vectorial aplica el mismo control de acceso que el gestor documental, filtrando los fragmentos por los permisos del usuario antes de entregarlos al modelo.
- Los documentos clasificados como confidenciales o que contengan datos personales de categoría especial quedan excluidos del índice.
- Se registra la procedencia de cada fragmento para poder citarlo y auditarlo.

### 4.3 Entradas y salidas

- El contenido recuperado se marca en el prompt como datos no confiables, separado de las instrucciones del sistema.
- La salida del modelo se trata siempre como no confiable: se escapa antes de mostrarse en la web y nunca se ejecuta como código o consulta.
- El prompt del sistema no contiene credenciales, URLs internas sensibles ni lógica de autorización.

### 4.4 Monitorización y límites

- Se registran prompts, fragmentos recuperados, herramientas invocadas y respuestas, con retención de 90 días y acceso restringido al SOC.
- Se aplican límites de longitud por petición y de número de peticiones por usuario y minuto.
- El SOC dispone de alertas para patrones de inyección conocidos y para picos de uso anómalos.

## 5. Pruebas antes de producción

Antes del despliegue se realizará un ejercicio de red teaming del asistente que incluya, como mínimo, inyección directa e indirecta mediante documentos preparados, intentos de extracción del prompt del sistema, intentos de acceder a documentos sin permiso a través del RAG y abuso de las herramientas. Los hallazgos críticos deberán corregirse antes de la puesta en producción, y el ejercicio se repetirá con cada cambio relevante de modelo, herramientas o fuentes de datos.

## 6. Responsabilidades

- **Equipo de producto:** implementar los controles y mantener el inventario de herramientas y fuentes.
- **Oficina de Seguridad:** aprobar el despliegue, coordinar el red teaming y revisar los registros.
- **Usuarios:** verificar las respuestas antes de usarlas en decisiones y notificar comportamientos extraños del asistente.
