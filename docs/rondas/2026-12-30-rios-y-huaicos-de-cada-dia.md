# 2026-12-30 · Los ríos, los avisos de huaico y las lagunas se guardan cada día

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | En el tablero los ríos y los avisos de huaico no cambian con el periodo, porque nadie guardó lo de antes (T790). El propietario pidió guardarlos cada día desde ya | `test_tablero_altos.py` |
| R1 | Decir cuántos lugares estuvieron altos en el periodo, sin contar dos veces el mismo ni dar por cero lo que no se leyó. Papeles: gestión de desastres, QRE, UX y datos | `test_un_dia_que_no_se_leyo_no_es_un_dia_sin_ninguno` |
| R2 | El robot corre cada hora y lee 141 estaciones, unos 800 distritos y 5 lagunas. Su memoria ya guarda series diarias y pesa 540 kB | `test_en_un_mismo_dia_queda_lo_mas_alto_aunque_despues_baje` |
| R3 | 1: guardar solo el total de cada día (no se puede saber cuántos lugares distintos fueron). 2: una tabla en otra rama. 3: el último día alto de cada lugar (no deja contar otra cosa después). Elegida 4: una cifra por día y por lugar | `test_un_rio_alto_tres_dias_cuenta_una_vez_y_con_su_peor_nivel` |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | `ext_altos.py`, el campo `altos` del contrato y `altosEn` en `periodo-temas.js`. De paso, un departamento con un desaparecido y ningún fallecido salía «<5» debajo de «Fallecidos»: ahora dice «solo desap.» | `un departamento con un desaparecido y ningún fallecido no parece tener menos de 5 fallecidos` |
| R6 | Con el documento del 30 de diciembre y doce días simulados: cumple el contrato, la memoria crece 26 kB y las tarjetas no pasan a otro renglón | `test_los_rios_y_los_avisos_de_huaico_del_periodo_caben_y_van_al_mapa` |
| R6c | Al unir con `main` del 31 de diciembre, la prueba de las claves notó «abasto» y no «minem-normas», que se escondía detrás de «minem». Son las normas del MINEM que la búsqueda ya no trae: sin ellas una emergencia de suministro parecería terminada. Ahora se copian y la lista se compara entera | `test_una_norma_del_minem_que_ya_salio_de_la_busqueda_vuelve_con_la_copia` |
| R6d | La revisión de Mirloct en #582 halló que una parte dañada de la copia se avisaba una vez y se perdía en el guardado siguiente. Ahora queda aparte, en `danadas` | `test_una_parte_danada_se_dice_y_se_sigue_guardando_aparte` |
| R7 | T798, T799, T804 a T809 y T1080 | Ver abajo |
| R6b | Con la caché borrada: 26 fallecidos en vez de 90; con la copia, 90. Los pasos del flujo se corrieron con un repositorio de prueba: crean la rama, la continúan y no la tocan si no se pudo consultar | `test_los_pasos_de_verdad_crean_la_rama_la_continuan_y_no_la_tocan_si_no_se_pudo_consultar` |
| R8 | Las lagunas quedan guardadas y sin número en pantalla. Si el equipo quiere uno, ya hay de dónde sacarlo | `test_las_lagunas_se_anotan_desde_amarillo` |

## Compensaciones

- **T798.** La cuenta empieza el primer día que corra este código. Lo anterior no se puede recuperar, y la tarjeta dice «desde» qué día.
- **T799.** Vive en la memoria del robot, que está en la caché de Actions. Si se pierde, se repone con la copia de `data-tablero`, que tiene seis horas o menos: se puede perder un río que solo estuvo alto en ese rato.
- **T804.** La copia agrega una rama pública y un trabajo con permiso de escritura en `tablero.yml`. Va aparte del que lee internet y tiene el token. La rama solo lleva lo que ya sale en el Tablero o en su fuente, con los grupos de 1 a 4 tapados.
- **T805.** Cuántos casos eran confirmados cada semana no se copia, porque ese número no se publica por semana. Si se pierde la memoria después del 1 de enero, «Confirmados y probables» queda sin el renglón «Hasta hoy».
- **T806.** «Desde ayer» y el ritmo de cada estación tampoco se copian. Vuelven solos al día siguiente.
- **T807.** Con un periodo elegido, la tarjeta cuenta los que llegaron a naranja o rojo, y con «Hoy», los que lo están. Son cifras distintas y no se restan.
- **T808.** Un río que subió y bajó entre dos corridas no queda anotado.
- **T809.** No lleva variación: no hay un periodo anterior completo con que comparar.
- **T1080.** Una parte dañada se guarda aparte y no se arregla sola: alguien tiene que mirarla. El aviso sale en el trabajo `memoria`, una vez.

## La memoria del robot

La revisión del 30 de diciembre preguntó qué pasa si se borra la caché. GitHub la borra a los 7 días sin uso, o antes si el repositorio pasa de su espacio
([documentación](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching)). `tablero.yml` decía que perderla solo cuesta un minuto. No era cierto:

- Un reporte del COEN que ya salió de su carpeta no vuelve. Con los reportes de verdad y Sandia fuera de la carpeta, los fallecidos por huaicos bajaban de 90 a 26, sin ningún aviso.
- Las salas del CDC solo muestran el año en curso. Desde enero, «Desde el 1 nov» habría perdido noviembre y diciembre.

| Camino | Por qué sí o por qué no |
|---|---|
| Solo la caché, como estaba | Pierde en silencio |
| Un artefacto de Actions | Vence a los 90 días, y leer el de otra corrida pide un permiso más en el trabajo que tiene el token |
| La base del Tablero (D1) | Privada, pero pide rutas, tabla y permisos nuevos en el sitio para algo que ya es público |
| Reponerla en un paso del flujo | Funciona. Pide tiempo dentro de los 10 minutos del trabajo que envía, y un paso que falla ahí no aparece en el reporte de la corrida |
| **Una rama, y el robot la lee solo si su memoria no lleva la marca** | Elegida: sana, no pide nada; perdida, la primera corrida ya sale completa; si la copia no llega, abre la incidencia y no se pisa lo guardado |

## Decision red team

1. Un día en que el SENAMHI no responde pasa por un día sin ríos altos. Fixed: `leidos` lo marca y la cifra dice «al menos» (`test_un_dia_que_no_se_leyo_no_es_un_dia_sin_ninguno`).
2. Un día sin ningún aviso de huaico parece no leído. Fixed: lo dice la fila del país (`test_sin_ningun_aviso_de_huaico_el_dia_si_se_leyo_y_si_la_fuente_cayo_no`).
3. Un nombre de departamento raro detiene todo. Fixed: cuenta en el país y no se ubica (`test_un_lugar_sin_departamento_reconocido_cuenta_en_el_pais_y_no_se_ubica`).
4. Un error al anotar deja al Tablero sin documento. Fixed: el documento sale y el evento lo dice (`test_si_no_se_puede_anotar_el_documento_sale_igual_y_se_dice`).
5. La memoria crece sin límite. Does not apply: es una letra por lugar y por día, unos 150 kB en toda la temporada.
6. El documento viejo no trae `altos`. Fixed: la tarjeta sigue con «Hoy» (`si el robot todavía no los anotó…`).
7. La caché se borra y bajan los fallecidos. Fixed: `ext_respaldo` repone lo que ninguna fuente vuelve a publicar
   (`test_un_reporte_del_coen_que_ya_salio_de_su_carpeta_no_baja_los_fallecidos`).
8. En enero, sin caché, se pierden noviembre y diciembre. Fixed: van en la copia (`test_en_enero_la_sala_ya_no_da_diciembre_y_la_copia_lo_devuelve`).
9. La copia tampoco llega, y una memoria casi vacía pisa la buena. Fixed: sin la marca no se guarda, y se avisa en cada corrida (`test_si_la_copia_no_llega_se_dice_en_cada_corrida_desde_la_primera_y_no_se_guarda_nada`).
10. GitHub responde por un rato que la rama no existe. Fixed: se junta con ella, no se pisa (`test_si_github_dijo_que_no_existia_y_si_existia_la_copia_se_junta_y_no_se_pisa`).
11. Al juntar, un hueco de días sin leer pasa por días sin nada. Fixed: los ríos dicen «al menos», y las notas empiezan de nuevo (`test_las_notas_se_juntan_solo_si_no_queda_un_hueco`).
12. Mañana alguien agrega otra memoria que no se puede recuperar. Fixed: cada clave tiene que copiarse o decir por qué no (`test_todo_lo_que_el_robot_recuerda_se_copia_o_se_sabe_por_que_no`).
13. Una rama pública muestra a un grupo de 1 a 4 personas. Fixed: se tapan antes de anotarlos (`test_la_copia_que_va_a_una_rama_publica_no_lleva_a_grupos_de_menos_de_cinco_personas`).
14. La lista de lo que no se copia usa el comienzo del nombre, y una clave nueva pasa sin que nadie la mire. Fixed: compara el nombre entero (`test_todo_lo_que_el_robot_recuerda_se_copia_o_se_sabe_por_que_no`).
15. Una parte dañada sale de la copia sin que nadie lo note. Fixed: se guarda en `danadas` hasta que alguien la arregle (`test_una_parte_danada_se_dice_y_se_sigue_guardando_aparte`).

## Mutaciones

Hechas a mano en una copia. La tercera no la notaba ninguna prueba: el nivel bajaba a cero, que no se escribe. Ahora baja a naranja.

| Mutación | Prueba que falla |
|---|---|
| Un río cuenta cada día que estuvo alto | `test_un_rio_alto_tres_dias_cuenta_una_vez_y_con_su_peor_nivel` |
| La semana tiene ocho días | `test_la_semana_son_siete_dias_y_el_octavo_ya_no_entra` |
| Del día queda lo último, y no lo más alto | `test_en_un_mismo_dia_queda_lo_mas_alto_aunque_despues_baje` |
| Un día sin leer cuenta como leído | `test_un_dia_que_no_se_leyo_no_es_un_dia_sin_ninguno` |
| Un día sin avisos cuenta como no leído | `test_sin_ningun_aviso_de_huaico_el_dia_si_se_leyo_y_si_la_fuente_cayo_no` |
| Las lagunas, desde naranja | `test_las_lagunas_se_anotan_desde_amarillo` |
| Entra un departamento que no existe | `test_un_lugar_sin_departamento_reconocido_cuenta_en_el_pais_y_no_se_ubica` |
| El error al anotar detiene el documento | `test_si_no_se_puede_anotar_el_documento_sale_igual_y_se_dice` |
| La pantalla no mira `altos`, o no dice «al menos» | `los ríos cuentan los que llegaron a naranja en el periodo…` |
| El desaparecido sale «<5» | `un departamento con un desaparecido y ningún fallecido…` |
| La copia reemplaza a lo leído después | `test_cuando_por_fin_llega_se_junta_con_lo_leido_en_esas_horas` |
| Las notas se suman aunque quede un hueco | `test_las_notas_se_juntan_solo_si_no_queda_un_hueco` |
| Los días de los ríos no se alinean | `test_los_rios_altos_de_antes_y_de_despues_de_la_perdida_se_juntan_dia_por_dia` |
| Una copia dañada vale como vacía | `test_una_copia_danada_es_una_memoria_perdida_y_no_una_vacia` |
| Se guarda sin la marca, o se pisa la copia que GitHub negó | `test_si_la_copia_no_llega…`, `test_si_github_dijo_que_no_existia…` |
| Las semanas no van en la copia | `test_en_enero_la_sala_ya_no_da_diciembre_y_la_copia_lo_devuelve` |
| Se repone después de leer las fuentes | `test_la_corrida_de_verdad_repone_antes_de_leer_y_abre_la_incidencia` |
| Las normas del MINEM no van en la copia | `test_una_norma_del_minem_que_ya_salio_de_la_busqueda_vuelve_con_la_copia` y la de las claves |
| Una rama que no se pudo consultar pasa por nueva | `test_los_pasos_de_verdad_crean_la_rama…` |
| La parte dañada no se guarda, o una nota sin su fecha pasa por sana | `test_una_parte_danada_se_dice_y_se_sigue_guardando_aparte` |
