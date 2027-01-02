# Cookies e almacenamento local

{app} só usa o **estritamente necesario** para funcionar. Por iso non che amosamos un banner de consentimento (art. 22.2 da LSSI), pero contámosche que garda:

| Nome | Tipo | Para que | Duración |
|---|---|---|---|
| `ptaspoly_session` | Cookie propia (`HttpOnly`, `Secure`, `SameSite=Strict`) | Manter a túa sesión iniciada | {session_days} días dende o último uso, ou ata que peches a sesión |
| `ptaspoly.locale`, `ptaspoly.ui`, `ptaspoly.ui.unsaved`, `ptaspoly.games-filter` | Almacenamento local do navegador | Recordar o idioma, os teus axustes de interface (tema, vista do taboleiro, son, animacións) e o filtro da túa lista de partidas | Ata que o borres |
| `ptaspoly.onboarding`, `ptaspoly.practice`, `ptaspoly.install-dismissed` | Almacenamento local do navegador | Non repetir a benvida, os consellos da partida de práctica nin a proposta de instalar a app | Ata que o borres |
| `ptaspoly.turn.…`, `ptaspoly.sound.…` | Almacenamento local do navegador | Que, con varias lapelas abertas, o aviso de quenda e os sons saian só nunha | Ata que o borres |
| `ptaspoly:unsent:…`, `ptaspoly:own-end:…` | Almacenamento da lapela | Non perder o que estabas escribindo e recordar que queres rematar ti a quenda | Ata que pechas a lapela |
| Service worker e caché | Almacenamento do navegador | Que a app cargue rápido e reciba avisos | Ata que desinstales a app ou borres os datos do sitio |

Non hai cookies de terceiros, nin de analítica, nin de publicidade.
