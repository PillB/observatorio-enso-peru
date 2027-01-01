# 2027-01-01 · El desvío que Provías escribe para cada vía cortada

**Pedido.** Cada vía nacional cortada tiene en el mapa de Provías una ficha con un campo para la ruta alterna. Preparar que el recolector del Perú
lo lea cada noche, robusto, con los casos raros listados antes de escribir el lector y con un aviso si deja de leerse.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Lo que ya había: la lista de puntos del mapa, que el recolector baja desde #584. Una muestra leída en el Perú el 1 de enero a las 11:01: las dos listas del mapa y una ficha, que dice «NO SE CUENTA» | Sin prueba: es una lectura |
| R1 | Meta: saber qué escribió Provías para cada cierre, y con qué fecha, sin decir nunca que una ruta está abierta. Papeles: SEC, DOM | `test_lo_que_no_es_claro_queda_dudoso_y_con_su_texto` |
| R2 | Casos raros, abajo: escritos antes que el lector | Las pruebas que se nombran |
| R3 | `python/enso/desvios_escritos.py`: las dos listas, las fichas y el resumen. Con la muestra: 24 cierres, 1 que solo está en el panel, ninguno ilegible | `test_cada_cierre_se_pide_una_vez_con_pausa_y_solo_sale_lo_que_hace_falta` |
| R4 | El recolector lo corre después del SINADEF y sube solo el resumen. El kit pasa a 8 | `test_el_recolector_publica_el_resumen_con_su_propia_direccion`, `test_el_kit_que_lo_lee_es_el_de_este_cambio` |
| R5 | El aviso `relay-desvios-missing` | `test_se_avisa_cuando_deja_de_leerse_y_no_antes` |
| R6 | 65 errores puestos a propósito, uno por vez: las pruebas detuvieron 64. El otro solo quita un límite de velocidad y da el mismo resultado | Sin prueba: es una medición |
| R7 | En `vias_puntos.py`, un punto repetido con dos estados se quedaba con el último. Ahora vale el que dice que no se pasa | `test_el_mismo_numero_repetido_es_un_cierre_y_vale_el_que_dice_que_no_se_pasa` |
| R8 | La guía del equipo (`docs/servidor-peru.md`), el aviso en `docs/operaciones.md` y el módulo en `docs/arquitectura.md` | Sin prueba: es documentación |

## Casos raros

| Caso | Qué pasa | Prueba |
|---|---|---|
| «No se cuenta», con sus variantes y errores de tecleo | `no-hay` | `test_las_maneras_de_decir_que_no_hay` |
| «Se cuenta con ruta», que se parece a lo anterior y dice lo contrario; «PE-34 (cerrada)»; «por confirmar» | `dudoso`, con su texto | `test_lo_que_no_es_claro_queda_dudoso_y_con_su_texto` |
| El campo vacío, «N/A» o un guion | `sin-dato`: no es decir que no hay | `test_un_campo_vacio_no_es_decir_que_no_hay` |
| El campo dice que no hay y el relato de la ficha habla de un pase | `no-hay` con `otra_mencion`, sin copiar el relato | `test_si_el_relato_habla_de_un_desvio_no_se_puede_afirmar_que_no_hay` |
| Teléfonos, correos, enlaces y nombres de personas | Se retiran antes de guardar | `test_ningun_dato_de_contacto_llega_a_la_rama_publica` |
| Texto de varios MB, con etiquetas o con letras invisibles | Se limpia y se corta, y lo dice | `test_un_texto_larguisimo_o_raro_se_corta_y_lo_dice` |
| Fecha vieja, futura o imposible | `antiguo`, o sin fecha | `test_la_fecha_de_provias_va_con_el_texto_y_una_imposible_no_se_inventa` |
| La ficha llega vacía, es de otra emergencia, es una página web o ya no trae el campo | Falla con su motivo; no se lee como «no hay» | `test_una_ficha_que_no_sirve_no_se_lee_como_que_no_hay_desvio` |
| Las dos listas no coinciden en el estado | Vale el peor | `test_entre_las_dos_listas_vale_el_peor_estado` |
| Emergencias de 2023 que siguen en el panel y no en el mapa | No son cierres de hoy; se cuentan | `test_lo_que_el_mapa_ya_no_dibuja_no_es_un_cierre_de_hoy_pero_se_cuenta` |
| El mismo lugar con dos números | Se leen los dos y uno apunta al otro | `test_el_mismo_lugar_con_dos_numeros_se_lee_dos_veces_y_se_dice` |
| Falta una lista, llega corta o no se parecen | No se pide ninguna ficha y vale el resumen de ayer | `test_sin_las_dos_listas_no_se_dice_nada_y_no_se_pide_ninguna_ficha` |
| La corrida ya pidió la lista del mapa, con o sin éxito | No se pide otra vez. Lo vio la integración continua: si fallaba, se pedía dos veces | `test_la_lista_del_mapa_que_la_corrida_ya_bajo_no_se_pide_otra_vez`, `test_registry_sources_are_fetched_once_and_enfen_pdfs_are_followed` |
| Un cierre termina | Sale, con su texto | `test_un_cierre_que_termina_sale_con_su_texto` |
| Un número pasa a otra vía | No hereda el texto | `test_un_numero_que_paso_a_otra_via_no_hereda_el_desvio` |
| Una noche sin cierres | Resumen vacío y completo | `test_una_noche_sin_cierres_es_un_resumen_vacio_y_completo` |
| El servidor se niega | Un pedido y no más; vale lo de ayer con su fecha | `test_si_el_servidor_se_niega_no_se_insiste_y_vale_lo_de_ayer` |
| Fallan tres seguidas, o varias sueltas | Se corta, o se da por incompleta | `test_tres_fallas_seguidas_cortan_y_una_suelta_no`, `test_varias_fallas_sueltas_si_dejan_la_lectura_incompleta` |
| Unas fichas fallan todas las noches | Van al final: no detienen a las demás | `test_las_que_fallan_siempre_no_detienen_a_las_demas` |
| Cientos de cierres en una noche | 80 por noche, por turnos | `test_con_cientos_de_cierres_hay_un_tope_y_todos_tienen_su_noche` |
| La corrida se queda sin tiempo a la mitad | Queda lo leído y al otro día sigue por las que faltan | `test_si_se_acaba_el_plazo_queda_lo_leido_y_al_otro_dia_sigue` |
| Una lectura de hace más de una semana, o con fecha del futuro | Deja de valer | `test_lo_que_no_se_vuelve_a_leer_en_una_semana_deja_de_valer` |
| El resumen publicado está roto | Se empieza de nuevo | `test_un_resumen_anterior_roto_no_cuesta_la_noche` |
| Un error que nadie previó | No cuesta las demás fuentes | `test_un_error_inesperado_no_cuesta_las_demas_fuentes_ni_se_cuenta` |
| Provías no responde en toda la noche | Se conserva el resumen de ayer, hasta 72 horas | `test_dos_noches_enteras_la_segunda_sin_las_listas_conserva_el_resumen_de_ayer` |
| Se quiere apagar | Con quitar del registro la lista del mapa | `test_se_apaga_desde_el_registro_sin_tocar_el_equipo` |

## Rutas comparadas

| Ruta | Qué da | Decisión |
|---|---|---|
| El campo `RutasAlt` de cada ficha | Lo que Provías escribió, con la fecha de la ficha | **Elegida** |
| La capa de rutas alternas del fenómeno El Niño | Falla en el propio servidor de Provías | No se pide |
| `serviciosgeo.mtc.gob.pe` | Un cortafuegos la cierra | No se pide |
| El detalle de cada evento del MTC | Trae nombres y correos de funcionarios | No se pide |
| Guardar la ficha entera | Más datos, con contratistas y relatos en una rama pública | No: solo el campo y la fecha |

## Trade-offs

- **T1970.** Con una sola de las dos listas no se dice nada esa noche, aunque alcanzaría para pedir fichas: cada una sola da cierres de más o de menos.
- **T1971.** Ante la duda, `dudoso`. Habrá rutas de verdad en esa clase, porque un falso «hay desvío» hace más daño que uno por revisar.
- **T1972.** Junto a un teléfono, un correo o un cargo se retira todo lo que hay entre comas, y a veces se va el nombre de un lugar, como «Cap.
  Quiñones». Un nombre propio suelto, sin cargo ni teléfono, no se reconoce y se queda.
- **T1973.** La fecha es la de la ficha entera. Provías no da la del campo, que puede ser más vieja.
- **T1974.** Los topes salen de una sola muestra: 80 fichas por noche, 7 días para `antiguo` y 7 para conservar una lectura. Solo se vio el campo
  de una ficha; las demás formas de escribirlo son supuestas.
- **T1975.** Se lee una vez por noche. Un corte o un cambio de la mañana llega al día siguiente.
- **T1976.** Ninguna página lo muestra, y el lugar se decide aparte.

**Queda.** Leer el primer resumen que suba el equipo con el kit 8 y ajustar las clases con los textos de verdad, y que alguien distinto de quien lo
escribió lo revise (SEC, DOM).
