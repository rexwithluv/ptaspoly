# Fase 2

## Hecho (rama `phase-2`)

- **Intercambios** como ofertas pendientes: pesetas, propiedades y cartas de Cruising. La otra jugadora acepta, rechaza o contraoferta cuando entra; las ofertas caducan a las 48 h y se revalidan al aceptar.
- **Subastas selladas con plazo** (12 h por defecto). Se cierran antes si responde todo el mundo, y pujar nunca bloquea a quien está jugando.
- **Reglas avanzadas**: construir e hipotecar fuera de turno, elegir qué vender cuando debes dinero (con un plazo corto) y el 10 % de interés al recibir propiedades hipotecadas.
- **Vacaciones** y **horas de silencio**.
- **Lo que se nos había pasado de los requisitos originales**:
  - historial personalizado y en pasado («Pagaste 40 pesetas de alquiler a Bea»);
  - campo para escribir un código de invitación;
  - MariaDB externa configurable;
  - iconos planos propios en lugar de emojis;
  - página «Cómo se juega».
- **Diseño**:
  - cuatro temas (Ría, Minimal, Moderno, Tradicional) y modo oscuro;
  - vista 3D;
  - animaciones (dados 3D, fichas que avanzan, cartas, pesetas, sello) y sonidos opcionales;
  - lupa en el tablero;
  - nombres cortos legibles en móvil;
  - colores distintos por jugadora.
- **Experiencia asíncrona**:
  - resumen «Mientras no estabas»;
  - novedades por partida;
  - número de partidas en las que te toca en el icono de la app y en la pestaña;
  - revancha con un toque;
  - cuatro fichas nuevas (vaca, meiga, faro, percebe).

## Pendiente

- **Social**: reacciones o mensajes cortos en cada partida; estadísticas y logros con humor gallego («Rentista do Berbés», «Visitante habitual de Cruising»…).
- **Cuentas y administración**: 2FA (TOTP), aviso por email al entrar desde un dispositivo nuevo y panel de administración (invitaciones, jugadoras, partidas).
- **Editor visual de tableros** que genere el YAML.
- **Revisión de los textos en gallego** por una persona nativa.
- **Ideas**:
  - subastas abiertas, como alternativa a las selladas;
  - tiempo real con SSE si el polling se quedara corto;
  - pausar los plazos durante las horas de silencio.
