# Plan de respuesta a incidentes de seguridad de la información

**Organización:** Logística Meridiana, S.L.
**Código:** PL-SEG-001 · **Versión:** 3.1
**Propietario:** responsable de seguridad de la información (CISO)
**Aprobado por:** comité de dirección

## 1. Propósito y alcance

Este plan establece cómo la organización prepara, detecta, analiza, contiene, erradica y se recupera de los incidentes de seguridad de la información, y cómo aprende de ellos. Se inspira en el ciclo de vida de la gestión de incidentes descrito por el NIST en su publicación SP 800-61 y en las funciones Detectar, Responder y Recuperar del NIST Cybersecurity Framework 2.0.

Se aplica a todos los sistemas de información, redes, servicios en la nube, aplicaciones de terceros y datos tratados por la organización o en su nombre, en todas sus sedes y almacenes, así como a todo el personal propio y externo con acceso a ellos.

Se entiende por **incidente de seguridad** cualquier evento que compromete o puede comprometer de forma real la confidencialidad, la integridad o la disponibilidad de la información o de los sistemas, o que supone una violación de las políticas de seguridad. Un **evento** es cualquier suceso observable; solo una parte de los eventos se convierte en incidente tras su análisis.

## 2. Organización y roles

### 2.1 Equipo de respuesta a incidentes (CSIRT interno)

- **Gestor del incidente:** dirige la respuesta, toma las decisiones operativas, coordina a los participantes y mantiene la cronología. En incidentes S1 y S2 este rol lo asume el CISO o su suplente.
- **Analistas de seguridad:** investigan el alcance, analizan registros y evidencias y proponen medidas de contención y erradicación. Proceden del SOC interno y, cuando se requiera, del proveedor de respuesta externo contratado.
- **Administradores de sistemas y red:** ejecutan las acciones técnicas de aislamiento, bloqueo, restauración y reconstrucción.
- **Responsable de comunicación:** prepara los mensajes internos y externos, siempre aprobados por el gestor del incidente y por dirección.
- **Asesoría jurídica:** valora las obligaciones legales y contractuales, las relaciones con autoridades y la preservación de evidencias con validez judicial.
- **Delegado de protección de datos (DPO):** valora si el incidente constituye una violación de datos personales y coordina las notificaciones previstas en el RGPD.
- **Responsables de negocio:** valoran el impacto operativo y deciden sobre la prioridad de recuperación de sus servicios.

### 2.2 Comité de crisis

En incidentes de severidad S1 se constituye el comité de crisis, formado por el consejero delegado, el director de operaciones, el director financiero, el CISO, el responsable de comunicación y la asesoría jurídica. El comité decide sobre la parada de servicios, la comunicación pública, la relación con clientes clave y, en su caso, la activación del plan de continuidad de negocio.

### 2.3 Disponibilidad

El gestor del incidente y al menos un analista deben estar localizables las 24 horas, los 365 días del año. El calendario de guardias se publica mensualmente y cada guardia dispone de un teléfono corporativo y de acceso remoto seguro a las herramientas de respuesta.

## 3. Clasificación de severidad

| Nivel | Criterios | Tiempo de respuesta inicial | Escalado |
|---|---|---|---|
| **S1 — Crítico** | Parada de servicios críticos, ransomware, compromiso del directorio activo, exfiltración confirmada de datos sensibles | 15 minutos | CISO y comité de crisis inmediatamente |
| **S2 — Alto** | Compromiso confirmado de un sistema o cuenta privilegiada, sin impacto masivo todavía | 1 hora | CISO en 1 hora |
| **S3 — Medio** | Compromiso de una cuenta o equipo no privilegiado, malware contenido por el EDR | 4 horas | Responsable del SOC |
| **S4 — Bajo** | Intentos fallidos, phishing notificado sin interacción, escaneos | 1 día laborable | Sin escalado |

La severidad se revisa durante todo el incidente y puede subir o bajar a medida que se conoce su alcance. En caso de duda se asigna el nivel superior.

## 4. Fase de preparación

La preparación determina la eficacia del resto de fases. La organización mantiene:

- Un inventario actualizado de activos, con su criticidad y su responsable.
- Registros centralizados en el SIEM con una retención mínima de 12 meses para los sistemas críticos, sincronizados por NTP para que las marcas de tiempo sean comparables.
- Un EDR desplegado en todos los servidores y puestos, con capacidad de aislamiento remoto.
- Copias de seguridad inmutables de los sistemas críticos, probadas trimestralmente.
- Un kit de respuesta con herramientas forenses, discos externos cifrados para la adquisición de evidencias y formularios de cadena de custodia.
- Canales de comunicación alternativos, fuera de la infraestructura corporativa, para el caso de que el correo o la mensajería estén comprometidos.
- Un contrato de respuesta con un proveedor externo especializado, con tiempo de intervención garantizado de 4 horas.
- Playbooks para los escenarios más probables, descritos en el apartado 10.
- Un ejercicio de simulación anual con dirección y al menos dos ejercicios técnicos al año.

## 5. Fase de detección y análisis

### 5.1 Fuentes de detección

Los incidentes pueden detectarse a través de alertas del SIEM y del EDR, avisos de usuarios mediante el buzón de seguridad o el botón de notificación del correo, avisos de proveedores, clientes, autoridades o CERT, e información de inteligencia de amenazas.

### 5.2 Registro

Todo posible incidente se registra en la herramienta de tickets de seguridad con, al menos: fecha y hora de detección, fuente, descripción inicial, sistemas y usuarios afectados, severidad preliminar y analista asignado. La hora en que la organización tiene conocimiento del incidente se anota con precisión, porque marca el inicio de los plazos legales de notificación.

### 5.3 Análisis

El analista confirma si el evento es un incidente real o un falso positivo, determina su alcance y vector de entrada, identifica los indicadores de compromiso y las técnicas empleadas, mapeándolas cuando sea posible con MITRE ATT&CK, y valora el impacto sobre la confidencialidad, integridad y disponibilidad.

### 5.4 Evidencias y cadena de custodia

Antes de cualquier acción que altere un sistema, se preservan las evidencias siguiendo el orden de volatilidad: primero la memoria RAM y las conexiones de red activas, después el disco y por último los registros remotos y las copias. Cada evidencia se identifica, se calcula su hash SHA-256, se documenta quién la obtuvo, cuándo y cómo, y se registra cada transferencia en el formulario de cadena de custodia. Las evidencias se almacenan cifradas y con acceso restringido al equipo de respuesta y a la asesoría jurídica.

## 6. Fase de contención

El objetivo es limitar el daño y evitar la propagación sin destruir evidencias. Se distinguen:

- **Contención a corto plazo:** aislamiento de equipos mediante el EDR, bloqueo de cuentas comprometidas, revocación de sesiones y tokens, bloqueo de direcciones IP y dominios maliciosos en el cortafuegos y el proxy, y desconexión de segmentos de red si es necesario.
- **Contención a largo plazo:** medidas temporales que permitan mantener la operación mientras se prepara la erradicación, como reglas de cortafuegos adicionales, cambios de credenciales privilegiadas o el traslado de servicios a sistemas limpios.

Las decisiones de contención que afecten a servicios de negocio, como apagar el sistema de gestión de almacenes, las toma el gestor del incidente junto con el responsable de negocio, y en S1, el comité de crisis.

## 7. Fase de erradicación

Una vez contenido el incidente se elimina la causa y cualquier rastro del atacante: eliminación de malware y mecanismos de persistencia, como tareas programadas, servicios, claves de registro, cuentas creadas por el atacante o aplicaciones OAuth no autorizadas; corrección de la vulnerabilidad o configuración explotada; restablecimiento de todas las credenciales potencialmente expuestas, incluidas las cuentas de servicio y, si el directorio activo estuvo comprometido, el doble restablecimiento de la cuenta KRBTGT; y reconstrucción desde imágenes limpias de los sistemas cuya integridad no pueda garantizarse.

## 8. Fase de recuperación

Los servicios se restauran de forma progresiva y priorizada según el plan de continuidad, empezando por los servicios de identidad y después por los críticos de negocio: gestión de almacenes, planificación de transporte y facturación. Antes de reconectar un sistema se verifica que está libre de compromiso, que la vulnerabilidad está corregida y que la monitorización está activa. Durante al menos 30 días tras la recuperación se aplica una vigilancia reforzada sobre los sistemas afectados para detectar cualquier reaparición del atacante.

## 9. Fase posterior al incidente

En un plazo de 10 días laborables desde el cierre de cada incidente S1 o S2 se celebra una reunión de lecciones aprendidas, sin búsqueda de culpables, que responde a estas preguntas: qué ocurrió y cuándo, qué funcionó bien, qué falló o se retrasó, qué información faltó y qué cambios deben hacerse en controles, procedimientos y formación. El informe resultante incluye un plan de acción con responsables y fechas, cuyo seguimiento hace el comité de seguridad.

## 10. Playbooks específicos

### 10.1 Ransomware

Aislar inmediatamente los equipos afectados sin apagarlos, para conservar la memoria; desactivar las conexiones VPN y de proveedores; proteger las copias de seguridad desconectando la plataforma de copias de la red; constituir el comité de crisis; no contactar con los atacantes ni pagar rescates sin decisión expresa del comité de dirección y asesoramiento jurídico; identificar el punto de restauración anterior al acceso inicial.

### 10.2 Compromiso del correo empresarial (BEC)

Revocar sesiones y restablecer la contraseña de la cuenta afectada; revisar y eliminar reglas de buzón y reenvíos creados por el atacante; revisar métodos de MFA y aplicaciones con consentimiento; identificar los correos enviados desde la cuenta durante el periodo de compromiso; avisar a clientes y proveedores afectados; contactar con el banco de inmediato si hubo pagos desviados, porque las primeras horas son decisivas para recuperar fondos.

### 10.3 Fuga de datos

Identificar qué datos han salido, en qué volumen y a quién afectan; implicar al DPO desde el primer momento; cortar el canal de exfiltración; preservar los registros que permitan reconstruir el alcance; valorar las obligaciones de notificación.

## 11. Notificaciones obligatorias

- **RGPD:** si hay una violación de datos personales que suponga un riesgo para los derechos y libertades de las personas, notificación a la Agencia Española de Protección de Datos en un plazo de 72 horas desde que se tuvo conocimiento. Si el riesgo es alto, comunicación también a los afectados sin dilación indebida.
- **NIS2:** como entidad incluida en el sector transporte, ante un incidente significativo, alerta temprana al CSIRT de referencia en un plazo de 24 horas, notificación del incidente en 72 horas e informe final en el plazo de un mes desde la notificación.
- **Contratos:** los contratos con varios clientes de gran cuenta exigen notificarles en 24 horas cualquier incidente que afecte a sus datos o a sus envíos.
- **Fuerzas de seguridad:** denuncia en los casos de delito, coordinada por la asesoría jurídica.

## 12. Métricas

El CISO informa trimestralmente al comité de dirección de: número de incidentes por severidad y tipo, tiempo medio de detección (MTTD), tiempo medio de respuesta inicial, tiempo medio de contención y de resolución (MTTR), porcentaje de incidentes notificados en plazo y estado de las acciones derivadas de las lecciones aprendidas.

## 13. Revisión del plan

Este plan se revisa al menos una vez al año, después de cada incidente S1 y cuando haya cambios relevantes en la organización, la infraestructura o la normativa aplicable.
