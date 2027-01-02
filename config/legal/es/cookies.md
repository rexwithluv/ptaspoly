# Cookies y almacenamiento local

{app} solo usa lo **estrictamente necesario** para funcionar. Por eso no te mostramos un banner de consentimiento (art. 22.2 de la LSSI), pero te contamos qué guarda:

| Nombre | Tipo | Para qué | Duración |
|---|---|---|---|
| `ptaspoly_session` | Cookie propia (`HttpOnly`, `Secure`, `SameSite=Strict`) | Mantener tu sesión iniciada | {session_days} días desde el último uso, o hasta que cierres la sesión |
| `ptaspoly.locale`, `ptaspoly.ui`, `ptaspoly.ui.unsaved`, `ptaspoly.games-filter` | Almacenamiento local del navegador | Recordar el idioma, tus ajustes de interfaz (tema, vista del tablero, sonido, animaciones) y el filtro de tu lista de partidas | Hasta que lo borres |
| `ptaspoly.onboarding`, `ptaspoly.practice`, `ptaspoly.install-dismissed` | Almacenamiento local del navegador | No repetir la bienvenida, los consejos de la partida de práctica ni la propuesta de instalar la app | Hasta que lo borres |
| `ptaspoly.turn.…`, `ptaspoly.sound.…` | Almacenamiento local del navegador | Que, con varias pestañas abiertas, el aviso de turno y los sonidos salgan solo en una | Hasta que lo borres |
| `ptaspoly:unsent:…`, `ptaspoly:own-end:…` | Almacenamiento de la pestaña | No perder lo que estabas escribiendo y recordar que quieres terminar tú el turno | Hasta que cierras la pestaña |
| Service worker y caché | Almacenamiento del navegador | Que la app cargue rápido y reciba avisos | Hasta que desinstales la app o borres los datos del sitio |

No hay cookies de terceros, ni de analítica, ni de publicidad.
