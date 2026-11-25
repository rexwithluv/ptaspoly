# Fase 2: pendiente

Todo esto encaja sin rehacer el MVP: el motor es puro, las partidas tienen versión, el worker ya procesa tareas con plazo y la outbox admite nuevos tipos de aviso.

## Intercambios entre jugadoras («ofertas pendientes»)

- **Tabla** `trade_offers`:

  | Campo | Contenido |
  |---|---|
  | `game_id`, `from_participant`, `to_participant` | Partida y jugadoras implicadas |
  | `give` / `receive` | JSON con pesetas, propiedades y cartas de Cruising |
  | `status` | `pending`, `accepted`, `rejected`, `expired` o `cancelled` |
  | `expires_at`, `created_at`, `resolved_at` | Fechas |
  | `game_version_at_creation` | Versión de la partida al crear la oferta |

- **Motor:** acción nueva `ExecuteTrade(offer)`, que **revalida al aceptar** (propiedades sin edificios en su grupo, dinero suficiente) y aplica el intercambio de forma atómica.
- **Funcionamiento:** cualquiera puede crear una oferta en cualquier momento. La destinataria la acepta o la rechaza cuando entra, y nada bloquea la partida mientras tanto. El worker hace caducar las ofertas.
- **Avisos:** `trade_offer_received` y `trade_offer_resolved`.
- **Opcional:** contraofertas (una oferta nueva que enlaza con la anterior).

## Subastas con plazo

- Cuando alguien no compra una casilla, se abre una subasta con plazo (p. ej. 12 h), con pujas selladas o ascendentes. El turno sigue avanzando mientras tanto.
- **Tablas** `auctions` (`square`, `ends_at`, `status`) y `auction_bids` (puja máxima de cada jugadora).
- **Cierre:** lo hace el worker al vencer el plazo, con la acción del motor `ResolveAuction`. Gana la puja más alta que se pueda pagar, y en caso de empate la primera que se hizo.
- **Ajuste por partida:** `auctions: off | sealed | open`.

## Juego

- Construir, hipotecar y deshipotecar fuera de turno. Requiere bloqueo optimista igual que ahora, pero permitiendo acciones a jugadoras no activas.
- Liquidación manual: si te falta dinero en tu turno, darte un plazo corto (p. ej. 2 h) para elegir qué vender antes de aplicar la liquidación automática.
- Modo vacaciones: la usuaria marca que no estará disponible y se usa el plazo corto sin esperar a que caduquen turnos.
- Horas de silencio para los avisos (que no suene a las 3 de la mañana).
- Tiempo real con SSE si el polling se queda corto.

## Cuentas

- 2FA con TOTP (`totp_secrets`).
- Panel de administración: invitaciones activas, revocarlas, expulsar a una jugadora de una partida.
- Avisos de seguridad: inicio de sesión desde un dispositivo nuevo.

## Cosmética

- Más fichas y temas (modo noche «orballo», tablero de Ourense o de Compostela…).
- Animaciones de movimiento de las fichas y de los dados en 3D, y sonidos opcionales (una gaita al pasar por la Salida).
- Editor visual de tableros que genere el YAML.
- Estadísticas y logros con humor: «Rentista do Berbés», «Visitante habitual de Cruising»…
- Chat o reacciones breves en cada partida.
- Revisión de los textos en gallego por una persona nativa.
