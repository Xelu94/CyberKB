# Política de gestión de parches

**Código:** POL-SEG-009 · **Versión:** 2.0

## Objetivo

Esta política fija cómo y en qué plazos se aplican las actualizaciones de seguridad en los sistemas de la organización. Su finalidad es reducir el tiempo durante el cual una vulnerabilidad conocida puede ser aprovechada por un atacante. Una parte importante de las intrusiones explota fallos para los que ya existía un parche publicado.

## Alcance

Se aplica a servidores, puestos de trabajo, dispositivos móviles corporativos, equipos de red, aplicaciones de negocio y componentes de terceros incluidos en el software desarrollado internamente.

## Inventario

No se puede parchear lo que no se conoce. Todo activo debe figurar en el inventario corporativo con su sistema operativo, su versión, su responsable y su nivel de exposición. Los equipos que aparezcan en la red sin estar inventariados se bloquearán hasta su registro.

## Clasificación y plazos

Cada vulnerabilidad se clasifica según su puntuación CVSS, ajustada por dos factores: si el activo está expuesto a internet y si la vulnerabilidad figura en el catálogo KEV de vulnerabilidades explotadas conocidas.

- **Crítica (CVSS 9.0–10.0) o incluida en KEV:** parche en un máximo de 72 horas en sistemas expuestos y de 7 días en sistemas internos.
- **Alta (CVSS 7.0–8.9):** 14 días.
- **Media (CVSS 4.0–6.9):** 30 días.
- **Baja (CVSS inferior a 4.0):** en el siguiente ciclo mensual de mantenimiento.

Los plazos cuentan desde la publicación del parche por el fabricante.

## Proceso

1. El equipo de seguridad revisa a diario los avisos de fabricantes y del CERT de referencia.
2. Las actualizaciones se prueban primero en un grupo piloto de sistemas representativos.
3. Si no hay incidencias en 48 horas, se despliegan al resto mediante la herramienta de gestión centralizada.
4. Se verifica la instalación con un escaneo de vulnerabilidades posterior.

Las vulnerabilidades críticas incluidas en KEV pueden saltarse la fase piloto si el responsable de seguridad lo autoriza por escrito.

## Ventanas de mantenimiento y reinicios

Los servidores se actualizan en la ventana semanal de los martes por la noche. Los puestos de trabajo instalan las actualizaciones en segundo plano y el usuario dispone de un máximo de 48 horas para reiniciar; pasado ese plazo, el reinicio se fuerza fuera del horario laboral.

## Software de terceros y dependencias

Los navegadores, lectores de PDF, clientes de videoconferencia y entornos de ejecución como Java se tratan con los mismos plazos que el sistema operativo. En el software propio, las dependencias se revisan en cada compilación con una herramienta de análisis de composición y se actualizan según la misma clasificación.

## Equipos de red y firmware

Los cortafuegos, conmutadores, puntos de acceso inalámbrico y concentradores VPN se actualizan con los mismos plazos que los servidores. Antes de cada actualización se guarda una copia de la configuración del equipo. El firmware de servidores, impresoras y cámaras de seguridad se revisa al menos cada trimestre, porque estos dispositivos suelen quedar fuera de las herramientas de gestión centralizada.

## Sistemas industriales

Los sistemas de control de las plantas no se actualizan automáticamente. Cada parche se valida con el fabricante del sistema de control y se aplica en las paradas programadas de producción. Mientras tanto, estos sistemas permanecen en una red separada sin acceso directo a internet.

## Comunicación a los usuarios

Las actualizaciones que requieran una acción del usuario o provoquen cortes de servicio se anuncian por correo con al menos tres días laborables de antelación, salvo las de severidad crítica, que pueden aplicarse con aviso el mismo día.

## Excepciones

Cuando un sistema no pueda actualizarse en plazo, por incompatibilidad o por ser un sistema heredado sin soporte, el responsable del servicio solicitará una excepción documentada. La excepción debe incluir medidas compensatorias, como aislamiento de red o reglas específicas en el cortafuegos, y tiene una validez máxima de 90 días, renovable tras revisión.

## Responsabilidades

- **Equipo de sistemas:** desplegar los parches y mantener la herramienta de gestión.
- **Equipo de seguridad:** clasificar las vulnerabilidades y verificar su corrección.
- **Responsables de servicio:** aprobar las ventanas y gestionar las excepciones.

## Incumplimiento

Los sistemas que acumulen parches críticos fuera de plazo sin excepción aprobada podrán ser desconectados de la red por decisión del responsable de seguridad.

## Indicadores

Se informa mensualmente al comité de seguridad del porcentaje de parches críticos aplicados en plazo, el número de excepciones activas y el tiempo medio de aplicación por nivel de severidad.
