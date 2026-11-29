# Política de privacidade

_Versión 1. Modelo orientativo: revísao e adáptao antes de publicalo._

**{app}** é un xogo de mesa por quendas entre amigas, sen ánimo de lucro, sen publicidade e sen diñeiro real.

## Quen trata os teus datos
Responsable: {controller}. Contacto para calquera cuestión de privacidade: **{contact}**.

## Que datos tratamos e para que
| Dato | Para que | Base legal |
|---|---|---|
| Correo electrónico | Iniciar sesión, recuperar o contrasinal e, se o permites, avisarte da túa quenda | Execución do servizo que pides (art. 6.1.b RXPD) |
| Contrasinal (só un *hash* argon2id, nunca o contrasinal) | Protexer a túa conta | Execución do servizo |
| Nome visible, ficha, cor e idioma | Amosarte nas partidas | Execución do servizo |
| Partidas, xogadas e historial | Que o xogo funcione | Execución do servizo |
| Subscrición a avisos push do navegador | Avisarte de que che toca | Consentimento (dáso ao premer «Activar avisos»; retíralo dende o perfil ou o navegador) |
| Sesións abertas: navegador e parte da IP (truncada) | Seguridade: que poidas ver e pechar as túas sesións | Interese lexítimo en protexer as contas (art. 6.1.f) |
| Rexistro de seguridade (inicios de sesión, cambios de contrasinal…) con IP truncada | Detectar accesos indebidos | Interese lexítimo |

Non usamos analítica, rastrexadores, publicidade nin perfís. Non vendemos nin cedemos datos.

## Con quen se comparten
Só con quen fai falta para que funcione o servizo (encargados do tratamento):
- **Provedor do servidor** onde se aloxa a aplicación.
- **Provedor de correo (SMTP)** que envía os correos.
- **Servizos de avisos do navegador** (Apple, Google ou Mozilla, segundo o teu dispositivo): reciben un aviso **cifrado de extremo a extremo** que non poden ler.

As demais xogadoras dunha partida ven o teu nome visible, a túa ficha e as túas xogadas nesa partida. Nunca ven o teu correo.

## Canto tempo os gardamos
- Conta e partidas comezadas ou rematadas: mentres teñas a conta (son o teu historial e o das demais).
- Salas que nunca comezaron: bórranse tras {lobby_days} días sen actividade (ninguén entra nin escribe).
- Contas que nunca verificaron o correo nin xogaron ningunha partida: bórranse aos {unverified_days} días.
- Sesións: ata que caducan ({session_days} días sen uso) ou as pechas.
- Rexistro de seguridade: {security_days} días.
- Avisos xa enviados: {notification_days} días.
- Límites de intentos (para frear abusos): 1 día.
- Ligazóns dun só uso (verificar correo, recuperar contrasinal): ata que caducan.

A limpeza é automática e faise varias veces ao día.

Se borras a túa conta, eliminamos os teus datos persoais. Nas partidas compartidas a túa praza queda como «Xogadora retirada», sen nada que te identifique, para que o historial das demais siga tendo sentido.

## Os teus dereitos
Podes acceder, rectificar, suprimir, opoñerte, limitar o tratamento e levar os teus datos (portabilidade):
- **Descargar os teus datos** e **borrar a túa conta** directamente dende o teu perfil.
- Para calquera outra petición, escribe a {contact}.

Se cres que non tratamos ben os teus datos, podes reclamar ante a **Axencia Española de Protección de Datos** (www.aepd.es).

## Seguridade
As conexións van cifradas (HTTPS). Os contrasinais gárdanse con argon2id. As sesións usan cookies `HttpOnly` e `SameSite=Strict`. Os intentos de acceso teñen un límite.
