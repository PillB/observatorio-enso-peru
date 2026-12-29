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
| R7 | T485 a T492 | Ver abajo |
| R8 | Falta que el equipo acuerde los cortes por periodo, y sumar lo que otros lectores todavía no guardan por día | Ninguna |

## Compensaciones

- **T485.** El Tablero abre con el total y no con lo de hoy. Lo de hoy queda a un toque, y en la ventana de cada número.
- **T486.** El total incluye semanas que todavía pueden subir; la variación y el color, no. Por eso la tarjeta dice «al 12 dic»: con todo adentro, el cambio saldría más bajo de lo que es.
- **T487.** Los avisos, los ríos, la lluvia, las medicinas y lo del COEN no cambian con el periodo. Sumar avisos vigentes cada día no dice nada, y de los otros no hay historia.
- **T488.** Los cortes de luz empiezan el 28 de noviembre y las vías cerradas el 20 de diciembre: antes no se guardaban. Se dice «desde», y no se compara.
- **T489.** Un tramo que cerró un huaico está en «vías que se cerraron» y en «tramos dañados por huaico». Quitarlo de uno falsearía el otro; su explicación dice que no se suman entre sí.
- **T490.** Una falla del sistema nacional deja un registro por empresa y zona: el 26 de diciembre, 65 entre las 00:04 y las 00:06. Cuentan en el total, porque así los da la fuente, y el cambio
  se mide sin ellos: −4 % y no +36 %. Se tratan juntos 20 registros o más que empiezan en 10 minutos y no son programados. Son dos números nuestros, con un mes de historia.
- **T491.** Los alimentos van sin color en «Último mes» y «Desde el 1 nov», porque no hay corte acordado. Con el de hoy, «+7 %» salía en rojo.
- **T492.** Dos códigos de la SUNASS (079644 y 079645) parecen el mismo corte. Siguen contando los dos, y la ventana lo dice: la fuente no lo ha confirmado.

## Decision red team

1. Un corte que dura una semana suma siete. Fixed: cuenta el día en que empezó (`test_un_corte_repetido_cuenta_una_vez…`).
2. Una tabla no llega y el total baja de golpe. Fixed: queda la cuenta anterior y se avisa (`test_si_una_tabla_no_llega…`); una cortada no se lee (`test_una_tabla_cortada…`).
3. Un aviso oficial cambia de color con el periodo. Fixed: su color no pasa por estos cortes, y lo que no se suma queda como hoy (`sin la cuenta de hechos distintos…`).
4. Se pierde lo que se veía antes. Fixed: «Hoy» es la vista de siempre, y las pruebas anteriores corren sobre ella (`«Hoy» deja cada número como estaba…`).
5. La historia empieza tarde y el total parece de toda la temporada. Fixed: dice desde cuándo y no compara (`con historia más corta que el periodo…`).
6. Una tabla deja de actualizarse y sus días que faltan parecen ceros: con la de agua detenida el 25, la semana bajaba 52 % en vez de 19 %. Lo halló pillb2. Fixed: la cuenta termina en el último
   día completo que la tabla llegó a ver, y la tarjeta dice hasta cuándo (`test_los_dias_que_una_tabla_no_llego_a_ver_no_son_ceros`).
7. La sala decía «Diarrea: en el año» al lado de un total desde noviembre. Fixed: la nota sale de los números (`en la sala, un periodo dice qué sigue siendo del año…`).

## Mutaciones

Se rompió el código a propósito y cayó al menos una prueba cada vez: quitar del total las semanas que pueden subir, callar que la historia es parcial, no restar lo de antes en la variación,
sumar los abiertos de cada día en vez de los hechos, usar siempre los cortes de hoy, llenar con ceros hasta ayer, juntar también los programados,
no quitar la falla del cambio y callar el atraso de una tabla.
