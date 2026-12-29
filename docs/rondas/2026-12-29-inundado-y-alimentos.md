# 2026-12-29 · Tierra inundada y ayuda en alimentos

Pedido del propietario para el Tablero: altura del agua, casas caídas, zonas sin alimentos y qué plan de crisis toca. Se daba por hecho que las tres primeras no
tenían fuente diaria. Las casas sí la tienen (PR 414). La altura y las zonas sin comida no la tienen, y hay algo cercano que sí se puede leer. Los planes esperan el documento.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas anteriores que toca: un hueco leído como calma, una cifra parcial publicada como total y un dato viejo con hora de hoy | `test_una_imagen_danada_no_da_un_numero_a_medias` |
| R1 | Meta: decir cuánta tierra ve inundada el radar y a dónde va la comida, sin decir más de lo que miden. Roles: DOM, DSV, QRE y UXA | `test_dice_que_es_un_minimo_y_que_no_ve`, `test_no_se_dice_que_falte_comida_ni_que_sobre` |
| R2 | 13 pasadas sin inundación y 7 de este evento, por distrito; el país comparado por departamento; notas de gob.pe leídas a mano desde el 25 de noviembre | `test_cada_distrito_da_lo_mismo_que_contado_aparte`, `test_en_notas_que_no_se_usaron_para_ajustarla_ve_21_de_23` |
| R3 | Rutas, abajo | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `ext_inundado.py` y `ext_alimentos.py`; en la pantalla, con los ríos y con los alimentos, y una medida de cada una para elegir | `tablero-inundado.test.mjs` |
| R6 | 21 mutaciones escritas a mano. Cinco pasaron la primera vez: una era un defecto del lector (objeción 3) y las otras, pruebas que faltaban. Con todas falla ahora una prueba | `test_una_pasada_que_no_llego_entera_espera` |
| R7 | Los dos lectores entran al simulador de deriva, con la hora en que se archivaron sus respuestas | `test_deriva_tablero.py` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Altura calculada con la mancha y el relieve | En la llanura de Piura el error del relieve es del tamaño de la altura. No se probó: es un juicio |
| Altura leída de la prensa | 0 de 145 notas del día traían una altura con un patrón que se pudiera leer |
| Todo el país con el mismo satélite | Fuera de Piura lo que marca con lluvias no se distingue de un mes seco |
| Contar menciones de aislamiento o de comida en los reportes del COEN | 7 de 90 nombran alimentos: no alcanza para una cuenta |
| Leerlo una vez al día, aparte | La medición toma 8 segundos cada 6 días: cabe en la corrida de cada hora, y llega antes |
| **Hectáreas en Piura, y lugares a donde va la ayuda** | Elegida |

1. Se leería como toda la tierra inundada. Fixed: dice «como mínimo» y que no ve dentro de las ciudades. Trade-off T450.
2. El desierto y las salinas se ven como agua. Fixed: solo la pasada de la madrugada, y un piso por distrito medido en meses secos.
3. Con una escena sin publicar, el total bajaría como si el agua se hubiera ido: sin la del sur se perdían 11 mil hectáreas de Sechura y la primera versión lo
   aceptaba. Fixed: la pasada tiene que cubrir todos los distritos menos los de Huancabamba.
4. Una imagen cortada o un error del servidor daría menos agua. Fixed: se rechaza entera y sigue la pasada anterior, con su hora.
5. Al faltar, dejaría a una sede «sin dato» de ríos. Fixed: llega como `impacto` (`si el satélite no trae nada, los ríos no quedan sin dato ni una sede sin su aviso`).
6. Entraría en la fila de las víctimas y taparía a los fallecidos. Fixed: se muestra con los ríos.
7. «Alimentos para los afectados» se leería como «ahí falta comida», o su ausencia como que no falta. Fixed: el detalle de cada tema abre diciendo que es una señal parcial y qué le falta (`el detalle dice que las dos son señales parciales, una vez cada una, y lo demás no`). Trade-off T451.
8. Un anuncio no es una entrega. Fixed: el nombre dice «entregados o anunciados» y cada lugar lleva el título y el enlace de su nota. Trade-off T452.
9. La regla de las notas se ajustó con las mismas notas con que se midió (lo señaló la revisión del PR). Era grave: en notas nunca vistas encontró 20 de 44, y 7 de más. Fixed:
   se reescribió con esas notas y se midió con otras 174, etiquetadas antes de pasarla; vio 21 de 23 y eligió 5 de más. La puntuación es de esa muestra, no una promesa.
10. El mapa de «Personalizar» no pone un pin por lugar para estas dos medidas. Gap: los lugares están en «Detalle» y en «Indicadores».
11. Una nota sobre dos departamentos perdía el que no nombraba un distrito. Fixed: `test_cada_departamento_del_titulo_queda_aunque_solo_uno_diga_su_distrito`.
12. El lugar puede ser el de quien dona o el del almacén. Gap: visto dos veces en las notas de ajuste, sin medir.

| N.º | Decisión | Lo que se paga |
|---|---|---|
| T450 | Un mínimo que no ve ciudades | La ciudad de Piura, que se inundó, no suma nada |
| T451 | Mostrar a dónde va la ayuda, y no dónde falta | La pregunta original sigue sin respuesta directa |
| T452 | Un anuncio cuenta como lugar | Puede nombrar un distrito a donde la comida todavía no llegó |

## Lo que se halló y no se tocó

El simulador de deriva prueba las lagunas con una hora anterior a la de sus respuestas, así que las rechaza como futuras y ningún cambio se prueba de verdad. Con
la hora correcta aparecen dos cambios callados: si el INAIGEM renombra el umbral crítico, o manda los datos de una laguna vacíos, el texto pierde esa parte sin aviso. El color no cambia. Es de otro cambio.

No lo revisó una sesión separada: queda «not reviewed by DOM, DSV, QRE, UXA».
