# Las lecturas de cada 15 minutos pasan a Google Cloud

La persona a cargo eligió Google Cloud el 31 de diciembre para el reloj de 15 minutos. Con GitHub, 96 lecturas al día son lo que sus términos llaman usar Actions como servidor (T34). Guía:
`docs/tablero/nube.md`.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El reloj de 15 minutos de la ronda anterior pedía a GitHub lo que T34 ya había descartado. No se había instalado, y vuelve a su hora y cuarto | `tablero-respaldo.test.mjs` |
| R1 | Con Google al día la página recibe lo suyo; si calla 45 minutos, lo de quien revisó último. Los archivos salen siempre de uno solo | `alimentos-datos.test.mjs` |
| R2 | Se midió una lectura entera: 250 a 313 segundos de espera y menos de 10 de procesador. Por eso un cuarto de procesador alcanza y cabe en lo gratis | `test_lo_que_se_pide_cabe_en_lo_gratis_con_vueltas_de_hasta_cuatro_minutos` |
| R3 | Tres rutas: un trabajo de Cloud Run pide un procesador entero, unos 8 dólares al mes; una máquina siempre encendida cuesta igual o más y hay que cuidarla; un servicio que atiende un pedido cabe en lo gratis | `test_lo_que_se_pide_cabe_en_lo_gratis_con_vueltas_de_hasta_cuatro_minutos` |
| R4 | Revisión en contra, abajo | `test_con_mas_de_un_cuarto_de_las_fuentes_calladas_no_tapa_lo_que_lee_github` |
| R5 | Los lectores no se tocaron: corren aparte, sin la clave, con un plazo cada uno. El instalador comparte con el de las tormentas lo que era igual | `test_que_se_caiga_una_parte_no_detiene_a_la_otra_y_se_dice_por_que` |
| R6 | Fallas simuladas: fuente que rechaza, lector que se traba, que muere por memoria o que no deja nada, depósito caído, clave que falta, Tablero que no guarda, dos pedidos a la vez | `test_siempre_contesta_y_dice_por_que` |
| R7 | El contenedor lleva todo lo que importa, y corre entero con las fuentes de verdad en `tablero-nube.yml` | `test_el_contenedor_lleva_todo_lo_que_el_programa_importa` |
| R8 | Falta instalarlo, con la cuenta de quien paga, y anotar cuánto dura una vuelta allá. Un ensayo decide si se enciende | `test_si_el_ensayo_no_sirve_no_se_enciende_el_reloj_y_la_vez_siguiente_si_muestra_la_clave` |

De paso, dos arreglos de «Alimentos»: una respuesta a medias del SIEA, que retrocede una fecha o trae menos departamentos, se retiene
(`test_tablero_alimentos_refresco.py`), y lo que llega a Lima se cuenta hasta el último día del mercado más atrasado por donde entra al menos la décima parte de un alimento.

Y el promedio de Lima al por mayor, que la persona a cargo eligió pesar por toneladas. El manual de precios al consumidor del FMI y la OIT pide usar pesos cuando se conocen; el promedio simple
solo sirve si las variedades se parecen (`test_la_papa_que_mas_llega_pesa_mas`).

| En cuatro semanas, al 31 de diciembre | Todas iguales | Por toneladas |
|---|---|---|
| Papa | +50 % | +77 % |
| Limón | +106 % | +121 % |
| Camote | +14 % | +23 % |
| Arroz | +1 % | +3 % |

## Revisión en contra

| Qué puede salir mal | Qué se hizo |
|---|---|
| Que una institución bloquee a Google y el Tablero cambie datos buenos por «sin dato» | Fixed: con más de la cuarta parte sin responder no se envía, y lo cubre GitHub |
| Que Google falle y nadie lo note | Fixed: GitHub cubre a los 45 minutos, y el vigilante avisa si nadie envía |
| Que el respaldo se rompa sin que se use | Fixed: GitHub lee entero cada cinco horas y media aunque Google esté al día |
| Que una clave filtrada escriba en lo interno | Fixed: abre tres entradas, ninguna interna; los lectores no la reciben |
| Que se instale y no se sepa la clave porque algo falló a la mitad | Fixed: hasta que hay reloj, cada intento hace otra y la muestra |
| Que el instalador despliegue encima de las tormentas | Fixed: otra etiqueta, otro nombre |
| Que desde otra cuenta de Google se cree un segundo proyecto, o que la línea borre una carpeta de trabajo | Fixed: solo `--nuevo` crea, como en el de las tormentas, y la línea usa una carpeta nueva |
| Que el gasto se dispare | Fixed: una sola máquina, sin reintentos, aviso desde el primer centavo y tope |
| Que dos vueltas se crucen y pierdan lo guardado | Fixed: la segunda recibe un 409 |
| Que la vuelta pedida apenas responde la anterior reciba un 409 (lo mostró la prueba de GitHub) | Fixed: suelta el turno antes de contestar |
| Que la primera vuelta, sin memoria, no alcance a leer todo | Trade-off T1077 |

## Trade-offs

| ID | Decisión | Alternativa | Costo |
|---|---|---|---|
| T1075 | Se corre en Google Cloud y se paga lo que pase de lo gratis | Seguir en GitHub cada 75 a 90 minutos, gratis | Se espera medio dólar al mes, casi todo por enviar 1,4 MB cada vez. El documento va sin comprimir: abrirlo gastaría el procesador que Cloudflare da por pedido |
| T1076 | GitHub cubre recién a los 45 minutos | Cubrir a los 15 | Con Google caído, un dato puede tardar unas dos horas. Cubrir antes duplicaría lecturas cada vez que una vuelta se atrase |
| T1077 | Una vuelta a la que le falta más de la cuarta parte de las fuentes no se envía | Enviarla y decir qué falta | La primera vuelta, sin nada guardado, puede no enviarse. Guarda lo que leyó y la siguiente sí |
| T1078 | Google y GitHub recuerdan cada uno lo suyo | Una memoria común | Lo que cada uno anotó de un día puede diferir en alguna lectura intermedia. Al pasar de uno a otro, un máximo del día puede cambiar |
| T1079 | Las incidencias de cada fuente las abre GitHub, cada cinco horas y media | Que las abra Google | Una fuente caída se ve en la pantalla a los 15 minutos, y en las incidencias hasta seis horas después. Google no guarda ninguna clave de GitHub |
| T1080 | Una fuente de «Alimentos» que no contesta solo a Google, sin rechazarlo, se envía como caída | No enviar ante cualquier falla | Se ve lo último bueno, con aviso, aunque GitHub pudiera leerla. No enviar por cada caída dejaría sin renovar a las demás |
| T1081 | Lima al por mayor se promedia con las toneladas de 2025, fijas | Las de cada semana, o todas iguales | Si este año llega otra mezcla, el peso no es el de hoy. Con pesos que cambian, el promedio se movería sin que cambie ningún precio |
| T1082 | Una variedad sin toneladas publicadas no cuenta si otras del mismo alimento sí las tienen | Darle un peso supuesto | En arroz, tres de las cinco con precio quedan fuera, entre ellas el extra y el superior: la cifra es casi solo la del corriente |
| T1083 | Lima al por mayor va por toneladas y las demás ciudades no | Todas iguales en todas partes | Lima y una ciudad no se pueden comparar cifra a cifra. El MIDAGRI no publica cuánto llega de cada variedad a las otras ciudades |

T1072 sigue en lo que toca a las fuentes: reciben cuatro veces más pedidos. Ya no usa las máquinas de GitHub, y T1071 queda en unos pocos commits al día.
