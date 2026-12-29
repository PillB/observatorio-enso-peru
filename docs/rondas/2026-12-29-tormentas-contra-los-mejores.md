# 2026-12-29 · El tablero contra el nivel de los mejores, y las tormentas contra sus rivales

Pedido del dueño: qué nivel de técnica, comprobación, dibujos e informe se le pediría al mejor equipo, y si se alcanzó. La respuesta está en
[docs/tablero/nivel.md](../tablero/nivel.md); los números, en [docs/tormentas.md](../tormentas.md#lo-que-salió).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Las dos cosas que faltaban en `docs/tormentas.md`: una comparación con métodos publicados y una con pluviómetros. `tormentas_ajuste.py` y `tormentas_ejemplo.py` ya no arrancaban: llamaban a una función que se mudó | Sin prueba: revisión de lo que existe |
| R1 | Vale el método que gane por 2 puntos o más hacia adelante, sin perder en la costa. La regla se subió a la rama antes del primer resultado | `test_la_vara_es_la_escrita` |
| R2 | Artículos y guías oficiales abiertos y enlazados en `nivel.md`. No se atribuye nada a ninguna persona | Sin prueba: lectura |
| R3 | Cuatro rutas para comprobar en tierra: esperar los datos por hora del SENAMHI, usar los diarios del SENAMHI, usar los del IDEAM cada 10 minutos, o no hacer nada. Se hicieron las dos del medio | `test_tormentas_rivales` |
| R4 | Ocho objeciones abajo | Las que nombra cada una |
| R5 | `tools/tormentas_rivales.py`, el dibujo de confiabilidad, la frase de los pluviómetros y el salto de la página | `tormentas-pagina.test.mjs`, `test_nada_salta_cuando_llega_el_calculo` |
| R6 | De 22 cambios puestos a propósito en la herramienta, las pruebas notaron 20. Uno que se escapó tiene ahora su prueba; el otro no cambia ningún resultado con los datos usados. Con el estilo anterior, la prueba del salto falla con 0,874 y 0,693 | `test_nada_salta_cuando_llega_el_calculo` |
| R7 | El reloj del IDEAM cambió a mitad de 2026 sin que nadie lo dijera. Si la página de consulta devuelve justo el tope de filas, la herramienta se detiene: podría faltar algo | `test_el_reloj_del_ideam_cambio_en_2026`, `test_una_respuesta_cortada_en_el_tope_no_pasa_por_completa` |
| R8 | Sin verificar: la velocidad en celulares de la gente, un lector de pantalla y los pluviómetros por hora del Perú. Not reviewed by DOM, DSV, UXA, QRE. Lo hizo un solo autor | Sin prueba: informe |

## Decision red team

Decisión: dejar los árboles o cambiarlos según una regla escrita antes.

1. Los árboles publicados ya habían visto los días de la prueba. Fixed: compiten árboles ajustados solo hasta octubre, `antes_del_corte`.
2. pySTEPS podía perder solo por no estar ajustado al Perú. Fixed: se calcula también lo mejor que podría dar si se corrigieran sus porcentajes conociendo el resultado (`rivalSiSeCorrigiera`).
3. La red podía perder por falta de entrenamiento. Trade-off T400: una sola red de tamaño mediano, 1 500 pasos en un procesador común.
4. Un pluviómetro mide un punto y el pronóstico habla de 10 km a la redonda. Trade-off T401: no se corrigen los porcentajes con eso; se dice la diferencia.
5. La hora de los pluviómetros de Colombia estaba mal leída. Fixed: cada época con su reloj, y se dejan fuera los 19 días del cambio. Se corrigió **después** de una primera mirada, porque la lluvia de tierra y la del satélite no coincidían en ninguna hora.
6. Los pluviómetros del SENAMHI dan un número por día: una marca a otra hora cuenta como acierto. Trade-off T402.
7. La comprobación con el SENAMHI no estaba en la regla. Does not apply: no decide qué método se usa. Se dice que se sumó después.
8. La mezcla podía ganar solo porque los árboles se ajustaron con la quinta parte de las celdas. Fixed: con la mitad de las celdas la ventaja baja de 2,9 a 2,7 puntos y sigue en 3,3 en el examen.

## Resultado

La mezcla de la red con los árboles pasa la regla. pySTEPS y la red sola no.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T400 | 2026-12-29 | Comparar con una red mediana, entrenada una vez y sin tarjeta gráfica | No se sabe cuánto cambia la ventaja con otra red entrenada desde cero, ni si una más grande ganaría más | Es lo que se puede entrenar con 65 días de datos aquí, y dice si la red gana con lo mismo que tienen los árboles | Con un año de datos o una tarjeta gráfica |
| T401 | 2026-12-29 | Seguir diciendo el porcentaje de lluvia fuerte a menos de 10 km según el satélite | Quien lo lea como «lloverá fuerte en mi casa» esperará de más | Los pluviómetros que miden por hora y se pueden usar están en Colombia; la página dice que es a menos de 10 km y según el satélite | Cuando haya pluviómetros del Perú por hora |
| T402 | 2026-12-29 | Publicar la cuenta con los pluviómetros diarios del SENAMHI, de dos semanas | Sale más favorable que una cuenta por hora, y una temporada no es el año | Es la única medida en tierra del Perú que hay hoy, y la página dice las dos cosas | Con tres meses de pluviómetros, o con datos por hora |
| T403 | 2026-12-29 | La mezcla que pasó la regla no entra en esta PR | La página sigue unos días con un pronóstico 2,9 puntos peor de lo que se sabe hacer | Falta entrenarla con todos los días y con otra semilla, llevarla a la máquina que calcula y probarla con huecos en la imagen | En la PR siguiente |
