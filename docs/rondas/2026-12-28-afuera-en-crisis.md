# 2026-12-28 · «Afuera» para una crisis activa: qué es nuevo, qué corta un servicio y qué viene de antes

Las rondas de los PR 292 y 293, la última arriba. Se escribieron en `docs/ROUNDS.md` y pasaron aquí al unir `main`. Sus compensaciones T107 y
T112 a T115 chocaban con otras del mismo número: ahora son T231 y T194 a T197.

## 2026-12-28 · Unión con `main`: los grupos con la vista personal y los indicadores

`main` trajo la vista personal (#336), «Indicadores», el aviso oficial de la cabecera, las muertes del SINADEF y los cortes de luz con n8n
apagado (#319). Se unió una sola vez, sin fusionar aquí el PR 304.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | De la sección 6 de `AGENT.md` se podía repetir aquí perder en una unión algo que nadie echa de menos. Pasó tres veces: una función sin importar, el «sube más en» del dengue y la hora de una alerta | Las pruebas de `tablero-reciente.test.mjs`, que lo hallaron |
| R1 | Meta: las dos cosas a la vez. Los grupos de crisis y riesgo mandan; dentro de cada grupo y nivel, el orden de la persona | `dentro de su grupo, a igual gravedad, manda el orden de la persona y no la hora` |
| R2 | T179 preveía que ninguna fila traía grupo hasta que entrara este PR. Ya lo traen, y una crisis en curso no se puede quitar de la vista | `porQueSigue` en `tablero-personal.test.mjs` |
| R3 | Bajar la letra habría hecho caber todo, pero deja de leerse. Se redujo cuántas filas van enteras; las demás siguen en una línea con su nivel | `cuántas filas van completas depende de lo que haya abierto y del alto` |
| R4 | Objeción: con una ventana baja se leen enteras menos filas. Entran primero las de crisis y las rojas | T231 no cambia; la regla está en `pantallas.md` |
| R5 | `completas` en `disposicion.js`; la cifra sigue al texto en vez de ocupar su renglón; en la sala los agravantes van solo en «Lo que viene». «Indicadores» nombra combustible y medicinas en su tema y dice cuándo un rojo es criterio del tablero | `combustible y medicinas van en su tema, y un rojo del tablero dice que no es un aviso` |
| R6 | Con el día real y letra ancha la primera pantalla se pasaba 14 px, y 82 px con las tres secciones abiertas a 625 de alto. Junto a un rojo del tablero, el ancho de sobra repetía el nivel oficial que la fila ya decía y contaba un corte suelto como cifra del tema | `test_un_dia_real_cabe_con_cada_pliegue_y_con_todo_quitado` y `junto a un rojo del tablero van los avisos que la fila no nombra` |
| R6, revisión automática | Un tema que baja a «Además» mostraba su color sin decir que era de un modelo o criterio del tablero, ni qué dato le faltaba. Y dos archivos de pruebas, el de los cortes y el de las vías, no corrían en la CI | `una fila en una línea dice si su color es de un modelo o del tablero, y qué dato le falta`; `test_la_logica_con_node` corre los dos |
| R6, en la CI | Con las letras de esa máquina, algo más anchas, dos vistas se pasaban: «No cuadra» abierta en una ventana baja, por 25 px, y «Lo que viene» con «Riesgo» plegada, por 2 px. Se muestra un caso menos y una zona menos | `en una ventana baja «No cuadra» muestra un caso menos y dice cuántos hay` y `test_en_un_dia_real_plegar_no_hace_mas_alto_lo_que_viene` |
| R6, revisión del dueño | Con los datos de esa tarde la vista de siempre se pasaba 15 px, y la sala 20. Contar filas de antemano no alcanza: los textos cambian cada día. Ahora la página mide lo dibujado y quita filas completas de a una; si lo que sobra es de otra sección, no quita ninguna | `test_un_dia_con_textos_mas_largos_tambien_cabe_y_no_pierde_ningun_tema` y `si el día no entra se quitan filas completas de a una` |
| R7 | Las pruebas que contaban diez temas ahora cuentan doce. Las del alto no se aflojaron | `test_tablero_pantallas.py`, `test_tablero_personal.py` y `test_tablero_vivo.py` |
| R8 | Firefox y Safari no están en la máquina de trabajo: quedan para la CI | Sin prueba: es un informe |

## 2026-12-27 · La cinta dice quién puso cada rojo (revisión del PR 292)

La revisión del dueño halló que la cinta juntaba avisos oficiales, modelos, registros a mano y rojos por criterio del equipo bajo
«Alertas rojas», y que activar «reducir movimiento» con la página abierta no la detenía.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R1 | Meta: que cada rojo de la cinta se entienda sin abrir su detalle | Los casos de R5 |
| R2 | Con un aviso oficial y un registro a mano en el mismo tema, la cinta los unía en una sola frase | `un aviso oficial, un rojo a mano y un corte propio coexisten` |
| R3 | Los rojos de las fuentes salen de los indicadores que los dan, uno por origen y emisor, y no del texto de la fila | `avisosDe` en `modelo1.js` |
| R5 | Rótulo «Avisos y eventos en rojo», origen y emisor en cada alerta, y la cinta atiende el cambio de preferencia sin perder el foco | `test_cada_alerta_de_la_cinta_dice_su_origen` y `test_reducir_movimiento_con_la_pagina_abierta_detiene_la_cinta_y_conserva_el_foco` |
| R6 | Un rojo de modelo no salía en la cinta si el tema tenía además cortes propios. En un teléfono, el rótulo más largo dejaba 60 px para leer: ahora la lista va debajo | `un rojo de modelo se ve en la cinta aunque la fila muestre los cortes propios` y una captura a 390 px |
| R6, otra vez | La segunda revisión halló dos casos de foco: con una sola alerta, el de «Detener» saltaba a ella, y al llegar una lista en otro orden se perdía. Ahora sigue a su alerta | `test_con_una_sola_alerta_el_foco_de_detener_pasa_a_la_lista` y `test_si_la_lista_cambia_de_orden_el_foco_sigue_en_la_misma_alerta` |
| R6, tercera | Al terminar un corte enfocado, el foco pasaba a otro corte de la misma empresa. Si la alerta ya no está idéntica, ahora solo se sigue a la única de su tema y origen; entre varias, el foco va a «Detener» | `test_el_foco_no_pasa_a_otro_corte_cuando_el_enfocado_termina` y `test_el_foco_sigue_en_la_unica_alerta_de_su_tema_aunque_cambie_su_texto` |
| R6, revisión automática | La fila de problemas sociales decía «no informó protestas» cuando sí las contó y solo faltaba el detalle; la cinta vacía decía «sin rojos» aunque un rojo hubiera dejado de llegar, y no reescribía la hora al cambiar el día; lo plegado contaba como «sin nivel» lo que se pinta de rojo | `test_sin_los_indicadores_de_afuera_la_cinta_no_dice_que_no_hay_rojos`, `test_al_cambiar_el_dia_la_cinta_vuelve_a_escribir_las_horas` y `tablero-reciente.test.mjs` |
| R6, revisión automática | El libro del MTC: solo se comprobaban tres de las siete columnas que se leen, y un código repetido (pasó el 25 de diciembre) o con un espacio invalidaba el documento entero. En las notas de la Defensoría, «registrado» y «víctimas» descartaban protestas en curso; con las 300 últimas notas, la regla nueva elige las mismas | `test_si_se_mueve_una_columna_del_libro_no_se_publica_nada`, `test_dos_tramos_con_el_mismo_codigo_o_uno_raro_no_invalidan_el_documento` y `ETIQUETADOS` |
| R6, revisión automática otra vez | Un tramo con una fecha de más de 400 días hacía rechazar el documento entero: queda en un año y su texto da la fecha escrita. La cinta decía «sin rojos» con la SUNASS o el MTC sin responder. Una lectura correcta sin ninguna protesta contaba como falla en «Fuentes al día». En «Lo que viene», los cortes imprevistos tapaban un aviso oficial de quebradas. Y una protesta que pide restablecer un servicio, o rechaza una prisión preventiva, no se contaba | `test_un_tramo_con_una_fecha_de_hace_anios_no_invalida_el_documento`, `si falló una fuente que puede dar rojo, la cinta no dice que no hay rojos` y `test_una_fuente_de_hechos_sin_ninguno_esta_al_dia` |
| R8 | La prioridad de los niveles oficiales del PR 260 no cambia | Las pruebas del titular siguen iguales |

## 2026-12-27 · Las vías del reporte de la noche, desde la tabla del equipo

Encargo del equipo: conectar al Tablero la tabla de vías que un flujo de n8n deja en la rama `data-vias-mtc`.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | De la sección 6 de `AGENT.md` se podía repetir aquí una fuente a medias leída como completa | `test_una_tabla_que_no_sirve_deja_el_libro_y_lo_avisa` |
| R1 | Meta: el reporte más nuevo de los dos del día, y desde cuándo está cerrada cada vía | `test_vale_la_tabla_si_su_reporte_es_igual_o_mas_nuevo` |
| R2 | Con el mismo reporte, el del 26 por la mañana, la tabla y el libro dan los mismos 124 tramos, 6 cerrados y 16 con límite | `test_la_tabla_cuadra_con_el_resumen_del_mtc_y_el_libro_no_se_baja` |
| R3 | La tabla va primero y el libro queda de respaldo; lo que entendió un modelo no se usa | T131 y `test_lo_que_entendio_el_modelo_no_cambia_nada` |
| R4 | Objeción: la tabla se escribe en un equipo que puede estar apagado. Si el libro es más nuevo, vale el libro | `test_si_el_libro_es_mas_nuevo_vale_el_libro` |
| R5 | `ext_mtc_tabla.py` y `_reporte` en `ext_mtc.py`. La pantalla no cambia | `test_tablero_vias_tabla.py` |
| R6 | Al comparar tramo por tramo, seis traían un kilómetro inicial y uno final de dos kilometrajes distintos: «41+700 a 1074+320». El kilómetro se lee del sector | `test_dos_kilometrajes_del_mismo_punto_no_se_mezclan` |
| R7 | Atico decía «desde el 1 dic», la fecha del primer daño. La tabla sabe que volvió a cerrarse el 26 | `test_de_un_tramo_salen_su_ruta_su_kilometro_y_desde_cuando_esta_asi` |
| R6b | La revisión halló que, si la tabla fallaba una corrida, el libro de la mañana reemplazaba al reporte de la noche ya leído. Ahora queda el más nuevo de los que hay | `test_si_la_tabla_falla_no_se_vuelve_a_un_reporte_mas_viejo` |
| R6c | La revisión halló que 40 filas de 124 pasaban como completas y dejaban departamentos en cero. Ahora los totales se cotejan con el resumen del libro que la tabla enlaza | `test_una_tabla_con_filas_de_menos_no_pasa_como_completa` |
| R6d | La revisión del dueño halló que una tabla rechazada por sus totales todavía podía fechar tramos del libro. Ahora la tabla solo aporta fechas si se comprobó | `test_una_tabla_rechazada_no_cambia_ninguna_fecha_del_libro` |
| R6e | También que dos tramos con el mismo número se mezclaban: al reabrirse uno, el otro cambiaba de fecha. Ahora cuentan además el departamento y el kilómetro, y las tres familias. Si no se reconoce el tramo, va la fecha del daño y se dice | `test_si_desaparece_el_tramo_cerrado_el_otro_del_mismo_numero_no_cambia_de_fecha` y `test_un_tramo_que_no_se_reconoce_queda_con_la_fecha_del_dano_y_lo_dice` |
| R6f | Un reporte sin tramos no se distinguía de una tabla a medias. Se acordó con el PR 315 una lista de reportes leídos, `vias_mtc_reportes.csv`; mientras no exista, una tabla sin tramos no se usa | `test_un_reporte_sin_ningun_tramo_deja_todo_en_cero` |
| R6g | La segunda revisión halló que una tabla en cero pasaba aunque el resumen dijera un tramo, y al revés. Un cero exige que coincidan, también en el libro de la mañana | `test_un_cero_exige_que_la_tabla_y_el_resumen_digan_lo_mismo` y `test_un_libro_sin_tramos_exige_un_resumen_en_cero` |
| R6h | Con datos del 28 de diciembre, dos cortes de Pacocha salían en rojo con 175 horas: la empresa adelantó el retorno y solo se tomaba la hora mayor. Ahora los tramos se vuelven a unir con las horas del registro; sin él, dan lo mismo que la columna del flujo en sus 1195 filas. Un corte que terminó antes de lo que dice la tabla no se une al que empieza después. Uno anotado dos veces cuenta sus conexiones una vez. En «Cómo amaneció», cada rojo del tablero lo dice, y un hecho con solo fecha no lleva hora | `test_si_la_empresa_adelanta_el_retorno_baja_el_color_de_los_cortes_unidos`, `test_las_horas_seguidas_son_las_que_calculo_el_flujo_que_escribe_la_tabla` y `test_la_pantalla_principal_distingue_un_rojo_del_tablero_de_uno_oficial` |
| R6i | Revisión automática del 28 de diciembre: con el reporte del MTC atrasado, unas notas de prensa o un modelo vigentes callaban las vías cerradas. Un hecho a mano que solo nombra un combustible pasaba a desabastecimiento. Una emergencia ampliada se cerraba con su primer plazo. Una tabla de cortes vieja daba cero anunciados, y una densidad vacía contaba como un distrito despoblado | `unas notas de prensa o un modelo vigentes no reemplazan a las vías cerradas del último reporte`, `test_una_ampliacion_mueve_el_plazo_y_conserva_la_fecha_de_la_declaratoria` y `test_una_tabla_vieja_no_dice_que_no_viene_ningun_corte` |
| R6j | El equipo decidió que en «Crisis activa» solo van las protestas ligadas a la emergencia. De las cuatro notas de noviembre y diciembre que nombran una protesta, ninguna lo está y las cuatro van en «Además» | `una protesta ligada a la emergencia va antes que otra más nueva de otro motivo` y los doce títulos de esa prueba |
| R6k | La persona que usa el tablero vio en Agua un departamento por línea, casi todos en cero. En el detalle de todos los temas, lo que está en cero o sin aviso va plegado. Con el día real del 24 de diciembre, en Ríos quedan 24 filas a la vista y 145 plegadas; en Lluvia, 343 plegadas | `en cada detalle se pliega lo que está en cero o sin aviso, y no lo que falta, lo anotado a mano ni un total del país` |
| R6l | Con datos en vivo del 28 de diciembre, dos cortes imprevistos de 3,5 y 5,2 horas salían en rojo por no estar aún en la tabla de distritos, y la cinta contaba como rojos tres naranjas y dos amarillos. Con horas conocidas y sin densidad no hay color, y la cinta cuenta solo los rojos | `un imprevisto con menos de 8 horas y sin densidad no va en rojo, ni en la cinta` y `la cinta cuenta solo los cortes imprevistos en rojo, no los naranjas ni los amarillos` |
| R6m | Segunda revisión automática: la fila de agua en rojo nombraba departamentos con cortes amarillos; si la búsqueda del MINEM fallaba una vez, su emergencia desaparecía, y ahora sigue hasta 72 horas con la fecha de la última lectura; una terminación sin lugar no cerraba nada ni avisaba; con la fuente de un tema caída, el hecho anotado a mano quedaba en una línea sin su texto; y «se agotó la gasolina» no era combustible | `test_si_la_busqueda_no_responde_la_emergencia_sigue_con_la_fecha_de_su_ultima_lectura`, `test_una_terminacion_sin_lugar_cierra_la_unica_abierta_o_se_avisa` y `si la fuente del tema no responde, el hecho anotado a mano va en una fila entera y dice qué falta` |
| R6n | Tercera revisión automática: un corte solo de desagüe sumaba y se veía como corte de agua; uno imprevisto en naranja, que ya ocurre, caía en «En riesgo». «Adecuado abastecimiento de medicamentos» salía como faltante. Una emergencia ampliada ayer se medía desde su declaratoria, y una de más de 400 días habría frenado el documento entero | `test_un_corte_de_desague_se_lista_y_no_suma_como_agua_potable`, «un corte que ya ocurre va en «Crisis activa»…», `test_un_buen_abastecimiento_no_es_un_faltante`, `test_una_declaratoria_de_hace_dos_anios_no_frena_el_documento` |
| R6o | En la CI, con la letra del servidor (DejaVu Sans), el día real se pasaba 4 px a 1366 × 768. Se quitó aire entre las filas de «Afuera»; sobran unos 14 px | `test_un_dia_real_cabe_en_una_vista_sin_texto_cortado` |
| R8 | Las coordenadas de la tabla siguen fuera del contrato (T130) | No aplica: no es un cambio de código |

## 2026-12-27 · Las vías cerradas por ruta, con mapa

Encargo del equipo: después del agua, las vías bloqueadas. El detalle de «Transporte» era una lista de departamentos, casi todos en cero. El equipo
eligió, entre tres maquetas con datos reales, el resumen por ruta y el mapa en otra pestaña.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | De la sección 6 de `AGENT.md` se podía repetir aquí el silencio leído como mejora: el 27 el MTC no publicó y la lista de vías desapareció entera | `test_un_reporte_atrasado_sigue_listando_sus_vias_hasta_tres_dias` |
| R1 | Meta: qué ruta está cortada, dónde, desde cuándo y por dónde se rodea | «cada ruta principal lleva sus tramos…» en `tablero-vias.test.mjs` |
| R2 | El reporte del 26 trae 124 tramos: 6 cerrados y 16 con un límite; de los cerrados, 2 dan una ruta alterna. La prensa va por delante: el 27 informó una reapertura que el reporte no trae | Las frases y los tramos de las pruebas son de ese reporte |
| R3 | La ruta alterna y el tramo viajan en el nombre, como la causa de un corte de agua. Las coordenadas del reporte no caben en el contrato: el punto va al centro del distrito | T127 y T130 |
| R4 | Objeción a mostrar un reporte viejo: el paso pudo reabrirse. Se dice su fecha, y no va en rojo en «Afuera» ni entra en la cinta | T129 y «con el reporte atrasado…» en `tablero-vias.test.mjs` |
| R5 | `ext_mtc.py`, `vias.js`, `vias-vista.js` | `test_el_detalle_de_vias_tiene_resumen_por_ruta_y_mapa` en Chromium |
| R6 | Se comparó con el reporte: el libro escribe «Víal» y «Vial», y una vez pone el sector en la línea del tramo | `test_el_tramo_no_arrastra_el_sector` |
| R7 | Con los nombres encima del punto, el de Ocoña tapaba el de Atico, y 39 filas dejaban el mapa fuera de la vista: los nombres van a la izquierda y solo se ven 12 filas | `TAPADOS` en la prueba de pantalla |
| R8 | Falta leer qué vías reabrieron según la prensa: sigue siendo un registro a mano | No aplica: no es un cambio de código |

## 2026-12-27 · Los cortes de agua por distrito, con mapa y horario

Encargo del equipo: el detalle de «Agua» era una lista de departamentos, casi todos en cero, y no decía nada. Se pidió un resumen por
zonas y, en otra pestaña, el mapa con el horario. El equipo eligió entre tres maquetas con datos reales.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | De la sección 6 de `AGENT.md` se podía repetir aquí el hueco leído como cero: un corte sin ficha no tiene cero conexiones | `test_un_corte_que_todavia_no_esta_en_la_tabla_queda_con_su_departamento` |
| R1 | Meta: de cada corte, dónde, qué pasó, a cuántas conexiones toca y cuándo vuelve, sin filas en cero | «la vista no repite «Perú» ni lista departamentos en cero» en `tablero-cortes.test.mjs` |
| R2 | La lista de la SUNASS no da el distrito; las fichas sí, y ya están en la rama `data-cortes-agua`. El 27 a las 17:10 los 13 cortes en curso figuraban en ella | `test_tablero_cortes_detalle.py`, con la tabla real del 24 |
| R3 | Agregar campos al contrato obligaba a cambiar la ingesta: la causa y la hora de retorno se leen del nombre | T127 |
| R4 | Objeciones a leer un texto y a depender de una tabla que se escribe una vez al día | T127 y T128 |
| R5 | `ext_sunass_detalle.py`, `cortes.js`, `cortes-geo.js`, `cortes-vista.js` | `test_el_detalle_de_agua_tiene_resumen_y_mapa` en Chromium |
| R6 | El corte 079643 de Socabaya decía volver el 28/12/26 en una columna y el 28/01/27 en la otra: salía con 770 horas. Vale la más temprana si distan más de tres días | `test_una_hora_prevista_con_el_mes_mal_escrito_no_alarga_el_corte` |
| R6, otra vez | Una revisión independiente halló que un programado sin ficha salía en verde aunque durara 30 horas, que una zona sin cifra decía «0 conexiones», que un programado de más de 8 horas no llegaba a «Afuera» ni a la cinta, y que una hora ilegible de un anunciado borraba los cortes en curso | `test_sin_ficha_solo_se_sabe_si_pasa_de_8_horas`, `test_una_hora_ilegible_de_un_anunciado_no_borra_los_cortes_en_curso` y las de «Sin nivel», «sin cifra» y «en rojo también» de `tablero-cortes.test.mjs` |
| R7 | En el teléfono las cifras quedaban cortadas por la barra: ahí no se dibuja | `test_el_detalle_de_agua_tiene_resumen_y_mapa`, a 390 px |
| R8 | El color cambió de regla: antes todo imprevisto iba en rojo; ahora manda la duración seguida y la densidad, y el imprevisto solo si no se conocen sus horas | «la fila de «Afuera» lleva el color…» en `tablero-cortes.test.mjs` |

## 2026-12-27 · Vías cerradas y restringidas, con su kilómetro, distrito y departamento

Encargo del equipo: clasificar cada vía bloqueada por tipo de interrupción, decir el lugar exacto y llevar el distrito y el departamento junto a cada alerta.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | De la sección 6 de `AGENT.md` se podía repetir aquí el dato viejo que parece de hoy, y al revés: el libro fecha un cierre de anoche con el primer derrumbe de hace semanas | `test_una_via_que_cambia_de_estado_lleva_el_dia_en_que_cambio` |
| R1 | Meta: cada vía con color, kilómetro, distrito y departamento, sin que el tablero se desplace | `test_tablero_reciente.py`, `tablero-reciente.test.mjs` y `test_un_dia_real_cabe_en_una_vista_sin_texto_cortado` |
| R2 | Reportes del MTC del 25 y del 26 de diciembre, leídos enteros: 124 tramos afectados cada uno; el 26, 6 cerrados. La lista de la SUTRAN del 25 a las 14:00, que publicó TVPerú, tenía nueve cierres por lluvias: cuatro no figuraban cerrados en el del MTC de esa mañana | Sin prueba: la SUTRAN no se lee sola |
| R3 | Usar los dos colores de la SUTRAN, leer el texto entero del reporte o buscar solo unas frases: se eligió lo último, y el estado oficial decide el rojo | T125 |
| R4 | Objeciones a separar las restringidas por su texto y a no listarlas todas | T125 y T126 |
| R5 | `ext_mtc.py`, `reciente.js`, `modelo1.js` y `pantalla1.js` | Pruebas del tablero en Chromium |
| R6 | «Se habilitó ambos carriles» y «el carril derecho» no son un solo carril; un distrito mal escrito conserva su nombre y no toma el código de otro; una fila con dos kilometrajes no los mezcla | `test_el_estado_oficial_manda_y_el_texto_solo_separa_las_restringidas`, `test_un_distrito_que_no_figura_conserva_su_nombre_y_su_departamento` y `test_el_kilometro_se_lee_como_lo_escribe_el_reporte` |
| R7 | El archivo de prueba del 24 no trae el detalle de las restringidas: sus frases se copiaron del reporte del 26 a las pruebas | Las mismas |
| R8 | Los cortes de agua siguen solo con su departamento: el registro de la SUNASS no da el distrito en su lista | Sin prueba: es un informe |

## 2026-12-26 · «Afuera» separa crisis activa, riesgo y agravantes

Encargo del equipo: que el tablero sirva en una crisis activa. Ordenar por gravedad y por fecha reciente, y separar lo que ya
ocurre (combustible, vías bloqueadas) de lo que puede agravarse (dengue, precios por zona, medicinas) y de lo que viene de antes.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | De la sección 6 de `AGENT.md` se podía repetir aquí el hueco leído como calma: donde la Contraloría no visita, no se sabe si hay medicinas | «sin notas no se dice que hay medicinas» en `tablero-reciente.test.mjs` |
| R1 | Meta: cada tema en una sola parte, lo más grave primero y todo a la vista sin desplazarse | `tablero-reciente.test.mjs` y `test_un_mal_dia_cabe_en_una_vista_sin_texto_cortado`, con los doce temas llenos |
| R2 | Combustible: normas del MINEM. Medicinas: notas de la Contraloría, 42 leídas a mano. Precios: INEI, 26 ciudades. Lo cotejado con la prensa coincide en el gas natural del sur y en las vías; la falta de gasolina en Puerto Maldonado (16 y 17 de diciembre) no tuvo declaratoria y no se ve sin registro a mano | `test_tablero_crisis.py` |
| R3 | Agregar dos dimensiones al contrato obligaba a cambiar la ingesta: se separan al mostrar, por familia | T196 |
| R4 | Objeciones a poner en rojo una declaratoria y a llevar un aviso rojo a «riesgo» | T197 y T194 |
| R5 | `ext_minem.py`, `ext_contraloria.py`, `ext_inei.py`, `ext_gobpe.py`, y cambios en los modelos y la pantalla 1 | Pruebas del tablero en Chromium |
| R6 | Una respuesta cortada a la mitad pasaba como lista completa y podía perder una declaratoria: ahora se exige su cierre. Con declaratoria y terminación del mismo día se tomaba la más vieja. Un hecho registrado a mano quedaba tapado por «no declaró ninguna». Con los textos reales del 24 la pantalla se pasaba del alto, aunque el día lleno inventado cabía: ahora también se prueba ese día. Una lluvia roja que dejaba de llegar bajaba a «Atrasado» sin decir que estaba en rojo | `test_una_busqueda_cortada_es_una_falla`, `test_del_mismo_dia_vale_la_norma_mas_nueva`, «lo registrado a mano…», `test_un_dia_real_cabe_en_una_vista_sin_texto_cortado`, «un rojo que dejó de llegar…» |
| R6, otra vez | Una revisión independiente halló tres casos: un naranja anotado a mano borraba una emergencia abierta, de la fila y de la cinta; un puente cerrado anotado a mano salía como «puede agravarse»; y de dos emergencias a la vez solo se veía la más nueva, como habría pasado del 21 al 27 de agosto | «un nivel … anotado a mano no borra…», «lo registrado a mano que ya ocurre…» y «dos emergencias a la vez…» |
| R6, en la CI | Con la letra de la imagen de Playwright (DejaVu Sans, más ancha) el día real se pasaba 26 px en los tres navegadores. Se acortó la fila del dengue y se redujo el espacio entre columnas; con esa letra sobran 22 px | `test_un_dia_real_cabe_en_una_vista_sin_texto_cortado` |
| R7 | Los temas que no caben no desaparecen: van en «Además» con su nivel | «las filas que no caben…» en `test_tablero_pantallas.py` |
| R8 | El SENAMHI no respondía desde la máquina de trabajo: sus filas se probaron con las respuestas del 24. Firefox y Safari quedan para la CI | Sin prueba: es un informe |

## 2026-12-25 · «Afuera» solo con lo reciente, cortes con su tipo y cinta de alertas rojas

Encargo del equipo: que «Afuera» muestre lo último de cada tema (un conflicto nuevo, no el total de octubre), que lo antiguo quede como
agravante, que el detalle vaya de lo más nuevo a lo más viejo, que un corte de agua diga tipo y servicio y sea rojo si es
imprevisto, y una cinta que solo lleve alertas rojas.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | De la sección 6 de `AGENT.md` se podía repetir aquí el dato viejo mostrado como de ahora. Ya pasaba: los conflictos eran del 31 de octubre y seguían vigentes por su plazo de 62 días | `tablero-reciente.test.mjs` |
| R1 | Meta: ninguna fila de «Afuera» sin nivel con información de más de 7 días (14 en salud), y las dos pantallas llenas sin desplazarse | `test_un_mal_dia_cabe_en_una_vista_sin_texto_cortado`, ahora con agravantes, cinco cortes y una protesta |
| R2 | El registro de la SUNASS ya traía tipo y servicio; el libro del MTC, la vía y el lugar. Para lo social, las notas diarias de la Defensoría: 476 títulos leídos | `ETIQUETADOS` en `test_tablero_reciente.py` |
| R3 | Alargar el plazo de las fuentes habría vuelto vigente un registro caído: los hechos van en fuentes aparte y solo salen si la corrida acaba de leerlos | `test_sin_la_lectura_de_hoy_no_se_lista_ningun_hecho` |
| R4 | Objeciones al rojo propio y a los plazos | T231 y T108 |
| R5 | `ext_protestas.py`, `reciente.js`, `cinta.js` y cambios en los modelos y las pantallas | 846 pruebas del tablero en Chromium |
| R6 | Con los datos del 24, exigir la vía y el hecho de cada tramo tumbaba el conteo entero: ahora un dato que falta se dice. La cinta quitó altura a «Lo que viene», que con letras anchas se pasaba 115 px. Un enlace de los agravantes era más bajo que 24 px | `test_cada_via_cortada_dice_cual_donde_y_desde_cuando` y axe |
| R6, otra vez | Una revisión independiente halló que el rojo propio borraba del titular un nivel oficial menor: con un naranja en Tumbes y cinco vías cortadas decía «Faltan datos para decir dónde está peor». La prueba que había solo miraba que no dijera «Rojo» | «un naranja oficial sigue en el titular…» en `tablero-reciente.test.mjs`, por tema |
| R6, en la CI | El simulador de deriva no probaba las fuentes de hechos ni las respuestas que son una lista. Al agregarlas halló que una nota repetida de la Defensoría contaba dos veces. La prueba de la cinta esperaba con `wait_for_function`, que la CSP prohíbe | `test_se_prueban_todas_las_fuentes_que_se_piden`, `test_una_nota_repetida_en_la_respuesta_cuenta_una_vez`, `test_no_browser_test_waits_with_eval` |
| R6, revisión automática | El boletín de salud vigente pasaba a «Agravantes» desde el día 15, aunque lo normal es verlo con hasta 19. La alerta enfocada con el teclado podía quedar fuera de la vista con la cinta avanzada. La cinta decía «sin rojos» con los datos de una fuente ya vencidos, y un reporte atrasado se anotaba además como fuente caída | «salud tiene 21 días…» y «con los datos vencidos…» en `tablero-reciente.test.mjs`, `test_con_la_cinta_avanzada_la_alerta_enfocada_queda_a_la_vista`, `test_un_reporte_viejo_pero_leido_no_se_anota_como_caida` |
| R7 | Un tipo de interrupción nuevo detiene la lectura en vez de adivinarse; una memoria guardada antes de este cambio se rehace; con movimiento reducido la cinta no corre | `test_tablero_reciente.py`, `test_la_cinta_corre_se_detiene_y_abre_el_detalle` |
| R8 | No se comprobaron en vivo el SENAMHI ni el ENFEN, que no respondían desde la máquina de trabajo. Firefox y Safari quedan para la CI | Sin prueba: es un informe |

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T108 | 2026-12-25 | Las protestas salen de las notas de la Defensoría, elegidas por las palabras del título | Una protesta que la Defensoría no informa, o que titula de otra forma, no aparece | El reporte mensual llega con uno o dos meses de atraso, y las noticias de prensa no pasaron su prueba de acierto | Si se conoce una protesta grande que no salió |
| T109 | 2026-12-25 | Si el robot se detiene, un corte de agua sigue «en curso» hasta 24 horas aunque haya pasado su reposición prevista | En ese lapso la fila y la cinta pueden mostrar en rojo un corte ya repuesto | La hora prevista se lee en cada corte, y la empresa no confirma la reposición. Con un plazo menor, una corrida que GitHub atrasa vaciaría la lista | Si el robot pasa a detenerse más de una vez por semana |
| T125 | 2026-12-27 | Las vías llevan tres colores del equipo: cerrada en rojo; restringida en naranja si el reporte nombra un límite o un puente dañado, y en amarillo si no | Un límite escrito con otras palabras sale en amarillo; la SUTRAN pone en naranja toda vía restringida | El 26 de diciembre había 118 restringidas: todas en naranja no separan un carril en la Carretera Central de una alcantarilla erosionada. El estado oficial decide el rojo, no el texto | Si una vía con paso limitado salió en amarillo y alguien viajó por ella |
| T126 | 2026-12-27 | Una vía restringida sin límite conocido, con más de 7 días o sin fecha, no se lista: queda en el conteo | Quien busque una de esas 85 no la ve por su nombre | Listarlas sumaba 55 kB al documento, que pasaba los 600 kB que admite su prueba, y la lista tapaba las recientes. El enlace lleva al reporte entero | Si alguien preguntó por una vía que no salía |
| T127 | 2026-12-27 | La causa, la empresa y la hora de retorno de un corte de agua viajan en su nombre, con un orden fijo, y la pantalla las lee de ahí | Si alguien cambia esa frase en el robot, la vista por zonas se cae a la tabla común | El contrato `tablero-externo/1` no admite campos nuevos, y cambiarlo toca la ingesta. Una prueba compara la frase del robot con la que lee la página | Si el contrato pasa a la versión 2, darles sus campos |
| T128 | 2026-12-27 | El distrito y las conexiones salen de una tabla que se escribe una vez al día en un equipo que puede estar apagado | Un corte nuevo puede verse horas o días solo con su departamento, y los anunciados pueden faltar | Qué está en curso lo dice el registro, leído cada hora; abrir la ficha de cada corte en cada corrida no cabe en su tiempo. La pantalla dice cuántos no tienen distrito | Si más de un tercio de los cortes en curso sale sin distrito dos días seguidos |
| T129 | 2026-12-27 | Si el reporte del MTC se atrasa, sus vías se siguen listando hasta tres días, con la fecha del reporte y sin rojo en «Afuera» ni en la cinta | Puede verse cerrada una vía que ya reabrió, y en la cinta falta una que sigue cerrada | El 27 de diciembre no hubo reporte y la lista desaparecía: parecía que todo había reabierto | Si el MTC publica el estado de las vías como datos, con su hora |
| T130 | 2026-12-27 | En el mapa de vías, el punto va al centro del distrito y no en el kilómetro | En un distrito grande el punto queda a varios kilómetros del corte, y dos cortes del mismo distrito se ven como uno, con su cuenta | El reporte trae coordenadas, pero el contrato no tiene dónde llevarlas; el kilómetro exacto va escrito al lado | Si el contrato admite coordenadas por indicador |
| T131 | 2026-12-27 | Las vías salen de la tabla del equipo si su reporte es igual o más nuevo que el libro de la mañana y sus totales se apartan a lo más en dos tramos del resumen del MTC, o en ninguno si uno de los dos dice cero | Hay que bajar una vez el libro que la tabla enlaza (3 MB por reporte). Si ese libro no se puede leer, la tabla no se usa aunque esté bien. Hasta dos tramos de menos pasan sin aviso | Trae el reporte de la noche y desde cuándo está así cada tramo. Los dos tramos cubren las filas que la tabla junta en una; sin el cotejo, una tabla incompleta daba departamentos en cero | Si la tabla se rechaza por sus totales en dos reportes seguidos |
| T132 | 2026-12-27 | Un tramo se reconoce de un reporte a otro por su número, su departamento y su kilómetro | Si el MTC corrige el kilómetro, se pierde desde cuándo está así el tramo y queda la fecha del daño, con una nota: pasó en 3 de unos 480 tramos entre el 24 y el 27 de diciembre | El número se repite en dos sitios del mismo reporte, y juntarlos cambiaba la fecha de un tramo que seguía igual | Si más de cinco tramos de un reporte quedan con esa nota |
| T133 | 2026-12-28 | Una protesta entra en «Crisis activa» si su título nombra agua, lluvias, vías, combustible, alimentos o medicinas | Una ligada a la emergencia cuyo título no lo dice queda en «Además» | Lo pidió el equipo: una huelga por sueldos no es parte de la emergencia. La nota sigue a la vista y en el detalle | Si en un mes dos protestas ligadas a la emergencia quedaron en «Además» |
| T231 | 2026-12-25 | Toda vía nacional interrumpida va en rojo, sin mirar su tamaño. Los cortes de agua también iban todos en rojo si eran imprevistos; desde el 2026-12-27 su color sale de las horas seguidas y la densidad (regla en `docs/tablero/pantallas.md`), y solo uno imprevisto sin horas conocidas queda en rojo | 7 de cada 10 cortes del último mes fueron imprevistos y muchos pasan de 8 horas: la fila de agua estará casi siempre en rojo y puede dejar de llamar la atención | Lo pidió el equipo que usa el tablero; el detalle dice que no es un nivel oficial, y ni el titular ni «No cuadra» lo usan | Si en un mes la fila de agua estuvo en rojo más de 25 días |
| T194 | 2026-12-26 | Un aviso rojo del SENAMHI va en «riesgo», debajo de los hechos que ya ocurren | Quien solo mire la primera parte puede pasar por alto una lluvia roja | Sigue en el titular y en la cinta, que se leen antes, y es el primero de su parte | Si alguien del equipo pasó por alto un aviso rojo |
| T195 | 2026-12-26 | Las medicinas que faltan se conocen solo por las notas de la Contraloría | La mayoría de los establecimientos no aparece, y la nota sale semanas después de la visita | Las existencias de la DIGEMID rechazan la lectura automática, y un bloqueo no se rodea | Si la DIGEMID o el CENARES publican existencias abiertas |
| T196 | 2026-12-26 | Combustible y medicinas se separan al mostrar, no en el contrato | Otro programa que lea el documento los verá dentro de transporte y salud | Cambiar el contrato obliga a cambiar a la vez la ingesta, el validador y la consola | Si otro consumidor los necesita separados |
| T197 | 2026-12-26 | Toda emergencia de suministro del MINEM va en rojo durante 30 días, sin medir cuánto falta | Puede verse rojo un lugar donde todavía se vende gas, o seguir en rojo algo ya resuelto sin norma que lo termine | No hay un dato abierto de existencias por ciudad; el detalle dice que el suministro está en riesgo, no que se acabó | Si una declaratoria estuvo en rojo más de una semana con el suministro normal |
