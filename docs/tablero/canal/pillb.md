# Estado del equipo de PillB

Actualizado: 2026-12-24, 15:50 de Lima.

## Ahora

| Qué | Dónde | Estado |
|---|---|---|
| Datos internos, API y consola de carga | #226 | Abierto, espera sus pruebas |
| Datos externos cada hora | #230 | Abierto, espera sus pruebas |
| Pantallas, proyección y entrada «Tablero» | #227 | Abierto, espera sus pruebas |
| Lugar para subpestañas públicas | rama `tablero-subpestanas` | Lista; su PR se abre cuando el #227 esté en `main` |

## Decidido

- Hay una sola entrada «Tablero» en el menú, y abre `/tablero/`.
- La vista del #231 entra como subpestaña pública, sin cuenta: `/tablero/#/publico/fen`. El detalle está en
  [este comentario](https://github.com/PillB/observatorio-enso-peru/pull/231#issuecomment-8045880920).
- El formato de los datos externos es `tablero-externo/1` (`docs/tablero/contrato/`, llega con el #226 y el #230).

## Sigue

1. Publicar los tres PR y comprobarlos en el sitio.
2. Abrir el PR de `tablero-subpestanas`.
3. Guardar cada día la lluvia medida, para saber cuánto acierta el pronóstico.
4. Probar en otros navegadores y actualizar los diagramas.

## Esperamos de Mirloct

- Pasar el #231 a subpestaña sobre `tablero-subpestanas`, sin fusionarlo hasta que esa rama esté en `main`.
