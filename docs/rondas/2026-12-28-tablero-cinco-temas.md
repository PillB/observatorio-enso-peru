# 2026-12-28 · «Cómo amaneció» en cinco temas, con números grandes y un mapa por capas

Pedido del propietario del 28 de diciembre: agrupar «Afuera» en cinco temas, con cifras grandes que se abran al tocarlas; explicar los niveles al
pasar el puntero; y poner, en lugar de «No cuadra», un mapa por departamento con zoom y una capa por peligro. Qué hace cada
parte: [las pantallas del Tablero](../tablero/pantallas.md#los-cinco-temas).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | La fila de Quebradas decía «Arequipa, Cajamarca y 162 más» y se leía como 162 huaicos: son lugares con aviso. En la ventana de una portátil el diseño anterior ya se había salido una vez. Tocan las mismas pantallas los PR 337, 343, 349 y 358 | `test_en_lo_que_el_navegador_deja_de_una_portatil_siguen_las_tres_columnas` |
| R1 | Meta: en una vista, sin tocar nada, qué tan grave está cada tema, cuánto, si ya ocurre y dónde coinciden. Nada se cuenta dos veces, ningún rojo se pierde y lo que falta se dice. Roles: DOM, DSV, UXA, QRE, SEC | «cada fila de «Afuera» va en un solo tema o al pie…» |
| R2 | El SENAMHI [define cada color de sus avisos](https://www.gob.pe/9323-consultar-los-avisos-meteorologicos-mas-recientes-en-peru) por la magnitud del fenómeno y [su aviso de quebradas](https://www.senamhi.gob.pe/main.php?dp=amazonas&p=silvia) habla de «posibilidad de activación». Ninguno publica una probabilidad. CAP 1.2 separa severidad, urgencia y certeza: son las tres preguntas de cada explicación | Las definiciones están en `niveles.js` con su dirección |
| R3 | 108 combinaciones de seis distribuciones, uno o dos números, tres formas de alerta y tres mapas, medidas con los datos del 28 de diciembre. Ganó la mixta (tarjetas, mapa y lo propio a la vez): 95,8 de 100; le siguieron la que separa lo que ocurre de lo previsto (94,0), una tira de cifras (92,4), columnas (87,7) y una matriz (87,0) | Ver T320 |
| R4 | Seis decisiones con sus objeciones, abajo | Abajo |
| R5 | `temas.js`, `capas.js` y `niveles.js` deciden; `temas-vista.js`, `mapa.js`, `mapa-vivo.js` y `explica.js` dibujan. Se borra `masdatos.js` | `tablero-cinco-temas.test.mjs`, `test_tablero_temas5.py` |
| R6 | Al pasar las pruebas de navegador al diseño nuevo aparecieron defectos que la lógica no veía: una tarjeta en rojo que no decía por qué, el pie de «Fuera de su vista» encima del mapa, «Atrasado» convertido en «Sin dato», y 62 px de más a 1366 × 600. Trece cambios a propósito en el código: once hicieron caer una prueba, uno pidió una prueba nueva y otro mostró una condición que sobraba, y se quitó | `test_cada_fila_esta_en_un_solo_tema_y_un_rojo_nunca_queda_solo_en_el_detalle` |
| R7 | Se simularon todas las fuentes caídas, documento vacío o ausente, todo atrasado, códigos de lugar que no existen, un tema nuevo del recolector, y el mapa sin límites o sin distritos | Las de «Cuando algo falla», en `tablero-cinco-temas.test.mjs` |
| R8 | Informe en el PR. Para volver atrás: revertir el PR; una vista guardada con el diseño nuevo se sigue leyendo | Sin prueba: es un informe |

## Decision red team

**1. Qué va en cada tema.** Alternativas: el dengue en «Enfermedades» con las demás enfermedades, o en los dos. Elegida: en «Sistema sanitario», porque el
propietario lo pide como lo que satura los hospitales.

1. Se cuenta dos veces. Fixed: «el dengue va en el sistema sanitario y no en enfermedades».
2. Quien busca dengue en «Enfermedades» no lo halla. Trade-off T321.
3. Combustible, alimentos y protestas quedan escondidos en «Servicios esenciales». Fixed: «un rojo que ninguno de los dos números cuenta se nombra en la tarjeta».
4. Una fila nueva del recolector no cae en ningún tema y se pierde. Fixed: «una fila que esta página no conoce se ve al pie…».
5. El ENFEN no es de ningún tema y puede quedar fuera. Fixed: `test_en_un_dia_real_la_sala_nombra_el_estado_del_enfen`.

**2. Dos números por tema.** Alternativas: uno solo (no deja ver lo que ocurre y lo previsto) o todos (vuelve a ser una tabla).

1. Un pronóstico se lee como un hecho. Fixed: cada número dice «Ya ocurre», «Pronóstico» o «Modelo».
2. Cuenta solo el peor nivel, y al bajar de rojo a naranja parece que hay más. Fixed: «el número cuenta naranja y rojo juntos…».
3. Un cero que es una falla. Fixed: «sin dato no es cero…».
4. La cifra semanal del dengue se atrasa y desaparece. Fixed: «una cifra semanal que se atrasó se sigue viendo con su fecha…».
5. «Tramos dañados por huaico» se toma por el total de huaicos. Fixed: dice «no hay lista oficial de huaicos». Que alguien los liste: Gap.

**3. «Dónde coinciden más temas» como primera capa.** Alternativas: un puntaje único con pesos (nadie puede decir de dónde sale) o el peor nivel (con las
lluvias, casi todo el país sale rojo y no ordena nada). Elegida: contar temas.

1. Cuatro naranjas ordenan antes que un rojo. Trade-off T322.
2. Mezcla avisos con hechos y niveles oficiales con criterios del Tablero. Trade-off T323.
3. Un departamento sin dato parece tranquilo. Fixed: «coinciden: un tema que no llegó se nombra como falta, y no como tranquilo».
4. Lluvia y ríos, del mismo tema, cuentan dos. Fixed: «coinciden: cuenta temas y no niveles ni capas del mismo tema, desde naranja».
5. El dengue pone siempre a Lima primero. Fixed: «el dengue se compara por habitantes…».

**4. El color de un departamento.** Alternativas: el promedio de sus provincias (esconde la que está en rojo) o su peor nivel (pinta todo por una). Elegida: el
peor, como hace [Meteoalarm](https://www.meteoalarm.org/), pintando provincias o distritos cuando la capa llega ahí.

1. Un distrito en rojo pinta una región entera. Fixed: «un corte de agua de un distrito pinta su lugar, y no toda su región».
2. En el teléfono no se acierta a un distrito. Does not apply: se toca el departamento y la lista dice las provincias.
3. No se distingue sin ver colores. Fixed: cada lugar lleva su palabra o su número en la lista y en la tabla, y pasa axe en claro y oscuro.
4. El mapa no carga. Fixed: «sin los límites del mapa quedan la lista y el motivo…».
5. Pide los límites de todos los distritos a quien no los mira. Fixed: «el mapa solo pide los distritos que va a usar».

**5. «No cuadra» pasa a «Por verificar».** Alternativas: dejarlo plegado (ocupaba el sitio del mapa) o quitarlo (el doble control es un pedido).

1. Nadie lo abre. Trade-off T324.
2. La cuenta del botón y la lista no son la misma. Fixed: `test_por_verificar_abre_todas_las_que_cuenta`. El titular ya no lleva otra cuenta: antes decía «un dato» con cuatro en la lista.
3. Sin sesión, cuenta cero. Fixed: «lo que hay que verificar se cuenta al pie…».
4. No se llega con el teclado. Fixed: es un botón, y axe revisa la pantalla.
5. El televisor no lo muestra abierto. Trade-off T324.

**6. La vista que cada persona había guardado.** Alternativas: borrarla o traducirla. Elegida: se lee, el lugar de «No cuadra» pasa al mapa y lo de las doce filas se ignora.

1. Una vista vieja rompe la página. Fixed: `tablero-personal.test.mjs`.
2. Alguien había quitado «Salud» y ahora le vuelve. Trade-off T325.
3. Se puede quitar un tema con muertos o sin camas. Fixed: «Sistema sanitario» no se quita, `test_la_voz_nombra_lo_que_se_movio_y_dice_por_que_algo_no_se_fue`.
4. Un tema quitado empeora y no vuelve. Fixed: `test_un_tema_quitado_vuelve_solo_cuando_sube_a_naranja_y_no_se_va_si_la_fuente_calla`.
5. La sala sigue la vista de alguien. Fixed: `test_el_papel_y_la_sala_llevan_todo_en_su_orden_de_siempre`.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T320 | 2026-12-28 | El diseño se eligió con una medición propia y no con una prueba A/B con usuarios | Los criterios y los pesos los puso quien diseñó, que conocía las preguntas. Después de medir se agrandaron los números y se agregó «Dónde coinciden», y eso no está en el puntaje | El Tablero tiene muy pocas visitas para que una prueba A/B diga algo. Los cinco primeros quedaron cerca, así que el puntaje ordena pero no prueba | Con la primera sesión con personas |
| T321 | 2026-12-28 | El dengue va en «Sistema sanitario» (reemplazada por T327) | Quien lo busca en «Enfermedades» tiene que mirar otra tarjeta | Lo pidió el propietario, y su nombre está escrito en la tarjeta | Si alguien no lo encuentra |
| T322 | 2026-12-28 | (Reemplazada por T328) «Lo más crítico» ordena por cantidad de temas y solo después por rojos | Un lugar con un solo tema en rojo va debajo de otro con tres en naranja | Es la pregunta que se hizo: dónde se juntan más frentes. «Lo más grave» es otra capa, a un toque, y cada lugar dice cuántos tiene en rojo | Con la primera semana de uso |
| T323 | 2026-12-28 | Dengue cuenta desde 50 casos por 100 000 habitantes en la semana y diarreas desde 55 por 1 000 en el año; agua y vías, con el color del equipo | Son cortes del Tablero: ninguna institución los fija | Sin un corte esos temas nunca contarían. «Cómo se cuenta» los dice y nunca se presentan como oficiales | Si el CDC publica un nivel |
| T324 | 2026-12-28 | «No cuadra» deja de ser una sección y queda en «Por verificar N» | En el televisor y en papel no se leen los casos | El propietario pidió esconderlo y poner ahí el mapa. La lista está a un toque y en «Detalle» | Si alguien pasa por alto un caso |
| T325 | 2026-12-28 | El orden y lo quitado de las doce filas anteriores no pasa a los cinco temas | Quien había acomodado su vista la encuentra como nueva | No hay una traducción cierta: quitar «Salud» no es quitar «Sistema sanitario» | No se revisa |
| T326 | 2026-12-28 | En una ventana de menos de 680 px de alto el mapa nombra cinco lugares y no siete, y la letra de apoyo baja a unos 10 px | Se lee con menos comodidad | Con siete, la página pedía bajar. El botón dice cuántos son en total | Si alguien dice que no la lee |
| T327 | 2026-12-28 | El dengue y los fallecidos pasan a «Enfermedades»; en «Sistema sanitario» quedan camas y medicinas | Quien leía T321 lo busca en otra tarjeta | Lo pidió el propietario al ver la vista previa: casos, fallecidos y camas son tres preguntas | No se revisa |
| T328 | 2026-12-28 | «Dónde coinciden» suma la intensidad de cada tema, de 0 a 3, y no solo cuenta temas | Mezcla en una suma avisos oficiales y cortes del Tablero, y tres temas leves pesan como uno grave | Contar temas daba lo mismo a un naranja que a un rojo. La lista nombra cada tema con lo suyo, y la suma nunca se llama nivel oficial | Con la primera semana de uso |
| T329 | 2026-12-28 | Los tramos de intensidad son fijos: gente en aviso 10, 25, 50 y 75 %; camas 50, 70, 85 y 95 %; dengue 10, 25, 50 y 100 % de su peor semana de 2023 a 2025 | Son cortes nuestros. Un corte por cuantiles separaría mejor los lugares de hoy | Con cuantiles siempre habría un lugar oscuro, y hoy no se compararía con ayer | Si una institución publica un corte |
| T330 | 2026-12-28 | Las marcas dicen peor o mejor con el color, y arriba o abajo con la flecha; sin lectura anterior no hay marca | Varios números salen sin marca hasta que haya dos lecturas | Un «sin cambio» que nadie midió sería inventado | No se revisa |
| T331 | 2026-12-28 | «Dónde coinciden» abre por departamento, y las demás capas con su detalle | Una provincia tranquila comparte color con la grave hasta tocar el departamento | Por provincia el mapa salía más pálido que la lista de al lado y parecían contradecirse | Con la primera semana de uso |
| T332 | 2026-12-28 | Se quitan los renglones de electricidad y de fallecidos por lluvias mientras no haya cifra | El Tablero ya no dice que eso falta | Lo pidió el propietario; un aviso fijo se deja de leer | Al llegar cada cifra |
| T333 | 2026-12-28 | En ventanas bajas se esconden los agravantes menores de la tarjeta, que siguen al abrirla | Hay que tocar para verlos | La alternativa era bajar la página; un rojo que ningún número explica sigue a la vista | Si alguien pasa por alto uno |
| T334 | 2026-12-29 | Dengue y leptospirosis no se comparan con la semana anterior hasta 14 días después de cerrar la semana | Casi todos los días la cifra más nueva sale sin flecha | A los 9 días faltaba cerca de una décima parte de los casos: decía «sin cambio» de una semana que subió 39 % en cinco días | Cuando haya umbrales de crecimiento |
| T335 | 2026-12-29 | Los fallecidos por huaicos y lluvias van con «al menos» y desde qué día se cuentan; sin reporte no hay renglón | No es el total de la temporada, y quien lo lea fuera de contexto puede creerlo | Es lo que dice la fuente oficial. La alternativa era no decir nada | Cuando se publique un acumulado |
| T336 | 2026-12-29 | Queda la rejilla de 2,2 km que reparte los avisos de lluvia entre distritos | 11 de 1 891 distritos salen un nivel arriba o abajo de lo que daría un corte exacto; Barranco, Rímac, La Punta y San Luis salen sin aviso y tienen amarillo | Ningún departamento, provincia ni número grande cambia. La usa todo el sitio (`zonas.py`) y cambiarla pide su propia prueba | En un PR aparte |
| T337 | 2026-12-29 | Un distrito cuenta en aviso si el 5 % de su área lo está | Con 10 % serían 94 provincias y no 97, y Pasco bajaría a amarillo | Es la regla del sitio, y se queda corta menos veces de las que exagera | Con T336 |
| T338 | 2026-12-29 | Con 10 fallecidos o más por un peligro, o cierres en 3 lugares o más de un departamento, el titular abre con eso y no con el aviso | El aviso rojo queda en la cinta y en su tema, no en el titular | Los registros del MTC se superponen: los 7 de Arequipa del 28 de diciembre son 3 lugares. Un aviso dice lo que puede pasar; abrir con él escondía lo que ya pasó. Los cortes son del Tablero y provisionales |
| T339 | 2026-12-29 | «Afuera» y «Adentro» pasan a «Frente externo» y «Frente interno»; los ids del código no cambian | El código y la pantalla usan palabras distintas, y la etiqueta de datos de ejemplo es más larga y a veces va en dos renglones | Lo pidió el dueño; cambiar los ids borraría el orden que cada persona guardó | Si se rehace el formato de las preferencias |

## Segunda vuelta: lo que cambió al ver la vista previa

| Paso | Qué se halló | Prueba |
|---|---|---|
| Datos | El sistema sanitario salía «sin dato» porque estaba escrito vacío en el código, y no porque faltara la lectura | «el sistema sanitario…», en `tablero-cinco-temas.test.mjs` |
| Textos | Otro modelo revisó las descripciones de cada número. Halló un error real: sin la cifra semanal, el cambio usaba el interanual | `tablero-cinco-temas.test.mjs`, `tablero-cifras.test.mjs` |
| Tamaño | Con datos de un mal día la página se salía en portátil y en televisor. Se midió con un día lleno, uno callado y uno real | `test_tablero_pantallas.py`, `test_tablero_vivo.py` |
| Datos fijos | La gente por distrito y las viviendas se comparan con el censo del que salen | `test_la_gente_por_distrito_y_las_viviendas_son_las_de_sus_fuentes` |

Cambios a propósito en el código nuevo: trece, y los trece hacen caer una prueba; uno pidió una prueba más fuerte.

## Tercera vuelta: revisión de datos por dos sesiones que no escribieron el código

Compararon con la fuente los avisos, ríos, quebradas, los 1 891 distritos del mapa, salud, camas, vías, agua, energía y medicinas, y
recalcularon la suma de intensidad desde su texto. Coincidió: los 738 distritos en aviso de huaico, los 142 ríos, los casos y fallecidos de dengue y
leptospirosis, diarreas, respiratorias, camas y diez capas de tramos. Lo que estaba mal:

| Qué | Arreglo | Prueba |
|---|---|---|
| «Sin cambio» en dengue con una semana sin completar | T334 | «dengue y leptospirosis: con la semana sin completar…» |
| Con menos de 5 casos el mapa decía «sin dato», y el texto culpaba al CDC | Se pinta el tramo mínimo y se dice «menos de 5» | «menos de 5 personas no es «sin dato»…» |
| La leyenda de leptospirosis decía «0 a 1» | Muestra sus decimales, y ninguna cifra se redondea al tramo de arriba | «la leyenda dice los cortes…» |
| «En rojo» no contaba dengue ni camas en lo más alto | Cuenta cualquier tema en 3 | «coinciden: «en rojo» es cualquier tema en 3…» |
| Vías a las «12:00», una hora que el MTC no da; lluvia con la hora de lectura como si fuera del aviso | «noche del 28 dic» y «leído» | «el reporte de vías se fecha por su turno…» |
| «No hay lista oficial de huaicos» se leía como que no pasaba nada | Se quitó, y la lista explica qué cuenta el MTC | «huaicos: el número no se lee…» |

No se pudo comprobar: los umbrales de los ríos (la fuente solo da el nivel), la página de definiciones del SENAMHI (cerró la conexión) y que las
camas excluyan a EsSalud más allá de lo que dice la página.

## Cuarta vuelta: que la gravedad se lea sin abrir nada

| Opción | Por qué sí o no |
|---|---|
| El titular abre con lo más grave que ya pasó, con quién lo dice y a qué hora | Elegida: se lee desde lejos y no ocupa otro renglón |
| Una franja roja aparte | Ya hay una cinta de avisos en rojo; dos compiten y la página se pasa de alto |
| Sumar los fallecidos de huaicos y lluvias | Dos mínimos de listas que pueden repetir a una persona no dan una cifra cierta |

Nunca dice «aislado»: el reporte de vías no sabe si queda otra ruta. Lo prueban tres pruebas de «El titular cuando ya pasó algo grande».

Al unir `main`, el acomodo por filas (`encaja.js`) se quitó: los cinco temas van siempre enteros. Su prueba con nombres de lugar largos quedó, y
halló que un titular de dos renglones empujaba la página; ahora va en uno, algo más chico.

La revisión automática del PR halló tres más, cada una con su prueba: el mapa guardaba una cifra vieja si cambiaba sin cambiar de color; se podía quitar un tema
con fallecidos que no lleva color; y el mapa plegado decía «0 departamentos» sin nombrar los temas que no llegaron.
