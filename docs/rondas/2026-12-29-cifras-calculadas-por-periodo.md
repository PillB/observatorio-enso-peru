# Cifras que ya vienen calculadas por periodo (29 de diciembre de 2026)

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El propietario pidió que cada número del Tablero diga su acumulado desde noviembre. Al caudal máximo, a la lluvia y a la ayuda en alimentos no les sirve sumar días | `la cifra que ya viene calculada de un periodo sale tal cual…` |
| R1 | Que quien mira la semana lea el mayor caudal o los lugares distintos de esa semana, y sepa si una cifra no está confirmada. Papeles: hidrología, QRE | `en la tarjeta, la cifra ya calculada dice que es un mínimo y su nota…` |
| R2 | El mayor de un mes no sale de sumar sus días, y un lugar que recibió ayuda dos veces es uno. Solo el lector de la fuente puede contarlo | `la cifra que ya viene calculada…` |
| R3 | 1: mandar todos los hechos al navegador (pesa y repite la regla). 2: guardar el mayor de cada día (sirve al caudal y no a los lugares). Elegida 3: el lector manda la cifra de cada periodo en `periodos` | `test_el_contrato_acepta_la_cifra_ya_calculada…` |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | `periodos` en el contrato; `periodo.js` la lee; la tarjeta e «Indicadores» la escriben con su nota | Las tres de arriba |
| R6 | Se corrigieron tres cosas que halló pillb2 en el PR #437: la falla que se partía en dos, «+1 puntos» y «t alimentos» | `test_un_corte_suelto_justo_antes_no_parte_la_falla`, `un cambio de uno dice «punto»…` |
| R7 | T520 y T521 | Ver abajo |
| R8 | Faltan los lectores que la llenan, y que las estaciones de caudal tengan su medida | Ninguna |

## Compensaciones

- **T520.** Una cifra ya calculada no lleva variación: la fuente no da la del periodo de antes. Se prefiere no decir nada a comparar con otra cosa.
- **T521.** Un corte suelto que empieza hasta diez minutos antes de una falla entra con ella. No se puede distinguir, y es uno entre veinte o más.

## Decision red team

1. Falta la cifra de un periodo y se muestra la de otro. Fixed: ese periodo queda con la última lectura (`la cifra que ya viene calculada…`).
2. Una lectura sin confirmar se toma por cierta. Fixed: `nota` va junto al valor, en la tarjeta y en «Indicadores» (`en la tarjeta, la cifra ya calculada…`).
3. La historia empieza después que el periodo. Fixed: la tarjeta dice desde qué día (`la cifra que ya viene calculada…`).
4. Un corte justo antes parte la falla, y una parte queda bajo 20. Fixed: vale cualquier ventana de diez minutos (`test_un_corte_suelto_justo_antes_no_parte_la_falla`).
5. El nombre dice «en 30 días» al lado de la cifra de una semana. Fixed: en un periodo se quita (`en la tarjeta, la cifra ya calculada…`).

## Mutaciones

Se rompió el código a propósito y cayó al menos una prueba cada vez: comparar una cifra ya calculada, escribir siempre «puntos», callar que un periodo está incompleto
y poner toda la falla en el día del primer registro.
