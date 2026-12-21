# Política de privacidad

_Última actualización: 21 de diciembre de 2026._

**{app}** es un juego de mesa por turnos para jugar con tu gente: sin ánimo de lucro, sin publicidad y sin dinero real. Es solo para mayores de 18 años.

## Quién trata tus datos
Responsable: {controller}. Para cualquier cuestión de privacidad, escribe a **{contact}**.

## Qué datos tratamos y para qué
| Dato | Para qué | Base legal |
|---|---|---|
| Correo electrónico | Iniciar sesión, recuperar la contraseña y, si lo activas, avisarte de tu turno | Ejecución del servicio que pides (art. 6.1.b RGPD) |
| Si pides acceso sin invitación: correo, nombre, idioma y fechas de la solicitud | Que confirmes que el correo es tuyo y, si te damos paso, enviarte el enlace para crear la cuenta | Medidas precontractuales a petición tuya (art. 6.1.b RGPD) |
| Contraseña (solo un *hash* argon2id, nunca la contraseña en claro) | Proteger tu cuenta | Ejecución del servicio |
| Si activas la verificación en dos pasos: la clave de tu app de autenticación (cifrada) y tus códigos de recuperación (solo un *hash*) | Comprobar que eres tú al entrar | Ejecución del servicio |
| Nombre visible, ficha, color e idioma | Mostrarte en las partidas | Ejecución del servicio |
| Nombre de usuario (@nick), cómo quieres que te tratemos y tus pronombres, si los pones (todo opcional) | Identificarte sin enseñar tu correo y hablarte como prefieres | Ejecución del servicio |
| Partidas, jugadas e historial | Que el juego funcione | Ejecución del servicio |
| Mensajes del chat de cada partida | Hablar con el resto de participantes de esa partida | Ejecución del servicio |
| Ajustes: tema, vista del tablero, sonido, animaciones, zona horaria, horas de silencio y modo vacaciones | Que la app funcione como la configuraste | Ejecución del servicio |
| Invitaciones que creas | Invitar a otras personas | Ejecución del servicio |
| Suscripción a los avisos del navegador (push) | Avisarte de que te toca | Consentimiento: lo das al pulsar «Activar avisos» y lo retiras desde tu perfil o el navegador |
| Sesiones abiertas: navegador y parte de la IP (truncada) | Que puedas ver y cerrar tus sesiones | Interés legítimo en proteger las cuentas (art. 6.1.f RGPD) |
| Registro de seguridad (inicios de sesión, cambios de contraseña…) con la IP truncada | Detectar accesos indebidos | Interés legítimo |
| Dirección IP completa, durante un día como máximo | Limitar los intentos de acceso y de registro para frenar abusos | Interés legítimo |

No usamos analítica, rastreadores, publicidad ni perfiles. No vendemos ni cedemos datos.

## Con quién se comparten
Solo con quien hace falta para que el servicio funcione (encargados del tratamiento):
- El **proveedor del servidor** donde se aloja la aplicación.
- El **proveedor de correo (SMTP)** que envía los emails.
- Los **servicios de avisos del navegador** (Apple, Google o Mozilla, según tu dispositivo). Reciben el aviso **cifrado de extremo a extremo** y no pueden leerlo.

El resto de participantes de una partida ven tu nombre visible, tu @nick y tus pronombres si los pusiste, tu ficha, tus jugadas y tus mensajes del chat en esa partida. Nunca ven tu correo.

Quien administra ve el nombre y el correo de las solicitudes de acceso para decidir si da paso.

## Cuánto tiempo los guardamos
- Cuenta y partidas empezadas o terminadas: mientras tengas la cuenta, porque son tu historial y el del resto de participantes.
- Salas que nunca empezaron: se borran tras {lobby_days} días sin actividad (si nadie entra ni escribe).
- Cuentas que nunca verificaron el correo ni jugaron ninguna partida: se borran a los {unverified_days} días.
- Solicitudes de acceso: si no confirmas el correo, se borran a los {access_unconfirmed_days} días; si esperan respuesta, se guardan hasta tenerla; ya respondidas, se borran a los {access_decided_days} días.
- Sesiones: hasta que caducan ({session_days} días sin uso) o las cierras.
- Registro de seguridad: {security_days} días.
- Avisos ya enviados: {notification_days} días.
- Límites de intentos: 1 día.
- Enlaces de un solo uso (verificar el correo, recuperar la contraseña): hasta que caducan.

La limpieza es automática y se hace varias veces al día.

Si borras tu cuenta, eliminamos tus datos personales y el texto de tus mensajes del chat. En las partidas compartidas tu plaza queda como «Cuenta borrada», sin nada que te identifique, para que el historial del resto siga teniendo sentido.

## Tus derechos
Puedes acceder a tus datos, rectificarlos, suprimirlos, oponerte a su tratamiento, limitarlo y llevártelos (portabilidad):
- **Descargar tus datos** y **borrar tu cuenta**: directamente desde tu perfil.
- Cualquier otra petición: escribe a {contact}.

Si crees que no tratamos bien tus datos, puedes reclamar ante la **Agencia Española de Protección de Datos** (www.aepd.es).

## Seguridad
Las conexiones van cifradas (HTTPS). Las contraseñas se guardan con argon2id. Puedes activar la verificación en dos pasos, obligatoria para quien administra. Las sesiones usan cookies `HttpOnly` y `SameSite=Strict`. Los intentos de acceso tienen un límite.
