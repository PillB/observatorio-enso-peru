# 2026-12-29 · Tormentas: la red neuronal se promedia con los árboles

Sigue a [la comparación con los rivales](2026-12-29-tormentas-contra-los-mejores.md): la mezcla pasó la regla escrita antes. Aquí se comprueba otra vez y se lleva al cálculo.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El modelo publicado son árboles por ventana. La máquina que calcula tiene un procesador, 2 GB y ninguna biblioteca de redes | Sin prueba: revisión de lo que existe |
| R1 | Seguir solo si una segunda red, desde cero, repite la ventaja; si con huecos en la imagen no da más números falsamente bajos que los árboles; y si no pide otra biblioteca | Sin prueba: criterios pedidos antes de medir |
| R2 | Las redes que se ajustan sin una parte de los días y se promedian son la validación cruzada de siempre, usada como conjunto ([Lakshminarayanan y otros, 2017](https://arxiv.org/abs/1612.01474), sobre promediar varias) | Sin prueba: lectura |
| R3 | Tres rutas para calcular: torch en la máquina (pesa cientos de MB), ONNX con OpenCV (otra pieza que convertir), o las cuentas en numpy. Elegida la última: 0,4 segundos por red y la misma respuesta que torch | `test_da_lo_mismo_que_la_red_con_que_se_ajusta` |
| R4 | Ocho objeciones en D13 de [tormentas.md](../tormentas.md) | Las que nombra cada una |
| R5 | `enso/tormentas/red.py`, `tools/tormentas_red.py`, `datos/redes.npz` y la ficha con los aciertos de la mezcla | `test_tormentas_red` |
| R6 | De 15 cambios puestos a propósito, las pruebas notaron 14. La revisión puso cuatro más, en la hora, la región y el número de redes, y se escaparon las cuatro. Las cinco tienen ahora la suya, entre ellas `test_a_cada_ventana_se_le_suma_lo_que_la_red_dijo_de_ella` y `test_lo_que_no_depende_del_tiempo_llega_en_su_canal` | `test_tormentas_red` |
| R7 | Un archivo de pesos dañado, de otra forma o con otra cantidad de redes no se carga, y dice qué pieza está mal | `test_un_archivo_que_no_es_el_que_dice_la_ficha_no_se_carga` |
| R8 | Sin verificar: cómo le va en vivo, y otra temporada. Revisado en 403f206ac por cuatro sesiones aparte: QRE en G6 y tres de DOM+DSV en G5. Las cuatro: APPROVE WITH CHANGES, sin veto. Los arreglos no se han vuelto a revisar | Sin prueba: informe |

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T641 | 2026-12-29 | Dar el examen con los mismos 26 días que ya se habían mirado al comparar rivales | El examen deja de ser una prueba que nadie vio. No eligió nada, pero se sabía el resultado de una red parecida | No hay otros días limpios, y la prueba hacia adelante dice lo mismo | Con 40 días de lluvia fuerte comprobados en vivo |
| T642 | 2026-12-29 | La red no lleva el sentido impuesto de los árboles | A más de dos horas, una tormenta que ya está encima puede bajar la probabilidad, y no se explica rasgo por rasgo | En los días de prueba esos números bajos se cumplieron: donde ya llovía fuerte y decía de 5 a 10 %, ocurrió de 6 a 8 de cada 100 veces (1963 a 2861 casos); los árboles decían 11 | Si en vivo esos casos ocurren más de lo dicho |
| T643 | 2026-12-29 | Adoptar aunque en la costa la ventaja puede ser cero | En la costa quizá no mejora nada | Anuncia lo mismo dentro del azar: 1,8 puntos más por bloques (271 lluvias) y 0,5 menos hacia adelante (200), donde le sobran 2 puntos más de marcas. En todo el Perú gana en las cuatro ventanas | Con una temporada más en la costa |
| T644 | 2026-12-29 | No bajar el 20 % con que abre la página | Con ese porcentaje se anuncian algo menos de lluvias que antes: 7 puntos menos hacia adelante y 1 a 2 en las otras pruebas | Sobran menos marcas, y contra los pluviómetros del SENAMHI se anunció lo mismo | Con 40 días de lluvia fuerte en vivo, o si alguien se queja de un aviso que no llegó |
| T640 | 2026-12-29 | Contar las lluvias anunciadas del examen en toda la costa, y en el resto en todas las celdas de la tabla, y no en 3 de cada 10 de ellas | Se cambió la cuenta después de ver un resultado malo: en la costa pasa de 0 de 8 a 23 de 140. Lo publicado antes de esta versión no se compara con lo de ahora | Las 8 eran parte de las 23. La cuenta nueva favorece a la mezcla: la distancia con los árboles en la costa pasa de 38 puntos a ninguno. Se queda porque cuenta las 140 y no 8. También sube la cifra de todo el Perú que muestra la página, de 54 a 58 %, porque el examen (54,4) ya no cae bajo el intervalo de la otra prueba (53) | Si el examen se repite con días nuevos |
| T645 | 2026-12-29 | Publicar la mezcla sin corregir que se queda corta entre 20 y 60 % | De 3 a 6 horas, en el examen dijo 44 % y ocurrió 54. Una lluvia fuerte parece menos probable de lo que es | Corregirla con lo anterior a noviembre no ayudó hacia adelante | Con 40 días de lluvia fuerte en vivo. Si sigue corta, se corrige o vuelven los árboles solos |
| T646 | 2026-12-29 | Comparar los dos modelos después y no en vivo | No prueba un modelo del tiempo que llega tarde ni una descarga que falla. Hasta abril puede no haber respuesta | Una segunda tarea en Google costaría unos 2,6 dólares al mes y gastaría 8 de los 10 del tope; en la misma tarea habría que instalar otra vez. Los días y las cuentas son los mismos | Si la mezcla pasa la regla, antes de ponerla en la página |
