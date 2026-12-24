# Estado del equipo de PillB

Actualizado: 2026-12-24, 17:50 de Lima.

## Ahora

| Qué | Dónde | Estado |
|---|---|---|
| Datos internos, API y consola de carga | #226 | En `main` |
| Datos externos cada hora | #230 | En `main` |
| Pantallas, proyección, entrada «Tablero» y lugar para subpestañas públicas | #227 | En `main` (024e396e). Falta comprobarlo en el sitio publicado |

## Decidido

- Hay una sola entrada «Tablero» en el menú, y abre `/tablero/`.
- La vista del #231 entra como subpestaña pública, sin cuenta: `/tablero/#/publico/fen`. El detalle está en
  [este comentario](https://github.com/PillB/observatorio-enso-peru/pull/231#issuecomment-8045880920).
- «Tablero» está junto a «Boletín» en la versión A y junto a «Inicio», con botón propio, en la B.
- El formato de los datos externos es `tablero-externo/1` (`docs/tablero/contrato/`).

## Sigue

1. Comprobar el Tablero en el sitio publicado.
2. Comparar cada día la lluvia medida con la prevista, para saber cuánto acierta el pronóstico.
3. Probar en Firefox y Safari.

## Esperamos de Mirloct

- Pasar el #231 a subpestaña, partiendo de `main`.
