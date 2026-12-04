Transcripción — Jornadas Técnicas de Primavera, sala 2, sesión de las 11:30

[Música de entrada]

PRESENTADOR: Buenos días a todos, buenos días. ¿Se me oye bien al fondo? Perfecto. Bueno, pues muchísimas gracias por venir, sobre todo a los que habéis llegado desde fuera, que sé que hoy había atasco en la entrada de la ciudad. Antes de empezar, os recuerdo que el café está en el vestíbulo y que la comida será a las dos en la terraza, si el tiempo acompaña, que parece que sí.

Bueno, os presento a nuestra ponente. Laura Méndez Ortega es ingeniera de telecomunicaciones por la Universidad de Valladolid, tiene un máster en dirección de empresas y lleva quince años en el sector. Empezó en una operadora, luego pasó por consultoría y ahora dirige el equipo de seguridad de identidad de una aseguradora. Fuera del trabajo es una gran aficionada a la montaña, ha corrido cuatro maratones, la última en Sevilla, y tiene dos gatos que, según me ha dicho, son los verdaderos jefes de su casa. [Risas] Laura, cuando quieras.

[Aplausos]

PONENTE: Gracias, gracias. Qué vergüenza lo de los gatos. [Risas] Bueno, antes de nada, quiero agradecer a la organización la invitación y a todos vosotros que estéis aquí un jueves por la mañana. Y antes de entrar en materia, la organización me pide que os lea un mensaje de nuestro patrocinador.

Este evento es posible gracias a NubeAlta Hosting, el alojamiento web rápido y fiable para tu negocio. Servidores en España, atención al cliente en castellano y un veinte por ciento de descuento el primer año usando el código CHARLA20. Pasad por su stand en la planta baja, que regalan tazas.

Vale. Ahora sí. Hoy vengo a hablaros de los ataques de fatiga de MFA, lo que en inglés se llama «MFA fatigue» o «push bombing», y de por qué la autenticación multifactor por notificación push, tal y como la tienen configurada muchas organizaciones, ya no es suficiente.

La idea del ataque es muy sencilla. El atacante ya tiene la contraseña de la víctima: la ha comprado en un mercado de credenciales, la ha sacado de una filtración anterior o la ha conseguido con phishing. Lo único que le falta es el segundo factor. Si ese segundo factor es una notificación en el móvil en la que el usuario solo tiene que pulsar «Aprobar», el atacante simplemente intenta iniciar sesión una y otra vez. El usuario recibe diez, veinte, cincuenta notificaciones. A las tres de la mañana. Y en algún momento, por cansancio, por despiste o para que paren, pulsa «Aprobar».

En muchos casos el ataque se combina con ingeniería social. El atacante llama o escribe por mensajería haciéndose pasar por el servicio técnico: «Hola, somos de soporte, estamos teniendo un problema con tu cuenta, te van a llegar unas notificaciones, apruébalas para que podamos solucionarlo». Y funciona. Funciona mucho más de lo que nos gustaría.

Este no es un ataque teórico. En 2022 se publicaron varios incidentes muy conocidos en grandes empresas tecnológicas en los que el acceso inicial se consiguió exactamente así: credenciales válidas de un empleado o de un contratista, bombardeo de notificaciones y un contacto por mensajería haciéndose pasar por el departamento de TI. A partir de ahí, el atacante entró en la VPN, registró su propio dispositivo como segundo factor y se movió por la red interna.

¿Qué podemos hacer? Os cuento lo que hemos aplicado nosotros, por orden de impacto.

Primero, coincidencia de números, lo que llaman «number matching». En lugar de pulsar «Aprobar», el usuario tiene que escribir en el móvil un número de dos o tres dígitos que aparece en la pantalla donde está iniciando sesión. Si no está iniciando sesión, no tiene el número, y no puede aprobar por accidente. Solo con esto, los intentos de fatiga que vemos se quedan prácticamente en nada.

Segundo, contexto en la notificación. Que la notificación muestre la aplicación, la ubicación aproximada y el dispositivo desde el que se intenta acceder. Si estoy en Madrid y me pide aprobar un acceso desde otro país, lo voy a rechazar.

Tercero, límites y detección. Limitar el número de notificaciones que se pueden enviar en un periodo de tiempo y, muy importante, generar una alerta en el SOC cuando un usuario rechaza varias notificaciones seguidas. Varios rechazos consecutivos son un indicador clarísimo de que alguien tiene su contraseña. En ese momento hay que forzar el cambio de contraseña y revisar los accesos.

Cuarto, y es hacia donde hay que ir: métodos resistentes al phishing. Llaves de seguridad FIDO2, passkeys o WebAuthn ligadas al dispositivo. Con estos métodos no hay nada que aprobar: la autenticación está vinculada criptográficamente al dominio legítimo, así que ni el bombardeo ni una página falsa sirven. Nosotros empezamos por las cuentas privilegiadas y los administradores, que son las más valiosas, y luego extendimos al resto.

Quinto, acceso condicional. Políticas que exijan dispositivo gestionado, que bloqueen ubicaciones no esperadas y que pidan un factor más fuerte para operaciones sensibles, como registrar un nuevo dispositivo de autenticación. Porque una de las cosas que hace el atacante en cuanto entra es registrar su propio segundo factor, y eso hay que vigilarlo.

Y sexto, formación. Pero formación concreta: «si recibes una notificación que no has pedido, recházala y avisa a seguridad; nadie de soporte te pedirá nunca que apruebes una notificación». Una frase. Que se la sepa todo el mundo.

Bueno, se me está acabando el tiempo. ¿Alguna pregunta?

ASISTENTE 1: Sí, hola. ¿Qué pasa con los usuarios que no tienen móvil corporativo?

PONENTE: Buena pregunta. Para esos casos usamos llaves físicas FIDO2. Son baratas y, sinceramente, son más seguras que el móvil.

ASISTENTE 2: ¿Y cuánto tardasteis en desplegar el number matching?

PONENTE: Técnicamente, una tarde. Lo que lleva tiempo es la comunicación a los usuarios. Nosotros avisamos con dos semanas de antelación.

PRESENTADOR: Pues muchísimas gracias, Laura. Un aplauso. [Aplausos] Os recuerdo que a las doce y media tenemos la siguiente sesión en esta misma sala y que no os olvidéis de rellenar la encuesta de satisfacción con el código QR que tenéis en la acreditación. Y no os vayáis sin vuestra taza de NubeAlta. Muchas gracias a todos y buen provecho.

[Música de salida]
