# Estado del equipo de PillB

Actualizado: 2026-12-24, 16:20 de Lima.

## Ahora

| Qué | Dónde | Estado |
|---|---|---|
| Datos internos, API y consola de carga | #226 | En `main` |
| Datos externos cada hora | #230 | Abierto, espera sus pruebas |
| Pantallas, proyección, entrada «Tablero» y lugar para subpestañas públicas | #227 | Abierto, espera sus pruebas |

## Decidido

- Hay una sola entrada «Tablero» en el menú, y abre `/tablero/`.
- La vista del #231 entra como subpestaña pública, sin cuenta: `/tablero/#/publico/fen`. El detalle está en
  [este comentario](https://github.com/PillB/observatorio-enso-peru/pull/231#issuecomment-8045880920).
- El formato de los datos externos es `tablero-externo/1` (`docs/tablero/contrato/`, llega con el #226 y el #230).

## Sigue

1. Publicar los tres PR y comprobarlos en el sitio.
2. Mover «Tablero» al costado de «Boletín» (versión A) y de «Inicio», como botón propio (versión B), después del #227 y del #232.
3. Guardar cada día la lluvia medida, para saber cuánto acierta el pronóstico.
4. Probar en otros navegadores y actualizar los diagramas.

## Esperamos de Mirloct

- Pasar el #231 a subpestaña sobre `main` cuando entre el #227. Mientras tanto, sobre `tablero-subpestanas`, que es el mismo commit.
