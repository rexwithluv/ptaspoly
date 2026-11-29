# Cambios

Este proyecto sigue [versionado semántico](https://semver.org/lang/es/): `vMAYOR.MENOR.PARCHE`.

- **PARCHE** (`v1.0.1`): arreglos que no cambian nada al desplegar.
- **MENOR** (`v1.1.0`): funciones nuevas compatibles; se despliega como siempre.
- **MAYOR** (`v2.0.0`): algo exige un paso al desplegar (un fichero de configuración nuevo, un cambio en el Secret…). Ese paso se explica aquí.

Las partidas en curso nunca cambian de reglas al actualizar, sea cual sea la versión (ver `docs/DESIGN.md`).
Cómo publicar una versión: `docs/DEPLOY.md`, sección 5.

## [Sin publicar]

### Añadido

- **Te enteras de tus turnos en otras partidas** (#53): estés en la lista o dentro de otra partida, suena un aviso (si tienes los sonidos activados) y sale un mensaje «¡Te toca en «X»!» que te lleva a ella. En la barra de arriba aparece «🎲 Te toca en N partidas» mientras alguna te espere. Con varias pestañas abiertas solo avisa una, y el número del icono de la app instalada se actualiza estés donde estés.

### Cambiado

- La app abre un solo canal de actualizaciones en vivo por pestaña, compartido por la barra, la lista y la partida (antes, uno por pantalla).

- La ayuda aclara que en una subasta puede pujar también quien no quiso comprar la calle (como en las reglas oficiales; el juego ya lo permitía).

## [v1.2.0] — 2026-11-29

**Al desplegar:** revisa en tu `deploy/instance.env` que `CASINA_DATA_CONTROLLER` tenga tu nombre (sale en la política de privacidad como responsable). Los ConfigMaps antiguos `casina-boards-…`, `casina-cards-…`, `casina-help-…` y `casina-legal-…` ya no se usan; puedes dejarlos (no molestan) o borrarlos con:

```bash
kubectl -n casina get configmap -o name | grep -E 'casina-(boards|cards|help|legal)-' | xargs -r kubectl -n casina delete
```

### Añadido

- Limpieza automática de datos (#36): el worker borra varias veces al día los avisos enviados hace más de 30 días, las sesiones caducadas, el registro de seguridad de más de 90 días, los límites de intentos de más de un día, las salas que nunca empezaron tras 30 días sin actividad y las cuentas que no verificaron el correo en 7 días **y nunca jugaron** (solo con correo configurado). Las partidas empezadas o terminadas no se tocan nunca. Plazos configurables con `CASINA_RETENTION_*` (ver `deploy/instance.env.example`).

### Cambiado

- Textos legales revisados (privacidad v3, condiciones v2): sin notas internas de borrador, con todos los datos que guardamos (mural, ajustes, invitaciones, IP de los límites de intentos) y los plazos de conservación rellenados desde la configuración. Al entrar, cada jugadora verá una vez el aviso de textos actualizados.
- **Los textos legales, la ayuda, los tableros y las cartas van dentro de la imagen del backend** y ya no en un ConfigMap: lo que ven las jugadoras siempre corresponde a la versión desplegada (antes un `git pull` + `kubectl apply -k .` publicaba textos de una versión posterior; en producción salían `{lobby_days}` sin rellenar).
- Todo el dinero en «ptas», también en el historial de la partida, las cartas, los botones (`+ casiña · 50 ptas`, `Pujar 120 ptas`), los intercambios y el aviso de subasta ganada.
- La descarga de datos incluye también los ajustes (interfaz, zona horaria, horas de silencio, vacaciones).
- Sin correo configurado, la app ya no promete avisos por email ni pide confirmar el correo.
- Las sesiones abiertas se describen como «Chrome en Android» en lugar del User-Agent entero.
- La subasta explica su cierre («Cierra lun 30 nov, 04:30 · han respondido 0 de 2») y la carta de Cruising se llama igual en todos los tableros.

### Arreglado

- En el móvil la pantalla de partida se salía 2 px por la derecha (scroll lateral) y la última pestaña se cortaba.
- Las tildes de las casillas del tablero (ORDÓÑEZ, CÍES, VALENÇA) se cortaban.
- Con el tablero plano los dados tapaban el rótulo «¡Te toca!» o el texto de la última jugada: ahora ocupan el sitio de los mazos.
- Página propia para direcciones que no existen; la invitación caducada enlaza a «Entrar»; separación entre «Entrar» y «¿Olvidaste la contraseña?».

## [v1.1.0] — 2026-11-29

Se despliega como siempre: ningún paso nuevo.

### Cambiado

- El dinero se escribe siempre en «ptas» (`1.500 ptas`), también en las escrituras y las subastas (#49).
- Con el tablero en 2D los dados son planos y barajan sus caras al tirar; los cubos 3D quedan para el tablero 3D (#50).

### Arreglado

- Entrar en `https://rexwithluv.dev/casina` (sin la barra final) u otras direcciones que redirigen ya no lleva a `:8080`: las redirecciones de nginx son relativas (#58).

## [v1.0.0] — 2026-11-29

Primera versión numerada: todo lo hecho hasta ahora.

**Al desplegar desde una versión anterior:** la configuración de tu instancia pasa de `kustomization.yaml` a `deploy/instance.env`. Haz la migración única de `docs/DEPLOY.md`, sección 3, **antes** de `git pull`.

### Juego
- Partidas asíncronas de 2 a 6 jugadoras, con plazos por turno, recordatorios y piloto automático si se acaba el tiempo.
- Reglas completas: subastas selladas, intercambios con contraofertas, deudas con venta manual o automática, hipotecas, edificios limitados y gestión fuera de turno.
- Tres tableros con sus cartas: Tui y Vigo, Campus USC y Tui.
- Mural por partida con tarjetitas de casilla (`#Teis`), solo dentro de la app.
- Jugar en automático sin abandonar la partida, terminar el turno solo y animaciones paso a paso.
- Confirmación antes de hipotecar, vender, abandonar, «que lo haga el banco» y aceptar o retirar intercambios.

### Interfaz
- Cuatro temas (Tradicional, Ría, Minimal, Moderno) en claro y oscuro, vista 3D y animaciones que no adelantan el resultado.
- Tiempo real con la app abierta y avisos push o email cuando no lo está, sin avisos de la partida que tienes en pantalla.
- Castellano y gallego. Accesibilidad WCAG 2.2 AA comprobada con axe en 50 pantallas.

### Despliegue y seguridad de los datos
- Cuentas por invitación, sesiones httpOnly, argon2, protección CSRF y límites de peticiones. Exportación y borrado de datos (RGPD).
- Copias automáticas: cada noche (se guardan 14) y antes de cada versión (se guardan 5).
- Cada versión se ensaya sobre una copia de los datos reales y comprueba todas las partidas antes de arrancar. Si algo falla, sigue la versión anterior.
- Versión fijada en `kustomization.yaml`, con `scripts/release.sh` para actualizar y `scripts/rollback.sh` (también con `--with-data`) para volver atrás.
- Monitorización opcional: logs JSON con un identificador por petición y avisos de vida a Healthchecks.io.
- La configuración de la instancia vive en `deploy/instance.env`, fuera de git (#43).
- La versión se ve en el pie de la app y en `/healthz`, y cada versión se publica sola como release de GitHub al fusionar el PR que la añade a este fichero (#44).
- Escenarios e2e de reglas con dados programados (solo en el entorno local de pruebas): Cruising, construir y vender, deudas que salda el banco, paso a paso con fin de turno automático, bancarrota en el tablero de Tui y revancha (#30).

### Arreglado antes de publicar
- La revancha llevaba a la sala nueva, pero la pantalla seguía mostrando la partida terminada hasta recargar.
- Al abrir una partida, el historial podía mostrar eventos repetidos.

[Sin publicar]: https://github.com/rexwithluv/casina/compare/v1.0.0...HEAD
[v1.0.0]: https://github.com/rexwithluv/casina/releases/tag/v1.0.0
