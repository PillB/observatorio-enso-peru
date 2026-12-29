# 2026-12-28 · Las tormentas siguen con la Mac apagada, y el archivo de radar pesa menos

Dos encargos del propietario que comparten el programa: que el pronóstico de tormentas aguante reinicios y estar apagada, y que las imágenes
de radar ocupen poco y se recuperen solas. La primera entrada de las tormentas está en [`ROUNDS.md`](../ROUNDS.md); el método, los aciertos y
las nueve decisiones, en [`tormentas.md`](../tormentas.md).

## Las tormentas

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R4 | Nueve decisiones con cinco objeciones cada una, en `tormentas.md` | `test_every_decision_red_team_in_docs_process_is_complete` no llega a ese archivo: se revisó a mano |
| R7, cuarta vez | El propietario pidió que aguante reinicios y estar apagada, y que recupere lo de esas horas. Se leyó qué hace macOS al dormirse, apagarse y con FileVault. Una vuelta que hace de todo se mata en cada uno de sus pasos: aparecieron dos cortes que perdían algo (un pronóstico guardado que no se enviaba, y un envío que se olvidaba) y se corrigieron. Las horas apagada se rehacen aparte (D8). Volver de un viaje bajaba 314 imágenes en un día: ahora hay un tope de 160. 33 errores puestos a propósito, los 33 vistos; tres pasaron la primera vez y hubo que mejorar sus pruebas | `test_tormentas_apagada.py`; `tools/tormentas_aguante.py`, con la NOAA de verdad |
| R7, revisión | Otro agente, que no lo había escrito, lo probó antes de instalarlo con archivos dañados, una red lenta, el disco lleno y el reloj corrido, y encontró diez fallas, abajo. Las reprodujo con el código anterior, y cada una quedó con su prueba | Abajo |
| R7, quinta vez | Tres días de uso real en la Mac: 168 vueltas de unas 315 y hasta 5 horas sin un pronóstico nuevo. Se recuperaba sola al despertar, pero dormida no avisa a nadie. El propietario eligió Google Cloud, gratis, con la Mac de respaldo (D10, T45). No se pudo probar en Google de verdad antes de instalarlo: se corre el mismo contenedor contra un depósito de mentira y la NOAA de verdad, y cada orden del instalador se pasó por el lector de órdenes de `gcloud` | `test_tormentas_nube.py`, `test_tormentas_instala_nube.py`; `nube/tormentas/prueba.sh`, en GitHub con cada cambio |
| R7, revisión de la nube | Otro agente la revisó antes de instalarla y encontró 15 cosas, abajo. Lo más serio: en una cuenta nueva la primera orden que Google todavía no reconoce detenía la instalación, y una vuelta trabada en el mismo paso cobraba 9 minutos cada vez sin guardar nada | Abajo |
| R8, la instalación en Google | El primer intento del propietario se detuvo en la primera pregunta: la terminal se abrió con otra cuenta de Google, sin autorizar, y solo salía el error en inglés. No se creó nada. Ahora dice qué cuenta mirar y qué correr. También en `--estado` y `--quitar`, que decían «repetir en un minuto» | `test_con_otra_cuenta_o_sin_autorizar_se_dice_que_revisar_y_no_se_crea_nada` |
| R8, segundo intento en Google | Creó el proyecto y se detuvo en la cuenta que enciende el cálculo: se llamaba «reloj», de cinco letras, y Google pide de 6 a 30. El Google de mentira de las pruebas aceptaba cualquier nombre. Ahora cumple las reglas de los cinco que se crean. No se dejó de insistir ante un `INVALID_ARGUMENT`: Google contesta lo mismo cuando una cuenta recién creada todavía no se ve | `test_el_google_de_mentira_no_acepta_un_nombre_que_el_de_verdad_rechaza` |
| R8, instalado | Al tercer intento, el 28 de diciembre a las 8:56 de la noche de Lima, el instalador llegó al final. La primera vuelta encendida por su propio reloj publicó a las 9:03 y la siguiente a las 9:18; la Mac pasó a respaldo y calló. La cuenta está en el periodo de prueba de Google, que termina el 29 de marzo de 2027: el 23 se mira el uso y se decide. Falta ver cuántas vueltas pierde en unos días, y con eso bajar el plazo de 24 horas de la incidencia | Lo publicado en `/api/tablero/salud` y `/api/tablero/tormentas`, leído dos veces |
| R1, radar | Cómo se va a decidir si el radar mejora el pronóstico, escrito antes de leer la lluvia de una sola imagen del mes (D9) | `test_radar_estudio.py`, con un radar inventado que sabe y otro que no |
| R8, en vivo | El primer pronóstico real, el 28 de diciembre a mediodía, dio 60 % a la costa de Piura, y la tabla de la página decía que en la costa todas las marcas de 50 % o más habían fallado. Salía de una sola tarde del examen (2 de marzo). Con un modelo ajustado solo con lo anterior a noviembre, del 25 de noviembre al 23 de diciembre y a menos de 200 km del radar de Piura, cuando dijo 50 % o más llovió fuerte el 67 % de las veces (entre 57 y 74 %, 23 días), según el satélite. La página ya no da por medido lo que casi nunca se marcó, y al lado de los porcentajes dice cuánto se cumplen los altos | `tormentas-pagina.test.mjs` |
| R7, radar | Codex vio, antes de mirar un solo resultado, que un pronóstico muy bajo del satélite se guardaba igual que uno que falta. Eran 589 521 de 5 078 376 casos (12 %) y no se habrían contado, justo donde el satélite decía «casi seguro que no». Se corrigieron el programa y el archivo ya hecho; la regla escrita no cambió | `test_un_casi_seguro_que_no_se_guarda_distinto_de_uno_que_falta`, `test_lo_que_el_satelite_daba_por_imposible_tambien_se_cuenta` |

### Qué encontró la revisión de las tormentas

| Qué pasaba | Qué hace ahora | Prueba (`test_tormentas_revision.py`) |
|---|---|---|
| Una cuenta de aciertos dañada, o de una instalación nueva, pisaba la única copia buena, la del disco externo | Las dos se completan entre sí y nunca pierden un día | `test_la_cuenta_danada_o_perdida_se_recupera_del_disco_y_nunca_lo_pisa`, `test_si_un_dia_no_es_igual_en_los_dos_lados_vale_el_del_disco` |
| Un día de imágenes malas, o una sola con la hora escrita de otra forma, detenía para siempre la cuenta de todos los días | La que no se puede leer se baja dos veces y no más; el día que falla espera y los demás siguen | `test_un_dia_de_imagenes_que_no_se_leen_no_se_baja_mil_veces_ni_traba_a_los_que_siguen`, `test_un_dia_que_hace_fallar_al_programa_espera_y_los_demas_se_cuentan` |
| Un byte cambiado en la cuenta, un documento a medias o el estado sin poder guardarse detenían el pronóstico | Cada línea lleva su huella; lo dañado se aparta y se dice | `test_un_bit_cambiado_en_la_cuenta_nunca_da_otro_numero`, `test_un_documento_danado_en_la_carpeta_no_detiene_el_siguiente`, `test_sin_poder_guardar_el_estado_igual_calcula_envia_y_ordena` |
| Con mala conexión, contar un día pasaba de 40 minutos: el programa se mataba solo y no recordaba cuántas imágenes había bajado | Cuatro minutos por vuelta para el pasado, y cada imagen queda anotada antes de pedirla | `test_con_mala_conexion_el_pasado_no_quita_mas_de_cuatro_minutos_y_se_avanza_igual`, `test_varios_hilos_a_la_vez_no_pasan_del_tope` |
| Lo calculado con el tablero caído se publicaba como emitido | La página dice cuántos llegaron | `test_lo_que_el_tablero_no_recibio_no_se_dice_como_publicado`, `test_lo_publicado_dice_cuantos_llegaron_y_empieza_el_dia_en_que_llego_el_primero` |
| Una página de error en vez de un modelo del tiempo dejaba sin pronóstico | Se calcula sin ese modelo | `test_un_modelo_que_contesta_cualquier_cosa_es_como_si_no_estuviera` |
| El tope de 500 MB no miraba las imágenes, y borraba días guardados con el disco externo puesto | Primero pasa al disco lo que pueda, después borra lo que se puede volver a bajar | `test_la_vuelta_cumple_el_tope_y_antes_pasa_al_disco_lo_que_pueda` |
| Al rehacer una hora podía usar una imagen creada después, y si se interrumpía semanas olvidaba cuántas horas estuvo callada | Solo lo que ya estaba publicado; los pronósticos de ese día se quedan hasta terminar | `test_al_rehacer_una_hora_no_se_usa_una_imagen_que_se_creo_despues`, `test_un_dia_a_medio_rehacer_no_olvida_cuantas_horas_estuvo_callada` |
| Con el reloj tres días atrasado salía, sin fallas, el pronóstico de hace tres días | Se compara con la hora que dice la NOAA | `test_con_el_reloj_corrido_no_se_calcula_ni_se_cuenta` |
| Con muchos días por contar, los 56 intentos se gastaban en 14 horas; un error de lectura de un momento quedaba para siempre como un día sin pronósticos; con el disco externo lleno tampoco se copiaba la cuenta | Tres horas entre intentos de un mismo día; se vuelve a leer; la cuenta se copia primero | `test_los_intentos_se_separan_tres_horas_aunque_haya_muchos_dias_por_contar`, `test_cuando_el_disco_no_entrega_un_pronostico_ese_dia_se_cuenta_despues`, `test_con_el_disco_externo_lleno_se_dice_y_la_cuenta_se_copia_igual` |

El mismo agente revisó después esos arreglos. Nueve de los diez alcanzaban; el del día que traba a los demás, solo a medias. Y halló
seis cosas más, casi todas en lo recién escrito:

| Qué pasaba | Qué hace ahora | Prueba |
|---|---|---|
| Un día cuyas imágenes están en la lista de la NOAA y no se pueden bajar tenía siempre el primer turno: no se contaba ninguno más | Se deja de pedir apenas ya no alcanzarían, la que no llegó no gasta del tope, y cuatro minutos sin bajar nada son un intento | `test_un_dia_que_la_noaa_lista_y_no_entrega_no_traba_a_los_que_siguen` |
| Si el disco no entregaba la cuenta de los aciertos, no había pronóstico | Sale sin corregir, y la cuenta no se toca | `test_si_el_disco_no_entrega_la_cuenta_el_pronostico_sale_y_la_cuenta_no_se_toca` |
| Las líneas que dejó la primera versión, sin huella, seguían sin protección | Se les pone en la primera vuelta | `test_a_lo_que_dejo_la_primera_version_se_le_pone_huella_en_la_primera_vuelta` |
| Una línea dañada pasaba al disco externo, y por ella 39 días sin pronósticos no se anotaban | Se aparta, y solo quedan sin anotar tantos días como líneas así | `test_las_lineas_danadas_se_apartan_hasta_que_se_recupera_su_dia` |
| Los cuatro minutos no contaban lo que tardan los modelos del tiempo | También | `test_los_modelos_del_pasado_tampoco_se_piden_pasado_el_tiempo_y_no_se_da_por_que_no_estaban` |
| Si la matan entre enviar un pronóstico y anotarlo, falta uno en la cuenta de los recibidos | Se acepta: la página dice de menos, nunca de más | Sin prueba: está dicho en `envia` |

Después se pusieron errores a propósito en 85 lugares del programa. Las pruebas no vieron 12 la primera vez: 10 pedían una prueba mejor y 2 estaban en código
que sobraba, y se quitó. Ahora ven los 85.

Lo que encontró la revisión de la versión para Google Cloud:

| Qué pasaba | Qué hace ahora | Prueba |
|---|---|---|
| Un paso trabado en cada vuelta cobraba 9 minutos cada vez, no guardaba ni el intento, y `--estado` no lo decía | A los 8 minutos lo suelta y guarda; `--estado` muestra también lo que cortó Google | `test_una_vuelta_que_se_traba_deja_guardado_lo_que_hizo`, `test_el_registro_dice_tambien_lo_que_google_corto` |
| Un servicio recién activado que todavía no contesta detenía la instalación | Cada orden espera hasta 4 minutos | `test_en_una_cuenta_nueva_lo_recien_activado_se_espera`, una vez por orden |
| Al quitarlo y volver a instalar no había aviso de gasto; con crédito de bienvenida no avisaba; no había tope | Aviso y tope con el nombre de cada proyecto, sin descontar ese crédito | `test_despues_de_quitarlo_y_volver_a_instalar_hay_aviso_y_tope_del_proyecto_nuevo`, `test_el_tope_deja_pasar_un_mes_normal_y_corta_a_uno_que_se_traba` |
| Con Google callado, la Mac enviaba una vuelta sí y otra no: tomaba lo suyo por lo de la otra | Reconoce lo suyo | `test_mientras_la_otra_siga_callada_el_respaldo_envia_cada_vez` |
| Sin la copia del día no se guardaba lo nuevo; y si alguien borraba la memoria, la cuenta empezaba de cero | Guarda igual; sigue con la copia más nueva | `test_si_falla_la_copia_del_dia_lo_nuevo_se_guarda_igual_y_la_copia_se_intenta_otra_vez`, `test_si_alguien_borro_la_memoria_se_sigue_con_la_copia_mas_nueva` |
| La orden escrita para instalar fallaba la segunda vez; sin registro no quedaba puesto el reloj | Corregido | `test_si_el_registro_no_contesta_el_reloj_queda_puesto` |
| 15 errores puestos a propósito que ninguna prueba veía: la clave para la cuenta equivocada, un aviso de 1000 dólares, terminar siempre bien | Una prueba para cada uno | `test_tormentas_instala_nube.py`, `test_tormentas_nube.py` |

El mismo agente revisó los arreglos: las 15 quedaron cerradas, y encontró 7 cosas menores en lo recién escrito. Dos eran serias: si el corte de los 8 minutos caía justo al
leer un archivo, lo tomaba por dañado y apartaba un día bueno (`test_el_corte_no_se_toma_por_un_archivo_danado`); y una vuelta cortada
decía «bien» en el registro (`test_una_vuelta_que_se_paso_del_tiempo_no_pasa_por_buena`). En esta versión se pusieron 110 errores a propósito; 29 no los vio ninguna prueba la primera vez, y ahora se ven todos.

## El archivo de radar, más liviano

Encargo del propietario: comprimir, guardar huellas, dejar imágenes clave, poner un tope al espacio, pasar lo viejo a un disco
externo, recuperar solo lo que faltó con la laptop apagada, y averiguar cada tanto cuánto guarda el SENAMHI para ajustarse.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | La primera versión guardaba todo (580 MB al día) porque se creyó que lo que el SENAMHI deja de listar se pierde. Se había mirado la lista y no el servidor: las imágenes de hace 30 días siguen ahí con su nombre | `test_despues_de_una_noche_apagada_tiene_lo_mismo_que_si_no_se_hubiera_apagado` |
| R1 | Meta: ninguna tormenta que dure media hora queda sin sus imágenes de cada 5 minutos; no más de 500 MB al día ni 5 GB; nada se borra sin comprobar la copia. Roles: SEC, ADV, PRL, DSV | Las de `test_radar_senamhi.py` y `test_radar_archivo.py` |
| R2 | Medido con imágenes de verdad de los tres radares: gzip ahorra de 2 a 4 %; una sola en `.xz`, 29 a 43 %; seis seguidas juntas, 72 a 82 %. Ningún ajuste de zlib rehace el archivo original byte por byte. Preguntas sin bajar nada: Piura e Ica tienen lo de hace 30 días y Piura no lo de hace 90. El 28 de diciembre el programa terminó de averiguarlo: las de Piura y las de Ica duran 58 días. De Lima no hay ninguna de más de 7: ese día se preguntó por seis fechas, de 8 a 30 días atrás, y no estaban. Falta saber si las borra a la semana o si empezó el 22 de diciembre | Figuran en `servidor-peru.md` |
| R3 | Qué guardar, cómo juntarlo y dónde anotarlo, abajo | Abajo |
| R4 | Cinco objeciones por decisión, abajo | Abajo |
| R5 | `radar_plan.py`, `radar_dibujo.py`, `radar_archivo.py` y `equipo.py`, este último compartido con el cálculo de tormentas | `test_no_necesita_instalar_nada_y_corre_con_el_python_del_sistema` |
| R6 | Los filtros del PNG se leen igual que OpenCV con los cinco tipos; días enteros simulados con un SENAMHI de mentira; mutaciones, en el PR | `test_los_puntos_salen_iguales_a_los_de_otro_programa_con_los_cinco_filtros` |
| R7 | Si cambia la lista, el nombre, el tamaño o los colores; si el servidor dice que no, falla o contesta una página; si el radar estuvo apagado; si se corta la luz a mitad de un paquete; si se pierde o se daña el índice; si el reloj estuvo adelantado; si el disco externo guarda mal, se desconecta o es otro con el mismo nombre | `DERIVAS` y las de «Cortes de luz», «El reloj» y «El disco externo» |
| R7, revisión | Otro agente, que no lo había escrito, lo probó antes de instalarlo y encontró 14 fallas y varias reglas sin prueba, abajo | Abajo |
| R8 | Lo que se pierde, en T42. Falta contar cuántas tormentas cortas se escapan mirando cada 30 minutos: se hará con días enteros que el SENAMHI todavía guarda | Sin prueba: es un informe |

### Decision red team

**1. Una imagen por media hora, y todas cuando llueve.** Alternativas: guardar todas (580 MB al día, casi todo mapa seco), una por hora
(pierde las tormentas de menos de una hora) o pedirle al satélite cuándo mirar (dejaría de ver justo lo que el satélite no ve).

1. Una tormenta nace y termina entre dos miradas. Trade-off T42.
2. El eco de los cerros parece lluvia y se baja todo. Fixed: `test_los_cerros_se_aprenden_en_un_dia_y_una_tormenta_quieta_se_guarda_entera`. El primer día se baja de más.
3. Una lluvia de todo el día en el mismo sitio pasa por cerro. Does not apply: le hacen falta 24 horas sin parar en el mismo punto, `test_una_lluvia_que_no_se_mueve_tarda_un_dia_en_parecer_un_cerro`.
4. Cambian los colores, se lee «seco» y se pierde la temporada. Fixed: si la barra no es la conocida no se lee, y entonces se guardan todas, `test_si_cambia_el_dibujo_la_imagen_se_guarda_se_avisa_y_desde_ahi_se_guardan_todas`.
5. El SENAMHI deja de guardar las viejas. Fixed: lo que importa se baja mientras está en la lista; lo guardado allá solo sirve para ponerse al día.

**2. Seis horas juntas en un `.xz`, con el dibujo y no el archivo.** Alternativas: gzip (no ahorra), WebP o AVIF sin pérdida (hay que instalar
bibliotecas), o guardar solo los milímetros leídos (si la lectura tenía un error no se puede repetir).

1. El archivo del SENAMHI no se puede rehacer. Trade-off T42: queda su huella SHA-256.
2. Un paquete dañado se lleva seis horas. Fixed: se nota siempre, `test_un_paquete_danado_se_nota_y_no_da_otra_imagen`, y si estaba en la computadora se aparta y sus imágenes se piden otra vez, `test_un_paquete_malo_se_aparta_y_los_demas_siguen`. Gap: uno que se dañe en el disco externo se nota recién al leerlo.
3. Se borran los originales y el paquete estaba mal. Fixed: `test_si_el_paquete_no_devuelve_lo_que_se_guardo_no_se_borra_nada`.
4. Llegan imágenes de esas horas después de armarlo. Fixed: van en otro, `test_las_que_llegan_despues_van_en_otro_paquete_y_no_pisan_al_primero`.
5. Dentro de unos años nadie sabe abrirlo. Does not apply: es un `.xz` con una línea de JSON y las filas del PNG por imagen, descrito en `radar_dibujo.py`, y `--sacar` devuelve PNG.

**3. Un índice en SQLite.** Alternativas: leer las carpetas en cada vuelta (no dice qué faltaba en el SENAMHI ni qué está en el disco externo) o
un JSON (se reescribe entero cada 5 minutos).

1. Se daña o se borra. Fixed: `test_con_el_indice_danado_se_rehace_solo_y_no_se_baja_todo_de_nuevo`. Antes decía «Fixed» con una prueba que solo lo borraba; dañado, el programa no volvía a andar. Gap: lo que estaba en el disco externo no se anota otra vez, y `--sacar` no lo encuentra.
2. Dice una cosa y la carpeta otra. Fixed: `test_una_imagen_que_falta_no_traba_a_las_demas` y `test_un_corte_despues_de_empacar_no_deja_la_imagen_dos_veces`.
3. Dos vueltas escriben a la vez. Fixed: `test_dos_vueltas_a_la_vez_no_piden_lo_mismo`.
4. Crece sin fin. Does not apply: unos 200 bytes por imagen, menos de 20 MB al año.
5. El Python del sistema no lo trae. Does not apply: SQLite viene con Python; las instrucciones usadas existen desde la versión 3.24, de 2018.

**4. Pasar al disco externo en dos vueltas: una copia y otra comprueba y borra.** Alternativas: copiar, releer y borrar en el momento
(la relectura puede salir de la memoria de la computadora, y el disco no haberlo guardado todavía) o dejar siempre las dos copias (no libera espacio).

1. Se desconecta entre las dos. Fixed: `test_si_se_desconecta_a_la_mitad_no_se_pierde_nada_y_despues_sigue`.
2. Se corta la luz en cualquier paso. Fixed: se cortó en cada cambio de nombre y en cada borrado, `test_un_corte_en_cualquier_momento_no_pierde_ni_repite_ninguna_imagen`.
3. En el disco ya hay otro con ese nombre. Fixed: `test_un_paquete_no_pisa_a_otro_ni_aqui_ni_en_el_disco`.
4. Lo expulsan pronto porque ya copió. Fixed: el aviso sale recién cuando no queda nada por comprobar, `test_si_se_desconecta_a_la_mitad_no_se_pierde_nada_y_despues_sigue`.
5. Cinco minutos después la relectura también sale de la memoria. Gap: antes se le pide al disco que lo guarde de verdad, `test_en_el_disco_externo_se_guarda_otra_vez_con_su_nombre`, pero con un disco de verdad no se probó.

### Qué encontró la revisión

Las pruebas de la primera versión pasaban por el camino previsto: un disco vacío, un servidor que falla entero, un índice borrado y no dañado.
Cada falla se repitió primero en una prueba que con el código anterior no pasaba.

| Qué pasaba | Qué hace ahora | Prueba |
|---|---|---|
| Un paquete pisaba a otro distinto del mismo nombre en el disco externo | Toma el siguiente nombre libre | `test_lo_que_ya_esta_en_el_disco_no_se_pisa` |
| Una imagen rara, una carpeta ajena o un índice dañado detenían el programa en todas las vueltas | Lo malo se aparta, se dice con su rastro y lo demás sigue | `test_una_imagen_que_no_se_puede_leer_no_detiene_el_programa`, `test_lo_ajeno_en_la_carpeta_no_se_toca_ni_molesta`, `test_con_el_indice_danado_se_rehace_solo_y_no_se_baja_todo_de_nuevo`, `test_lo_que_nadie_previo_queda_anotado_con_su_rastro_y_lo_demas_se_hace` |
| Lo que llegaba mal no contaba para los 500 MB | Se cuenta al llegar | `test_lo_que_llega_y_no_sirve_tambien_cuenta_para_el_tope_del_dia`, `test_nunca_pasa_de_500_mb_en_24_horas` |
| Una falla del servidor daba por perdidas imágenes que el SENAMHI tenía, y un radar con fallas dejaba sin nada a los otros | Solo un 404 dice que no está, y cada radar y cada imagen espera por su cuenta | `test_horas_de_fallas_del_servidor_no_pierden_ninguna_imagen_de_la_tormenta`, `test_una_imagen_que_tarda_en_aparecer_no_se_pierde`, `test_una_imagen_que_siempre_falla_no_deja_sin_imagenes_a_su_radar` |
| Un paquete dañado o el disco externo con problemas dejaban sin cumplir los 5 GB | Cada paso va por separado | `test_un_paquete_malo_se_aparta_y_los_demas_siguen`, `test_si_el_disco_externo_falla_se_dice_y_el_tope_se_cumple_igual` |
| Lo de la computadora se borraba apenas copiado | Decisión 4 | `test_lo_de_aqui_se_borra_recien_cuando_otra_vuelta_vuelve_a_leer_la_copia`, `test_si_falta_un_paquete_en_el_disco_se_dice` |
| Un corte después de un «no» lo olvidaba, y un 503 no se respetaba | La pausa se anota apenas se sabe | `test_el_no_queda_anotado_aunque_despues_se_corte_la_vuelta`, `test_si_el_servidor_esta_ocupado_se_espera_lo_que_pide_y_nada_mas` |
| Si averiguar cuánto guarda fallaba en un radar, se repetía cada 5 minutos y no se sabía de ninguno | Una vez al día y por radar, y sigue donde quedó | `test_si_no_puede_averiguar_en_un_radar_no_insiste_y_los_otros_no_se_enteran`, `test_con_el_servidor_lento_la_vuelta_no_se_alarga_y_termina_de_averiguar_en_otra` |
| Muchos «no la tengo» se tomaban por falta de internet | Cualquier respuesta por debajo de 500 dice que hay servidor | `test_que_no_tenga_ninguna_de_las_viejas_no_es_que_no_haya_internet` |
| Un paquete que cambiaba en el disco, con su índice sano, se notaba recién al abrirlo, meses después (lo vio Codex) | Cada vuelta lee uno entero, primero los nuevos, y lo compara con su suma | `test_un_paquete_que_se_dana_se_vuelve_a_pedir_mientras_el_senamhi_lo_tiene`, `test_el_paquete_que_cambio_se_dice_se_olvida_y_no_se_lee_mas` |
| Una imagen dañada en la carpeta se perdía callada | Se dice y se pide otra vez | `test_una_imagen_guardada_que_se_dana_se_vuelve_a_pedir_y_se_dice` |
| Sin permiso de macOS, el disco parecía desconectado | Dice dónde dar el permiso | `test_un_disco_que_no_se_deja_leer_no_es_un_disco_desconectado` |
| Un reloj adelantado dejaba pausas y medidas que seguían valiendo después de corregirlo | Lo anotado en el futuro no vale | `test_despues_de_corregir_un_reloj_adelantado_todo_sigue_como_antes` |
| Con dos discos no decía cuál conectar | Dice la ruta y qué hay en cada uno | `test_con_dos_discos_dice_cual_hay_que_conectar` |
| Una tormenta que ya estaba al instalarlo pasaba por cerro | Un punto es cerro recién con 24 horas vistas | `test_la_tormenta_que_ya_estaba_al_instalarlo_no_se_toma_por_un_cerro` |

## Compensaciones

Las filas T30, T34, T37 y T42, que ya estaban, cambiaron en [`TRADEOFFS.md`](../TRADEOFFS.md).

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T43 | 2026-12-25 | Las horas en que la computadora estuvo apagada se rehacen de a una por hora, hasta una semana atrás, y aparte de los aciertos publicados | Lo anterior a esa semana queda sin medir, y con el tope diario se rehace menos de un día por día: tras una semana apagada pueden no alcanzar los dos días más viejos, y cinco si además se apaga cada noche. Son hasta 300 MB más por día mientras se pone al día, y 56 MB de modelos por cada día rehecho | Rehacer todo después de un viaje de un mes serían 10 GB para una medida, no para avisar a nadie | Con un mes de datos: decidir si lo rehecho entra en la corrección (tormentas.md, D8) |
| T44 | 2026-12-25 | El radar se juzga con 30 días de Piura, y mientras tanto el pronóstico sale solo con satélite y modelos | Si de verdad ayuda, se publica un mes más tarde. Si ayuda poco, 30 días no alcanzan para verlo y se dirá que no suma | Agregarlo sin medir sería más rápido y nadie sabría si empeora. El SENAMHI conserva 58 días de Piura | Con la temporada de lluvias completa, a fines de abril de 2027 |
| T45 | 2026-12-28 | Las tormentas se calculan en Google Cloud Run, en una cuenta del propietario, y su Mac queda de respaldo | Depende de lo que Google da gratis (se usa hasta el 80 %) y de una cuenta con tarjeta: si cambian los límites o el programa se equivoca, se puede cobrar algo. Al llegar a 10 dólares en un mes Google lo detiene, y desde ahí avisa solo la Mac. Una vuelta cortada pierde lo suyo de la cuenta de los aciertos, no el pronóstico | En tres días la Mac hizo 168 vueltas de unas 315, con 5 horas seguidas sin pronóstico nuevo: no alcanza para avisar con 3 horas. En Cloudflare costaba 5 dólares al mes; el propietario eligió lo gratis. Alarma de gasto por correo desde el primer centavo | Si Google cobra más de un dólar en un mes, cambia los límites, o falta más de una vuelta de cada veinte |
