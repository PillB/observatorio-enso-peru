# 2026-12-30 · Dos semanas mirando fuentes nuevas antes de usarlas

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El catálogo del SENAMHI (copia de `data-peru`) tiene 1.140 capas. Varias servirían al tablero: caminos departamentales y vecinales expuestos, pronóstico de ríos, rayos. Nadie las ha visto contestar. Las de centros poblados y colegios ya se leen cada hora, solo para el total | `test_el_plan_son_trece_candidatas_cinco_de_hoy_y_catorce_dias` |
| R1 | Meta: saber en 14 días si cada una es tan buena como la de hoy, con criterios escritos antes. Listo cuando el flujo mida, compare y dé un veredicto sin cambiar el sitio. No empieza hasta fusionar | `test_cada_candidata_dice_antes_de_empezar_que_se_le_pide_y_con_quien_se_compara` |
| R2 | Los umbrales de fuego salen de 136 copias de NOAA-20 en `data-archive`: edad mediana de 6,5 horas y nueve de cada diez bajo 9,8. El reloj sale de las 87 corridas de `tablero.yml` del 24 al 30 de diciembre: el horario de GitHub cumplió de 4 a 8 turnos al día de 96, y Cloudflare pide una lectura cada hora y media | `test_la_mueve_el_final_de_cada_lectura_del_tablero` |
| R3 | Dónde correr: la app de Claude, que gastaría el uso del propietario en más de 300 corridas y cuya red no llega al SENAMHI; el equipo del Perú, que hoy trabaja de noche y pediría instalar algo; GitHub Actions, sin costo y con acceso ya probado a tres de los servidores. Elegida: Actions. Cada corrida mide esta hora y la siguiente: con las corridas del 29 y el 30, cubre las 24 horas; con una sola ronda, 19 | `test_cada_corrida_mide_esta_hora_y_la_siguiente` |
| R4 | Siete formas de fallar, abajo | Abajo |
| R5 | `enso/vigilancia.py` (lee, compara y juzga, sin red), `tools/vigila_fuentes.py` (pide y guarda), el flujo y la rama `data-vigilancia` | `test_cada_fila_dice_si_contesto_la_fecha_las_filas_el_peso_y_la_diferencia_con_la_de_hoy`, `test_la_primera_hora_crea_la_rama_la_segunda_sigue_su_cuenta_y_la_repetida_no_agrega_nada` |
| R6 | 96 cambios puestos a propósito, uno por uno: las pruebas notaron los 96. En la primera vuelta se escaparon seis: tres eran código de más, que se quitó, y tres pedían una prueba mejor | `test_la_diferencia_con_la_de_hoy_se_mide_en_puntos`, `test_una_ronda_por_hora_y_un_archivo_por_dia` |
| R7 | Si una fuente cambia de forma, se cae o escribe algo raro, su fila lo dice y las demás se miden igual. Si el flujo deja de correr un día, `watchdog.yml` abre un issue | `test_un_fallo_se_anota_sin_inventar_datos_y_no_detiene_la_fuente`, `test_un_texto_que_utf8_no_puede_escribir_no_pierde_la_ronda` |
| R7b | Una revisión independiente encontró que una fecha del futuro, o una hora en UTC sin zona, daba por buena a una fuente atrasada; que un «no» de una fuente de hoy dejaba a sus candidatas sin veredicto sin avisar; que un fallo en la segunda ronda perdía la primera; y que se publicaba la respuesta entera de cada capa. Todo corregido antes de empezar | `test_una_hora_sin_zona_se_juzga_de_las_dos_maneras_hasta_saber_cual_es`, `test_si_una_fuente_dice_que_no_la_corrida_sale_mal_ese_dia`, `test_un_json_con_miles_de_niveles_no_pierde_la_ronda`, `test_la_muestra_dice_los_campos_y_las_fechas_pero_no_los_demas_valores` |
| R8 | Ninguna candidata se probó en vivo: la red donde se escribió esto no llega al SENAMHI, al USGS ni a la NASA, y los mapas del MTC y de Provías cortaron la conexión. Todo se probó con respuestas guardadas de las fuentes de hoy. La primera ronda se mira a mano. Lo que mirar está en `docs/vigilancia-fuentes.md` | Sin prueba: es un informe |

## Decision red team

Decisión: medir desde GitHub Actions, una ronda por hora durante 14 días, con criterios fijos y sin tocar el sitio.

1. Una fuente nos niega el paso y el robot insiste cada hora. Fixed: un «no autorizado», una verificación antirobots o un rechazo también desde el Perú la detienen para siempre, y a la que rechaza solo a la nube se le pide una vez al día, `test_un_no_definitivo_termina_la_vigilancia_de_esa_fuente_y_queda_anotado`, `test_si_tambien_rechaza_desde_el_peru_se_detiene`, `test_una_verificacion_antirobots_detiene_todo_lo_de_ese_servidor`.
2. Los pedidos molestan al SENAMHI, del que depende el sitio. Fixed: 13 por hora, uno por segundo como mucho y sin reintentos, `test_al_senamhi_se_le_deja_un_segundo_entre_pedidos`, `test_un_fallo_no_se_reintenta`.
3. Los criterios se acomodan al ver los resultados. Fixed: están en `data/vigilancia/fuentes.json` desde antes, y una fuente que falla junto con la de hoy también se juzga por su propia cuenta, `test_una_fuente_que_falla_tanto_como_la_de_hoy_no_es_peor_que_ella_pero_igual_necesita_95_de_cada_100`.
4. Un nombre de capa o una dirección están mal y al final parece que la fuente es mala. Trade-off T893: se mira la primera ronda.
5. Una fuente con la fecha mal escrita sale «como la de hoy». Fixed: cada techo de edad o de atraso tiene su piso, `test_un_techo_de_edad_o_de_atraso_lleva_su_piso`.
6. Las corridas ocupan una máquina de GitHub mientras esperan la hora siguiente. Trade-off T894.
7. Una fuente de hoy dice que no por un momento y sus candidatas se quedan sin comparación. Fixed: se le vuelve a pedir al día siguiente, `test_a_la_que_rechaza_se_le_pide_una_vez_al_dia_y_si_contesta_vuelve_a_cada_hora`.
8. Un 403 a la nube se toma por un «no» de la fuente, como pasó con OSINERGMIN. Fixed: queda «falta probar desde el Perú», `test_un_rechazo_visto_solo_desde_la_nube_no_termina_la_vigilancia`.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T893 | 2026-12-30 | Se empieza sin haber visto contestar a ninguna candidata en vivo | Un error en la lista gasta horas de la vigilancia | Los nombres de las capas salen del catálogo oficial, y solo la dirección de NOAA-21 se dedujo | Con la primera ronda |
| T894 | 2026-12-30 | Cada corrida espera hasta la hora siguiente para medir dos veces | Una de las 20 máquinas gratuitas queda ocupada buena parte del día, 14 días | Sin esa espera se miden 19 de las 24 horas; pedirle el turno a Cloudflare exige instalar allí una versión nueva | Si los otros flujos esperan en cola |
| T895 | 2026-12-31 | A una fuente que rechaza a la nube se le pide una vez al día, y no cada hora | Un 403 pasajero cuesta un día de mediciones, también a las candidatas que se comparan con ella | Una vez al día basta para saber si fue pasajero sin insistirle cada hora a quien dijo que no; quedan 13 días y se piden 250 rondas | Si una fuente pierde más de tres días |
| T896 | 2026-12-31 | La prueba desde el Perú la hace una persona y se escribe a mano | Si nadie la hace, la fuente termina en «falta probar desde el Perú» | La computadora del Perú es del propietario y no recibe tareas nuevas sin su permiso; las corridas salen mal el primer día para que alguien lo vea | Con cada fuente que rechace |
