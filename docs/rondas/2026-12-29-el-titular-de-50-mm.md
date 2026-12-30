# 2026-12-29 · El titular de más de 50 mm

Hallazgo de la auditoría de indicadores en el PR 234 (pillb2), aceptado por el otro equipo.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Falla anterior que toca: un número del modelo dicho sin decir cuánto acierta. El detalle ya lo decía y el titular no | `test_lo_que_dice_la_pantalla_es_lo_que_dio_el_estudio` |
| R1 | Meta: que quien solo lee el titular sepa que ese porcentaje suele ser alto. Roles: DOM y UXA | Las de R5 |
| R2 | Cuando el modelo dijo 40 % o más de pasar de 50 mm, dijo 51 % en promedio y pasó 23 de cada 100 veces | `docs/tablero/prueba-lluvia.json` |
| R3 | Rutas: corregir el número (ninguna corrección ganó en los tres plazos), callarlo (escondería un aviso) o decirlo al lado. **Elegida:** decirlo | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `modelo2.js`: el titular y la banda terminan en «; el modelo suele dar de más» | `desde 40 % de pasar de 50 mm se dice que el modelo suele dar de más` |
| R6 | El borde: con 40 % se dice y con 39 % no. El de 20 mm ya va corregido y no lo lleva | La de R5 |
| R7 | Si el estudio se rehace y cambia el corte o las cifras, falla la prueba | `test_el_aviso_de_que_el_modelo_da_de_mas_empieza_donde_se_midio` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

1. Puede hacer que alguien le reste importancia a una lluvia fuerte. Accepted risk: el número no baja, sigue primero y dice lo que se midió.
2. Entre 5 % y 39 % no se dice nada y también podría dar de más. Fixed: el comentario dice que ahí no está medido.

Ninguna cifra ni color cambia: no hay trade-off nuevo.
