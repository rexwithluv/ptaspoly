# Privacidad: guía práctica (RGPD)

> Orientativo, no es asesoría legal. Aunque sea un juego entre amigas, guardas emails y datos de cuentas reales, así que conviene cumplir lo básico.

## Registro de actividades de tratamiento (resumen)

| Campo | Contenido |
|---|---|
| Responsable | La persona que administra la instancia (`PTASPOLY_DATA_CONTROLLER`) · contacto `PTASPOLY_PRIVACY_CONTACT` |
| Finalidad | Prestar el juego: cuentas, partidas, avisos, recordatorios, seguridad de las cuentas |
| Base legal | Ejecución del servicio (6.1.b). Consentimiento para los avisos push (6.1.a). Interés legítimo para seguridad, antiabuso, denuncias, buzón y recordatorios (6.1.f) |
| Categorías de interesadas | Quien tiene cuenta y quien pide acceso |
| Datos | Email, hash de la contraseña, nombre visible, ficha, color, idioma, partidas y jugadas, chat con imágenes, amistades y bloqueos, denuncias, buzón, logros, solicitudes de acceso, suscripciones push, sesiones (navegador + IP truncada), registro de seguridad |
| Destinatarios / encargados | Proveedor del VPS, proveedor SMTP, servicios push de Apple, Google y Mozilla (contenido cifrado de extremo a extremo) |
| Transferencias internacionales | Posibles a través de los servicios push y del SMTP si están fuera del EEE. Revisa las garantías de tu proveedor |
| Plazos | Cuenta: hasta que se borra. Sesiones: 60 días sin uso. Registro de seguridad: 90 días. Avisos enviados: 30 días. Denuncias ya revisadas: 365 días (`PTASPOLY_RETENTION_REPORT_DAYS`). Mensajes del buzón ya contestados o archivados: 365 días (`PTASPOLY_RETENTION_FEEDBACK_DAYS`). Enlaces de un uso: hasta que caducan. Copias de seguridad: 14 nocturnas y 5 `pre-release`. El detalle completo está en `config/legal/es/privacy.md` |
| Medidas | Ver [SECURITY.md](SECURITY.md) |

## Derechos de las usuarias

- **Acceso y portabilidad:** Perfil → «Descargar mis datos» (JSON).
- **Rectificación:** Perfil (nombre, correo, idioma…).
- **Supresión:** Perfil → «Borrar mi cuenta». Hace lo siguiente:
  1. Abandona las partidas en curso (bancarrota a la banca) y sale de las salas de espera.
  2. Anonimiza sus plazas en las partidas compartidas («Cuenta borrada»).
  3. Borra sesiones, suscripciones, preferencias, tokens, avisos, aceptaciones legales, amistades, buzón, su solicitud de acceso, el texto e imágenes del chat, las notas de sus intercambios, el registro de seguridad y la propia cuenta.
  4. Las denuncias que hizo quedan sin firmar, y las que había sobre ella pierden el texto del mensaje denunciado.
- **Otras peticiones** (oposición, limitación…): por email al contacto. Tienes un mes para responder.

## Cambiar los textos legales

1. Edita `config/legal/{es,gl}/*.md`.
2. Si el cambio es relevante, sube la versión en `config/legal/versions.yaml` y la fecha de «Última actualización». Al entrar, cada usuaria verá un aviso para aceptar la nueva versión, y esa aceptación queda registrada en `legal_acceptances`.
3. Los textos van dentro de la imagen: se publican con la siguiente versión, junto al código que describen. Los plazos de conservación (`{lobby_days}`…) salen de los ajustes `PTASPOLY_RETENTION_*`.
4. Nada de notas internas en los textos («plantilla», «revisa esto»…): `backend/tests/test_copy.py` lo comprueba.

## Registros del servidor

El nginx del frontend no apunta la IP, el navegador ni lo que va detrás de «?» en la dirección (en los enlaces del correo es una llave de la cuenta). La API tampoco. Si activas el registro de accesos de Traefik, sí guardaría la IP: habría que decirlo en la política.

## Copias fuera del servidor

Si las activas (`docs/DEPLOY.md`, sección 6), cambia antes la política: se guardan hasta seis meses y hay un proveedor más.

## Cookies

Solo hay cookies técnicas (la de sesión) y almacenamiento local para preferencias, así que no hace falta banner de consentimiento (art. 22.2 de la LSSI). Aun así se informa en `/cookies`. **Si algún día añades analítica o terceros, esto cambia.**

## Ante una brecha de seguridad

1. **Contener:** escala los Deployments a 0 o revoca credenciales. Para invalidar todas las sesiones:

   ```bash
   kubectl -n ptaspoly exec mariadb-0 -- sh -c 'mariadb -uroot -p"$MARIADB_ROOT_PASSWORD" ptaspoly -e "DELETE FROM sessions"'
   ```

2. **Evaluar:** qué datos se han visto afectados, de cuántas personas y desde cuándo. Revisa `security_events` y los logs.
3. **Notificar a la AEPD en 72 h** si hay riesgo para las personas (sede.aepd.es). Si el riesgo es alto, avisa también a las afectadas.
4. **Documentar** el incidente aunque no se notifique: qué pasó, impacto y medidas tomadas.
5. **Corregir:** cambia contraseñas y secretos (DB, SMTP) y actualiza imágenes.
