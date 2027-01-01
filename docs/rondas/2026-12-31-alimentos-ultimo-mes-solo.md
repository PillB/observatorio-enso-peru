# «Último mes» de Alimentos se renueva solo

Los precios de `precios.json` vencen el 7 de enero, y con el primer precio de enero la página dejaba de dibujarse. El equipo que lleva «Alimentos cada 15 minutos» pidió una fuente más de su trabajo, y no otro
sistema. Guía: `docs/tablero/alimentos-mes.md`. Va encima de #580.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El dato se preparaba fuera del repositorio y los textos decían «diciembre» y «noviembre» a mano: son dos causas, y arreglar una sola deja la otra | `test_los_dos_cuadros_del_siea_salen_de_una_sola_bajada_y_una_sola_pregunta` |
| R1 | Terminado: el robot deja `precios.json`, la página dice el mes de sus precios, y en enero sigue viéndose algo cierto desde el primer día | `test_en_los_primeros_dias_de_enero_sigue_diciembre_completo_y_no_sale_atrasado` |
| R2 | Las mismas filas del SIEA que ya se bajan alcanzan, también para carnes, leche y pescado. Falta solo el origen por departamento: tres consultas cortas | `test_el_origen_se_pide_hasta_el_ultimo_dia_inclusive` |
| R3 | Tres reglas para el mes nuevo comparadas en la guía. Queda diez días y tres de cada cuatro ciudades | `test_enero_entra_cuando_ya_tiene_dias_y_ciudades` |
| R4 | Revisión en contra, abajo | `test_un_dia_que_un_mercado_no_mando_no_cuenta_como_dia_flojo` |
| R5 | La cuenta sin red (`alimentos_mes.py`), una fuente más en `alimentos_refresca.py` y el mes en `alimentos-periodos.js` | `test_si_solo_falla_el_cuadro_del_mes_los_otros_periodos_se_renuevan_igual` |
| R6 | La papa sumada a mano, fila por fila; la llegada a Lima, con la suma de cada día leída aparte | `test_el_precio_de_la_papa_y_su_cambio_salen_iguales_sumando_las_filas_a_mano` |
| R7 | La página entera con precios de enero: no queda un «noviembre» del mes anterior. En el navegador, los tamaños de siempre | `tablero-alimentos.test.mjs` |
| R8 | Una corrida real del 31 de diciembre: 11 segundos, 26 alimentos, precios al 30 e ingreso al 29. Sigue a mano la producción, que la página fecha | `test_lo_que_no_sale_del_siea_queda_con_su_fecha` |
| R8, después de la CI | `browser` falló en Dengue y no en Alimentos. La prueba tomaba el aviso «Cargando…» por la página lista: con el equipo lleno, miraba antes de tiempo. Con la lista demorada 1,5 s falla siempre; ahora se espera lo que se va a mirar | `test_si_la_lista_tarda_las_pruebas_la_esperan` |

## Revisión en contra

| Qué puede salir mal | Qué se hizo |
|---|---|
| Que enero compare dos días contra un mes | Fixed: hasta tener días y ciudades sigue diciembre, completo, y se dice |
| Que un mercado que mandó una parte parezca escasez | Fixed: se corta en el último día completo de todos. Es lo que falló en huevos, leche, fideos y plátano |
| Que deje de reportarse una variedad cara y parezca una baja | Fixed: se comparan las variedades con precio en los dos meses |
| Que marzo se compare con un 31 de febrero | Fixed: el tramo anterior termina con su mes |
| Que esta fuente falle y se lleve a las otras | Fixed: es una fuente aparte, con su falla y su último dato bueno |
| Que se cambie la cuenta y la copia del sitio quede con la anterior | Fixed: `test_el_cuadro_publicado_es_el_que_da_el_programa` |
| Que el corte de «crítico» ya no se contraste con el SISAP | Trade-off T1511 |

## Mutaciones

Cada una se aplicó sola y se deshizo; todas hicieron fallar una prueba.

| Cambio | Prueba que falla |
|---|---|
| El corte de Lima toma el último día, completo o no | `test_un_alimento_en_riesgo_sube_y_llega_menos_y_dice_de_donde` |
| El mes nuevo entra sin mirar las ciudades | `test_diez_dias_no_bastan_si_reportaron_pocas_ciudades` |
| El mes nuevo entra el día 1 | `test_diez_dias_no_bastan_si_reportaron_pocas_ciudades` |
| El mes anterior en Lima va completo y no los mismos días | `test_un_alimento_en_riesgo_sube_y_llega_menos_y_dice_de_donde` |
| El tramo anterior se pasa del fin de su mes | `test_un_mes_mas_corto_no_se_pasa_al_siguiente` |
| El cambio se da con un solo día | `test_un_departamento_sin_costo_dice_por_que` |
| La leche pesa un kilo por lata | `test_el_cuadro_publicado_es_el_que_da_el_programa` |
| Un cuadro de un mes cerrado vence a los 10 días | `test_en_los_primeros_dias_de_enero_sigue_diciembre_completo_y_no_sale_atrasado` |
| El origen se pide sin su último día | `test_el_origen_se_pide_hasta_el_ultimo_dia_inclusive` |
| Cada cuadro baja sus propias filas | `test_los_dos_cuadros_del_siea_salen_de_una_sola_bajada_y_una_sola_pregunta` |
| El mes anterior siempre es noviembre | `tablero-alimentos.test.mjs` |
| Se aceptan fuentes de meses distintos | `tablero-alimentos.test.mjs` |

## Trade-offs

| ID | Decisión | Alternativa | Costo |
|---|---|---|---|
| T1511 | Todo sale del SIEA; se quita el aviso «en el límite» | Leer también el SISAP | Lambayeque y Pasco ya no dicen que otra fuente los deja en +9,5 %. El SISAP no responde desde GitHub |
| T1512 | El mes nuevo espera diez días y 3 de cada 4 ciudades | Cambiar el día 1 | Hasta mediados de mes, «Último mes» no dice nada del que corre. «Semana» y «Hoy», sí |
| T1513 | La producción y el consumo siguen a mano, con su fecha | Otro lector para el tablero de producción | Cuando salga noviembre hay que copiarlo. Con más de 100 días la página dice «Atrasado» |
| T1514 | Una muestra de 145 kB con las filas verdaderas de dos meses | Filas inventadas | Pesa más. A cambio, la prueba rehace el país entero y no un caso cómodo |
