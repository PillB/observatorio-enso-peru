# 2026-12-30 · Camas ocupadas en porcentaje, y el dengue de 2026 y desde noviembre

Nuestro equipo revisó «Cómo amaneció» durante el día, sobre una vista de prueba con datos del 30 de diciembre, y la aprobó esa tarde. Pidió cuatro cosas para
Enfermedades y Sistema sanitario: el dengue con todos sus casos (confirmados y probables) en dos cuentas, qué porcentaje de las camas está ocupado, menos enfermedades en la
tarjeta y menos texto en cada número. También pidió que ningún texto se escriba encima de otro.

| Lo que se comprobó | Resultado |
|---|---|
| Dengue de 2026, sala del CDC leída el 30 de diciembre | 136 888 confirmados + 79 853 probables = 216 741; 531 fallecidos |
| Dengue desde el 1 de noviembre | 60 262 + 70 350 = 130 612; 424 fallecidos |
| Últimas cuatro semanas, y última semana | 35 673 + 34 598 = 70 271; 9337 + 12 230 = 21 567 |
| Casos en 4 semanas cerradas contra las 4 anteriores | 70 271 (15 nov–12 dic) contra 35 357 (18 oct–14 nov): +99 % |
| Camas ocupadas en el país, panel del MINSA, corte de las 16:20 | 11 637 de 15 897: 73 % |
| Departamento y región natural con más | Tacna, 180 de 189: 95 %; costa, 7432 de 9576: 78 % |

La primera versión de este cambio, de esa mañana, daba el porcentaje de camas libres. El equipo pidió el de ocupadas y eso es lo que queda.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se releyó la sala del CDC y se sumaron las camas por hospital, por departamento y por región | Las cifras de arriba |
| R1 | Meta: que cada cifra se entienda con su nombre y una línea, y que lo demás esté al tocarla. Roles: DOM, QRE | Las de R5 a R7 |
| R2 | El robot ya leía las camas ocupadas y las del total: faltaba dividir. De la sala del CDC faltaban los confirmados del año y los de cada semana | `test_la_ocupacion_sale_de_las_mismas_camas_que_las_libres`, `test_cada_semana_lleva_sus_confirmados_y_juntas_dan_el_total` |
| R3 | Región con más camas ocupadas: política, sanitaria o natural. **Elegida:** natural, por la capital de cada departamento. Lima por dirección de salud va en la ventana | `camas: qué parte está ocupada, dónde más y en qué región` |
| R4 | Ocho objeciones, abajo | Abajo |
| R5 | Dengue: 2026 y desde noviembre, con confirmados, probables y fallecidos de esos mismos días. En «Último mes» y «Última semana», los de esas semanas | `dengue: 2026 y desde noviembre, cada uno con sus confirmados`, `por mes y por semana, los confirmados salen de las mismas semanas` |
| R5 | Camas ocupadas: el país, el departamento con más y la región con más, siempre las de ahora | `camas: qué parte está ocupada, dónde más y en qué región`, `el color de las camas es el del departamento que se muestra` |
| R5 | Leptospirosis, neumonía, diarrea y las dos cifras de camas para dengue pasan a lo que se ve al abrir su tema | `la leptospirosis, la neumonía y la diarrea van solo en el detalle` |
| R6 | Cada número lleva una sola línea corta. Fuente, corte, fechas y cambios se leen al tocarlo | `la afectación se lee al tocar los fallecidos`, `un número avisa que es un mínimo o que todavía puede subir` |
| R7 | Se miden las letras en cuatro tamaños y cuatro periodos, y qué tapa el recuadro que se abre | `test_ningun_texto_se_escribe_encima_de_otro`, `test_el_recuadro_no_tapa_un_titulo_ni_una_cifra`, `test_la_medida_ve_un_texto_encimado_y_un_recuadro_que_tapa` |
| R7 | Después de la revisión: los porcentajes de confirmados y probables salen de la tarjeta y siguen en la ventana. En su lugar, el dengue desde noviembre dice cuánto cambiaron sus casos en 4 semanas cerradas, con flecha y signo; si no se puede comparar, lo dice | Las seis de `tablero-cuatro-semanas.test.mjs`, `test_el_cambio_de_4_semanas_no_pisa_nada_ni_agranda_la_tarjeta` |
| R7 | Al unir #502 y #508: la luz lleva los cortes que siguen sin retorno en su única línea, y «Hoy» va delante del nombre solo si esa línea no dice ya de cuándo es. El porqué de un dato atrasado y el cambio sin contar una falla se leen en su ventana | `un número que solo se sabe hoy lo dice en un periodo, y con «Hoy» no`, `test_la_ventana_de_la_luz_dice_por_que_no_es_de_hoy`, `test_en_una_pantalla_alta_los_renglones_tambien_dicen_cuanto_cambio` |
| R7 | Después de la revisión del PR, el 31: el corte de la tarjeta es el último día que suma, no el del informe, y una semana atrasada lo dice | «si la semana en curso ya se suma, los dos dicen el mismo día» y las demás de `tablero-dengue-cortes.test.mjs` |
| R7 | También del 31: con 1 a 4 confirmados en la semana en curso, ningún total publicado los deja saber restando | `test_restando_no_se_sabe_cuantos_confirmados_tuvo_la_semana_que_se_calla`, `test_en_enero_tampoco_se_sabe_restando_del_anio` |
| R7 | También del 31: si faltan los fallecidos de los días de una tarjeta, dice «s/d» en vez de dar los de otros días | «los fallecidos de todo el año no pasan por los de otros días» |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

1. ¿Un brote de leptospirosis o de diarrea después de una inundación pasaría sin verse? En la tarjeta, sí: es lo que se paga. Mitigado: la ventana del color dice «No cuentan en
   este color: van solo en el detalle», con el color de cada una y en cuántos departamentos está en rojo. Al abrir el tema se ven enteras.
2. ¿Y si quedaran en la cuenta pero no en la tarjeta? Rejected: el tema podría ponerse rojo por algo que nadie ve.
3. ¿El color de las camas puede contradecir a su cifra? Fixed: el país estaba en verde al lado de «95 % en Tacna». El color de esa tarjeta es el de Tacna, y el del país el suyo.
4. ¿Promediar los porcentajes de los departamentos? Rejected: Tacna, con 189 camas, pesaría igual que Lima, con unas 6000. Se suman las camas y después se divide.
5. ¿Se lee como todas las camas del país? Son las del MINSA y de los gobiernos regionales que declararon ese día; EsSalud y las clínicas no están. La ventana lo dice. Accepted.
6. ¿Los confirmados pueden acompañar a un total de otros días? Fixed: solo salen si las dos lecturas son del mismo corte y suman la cifra que se muestra.
7. ¿Restando se sabría de 1 a 4 personas? Fixed: si los confirmados o los probables de una semana son de 1 a 4, esa semana va vacía. Faltaba la semana en curso: el total menos las que se
   ven la daba. Ese día no sale el total de confirmados (T1055). Las muertes de leptospirosis desde noviembre no se
   publican, porque casi todas sus semanas son de 1 a 4.
8. ¿Quitar el renglón «En rojo:» esconde algo? El equipo lo pidió: repetía lo que ya dice el color. Mitigado: qué manda el color va al lado del título, y la lista entera al tocarlo.

| N.º | Decisión | Lo que se paga |
|---|---|---|
| T880 | Leptospirosis, neumonía y diarrea van solo en el detalle: ni número, ni color del tema. La leptospirosis sigue sumando en «Dónde coinciden» | Un alza no se ve sin abrir el tema o su color |
| T881 | El mapa «Dónde coinciden» deja de contar la diarrea; la neumonía ya no contaba, porque solo se sabe del país | Un departamento con solo diarrea en rojo sale más claro que antes |
| T882 | Las camas van como porcentaje ocupado, con redondeo normal, y son siempre las de ahora. Hacia abajo, 77,6 % se leía 77 %: menos presión de la que hay. Si queda una cama libre no dice 100 % | 84,6 % se lee 85 % y su color, que mira la cifra entera, todavía no cambia; elegir un periodo no las cambia |
| T883 | Las camas para dengue salen de la tarjeta y del color, y quedan al abrir el tema. Su ocupación sigue sumando en «Dónde coinciden» | La falta de camas para dengue no pone rojo el tema |
| T884 | Cada departamento cuenta entero en la región natural de su capital | Piura cuenta en la costa aunque tenga sierra |
| T885 | Una sola línea corta por número; «En rojo:» sale de las tarjetas | Para saber la fuente o el corte hay que tocar. En la sala, donde nadie toca, un rojo que es solo de algunos departamentos se ve en el mapa y no en la tarjeta |
| T886 | En una pantalla angosta, el recuadro se abre solo al tocar, y no al pasar por encima | Con la letra muy grande hace falta un toque más |
| T887 | Cada acumulado de dengue dice hasta qué lectura llega, y el de noviembre, que es parte del año: «Acumulado 2026 al 30 dic» y «1 nov–30 dic, parte de 2026». En enero deja de decirlo, porque la cuenta del año empieza de nuevo | En el modo sala esa línea no se ve |
| T888 | El cambio de 4 semanas reemplaza a la flecha semanal del dengue desde noviembre, también en el título del tema. Va en negro, con su cifra y su plazo, separado de los tipos por una raya | Un giro de la última semana tarda en verse en la tarjeta: está en «Última semana» y en la ventana. En el modo sala se ve solo la flecha. En una ventana de 1100 a 1250 px no cabe al lado y la tarjeta crece un renglón de 7 px |
| T1055 | Si una semana desde noviembre tiene de 1 a 4 confirmados o probables, no se reparte el total entre confirmados y probables. En enero, tampoco el del año | Los primeros días de una semana la ventana del número puede dar solo el total de casos. La otra ruta, sumar solo hasta la semana anterior, daba dos cortes distintos en una tarjeta |

## Seguimiento de la integración

- Una respuesta DIRIS de ancho distinto al esperado se descarta como detalle opcional. Se conserva la lectura del país y de los departamentos. `test_diris_opcional_valida_el_ancho_de_la_respuesta` cubre la fila truncada y la válida.
- En la unión con `main`, el detalle conserva tanto la procedencia y el corte como los umbrales. Se conservaron las flechas y las comparaciones de camas que usa la tarjeta. La suite `tablero-cinco-temas.test.mjs` pasa 120/120 en la integración local.
- Quedan la revisión independiente del commit y el CI, incluido Chromium.
