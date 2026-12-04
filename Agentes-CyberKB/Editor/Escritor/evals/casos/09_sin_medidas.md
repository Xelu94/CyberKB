# Análisis de la campaña de phishing «Factura Pendiente» detectada en el último trimestre

**Elaborado por:** equipo de inteligencia de amenazas
**Periodo analizado:** del 3 de julio al 29 de septiembre
**Tipo de documento:** informe descriptivo

## Objeto del informe

Este documento describe la campaña de phishing denominada internamente «Factura Pendiente», detectada contra buzones de la organización durante el tercer trimestre. Su finalidad es exclusivamente descriptiva: recoge la cronología, los señuelos empleados, la infraestructura observada, el comportamiento de los usuarios y la técnica de robo de credenciales. No incluye valoración de controles ni propuestas de actuación, que se tratarán en un documento separado.

## Cronología

- **3 de julio:** primeros correos recibidos, en un volumen bajo de unos 40 mensajes diarios dirigidos al departamento de administración.
- **17 de julio:** el volumen sube a unos 300 mensajes diarios y la campaña se extiende a compras, logística y recursos humanos.
- **2 de agosto:** cambio de señuelo. Se abandona la factura y se pasa a una supuesta notificación de entrega de paquetería.
- **21 de agosto:** pico de la campaña, con 1.020 mensajes en un solo día.
- **9 de septiembre:** aparece una tercera variante que suplanta un aviso de caducidad de contraseña del correo corporativo.
- **29 de septiembre:** último correo observado de la campaña.

En total se contabilizaron 12.480 correos asociados a la campaña, de los cuales 1.240 llegaron a la bandeja de entrada de los usuarios; el resto fue retenido por el filtrado.

## Señuelos

Se identificaron tres familias de señuelos:

1. **Factura pendiente:** correo en español correcto, con el logotipo de un proveedor real de material de oficina y el asunto «Factura pendiente de pago – vencimiento hoy». Incluía un enlace a un supuesto portal de facturación.
2. **Entrega de paquetería:** mensaje breve que avisaba de un paquete retenido por falta de pago de 1,99 euros en concepto de aduanas, con un enlace para «reprogramar la entrega».
3. **Caducidad de contraseña:** aviso con el formato visual del correo corporativo que indicaba que la contraseña caducaba en 24 horas y ofrecía un botón para «mantener la contraseña actual».

Los tres señuelos compartían el uso de urgencia temporal como elemento de presión y estaban redactados sin errores ortográficos relevantes, a diferencia de campañas anteriores.

## Infraestructura

La campaña empleó 23 dominios distintos, registrados entre una y tres semanas antes de su uso. La mayoría imitaba el nombre de los proveedores suplantados mediante cambios mínimos de caracteres (typosquatting), por ejemplo `facturas-proveedor-oficina.example` o `entregas-paqueteria24.example`. Los dominios utilizaban certificados TLS válidos emitidos de forma gratuita, por lo que los navegadores mostraban el candado de conexión segura.

Los correos se enviaron desde cuentas legítimas de terceros previamente comprometidas, lo que permitía que superaran las comprobaciones SPF y DKIM del dominio remitente. Las páginas de destino estaban alojadas en servicios de alojamiento en la nube y cambiaban de dirección cada dos o tres días.

## Técnica de robo de credenciales

Las páginas de destino de la tercera variante no eran simples formularios falsos. Funcionaban como un proxy inverso entre el usuario y el servicio de correo real, la técnica conocida como adversario en el medio (AiTM). El usuario veía la página auténtica de inicio de sesión, introducía su usuario y contraseña, completaba el segundo factor y accedía con normalidad a su buzón. Mientras tanto, el proxy capturaba la cookie de sesión resultante, lo que permitía al atacante reutilizar la sesión sin necesidad de volver a autenticarse.

Las dos primeras variantes, en cambio, usaban formularios estáticos que solo capturaban usuario y contraseña.

## Comportamiento de los usuarios

De los 1.240 correos que llegaron a las bandejas de entrada:

- 37 usuarios hicieron clic en el enlace.
- 11 introdujeron algún dato en la página de destino.
- 6 completaron el proceso completo de inicio de sesión en la página AiTM, incluido el segundo factor.
- 214 usuarios notificaron el correo como sospechoso mediante el botón de aviso del cliente de correo.

El primer aviso de un usuario se produjo, de media, 19 minutos después de la llegada de cada oleada. Los departamentos con mayor tasa de clic fueron logística y compras.

## Actividad posterior observada

En las seis cuentas cuya sesión fue capturada se observó acceso desde direcciones IP de servicios de alojamiento en el extranjero entre 20 minutos y 4 horas después del robo. En cuatro de ellas el atacante creó una regla de buzón que movía a una carpeta oculta los mensajes que contenían las palabras «factura», «pago» y «transferencia». En dos cuentas se envió desde el buzón comprometido una nueva oleada de correos de phishing a contactos externos.

No se observaron accesos a otros sistemas corporativos distintos del correo ni intentos de movimiento lateral.

## Atribución

Los patrones de infraestructura, los horarios de actividad y la estructura de los kits de phishing son coherentes con un kit AiTM comercializado como servicio en foros clandestinos, utilizado por varios actores con motivación económica. No es posible atribuir la campaña a un actor concreto con la información disponible.
