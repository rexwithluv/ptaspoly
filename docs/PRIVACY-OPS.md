# Privacidad: guía práctica (RGPD)

> Orientativo, no es asesoría legal. Aunque sea un juego entre amigas, guardas emails y datos de cuentas reales, así que conviene cumplir lo básico.

## Registro de actividades de tratamiento (resumen)

| Campo | Contenido |
|---|---|
| Responsable | La persona que administra la instancia (`PTASPOLY_DATA_CONTROLLER`) · contacto `PTASPOLY_PRIVACY_CONTACT` |
| Finalidad | Prestar el juego: cuentas, partidas, avisos de turno, seguridad de las cuentas |
| Base legal | Ejecución del servicio (6.1.b). Consentimiento para los avisos push (6.1.a). Interés legítimo para seguridad y antiabuso (6.1.f) |
| Categorías de interesadas | Jugadoras invitadas |
| Datos | Email, hash de la contraseña, nombre visible, ficha, color, idioma, partidas y jugadas, suscripciones push, sesiones (navegador + IP truncada), registro de seguridad |
| Destinatarios / encargados | Proveedor del VPS, proveedor SMTP, servicios push de Apple, Google y Mozilla (contenido cifrado de extremo a extremo) |
| Transferencias internacionales | Posibles a través de los servicios push y del SMTP si están fuera del EEE. Revisa las garantías de tu proveedor |
| Plazos | Cuenta: hasta que se borra. Sesiones: 60 días sin uso. Registro de seguridad: 90 días. Avisos enviados: 30 días. Denuncias ya revisadas: 365 días (`PTASPOLY_RETENTION_REPORT_DAYS`). Mensajes del buzón ya contestados o archivados: 365 días (`PTASPOLY_RETENTION_FEEDBACK_DAYS`). Enlaces de un uso: hasta que caducan |
| Medidas | Ver [SECURITY.md](SECURITY.md) |

## Derechos de las usuarias

- **Acceso y portabilidad:** Perfil → «Descargar mis datos» (JSON).
- **Rectificación:** Perfil (nombre, correo, idioma…).
- **Supresión:** Perfil → «Borrar mi cuenta». Hace lo siguiente:
  1. Abandona las partidas en curso (bancarrota a la banca) y sale de las salas de espera.
  2. Anonimiza sus plazas en las partidas compartidas («Jugadora retirada»).
  3. Borra sesiones, suscripciones, preferencias, tokens, avisos, aceptaciones legales, el registro de seguridad y la propia cuenta.
  4. Las denuncias que hizo quedan sin firmar, y las que había sobre ella pierden el texto del mensaje denunciado.
- **Otras peticiones** (oposición, limitación…): por email al contacto. Tienes un mes para responder.

## Cambiar los textos legales

1. Edita `config/legal/{es,gl}/*.md`.
2. Si el cambio es relevante, sube la versión en `config/legal/versions.yaml` y la fecha de «Última actualización». Al entrar, cada usuaria verá un aviso para aceptar la nueva versión, y esa aceptación queda registrada en `legal_acceptances`.
3. Los textos van dentro de la imagen: se publican con la siguiente versión, junto al código que describen. Los plazos de conservación (`{lobby_days}`…) salen de los ajustes `PTASPOLY_RETENTION_*`.
4. Nada de notas internas en los textos («plantilla», «revisa esto»…): `backend/tests/test_copy.py` lo comprueba.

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
