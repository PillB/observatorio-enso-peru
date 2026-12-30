# 2026-12-29 · «Guarda 8 días» no era un límite

El programa que guarda las imágenes de radar anota cada día cuántos días hacia atrás tiene el SENAMHI. De Lima dijo 7 un día y 8 al siguiente, y se
leía como un límite: que las imágenes que faltaban se perdían en una semana.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Si el SENAMHI borrara a los 7 días, al día siguiente seguirían siendo 7. Había que esperar un día para saberlo | Sin prueba: razonamiento |
| R1 | Medido el 30 de diciembre (hora universal): Lima pasó de 7 a 8 días, y Piura e Ica de 58 a 59. Las más viejas son las mismas que el día anterior, del 22 de diciembre y del 1 de noviembre | Sin prueba: medición |
| R2 y R3 | Decir el número y al lado «no es un límite» deja la cuenta a quien lee. Decir la fecha de la más vieja la da hecha: si no se mueve, no borró nada | Abajo |
| R4 | Un radar apagado el primer día de mirar hace creer que hay menos; al encontrar más atrás, la fecha retrocede y no se toma por borrado. La primera versión decía «no se vio que borre», y con una fecha que avanza y después retrocede eso afirmaba de más (lo vio la revisión automática): ahora dice «es lo más viejo que se vio», que es cierto en cualquier orden | `test_guardar_un_dia_mas_cada_dia_es_no_borrar_y_no_un_limite` |
| R5 y R6 | `radar_plan.dias_de_mirar`. Lo que se recupera no cambia: ya usaba la medida de cada día | `test_mira_una_vez_al_dia_sin_bajar_nada_y_aprende_si_cambia` |
| R7 | Los cinco casos tienen la frase escrita a mano, con las medidas de verdad de Lima y de Piura. Con la frase de antes fallan los cinco | Las dos de arriba |
| R8 | [servidor-peru](../servidor-peru.md) decía «30 días o más en Piura e Ica, y menos de 90 en Piura». Corregido. Queda sin saber cuánto guarda: el programa lo mira cada día y lo dirá cuando la fecha avance | Sin prueba: texto |

Ninguna compensación nueva. No hay prisa por recuperar lo que falta, pero tampoco una promesa del SENAMHI: se sigue recuperando igual.
