# Cambios

Este proyecto sigue [versionado semántico](https://semver.org/lang/es/): `vMAYOR.MENOR.PARCHE`.

- **PARCHE** (`v1.0.1`): arreglos que no cambian nada al desplegar.
- **MENOR** (`v1.1.0`): funciones nuevas compatibles; se despliega como siempre.
- **MAYOR** (`v2.0.0`): un estreno grande, o algo que exige un paso al desplegar (un fichero de configuración nuevo, un cambio en el Secret…). Aquí se dice siempre qué hay que hacer al desplegar, aunque sea «nada».

Las partidas en curso nunca cambian de reglas al actualizar, sea cual sea la versión (ver `docs/DESIGN.md`).
Cómo publicar una versión: `docs/DEPLOY.md`, sección 5.

Cada versión se lee también dentro de la app, en «Novedades»: escribe primero lo que notan las jugadoras. Van siempre en `### Nuevo`, `### Mejorado` y `### Arreglado`, en ese orden y sin los que queden vacíos. Lo que solo importa a quien administra el servidor va en el párrafo **Al desplegar** o en la sección `### Para quien administra`; la app no los enseña.

## [Sin publicar]

### Nuevo

- **«Muy rápida», para jugar del tirón.** Un ritmo nuevo al crear la partida: 15 minutos por turno y 40 rondas. «Rápida» sigue siendo de 1 hora por turno, pero ya no tiene límite de rondas.
- **Cada tablero trae ya sus reglas marcadas.** El Perdón divino, en todos; la Noche de farolas, en el BoyBerry. Puedes quitarlas o poner otras, y lo que toques se queda aunque cambies de tablero.

### Mejorado

- **«Novedades» se lee mejor.** Cada versión reparte lo que cambia en Nuevo, Mejorado y Arreglado, con su título y su dibujo. También las antiguas.
- **«Te falta poco», también en Logros.** Arriba salen los tres que tienes más cerca, con cuánto llevas. Toca uno y te cuenta cómo se consigue.
- **Diócesis Tui-Vigo, para todo el público.** Su cárcel es ahora la casa de la abuela. Cruising sigue ahí: elígela al crear la partida, que pasa a ser subidita de tono. Las partidas empezadas y sus revanchas no cambian.
- **Los logros de la cárcel dicen que valen en todas,** no solo en Cruising.
- **Las barras de desplazamiento van con tu tema.** En el ordenador eran grises, con flechas y fondo blanco. Ahora llevan los colores de cada tema, en claro y en oscuro, también las que van de lado en tus propiedades.

### Arreglado

- **El aviso de que se acaba el tiempo dice los minutos que quedan.** En las partidas rápidas ponía «unas 1 h» aunque faltara un cuarto de hora.

### Para quien administra

- **Banda sonora: arrastra las canciones.** Suéltalas encima de una situación, una o varias a la vez, y se suben. Lo que no sea MP3 o M4A, o una carpeta, se dice por su nombre y el resto sigue. El botón «Subir» funciona igual.
- Las notas de cada versión van siempre en `### Nuevo`, `### Mejorado` y `### Arreglado`; `test_news.py` avisa si no.
- Dependencias al día: svelte-check, marked y las letras Abril Fatface, Alegreya, Baloo 2 y Nunito Sans. Las letras ya no pueden viajar dentro de los estilos, aunque pesen poco: la política de seguridad de la página las bloquearía.
- API: cada tablero de `GET /api/boards` trae `starts`: la cárcel y las reglas con las que empieza «Nueva partida». Una partida creada por la API sin decirlas sigue como siempre. `GET /api/boards/{id}` y `GET /api/public/boards` enseñan el tablero con esa cárcel.
- En las partidas con menos de una hora por turno, una subasta espera 1 hora como mucho, no 12 (`auction_hours`).

## [v3.5.0] — 2027-01-02

### Nuevo

- **Juega tu turno entero con el teclado.** En el ordenador, cada botón dice su tecla: espacio tira los dados, 1 y 2 eligen (comprar o subastar, pagar el taxi o usar la carta), Intro confirma (pujar, pagar o terminar turno) y Escape vuelve. En una subasta, P es pasar; en una deuda, B se lo deja al banco. Si no las quieres, apágalas en Ajustes, «Al jugar».
- **«De la casa».** Hay gente que lleva una cinta en la portada de su perfil: la pone la administración a quien es especial. Si te toca, en «Editar perfil» decides si se ve o no.
- **Un logro secreto nuevo, con dos niveles.** Solo una pista: habla gallego. Su medalla cambia de dibujo al subir de nivel.

### Mejorado

- **Las cartas se cierran con el teclado.** Cuando sale una carta de Suerte o de Tesoro Público, pulsa espacio, Intro o Escape para seguir, sin ir a por el ratón. Mientras se da la vuelta no se cierra, para que te dé tiempo a verla.
- **La vitrina, otra vez sin balda.** Tus tres logros vuelven a verse enteros, con cómo se consigue cada uno debajo. Al tocarlos se sigue abriendo su ficha.
- **«Te falta poco» se puede tocar.** En tu perfil y en el inicio, toca uno de esos logros y te cuenta cómo se consigue, cuánto llevas y qué niveles tiene.

### Arreglado

- **Los bots ya no te quitan el color.** Si tienes un color elegido en tu perfil, ningún bot se lo queda ni usa uno que se confunda con él. Tampoco quien no haya elegido ninguno. Si dos personas tenéis el mismo, se lo queda quien se sienta antes, como hasta ahora. En las partidas en marcha puede cambiar algún color: cada persona recupera el suyo.
- **Si solo quedan bots, la partida lo dice.** Cuando pierdes y en la mesa ya no queda nadie más que bots, la partida termina sola, pero ponía «La terminó la administración». Ahora pone «Solo quedaban bots», también en las que ya acabaron así.

### Para quien administra

- API: `standings.reason` y el evento `game_finished` pueden traer un motivo nuevo, `only_bots`. `ended_by_admin` queda solo para las partidas que terminas desde el panel.
- API: `ui_prefs.shortcuts` guarda si cada persona juega con las teclas (encendido de serie).
- En la lista de cuentas de Administración puedes hacer a alguien «De la casa» o quitárselo. Queda en el registro de seguridad.
- API: `PUT /api/admin/users/{id}/house` con `{"on": true|false}`. `house` sale en las listas de cuentas y en `person` de los perfiles; `GET /api/me` trae `house` y `house_shown`, y `PATCH /api/me` acepta `house_shown`.
- Migración: tres columnas nuevas en `users` (`gl_since`, `house` y `house_hidden`). A quien ya tiene el juego en gallego le cuentan todos sus turnos.

## [v3.4.1] — 2027-01-02

### Mejorado

- **Tu ídola, también en el historial.** En el BoyBerry, cada rezo lleva el dibujo de la ídola a la que se rezó, en lugar de las manos.

### Arreglado

- **El premio por ir mucho a la cárcel va con la de tu partida.** «Clientela fija» y su farola salían siempre, aunque no fuerais de Cruising. Ahora, con la casa de la abuela es «Como en casa», con la cárcel de siempre «Reincidente» y en la USC «Siempre a revisión», cada uno con su dibujo.

## [v3.4.0] — 2027-01-02

### Nuevo

- **En el BoyBerry, elige a quién le rezas.** En el Perdón divino le rezas a tu ídola: Bad Gyal, Ariana Grande o Lady Gaga. Cada una tiene su dibujo y te contesta a su manera; escuchan todas igual. La última que elijas te espera la próxima vez, y el resto de la mesa ve a quién le rezas.

### Mejorado

- **El historial dice de quién es cada balance.** Junto a cada turno pone el nombre de quien ganó o perdió ese dinero. Si en el turno de otra persona también cambió el tuyo, lo ves al lado.
- **Tus turnos, de un vistazo.** En el historial llevan fondo y una franja, y cada turno enseña la ficha de quien juega.
- **Los logros de tu gente, en orden.** En el perfil de otra persona, su vitrina es ahora una estantería con sus tres logros a la misma altura. Toca uno y te cuenta cómo se consigue, hasta qué nivel llegó y si tú también lo tienes, o cuánto llevas.
- **Todos sus logros, por grupos.** «Ver sus logros» los enseña repartidos como los tuyos: El reloj, El ladrillo, La noche… Los secretos que aún no conoces van juntos al final.

### Arreglado

- **Trakatrá habla claro.** Al salir de Cruising en el BoyBerry, el texto dice que lo que te da es una propina, no todo tu dinero.

### Para quien administra

- API: `POST /api/games/{id}/actions` acepta `idol` (`badgyal`, `ariana` o `gaga`) al rezar en el BoyBerry, y sale en `state.prayer.idol` y en los eventos del rezo. Sin él, es Lady Gaga, como hasta ahora. La última elegida se guarda en `ui_prefs.idol`.
- API: cada logro de `GET /api/me/profile` y `GET /api/friends/{id}/profile` dice también su grupo (`family`) y cuántos niveles tiene (`of`; vacío en los secretos que quien mira no conoce).

## [v3.3.2] — 2027-01-02

### Arreglado

- **La cárcel del BoyBerry ya se oye en el móvil.** Su música era solo bombo y bajo, tan graves que el altavoz de un teléfono no los da y parecía que no había nada. Ahora llegan también los acordes y la melodía, amortiguados, como desde el piso de arriba.

## [v3.3.1] — 2027-01-02

### Arreglado

- **Lo que escribes en el buzón no da error nunca por culpa del aviso.** Podía pasar, muy de vez en cuando, si dos personas escribían justo a la vez. Lo mismo con las denuncias y las solicitudes de acceso.

## [v3.3.0] — 2027-01-02

### Nuevo

- **Partidas en pausa.** Si en una partida ya no queda nadie jugando, la administración puede pausarla. Nada se mueve hasta que alguien vuelva y toque «Seguir jugando», y nadie pierde tiempo por la pausa. Te llega un aviso cuando se pausa y otro cuando sigue.

### Mejorado

- **El BoyBerry respeta tu tema.** Sus partidas siguen siendo de noche y con los colores del local, pero las esquinas, los bordes, las sombras, los botones y la letra son ahora los del tema que tengas puesto. Antes eran iguales para todo el mundo.

### Para quien administra

- **Pausar y reanudar** una partida en marcha, desde su desglose en «Partidas» o mirándola. La lista marca cuáles están en pausa y en cuáles está **todo en automático**.
- **Salas en espera:** empezar la partida con quienes están dentro, o cerrar la sala. Cerrarla la borra.
- **Al desplegar:** nada especial. Hay una migración, que añade `games.paused_at`.
- API: `POST /api/admin/games/{id}/pause`, `/resume` y `/start`, `DELETE /api/admin/games/{id}` (solo salas) y `POST /api/games/{id}/resume`. Las de administración quedan en el registro de seguridad.

## [v3.2.1] — 2027-01-02

### Mejorado

- **El juego sigue igual.** Esta versión solo mejora el panel de administración.

### Para quien administra

- **Cada partida, de un vistazo.** En «Partidas» del panel, toca una fila y se despliega debajo quién va por delante, cuánto dinero y cuántas propiedades tiene cada cual, a quién le toca y cuándo empezó. «Mirar» sigue abriendo la partida entera.
- **La flecha de una partida que estás mirando vuelve al panel,** a la misma lista de la que saliste. Antes llevaba a tus partidas.

## [v3.2.0] — 2027-01-02

### Nuevo

- **El juego se acuerda de ti.** Si llevas dos semanas sin ninguna partida, o si la banca lleva una semana jugando por ti en alguna, te llega un aviso. Hay varios textos distintos, cada vez se espacian más y al tercero paran. Nunca llegan de noche ni en vacaciones, y se quitan en Ajustes, en los avisos de la app.

### Mejorado

- **Política de privacidad y cookies al día.** Cuenta mejor qué avisos mandamos, qué ve la administración, quién te ve en una sala pública y cuánto duran las copias de seguridad. Al entrar te pedirá que la aceptes.

### Arreglado

- **Al borrar tu cuenta se borran también** las notas de tus intercambios y tu solicitud de acceso. Y «Descargar mis datos» incluye ahora tus ofertas de intercambio.

### Para quien administra

- **Migración nueva** (`users.nudged_at` y `game_participants.autopilot_since`): se aplica sola al desplegar. Quien ya estaba en automático empieza a contar ese día.
- **Los registros del frontend ya no guardan la IP** ni las claves de los enlaces del correo.
- **Estos avisos van al móvil.** Solo el último de cada tipo puede ir por correo, si no llega a ningún dispositivo. Los plazos están en `services/comeback.py`.

## [v3.1.0] — 2026-12-27

### Nuevo

- **Cada tablero puede tener su banda sonora, y cambia con lo que pasa.** La administración puede poner pistas para la partida normal, la puja abierta, la cárcel, el Perdón divino, la Noche de farolas y el final. Si hay varias, suenan al azar; donde no hay ninguna, sigue la música de siempre. Como hasta ahora, solo la oye quien la activa en Ajustes.

### Mejorado

- **«Borrar» lleva una papelera** en lugar del triángulo de aviso.
- **El juego abre un poco antes,** sobre todo con mala cobertura: pide un tercio menos de ficheros.
- **Cada pestaña del navegador dice dónde estás:** «Entrar», «Nueva partida», «Privacidad»… Antes, 11 pantallas ponían solo «PtasPoly».
- **Tus partidas, invitaciones y perfiles no salen en los buscadores.** Solo las páginas públicas, cada una con su descripción.
- **Lo que dejas en el buzón avisa al momento.** La administración se entera de cada uno, y no solo del primero del día. Lo mismo con las denuncias y las solicitudes de acceso.

### Arreglado

- **Los mensajes del chat ya no se descuadran.** Con un nombre largo, el botón bajaba a otra línea y dejaba un hueco encima del texto. Ahora todos se ven igual: la ficha, el nombre, la fecha debajo y el botón siempre a la derecha.
- **Con la letra más grande,** las pestañas de la partida caben enteras en una ventana mediana.
- **Tu mensaje sale una sola vez y ninguno desaparece,** aunque alguien escriba o juegue justo mientras lo envías.
- **La portada y la ayuda ya no dan un salto al abrirse.** El pie de página salía arriba y bajaba de golpe al llegar el texto.

### Para quien administra

- **«Banda sonora», nuevo en Administración:** eliges un tablero y subes pistas MP3 o M4A a cada situación (partida normal, puja, cárcel, Perdón divino, Noche de farolas y final). Puedes escucharlas, renombrarlas, cambiarlas de situación, dejarlas en silencio o borrarlas. Hasta 10 MB cada una y 150 MB entre todas.
- **Las pistas no entran en las copias de seguridad,** para no llenar su disco. Guarda tus ficheros: si restauras una copia, los tableros vuelven a la música del juego hasta que las subas otra vez.
- **Dos personas pueden activar la verificación en dos pasos a la vez.** Si coincidían en el mismo instante, a una le daba error.
- **Avisos de administración al móvil y también al correo,** por cada mensaje, denuncia o solicitud. Lo que llega en los 15 minutos siguientes va junto en el próximo aviso. Antes salía uno al día como mucho, y el correo solo si fallaba el móvil.
- **Respetan tus horas de silencio.**
- **El menú dice cuánto queda por atender,** junto a «Administración» y con un punto en tu ficha. Baja al contestar, archivar o resolver.
- **El buzón del panel dice por dónde te llegan los avisos,** y te lo advierte si no te puede llegar ninguno. «Sin leer» pasa a llamarse «Sin contestar».
- `e2e/layout.mjs` comprueba el chat con nombres largos, una imagen, una casilla y la letra más grande. Falla si las cabeceras no miden lo mismo.
- **`http://ptaspoly.rexwithluv.dev` lleva a `https://`.** Antes contestaba «404 page not found». Solo cambia esa dirección, con una entrada nueva en `deploy/k8s/ingress.yaml`.
- **`robots.txt`, `sitemap.xml` y `favicon.ico` propios.** Los dos primeros se generan al construir, con la dirección de la instancia (`SITE_URL`).
- **Un fichero que no existe contesta 404** (`/.env`, `/wp-login.php`…). Antes, cualquier dirección contestaba «200» con la app.
- `e2e/flows.mjs` recorre todo lo anterior (`FLOWS=web`), y mide que nada salte al cargar.
- **Al desplegar:** nada especial. La base de datos se actualiza sola, con dos tablas nuevas para las pistas.

## [v3.0.0] — 2026-12-26

### El BoyBerry

- **Tablero nuevo: BoyBerry.** Una noche en el local, de la calle Valverde a los sofás, con el letrero en neón y la bola de espejos en el centro. Después de cuatro casiñas llega el gloryhole. Los precios y los alquileres son los de siempre.
- **Y con su propio aspecto.** Mientras tienes abierta una partida del BoyBerry, toda la pantalla se viste de noche y de neón, sea cual sea tu tema. Al salir vuelve el tuyo.
- **Once fichas que solo salen en ese tablero,** cada una con su color: mora, abanico, bola de espejos, cóctel, antifaz, labios, candado, berenjena, melocotón, salpicadura y tacón. En la sala, «Cambiar ficha» te deja elegir entre las libres.
- **Aquí se le reza a Lady Gaga.** El Perdón divino tiene su propia confesión, con doce situaciones de noche de fiesta, y sus propias respuestas. Las reglas son las mismas.
- **Cada carta del BoyBerry tiene dos frases,** y sale una u otra. En «Tableros» puedes leer las dos.
- **Siete logros que solo se consiguen en el BoyBerry,** con dos portadas, un marco de neón y un título de premio. Y la noche guarda algún secreto más.
- **El podio, en el escenario:** con su cortina, su bola de espejos y su neón.
- **Música propia: perreo.** Con su bajo gordo y una voz robótica que suelta algún «uah». Cambia en Cruising, en el cuarto oscuro, al rezar, en las subastas y al final. Como toda la música, está apagada hasta que la actives en Ajustes.

### Inicio y «O Xornal»

- **El Inicio, nuevo: tu gente en una plaza.** Quien te espera, delante y con su frase; después, quien está jugando. La plaza cambia con la hora, algún día orballa y de noche se encienden las farolas. Toca a una amistad para abrir su perfil.
- **El juego se viste en las fiestas.** En Navidad nieva, hay luces bajo la barra y tu gente lleva gorro; en la noche de Reis, corona. También en Entroido, San Xoán, el Orgullo y Samaín. Empieza y acaba solo, según la fecha. Se apaga en Ajustes, «Apariencia», «Decorar en las fiestas».
- **«O Xornal» es ahora el tablón de noticias de tu gente.** Victorias, bancarrotas, iglesias y alquileres grandes de tus partidas y de tus amistades, con la más sonada en portada. Ya no sale solo una vez al día.
- **Reacciona a las noticias** con «¡Viva!», «Jajá» o «Pésame». Una por noticia, y puedes cambiarla o quitarla.
- **De una partida que no juegas** solo se cuenta lo que hizo tu amistad: ni qué partida es ni con quién. Si no quieres salir, oculta tus últimas partidas en tu perfil.
- **Tus números ya no están en el Inicio:** ahora viven en tu perfil.
- **En el móvil, «Buscar partida» y «Nueva partida» van juntos** debajo del título de tus partidas.

### Tu perfil y tus amistades

- **Tu perfil es ahora una página que pueden visitar tus amistades.** Con una portada de tu color, tu ficha, una frase tuya, tus números y tus últimas partidas. Solo la ven ellas, y puedes ocultar los números y las partidas.
- **El perfil de cada amistad.** Toca su nombre en «Amistades»: verás cómo os va cuando jugáis en la misma partida (victorias, alquileres, subastas y bancarrotas) y podrás retarla a una partida con un botón.
- **El perfil de tus amistades, desde la partida.** Toca su nombre en la lista de la partida.
- **Todas tus estadísticas.** Un botón bajo «Tus números» las abre por temas: partidas, dinero, propiedades, tratos y suerte, con lo que más te sale en los dados. También cuentan las partidas de antes, pero no las de práctica. Si ocultas tus números, tampoco se ven estas.
- **Tu escritura, para compartir.** Una imagen con tu ficha, tu frase y tus números, para mandarla por donde quieras o guardarla. Si ocultas tus números, no salen.
- **Cuatro portadas para elegir:** la villa, la ría, la noche y el campus. Y una frase de hasta 80 letras.

### Logros

- **Logros: 93, y once son secretos.** Por madrugar, por levantar iglesias, por quedarte sin blanca, por ganar en pocos turnos... Algunos tienen varios niveles. Están en «Logros», en el menú de tu cuenta y en tu perfil, con lo que llevas de cada uno.
- **Los de tus partidas de antes también cuentan.** La primera vez puedes encontrarte unos cuantos por reclamar.
- **Reclámalos y llévate el premio:** portadas nuevas para el perfil, marcos para tu ficha y títulos bajo tu nombre. Te los pones al momento o cuando quieras, en «Editar perfil».
- **Tu vitrina.** Elige tres logros para enseñarlos en tu perfil y en tu escritura. En «Te falta poco» ves los que tienes más cerca.
- **«O Xornal» cuenta los logros de tu gente.** Los secretos, sin decir cuál es. Si no quieres que se vean los tuyos, ocúltalos en tu perfil.

### En la partida

- **Aprende jugando.** Una partida de práctica con dos bots que contestan al momento, sin reloj y con un consejo la primera vez que pasa cada cosa. Diez rondas, y la dejas cuando quieras. Se ofrece al crear la cuenta, en el Inicio si aún no has jugado, y en «Cómo se juega». No cuenta para tus números ni para los logros, ni manda avisos.
- **Al acabar, un podio en plena fiesta.** Las tres primeras fichas en su escalón, con corona, luces y confeti, y debajo el resto, con cuánto terminó cada quien, quién se arruinó y quién se fue. También en las partidas que ya habías acabado.
- **Las estadísticas de cada partida.** Alquileres, propiedades, subastas, tratos y suerte de cada quien, y la casilla que más dio. Están siempre en «Historial». Al acabar se suman los **premios de la partida** («El sablazo», «Clientela fija»...) y **cómo fue el patrimonio** ronda a ronda.
- **Toca cualquier casilla del tablero y te cuenta qué pasa ahí.** En la cárcel ves quién está dentro, cuántos intentos lleva, quién está solo de visita y cómo se sale. También la Salida, los impuestos, las cartas y el Furancho. Y en todas, quién está ahí ahora.
- **La cárcel, a tu gusto.** Cruising sigue siendo la de siempre, pero al crear la partida puedes cambiarla por la casa de la abuela o por la cárcel de toda la vida. Cambian el nombre, los dibujos y las cartas; las reglas son las mismas.
- **Se ve para quién es cada tablero.** «Para todo el público», «Subidito de tono» o «+18», al crear la partida, al buscarla y en la sala antes de unirte. Con la casa de la abuela o la cárcel de siempre, el tablero de Tui-Vigo pasa a ser para todo el público.
- **Y puedes quitar lo +18.** En Ajustes, «Al jugar», marca «Ocultar lo +18» y no lo verás al crear ni al buscar partida. Las que ya juegas siguen ahí.
- **Contraofertas mucho más claras.** Se abre lo que te ofrecen y lo cambias en una sola pantalla: quitas, añades o tocas el dinero. Lo que cambias queda marcado («antes 200», «añadida», «quitada») y la otra persona lo ve al recibirla. En «Anteriores» ahora se lee qué se ofrecía en cada trato.
- **Un trato a medias ya no se pierde.** Mira el tablero o el chat y, al volver, sigue como lo dejaste. También las contraofertas y el mensaje que estabas escribiendo.
- **En el chat, siempre ves lo que acabas de escribir.** Al enviar un mensaje, la lista va hasta él. Si estás leyendo mensajes antiguos y escribe otra persona, no se mueve.

### Tu cuenta

- **Ya no hace falta invitación.** Cualquiera crea su cuenta y empieza a jugar al momento. Las invitaciones siguen funcionando y llevan directas a su partida.
- **Una portada para quien aún no tiene cuenta.** Cuenta de qué va el juego, con el tablero y los pasos para empezar, y desde ella se crea la cuenta o se entra. Al compartir la dirección sale una tarjeta con su imagen.
- **El enlace de tu sala vale para todo el mundo.** Quien no tenga cuenta la crea y llega a tu sala, sin buscarla después. Lo mismo al entrar, al recuperar la contraseña y con los enlaces de amistad.
- **«Ver contraseña»** en todos los campos donde se escribe.
- **Crear la cuenta es más corto,** y si algo está mal te lo dice junto a su campo. También al entrar, en tu contraseña y tu correo, y en la verificación en dos pasos.
- **Confirma tu correo.** Hay tres días para hacerlo mientras juegas. Si se pasan, la app te lo pide antes de seguir, y ahí mismo puedes pedir otro enlace o corregir el correo. Si tu cuenta es de antes y no lo confirmaste, tienes siete días.
- **Las imágenes del chat** se pueden enviar en cuanto confirmas tu correo.
- **Los correos, con el aspecto del juego.** El botón dice lo que hace («Confirmar mi correo», «Jugar mi turno»), y se leen bien en claro y en oscuro.
- **Cambian las condiciones y la privacidad:** al entrar te pedirá que las leas y las aceptes. Ahora explican cómo se crea la cuenta, quién ve tu perfil y tus logros y qué sale en «O Xornal».

### Avisos y novedades

- **Un buzón para contar lo que quieras.** Una idea, una queja, algo que falla o algo que te gusta: está en el menú de tu cuenta. Solo lo lee la administración, y si te contesta te llega un aviso y lo lees ahí mismo. El aviso se apaga en Ajustes, y puedes borrar lo que enviaste.
- **Un aviso cuando hay versión nueva.** Solo si trae novedades de verdad, una vez por versión y nunca en tus horas de silencio. Se apaga en Ajustes, en «Avisos».
- **Esta versión se estrena con dibujos.** En «Novedades», seis tarjetas con lo más grande y, debajo, la lista completa plegada por apartados.
- **Las versiones antiguas, recogidas.** «Novedades» abre con lo último y guarda el resto en «Versiones anteriores».

### Arreglado

- Si dos personas cambiaban la contraseña, denunciaban o pedían acceso en el mismo instante, una podía encontrarse un error.
- Un ajuste recién cambiado, como el tema, podía perderse al salir de la página al momento o sin conexión.
- Una contraoferta podía acabar en otra persona y cerraba la oferta original.
- En el móvil, al tocar un nombre de la lista de «@» se cerraba el teclado y la mención no se ponía.
- La casilla «Salida» se cortaba en el móvil.
- Una invitación abierta con la sesión iniciada te dejaba en el Inicio. Ahora te lleva a la partida.
- En un dispositivo nuevo salía otra vez la bienvenida. Ahora solo se ofrecen los avisos, una vez.
- Si un enlace del correo ha caducado, ahí mismo puedes pedir otro.
- Si algo falla al activar los avisos, al aceptar las condiciones o al pedir más partidas terminadas, la app lo dice.
- En el Inicio, si te toca jugar, eso va lo primero.
- Las subastas que esperan tu puja van antes que lo demás y, en el móvil, la barra de abajo te lleva a ellas.
- **«Terminar el turno solo» ya funciona siempre.** Antes solo contaba justo después de tirar, así que si comprabas algo o volvías a abrir la partida, no terminaba. Ahora la cuenta atrás sale en cuanto no te queda nada que decidir. Si la paras, o te pones a edificar o a hipotecar, ese turno lo terminas tú.
- **«Jugar en automático» ya no ocupa media pantalla.** Es una sola línea, siempre en el mismo sitio, para ponerlo y quitarlo cuando quieras.
- **Con teclado, la barra espaciadora tira los dados.** Menos en el chat o mientras escribes.
- En «Propiedades», el filtro «Libres» desaparece cuando ya no queda ninguna libre.
- Al salir de una sala que has creado, la app pregunta antes y dice quién se queda con ella, o que se borra.
- En la sala, pulsar dos veces seguidas ya no repite la acción.
- En el móvil, si la partida acaba mientras miras otra pestaña, la barra de abajo te lo dice y te lleva al final.
- En el móvil, un aviso podía tapar lo que se te estaba preguntando, por ejemplo al aceptar un trato. Ahora sale arriba.
- Si acabas de crear la cuenta, el Inicio te propone tu primera partida, y no insiste con la de práctica si has dicho «Ahora no».
- El Inicio enseña las salas en las que esperas cuando no te toca en ninguna partida.
- Los tratos se leen mejor: «Paseo da Corredoira y 10 ptas», sin una coma en medio.
- Una sala completa lo dice, en lugar de enseñar un «Unirme» que no funcionaba.
- Con el tema Burbuja, las casillas del tablero y los botones altos ya no salen ovalados.
- En la sala, los nombres cortos de los bots caben en una línea en el móvil. Y al invitar amistades, el botón pide que elijas a alguien en lugar de decir «Invitar a 0».
- Con la letra «Muy grande» en un móvil pequeño, el botón «Jugar» de tus partidas ya no se sale de la pantalla.
- Con el teclado, lo que tienes seleccionado ya no queda escondido debajo de las barras fijas.
- Con la verificación en dos pasos, cambiar la contraseña desde el correo ya no te deja entrar sin el código.

### Para quien administra

- **Las solicitudes de acceso se leen bien en el móvil:** los botones van debajo del correo.
- **La decoración de las fiestas** va por la fecha del dispositivo, sin nada que configurar (`frontend/src/lib/season.ts`). La preferencia es `ui_prefs.festive`, sin migración.
- **Copias cifradas fuera del servidor,** preparadas y apagadas. Se encienden poniendo cuatro claves en el Secret (`docs/DEPLOY.md`, sección 6). Con el registro abierto conviene, igual que los avisos por si algo se para (sección 7).
- **Cuentas, por páginas.** «Usuarias» dice cuántas hay y tiene «Ver más», filtros («Sin confirmar» y «Desactivadas») y búsqueda por @nick. Antes se cortaba en 100 sin avisar.
- **Confirmar un correo a mano,** para quien no reciba el mensaje. Queda en el registro de seguridad.
- **«Ver su cuenta»** desde una denuncia, y «Anular» en cada invitación.
- **Con el registro abierto, la sala comparte un solo enlace.** Si lo cierras, vuelven las invitaciones con código.
- **Las estadísticas de una partida,** en `GET /api/games/{id}/stats` para quien juega y en `GET /api/admin/games/{id}/stats` para administrar. Salen del historial, sin tablas nuevas, y no dicen el patrimonio hasta que la partida acaba.
- **Rutas nuevas de administración:** `GET /api/admin/accounts`, `POST /api/admin/users/{id}/confirm-email` y `DELETE /api/admin/invitations/{code}`. `GET /api/admin/users` sigue respondiendo y se quitará en la siguiente versión.
- **En la API,** `POST /api/auth/reset-password` responde `{"two_factor": true}` y no abre sesión si la cuenta tiene verificación en dos pasos, y `POST /api/auth/forgot-password` acepta `next`, una dirección de la propia app.
- **Los correos** llevan el logo desde `PTASPOLY_PUBLIC_URL`. Para verlos todos sin enviarlos: `backend/scripts/preview_mails.py`.
- **Al desplegar no hay que hacer nada especial:** `git pull` y `kubectl apply -k .`, como siempre. Se ha ensayado desde la v2.54.1 con partidas reales, también la vuelta atrás.
- **Los nombres `CASINA_*` siguen valiendo,** aunque se anunció que dejarían de hacerlo en la v3.0. El log avisa de los que queden.
- **`scripts/rehearse-release.sh`,** nuevo: ensaya en tu ordenador la actualización desde la versión publicada, y la vuelta atrás.
- **El registro queda abierto al actualizar.** Se cierra en Administración, «Solicitudes», quitando «Registro abierto»; entonces vuelve «Pide acceso». A partir de 200 cuentas nuevas en 24 horas se para solo hasta el día siguiente (`PTASPOLY_OPEN_REGISTRATIONS_PER_DAY`).
- **Confirmar el correo** solo se exige si hay SMTP configurado, y nunca a las cuentas de administración. Migración `d5b9e3a7c182`: `users.verify_by` (siete días para las cuentas sin confirmar que ya existen) y la tabla `server_settings`.
- **El buzón, en su pestaña de Administración.** Contesta una vez cada mensaje o archívalo; quien escribió ve la respuesta como del juego, sin tu nombre. Avisa una vez al día como mucho. Lo ya contestado o archivado se borra a los 365 días (`PTASPOLY_RETENTION_FEEDBACK_DAYS`). Migración `e6f1a4c8d293`, con la tabla `feedback`.
- **Cinco migraciones más:** `b6c8d0e2f4a7`, con tres columnas en `users` (`motto`, `cover` y `profile_hidden`); `681706e91f56`, con la tabla `news_reactions`; `5e9c1a7b3d04`, con las tablas `achievements` y `game_feats` y las columnas de los premios en `users`; `c4e7a1d2b9f6`, con la columna `notified_version`; y `a8d3f0c61e57`, con la columna `games.practice`. No tocan los datos que ya hay.
- **Tipo de aviso nuevo `new_version`:** push activado y correo desactivado por defecto. Lo manda el worker al arrancar con una versión `vX.Y.0`; los parches no avisan.
- **Las contraofertas,** en la API: `answers` trae la oferta a la que responden. `POST /api/games/{id}/trades` rechaza las que no cambian nada (`counter_same`) y las que van a otra persona (`counter_other`).
- **Las cárceles se definen en `config/jails.yaml`,** y sus frases en `lib/i18n/*.ts` con la clave `…@<id>`. No hay migración: cada partida guarda la suya en su copia del tablero.
- **Los logros los calcula el worker.** Al arrancar lee poco a poco las partidas que ya existen, así que los logros de antes pueden tardar un rato en salir. No hay que hacer nada.
- **Rutas nuevas de la API:** `GET /api/me/profile` y `GET /api/friends/{id}/profile`, que responde 404 a quien no tiene amistad con esa persona; `GET /api/me/achievements`, `POST /api/me/achievements/claim` y `PUT /api/me/news/{id}/reaction`.
- **El Inicio se lee ahora de `GET /api/me/plaza`.** `GET /api/me/home` sigue respondiendo a las apps que aún no se han recargado, y se quitará en la siguiente versión. Desaparece `POST /api/me/paper-seen`.
- **Sube la versión del texto de privacidad (7),** así que cada cuenta la acepta al volver a entrar.
- **La portada está en `/hello`,** y a ella va quien abre la dirección sin sesión; la app instalada sigue yendo a «Entrar». Lee `GET /api/public/boards`, sin cuenta y con límite por IP, que nunca devuelve los tableros +18. Si sirves el juego en otra dirección, constrúyelo con `SITE_URL` para que la tarjeta al compartir encuentre su imagen.
- **Partidas de práctica,** en la API: `POST /api/games/practice` y `DELETE /api/games/{id}/practice`. Los bots juegan en la misma petición. No salen en las cifras de administración y el worker las borra tras 7 días sin tocarlas. Si vuelves a la versión anterior, las que haya quedan como abandonadas.
- **Las fichas del BoyBerry se guardan por partida,** como hasta ahora: no necesitan migración.
- **Librerías al día:** Svelte 5.63, DOMPurify 3.5.2, marked 18.4.2 y `actions/cache` 6.
- **Pruebas en paralelo.** El CI reparte las pruebas largas entre varias máquinas, y un solo trabajo, «all tests», dice si todo ha pasado. Con variables como `SMOKE_PARTS` o `LAYOUT_PART` se puede pasar solo una parte en local (ver `CLAUDE.md`).

## [v2.54.1] — 2026-12-24

### Mejorado

- **En automático o de vacaciones puedes pujar igual,** mientras la subasta siga abierta. Si ya habías pujado, tu puja cuenta.
- **«Han respondido 1 de 2» solo cuenta a quien se espera,** así se ve quién falta de verdad.

### Arreglado

- **Las subastas ya no se quedan congeladas cuando alguien está en automático.** Se cierran en cuanto responde el resto, sin esperar hasta 12 horas. Con quien está de vacaciones pasa lo mismo.

### Para quien administra

- **Las subastas que ya estaban congeladas se cierran solas** a los pocos segundos de actualizar, si solo faltaba gente en automático o de vacaciones. No hay migración ni pasos nuevos.

## [v2.54.0] — 2026-12-23

### Nuevo

- **Cuatro dibujos más:** Cruising, los tratos, la Noche de farolas y el Perdón divino.

### Mejorado

- **Los dibujos de «Cómo se juega», nuevos.** Están hechos con las piezas del propio juego (fichas, calles, dados y botones) y con los colores de tu tema, también en modo oscuro.
- **En el ordenador, cada dibujo va al lado de lo que explica,** sin huecos vacíos en medio de la página.

## [v2.53.0] — 2026-12-23

### Mejorado

- **Mejoras en el panel de administración.** En tus partidas no cambia nada.

### Para quien administra

- **Resumen con lo que hay que hacer primero.** Solicitudes, denuncias, partidas atascadas y avisos sin enviar, cada una con su botón; o «Todo al día». Debajo, cuentas, partidas, avisos y seguridad en cuatro tarjetas.
- **Las partidas paradas tres días también cuentan como atascadas en el Resumen.** Hasta ahora solo salían las que tenían el turno vencido.
- **Usuarias y Partidas, más cómodas en el móvil.** Filas cortas: tocas una cuenta y se abre un panel con sus datos y sus acciones; tocas una partida y la miras. En el ordenador, las dos son tablas, y las partidas atascadas van primero.
- **Los filtros van en una sola fila que se desliza** en el móvil, en lugar de ocupar tres.

## [v2.52.0] — 2026-12-23

### Mejorado

- **La sala de espera, como una mesa.** Ves todos los asientos: quién está, con su ficha, y cuántos quedan libres. Debajo, tres botones iguales para llenarla: «Invitar amistades», «Añadir bot» y «Compartir enlace».
- **Sabes a qué vas a jugar antes de empezar.** La sala enseña el tablero, el ritmo de los turnos, el dinero y las reglas elegidas, y «Ver todas las reglas» abre la lista completa. Quien llega con el enlace lo ve antes de unirse.
- **«Empezar partida», siempre a mano.** En el móvil y en la tableta se queda fijo abajo; en el ordenador, a la derecha. Si aún falta gente, lo dice debajo.

## [v2.51.0] — 2026-12-23

### Mejorado

- **Perdón divino: si solo quedáis dos, Dios contesta al momento.** Antes, quien rezaba se saltaba sus turnos unos minutos y la otra persona jugaba sola. Ahora Dios ve que sois dos, responde en el acto y dice lo que piensa. Vale para las partidas nuevas; las que ya están en curso siguen igual.

## [v2.50.0] — 2026-12-23

### Nuevo

- **Bots desde el principio.** Al crear una partida o una revancha ya puedes elegir cuántos bots se sientan, igual en el móvil, en la tableta y en el ordenador. En la revancha se suman a los que ya jugaron. En la sala sigue estando «Añadir bot».

## [v2.49.0] — 2026-12-23

### Mejorado

- **El Perfil del móvil cabe casi en una pantalla.** Tu ficha y tus números arriba y, debajo, una fila para cada cosa. Tocas la que quieras cambiar y se abre su panel. El color libre sigue ahí: «El color que quieras».
- **Ajustes, con un índice.** En el móvil ya te dice cómo lo tienes todo («Con sonidos, sin música») y cada sección abre su página, con tarjetas cortas. En el ordenador, el índice va a la izquierda y ves una sección cada vez.
- **En Ajustes casi todo se guarda solo.** Lo tocas y sale «Guardado». La contraseña, el correo, las vacaciones y borrar la cuenta siguen con su botón.
- En el ordenador, el Perfil enseña a la izquierda cómo te ven, y una barra abajo te avisa si te queda algo sin guardar.

## [v2.48.3] — 2026-12-23

### Mejorado

- **Lo que has elegido se reconoce igual en toda la app.** Borde del color del tema, letra en negrita y una marca en la esquina. Lo verás en los filtros, al crear una partida, en las pujas rápidas y en Ajustes.
- «Te toca pagar» y Administración cambian de sección con pestañas subrayadas, como Ajustes y Amistades.

## [v2.48.2] — 2026-12-23

### Mejorado

- **Si debes dinero, lo ves nada más entrar.** En el móvil y en la tableta, un botón abajo dice cuánto te toca pagar y te lleva a la tarjeta. También con la Noche de farolas y el Perdón divino.
- Al ganar, el final de la partida te dice «¡Ganaste!» en lugar de tu nombre.
- En el móvil, «Te toca» en Inicio se lee mejor, con «Jugar» a todo el ancho, y el sello de O Xornal ya no tapa el título.
- Al crear la cuenta, la ficha elegida se marca igual que en el Perfil.

### Arreglado

- **Arreglado: una partida que no se abre.** Si no existe, la app lo explica; si falla la conexión, puedes reintentar. Antes salía «404» o se quedaba en «Cargando…».

### Para quien administra
- En «Usuarias», en el móvil, los botones ya no tapan el correo.

## [v2.48.1] — 2026-12-23

### Mejorado

- **Cartas con más sabor de aquí.** Algunas cartas de Suerte, del Tesoro Público y del Botellón cambian de texto, no de efecto: el dentista te encuentra una muela picada de tanto pan de millo, cae lluvia mojatontos y tu madre te grita por el táper. Las verás en las partidas nuevas; las que ya están en marcha siguen con sus cartas de siempre.

## [v2.48.0] — 2026-12-23

### Nuevo

- **Edifica en toda la calle con un solo botón.** Cuando tienes un grupo completo, encima de sus calles aparece «+1 casiña en cada calle», con el precio total. Si van desiguales, el botón es «Igualar las calles».
- Si no te llega, el botón te dice cuánto te falta, y no construye a medias. Los botones de cada calle siguen donde estaban.

### Mejorado

- En el historial, edificar en todo el grupo sale en una sola frase.

### Para quien administra
- Acción nueva del motor, `build_group`, y `group_builds` en la respuesta de cada partida. No cambia ninguna regla: también funciona en las partidas en curso. Sin migración.

## [v2.47.0] — 2026-12-23

### Mejorado

- **Los temas, repasados.** Quedan cuatro: Tradicional, Casiña, Burbuja y Rúa. En cada uno, los botones y las tarjetas tienen ahora la misma forma en todas las pantallas, y los botones secundarios se distinguen mejor del fondo.
- **Duro se retira.** Si lo tenías puesto, verás Tradicional. Puedes elegir otro en Ajustes, en «Apariencia».
- **Los botones delicados se reconocen sin fijarse en el color.** Abandonar una partida o borrar la cuenta llevan borde y un icono de aviso, y ya no se confunden con el botón principal.

### Arreglado

- **Arreglado: Tradicional en modo oscuro.** En las tarjetas de «Propiedades» casi no se leían los nombres ni los alquileres, y en los tableros pequeños no se veía el dibujo del centro.
- **Arreglado: el texto de ejemplo de los campos vacíos** se lee también en modo oscuro.

### Para quien administra

- `ui_prefs.theme` ya no admite `duro` como tema propio: se guarda y se devuelve como `tradicional`, también si lo manda una app abierta de antes. Sin migración.
- Los temas comparten una sola regla de botón y otra de tarjeta (`app.css`), con los valores de cada uno en `themes.css`. `e2e/contrast.mjs` comprueba más parejas de colores.

## [v2.46.3] — 2026-12-23

### Mejorado

- **Inicio, Partidas y Amistades cargan antes**, sobre todo si has jugado muchas partidas.

### Para quien administra

- **Repaso de la base de datos.** La lista de partidas hacía varias consultas por cada partida y ahora hace doce en total. El panel de partidas ya no recorre el historial de todas. Medido con 500 partidas y 570.000 eventos: la lista pasa de 353 a 57 ms, Inicio de 517 a 154 ms y el panel de 666 a 67 ms.
- **Migración nueva, solo de índices:** añade uno a `game_events` y quita cuatro repetidos. Se aplica sola al desplegar y no cambia ningún dato.

## [v2.46.2] — 2026-12-23

### Mejorado

- **Tus ajustes, iguales en todos tus dispositivos.** El tema, el sonido, el chat y lo demás se aplican nada más entrar, y lo que cambias en el móvil llega al PC al volver a él, o en un minuto si ya lo estás usando.

### Arreglado

- **Arreglado: un ajuste que volvía atrás.** Tocar algo en un dispositivo ya no deshace lo que habías cambiado en otro.

## [v2.46.1] — 2026-12-23

### Arreglado

- **Arreglado: crear la cuenta a la vez que otra persona con el mismo nombre.** A una de las dos le salía un error. Ahora las dos entran, cada una con su `@nick`.

## [v2.46.0] — 2026-12-23

### Mejorado

- **Muchas subastas a la vez, en una lista.** Si hay varias abiertas, salen juntas, con una línea cada una, y ya no llenan la pantalla. Arriba están las que te falta contestar y debajo las demás, en el orden del tablero. «Tu puja» abre la suya ahí mismo. Con una sola subasta, todo sigue igual.

## [v2.45.0] — 2026-12-23

### Nuevo

- **Música también en los menús.** Si tienes puesta la música de fondo, ahora suena también en el inicio, Partidas, Amistades, la sala de espera y los Ajustes, con una pieza tranquila. Al entrar en una partida se va fundiendo con la de su tablero. Sigue viniendo apagada, y se pone y se le cambia el volumen donde siempre: en Ajustes.

### Mejorado

- **La música de subasta, solo si te toca pujar.** Suena mientras te quede alguna subasta sin contestar. En cuanto pujas o pasas en todas, vuelve la del tablero, aunque sigan abiertas.

### Arreglado

- **Arreglado: ajustes que no se guardaban.** Si cambiabas dos cosas muy seguidas en Ajustes, a veces se perdía la segunda.

## [v2.44.1] — 2026-12-23

### Nuevo

- **Pujar con Intro.** En una subasta, escribe la cantidad y pulsa Intro: puja eso, igual que el botón «Pujar». Si la cantidad no vale, no se envía nada y te sigue diciendo por qué.

## [v2.44.0] — 2026-12-23

### Mejorado

- **Tu dinero, siempre a la vista.** Arriba, estés en el tablero, el chat, el historial, los tratos o las propiedades: en el ordenador y la tableta, en la franja del turno; en el móvil, debajo del nombre de la partida. Cuando cambia, enseña un momento cuánto ha subido o bajado.

## [v2.43.0] — 2026-12-23

### Nuevo

- **Imágenes en el chat.** Pega una captura con Ctrl+V (Cmd+V en Mac) en la caja del chat, o elige una foto con el botón de la imagen, que en el móvil abre la galería o la cámara. Antes de enviarla ves una miniatura que puedes quitar, y puede ir sola o con un texto. Se ven siempre en el chat y, al tocarlas, en grande. La foto se reduce en tu dispositivo y pierde por el camino los datos ocultos de la cámara, como el lugar donde se hizo. Solo la ven quienes juegan esa partida, y se puede denunciar como cualquier mensaje. Se borran 30 días después de que termine la partida: el mensaje se queda y, en lugar de la imagen, pone «Imagen caducada».

### Mejorado

- **Política de privacidad al día.** Explica las imágenes del chat (cómo se reducen y pierden los datos de la cámara, quién las ve y cuándo se borran) y las denuncias y bloqueos: qué guarda una denuncia, que la administración lee el mensaje denunciado, cuánto se conserva y que ni denunciar ni bloquear avisan a la otra persona. Al entrar te pedirá aceptarla de nuevo, una sola vez.

### Para quien administra

- **Cuánto crece la base de datos.** Las imágenes se guardan en MariaDB, en la tabla nueva `game_message_images` (migración `f2a4c6e8b0d1`), porque el backend no tiene volumen para ficheros. El navegador las deja en 1600 px como mucho, en WebP o JPEG: suelen ocupar entre 100 y 400 KB, y el servidor rechaza las de más de 2 MB.
- Se borran con su mensaje: al borrarlo quien lo escribió, al borrar la cuenta y cuando la limpieza borra una sala. Salen en «Descargar tus datos» de quien las envió.
- La política de privacidad sube a la versión 6: imágenes del chat y su plazo (marcador nuevo `{chat_image_days}`), y las denuncias y bloqueos de la v2.17.0, con el plazo de las denuncias revisadas (marcador nuevo `{report_days}`, de `PTASPOLY_RETENTION_REPORT_DAYS`, 365 por defecto). A cada persona se le pedirá aceptarla otra vez al entrar. Las condiciones de uso no cambian.
- El servidor comprueba la firma del archivo (solo JPEG, PNG y WebP; nunca se fía del tipo que dice el navegador), su tamaño en píxeles (4096 como mucho) y vuelve a quitar los metadatos (EXIF, XMP, textos).
- API: `POST /api/games/{id}/messages` acepta `image` (base64) con texto o sin él, y cada mensaje trae `image: {width, height, type}`. `GET /api/games/{id}/messages/{mid}/image` sirve el archivo solo a quien tiene plaza en la partida, con `Cache-Control: private`; ni quien mira desde fuera ni la vista de espectador de la administración la reciben. Errores nuevos: `image_invalid` (422), `image_too_big` (413), `image_limit_game` e `image_storage_full` (409), `image_limit_day` (429).
- Moderación: en «Denuncias», un mensaje con imagen la enseña (`GET /api/admin/messages/{mid}/image`, solo si alguien lo denunció) y tiene el botón «Borrar la imagen» (`DELETE /api/admin/messages/{mid}/image`), que la borra para siempre, oculta el mensaje y resuelve sus denuncias. Queda en el registro de seguridad como `admin_deleted_image`.

## [v2.42.0] — 2026-12-23

### Nuevo

- **Tratos justos, ya hechos.** Al pulsar «Proponer trato» en un hueco, el juego te prepara un trato en el que las dos partes salen ganando lo mismo, con dinero o con alguna propiedad suelta tuya. Lo revisas, lo cambias si quieres y lo envías tú. Si no sale ninguno justo, te lo dice y propones el tuyo.

### Mejorado

- **Tus tarjetas, en una fila y con el hueco de lo que te falta.** En la vista «Tarjetas con botones», cada grupo va en una sola fila, que se desliza hacia el lado si no cabe, con las tarjetas del tamaño de siempre. Donde te falta una propiedad sale su hueco: si está libre o de quién es.

## [v2.41.1] — 2026-12-23

### Mejorado

- **La barra, sin «Tableros».** Los tableros se ven al crear una partida, que es cuando hacen falta: eliges uno y pulsas «Ver el tablero». Desde ahí, «Volver» te lleva otra vez a la partida nueva con ese tablero elegido. También se quitan sus enlaces de la sala de espera, de Buscar partida y de «Cómo se juega».

## [v2.41.0] — 2026-12-23

### Nuevo

- **«Volver» en todas las pantallas.** Encima del título, con el nombre del sitio al que lleva, y siempre al mismo: Nueva partida y Buscar partida vuelven a Partidas; las demás, a Inicio.

### Mejorado

- **Una barra más clara.** Arriba tienes siempre Inicio (la moneda), Partidas, Amistades y Tableros a un toque: con su nombre en el ordenador y solo con el icono en el móvil. Una raya marca dónde estás. El número de solicitudes de amistad sale en el icono de Amistades, y «Cómo se juega» está en el menú de tu cuenta. Dentro de la partida la barra no cambia.

## [v2.40.0] — 2026-12-23

### Nuevo

- **Bots para completar la mesa.** En la sala de espera, quien creó la partida puede pulsar «Añadir bot» mientras quede sitio, y quitarlo antes de empezar. Cada bot tiene nombre propio, su ficha y la marca «bot». Juega su turno en cuanto le toca: compra si le sobra dinero (y hasta hipoteca otra cosa si la calle le completa un grupo), puja en las subastas según lo que le valga la calle y no siempre lo mismo, paga para salir de Cruising mientras quede bastante por comprar, reza antes de ir a la ruina si hay Perdón divino, construye casiñas en sus grupos completos, levanta sus hipotecas y paga sus deudas, siempre guardando un colchón. No escribe en el chat ni recibe avisos. Si en una partida solo quedan bots, termina y gana quien tenga más patrimonio. En la revancha eliges cuáles vuelven a sentarse a la mesa.
- **Los bots hacen tratos.** Contestan a tu oferta al momento: aceptan, dicen que no o te proponen el mismo trato por otra cantidad. También te ofrecen cambios para completar sus grupos (sin insistir más de dos veces con lo mismo) y hacen tratos entre ellos, que salen en el historial. Si lo que pides te completa un grupo, te lo cobran más caro.

### Para quien administra

- Migración de Alembic `f0a2b4c6d8e1`: `game_participants.is_bot` (por defecto falso) y `game_participants.bot_name`. Un bot es un asiento con `user_id` nulo; las partidas que ya estaban en marcha no cambian.
- API: `POST /api/games/{id}/bots` (solo quien creó la sala, con sitio libre; `403 only_creator_can_add_bots`, `409 game_full`, `409 game_already_started`). Se quita con el `POST /api/games/{id}/participants/{pid}/remove` de siempre, sin bloqueo. Cada participante lleva `is_bot`; las filas de «Buscar partida» y del panel de partidas, `bot`. Una oferta de trato a un bot vuelve ya contestada: `status` es `accepted`, `countered` (con la contraoferta pendiente en la lista) o `rejected` (`reason: bot`).
- El worker juega el turno de cada bot en su siguiente vuelta (su plazo es «ya», como el del automático) y responde por los bots a las subastas abiertas; una subasta que ya han contestado todas se cierra al momento. En el log: `bots answered N auction(s)`.
- Motor: `bot_action`, `bot_bid`, `bot_accepts`, `bot_counter`, `bot_proposal` y `prudent_action` (lo que juega el automático, compartido con los bots). No hay eventos nuevos ni campos nuevos en `Rules`.

## [v2.39.2] — 2026-12-23

### Arreglado

- **La barra de abajo ya no baila.** En el móvil, el icono de «Tablero» subía y bajaba según la pestaña, porque lo empujaba un punto de aviso que ni siquiera se veía. Ahora el punto se ve, en la esquina del icono, y avisa de que algo te espera en el tablero. Los números de «Tratos» y «Chat» van en el mismo sitio.

## [v2.39.1] — 2026-12-23

### Arreglado

- **O Xornal ya no se repite.** El titular decía «quedan Quedan 23 h»; ahora dice «quedan 23 h».

## [v2.39.0] — 2026-12-23

### Nuevo

- **Tus propiedades, como más te guste verlas.** En Ajustes, en «Al jugar», eliges entre la lista de siempre y tres vistas nuevas. **Escrituras por grupo:** cada grupo con sus escrituras, lo que cobra cada una ahora mismo y un hueco para lo que te falta. **Tarjetas con botones:** cada propiedad con lo que puedes hacer con ella (construir, vender, hipotecar) en la propia tarjeta. **La mesa:** un montón por grupo, que se abre al tocarlo. Las hipotecadas salen boca abajo, y tus cartas guardadas se ven debajo.
- **«Proponer trato» desde tus propiedades.** En las vistas nuevas, si lo que te falta es de otra persona, un botón abre un trato con ella con esa casilla ya pedida.

### Para quien administra

- Sin cambios al desplegar: la vista elegida se guarda con las demás preferencias de cada cuenta (`props_view`), sin migración.

## [v2.38.0] — 2026-12-23

### Mejorado

- **Lo que es un botón, parece un botón.** Lo que antes era un texto suelto con aspecto de enlace ahora tiene forma de botón: «Cambiar código», «Ver las terminadas», «Ver el tablero», «Volver» o los accesos del resumen de Administración. Lo que te saca o borra algo («Abandonar partida», «Salir de la sala», «Borrar» en el chat, «Salir» de tu cuenta, «Desactivar» los avisos) va con borde rojo y un icono de aviso, y «Cerrar» en la subasta, con borde y sin relleno. En Tableros y en Propiedades, cada casilla es una fila con una flecha: se abre su ficha tocando en cualquier parte de la fila. Los enlaces que van dentro de una frase siguen siendo enlaces.

### Para quien administra

- `e2e/contrast.mjs` comprueba también el rojo de peligro como texto sobre la página, las tarjetas y el chat, y el borde de los botones discretos en el chat.
- `smoke.mjs` comprueba en los cinco temas, en claro y oscuro, que «Abandonar partida» tiene borde rojo, sin relleno y con su icono, y que en Tableros una casilla se abre tocando la flecha de su fila.

## [v2.37.0] — 2026-12-23

### Nuevo

- **Música de fondo, si la quieres.** En Ajustes, junto a «Sonidos», puedes activar la música de fondo y elegir su volumen. Cada tablero tiene la suya, y cambia mientras dura algo especial: si estás de Cruising, en la Noche de farolas, mientras rezas, con una subasta abierta y al final de la partida. Viene apagada, solo suena con la partida delante y baja un momento cuando suenan los dados o las cartas.

### Para quien administra

- Preferencias nuevas en `ui_prefs`: `music` (falsa por defecto) y `music_volume` (de 0 a 100, 45 por defecto). Van en el JSON de siempre: no hace falta migración.

## [v2.36.0] — 2026-12-22

### Nuevo

- **Mencionar con @ en el chat.** Al escribir @ en el chat de una partida sale la lista de quienes juegan; eliges a alguien con el dedo o con las flechas e Intro, y su @nick queda resaltado en el mensaje. A quien mencionas le llega un aviso («Ana te menciona en «partida»»), salvo que lo tenga apagado en Ajustes o juegue esa partida en automático.

### Mejorado

- **Ayuda del chat según el aparato.** Debajo de la caja del chat, «Intro para enviar, Mayús+Intro para cambiar de línea» ya solo sale en el ordenador; en el móvil y la tableta, donde se envía con el botón, queda lo de quién lo lee y cuántos caracteres te quedan.

### Para quien administra

- Tipo de aviso nuevo `chat_mention`: push activado y correo desactivado por defecto. Uno por persona y mensaje, como mucho a cinco personas por mensaje, nunca a quien escribe ni a quien le bloqueó.
- `layout.mjs` mira además la ayuda bajo la caja del chat en un móvil táctil y en el ordenador (#266).

## [v2.35.0] — 2026-12-22

### Mejorado

- **En el ordenador, la ayuda, las novedades y los textos legales tienen un índice a la izquierda** que se queda fijo y marca por dónde vas. El texto sigue a un ancho cómodo de leer, y en «Cómo se juega» los dibujos van al lado de lo que explican. En el móvil se ven como siempre.

### Para quien administra
- En el ordenador, la pestaña Usuarias del panel es una tabla: nombre, correo, partidas, última vez, estado y acciones. En el móvil sigue siendo una lista.

## [v2.34.0] — 2026-12-22

### Mejorado

- **«Buscar partida» aprovecha el ordenador:** las salas salen en varias columnas y se pueden filtrar por tablero y por las que aún tienen plazas.

## [v2.33.0] — 2026-12-22

### Mejorado

- **Ajustes y Perfil aprovechan la pantalla del ordenador.** Ajustes lleva el índice fijo a la izquierda, que marca dónde estás, y las tarjetas en dos columnas. Perfil pone a un lado lo que editas y al otro cómo te ven y tus números. En el móvil siguen igual.

## [v2.32.0] — 2026-12-22

### Nuevo

- **Regalos, si quien crea la partida quiere.** En «Reglas de la casa» hay una casilla nueva, «Regalos en los tratos»: marcada, se puede dar algo sin pedir nada a cambio. Sin marcar, como hasta ahora, cada parte tiene que dar algo.

## [v2.31.0] — 2026-12-22

### Mejorado

- **Reglas de la casa con su casilla y su frase.** En Nueva partida y en la revancha, «Noche de farolas» y «Perdón divino» vuelven a ser una casilla a la izquierda con una frase debajo, también en el móvil. Debajo de la Noche de farolas, una casilla más, «Cuando quiera, no solo en la ruina», en lugar de los dos botones. Las amistades para invitar dejan de tener forma de píldora.

### Para quien administra

- `layout.mjs` no cuenta lo que queda dentro de un desplegable cerrado (`<details>`), que Chrome sigue colocando aunque no se vea.
- `smoke.mjs` espera a que el automático quede guardado antes de comprobarlo en la base de datos (fallaba a veces).

## [v2.30.0] — 2026-12-22

### Mejorado

- **Nueva partida y revancha, iguales.** Las dos tienen una línea bajo el título y el mismo bloque «Invitar». En la revancha salen primero quienes jugaron contigo, ya marcadas, y debajo el resto de tus amistades, por si queréis sumar a alguien.

### Para quien administra

- `POST /api/games/{id}/rematch` acepta también `friends` (ids de amistades que no jugaron la anterior, como al crear una partida). En una partida terminada, `GET /api/games/{id}` marca con `friend_id` a quienes ya son amistades de quien la mira.

## [v2.29.0] — 2026-12-22

### Mejorado

- **Subastas y fuera de turno, siempre.** Ya no son reglas de la casa que se puedan quitar: todas las partidas nuevas (y las revanchas) tienen subastas y dejan hipotecar, construir y negociar fuera de turno. Las partidas que ya estaban en marcha siguen con sus reglas.

## [v2.28.0] — 2026-12-22

### Nuevo

- **La revancha se puede ajustar antes de crearla.** «¡Revancha!» abre «Nueva partida» con el mismo tablero, ritmo y reglas de la anterior, y con quienes jugaron marcados en «Revancha con»: cambia lo que queráis y quita a quien no quieras invitar.

### Para quien administra

- `POST /api/games/{id}/rematch` acepta un cuerpo opcional (`name`, `board_id`, `settings`, `public` e `invite`, con los participantes de la partida anterior a los que invitar). Sin cuerpo hace lo mismo que antes. Cada participante lleva `gone` si su cuenta ya no existe.

## [v2.27.0] — 2026-12-22

### Nuevo

- **Noche de farolas, cuando quieras.** Al crear la partida, si activas la Noche de farolas, puedes elegir que se vaya solo en la ruina (como hasta ahora) o también cuando quiera cada una: una vez por partida, en tu turno, aunque no debas nada. Así, el cliente justo te paga lo mismo que por dar la vuelta, el generoso su propina, y la paliza te deja a 0 ptas pero sigues jugando. Y muy de vez en cuando, tan raro como el cliente VIP, la paliza viene con robo: todas tus calles hipotecadas. Las partidas que ya estaban en marcha siguen como estaban.

### Para quien administra

- Regla nueva `streetlights_anytime` (falsa por defecto) y acción `go_streetlights`; eventos nuevos `streetlights_visited` y, con `free`, `streetlights_picked` (con `outcome` `robbed`).

## [v2.26.0] — 2026-12-22

### Mejorado

- **Nueva partida, más clara y más corta.** Los tableros van en tarjetas (en el móvil, en una fila que se desliza); el ritmo se elige con tres botones (Rápida, Normal y Tranquila), y «Ajustar a mano» sigue teniendo el tiempo por turno, las pesetas y las rondas; las reglas de la casa son interruptores; las amistades se marcan como fichas. «Así queda» resume lo elegido junto al botón de crear, que en el ordenador está siempre a la vista a la derecha y en el móvil abajo.

## [v2.25.0] — 2026-12-22

### Mejorado

- **Sin regalos en los tratos.** En un trato cada parte tiene que dar algo: dinero, una calle o una carta. Si una no da nada, es un regalo, y el botón de enviar lo explica en vez de mandarlo. Vale para las partidas nuevas; las que ya estaban en marcha siguen como antes. En «Reglas de esta partida» sale como «Tratos de ida y vuelta».

### Para quien administra
- `smoke.mjs` espera a que Ajustes pinte la caja del chat antes de contar las opciones (fallaba a veces en el CI).
- Regla nueva del motor `two_sided_trades`: activa en las partidas nuevas y apagada en las guardadas antes. Con ella, una oferta con un lado vacío devuelve `422 trade_one_sided`.

## [v2.24.0] — 2026-12-22

### Mejorado

- **Elegir la caja del chat, viéndola.** En Ajustes, «Caja para escribir en el chat» enseña un dibujo pequeño de cada una (la barra y la carta) para elegir sin tener que probarlas en una partida.

### Para quien administra

- CI más rápido: tras fusionar, `main` ya no repite las pruebas si entre medias solo se fijó una versión (`kustomization.yaml`), y las pruebas de la API van en paralelo contra MariaDB, una base de datos por proceso.

## [v2.23.0] — 2026-12-22

### Nuevo

- **Las partidas que ya estaban en marcha también pueden ponerse en automático al pasarse el turno.** Lo activa la administración, partida a partida o en todas a la vez, y el historial de la partida lo cuenta para que todo el mundo lo sepa.

### Para quien administra
- En el panel, pestaña Partidas, filtro «En curso»: botón «Automático al pasarse el turno en todas». Cada partida que no lo tenía lo dice en la fila, y en su vista de espectador hay un botón para activarlo solo en ella. No se puede desactivar después.
- API: `POST /api/admin/games/autopilot-after-timeout` (todas las partidas en marcha; devuelve `{changed}`) y `POST /api/admin/games/{id}/autopilot-after-timeout`. Las dos quedan en el registro de seguridad (`admin_autopilot_rule`) y añaden al historial el evento `rule_changed`, que no viene del motor. `GET /api/admin/games` añade `autopilot_after_timeout` a cada fila.

## [v2.22.1] — 2026-12-22

### Mejorado

- **Si estás en automático en una partida, esa partida ya no te avisa.** Ni «te toca», ni el aviso de abajo con su sonido, ni subastas, ni tratos: la banca juega por ti. Solo te avisa cuando termina. En el Inicio y en la lista de partidas tampoco cuenta como que te toca. En cuanto quitas el automático, todo vuelve a llegarte.

## [v2.22.0] — 2026-12-22

### Nuevo

- **El chat, a tu manera.** En Ajustes, «Orden del chat» deja elegir si lo más reciente sale abajo (como hasta ahora) o arriba, con la caja de escribir encima. Intro envía el mensaje y Mayús+Intro cambia de línea dentro de la caja. Y la caja para escribir se elige también en Ajustes: **Barra**, pegada al pie del chat con tu ficha, o **Carta**, con su cabecera «Escribe a la mesa». Las dos crecen con el texto.

### Para quien administra
- La prueba e2e de «Tus números» en Inicio ya no depende de los dados: exige la ficha de partidas jugadas, que sale siempre.

## [v2.21.1] — 2026-12-22

### Arreglado

- **Las notas de la v2.19.2 ya se ven en «Novedades».** Salían vacías porque solo hablaban del servidor.

## [v2.21.0] — 2026-12-22

### Nuevo

- **Inicio nuevo, con algo del momento.** Arriba, una escena según la hora (de noche se encienden las farolas) con la fecha y una frase que cambia con el momento del día y con las fechas señaladas, como Navidad, San Xoán o el verano. Debajo, tus turnos con la miniatura de cada tablero, y la más urgente avisa con «Corre prisa» si quedan menos de tres horas. «Lo último» se lee como una línea de tiempo con un icono por cosa, tus números van en fichas y hay atajos para crear o buscar partida, tus amistades y «Cómo se juega». En el ordenador, lo último y tus números van uno al lado del otro.

## [v2.20.0] — 2026-12-22

### Nuevo

- **Si se te pasa el turno, se pone «Jugar en automático».** Así la partida no espera un día entero cada vez que alguien no está: la banca juega tus turnos al momento hasta que lo quites. En la partida se explica por qué está puesto. Vale para las partidas nuevas; las que ya estaban en marcha siguen como antes.
- **En la lista de partidas se ve dónde estás en automático**, con la etiqueta «En automático».

### Para quien administra
- Ajuste nuevo de partida `autopilot_after_timeout`: activo en las partidas nuevas y apagado en las guardadas antes, que no cambian. Con él, un turno vencido pone al jugador en automático en vez de contar para la pausa.
- `GET /api/games` añade `autopilot`, y cada participante, `autopilot_reason` (`asked` o `timeout`).

## [v2.19.2] — 2026-12-22

### Arreglado

- **Los turnos vencidos, las subastas y los avisos ya no se quedan parados a ratos.** La parte del servidor que los mueve se reiniciaba cada poco por falta de memoria; ahora tiene de sobra y va sin cortes.

### Para quien administra
- **El worker ya no se reinicia por falta de memoria.** La sonda de vida (`livenessProbe`) ejecutaba `python -m ptaspoly_api.cli check-worker` dentro del mismo contenedor, y eso cargaba todo el backend (unos 160 MiB más). Sumada al worker, superaba el límite de 192 Mi y Kubernetes lo mataba (`OOMKilled`) cada dos minutos: los turnos vencidos, las subastas y los avisos se quedaban parados a ratos. Ahora la sonda mira la antigüedad del latido con Python sin importar la aplicación (unos 9 MiB), con el mismo margen de 180 s.
- **Límite de memoria del worker: de 192 Mi a 256 Mi**, para tener holgura cuando recupera muchos turnos vencidos de golpe.
- Solo cambia `deploy/k8s/worker.yaml`; basta con `kubectl apply -k .`.

## [v2.19.1] — 2026-12-22

### Arreglado

- **El sonido vuelve también en iPhone y iPad.** Al salir de la app y volver, iOS dejaba el audio mudo aunque pareciera encendido. Ahora se prepara de nuevo con el primer toque al volver.

## [v2.19.0] — 2026-12-22

### Nuevo

- **Nueva regla opcional: Perdón divino.** Quien crea la partida puede activarla. Una vez por partida, ante una deuda que no podrías pagar ni vendiéndolo todo, te confiesas (tres situaciones: ¿qué harías?) y rezas. Mientras rezas, la partida sigue sin ti unos minutos. Si Dios te escucha, aparece justo el dinero que debes (un billete en el suelo, unas pesetas olvidadas en la chaqueta de invierno...) y pagas; si no, se cobra cuando vuelva tu turno. Cada buena obra ayuda, y en el historial queda lo que hiciste en cada situación. Es compatible con la Noche de farolas.

### Mejorado

- **La Noche de farolas se enciende.** Al marcarla al crear una partida, el icono parpadea como una farola que se enciende y suena un clic con una campanita. Si en Ajustes tienes «Reducir animaciones» o el sonido apagado, no se mueve ni suena.
- **La descripción de la Noche de farolas, más corta:** ahora solo insinúa. Los detalles siguen en «Cómo se juega».

### Para quien administra
- **Migración nueva** (`e9f1a3b5c7d0`): columna `prayer_until` en `games`. Se aplica sola al desplegar.
- El worker contesta las oraciones vencidas en cada vuelta. El rezo dura `prayer_minutes` (10 por defecto) en los ajustes de la partida.

## [v2.18.1] — 2026-12-22

### Mejorado

- **Cada tablero, con su dibujo.** Las miniaturas ya no son todas iguales: Diócesis Tui-Vigo lleva una iglesia en el centro, y el Campus USC, un birrete. Se ve en la lista de partidas y al elegir tablero, donde el centro de la miniatura pasa a ser de papel, como en el tablero de verdad.

### Para quien administra
- Los tableros (`config/boards/*.yaml`) aceptan `emblem`, un icono de la app para el centro de las miniaturas. Es opcional. Las partidas guardadas antes toman el del tablero actual: es solo un dibujo y no cambia ninguna regla.
- La API añade `emblem` en `GET /api/boards` y `board_emblem` en la lista de partidas.

## [v2.18.0] — 2026-12-22

### Nuevo

- **Botón «Reglas» en la partida.** Encima del tablero (en el móvil, el libro de arriba) abre las reglas de esa partida: cuánto tiempo hay por turno, con cuánto dinero se empieza, si hay subastas y qué reglas opcionales están puestas, como la Noche de farolas o el límite de rondas. Desde ahí se llega al manual completo.

### Mejorado

- **Adiós al tablero en 3D y a la lupa.** Casi nadie los usaba y estorbaban encima del tablero. Si tenías el 3D puesto, vuelves al tablero de siempre.
- **Las hojas con iconos ponen el foco dentro al abrirse.** Con el teclado, Escape las cierra y Tab no se sale de ellas.

## [v2.17.3] — 2026-12-22

### Arreglado

- **El sonido vuelve al volver a la app.** En el móvil, al salir de PtasPoly y volver a entrar, a veces se quedaba sin sonido hasta recargar. Ahora el primer toque lo despierta.

## [v2.17.2] — 2026-12-22

### Mejorado

- **«Jugar en automático» ya no hace esperar.** La banca juega tu turno en cuanto te toca, en unos segundos, en vez de esperar dos minutos.

## [v2.17.1] — 2026-12-22

### Mejorado

- **«Lo tuyo» enseña también el transporte y los servicios.** Antes solo salían las calles de color; ahora, detrás, van el tren, el bus o el barco y la luz y el agua que tengas, con su icono y cuántos de cuántos.

### Arreglado

- **En el móvil, tocar dos veces rápido ya no amplía la página.** Los botones responden al momento. Ampliar con dos dedos sigue funcionando.

## [v2.17.0] — 2026-12-22

### Nuevo

- **Ya puedes denunciar un mensaje o a una persona.** En el chat de una partida, pasa por encima de un mensaje de otra persona (o enfócalo con el teclado; en el móvil está siempre a la vista) y pulsa «Denunciar». En «Amigos», «Denunciar» está en el menú «…» de cada persona, junto a «Bloquear», también en la gente con la que ya jugaste. Eliges el motivo (spam, insultos, acoso, contenido sexual u otro), puedes añadir unas palabras y, si quieres, bloquearla a la vez. A la persona denunciada no se le avisa ni se le dice quién fue; la administración lo revisa.
- Un mensaje que la administración retira del chat se ve como «Mensaje oculto por la administración» para todo el mundo.

### Mejorado

- **Bloquear a alguien ahora también esconde sus mensajes.** En el mural de las partidas que compartís ya no ves lo que escribe esa persona (las demás sí lo siguen viendo), y no cuenta para los mensajes sin leer.
- **Las personas que se bloquearon no coinciden en partidas públicas.** En «Buscar partida» no te aparecen las salas donde está alguien a quien bloqueaste o que te bloqueó, y no puedes entrar en ellas. Las salas privadas, a las que se entra con enlace, siguen igual.

### Para quien administra
- **Migración nueva** (`d8e0f2a4b6c9`): tabla `reports` y columnas `hidden_at` y `hidden_by` en `game_messages`. Se aplica sola al desplegar, como siempre.
- **Denuncias (#130):**
  - En el panel, pestaña **«Denuncias»** (`/admin?tab=reports`), con el número de abiertas como en «Solicitudes». Filtros Abiertas / Resueltas / Descartadas / Todas con su cuenta. Cada denuncia es una ficha con el motivo, quién denuncia, a quién, la fecha, los detalles y el mensaje citado tal como era al denunciarlo. Desde ahí: «Ocultar mensaje» (o «Mostrar mensaje»), «Resolver» diciendo qué se hizo (nada, aviso a la persona u otra cosa) y «Descartar», con confirmación. El aviso diario lleva directamente a esa pestaña.
  - `POST /api/reports`: cualquier cuenta puede denunciar un mensaje del mural que puede leer o a una persona con la que coincidió (amistad, solicitud o partida). Motivo de una lista cerrada (`spam`, `insultos`, `acoso`, `contenido_sexual`, `otro`) y un texto opcional de hasta 300 caracteres. Máximo 20 al día. A la persona denunciada no se le avisa.
  - Quien administra recibe un aviso al día como mucho («Denuncias sin revisar en el panel»), como con las solicitudes de acceso. El resumen del panel cuenta las abiertas.
  - `GET /api/admin/reports?status=open|resolved|dismissed|all`, `POST /api/admin/reports/{id}/resolve` (con la acción tomada) y `POST /api/admin/reports/{id}/dismiss`.
  - `POST /api/admin/messages/{id}/hide` y `/unhide`: ocultar un mensaje del mural para todo el mundo (el texto se conserva para el registro). Ocultar un mensaje o desactivar una cuenta resuelve sus denuncias abiertas.
  - Todo queda en `security_events`; desactivar y reactivar cuentas apuntan ahora también quién lo hizo.
- Las denuncias ya revisadas se borran a los 365 días (`PTASPOLY_RETENTION_REPORT_DAYS`). Falta reflejarlo en la política de privacidad, junto con las normas de convivencia.

## [v2.16.5] — 2026-12-22

### Nuevo

- **Novedades: ves qué es nuevo.** Si han salido varias versiones desde tu última visita:
  - arriba dice cuántas hay, y cada una lleva la etiqueta «Nueva»;
  - las que ya habías visto quedan debajo, plegadas, y se abren al tocarlas.

### Mejorado

- Las versiones se llaman «Versión 2.16.5», sin la «v» repetida.

### Para quien administra
- Solo cambia el frontend. Nada que hacer al desplegar.

## [v2.16.4] — 2026-12-22

### Mejorado

- **Adiós a las píldoras.** Cada cosa tiene ahora la forma de lo que es:
  - **Filtros y opciones** (la lista de partidas, Mías / Libres / De otras, el tablero, las secciones de Ajustes): esquinas suaves, sin sombra, y una marca en la elegida, así no depende solo del color.
  - **Etiquetas que solo informan** («1 jugada nueva», «1 mensaje», las de los tratos): sellos planos y pequeños.
  - **Botones** que hacen algo: como hasta ahora, con la forma de cada tema.
  - Las barras de tiempo tampoco son redondas.

### Para quien administra
- Solo cambia el frontend. Nada que hacer al desplegar.

## [v2.16.3] — 2026-12-22

### Mejorado

- **Diálogos más claros en modo oscuro**: la carta de la Noche de farolas, la bancarrota, la ficha de una calle, las confirmaciones...
  - lo de detrás se oscurece más y no se queda a medias, borroso;
  - la tarjeta es algo más clara y lleva un borde que se ve, así ya no se confunde con el fondo.

### Para quien administra
- Solo cambia el frontend. Nada que hacer al desplegar.

## [v2.16.2] — 2026-12-22

### Nuevo

- **Aviso nuevo de «Te toca en otra partida»** (y de las solicitudes de amistad): una tarjeta abajo con el color del tema, el nombre de la partida y un botón «Ir».
  - Se cierra con su X o deslizándola hacia un lado.
  - Desaparece sola al entrar en esa partida, así ya no tapa las novedades al llegar.
  - Una barrita enseña cuánto le queda antes de irse.

### Arreglado

- **En el chat del móvil**, los avisos suben por encima del cuadro de escribir.

### Para quien administra
- Solo cambia el frontend. Nada que hacer al desplegar.

## [v2.16.1] — 2026-12-22

### Mejorado

- **Las calles llevan su color** en el chat, el historial y los tratos: una franja a la izquierda del nombre.
- **Al tocar una calle**, su ficha enseña de quién es cada calle de ese color y si alguien tiene el grupo completo.

### Para quien administra
- Solo cambia el frontend. Nada que hacer al desplegar.

## [v2.16.0] — 2026-12-22

### Nuevo

- **Tratos renovados.** Para proponer un intercambio:
  - eliges a la otra persona por su ficha;
  - las calles salen como tarjetas agrupadas por color, igual que en el tablero, y se marcan al tocarlas;
  - el dinero se pone con los botones − y +.
- **Resumen antes de enviar.** Ves lo que das y lo que recibes, y si el trato te completa un grupo, se lo completa a la otra persona o te deja sin uno que tenías completo.
- **En el móvil, por pasos:** con quién, qué das, qué pides y enviar. Así cada paso cabe en la pantalla. En el ordenador se ve todo a la vez.
- **Ofertas más claras.** Cada una es una tarjeta con lo que recibes y lo que das, las mismas pistas de grupo y su estado con icono y texto. Las anteriores también enseñan cómo terminaron.
- **Contraoferta:** se abre ya rellena, lista para revisar y enviar.

### Para quien administra
- Solo cambia el frontend. Nada que hacer al desplegar.

## [v2.15.1] — 2026-12-22

### Mejorado

- **La fila de lo tuyo, bajo el tablero, enseña también tu nombre**, como antes la tira con el dinero de cada persona.

### Para quien administra
- Solo cambia el frontend. Nada que hacer al desplegar.

## [v2.15.0] — 2026-12-22

### Nuevo

- **Lo tuyo, siempre a la vista.** Bajo el tablero hay ahora una fila con lo tuyo: tu dinero en grande, tus cartas para salir de Cruising y un chip por cada grupo de color en el que tienes calles.
  - Cada chip tiene un cuadradito por calle: lleno si es tuya, hueco si no y rayado si está hipotecada. Al lado va la cuenta, por ejemplo «2/3».
  - Un grupo completo lleva el borde más grueso y una marca, así que no depende solo del color.
  - En el móvil, debajo sigue el dinero de las demás personas. Al tocar la fila se abre el detalle de las jugadoras; en el ordenador, la pestaña Jugadoras.

### Para quien administra
- Solo cambia el frontend. Nada que hacer al desplegar.

## [v2.14.5] — 2026-12-22

### Arreglado

- **iPhone con la app en la pantalla de inicio: el nombre de la partida ya no sale borroso.** La barra de arriba es ahora opaca. iOS 26 desenfocaba la franja que queda justo bajo la barra de estado cuando la barra de la app era semitransparente.

### Para quien administra
- Solo cambia el estilo de la cabecera. Nada que hacer al desplegar.

## [v2.14.4] — 2026-12-22

### Mejorado

- Limpieza por dentro: no cambia nada de lo que se ve.
- Si alguien pide revancha de una partida antigua del tablero de Tui, la revancha se juega en la Diócesis Tui-Vigo.

### Para quien administra
- **Migración automática** (`681706e91f56`). Al arrancar, `alembic upgrade head` renombra en las partidas guardadas los iconos de antes de la v1.10.0 (`disco` pasa a `lamp`, `clover` a `star`). No cambia el esquema y no hay que hacer nada.
- **Fuera el tablero de Tui** (`config/boards/tui.yaml` y sus dos mazos). Llevaba retirado desde la v1.10.0, y sus partidas siguen jugándose con la copia del tablero que guarda cada una. Ya no se pueden crear partidas nuevas en Tui, tampoco por la API.
- **Fuera el código viejo:**
  - la traducción de nombres de iconos y de temas antiguos en el navegador (los temas guardados ya se convirtieron en la v1.10.0);
  - el icono `i-laurel`, que no usaba ningún tablero;
  - `docs/PHASE2.md`, que estaba desfasado.

## [v2.14.3] — 2026-12-22

### Arreglado

- **Las casiñas caben siempre en la casilla.** En vez de una fila de casiñas, la calle enseña una sola con el número al lado (2, 3 o 4), en la misma línea que el precio. Antes la cuarta se cortaba en las calles de los lados, y en el móvil apenas se veían. La iglesia también va junto al precio.

### Para quien administra
- Solo cambia cómo se dibuja el tablero. Nada que hacer al desplegar.

## [v2.14.2] — 2026-12-22

### Mejorado

- **Diócesis Tui-Vigo: después de cuatro casiñas llega la iglesia (igrexa),** no el piso universitario. Tiene icono propio en el tablero, una igrexa con espadaña. El Campus USC sigue con su piso universitario.
- Lo dicen así el historial, la ficha de cada calle, los botones de construir y vender, el narrador y el manual.
- En las partidas que ya estaban empezadas, las cartas de reparaciones siguen diciendo «piso universitario», porque cada partida guarda sus cartas. Las partidas nuevas ya dicen «iglesia».
- El manual ya no nombra el tablero de Tui, que no se ofrece desde la v1.10.0.

### Para quien administra
- Solo cambian textos, un icono (`i-church`) y el contenido de `config/` (cartas y manual). No cambia ninguna regla ni el estado guardado.

## [v2.14.1] — 2026-12-22

### Arreglado

- **Carta de reparaciones:** si no tienes nada construido, la carta y el historial dicen «No tienes casiñas ni pisos: no pagas nada». Antes no decía nada y no quedaba claro si habías pagado.
- Cuando sí pagas, se ve la cuenta: «2 casiñas × 25 ptas + 1 piso × 100 ptas = 150 ptas».

### Para quien administra
- Evento nuevo del motor, `repairs`: casiñas, pisos, precio de cada uno y total, también cuando es 0. No cambia ninguna regla ni el estado guardado; las partidas en curso siguen igual.
- Dependencias del frontend al día: svelte 5.61.0, svelte-check 4.8.0, marked 18.4.1 y fuentes 5.3.2 (#194).

## [v2.14.0] — 2026-12-22

### Nuevo

- **Amigas y amigos:** en el menú de tu cuenta hay una pantalla nueva para hacer amistades entre cuentas e invitarlas a tus salas sin mandar enlaces.
  - En el móvil va por pestañas: **Amistades**, **Solicitudes** (con el número de las que esperan respuesta) y **Añadir**. En el ordenador, todo a la vista en dos columnas.
  - Añade a alguien por su **@nick** o por su **código de amistad**. Solo aparece quien coincide exactamente: no hay buscador de gente y nadie se encuentra por su correo.
  - Tu código tiene un enlace para compartir; quien lo abre te ve ya buscada y te manda la solicitud con un toque. Puedes cambiarlo cuando quieras y el anterior deja de funcionar.
  - «Gente con la que ya jugaste» te propone a quien compartió partida contigo.
  - **Bloquear** es silencioso: no le avisamos, y mientras dure no te encuentra, no te manda solicitudes ni te invita a salas.
  - Cuando alguien te pide amistad, tu ficha de arriba lleva un punto y el menú dice cuántas solicitudes esperan; si tienes la app abierta, también te sale un aviso.
- **Invitar amistades a una sala:** al crearla eliges a quién sentar directamente, y desde la sala de espera hay un botón «Invitar amistades» que respeta los sitios libres. Entran con un aviso y pueden salir si no les apetece.
- En Ajustes › Avisos puedes elegir cómo te llegan las solicitudes de amistad, las aceptadas y las invitaciones de tus amistades.

### Para quien administra
- Migración nueva `b6c8e0a2d4f6`: columna `users.friend_code` y tablas `friendships` y `user_blocks`. Se aplica sola al arrancar, como siempre; no hay que hacer nada más al desplegar.
- `/api/friends`: lista, búsqueda de una sola persona por @nick o código (nunca por correo), solicitudes (también por id, solo a gente con la que ya jugaste), aceptar, rechazar, dejar la amistad, cambiar el código, bloquear y desbloquear, e invitar a una sala (`POST /api/friends/invite/{partida}` o `friends` en `POST /api/games`).
- `GET /api/me` incluye `friend_requests`: las solicitudes recibidas sin responder.
- Avisos nuevos `friend_request`, `friend_accepted` y `friend_invite`, con su preferencia de push y correo.
- Límites: 300 amistades, 30 solicitudes esperando, 40 solicitudes al día, 30 búsquedas por minuto y 500 bloqueos.
- «Descargar mis datos» incluye amistades, solicitudes y bloqueos; al borrar la cuenta se borran en las dos direcciones.
- e2e: `smoke.mjs` recorre amistad por código, invitar al crear sala y el bloqueo silencioso; `layout.mjs` suma cinco pantallas (con axe) y, con un diálogo modal abierto, solo revisa lo que hay dentro.

## [v2.13.2] — 2026-12-22

### Mejorado

- **La partida en el móvil ya no se mueve entera:** cada pestaña (Propiedades, Tratos, Chat, Historial) ocupa justo la pantalla, y lo largo se desplaza dentro de su propio recuadro. El pie de página (Ayuda, Privacidad...) sale en el Inicio y en las demás páginas, no dentro de una partida.

## [v2.13.1] — 2026-12-22

### Mejorado

- **En los móviles más estrechos, la lupa, el tablero en 3D y la ayuda van juntos en el botón «Más» de la cabecera.** Así el nombre de la partida no se corta; se abre también con el teclado y marca lo que tienes activado.

## [v2.13.0] — 2026-12-22

### Nuevo

- **Ajustes en el móvil, por pestañas:** las secciones (Idioma, Apariencia, Al jugar, Vacaciones, Horas de silencio, Avisos, Invitar, Seguridad y Tus datos) están en una fila de pestañas que se desliza de lado, y se ve una cada vez. Antes era una página de más de ocho pantallas. En el ordenador sigue siendo una sola página con su índice.

## [v2.12.3] — 2026-12-22

### Arreglado

- **La partida se actualiza en orden, una cosa detrás de otra.** Si un cambio llegaba por dos caminos a la vez (el directo y la vuelta a la pestaña), se animaba dos veces: los dados sonaban doble, las fichas avanzaban de golpe y aparecían botones de un momento al que aún no se había llegado. Ya no pasa.
- **Con la app en segundo plano no suena nada.** Lo que estaba en marcha termina al momento, y al volver tras un rato te sale el resumen «Mientras no estabas» en lugar de repetir cada jugada.
- **Si tienes la misma partida abierta en dos pestañas, el aviso de tu turno suena una sola vez.**
- **En el móvil, los avisos salen por encima de la barra de abajo** y ya no tapan «Tirar los dados» ni las pestañas.

## [v2.12.2] — 2026-12-22

### Mejorado

- **Notas de versión, abajo del todo:** el enlace a lo que cambia en cada versión está ahora en el pie de página, junto a Privacidad y Condiciones. En el menú de tu cuenta, «Novedades» solo aparece mientras haya una versión sin leer; cuando la abres o le das a «Entendido», deja de salir.

### Para quien administra

- **CI más rápido, con las mismas pruebas:** la comprobación de maquetación revisa los anchos de cada grupo a la vez (y su búsqueda de controles solapados ya no recalcula estilos por cada pareja), el recorrido de capturas saca el móvil y el escritorio a la vez, los temas de Ana y Bea se revisan en paralelo, el navegador de Playwright se guarda entre ejecuciones y se instala mientras arranca el stack, y los escenarios de reglas pasan al grupo de escritorio. Las pantallas ya no esperan 10 s a un título o una pestaña que no tienen. Se siguen comprobando todos los anchos, temas, pantallas y pasadas de axe, y las de deuda vuelven a enseñar la deuda (los dados programados de otra partida pisaban los suyos).

## [v2.12.1] — 2026-12-22

### Mejorado

- **«Cómo se juega» reescrito:** ahora va en el orden en que te encuentras las cosas al jugar (tu primer turno, comprar y subastas, alquileres, casiñas, hipotecas, deudas...), con cinco dibujos que lo explican de un vistazo y las cifras revisadas una a una.

## [v2.12.0] — 2026-12-22

### Nuevo

- **La partida en el móvil, por pantallas:** la barra de abajo tiene ahora la pestaña **Tablero**, y cada pestaña ocupa la pantalla entera. Ya no hace falta bajar hasta el final para leer el chat o el historial ni subir después para volver al tablero: se cambia de un toque.
- **Jugadoras, desde el dinero:** en el móvil, al tocar el dinero de cada cual bajo el tablero se abre el detalle de todas (propiedades, cárcel, tarjetas, piloto automático) y la opción de abandonar.
- **Zoom, 3D y ayuda suben a la cabecera** en el móvil, para dejar más sitio al tablero.
- **Aviso en la pestaña Tablero:** si estás en otra pestaña y te toca o hay una subasta, la pestaña Tablero lleva un punto.

En el ordenador y en la tableta apaisada todo sigue igual.

### Arreglado

- **Historial en pantallas estrechas:** una línea larga ya no ensancha la columna ni obliga a desplazarse de lado.

## [v2.11.0] — 2026-12-22

### Nuevo

- **Fichas redibujadas:** las 13 tienen ahora el mismo estilo, con siluetas más grandes y reconocibles y un detalle parecido en todas. Destacan el pulpo, la empanada redonda, la vieira, la vaca, el faro, la queimada con su cucharón y el botafumeiro en pleno balanceo.
- **Ficha nueva: la nécora.** Ya hay 14 para elegir en tu perfil.
- **El percebe pasa a ser un mejillón** y **el hórreo se llama ahora canizo**. Si llevabas alguna de las dos, la conservas con el dibujo y el nombre nuevos.
- **Se ven mejor en los colores claros:** sobre amarillo, naranja, azul cielo o rosa, el dibujo se pinta oscuro para que contraste.
- **Seis colores más para tu ficha:** rojo, azul marino, morado, arena, verde oscuro y menta. Como los ocho de antes, se distinguen entre sí también con daltonismo. En el perfil salen ordenados, de cálidos a fríos, y cada uno dice su nombre («Rojo», «Azul marino»…) a quien usa lector de pantalla.

### Arreglado

- **Perfil, color «Otro»:** el cuadro del color propio se salía de su sitio. Ahora queda dentro de su botón, y queda marcado cuando tu color no es de la lista.

## [v2.10.0] — 2026-12-21

### Nuevo

- **Copiar enlaces con un botón:** el enlace de la sala, las invitaciones de la sala, de Ajustes y de la lista de partidas, y las del panel de administración tienen un botón **Copiar**, que cambia a «¡Copiado!» un momento.
- **Una invitación nueva se copia sola** al crearla, y te avisa con «Enlace copiado». Si el navegador no lo deja, queda el botón.
- **En el móvil, Compartir** abre el menú del teléfono para mandar el enlace por WhatsApp, Telegram o lo que uses.

## [v2.9.1] — 2026-12-21

### Arreglado

- **En el último minuto, la franja de turno cuenta los segundos** («42 s») en lugar de quedarse en «0 min». Cuando quedan menos de dos minutos se actualiza cada segundo.
- **Cuando el plazo ya pasó** pone «Se acabó el tiempo» en vez de «Quedan 0 min», también en Inicio y en la lista de partidas. Allí, en el último minuto, pone «Quedan < 1 min».

## [v2.9.0] — 2026-12-21

### Mejorado

- **La barra de arriba, dentro de una partida, es la de la partida:** una flecha para volver a «Partidas», el nombre de la partida y, debajo, la ronda y el tablero.
- **Una franja de turno siempre a la vista**, justo debajo: tu ficha y «Te toca, Ana», o la de quien juega y «Turno de Bea», con el tiempo que queda. En el ordenador, además, una barra que se vacía. Sigue arriba aunque bajes al chat o al historial.
  - Cuando empieza tu turno, la franja se ilumina una vez y suena el aviso de siempre.
  - «Te toca» lo dice un solo sitio: se quitan la píldora que caía desde arriba, la etiqueta del centro del tablero y la tarjeta de turno de la columna derecha.
  - El botón de «Te toca en otra partida» ya no rebota.
- **Novedades** está ahora en el menú de tu cuenta, con «nueva» cuando hay una versión sin leer. El aviso de novedades ya no sale dentro de una partida.

## [v2.8.1] — 2026-12-21

### Mejorado

- **El tablero de Tui y Vigo pasa a llamarse «Diócesis Tui-Vigo»** («Diócese Tui-Vigo» en gallego), y cambian dos casillas:
  - la **Catedral de Tui** entra en Tui vello, en lugar de la Rúa Ordóñez;
  - la **Carabela Pinta** de Baiona, en lugar de Monterreal. La carta de Tesoro Público que te llevaba allí ahora te invita a la Festa da Arribada.
  - Los precios y alquileres no cambian, y las partidas que ya existen siguen con el tablero con el que empezaron.

## [v2.8.0] — 2026-12-21

### Nuevo

- **Tableros:** una pantalla para ver cada tablero antes de jugar.
  - El tablero entero, vacío: toca una casilla y sale su escritura, con el precio, los alquileres, lo que cuesta cada casiña y la hipoteca.
  - Un resumen (casillas, calles y grupos, transportes, servicios, impuestos y precios) y el botón «Crear partida con este tablero».
  - Todas las calles por grupo, con sus seis alquileres, y las demás casillas: transportes, servicios e impuestos.
  - Las cartas de cada mazo, plegadas por si prefieres la sorpresa, en orden alfabético y nunca en el orden del mazo.
  - Se llega con «Ver el tablero» desde «Nueva partida» y la sala de espera, tocando el nombre del tablero en «Buscar partida» y desde la Ayuda. Hace falta cuenta.

### Para quien administra

- Nuevo `GET /api/boards/{id}`, con sesión: el tablero entero tal como lo usa una partida, con las cartas ordenadas por texto. Los tableros retirados o que no existen dan 404 `board_not_found`.

## [v2.7.1] — 2026-12-21

### Arreglado

- **El chat de la partida cabe en la pantalla:** en el móvil ocupa justo una pantalla entre la cabecera y las barras de abajo, con el cuadro para escribir siempre a la vista; en el ordenador llena la columna de la derecha. Solo se desplazan los mensajes, sin un scroll dentro de otro, y al abrir una sección desde lejos la pantalla salta en lugar de hacer un recorrido largo.

## [v2.7.0] — 2026-12-21

### Nuevo

- **Buscar partida:** una lista de salas abiertas que esperan gente, con su tablero, el plazo de cada turno, las plazas libres y las reglas opcionales. Eliges una y le das a «Unirme». Se llega desde «Tus partidas» y desde Inicio.
  - Las salas salen ahí hasta que empiezan, o como mucho 14 días.
  - Puedes esperar en 5 salas públicas a la vez como mucho.
- **Quién puede unirse:** al crear una partida eliges «Solo con el enlace», como hasta ahora, o «Cualquiera», y entonces sale en «Buscar partida». La revancha conserva lo que elegiste.
- **Quitar de la sala:** quien crea una sala puede quitar a alguien antes de empezar, y esa persona ya no puede volver a unirse a ella.

### Para quien administra

- Hay una migración nueva (la columna `games.public` y la tabla `lobby_removals`), que se aplica sola al arrancar.
- Unirse a salas tiene un límite diario por cuenta, además del de 5 salas públicas a la vez.
- **El CI espera menos:** las pruebas en navegador se reparten en cinco trabajos en paralelo en lugar de dos: la partida, las capturas y la prueba de anchos de pantalla partida en tres grupos (móviles, tabletas y escritorio). La espera de una PR baja de unos 15-19 minutos a unos 7.
- **Fijar una versión ya no repite las pruebas:** la PR de `scripts/release.sh` solo cambia `kustomization.yaml` a imágenes ya probadas, así que ni la PR ni `main` las vuelven a pasar.

## [v2.6.0] — 2026-12-21

### Nuevo

- **Pedir acceso:** quien no tiene invitación ya puede apuntarse a la lista de espera desde la pantalla de entrada («¿No tienes invitación? Pide acceso»).
  - Deja su correo y su nombre, y confirma el correo con un enlace.
  - Cuando la administración le da paso, recibe otro correo con su enlace para crear la cuenta.
  - Las invitaciones de siempre siguen igual: con un enlace de alguien que ya juega se entra directamente.
- **Mayoría de edad:** para crear una cuenta o pedir acceso hay que marcar «Tengo 18 años o más».

### Mejorado

- **Condiciones de uso y política de privacidad** al día: PtasPoly ya no es solo con invitación, es para mayores de 18 años, y se explica qué datos guarda la lista de espera y cuánto tiempo. Al entrar te pedirá aceptarlas de nuevo.

### Para quien administra

- **Pestaña «Solicitudes» en el panel:** las personas que confirmaron el correo, con «Dar paso» o «Descartar».
  - Dar paso crea una invitación de un solo uso que dura 14 días y se la envía por correo.
  - Descartar no le avisa. Si te equivocas, puedes darle paso más tarde desde «Decididas».
  - El número de pendientes sale en la pestaña y en el Resumen. Además, te llega como mucho un aviso al día (push o correo) si hay solicitudes nuevas.
- **La respuesta al pedir acceso es siempre la misma**, tenga o no cuenta ese correo, para que nadie pueda averiguar quién juega. Hay límites por IP y por correo y un campo trampa para bots.
- **Limpieza automática:** las solicitudes sin confirmar se borran a los 7 días y las ya respondidas, a los 90 (`PTASPOLY_RETENTION_ACCESS_UNCONFIRMED_DAYS` y `PTASPOLY_RETENTION_ACCESS_DECIDED_DAYS`).
- **La documentación interactiva de la API** (`/api/docs` y `/api/openapi.json`) ya solo existe en un stack local.
- **Sin correo configurado**, las solicitudes no pueden confirmarse: la lista de espera necesita el SMTP, como la verificación de correo.
- Hay una migración nueva (la tabla `access_requests`), que se aplica sola al arrancar.

## [v2.5.0] — 2026-12-15

### Nuevo

- **Verificación en dos pasos:** en Ajustes → Seguridad puedes pedir, además de la contraseña, un código de una app de autenticación del móvil (Aegis, Google Authenticator, 1Password...).
  - Se activa en un minuto: escaneas un QR, escribes el código y guardas diez códigos de recuperación por si pierdes el móvil.
  - Es opcional para jugar, y obligatoria para quien administra la app.
  - Desde Ajustes puedes desactivarla o pedir códigos de recuperación nuevos.

### Para quien administra

- La verificación en dos pasos necesita una clave nueva, `PTASPOLY_TOTP_KEY`, en el Secret. Está explicado en `docs/DEPLOY.md`, sección 2. Genérala una vez con:

  ```bash
  openssl rand -base64 32 | tr '+/' '-_'
  ```

- **Sin la clave no cambia nada:** la verificación no se ofrece y el panel de administración funciona como antes. Con la clave, el panel pide activarla antes de entrar.
- **Si alguien pierde el móvil y los códigos de recuperación**, se la quitas desde el panel, en Usuarias. Si eres tú: `python -m ptaspoly_api.cli reset-2fa correo`.
- Por dentro:
  - los secretos se guardan cifrados con la clave y los códigos de recuperación, como hash;
  - hay una migración nueva (`users.totp_secret`, `users.totp_enabled_at` y la tabla `recovery_codes`), que se aplica sola al arrancar.
- La política de privacidad menciona los datos de la verificación en dos pasos. Solo se guardan si alguien la activa y sirven para lo que ya estaba (proteger la cuenta), así que la versión no cambia y nadie tiene que volver a aceptarla.

## [v2.4.0] — 2026-12-15

### Mejorado

- **Fichas nuevas:** las diez de siempre están redibujadas con el mismo trazo que los iconos del tablero, y se distinguen mejor a tamaño pequeño. Hay **tres fichas gallegas nuevas: queimada, sardiña y botafumeiro**. Las eliges en tu Perfil.

### Para quien administra

- `PIECES` (backend) y `PIECE_GLYPHS` (frontend, `Piece.svelte`) tienen ahora 13 fichas, y una prueba comprueba que coinciden. Las partidas y las cuentas guardadas no cambian.
- No hay que hacer nada al desplegar.

## [v2.3.1] — 2026-12-15

### Mejorado

- Mantenimiento: la app funciona ahora sobre versiones más nuevas de Python y de sus librerías. Al jugar no cambia nada.

### Para quien administra

- La imagen del backend pasa a **Python 3.15**, y la del frontend lleva al día svelte, marked, DOMPurify y las tipografías. Las dos pasan el escaneo de Trivy.
- CI con las versiones nuevas de las actions: setup-node 7, upload-artifact 7, build-push-action 7 y attest-build-provenance 4. Las pruebas usan vitest 5.
- `CLAUDE.md` nuevo, con lo imprescindible para trabajar en el código.
- No hay que hacer nada al desplegar.

## [v2.3.0] — 2026-12-14

### Nuevo

- **Regla opcional nueva, «Noche de farolas».** Al crear la partida puedes activarla.
  - Una vez por partida, si te toca pagar algo que no cubrirías ni vendiéndolo todo, no te arruinas al momento: sales a la calle y eliges una de tres farolas.
  - Dos esconden un cliente que te paga la deuda. El **generoso** además te deja propina: lo normal son 500 ptas, a veces más, y alguna vez aparece un cliente VIP. El **justo** te paga lo que debías, ni un duro más.
  - En la otra te espera una **paliza**: acabas en el hospital y en bancarrota.
  - Si no eliges a tiempo, se elige una farola al azar.

### Mejorado

- **Tablero de la USC:** la Facultade de Filoloxía y la de Filosofía sustituyen a la Biblioteca Concepción Arenal y al CiTIUS, que no eran facultades. Las partidas que ya están en marcha siguen con su tablero; las nuevas y las revanchas salen con el nuevo.

### Para quien administra

- La regla se guarda en cada partida como `rules.streetlights` y por defecto está apagada, así que las partidas guardadas no cambian. Acción nueva `pick_streetlight`, con `choice` 0, 1 o 2.
- No hay que hacer nada al desplegar.

## [v2.2.0] — 2026-12-03

### Mejorado

- **Perfil y Ajustes, por separado.** Arriba a la derecha, tu ficha abre el menú de tu cuenta: Perfil, Ajustes y Salir.
  - **Perfil** es quién eres: nombre, @nick, forma de trato, pronombres, ficha, color y tus números. Una tarjeta nueva enseña cómo te ven en las partidas, y cambia mientras editas.
  - **Ajustes** es cómo funciona la app para ti: idioma, apariencia, «al jugar» (animaciones, sonido, terminar el turno solo, comentarista), avisos, vacaciones, horas de silencio, invitaciones, seguridad y tus datos.
  - Los enlaces antiguos (por ejemplo, el de los avisos en los correos) te llevan solos al sitio nuevo.
- **@nick comprobado mientras escribes**, en el perfil y al registrarte:
  - si está libre o ya lo tiene otra persona, sin tener que guardar;
  - si está cogido, te propone otros libres, que puedes usar con un toque;
  - avisa al momento si sobra o falta algo (de 3 a 20 letras sin tildes, números o _) o si el nombre está reservado.

### Para quien administra

- La administración está ahora en el menú de la cuenta, no en la barra.
- Endpoint nuevo `GET /api/users/nick-available?nick=`:
  - responde `free`, `taken`, `yours`, `bad_format` o `reserved`, con hasta 3 sugerencias;
  - funciona sin sesión, porque el registro lo necesita, con un límite de 20 consultas por minuto por IP sin sesión y 60 con sesión.
- No hay que hacer nada al desplegar.

## [v2.1.0] — 2026-12-02

### Nuevo

- Si una partida se queda parada, la administración ahora puede ayudar: jugar el turno de quien no responde, como cuando se acaba el plazo, o terminarla. En ese caso gana quien tenga más patrimonio, como con el límite de rondas, y el historial lo cuenta. El chat de cada partida sigue siendo solo de quienes juegan: la administración no lo ve.

### Para quien administra

- **Panel → Partidas:** todas las partidas, sean tuyas o no.
  - Filtros: en curso, **atascadas**, salas, terminadas, abandonadas y archivadas, con cuántas hay en cada uno.
  - Una partida está atascada si su turno venció hace más de 10 minutos (el worker no lo jugó) o si lleva 3 días sin jugadas.
  - Si hay turnos vencidos, el resumen enlaza directamente a las atascadas.
- **«Mirar»** abre la partida en modo espectador:
  - tablero, saldos, propiedades, subastas (sin importes) e historial, refrescándose cada 10 segundos;
  - **nunca el chat ni los intercambios**: la API no los devuelve, y hay un test que lo comprueba.
- **Acciones**, cada una con confirmación y en el registro de seguridad (quién, qué partida y cuándo):
  - **Pasar turno:** cuenta como un turno vencido de esa persona.
  - **Terminar:** acción nueva del motor, `end_game`, con el motivo `ended_by_admin`. Se cancelan las subastas y los intercambios pendientes y se avisa a quienes juegan.
  - **Archivar:** salas, abandonadas y terminadas. Las saca de las listas de todo el mundo; una sala archivada queda abandonada. Se pueden desarchivar.
- **Migración:** `games.archived_at` y `security_events.detail`. Se aplica sola al desplegar.
- `main` ya no repite las pruebas que pasó la PR si el código es idéntico: va directo a las imágenes y la publicación.

## [v2.0.0] — 2026-12-02

### Mejorado

- **PtasPoly tiene casa propia: https://ptaspoly.rexwithluv.dev.** La dirección antigua (`rexwithluv.dev/casina`) te lleva sola a la nueva, también desde enlaces viejos y correos.
  - **Tienes que volver a entrar una vez** con tu correo y tu contraseña: la sesión iba atada a la dirección antigua.
  - **Si la tenías instalada en el móvil**, quítala y vuelve a añadirla desde la dirección nueva.
  - Tus partidas, tus datos, tus ajustes y los avisos activados siguen como estaban. El idioma y la apariencia se recuperan solos al entrar.
- **Los correos llegan de `avisos@ptaspoly.rexwithluv.dev`.** Si contestas, la respuesta va a `hola@ptaspoly.rexwithluv.dev`, que alguien lee. Si alguno cae en spam, marca que no lo es.
- Para cualquier cosa sobre tus datos, escribe a `privacidad@ptaspoly.rexwithluv.dev`.

### Arreglado

- El aviso de bancarrota no salía si pasabas al final del turno con «Ver el final».

### Para quien administra

**Al desplegar** hay una mudanza con unos minutos de parada. Sigue `docs/MIGRATION-2.0.md`: DNS, correo con Brevo y Cloudflare Email Routing, y después `scripts/migrate-to-ptaspoly.sh` (`--check` para ensayar, `--rollback` para volver y `--cleanup` a la semana).

- **Todo se llama `ptaspoly`:** namespace, `ptaspoly-env`, `ptaspoly-secrets`, la base de datos, las imágenes `ghcr.io/rexwithluv/ptaspoly-backend` y `-frontend`, los paquetes `ptaspoly_api` y `ptaspoly_engine` y la CLI (`python -m ptaspoly_api.cli`).
- **Variables `PTASPOLY_*`.** Las `CASINA_*` siguen valiendo durante toda la v2.x, con un aviso en el log que dice cuáles quedan; dejan de valer en la v3.0. El script de la mudanza renombra el Secret y `deploy/instance.env`.
- **La app está en la raíz** de su subdominio y la API en `/api`. El Ingress `ptaspoly-old-address` redirige permanentemente `rexwithluv.dev/casina/…` a la misma ruta en la dirección nueva.
- **Origen propio:** las cookies, el almacenamiento y el service worker ya no se comparten con nada más del dominio (`docs/SECURITY.md`).
- **`PTASPOLY_SMTP_REPLY_TO`** (nuevo): la cabecera `Reply-To` de todos los correos. Los ejemplos de configuración traen Brevo.
- Cambian la cabecera anti-CSRF (`X-Requested-With: ptaspoly`), la cookie (`ptaspoly_session`) y las claves del navegador (`ptaspoly.*`).
- Docker Compose tiene nombre fijo (`ptaspoly`), así que no depende del nombre de la carpeta. La app local queda en `http://localhost:8080`. Cómo recuperar la base de datos local antigua: `docs/MIGRATION-2.0.md`, 6.
- Test nuevo, `test_no_old_name.py`: falla si el nombre antiguo aparece fuera de una lista cerrada (este histórico, la guía de la mudanza y el tema «Casiña»).

## [v1.12.0] — 2026-12-02

### Nuevo

- **«¿Completa un grupo?»:** al comprar, al pujar y en la ficha de una calle libre se avisa si con ella **completas un grupo** o si **otra persona lo completaría**. También se dice cuánto cobrarías de alquiler, cuántos transportes o servicios tendrías.

### Mejorado

- **Pujas sin barra deslizante:**
  - botones grandes con las cifras típicas (mitad del precio, precio de la calle, un poco por encima, todo lo que tienes);
  - siempre, un campo para escribir la cifra exacta, con − y + de 10 en 10 (manteniendo pulsado va más rápido, y también con las flechas del teclado);
  - debajo, cuánto te quedaría y cuánto pujas respecto al precio;
  - los errores salen junto al campo.
- **Te toca pagar**, en dos pestañas:
  - **«Que lo haga el banco»** enseña antes, paso a paso, exactamente lo que haría: qué hipoteca, qué vende y cuánto da cada cosa, cuánto te queda, qué alquileres dejas de cobrar y cuánto costará recuperarlas. Los nombres de las calles se pueden tocar.
  - **«Lo hago yo»** tiene una barra con lo que llevas reunido y avisa si una calle no se puede hipotecar porque su grupo tiene casiñas.
- **Historial más claro:**
  - dentro de cada turno se lee en orden, de arriba abajo;
  - lo que va junto va en una línea: la tirada con el movimiento y la Salida, la carta con lo que cobras o pagas, caer en «¡A Cruising!» con ir allí;
  - cada turno dice cuánto ganó o perdió quien jugaba.
- **La bancarrota se explica:** cuando una deuda no se puede cubrir ni vendiendo e hipotecando todo, sigue siendo inmediata, pero ahora sale un aviso con el desglose: lo que debías, lo que llegabas a reunir, lo que faltaba y quién se queda con tu dinero y tus propiedades. El historial lo cuenta igual.
- **Hipotecadas a la vista:**
  - en Propiedades llevan las mismas rayas que en el tablero, el punto del grupo hueco y la etiqueta «Hipotecada»;
  - arriba, un resumen con cuántas tienes hipotecadas y cuánto costaría recuperarlas;
  - en Jugadoras, los puntos de las hipotecadas salen huecos.

### Para quien administra

- La partida incluye `liquidation_preview` cuando te toca pagar. Lo calcula el motor sobre una copia de la partida, así que el desglose coincide siempre con lo que hace el banco; un test lo comprueba.
- El evento `bankrupt` de una deuda impagable lleva `owed`, `reason` y `had`. Los eventos antiguos, sin esos campos, se siguen mostrando como antes.
- `e2e/layout.mjs` recorre también una subasta abierta y una deuda (las dos pestañas) en los 11 anchos, y pasa axe por esas pantallas. `LAYOUT_SHOTS=1` guarda una captura de cada pantalla.
- Escenario nuevo: una subasta empatada desde la tarjeta nueva, en la que gana quien pujó antes. El de la deuda comprueba que el banco hace lo que anunciaba.

## [v1.11.0] — 2026-11-30

### Nuevo

- **App instalada más pulida:**
  - al abrirla en iPhone y iPad aparece la moneda sobre el color del tema, en vez de un destello blanco;
  - manteniendo pulsado el icono hay accesos directos a «Mis partidas» y «Nueva partida» (Android, Windows y Mac);
  - el diálogo de instalación enseña cómo se ve la app en el móvil y en el ordenador.
- **Alto contraste** en Apariencia: textos y bordes más marcados y enlaces subrayados, en los cinco temas y en claro y oscuro. Se activa solo si el dispositivo pide más contraste.
- En Avisos, si desbloqueas los avisos en el navegador con la página abierta, se nota al momento, sin recargar.

### Mejorado

- La imagen del frontend actualiza los paquetes de su base al construirse. Así incluye el arreglo de una vulnerabilidad crítica en `brotli` (CVE-2026-111497) que detectó el nuevo análisis del CI antes de publicar.

### Para quien administra

- Las imágenes llevan una **procedencia firmada** y su inventario de componentes (SBOM). Se comprueban con `gh attestation verify` (ver `docs/DEPLOY.md`, 1).
- El CI fija cada *action* por su SHA (Dependabot las sigue actualizando), pone tiempo máximo a todos los jobs y deja un resumen en cada ejecución (tests, cobertura, e2e, imágenes y Trivy). Además falla si una imagen tiene un problema crítico con arreglo.
- Las imágenes `sha-*` de más de 30 días se borran solas cada semana, salvo las 10 más recientes. Las versiones no se tocan.

## [v1.10.1] — 2026-11-30

### Arreglado

- **Con el tablero en 3D ya se puede volver al 2D:** el tablero inclinado tapaba el botón para desactivarlo.
- El tablero en 3D ya no se sale por los lados ni invade la columna de la derecha, en móvil, tablet ni escritorio.
- Con la partida en media pantalla de escritorio (o en un portátil), las cinco pestañas (Jugadoras, Propiedades, Tratos, Chat e Historial) caben siempre; antes «Historial» quedaba cortada.
- En los móviles más estrechos la cabecera ya no se sale de la pantalla cuando aparece el aviso de turnos.
- En la lista de partidas, los filtros pasan a una segunda línea en vez de esconderse en un scroll lateral.

### Para quien administra

- Prueba nueva, `e2e/layout.mjs`, también en el CI: recorre las pantallas principales en 11 anchos, de 320 a 1920 px, y falla si algo se sale, se corta o se pisa.

## [v1.10.0] — 2026-11-30

### Nuevo

- **PtasPoly es software libre:** el código tiene la licencia AGPL-3.0 y los contenidos (tableros, cartas, ayuda, iconos y logo), la CC BY-SA 4.0. El pie de la app enlaza al código fuente.

### Mejorado

- **Iconos del tablero más claros:** Cruising es ahora una farola, Suerte es una estrella fugaz y la Cafetería del tablero de la USC lleva una taza de café. Las partidas en curso también ven los iconos nuevos.
- **El Campus USC tiene más personalidad:** Cruising pasa a ser la **Revisión de exámenes**, el Tesoro Público son las **Becas** y la Suerte es el **Botellón**, que puede salir bien o mal. Las cartas son nuevas, pero tienen los mismos efectos que antes. El dorso de cada carta y los mazos del centro del tablero llevan el icono de su casilla en ese tablero.
- **Cada tablero habla a su manera:** en el Campus USC el historial, los botones y el comentarista ya no dicen «te fuiste de Cruising» ni «pagaste el taxi», sino «¡Suspendiste! A revisión», «pagaste las tasas» o «sacaste dobles y te subieron la nota», y se pasa por Matrícula en vez de por la Salida. Las partidas en curso conservan sus textos.
- Las cartas de todos los tableros hablan del resto de la mesa sin dar por hecho el género: «a cada participante», «si ya es de alguien».
- Al crear una sala ya solo se ofrecen **Tui y Vigo** y **Campus USC**. El tablero «Tui» deja de ofrecerse, pero las partidas que ya lo usan, y sus revanchas, siguen funcionando.
- La casiña ya no tiene una línea fina debajo de la puerta.

## [v1.9.0] — 2026-11-30

**Al desplegar:** trae una migración que convierte los temas guardados (Ría pasa a Casiña; Minimal y Moderno pasan a Rúa). Se aplica sola.

### Nuevo

- **Cinco temas nuevos**, en claro y oscuro (#45): **Tradicional** (el de siempre y el que sale por defecto), **Casiña** (musgo, ría y granito), **Duro** (colores de billete de pesetas y sombras de cartón), **Burbuja** (chicle, piscina y oro) y **Rúa** (azul de placa de calle y amarillo de señal). Cada uno con su tipografía. En el perfil, el nombre de cada tema se escribe con su propia letra.
- **Logo nuevo: la moneda dibujada** (#25). Sale en la cabecera, en la bienvenida, en el icono de la app y como icono de la pestaña, y toma los colores del tema que elijas. El **sello torcido** acompaña al cartel del centro del tablero y a «O Xornal».

### Mejorado

- Los temas **Ría, Minimal y Moderno desaparecen**: si usabas Ría pasas a Casiña, y si usabas Minimal o Moderno, a Rúa.
- **Letras más finas en el tema Tradicional**: botones y etiquetas con su negrita de verdad (antes se «engordaban» a mano), cursiva real, cifras alineadas en las cantidades («3.250 ptas»), Abril Fatface solo en los títulos grandes y el texto un poco más grande.
- El **mural** de cada partida pasa a llamarse **chat**: en la pestaña, en la ayuda y en los textos legales (solo cambia el nombre).
- **Adiós a los emojis** (#105): en su lugar, iconos dibujados con el mismo estilo que el resto, que cambian de color con el tema. En el historial, los grandes momentos (bancarrotas, subastas, tratos, turnos vencidos, victorias) llevan su icono delante; también la campana de «Activar avisos», la luna de quien está en pausa, la corona de quien creó la sala y el dado del aviso «te toca». Los avisos al móvil y los correos van solo con texto.
- El pie de página se queda siempre abajo del todo, aunque la página sea corta, y ahora dice «Feito con <3 por @rexwithluv en terriña galega».

## [v1.8.0] — 2026-11-30

**Al desplegar:** trae una migración (columna `users.last_paper_date`), que se aplica sola.

### Nuevo

- **Pantalla de Inicio** (#78). Al entrar ves un resumen en frases: un saludo, en qué partidas te toca (la más urgente primero), tus números, lo último que ha pasado en tus partidas en las últimas 24 horas y botones para crear una partida o ver todas. La lista de partidas pasa a «Partidas».
- **O Xornal de PtasPoly**: la primera vez que entras cada día, Inicio se abre como un periódico. El titular es tu partida más urgente («Ana, a un paso de la ruina en…»), le siguen noticias breves de tus partidas y las cifras. Desde el resumen puedes volver a leerlo cuando quieras.
- **Al registrarte** eliges cómo quieres que hablemos de ti (femenino, masculino o sin género), y si quieres tus pronombres y tu @nick. Si no pones @nick, se te asigna uno a partir de tu nombre, que puedes cambiar en el perfil.

### Mejorado

- **Los textos generales también siguen tu forma de trato** (#74): «Invitar a una amiga», «a un amigo» o «a alguien»; «Jugadoras», «Jugadores» o «Participantes»; «cada una», «cada uno» o «cada quien»… Las cuentas que ya existían están en «sin género» hasta que lo cambies en tu perfil. Quien todavía no ha entrado (inicio de sesión, invitación, ayuda) los ve sin género, igual que los textos legales, que cambian de redacción pero no de contenido.
- «Esa persona ya no está en la partida» en lugar de «Esa jugadora…».

## [v1.7.0] — 2026-11-30

**Al desplegar:** trae una migración (columnas `address`, `pronouns` y `username` en `users`), que se aplica sola. La política de privacidad sube a la versión 4 porque recoge los datos nuevos (opcionales), así que a cada persona se le pedirá aceptarla otra vez al entrar.

### Nuevo

- **Cómo quieres que hablemos de ti** (#74): en tu perfil eliges femenino, masculino o sin género. Los textos que hablan de ti siguen tu elección, tanto los que ves tú como los que ve el resto («Dormida», «Dormido» o «En pausa»; «vas 1.ª», «vas 1.º» o «puesto 1»). Si no eliges nada, los textos van sin género.
- **Nombre de usuario (@nick)**, único, y **pronombres** opcionales. Los dos salen junto a tu nombre en la pestaña Jugadoras. Al abrir el perfil se te propone un @nick sacado de tu nombre.
- **Tus números**, nueva sección del perfil (primer paso de #78 y #79). Cuenta en frases cuántas partidas has jugado y ganado, cuánto has cobrado de alquiler en total y en la última semana, tu calle estrella y cuántos turnos seguidos llevas jugados a tiempo.
- **Colores que se distinguen también con daltonismo** (#75): el perfil ofrece una paleta de 8 colores pensada para cualquier tipo de visión (además de «Otro» para elegir libremente). En cada partida, si tu color se parece demasiado al de alguien que juega antes, ya sea a simple vista o para una persona daltónica, se te asigna otro de la paleta. Antes solo se cambiaba si era exactamente el mismo.
- **Tamaño de letra** (normal, grande o muy grande) en Apariencia. La partida sigue cabiendo en el móvil también con la letra más grande.
- Al escribir una contraseña nueva (registro, recuperarla o cambiarla en el perfil), un **indicador de robustez** te dice si es corta, floja, aceptable o fuerte, y anima a usar una frase.

### Mejorado

- Algunos textos ya no dan por hecho el género de nadie: «Propiedad de Ana» en lugar de «Dueña: Ana», y la plaza de quien borra su cuenta pasa a llamarse «Cuenta borrada». La bienvenida sigue tu forma de trato: «¡Benvida!», «¡Benvido!» o, sin género, «¡Te damos la bienvenida!».
- Avisos del navegador: el botón para desactivarlos dice qué hace («Desactivar en este dispositivo»), y si los tienes bloqueados se explica cómo volver a permitirlos en iPhone, Android o el ordenador.

### Arreglado

- **Lista de partidas** (#21): las salas y partidas en curso salen siempre todas. Antes, con más de 100 partidas, una en curso antigua podía no aparecer en la lista aunque te tocara jugar en ella. Las terminadas llegan de 20 en 20, con un botón «Ver más partidas terminadas».
- Las tablas de la política de privacidad y de cookies caben en el móvil: antes la última columna («Duración») quedaba oculta a la derecha.

## [v1.6.0] — 2026-11-30

**Al desplegar:** trae una migración de base de datos (columna `users.disabled_at`); se aplica sola al arrancar el backend, como siempre.

### Nuevo

- **Modo narrador** (#57), desactivado por defecto: actívalo en tu perfil (Apariencia) y el centro del tablero cuenta los grandes momentos como un locutor («¡Golpe duro! Bea suelta 450 ptas de alquiler a Ana»), con varias frases para no repetirse. Si quieres, también lo lee en voz alta con la voz de tu navegador.

### Para quien administra

- **Panel de administración** en `/admin` (#33), solo para cuentas administradoras (en el móvil se abre desde el perfil). Tiene tres pestañas:
  - **Resumen**: cuentas, partidas y estado del worker contados en frases, con un aviso si hay turnos vencidos o avisos atascados.
  - **Usuarias**: buscador y botón para **desactivar o reactivar una cuenta**. La cuenta desactivada no puede entrar, se le cierran las sesiones y sus partidas siguen.
  - **Invitaciones**: las últimas 50 con sus usos, y un botón para crear más.

## [v1.5.0] — 2026-11-30

**Al desplegar:** el juego pasa a llamarse **PtasPoly**. Cambia en tu `deploy/instance.env` `CASINA_APP_NAME=PtasPoly` (sale en los correos y los avisos) y, si quieres, el nombre de `CASINA_SMTP_FROM`. La interfaz ya viene con el nombre nuevo.

### Mejorado

- **El juego se llama PtasPoly**: en la cabecera, el tablero, la pestaña del navegador, la app instalada, los correos y los avisos.
- Las fichas del tablero llevan un borde claro y oscuro, así se ven sobre cualquier casilla, banda de color o tema; si coinciden varias en la misma casilla, se encogen para caber. El nombre de cada casilla dice quién está en ella (para lectores de pantalla) (#75).
- **Perfil más cómodo** (primeros pasos de #79): índice de secciones arriba para saltar a cada una, fichas con su nombre y la elegida bien marcada, y un botón para **cerrar las demás sesiones** (si pierdes el móvil o entraste en un ordenador ajeno).
- La lista de partidas, ya como en la propuesta elegida: cada partida con su tablero en miniatura, cuánto dinero tienes y en qué puesto vas («Tienes 1.500 ptas · vas 1.ª de 3»), y los filtros como píldoras.
- **Pantalla de la partida en el móvil** (#24, propuesta A): las secciones (Jugadoras, Propiedades, Tratos, Mural, Historial) pasan a una barra fija abajo con iconos, y la jugada principal (tirar, comprar o subastar, terminar el turno) queda siempre a mano justo encima. Bajo el tablero, el dinero de cada jugadora de un vistazo. «Jugar en automático» sale de la pestaña Jugadoras y va junto al turno, también en el ordenador.

### Para quien administra

- Más pruebas como base: tests unitarios del frontend con vitest (`npm test`): dinero, dispositivos, que gallego y español tengan las mismas claves sin textos a medias, y que **cada tipo de evento real del motor** se lea bien en el historial en los dos idiomas (`backend/scripts/dump_events.py` genera los ejemplos y un test del backend avisa si falta alguno). El CI mide la cobertura del backend (88 %) y falla por debajo del 85 %, y ahora ejecuta también los tests de textos y despliegue, que se quedaban fuera.

## [v1.4.0] — 2026-11-30

**Al desplegar:** como siempre, ningún paso nuevo.

### Nuevo

- **Presentación para quien llega sin cuenta** (parte de #27): junto a «Entrar», un recuadro explica qué es el juego, cómo se juega en tres pasos y que es gratis, sin anuncios y sin dinero real, con enlaces a «Cómo se juega» y «Novedades».

### Mejorado

- **Nueva lista de partidas** (#21, #22): arriba las que te toca, con lo que te queda de tiempo y un botón «Jugar»; después las que están en curso, las salas de espera y, plegadas, las terminadas. Filtros con contador (se recuerdan) y buscador por nombre o jugadora. En el ordenador, los filtros van en una columna a la izquierda.

## [v1.3.0] — 2026-11-29

**Al desplegar:** como siempre (`git pull && kubectl apply -k .`). La migración nueva se ensaya y aplica sola antes de arrancar.

### Nuevo

- **Mejor como app instalada** (#56): en el móvil, la lista de partidas sugiere añadir la app a la pantalla de inicio y explica cómo (en Android, con un botón «Instalar»); se puede cerrar y no vuelve en 30 días. Si sale una versión nueva mientras la tienes abierta, te avisa para recargar.
- **Te enteras de tus turnos en otras partidas** (#53): estés en la lista o dentro de otra partida, suena un aviso (si tienes los sonidos activados) y sale un mensaje «¡Te toca en «X»!» que te lleva a ella. En la barra de arriba aparece «🎲 Te toca en N partidas» mientras alguna te espere. Con varias pestañas abiertas solo avisa una, y el número del icono de la app instalada se actualiza estés donde estés.
- **Novedades dentro de la app** (#62): el número de versión del pie lleva a una página con lo que ha cambiado en cada versión, y al llegar una versión nueva te sale un aviso discreto arriba («Hay novedades…») hasta que lo veas.

### Mejorado

- En la lista de partidas, las jugadas que aún no has visto se llaman «jugadas nuevas» (antes «novedades», que ahora es lo que cambia en la app).
- La ayuda aclara que en una subasta puede pujar también quien no quiso comprar la calle (como en las reglas oficiales; el juego ya lo permitía).

### Arreglado

- En el iPhone, la app instalada ya no deja una franja blanca arriba: la barra de estado toma el color de la cabecera, y en el resto de móviles la barra del navegador también sigue el tema. En horizontal, nada queda bajo la muesca.

### Para quien administra

- CI más rápido (#52): el e2e corre en dos tandas en paralelo (juego + capturas), las imágenes del stack se construyen una sola vez y con caché, y los PR que solo tocan `docs/` o el README no lanzan el pipeline. En local, `docker compose` construye la imagen del backend una vez para `migrate`, `backend` y `worker`.
- La app abre un solo canal de actualizaciones en vivo (SSE) por pestaña, compartido por la barra, la lista y la partida.
- Migración nueva: `users.last_seen_version` (columna opcional; no toca las partidas). El backend lee `CHANGELOG.md` desde la imagen.

## [v1.2.0] — 2026-11-29

**Al desplegar:** revisa en tu `deploy/instance.env` que `CASINA_DATA_CONTROLLER` tenga tu nombre (sale en la política de privacidad como responsable). Los ConfigMaps antiguos `casina-boards-…`, `casina-cards-…`, `casina-help-…` y `casina-legal-…` ya no se usan; puedes dejarlos (no molestan) o borrarlos con:

```bash
kubectl -n casina get configmap -o name | grep -E 'casina-(boards|cards|help|legal)-' | xargs -r kubectl -n casina delete
```

### Nuevo

- Limpieza automática de datos (#36): se borran solos los avisos ya enviados (a los 30 días), las salas que nunca empezaron (tras 30 días sin actividad) y las cuentas que no confirmaron el correo ni jugaron nunca (a los 7 días). Las partidas empezadas o terminadas no se tocan nunca.

### Mejorado

- Política de privacidad y condiciones revisadas: explican todo lo que guardamos y cuánto tiempo. Verás una vez el aviso de textos actualizados.
- Todo el dinero en «ptas», también en el historial de la partida, las cartas, los botones (`+ casiña · 50 ptas`, `Pujar 120 ptas`), los intercambios y el aviso de subasta ganada.
- La descarga de tus datos incluye también tus ajustes (interfaz, zona horaria, horas de silencio, vacaciones).
- Tus sesiones abiertas se ven como «Chrome en Android» en lugar de un código ilegible.
- La subasta explica cuándo cierra y cuántas habéis respondido, y la carta para salir de Cruising se llama igual en todos los tableros.

### Arreglado

- En el móvil la pantalla de partida se salía 2 px por la derecha (scroll lateral) y la última pestaña se cortaba.
- Las tildes de las casillas del tablero (ORDÓÑEZ, CÍES, VALENÇA) se cortaban.
- Con el tablero plano los dados tapaban el rótulo «¡Te toca!» o el texto de la última jugada: ahora ocupan el sitio de los mazos.
- Página propia para direcciones que no existen; la invitación caducada enlaza a «Entrar»; separación entre «Entrar» y «¿Olvidaste la contraseña?».

### Para quien administra

- **Los textos legales, la ayuda, los tableros y las cartas van dentro de la imagen del backend** y ya no en un ConfigMap: lo que ven las jugadoras siempre corresponde a la versión desplegada (antes un `git pull` + `kubectl apply -k .` publicaba textos de una versión posterior; en producción salían `{lobby_days}` sin rellenar).
- Plazos de la limpieza configurables con `CASINA_RETENTION_*` (ver `deploy/instance.env.example`); las cuentas sin verificar solo se borran si hay correo configurado.
- Sin correo configurado, la app ya no promete avisos por email ni pide confirmar el correo.

## [v1.1.0] — 2026-11-29

**Al desplegar:** como siempre, ningún paso nuevo.

### Mejorado

- El dinero se escribe siempre en «ptas» (`1.500 ptas`), también en las escrituras y las subastas (#49).
- Con el tablero en 2D los dados son planos y barajan sus caras al tirar; los cubos 3D quedan para el tablero 3D (#50).

### Arreglado

- Entrar en la app sin la barra final de la dirección (u otras direcciones que redirigen) ya no lleva a una dirección rota con `:8080` (#58).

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

### Tus datos, a salvo
- Cuentas por invitación, contraseñas protegidas y límites de intentos. Puedes descargar o borrar tus datos desde el perfil (RGPD).
- Copias automáticas: cada noche y antes de cada versión.
- Cada versión se ensaya sobre una copia de los datos y comprueba todas las partidas antes de arrancar. Si algo falla, sigue la versión anterior.

### Para quien administra
- Sesiones httpOnly, argon2, protección CSRF y límites de peticiones. Copias: se guardan 14 nocturnas y 5 previas a cada versión.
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
