# Política de privacidad

_Versión 1. Plantilla orientativa: revísala y adáptala antes de publicar._

**{app}** es un juego de mesa por turnos entre amigas, sin ánimo de lucro, sin publicidad y sin dinero real.

## Quién trata tus datos
Responsable: {controller}. Contacto para cualquier cuestión de privacidad: **{contact}**.

## Qué datos tratamos y para qué
| Dato | Para qué | Base legal |
|---|---|---|
| Correo electrónico | Iniciar sesión, recuperar la contraseña y, si lo permites, avisarte de tu turno | Ejecución del servicio que pides (art. 6.1.b RGPD) |
| Contraseña (solo un *hash* argon2id, nunca la contraseña) | Proteger tu cuenta | Ejecución del servicio |
| Nombre visible, ficha, color e idioma | Mostrarte en las partidas | Ejecución del servicio |
| Partidas, jugadas e historial | Que el juego funcione | Ejecución del servicio |
| Suscripción a avisos push del navegador | Avisarte de que te toca | Consentimiento (lo das al pulsar «Activar avisos»; lo retiras desde el perfil o el navegador) |
| Sesiones abiertas: navegador y parte de la IP (truncada) | Seguridad: que puedas ver y cerrar tus sesiones | Interés legítimo en proteger las cuentas (art. 6.1.f) |
| Registro de seguridad (inicios de sesión, cambios de contraseña…) con IP truncada | Detectar accesos indebidos | Interés legítimo |

No usamos analítica, rastreadores, publicidad ni perfiles. No vendemos ni cedemos datos.

## Con quién se comparten
Solo con quien hace falta para que funcione el servicio (encargados del tratamiento):
- **Proveedor del servidor** donde se aloja la aplicación.
- **Proveedor de correo (SMTP)** que envía los emails.
- **Servicios de avisos del navegador** (Apple, Google o Mozilla, según tu dispositivo): reciben un aviso **cifrado de extremo a extremo** que no pueden leer.

Las demás jugadoras de una partida ven tu nombre visible, tu ficha y tus jugadas en esa partida. Nunca ven tu email.

## Cuánto tiempo los guardamos
- Cuenta y partidas: mientras tengas la cuenta.
- Sesiones: hasta que caducan (60 días sin uso) o las cierras.
- Registro de seguridad: 90 días.
- Avisos ya enviados: 30 días.
- Enlaces de un solo uso (verificar correo, recuperar contraseña): hasta que caducan.

Si borras tu cuenta, eliminamos tus datos personales. En las partidas compartidas tu plaza queda como «Jugadora retirada», sin nada que te identifique, para que el historial de las demás siga teniendo sentido.

## Tus derechos
Puedes acceder, rectificar, suprimir, oponerte, limitar el tratamiento y llevarte tus datos (portabilidad):
- **Descargar tus datos** y **borrar tu cuenta** directamente desde tu perfil.
- Para cualquier otra petición, escribe a {contact}.

Si crees que no tratamos bien tus datos, puedes reclamar ante la **Agencia Española de Protección de Datos** (www.aepd.es).

## Seguridad
Las conexiones van cifradas (HTTPS). Las contraseñas se guardan con argon2id. Las sesiones usan cookies `HttpOnly` y `SameSite=Strict`. Los intentos de acceso tienen un límite.
