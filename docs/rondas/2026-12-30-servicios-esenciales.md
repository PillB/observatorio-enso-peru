# 2026-12-30 · Combustibles, GLP, gas natural y electricidad, cada uno por su lado

**Pedido.** Que «Servicios esenciales» se pueda abrir y diga qué falta, dónde y por qué, con la fecha de cada dato. Primero las fuentes y su lector; la vista, cuando se acuerde su lugar.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Los cortes de luz y las vías ya se leen. De combustibles y gas solo había un conteo de declaratorias, sin separar el producto. Los precios son de la #501 y la luz en grande, de la #502: no se repiten | Sin prueba: es lectura del código y de las PR abiertas |
| R1 | Meta: por producto, qué emergencia rige, desde cuándo, dónde, por qué y cómo fue cada día. Ninguna fuente pública hallada cuenta grifos sin producto | `test_cada_producto_con_su_emergencia_su_lugar_y_su_causa` |
| R2 | Se leyeron a mano las 25 normas archivadas. Una rige el día después de salir; otra termina una emergencia que la búsqueda no trae; una cubre dos productos y su resumen dice uno | `test_el_gas_natural_dia_por_dia` |
| R3 | Rutas comparadas: filas nuevas (saldrían en pantallas que no las esperan), un archivo aparte (otro vigilante, y menos lecturas al día), armarlo en el navegador (sin historia) o una clave opcional en la fila que ya existe. Se eligió la última: pesa 2 kB y ninguna pantalla cambia | `test_va_en_el_documento_sin_agregar_filas_y_no_sale_en_el_publico` |
| R4 | Equipo rojo: búsqueda caída, 72 horas sin leer, título o texto renombrado, fechas rotas, lugar desconocido, norma anunciada, retroactiva o sin su comienzo | `test_si_una_respuesta_cambia_de_forma_no_se_calla` |
| R5 | El lector, el contrato y su lugar en la corrida | `test_tablero_abasto.py` |
| R6 | Simular la fuente mostró una falla callada en `ext_gobpe`, que usan cinco lectores: si gob.pe renombraba el texto de sus entradas, el MINEM parecía no tener ninguna emergencia. Se corrigió ahí, para los cinco | `test_si_una_respuesta_cambia_de_forma_no_se_calla` |
| R7 | Trece daños a propósito en el código: los trece hacen fallar alguna prueba, y la copia sin tocar pasa. Tres funciones pasaban el techo de 10 y se dividieron | `test_en_setiembre_se_ven_la_de_todo_el_pais_y_la_terminada_un_dia_antes`, entre otras |
| R7, segunda vuelta | Otra revisión halló cinco fallas ciertas: un título roto de una norma detenía el documento entero; una ampliación movía el primer día; la lista y las barras no coincidían; terminar un producto cerraba los dos, y una norma que dejaba de llegar daba cero. La causa común era leer las fechas en dos lugares: ahora salen de uno, `ext_abasto_plazos.py` | `test_la_lista_y_la_serie_dicen_lo_mismo`, `test_una_norma_con_el_titulo_roto_se_llama_como_dice_su_direccion_y_el_documento_sale` |
| R7, la misma falla en otro lugar | «Emergencias abiertas», que ya está publicada, también bajaba si la búsqueda dejaba de traer una norma. La memoria va en `ext_minem` y sirve a las dos | `test_la_busqueda_que_deja_de_traer_normas_nuevas_se_avisa_y_la_cuenta_del_pais_no_baja` |
| R7, daños a propósito | 39 en el código nuevo, con los seis que esa revisión vio pasar sin falla: los 39 hacen fallar alguna prueba | `test_una_nota_sale_desde_su_hora_y_por_catorce_dias`, `test_de_ocho_notas_salen_las_seis_mas_nuevas_y_se_dice_cuantas_no` |
| R7, después de unirla | El registro de la corrida no decía qué se leyó, y la parte pública no lleva este bloque: no había cómo comprobar la primera lectura. Ahora dice en una línea cuántas normas y notas llegaron, qué rige y cuántos días no se saben | `test_el_registro_dice_cuanto_se_leyo_y_que_dias_no_se_saben`, `test_el_registro_no_llama_cero_a_las_notas_que_no_llegaron` |
| R7, el cero callado | Si la primera lista llegaba sin la norma más nueva, el dato decía 0 sin decir por qué, aquí y en «Emergencias abiertas». Rutas comparadas: escribir en el código las normas que debían venir (envejece, y justo cuando la memoria se pierde meses después), poner solo un aviso junto al 0 (quien no lo lea ve un cero) o no dar la cifra hasta tener otra lectura con que comparar. Se eligió la última | `test_la_primera_lista_que_llega_sin_su_norma_mas_nueva_no_dice_cero`, `test_si_la_primera_lista_llega_cortada_o_no_llega_no_se_sabe_y_se_dice_por_que`, `test_una_lista_entera_y_sin_emergencias_es_un_cero_de_verdad`, `test_tras_mas_de_tres_dias_sin_leer_hace_falta_otra_lectura`, `test_si_la_segunda_lectura_falla_la_primera_sigue_sin_confirmar` |
| R8 | Las fuentes, la maqueta y lo que no se pudo comprobar, en `docs/tablero/servicios-esenciales.md` | Sin prueba: es documentación |

## Qué se eligió y qué cuesta

| N.º | Decisión | Qué cuesta |
|---|---|---|
| T910 | Combustibles y GLP dicen «s/d», y no un cero de emergencias | La vista tendrá dos servicios sin número grande |
| T911 | Las emergencias preventivas no cuentan en la serie | Quien quiera verlas las tiene en la lista, no en las barras |
| T912 | Un día sin la norma que empezó la emergencia queda sin dato | La serie del gas natural tiene un hueco de nueve días en diciembre |
| T913 | La causa se reconoce con dos frases conocidas, las cisternas y los puertos cerrados | Otras causas saldrán sin decir hasta agregarlas |
| T914 | De las notas se muestra el título, sin decidir si es escasez | La persona tiene que leerlo |
| T915 | Dos pedidos más a gob.pe en cada corrida | Unos segundos. Si no hay tiempo, se dice qué faltó |
| T916 | Una norma leída se guarda un año, aunque la búsqueda ya no la traiga | Unos 16 kB más en la memoria del robot. Si el MINEM borrara una por error suyo, seguiría contando hasta que otra la termine |
| T917 | Una norma que no se entiende quita los ceros de todos los productos desde ese día | Una norma sin texto que no trata de esto también los quita, hasta que llegue con su texto |
| T918 | El bloque se comprueba contra su contrato antes de ponerlo en el documento | Si no cumple, la corrida sale sin él y el registro dice dónde falló |
| T919 | Sin otra lectura de los tres días anteriores, la cuenta de emergencias dice «s/d» y su motivo | Una hora sin cifra la primera vez, o si el robot pierde su memoria o pasa tres días sin leer. Dos lecturas seguidas con la misma falta no se notan |

**Queda.** Acordar el lugar de la vista. Y una norma que sale un día y rige al siguiente todavía cuenta desde que sale en la cifra «Emergencias abiertas» que ya existe: aquí no se tocó.
