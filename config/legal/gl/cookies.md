# Cookies e almacenamento local

{app} só usa o **estritamente necesario** para funcionar. Por iso non che amosamos un banner de consentimento (art. 22.2 da LSSI), pero contámosche que é:

| Nome | Tipo | Para que | Duración |
|---|---|---|---|
| `casina_session` | Cookie propia, `HttpOnly`, `Secure`, `SameSite=Strict` | Manter a túa sesión iniciada | 60 días dende o último uso, ou ata que peches sesión |
| `casina.locale`, `casina.onboarding` | Almacenamento local do navegador | Lembrar o idioma e se xa viches a benvida | Ata que o borres |
| Service worker e caché | Almacenamento do navegador | Que a app cargue rápido e reciba avisos | Ata que a desinstales ou borres os datos do sitio |

Non hai cookies de terceiros, nin de analítica, nin de publicidade.
