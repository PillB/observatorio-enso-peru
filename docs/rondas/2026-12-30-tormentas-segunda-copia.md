# Tormentas: una segunda copia de cada modelo del tiempo

30 de diciembre de 2026. El pronóstico de tormentas leía cada modelo de un solo sitio: el GFS de Amazon y el del ECMWF de Google. Si ese sitio fallaba, el
cálculo seguía sin ese modelo. Las dos instituciones publican los mismos archivos en la otra nube, y desde aquí esa es la segunda copia. Por qué así, en
[D14](../tormentas.md#d14-dos-copias-de-cada-modelo-del-tiempo).

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se leyó cómo llegan los modelos y los PR abiertos: ninguno agrega copias. El 406, el 520, el 484, el 501, el 496, el 323, el 309 y el 307 tocan alguno de estos archivos | Sin prueba: es una lectura |
| R1 | La primera copia no cambia. La segunda se usa solo si la primera falla, para la misma corrida, y se dice cuál fue | `test_con_la_primera_copia_bien_la_segunda_no_se_toca` |
| R2 | Se comparó el contenido de las copias y cuánto piden esperar (abajo) | Sin prueba: son mediciones de un día |
| R3 | Cuatro caminos, abajo | `test_si_la_primera_falta_o_trae_otra_cosa_se_usa_la_misma_corrida_de_la_segunda` |
| R4 | Equipo rojo, abajo | `test_tormentas_copias.py`, en cada fila |
| R5 | Copias y pausas en `ambiente.py`; el GFS comprueba qué campo, hora y nivel recibió; el documento y la página dicen qué corrida faltó | `test_un_mensaje_entero_del_gfs_que_no_es_el_pedido_se_dice` y `tormentas-pagina.test.mjs` |
| R6 | 33 mutaciones a mano: cada una hace fallar una prueba. La del largo de un pedazo no la notaba ninguna, y se escribió la que faltaba | `test_un_pedazo_mas_corto_que_el_pedido_se_insiste_y_no_llega_a_abrirse` |
| R7 | Si Amazon cambia la pausa que pide, se obedece; si una copia desaparece, queda la otra; si desaparecen las dos, se dice | `test_si_dice_cuanto_esperar_no_se_insiste_antes` y `test_si_ninguna_copia_da_ninguna_corrida_no_hay_modelo_y_se_dice` |
| R8 | Informe en el PR, con lo que no se probó | Sin prueba: es un informe |

## Lo que se midió

- **GFS:** 48 de 48 pedazos iguales byte por byte entre Amazon y Google: las corridas de las 00, 06, 12 y 18 UTC del 30 de diciembre, a 6, 12 y 18 horas, 4 campos. Los
  índices no son iguales: el mismo campo se llama `CLMR` en uno y `CLWMR` en el otro. Por eso cada copia se lee con su propio índice.
- **ECMWF:** iguales byte por byte en Google y Amazon cuatro corridas seguidas, de las 18 UTC del 29 a las 12 UTC del 30 de diciembre: los 20 pedazos que se usan,
  unos 4 MB cada una.
- **Las pausas.** Google no pidió ninguna. Amazon contestó «espere» (503, sin decir cuánto) a unos 6 de cada 10 pedidos. Con pausas de 5 segundos, esas cuatro
  corridas tardaron de 44 a 82 segundos de a dos pedidos. De a uno, una tardó 115 y otra no terminó en 3 minutos; de a tres, una tardó 34. Quedó de a dos, con 120 segundos
  como máximo.
- **No se midió:** `data.ecmwf.int`, el sitio propio del ECMWF, que esta sesión no podía abrir; más de un día de contenido; ni una caída de verdad.

## Los caminos

| Camino | Por qué no, o por qué sí |
|---|---|
| Una sola copia, como hasta hoy | El ajuste para cuando falta un modelo ya existe, pero calcula con menos información mientras dure la caída |
| Las dos a la vez, y la que llegue antes | Pide el doble siempre, y a la de Amazon del ECMWF, que ya pide esperar, la cargaría sin necesidad |
| Ir a la fuente: NOMADS y `data.ecmwf.int` | Limitan los pedidos, y el segundo no se pudo medir. Queda abierto como tercera copia |
| **La segunda solo si la primera falla** | No cuesta nada mientras la primera ande |

## Equipo rojo

| Cómo podría fallar | Qué pasa |
|---|---|
| La segunda copia tiene otra corrida bajo la misma dirección | Fixed: el archivo dice su corrida, y si no es la pedida no se usa (`test_de_la_segunda_se_exige_lo_mismo_y_si_ninguna_sirve_se_dice_que_paso_con_cada_una`) |
| El GFS trae un campo entero, pero otro: se confiaba en el índice | Fixed: se comprueba campo, hora y nivel (`test_la_humedad_de_otro_nivel_no_es_la_de_700`) |
| El archivo llega con la segunda mitad en blanco. `eccodes` lo abría sin quejarse: lo encontró el CI, en una Mac, y las dos copias lo habrían aceptado | Fixed: empieza, mide y termina como dice, o no se usa (`test_un_mensaje_que_no_esta_entero_no_se_abre`) |
| Un daño en medio del mensaje, con su largo y su final intactos | Gap: el formato no trae suma de control. Quedan los límites físicos de cada campo |
| Las pausas se comen la vuelta, que se corta a los 480 segundos | Fixed: un solo plazo por modelo y vuelta, para todas sus corridas (`test_si_siempre_pide_esperar_se_deja_al_cumplirse_el_plazo_y_ese_plazo_es_uno_para_todas_las_corridas`) |
| Un servidor se cuelga en vez de decir que no. Lo encontró la revisión: con las dos copias del GFS colgadas eran 558 segundos y la vuelta no salía; antes de este cambio, 372 y salía sin el modelo | Fixed: 20 segundos por intento, y al que no contestó no se le pide más en la vuelta: unos 132 segundos por modelo (`test_a_la_copia_que_no_contesta_no_se_le_pide_nada_mas_en_la_vuelta` y `test_a_los_modelos_se_les_corta_antes_y_a_lo_demas_no`) |
| Uno que manda de a poquito, sin callarse 20 segundos | Gap: sigue hasta que termina o se corta la vuelta, como antes |
| La dirección de la segunda copia está mal escrita, y parece que nunca tiene la corrida | Fixed: `test_las_direcciones_de_las_copias` |
| La lluvia del GFS es el promedio de otras horas que terminan en la misma | Fixed: se comprueba también dónde empieza (`test_la_lluvia_de_las_doce_horas_no_es_la_de_las_ultimas_seis`) |
| Se acaba el tiempo de la vuelta y se toma por una copia mala | Fixed: la vuelta termina ahí (`test_si_a_la_vuelta_se_le_acaba_el_tiempo_no_se_toma_por_una_copia_mala`) |
| Lo guardado en el disco no dice de qué copia salió, o lo dice mal | Fixed: una nota al lado, que se borra con su corrida; la versión anterior del programa la ignora (`test_de_que_copia_salio_se_recuerda_y_lo_guardado_lo_lee_tambien_la_version_anterior`) |
| Google, la Mac y el respaldo tienen versiones distintas | Fixed: los campos nuevos son opcionales en el contrato, y la página lee los documentos de antes (`test_el_contrato_acepta_lo_que_dicen_las_copias_y_lo_de_antes`) |
| Otras fuentes del tablero usan la misma función para pedir | Fixed: para ellas nada cambia (`test_a_las_demas_fuentes_la_cabecera_no_les_cambia_nada`) |

## Lo que se cede

| N.º | Fecha | Decisión | Qué se pierde | Por qué | Cuándo revisarla |
|---|---|---|---|---|---|
| T900 | 2026-12-30 | A la segunda copia se le pide durante 120 segundos por modelo en cada vuelta; si el último pedido se cuelga, hasta 66 más | Mientras la primera falle, la vuelta tarda más y gasta más de lo gratis en Google; si Amazon pide esperar más, ese modelo falta hasta la vuelta siguiente | Más pedidos a la vez cargarían un servidor que ya pide esperar | Si pasa más de un día al mes |
| T901 | 2026-12-30 | Las dos copias son del mismo productor | Si la NOAA o el ECMWF no publican, no hay segunda copia que sirva | Otro modelo pide otro ajuste, con meses de datos | Si falta una corrida entera más de una vez al mes |
| T902 | 2026-12-30 | La página no dice que se usó la segunda copia | Quien lee no lo ve; quien mantiene, sí (`--estado` y el documento) | La corrida y los campos son los mismos: no cambia lo que se lee | Si alguna vez las copias difieren |
