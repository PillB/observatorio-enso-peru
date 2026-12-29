# Menos palabras, los mismos datos (2026-12-29)

Las dos pantallas decían de más, y al recortarlas se habían ido datos que hacían falta. Esta ronda quita lo primero y recupera lo segundo.

## Decisiones

| N.º | Decisión | Alternativas | Lo que se paga |
|---|---|---|---|
| T354 | Un semáforo es su color y su forma, sin palabra: relleno, lo pone una institución; en contorno, el equipo. La palabra queda para el lector de pantalla, y el cálculo, al tocarlo | Palabra corta; solo color | Quien no conoce las formas depende de la leyenda de arriba. Solo color fallaba en grises y con daltonismo |
| T355 | «Proy.» en vez de «Pronóstico», y nada en lo que ya pasó | «Ya ocurre» y «Pronóstico» en todos | La abreviatura se explica al pasar por encima |
| T356 | Cada dato que estaba antes tiene su sitio: crecimiento y acumulado, muertes, damnificados y afectados, alimentos, zonas y lo segundo de cada bloque interno. `tablero-catalogo.json` los lista y `tablero-no-se-pierde.test.mjs` falla si falta uno | Dejarlo a la revisión | Quitar algo a propósito obliga a cambiar también la lista |
| T357 | La maqueta se mide: `test_tablero_maqueta.py` compara las cajas (columnas, encimes, renglones que empiezan con un signo) con cifras de una a seis dígitos | Mirar capturas | Tarda unos 40 s más |
| T358 | Botones y etiquetas ocupan la mitad. La «i» se ve de 12 px y se toca en 24; las capas del mapa miden 18 px con 6 de separación, que es lo que WCAG 2.2 admite. En el teléfono siguen de 44 | Letra también a la mitad, que daba 6 px | En pantalla de escritorio hay que apuntar algo mejor |
| T359 | Por zona se muestra el valor más alto y quién lo tiene | Promedio | Un promedio escondía el departamento peor |
| T360 | Las enfermedades van de a dos por renglón; lo que suman desde noviembre, debajo de su cifra. Una prueba mide esa forma | Un renglón entero por enfermedad: se probó y se descartó porque rompía la forma de los demás temas | «13–19 dic» en vez de «del 13 al 19 dic»; entero, en su ventana |
| T361 | `tools/tablero_mutantes.py` quita una pieza a la vez y exige que alguna prueba falle; antes comprueba que sin quitar nada pasan | Confiar en la cobertura | Unos 4 minutos, a mano y no en cada cambio |
| T362 | Si el reporte de fallecidos se atrasa, su cifra sigue con su fecha | Esconderla, como antes | Puede quedar corta; por eso dice «al menos» |

## Causa raíz

* **Datos que se perdían al rediseñar.** Las pruebas miraban que la pantalla cupiera y cumpliera reglas, y ninguna tenía la lista de lo que debía estar. Ahora la hay.
* **Pruebas que pasaban sin mirar.** Dos de dieciséis piezas se podían quitar sin que nada fallara: la medida del acumulado aceptaba que no hubiera acumulado, y nadie medía la «i».
* **Una fuente que cambia de forma.** Quince formas raras sobre seis números hallaron tres fallas: un reporte de muertes sin fecha botaba la pantalla entera; los fallecidos por
  huaicos salían en Inundación si faltaban los de lluvias; y un atraso los borraba. Quedan en `tablero-fuentes-raras.test.mjs`.

## Qué puede fallar

* **Una letra más ancha que la nuestra.** Se probó con las dos, a 1366 × 768, 1366 × 625 y 1920 × 1080, y en la sala.
* **Un día sin datos.** «Sin dato» se escribe con palabras: ahí no hay forma que mostrar.
* **Una ventana de menos de 680 px de alto.** Lo segundo de cada bloque interno pasa a su ventana de detalle.
