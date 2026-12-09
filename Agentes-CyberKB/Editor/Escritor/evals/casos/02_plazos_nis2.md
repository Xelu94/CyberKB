# Guía práctica: notificación de incidentes bajo la Directiva NIS2

**Destinatarios:** comité de dirección, responsable de seguridad de la información (CISO), asesoría jurídica y equipo de respuesta a incidentes
**Versión:** 1.2

## Introducción

La Directiva (UE) 2022/2555, conocida como NIS2, sustituye a la Directiva NIS de 2016 y amplía de forma notable el número de sectores y entidades obligadas. Los Estados miembros debían transponerla a su ordenamiento antes del 17 de octubre de 2024. Esta guía resume las obligaciones de notificación de incidentes del artículo 23, que son las que más afectan a la operación diaria del equipo de seguridad, y su relación con otras obligaciones de la directiva.

## Quién está obligado

NIS2 distingue dos categorías de entidades:

- **Entidades esenciales:** pertenecen a sectores de alta criticidad del anexo I (energía, transporte, banca, infraestructuras del mercado financiero, sanidad, agua potable, aguas residuales, infraestructura digital, gestión de servicios TIC, administración pública y espacio) y superan, por regla general, los umbrales de mediana empresa.
- **Entidades importantes:** el resto de entidades de los sectores de los anexos I y II que superan los umbrales de tamaño, incluidos servicios postales, gestión de residuos, fabricación de productos químicos, alimentación, fabricación de determinados productos y proveedores digitales.

Ambas categorías tienen las mismas obligaciones de notificación. La diferencia está en el régimen de supervisión —proactivo para las esenciales, a posteriori para las importantes— y en la cuantía máxima de las sanciones.

## Qué es un incidente significativo

Solo se notifican los incidentes **significativos**. Un incidente lo es cuando:

- ha causado o puede causar una perturbación operativa grave de los servicios o pérdidas económicas para la entidad afectada, o
- ha afectado o puede afectar a otras personas físicas o jurídicas causando perjuicios materiales o inmateriales considerables.

La valoración debe hacerse con rapidez y documentarse. En caso de duda razonable, el criterio práctico de esta guía es notificar, porque el coste de una alerta temprana innecesaria es muy inferior al de un incumplimiento.

## Los plazos de notificación

El artículo 23 establece un esquema escalonado, con los plazos contados desde que la entidad **tiene conocimiento** del incidente significativo:

1. **Alerta temprana — sin demora indebida y, en todo caso, en un plazo de 24 horas.** Debe indicar si se sospecha que el incidente responde a una acción ilícita o malintencionada y si puede tener impacto transfronterizo. No exige un análisis completo.
2. **Notificación del incidente — sin demora indebida y, en todo caso, en un plazo de 72 horas.** Actualiza la alerta temprana e incluye una evaluación inicial del incidente, su gravedad e impacto y, cuando estén disponibles, los indicadores de compromiso.
3. **Informe intermedio — a petición del CSIRT o de la autoridad competente**, con las actualizaciones pertinentes de la situación.
4. **Informe final — a más tardar un mes después de la notificación del incidente.** Debe contener una descripción detallada del incidente, su gravedad e impacto, el tipo de amenaza o causa raíz que probablemente lo desencadenó, las medidas de mitigación aplicadas y en curso y, en su caso, el impacto transfronterizo.
5. **Informe de situación:** si el incidente sigue en curso cuando vence el plazo del informe final, se presenta un informe de situación en ese momento y el informe final en el plazo de un mes desde que se haya gestionado el incidente.

Las notificaciones se dirigen al CSIRT de referencia o, cuando proceda, a la autoridad competente designada por cada Estado miembro.

## Comunicación a los destinatarios del servicio

Además de la notificación a las autoridades, la entidad debe comunicar sin demora indebida a los destinatarios de sus servicios los incidentes significativos que puedan afectar a la prestación. Cuando exista una amenaza significativa, también debe informar a los destinatarios potencialmente afectados de las medidas que pueden adoptar en respuesta.

## Relación con el RGPD

Un mismo incidente puede activar a la vez NIS2 y el Reglamento General de Protección de Datos. Si hay una violación de datos personales, el artículo 33 del RGPD exige notificar a la autoridad de control en un plazo de 72 horas. Son obligaciones independientes, con destinatarios distintos, y una no sustituye a la otra. El equipo de respuesta debe tener preparados ambos circuitos.

## Responsabilidad de la dirección

El artículo 20 obliga a los órganos de dirección a aprobar las medidas de gestión de riesgos de ciberseguridad, supervisar su aplicación y recibir formación. Los miembros de la dirección pueden ser considerados responsables de los incumplimientos. Las medidas mínimas del artículo 21 incluyen políticas de análisis de riesgos, gestión de incidentes, continuidad de negocio y gestión de crisis, seguridad de la cadena de suministro, gestión de vulnerabilidades, criptografía, control de acceso, autenticación multifactor y formación.

## Sanciones

- **Entidades esenciales:** multas de hasta 10 000 000 euros o de hasta el 2 % del volumen de negocios anual mundial total del ejercicio anterior, si esta cifra es superior.
- **Entidades importantes:** multas de hasta 7 000 000 euros o de hasta el 1,4 % del volumen de negocios anual mundial total, si esta cifra es superior.

## Recomendaciones operativas

- Designar un responsable de notificación con suplente disponible las 24 horas, incluidos fines de semana.
- Preparar plantillas de alerta temprana, notificación e informe final con los campos que exige el artículo 23.
- Definir criterios internos y medibles de «incidente significativo» para no improvisar la valoración.
- Registrar la hora exacta en que se tuvo conocimiento del incidente, porque marca el inicio de todos los plazos.
- Ensayar el circuito completo al menos una vez al año en un ejercicio de simulación.
