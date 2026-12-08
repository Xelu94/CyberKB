---
id: nota-2
tipo: nota
fecha_actualizacion: 2026-12-08T12:16:33.992563
---

# Walkthrough HTB Vaccine: de FTP anónimo a root

**Categoría:** explotacion
**Subcategoría:** Walkthrough HTB Vaccine: FTP anónimo a root
**Tags:** #hack-the-box, #sql-injection, #escalada-privilegios, #ftp-anonimo, #cracking-hashes, #sudo, #reverse-shell, #pentesting
**Origen:** Apuntes_Vaccine.pdf

## Resumen

Este documento detalla la resolución completa de la máquina Vaccine de Hack The Box (Starting Point, nivel Easy), cubriendo todo el ciclo de ataque desde el reconocimiento hasta la escalada de privilegios a root. Sirve como caso práctico de pentesting que ilustra fallos comunes de configuración: FTP anónimo, cifrado débil, credenciales hardcodeadas, SQL injection y permisos sudo mal configurados.

## Reconocimiento y acceso inicial

El escaneo con `nmap -sC -sV` revela tres servicios expuestos: FTP (vsftpd 3.0.3) con login anónimo habilitado, SSH (OpenSSH 8.0) y un servidor web Apache 2.4.41 con panel de login. El acceso FTP anónimo permite descargar un archivo `backup.zip` protegido con contraseña.

## Cracking de credenciales

Se emplea `zip2john` para extraer el hash del ZIP y John the Ripper con el diccionario rockyou.txt para crackearlo, obteniendo la contraseña `741852963`. El contenido descomprimido (`index.php`) expone en texto plano el hash MD5 de la contraseña del administrador (`2cb42f8734ea607eefed3b70af13bbd3`), que se crackea con John, Hashcat o CrackStation. Esto evidencia malas prácticas: credenciales hardcodeadas en código fuente y uso de MD5, un algoritmo de hashing considerado inseguro para contraseñas.

## Explotación mediante SQL injection

Tras autenticarse en el panel web, se identifica un parámetro vulnerable a inyección SQL en `dashboard.php`. Usando `sqlmap` con la opción `--os-shell` se logra ejecución de comandos en el sistema operativo a través de la vulnerabilidad SQLi. Posteriormente se establece una reverse shell estable con `nc` y Python (`pty.spawn`) para facilitar la post-explotación, obteniendo acceso como el usuario `postgres` y la flag de usuario.

## Escalada de privilegios

La verificación de permisos con `sudo -l` muestra que `postgres` puede ejecutar `/bin/vi` como root sin contraseña (NOPASSWD). Aprovechando la función de vi para invocar un shell (`:!/bin/bash`), se obtiene una shell con privilegios de root, permitiendo leer la flag final. Se referencia GTFOBins como recurso para identificar binarios explotables vía sudo/SUID.

## Medidas y conclusiones

- Deshabilitar el acceso FTP anónimo cuando no sea estrictamente necesario.
- No almacenar contraseñas ni hashes débiles (MD5) en código fuente accesible.
- Sanear y parametrizar consultas SQL para prevenir inyección.
- Revisar y restringir las reglas de sudoers, evitando NOPASSWD en binarios con capacidad de escape a shell (ver GTFOBins).
- Validar periódicamente la configuración de permisos y servicios expuestos mediante escaneos de reconocimiento.

## Contenido

Este documento detalla la resolución completa de la máquina Vaccine de Hack The Box (Starting Point, nivel Easy), cubriendo todo el ciclo de ataque desde el reconocimiento hasta la escalada de privilegios a root. Sirve como caso práctico de pentesting que ilustra fallos comunes de configuración: FTP anónimo, cifrado débil, credenciales hardcodeadas, SQL injection y permisos sudo mal configurados.

## Reconocimiento y acceso inicial

El escaneo con `nmap -sC -sV` revela tres servicios expuestos: FTP (vsftpd 3.0.3) con login anónimo habilitado, SSH (OpenSSH 8.0) y un servidor web Apache 2.4.41 con panel de login. El acceso FTP anónimo permite descargar un archivo `backup.zip` protegido con contraseña.

## Cracking de credenciales

Se emplea `zip2john` para extraer el hash del ZIP y John the Ripper con el diccionario rockyou.txt para crackearlo, obteniendo la contraseña `741852963`. El contenido descomprimido (`index.php`) expone en texto plano el hash MD5 de la contraseña del administrador (`2cb42f8734ea607eefed3b70af13bbd3`), que se crackea con John, Hashcat o CrackStation. Esto evidencia malas prácticas: credenciales hardcodeadas en código fuente y uso de MD5, un algoritmo de hashing considerado inseguro para contraseñas.

## Explotación mediante SQL injection

Tras autenticarse en el panel web, se identifica un parámetro vulnerable a inyección SQL en `dashboard.php`. Usando `sqlmap` con la opción `--os-shell` se logra ejecución de comandos en el sistema operativo a través de la vulnerabilidad SQLi. Posteriormente se establece una reverse shell estable con `nc` y Python (`pty.spawn`) para facilitar la post-explotación, obteniendo acceso como el usuario `postgres` y la flag de usuario.

## Escalada de privilegios

La verificación de permisos con `sudo -l` muestra que `postgres` puede ejecutar `/bin/vi` como root sin contraseña (NOPASSWD). Aprovechando la función de vi para invocar un shell (`:!/bin/bash`), se obtiene una shell con privilegios de root, permitiendo leer la flag final. Se referencia GTFOBins como recurso para identificar binarios explotables vía sudo/SUID.

## Medidas y conclusiones

- Deshabilitar el acceso FTP anónimo cuando no sea estrictamente necesario.
- No almacenar contraseñas ni hashes débiles (MD5) en código fuente accesible.
- Sanear y parametrizar consultas SQL para prevenir inyección.
- Revisar y restringir las reglas de sudoers, evitando NOPASSWD en binarios con capacidad de escape a shell (ver GTFOBins).
- Validar periódicamente la configuración de permisos y servicios expuestos mediante escaneos de reconocimiento.

## Entidades relacionadas

[[nmap]]
[[sqlmap]]
[[John the Ripper]]
[[Hashcat]]
[[Netcat]]
[[Tecnica-MITRE-T1110.002]]
[[Tecnica-MITRE-T1190]]
[[Tecnica-MITRE-T1548.003]]
[[Tecnica-MITRE-T1552.001]]
[[Comando-363]]
[[Comando-364]]
[[Comando-365]]
[[Comando-366]]
[[Comando-367]]
