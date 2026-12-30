# 2026-12-30 · Una copia de los avisos del SENAMHI sirve solo mientras rige su aviso

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El propietario pidió revisar las fuentes de cada mapa. Si el GeoServer del SENAMHI no responde, quebradas, lluvias, ríos e incendios se leen de la copia del INDECI (GEOSINPAD). Se compararon las 13 lecturas de esa copia del 23 al 30 de diciembre con lo que daba el SENAMHI a la misma hora: iba hasta un día atrás en 11 de 24 y la de incendios llegó vacía las 12 veces que respondió | `test_cada_copia_real_sirve_solo_si_su_aviso_no_ha_terminado` |
| R1 | Problema: con la copia de ayer ya terminada, ningún aviso salía como vigente y la fuente contaba como leída. El mapa quedaba en calma sin decir que faltaba el aviso del día. El propietario aprobó el 30 de diciembre rechazar la copia de ayer, llamar copia a la copia y quitar la de incendios. Listo cuando cada lectura real se acepta o se rechaza bien y el sitio dice lo que falta | `test_con_la_copia_terminada_el_boletin_y_el_correo_dicen_que_falta_la_fuente` |
| R2 | El archivo del sitio prueba que pasó: el 24 de diciembre a las 18:28 y a las 20:36 UTC la publicación leyó la copia del INDECI con el aviso del 23. El 28 a las 21:25 UTC a la copia le faltaban 438 de los 738 distritos con aviso del SENAMHI | `test_a_la_copia_del_28_de_diciembre_le_faltaban_438_distritos` |
| R3 | Tres maneras de juzgar la fecha: el día de hoy en Lima, la hora en que se guardó la copia, o el plazo del aviso que trae. La primera rechaza de la medianoche al mediodía una copia que sí rige; la segunda no ve el atraso, porque el INDECI sirve ayer lo de anteayer con la hora de hoy. Elegida la tercera, con el mismo plazo de 24 horas que ya decide si un aviso está vigente | `test_la_copia_sirve_hasta_las_12_y_no_hasta_la_medianoche` |
| R4 | Nueve formas de fallar, abajo | Abajo |
| R5 | `enso/respaldos.py` y su llamada en `news._read_feed`; la fila de cada fuente dice `copyFrom`, `noticeDay` y `copyRejected`; el mapa, la lista de fuentes, el Boletín, el correo y el mensaje para compartir lo escriben | `test_una_copia_que_sirve_se_dice_en_el_boletin_y_en_el_correo`, `copias.test.mjs` |
| R6 | 17 cambios puestos a propósito en Python y cuatro en JavaScript, uno por uno: las pruebas notaron todos. En el código anterior fallan las que muestran el error y pasan las que cuidan lo que ya estaba bien | `test_respaldos.py`, `copias.test.mjs` |
| R7 | Si el SENAMHI cambia la hora de su aviso, cambia `severity.LAYER_SPAN` y con ella las dos cosas. Si el INDECI se pone al día, su copia vuelve a servir sola | `test_manda_el_aviso_mas_nuevo_de_la_copia` |
| R8 | Las pruebas de navegador corren solo en GitHub. Queda sin tocar el caso parecido de abajo. No lo revisó ningún otro rol | Sin prueba: es un informe |

## Decision red team

Decisión: una copia sirve mientras rige su aviso más nuevo, de las 12:00 de su día a las 12:00 del siguiente en Lima.

1. A la medianoche el aviso «de ayer» parece viejo y se rechaza el único que rige. Fixed: se compara con el fin del aviso y no con el día, `test_la_copia_sirve_hasta_las_12_y_no_hasta_la_medianoche`.
2. La copia se rechaza y el mapa sigue sin color: lo mismo que calma. Fixed: la fuente queda como no leída y el mapa dice que un lugar sin color puede tener un aviso, `copias.test.mjs`.
3. La copia y sus avisos se contradicen un segundo después de las 12:00. Fixed: los dos usan `severity.LAYER_SPAN`, `test_la_copia_sirve_hasta_las_12_y_no_hasta_la_medianoche`.
4. Se tiran los avisos terminados y el Boletín cree que el nivel bajó. Fixed: quedan como terminados, `test_la_copia_sirve_hasta_las_12_y_no_hasta_la_medianoche`.
5. La copia llega vacía, sin fecha o con una fecha futura. Fixed: no sirve, `test_una_copia_que_no_dice_que_rige_no_se_lee_como_calma`.
6. Una copia al día con todo en verde se toma por vacía. Fixed: cuentan todas las filas, `test_una_copia_al_dia_con_todo_en_verde_si_dice_que_no_hay_aviso`.
7. Lo que guardó un recolector del propio SENAMHI también envejece. Fixed: misma regla, `test_lo_que_guardo_un_recolector_del_senamhi_sigue_la_misma_regla`.
8. Un aviso del SENAMHI que cubre varios días se rechaza al segundo. Does not apply: esos avisos vienen de `g_aviso:view_aviso` y no de esta copia; estas dos capas llevan un solo día por fila.
9. El SENAMHI responde, pero su aviso ya terminó y el nuevo no ha salido (de las 12:00 a las 12:40, o más en un día lento). Gap: la fuente cuenta como leída, como antes; el Boletín ya dice que falta el siguiente pronóstico y el mapa no.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T890 | 2026-12-30 | Una copia vacía no sirve, aunque en la temporada seca puede ser que no haya avisos | Con el SENAMHI caído, esos días el sitio dice que falta la fuente | Decir de más que falta un dato no deja a nadie en calma sin razón | Si el INDECI publica la fecha de la capa |
| T891 | 2026-12-30 | El peligro de incendios queda sin respaldo | Con el SENAMHI caído, el sitio dice que falta | La copia nunca trajo nada en 12 lecturas: no se pierde ningún dato | Si la capa 3 vuelve a traer filas |
| T892 | 2026-12-30 | La copia se dice una vez, en el mapa y el Boletín, y no en cada aviso | Quien abre solo un aviso no lo ve ahí | El aviso es del SENAMHI y sus fechas son las suyas; repetirlo en cada tarjeta taparía lo demás | Si alguien lo confunde |
