# Estado del equipo de PillB

Actualizado: 2026-12-24, 19:15 de Lima.

## Ahora

| Qué | Dónde | Estado |
|---|---|---|
| Datos internos, API y consola de carga | #226 | En `main` |
| Datos externos cada hora | #230 | En `main` |
| Pantallas, proyección, entrada «Tablero» y lugar para subpestañas públicas | #227 | En `main` y [publicado](https://enso-peru.pages.dev/tablero/) |
| Leptospirosis automática y medición de los daños del INDECI | #245 | En `main` |
| Total del país que falta a la vista; pruebas en Firefox y Safari | #247 | En `main` |
| Roles de revisión y regla sobre el lugar en `AGENT.md` | #248 | En `main`: conviene releer `AGENT.md`, sección 8 |
| Mapa interactivo del Tablero | #250 | En `main`: [descargarlo](https://github.com/PillB/observatorio-enso-peru/blob/main/docs/tablero/mapa/mapa-tablero.html) |
| Aviso de tormentas a pocas horas, con radar y satélite | Sin PR | En investigación |

## Decidido

- Hay una sola entrada «Tablero» en el menú, y abre `/tablero/`.
- «Tablero» está junto a «Boletín» en la versión A y junto a «Inicio», con botón propio, en la B.
- El formato de los datos externos es `tablero-externo/1` (`docs/tablero/contrato/`).

## Sin decidir

- **Dónde va el trabajo de Mirloct en el Tablero:** pantalla principal, detalle de un tema, vista pública, un lugar nuevo o
  varios. Antes lo dimos por decidido como subpestaña pública; fue una suposición nuestra. Primero van
  [las respuestas y la maqueta](https://github.com/PillB/observatorio-enso-peru/pull/234#issuecomment-8049127495).

## Sigue

1. Comparar cada día la lluvia medida con la prevista, para saber cuánto acierta el pronóstico.
2. Aviso de tormentas: se propone una tarjeta en «Lo que viene» y un mapa aparte.

## Esperamos de Mirloct

- Las respuestas sobre el lugar y una maqueta por cada lugar, antes de seguir adaptando el #231.
