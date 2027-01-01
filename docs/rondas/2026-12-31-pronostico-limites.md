# Pronóstico de la semana próxima: cuándo no darlo y con qué rango

Sigue a `2026-12-31-flechas-pronostico-segunda-vuelta.md`. La propuesta: no dar un número cuyo error habitual pasa de un tercio del valor, y dejar el
dengue a su proyección de cuatro semanas (PR #540 y #542).

| Ronda | Qué se hizo | Prueba |
|---|---|---|
| R0 | Reproducir la queja: con 400 series al azar, las 400 recibían un número, y en 390 el error pasaba de un tercio del valor | «una serie al azar no recibe un número» en `tablero-tendencia-indicador.test.mjs` |
| R1 | Aceptación: una serie que no se puede estimar dice «aún no es confiable», y una que sí, su número con un rango | «el rango va a los dos lados» |
| R2 | Repetir el procedimiento entero en 581 fechas pasadas de 13 series reales y mirar qué pasó | «ganar por menos de 10 % no alcanza» |
| R3 | Rojo antes: en los precios, elegir por cualquier diferencia se equivocaba 6 % más que repetir el último. Ahora un método tiene que ganar por 10 % | «ganar por menos de 10 % no alcanza» |
| R4 | El borde del tercio, con el mismo error y distinto valor | «el tope del error, en su borde» |
| R5 | La ventana no dice que un método «fue el que menos se equivocó» cuando se quedó el último valor por falta de ventaja | «ganar por menos de 10 % no alcanza» |
| R6 | En Chromium, a 1366 y a 390 px | `test_personalizar_no_pierde_flecha_y_pronostico_en_uci` |
| R6 | El rango cabe junto al número en los cuatro niveles de texto, sin cortarse; la prueba exigía el número solo y ahora exige también el rango | `test_la_flecha_el_pronostico_y_su_aviso_salen_en_los_cuatro_niveles` |
| R7 | El rango no baja de cero ni pasa de 100 %, y escribe la unidad una vez | «el rango va a los dos lados» |
| R7 | El rango se mide en fechas que no se usaron para elegirlo, y la ventana dice el resultado y no un 80 redondo | «el rango va a los dos lados» |
| R8 | Lo que se acepta está abajo | Sin prueba: es el informe |

## Lo que se midió

- **Un tercio es una red, no un filtro fino.** En las 581 fechas reales quita 2. Con un quinto quitaba entre 17 y 21, y rara vez eran las que fallaban.
- **La ventaja de 10 %** baja el error contra repetir el último valor de 0,854 a 0,839 en total, y de 1,059 a 1,024 en los precios, donde repetir el
  último sigue siendo un poco mejor.
- **El rango es ±2,5 veces el error promedio, y cubre unas 3 de cada 4 semanas.** La primera versión decía «8 de cada 10», medido en las mismas fechas con que se
  eligió el ancho. Codex lo objetó en #621 y tenía razón. Ahora el ancho sale de las 287 fechas anteriores al 11 de junio de 2026: para cubrir 80 de cada
  100 hacían falta 2,19 veces, y se subió a 2,5. En las 248 fechas que empiezan cuatro semanas después, que no se usaron para elegirlo:

| Serie | Fechas | Dentro, de cada 100 |
|---|---|---|
| Todas | 248 | 78 |
| Cortes de agua | 21 | 67 |
| Cortes de agua imprevistos | 23 | 87 |
| Camas ocupadas por dengue | 23 | 61 |
| Camas libres | 23 | 78 |
| Camas de cuidados intensivos libres | 23 | 70 |
| Camas libres para dengue | 7 | 71 |
| Papa, limón y tomate, cada uno | 23 | 87 |
| Cebolla | 23 | 83 |
| Zanahoria | 23 | 70 |
| Pollo | 11 | 91 |
| Alimentos que entran al mercado | 2 | 100 |

## Lo que se acepta

- El 78 es de todas las series juntas; con unas 20 fechas por serie todavía no se puede dar un ancho propio a cada una. La ventana dice de cuánto a cuánto varía.
- Sin subir el ancho a 2,5 habría cubierto 74: el error que un método declara sale de las mismas semanas con que se elige, y es optimista.
- La ventaja de 10 % sí se eligió mirando todas las fechas. Mejora en las dos mitades por separado (antes y después de mayo).
- **El dengue sigue por ahora en el pronóstico semanal.** A cuatro semanas no le gana a suponer que todo sigue igual (error logarítmico 0,441 contra
  0,417, 190 fechas de diciembre a marzo). Sale cuando su proyección esté publicada: si saliera antes, no tendría ninguno.
- No revisado por DOM, DSV ni UXA.
