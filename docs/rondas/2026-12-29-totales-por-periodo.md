# 2026-12-29 · El Tablero suma desde el 1 de noviembre

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El propietario pidió que cada número del Tablero diga su acumulado desde noviembre de 2026, y poder ver el último mes y la última semana, con la variación en cantidad y en porcentaje y el semáforo de ese periodo | `test_la_primera_vez_abre_con_lo_que_suma…` |
| R1 | Que un directivo lea cuánto va la temporada sin sumar nada, y no se lleve un total falso. Papeles: UX, QRE, epidemiología | `el dengue suma sus semanas…` |
| R2 | Sumar la foto de cada día cuenta varias veces lo que dura: una cama libre, un corte de cuatro días. Los casos y los hechos que empiezan se suman; las existencias se promedian | `test_un_tramo_cerrado_varios_dias_cuenta_solo_el_primero` |
| R3 | 1: sumar todo (falso). 2: quitar lo que no se suma (se pierde). 3: otra pantalla (nadie la abre). Elegida 4: el mismo Tablero con un selector, y lo que no se suma queda como hoy y lo dice | `sin la cuenta de hechos distintos…` |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | `ext_acumulado.py` cuenta hechos por día de inicio; `periodo.js` lleva las cuentas; `cortes-periodo.js`, los cortes propuestos | `todos los cortes de cada periodo se entienden…` |
| R6 | Con los datos del 29 de diciembre la portátil y la sala se pasaban de alto. El selector fue al panel, y la tarjeta dice solo lo que no calza con el periodo elegido | `test_en_cada_periodo_nada_se_encima…` |
| R7 | T485 a T489 | Ver abajo |
| R8 | Falta que el equipo acuerde los cortes por periodo, y sumar lo que otros lectores todavía no guardan por día | Ninguna |

## Compensaciones

- **T485.** El Tablero abre con el total y no con lo de hoy. Lo de hoy queda a un toque, y en la ventana de cada número.
- **T486.** El total incluye semanas que todavía pueden subir; la variación y el color, no. Por eso la tarjeta dice «al 12 dic»: con todo adentro, el cambio saldría más bajo de lo que es.
- **T487.** Los avisos, los ríos, la lluvia, las medicinas y lo del COEN no cambian con el periodo. Sumar avisos vigentes cada día no dice nada, y de los otros no hay historia.
- **T488.** Los cortes de luz empiezan el 28 de noviembre y las vías cerradas el 20 de diciembre: antes no se guardaban. Se dice «desde», y no se compara.
- **T489.** Un tramo que cerró un huaico está en «vías que se cerraron» y en «tramos dañados por huaico». Quitarlo de uno falsearía el otro; su explicación dice que no se suman entre sí.

## Decision red team

1. Un corte que dura una semana suma siete. Fixed: cuenta el día en que empezó (`test_un_corte_repetido_cuenta_una_vez…`).
2. Una tabla no llega y el total baja de golpe. Fixed: queda la cuenta anterior y se avisa (`test_si_una_tabla_no_llega…`); una cortada no se lee (`test_una_tabla_cortada…`).
3. Un aviso oficial cambia de color con el periodo. Fixed: su color no pasa por estos cortes, y lo que no se suma queda como hoy (`sin la cuenta de hechos distintos…`).
4. Se pierde lo que se veía antes. Fixed: «Hoy» es la vista de siempre, y las pruebas anteriores corren sobre ella (`«Hoy» deja cada número como estaba…`).
5. La historia empieza tarde y el total parece de toda la temporada. Fixed: dice desde cuándo y no compara (`con historia más corta que el periodo…`).

## Mutaciones

Se rompió el código a propósito y cayó al menos una prueba cada vez: quitar del total las semanas que pueden subir, callar que la historia es parcial, no restar lo de antes en la variación,
sumar los abiertos de cada día en vez de los hechos, y usar siempre los cortes de hoy.
