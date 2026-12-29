# 2026-12-28 · Lo que pasa de cuatro días: qué hay más nuevo

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Pedido del dueño: buscar algo más nuevo para todo dato de más de cuatro días y dejar un inventario. Se leyeron las 35 fuentes del tablero: cinco pasaban | El inventario, en [frescura](../tablero/frescura.md) |
| R1 | Separar lo atrasado de lo que sale cada semana o cada mes, y no cambiar una cifra oficial por otra más nueva que mide otra cosa. Papeles: DAT, QRE | Las de `test_tablero_externo_precios.py` |
| R2 | El alza del INEI es de noviembre. El MIDAGRI sube cada día hábil los precios por producto: 516 boletines desde diciembre de 2024. Del mar hay un dato diario, pero sus servidores no permiten leerlo con un programa | `test_los_precios_del_28_de_diciembre_en_soles_por_kilo` |
| R3 | 1: reemplazar al INEI (son seis productos en Lima, no el consumo de 26 ciudades). 2: leer las frases del boletín de abastecimiento (cambian de productos cada día). Elegida 3: sumar una fuente con el cuadro del mercado y la portada del boletín de aves | `test_un_boletin_que_no_cuadra_se_dice_y_no_da_precios` |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | El precio va por kilo, con la equivalencia de su fila; el cambio, contra cuatro semanas antes; la serie, por semana y con el año pasado. De cinco enfermedades sale aparte lo que va de la semana que todavía recibe casos | `test_el_cambio_es_contra_cuatro_semanas_antes`, `test_la_serie_da_el_promedio_de_cada_semana_y_el_del_anio_pasado`, `test_lo_que_va_de_la_semana_siguiente_dice_que_puede_subir` |
| R6 | El lector leyó en vivo los boletines del 28 de diciembre. Con el mismo cuadro se leyeron 154 días de 155 de los cinco productos del mercado y 152 de 153 del pollo. La pantalla decía «4,3 S/»: ahora, «S/ 4,25» | `un precio va en soles con sus dos céntimos, también en su cambio` |
| R7 | Ninguna compensación nueva | Ninguna |
| R8 | Publicar y ver la fuente en una lectura del robot | `test_se_prueban_todas_las_fuentes_que_se_piden` |

## Decision red team

1. Una fila se corre de columna y un precio sale mil veces mayor. Fixed: fuera de 0,10 a 60 soles por kilo no se publica
   (`test_un_boletin_que_no_cuadra_se_dice_y_no_da_precios`).
2. El cuadro llega cortado y desaparecen productos sin que nadie lo note. Fixed: si falta una fila no se toma ninguna, se avisa y sigue el
   boletín anterior hasta que venza.
3. Un producto no tiene precio hoy y se toma el de ayer. Fixed: `test_un_producto_sin_precio_hoy_no_toma_el_de_ayer`.
4. Alguien lee estos precios como los de Piura. Mitigated: cada fila dice «en Lima» y la fuente, «no en las zonas afectadas».
5. El limón cambia de envase y el precio por kilo salta. Mitigated: se divide entre la equivalencia de la fila, pero solo se lee el limón en
   bolsa.
6. En el año pasado hay una lectura por semana y este año hasta cinco. Accepted: un día raro del año pasado pesa más. Está dicho en
   [externo](../tablero/externo.md).
7. Lo que va de una semana se lee como una baja. Mitigated: el nombre dice «puede subir», la fila no trae cambio ni departamentos, y la cifra
   principal sigue siendo la semana cerrada.
