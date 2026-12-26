# Láminas de la v3

- El nombre dice la parte y el orden. Las que acaban en «hecho» son capturas de la app con cuentas de ejemplo.
- Lo que se decidió sobre cada una está en [`docs/V3.md`](../../docs/V3.md).
- `boyberry-5-tres-centros` está recortada: la parte de arriba enseñaba el logo del local.

## Fuentes
`fuentes/` guarda los programas que las dibujaron, tal como eran. Se recuperaron de una copia y faltan `base.mjs`, `comp.mjs`, `m1.mjs` y `piezas.json`, así que sirven de referencia pero no todos arrancan. Los dibujos definitivos están en la app (`frontend/src/lib`).

`fuentes/contraoferta-y-carcel/` es un boceto con los componentes de la app: se copia a `frontend/src/routes/login/lamina/` (`page.svelte` como `+page.svelte`), se arranca con `npx vite dev --port 5199` y se captura con `cap.mjs` y `hojas.mjs`. Esa ruta no se sube.

`fuentes/fiestas/` captura la app con la fecha cambiada (`cap.cjs`) y monta la lámina de las fiestas (`lamina.sh`, desde la raíz).

`fuentes/carcel/` es el boceto de las cárceles: `page.svelte` se copia igual que el anterior, y `node cap.mjs <carpeta>` saca las dos láminas. La parte de la cárcel de `contraoferta-y-carcel/` quedó descartada. De las cinco se quedan tres: Cruising, la casa de la abuela y la cárcel de siempre. Ya están programadas (`config/jails.yaml`).

`fuentes/publicos/` son las láminas del tono, la práctica y la portada. `page.svelte` y los `.json` se copian a `frontend/src/routes/login/lamina/` (`page.svelte` como `+page.svelte`) y `cap-portada.mjs` los captura. `cap-app.mjs` dibuja encima de las pantallas de verdad, con cuentas de ejemplo en un servidor local en modo test; necesita un `base.mjs` propio con `register` y `api`. `hojas.mjs` monta las láminas.
