# Cambios

Este proyecto sigue [versionado semántico](https://semver.org/lang/es/): `vMAYOR.MENOR.PARCHE`.

- **PARCHE** (`v1.0.1`): arreglos que no cambian nada al desplegar.
- **MENOR** (`v1.1.0`): funciones nuevas compatibles; se despliega como siempre.
- **MAYOR** (`v2.0.0`): algo exige un paso al desplegar (un fichero de configuración nuevo, un cambio en el Secret…). Ese paso se explica aquí.

Las partidas en curso nunca cambian de reglas al actualizar, sea cual sea la versión (ver `docs/DESIGN.md`).
Cómo publicar una versión: `docs/DEPLOY.md`, sección 5.

## [Sin publicar]

### Añadido

- Limpieza automática de datos (#36): el worker borra varias veces al día los avisos enviados hace más de 30 días, las sesiones caducadas, el registro de seguridad de más de 90 días, los límites de intentos de más de un día, las salas que nunca empezaron tras 30 días sin actividad y las cuentas que no verificaron el correo en 7 días **y nunca jugaron** (solo con correo configurado). Las partidas empezadas o terminadas no se tocan nunca. Plazos configurables con `CASINA_RETENTION_*` (ver `deploy/instance.env.example`).

### Cambiado

- La política de privacidad (versión 2) detalla esos plazos; al entrar, cada jugadora verá el aviso de «documentos actualizados» una vez.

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
