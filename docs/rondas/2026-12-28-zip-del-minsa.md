# 2026-12-28 · El equipo del Perú sabe leer el ZIP del Minsa

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El kit 5 bajó 691 MB a las 16:36 de Lima y no contó ninguna muerte: «la descarga se cortó (RemoteProtocolError)». No se había cortado: el lector esperaba 4 GB más | `test_el_zip_del_programa_del_minsa_se_lee` |
| R1 | Que se cuente el archivo de verdad, que el motivo diga qué pasó y que no se baje tres veces lo mismo. Papeles: QRE, DAT | Las de `test_sinadef.py` y `test_zip_corrido.py` |
| R2 | El servidor del Minsa es un Nextcloud, que arma el ZIP con PHPZipStreamer. Ese programa, con los nombres y pesos del 24 de diciembre, escribe 690 226 290 bytes: los mismos que mandó el Minsa | `test_el_zip_de_prueba_es_el_que_escribe_el_programa_del_minsa` |
| R3 | 1: guardar el archivo y abrirlo con `zipfile` (690 MB de datos de personas en ese disco). 2: saltarse las carpetas por su nombre (el mismo error quedaría para un archivo). Elegida 3: leer el peso del campo de 64 bits, como manda el formato | `test_el_peso_de_64_bits_se_busca_en_su_campo` |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | La cabecera de cada carpeta trae el peso 0xFFFFFFFF, que significa «mira el campo de 64 bits», donde dice 0. El lector tomaba ese número por el peso | Las mismas |
| R6 | Ensayo entero: ese programa sirvió 709 MB con 1 628 318 líneas inventadas y el recolector las contó todas en 13 segundos, con los 1 248 totales iguales y sin gastar más memoria. Se deshizo cada parte del arreglo y cada vez falló una prueba | `test_si_llego_entero_y_no_se_supo_leer_se_dice_y_no_se_baja_otra_vez` |
| R7 | Ninguna compensación nueva | Ninguna |
| R8 | Hay que ejecutar `ACTUALIZAR` en el equipo del Perú. El contrato pasa a 6 para que el sitio lo pida solo | `test_la_recoleccion_la_incluye_y_el_sitio_la_exige` |

## Por qué no se notó antes

El ZIP de prueba lo escribía una función nuestra. Su tamaño coincidía con el del Minsa, 830 bytes más que el contenido, y se dio por bueno. Pero
hay dos formas de repartir esos 830 bytes, y se había elegido la otra. El conteo del 25 de diciembre en ese equipo sí funcionó porque usaba
`zipfile`, que empieza por el índice. Ahora la función tiene que dar, byte por byte, lo mismo que un ZIP hecho con el programa de verdad.

## Decision red team

1. Otro programa escribe el campo de 64 bits después de otros campos, o no lo escribe. Fixed: se busca por su número, y si no está se dice antes
   de leer nada (`test_el_peso_de_64_bits_se_busca_en_su_campo`).
2. Un ZIP llega entero y no se sabe leer: se bajaría tres veces, y el motivo diría que se cortó. Fixed: si lo último que llegó es el cierre del ZIP,
   se dice que llegó completo y no se repite.
3. La descarga se corta de verdad y parece entera. Fixed: sin el cierre, se pide otra vez, como antes
   (`test_si_se_corta_a_la_mitad_se_baja_otra_vez_desde_el_principio`).
4. El Minsa cambia de programa o de versión. Gap: lo avisan `relay-sinadef-missing` y el motivo, a las 36 horas.
