# «Ruta de los alimentos», ronda 3: temporada, tendencia, y un visor que se pone al día solo

Cada cifra se compara con su época: el precio, en soles de hoy, y las toneladas, al tamaño de lo que Lima recibe ahora. Cada tres horas un programa pregunta a seis
fuentes, arma el documento y lo revisa; los lunes, además, revisa si cada pronóstico sigue mereciendo su firma y sella el de la semana. Ya son tres vistas: cuánto
calor aguanta cada cultivo donde se siembra, de dónde llega a Lima, y cuánto del precio del mayorista pasa al puesto.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas propias que se repiten fácil: comparar soles de 2021 con soles de hoy, y dar por falta lo que era crecimiento. Lo usual del precio se lleva con el índice de precios de Lima; lo de las toneladas, con un mismo crecimiento para todos los alimentos | `test_cadenas_inflacion.py`, `test_cadenas_crecimiento.py` |
| R1 | Hecho quiere decir: una ronda entera con las fuentes de verdad, sin una persona, deja un documento que pasa la misma revisión que usa la página; y si una fuente falla, lo demás sigue y el estado dice cuál, desde cuándo y quién la arregla | `test_cadenas_ronda.py` |
| R2 | Todos los fines de año llega cerca de 13 % menos. Comparar Navidad con las semanas vecinas de otros años llamaba escasez a una fiesta: el sesgo era −7 en Navidad y −15 en Año Nuevo | `test_en_navidad_las_toneladas_se_comparan_con_navidades_y_los_precios_con_la_epoca` |
| R3 | La Navidad se compara con navidades y el Año Nuevo con los suyos, solo en las toneladas. En tres fines de año el error medio baja de 14,4 a 13,5 y de 15,9 a 9,4; en las semanas vecinas, de 11,9 a 10,4. En los precios empeora y no se usa. Lo repitió la validación con otro programa | `test_cadenas_origenes.py` |
| R4 | Cinco formas de que el visor se congele o mienta con el tiempo, cerradas: la fuente calla a mitad de semana; calla solo una variedad; corrige lo viejo; cambia de forma; o responde vacío la primera vez | `test_si_la_fuente_calla_un_martes_la_pagina_sigue_y_dice_el_ultimo_dia_que_se_supo`, `test_cadenas_ronda.py` |
| R5 | `ronda.py`, `cadenas_refresca.py`, `firma_viva.py`, `pronostico_sello.py` y el trabajo `cadenas-datos`. El pronóstico del puesto junta tres modelos y falla 6,8 % menos que el simple: es el primero que mira otro eslabón de la cadena y gana | `test_cadenas_refresca.py`, `test_cadenas_pronostico_sello.py` |
| R6 | Un lunes entero ensayado con las fuentes de verdad: revisa las firmas, entrena, sella 45 respuestas y arma la página en menos de 6 minutos, con dos fuentes caídas. Enseñó tres fallas que ninguna prueba tenía: el lunes en la mañana faltan las toneladas del domingo y la página abría sin una sola cifra; un pronóstico viejo hacía rechazar el documento entero, así que una fuente callada en enero habría congelado todo; y una estación de temperatura que falta, también. Mutaciones: 44 de 44, 29 de 29, 10 de 10 y 7 de 7, con un caso nuevo por cada una que vivió en la primera pasada | `test_si_el_clima_y_el_sello_callan_un_mes_los_precios_siguen_y_lo_caducado_no_sale` |
| R7 | Una fuente que pide comprobar que no es un programa no se rodea: queda como falla con dueño, y vale lo último que dio | `test_cadenas_refresca.py` |
| R8 | En las cuatro últimas semanas, contra lo usual: papa −18 %, tomate −9, cebolla −9, zanahoria −8,5 y limón +21. Se mide con cinco navidades y no con veinticinco semanas: un año raro pesa un quinto | Sin prueba: es el informe de la ronda |

## Lo que se descartó

* **Un crecimiento por alimento.** Con cinco años, la tendencia de uno solo es casi toda suerte, y a la papa le borraba la falta que se quiere ver. Va el del medio de 77 alimentos.
* **Juntar Navidad y Año Nuevo en un grupo.** El mismo error, y el Año Nuevo queda 7 % abajo.
* **Comparar también los precios con otras navidades.** El error del precio sube de 27 a 34 en Navidad.
* **Un factor único para todos los alimentos en fin de año.** Lo probó la validación por su lado: 10,8 de error en Año Nuevo contra 9,4.
* **Aprobar un pronóstico para siempre.** Cada lunes se mira cuántas veces contuvo lo que pasó. Si baja de 50 de cada 100 en ocho semanas o de 65 en veintiséis, sale solo.
* **Poner lo usual en el lugar de un pronóstico retirado.** Quien mira no distingue uno de otro.
* **Decir en la pantalla que un feriado baja lo que llega.** El feriado promedio no se ve (−3 %, de −7 a 1); fin de año, sí.
* **Un pronóstico de toneladas.** Sigue sin contener lo que promete.

## Lo que se paga

* **Del pronóstico del 27 de diciembre, cuatro días después, tres de cinco precios ya se salieron del rango de 9 de cada 10** (papa, limón y zanahoria). La página los retira sola y queda sin pronóstico de ellos hasta el lunes. El del lunes
  los lleva otra vez, con un rango mucho más ancho: papa, de 38 % menos a 62 % más en cuatro semanas.

* La papa pasa de «falta 15 %» a «falta 18 %» porque Lima recibe más que hace cinco años. Es la misma papa: cambió contra qué se compara.
* Una ronda sin nada nuevo tarda 21 segundos; un lunes con pronósticos, varios minutos. Si el lunes falla, se intenta cada tres horas hasta el martes; después queda el pronóstico anterior con su fecha.
* Sin precio en la última semana, el número grande no sale. Se prefirió un hueco con fecha a un precio viejo que parezca de hoy.
