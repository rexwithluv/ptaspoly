# Política de privacidade

_Última actualización: 21 de decembro de 2026._

**{app}** é un xogo de mesa por quendas para xogar coa túa xente: sen ánimo de lucro, sen publicidade e sen diñeiro real. É só para maiores de 18 anos.

## Quen trata os teus datos
Responsable: {controller}. Para calquera cuestión de privacidade, escribe a **{contact}**.

## Que datos tratamos e para que
| Dato | Para que | Base legal |
|---|---|---|
| Correo electrónico | Iniciar sesión, recuperar o contrasinal e, se o activas, avisarte da túa quenda | Execución do servizo que pides (art. 6.1.b RXPD) |
| Se pides acceso sen invitación: correo, nome, idioma e datas da solicitude | Que confirmes que o correo é teu e, se che damos paso, enviarche a ligazón para crear a conta | Medidas precontractuais por petición túa (art. 6.1.b RXPD) |
| Contrasinal (só un *hash* argon2id, nunca o contrasinal en claro) | Protexer a túa conta | Execución do servizo |
| Se activas a verificación en dous pasos: a clave da túa app de autenticación (cifrada) e os teus códigos de recuperación (só un *hash*) | Comprobar que es ti ao entrar | Execución do servizo |
| Nome visible, ficha, cor e idioma | Amosarte nas partidas | Execución do servizo |
| Nome de usuario (@nick), como queres que te tratemos e os teus pronomes, se os pos (todo opcional) | Identificarte sen amosar o teu correo e falarte como prefires | Execución do servizo |
| Partidas, xogadas e historial | Que o xogo funcione | Execución do servizo |
| Mensaxes do chat de cada partida | Falar co resto de participantes desa partida | Execución do servizo |
| Axustes: tema, vista do taboleiro, son, animacións, fuso horario, horas de silencio e modo vacacións | Que a app funcione como a configuraches | Execución do servizo |
| Invitacións que creas | Invitar a outras persoas | Execución do servizo |
| Subscrición aos avisos do navegador (push) | Avisarte de que che toca | Consentimento: dáso ao premer «Activar avisos» e retíralo dende o teu perfil ou o navegador |
| Sesións abertas: navegador e parte da IP (truncada) | Que poidas ver e pechar as túas sesións | Interese lexítimo en protexer as contas (art. 6.1.f RXPD) |
| Rexistro de seguridade (inicios de sesión, cambios de contrasinal…) coa IP truncada | Detectar accesos indebidos | Interese lexítimo |
| Enderezo IP completo, durante un día como máximo | Limitar os intentos de acceso e de rexistro para frear abusos | Interese lexítimo |

Non usamos analítica, rastrexadores, publicidade nin perfís. Non vendemos nin cedemos datos.

## Con quen se comparten
Só con quen fai falta para que o servizo funcione (encargados do tratamento):
- O **provedor do servidor** onde se aloxa a aplicación.
- O **provedor de correo (SMTP)** que envía os correos.
- Os **servizos de avisos do navegador** (Apple, Google ou Mozilla, segundo o teu dispositivo). Reciben o aviso **cifrado de extremo a extremo** e non poden lelo.

O resto de participantes dunha partida ven o teu nome visible, o teu @nick e os teus pronomes se os puxeches, a túa ficha, as túas xogadas e as túas mensaxes do chat nesa partida. Nunca ven o teu correo.

Quen administra ve o nome e o correo das solicitudes de acceso para decidir se dá paso.

## Canto tempo os gardamos
- Conta e partidas comezadas ou rematadas: mentres teñas a conta, porque son o teu historial e o do resto de participantes.
- Salas que nunca comezaron: bórranse tras {lobby_days} días sen actividade (se ninguén entra nin escribe).
- Contas que nunca verificaron o correo nin xogaron ningunha partida: bórranse aos {unverified_days} días.
- Solicitudes de acceso: se non confirmas o correo, bórranse aos {access_unconfirmed_days} días; se agardan resposta, gárdanse ata tela; xa respondidas, bórranse aos {access_decided_days} días.
- Sesións: ata que caducan ({session_days} días sen uso) ou as pechas.
- Rexistro de seguridade: {security_days} días.
- Avisos xa enviados: {notification_days} días.
- Límites de intentos: 1 día.
- Ligazóns dun só uso (verificar o correo, recuperar o contrasinal): ata que caducan.

A limpeza é automática e faise varias veces ao día.

Se borras a túa conta, eliminamos os teus datos persoais e o texto das túas mensaxes do chat. Nas partidas compartidas a túa praza queda como «Conta borrada», sen nada que te identifique, para que o historial do resto siga tendo sentido.

## Os teus dereitos
Podes acceder aos teus datos, rectificalos, suprimilos, opoñerte ao seu tratamento, limitalo e levalos contigo (portabilidade):
- **Descargar os teus datos** e **borrar a túa conta**: directamente dende o teu perfil.
- Calquera outra petición: escribe a {contact}.

Se cres que non tratamos ben os teus datos, podes reclamar ante a **Axencia Española de Protección de Datos** (www.aepd.es).

## Seguridade
As conexións van cifradas (HTTPS). Os contrasinais gárdanse con argon2id. Podes activar a verificación en dous pasos, obrigatoria para quen administra. As sesións usan cookies `HttpOnly` e `SameSite=Strict`. Os intentos de acceso teñen un límite.
