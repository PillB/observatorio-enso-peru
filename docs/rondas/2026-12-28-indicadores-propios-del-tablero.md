# 2026-12-28 · Elegir el diseño y los números del Tablero, armar los propios y ver su gravedad

Pedido del propietario del 28 de diciembre: cambiar entre los diseños probados, elegir qué indicadores se ven en cada tema, armar propios con fórmulas
simples como las de Excel y Power BI, y ver cuánto crece cada uno y si es grave sin abrir nada. Cada indicador, solo en su tema. Qué hace y cómo se cambia:
[los números de cada tema](../tablero/preferencias.md#los-números-de-cada-tema) y [el semáforo](../tablero/preferencias.md#el-semáforo-del-equipo).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se parte del diseño en cinco temas. Defectos vecinos de antes: un número sin fecha, un cero que era una falla, un rojo que nadie nombraba | Las de `tablero-temas.test.mjs` siguen pasando |
| R1 | Meta: elegir o armar un número en menos de un minuto, sin poder decir algo falso ni esconder una alerta, y leer la gravedad sin tocar nada. Roles: DSV, UXA, QRE, NAV, SEC | `test_se_arma_uno_con_una_formula_y_dice_de_donde_sale` |
| R2 | [Power BI](https://learn.microsoft.com/en-us/power-bi/transform-model/desktop-quick-measures) ofrece 27 medidas rápidas; se tomaron las que valen con un solo dato por lugar. [Beesley y otros, 2022](https://pmc.ncbi.nlm.nih.gov/articles/PMC9200328/): lo notificado en tiempo real queda por debajo de lo que pasó, y se corrige o se excluye. [El CDC de Estados Unidos](https://www.cdc.gov/respiratory-viruses/data/faqs.html) estima aparte sus tres últimas semanas. [BMJ Leader](https://bmjleader.bmj.com/node/2042): un color contra un corte fijo invita a reaccionar al azar | T372, T363 |
| R3 | Seis diseños con los mismos datos. Para la bandera se midió cada diseño en 1366 × 768, 1280 × 720 y la sala: al lado de la cifra rompía renglones; debajo cabe si la cifra se achica igual en todos | `test_con_el_semaforo_la_pantalla_y_la_sala_siguen_cabiendo` |
| R4 | Cuatro decisiones con sus objeciones, abajo | Abajo |
| R5 | `medidas.js`, `formulas.js` y `serie.js` calculan; `gravedad.js` y `semaforo.js` dan el color; `cortes-gravedad.js` son solo datos | `tablero-formulas.test.mjs` |
| R6 | Otra cuenta, en Python, que suma por fechas y no por posición, da lo mismo en todas las fórmulas. Los colores se compararon con los de otra implementación hecha aparte: 317 lugares e indicadores, ninguno distinto. Tres revisiones hechas por otros, sin veto, pidieron dieciséis arreglos: abajo. De 104 reglas rotas a propósito, 24 no las notaba nadie; se escribieron pruebas para todas menos una, que sobraba y se quitó. Después de las revisiones se rompieron 64 más, sobre todo en lo nuevo: 7 no las notaba nadie, y ahora sí | `test_cada_formula_da_lo_mismo_que_una_cuenta_aparte`, `test_lo_que_crece_da_lo_mismo_que_sumar_las_semanas_por_su_fecha` |
| R7 | Se simuló que la fuente calla, que falta una semana, que no dice cuáles están completas, que un corte está mal escrito, que un departamento trae menos de 5 casos y que lo guardado nombra algo que ya no existe | «un corte mal escrito no pinta…», «sin la historia…», `test_si_la_fuente_calla_uno_propio_dice_que_no_hay_dato…` |
| R8 | Informe en el PR. Para volver atrás: revertir el PR; lo guardado en el navegador se sigue leyendo. Para apagar solo el semáforo: dejar `CORTES` vacío | Sin prueba: es un informe |

**Causa del error más grave de la ronda.** La primera cuenta decía que el dengue creció 21,9 % en dos semanas. La semana del 13 al 19 de diciembre todavía recibía
casos (subió 39 % en cinco días), y contra semanas completas parecía frenar. Con semanas completas creció 39,0 %. La cuenta aparte no lo vio, porque sumaba las
mismas semanas: comprobaba la aritmética y no la pregunta. Desde ahora la fuente dice qué semanas faltan (`incompletos`) y sin eso no hay crecimiento.

**Una prueba que no probaba.** La primera corrida de reglas rotas dio 46 de 46, y era falso: a las copias les faltaban archivos y fallaban solas. Ahora la corrida exige
primero que la copia sin romper pase.

**Lo que hallaron las revisiones.** Las tres más graves: trece departamentos traían una semana más que el país, y su semana incompleta contaba como completa; una sola
historia mal escrita dejaba en blanco todo el Tablero; y un número en rojo que alguien quitó de su vista no se nombraba en ninguna parte. Las tres tienen prueba. Se agregaron
además la clave de la bandera, el motivo cuando no hay color y la comparación con la cifra como se lee.

Dos revisores nuevos miraron después esos arreglos, sin veto. Lo más grave: en los cortes de agua, que se promedian por día, si a este año le faltaban cuatro días y al
pasado no, el color podía pasar de ámbar a rojo o a verde. Ahora un día sin dato sale de los dos lados, y se dice cuántos quedan. Lo segundo: en una vista personal, el
encabezado se apretaba y bajaba toda la pantalla unos 50 px. Se rompieron a propósito quince reglas de estos arreglos, y las pruebas notaron todas.

**Qué debe traer una historia.** `serie: {desde, dias, valores, incompletos, haceUnAno?}`, en la fila de su indicador. `null` es «no se sabe». Sin `incompletos` no hay
crecimiento. La primera semana es la del 11 de octubre, para poder comparar la primera de noviembre.

## Decision red team

**1. Fórmulas ya hechas y no una caja para escribirlas.** Alternativas: un lenguaje como DAX, o solo elegir de una lista.

1. Alguien necesita combinar dos indicadores. Trade-off T370.
2. La fórmula suma o promedia lo que no se puede. Fixed: solo se ofrecen las que valen con esa medida.
3. El nombre dice otra cosa que la cuenta. Fixed: se arma solo; no se escribe.
4. Un número propio se toma por oficial. Fixed: dice «Fórmula propia» y no lleva color.
5. Un indicador de ríos aparece en salud. Fixed: «un indicador guardado en otro tema se salta…».

**2. El crecimiento, solo con semanas completas.** Alternativas: contar la última (engaña) o estimar lo que falta, que es mejor y pide un modelo por fuente.

1. Llega una o dos semanas tarde, según cuántas falten completar. Trade-off T372.
2. De 2 a 8 casos es «+300 %». Fixed: contar o buscar dónde crece más pide un mínimo antes, y dice cuántos departamentos entran. El de un solo departamento elegido se da igual, con «de 2 a 8» al lado.
3. Las diarreas suben cada verano. Fixed: se comparan con las mismas semanas del año pasado.
4. Una serie sin la marca se toma por completa. Fixed: «la semana que todavía recibe casos no entra al crecimiento…».
5. Falta la semana de un departamento y la suma parece bajar. Fixed: sin ella no hay suma.

**3. Un color del equipo debajo de la cifra.** Alternativas: solo la flecha (no dice si es grave), o pintar el tema (se confundiría con un nivel oficial).

1. Se toma por un aviso oficial. Fixed: lleva bandera, y su explicación dice de quién es el corte. Queda T371.
2. Un corte fijo hace reaccionar al azar. Trade-off T363.
3. No se distingue sin ver colores. Fixed: lleva la palabra, y pasa axe en claro y oscuro.
4. El ámbar del país esconde departamentos en rojo. Fixed: «el ámbar del país dice cuántos departamentos están en rojo…».
5. Un corte del país pinta de rojo a los departamentos chicos. Fixed: «un corte en casos o en camas es del país…». Se vio en pantalla con cortes de ejemplo: 23 departamentos en rojo por camas.

**4. Los cortes en un archivo.** Alternativas: una pantalla para cambiarlos (pide permisos, historial y servidor) o repartidos en el código.

1. Hace falta publicar para cambiar uno. Trade-off T364.
2. Alguien lo escribe mal. Fixed: una prueba lo dice antes de publicar, y uno mal escrito no pinta.
3. Se olvida que son una propuesta. Fixed: la pantalla lo dice mientras no estén acordados.
4. Falta la historia que piden. Fixed: sin ella no hay color, en vez de verde.
5. Los fallecidos no tienen color. Trade-off T365.

## Trade-offs

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T370 | 28 dic 2026 | Una fórmula usa un solo indicador, y su nombre se arma solo | No se puede dividir un indicador entre otro ni ponerle nombre | Mezclar fuentes de distinta fecha daría números que nadie publicó | Si piden una combinación concreta: se agrega como indicador |
| T371 | 28 dic 2026 | La bandera usa las mismas palabras que los avisos oficiales: rojo, ámbar y verde | Quien solo mira el color puede confundirlos | Son las que pidió el propietario; la bandera y la explicación los separan | Después de probarlo con cinco personas |
| T372 | 28 dic 2026 | El crecimiento deja fuera las semanas que todavía reciben casos | Llega una o dos semanas tarde | Contarlas escondía casi la mitad del alza. La cifra grande sí muestra la última, y dice que puede subir | Cuando haya una estimación de lo que falta, comprobada con semanas pasadas |
| T398 | 29 dic 2026 | Con pocos casos antes y muchos ahora, el alza se compara contra el mínimo del corte y no contra lo que hubo | El porcentaje usado es menor que el real | Es lo menos que pudo crecer: con 2 casos antes, el porcentaje real no significa nada. Se dicen las dos cifras | Cuando el equipo acuerde los mínimos |
| T399 | 29 dic 2026 | Un indicador con corte que no llegó deja a su tema «Incompleto» en vez de verde | Con una fuente caída por días, el tema no vuelve a verde | Verde diría que ningún indicador llega a su corte, y no se sabe | Si una fuente deja de publicar, se quita su corte |
| T363 | 28 dic 2026 | Cortes fijos y no límites estadísticos | Un cambio al azar cerca del corte cambia el color | Se leen sin saber estadística; piden nivel y crecimiento a la vez, y suman dos semanas para no seguir un solo dato | Con un año de historia por indicador |
| T364 | 28 dic 2026 | Un corte se cambia en el código y se publica | No lo cambia cualquiera al momento | Queda quién, cuándo y por qué, y pasa las pruebas | Si se cambian más de una vez por semana |
| T365 | 28 dic 2026 | Los fallecidos y otros acumulados no llevan color | Lo más grave sale sin bandera | Un acumulado nunca baja: se quedaría en rojo | Cuando se cuenten los nuevos por semana |
| T366 | 28 dic 2026 | Hasta cuatro números por tema | Quien quiera más los ve al abrir el tema | Con más, la pantalla ya no cabe sin bajar | Si agregan una pantalla más grande |
| T367 | 28 dic 2026 | En los diseños densos y en la sala, un número con bandera puede callar «Ya ocurre» | Hay que saber que sin rótulo es algo que ya pasó | Un pronóstico siempre lo dice. Con la bandera no cabían los dos | Con T371 |
| T368 | 28 dic 2026 | Cuatro diseños alternativos (con departamentos, tira, columnas y tabla) piden bajar hasta 121 px en una portátil, y el de certeza hasta 80 | No se ven de una vez | El de siempre, con los datos del 28 de diciembre, pide 12 px o menos, y en el Modo sala 34 o menos; sin la bandera eran 14 y 29; los otros son para comparar | Si alguien se queda con uno |
| T369 | 28 dic 2026 | No se mide qué diseño prefiere la gente | La comparación la decide cada persona, sin estadística | No se mide a nadie sin que el propietario lo decida | Si lo pide |
| T412 | 29 dic 2026 | Si el robot se detiene, cada nivel sigue en pantalla hasta el atraso máximo de su fuente, y no hasta 24 horas para todos | Un aviso de quebradas puede verse 38 horas, con la franja que dice desde cuándo no hay lectura | Cada fuente publica a su ritmo: apagarlas todas a las 24 horas borraría rojos que siguen vigentes | Si alguien toma por nuevo un aviso viejo |
| T425 | 29 dic 2026 | En el Modo sala, el origen de un color, relleno o contorno, se distingue mal a cuatro metros | De lejos no se sabe si un rojo es oficial o propuesta del equipo | El propietario pidió la luz sin palabras. El origen se lee de cerca y en la leyenda | Si alguien confunde una propuesta con un aviso oficial |

## Primera ronda de revisión externa

Un revisor que no escribió el código halló 18 puntos en la versión conjunta con el rediseño. Estos ocho eran de esta parte; cada uno se reprodujo antes de corregirlo.

| Qué pasaba | Qué hace ahora | Prueba |
|---|---|---|
| El color de un tema dependía de qué números eligió cada quien. El 28 de diciembre, los hospitalizados por dengue estaban en rojo y nada lo decía | Todo lo que tiene corte y vino en el documento da color a su tema. En rojo se nombra en la tarjeta, y el resto se ve al abrirla | `el color de un tema no depende de qué números eligió…` |
| Una fórmula contaba con todos los decimales y el semáforo con uno: 89,95 % era «90 %» en rojo y no entraba en «90 o más» | Las dos usan la cifra que se ve | `una fórmula cuenta con la misma cifra…` y la cuenta aparte en Python |
| Más camas libres que camas daba «−100 %» en verde | Sin dato | `más camas libres que camas…` |
| La suma con lugares de menos de 5 parecía exacta | Dice cuánto más puede ser | `una suma con lugares de menos de 5…` |
| Que la última semana tuviera menos de 5 impedía comparar las completas | Se comparan | `que la última semana tenga menos de 5…` |
| Con dos pestañas, cambiar un número podía borrar otro | Se busca el número por su nombre; si ya no está, no se cambia nada y se dice | `test_cambiar_un_numero_no_borra_otro…` |
| «Subió 39 % en 2 sem», junto a una semana posterior a las que compara | Lleva su día: «al 12 dic» | `cuánto creció dice hasta qué día…` |
| Decía «subió 0 %», o que subió con pocos casos | «Sin cambio», o nada si no llega al mínimo de su corte | La misma |

La segunda ronda se cortó antes de entregar sus hallazgos, pero dejó una pista de esta parte, que se reprodujo:

| Qué pasaba | Qué hace ahora | Prueba |
|---|---|---|
| Si no llegaba el total del país, o estaba vencido, un departamento en rojo desaparecía de la tarjeta | Se sigue viendo «En rojo: 1 dep.», si el dato de ese departamento es de hoy. El tema queda «Incompleto»: un departamento no le pone color al país | `si no llegó el total del país…` |

Al quitar una por una las fuentes de un documento real salió otra, que también se reprodujo:

| Qué pasaba | Qué hace ahora | Prueba |
|---|---|---|
| Si faltaba el dato que tenía a un tema en rojo, el tema pasaba a ámbar y la tarjeta no decía que ese color podía ser más alto | Junto a lo que manda dice «falta otro dato», y el cálculo empieza con «Falta un dato: el color podría ser más alto». En rojo no lo dice: ya no puede subir | `un color que lo que falta podría subir…` y `test_un_tema_en_ambar_con_un_dato_sin_llegar…` |

Una revisión separada de la versión conjunta, con un revisor que no la escribió, halló diez; siete eran de esta parte y se reprodujeron:

| Qué pasaba | Qué hace ahora | Prueba |
|---|---|---|
| Sin la historia del país, una semana de más de un departamento contaba como completa: Piura pasaba de rojo a verde | Se corta en la semana que cierran juntos los demás; con uno solo no hay color | `sin la historia del país, una semana de más…` |
| Si una fila con corte en rojo no llegaba, el tema quedaba en verde | «Incompleto», y dice cuál falta. Cambia lo que se había decidido en la primera ronda | `lo que tiene corte y no llegó falta…` |
| En un orden propio, un tema en rojo por criterio del equipo podía quedar último | Va primero, igual que ya volvía si se quitaba | `en un orden propio, el rojo del equipo…` |
| Pasar de 90 a 1800 casos quedaba en verde, porque antes hubo menos del mínimo | Se compara contra el mínimo y se dicen las dos cifras | `con pocos casos antes, crecer pinta solo si…` |
| Un ámbar seguro desaparecía si no se sabía si llegaba a rojo | Sale en ámbar y dice que podría ser rojo | `un ámbar que ya se cumple se dice…` |
| 24,6 % se escribía «25 %» en ámbar, con el rojo desde 25 % | Lleva un decimal si al redondear parece cruzar un corte | `un cambio que se redondea…` |
| Desde noviembre de 2027, «desde nov» sumaría dos temporadas | Se calla y dice que falta actualizar la fecha | `pasado un año, lo que suma la temporada…` |

Con los datos del 28 de diciembre cambian 4 de 624 colores. Callao, en hospitalizados por dengue, pasa de ámbar a rojo: de 19 a 45 en dos semanas.

Otra revisión separada, solo de las pantallas y con el navegador, halló doce; seis eran de esta parte y se reprodujeron:

| Qué pasaba | Qué hace ahora | Prueba |
|---|---|---|
| Con zoom o en un teléfono, el cálculo de un tema se cortaba abajo, y correr la página lo cerraba | Se corre por dentro, sigue a lo que explica mientras está a la vista y no lo tapa | `test_el_calculo_de_un_tema_se_lee_entero_en_una_ventana_baja` |
| «Con departamentos», un número sin reparto quedaba sin nada debajo, y uno que ya cuenta departamentos los repetía | «No se publica por departamento», o nada si ya los cuenta | `con departamentos…` |
| El botón apagado del armador casi no se leía y no decía qué faltaba | Se lee en claro y en oscuro, y al tocarlo anuncia qué falta | `test_el_boton_del_armador_sin_datos_se_lee_y_dice_que_falta` |
| Los cinco botones de color se llamaban igual para quien no ve la pantalla | Cada uno termina con el nombre de su tema | `los botones del cálculo…` |
| «1 departamentos», seis precios repetidos uno por uno, «¿Ya pasa?» en un indicador sin dato y una fórmula de Excel sin paréntesis | «1 departamento», «precios al por mayor de 6 alimentos en Lima», y lo demás corregido | Las de singular, de precios y de sin dato |
| En «Números arriba» y en la tabla, la cifra pisaba su texto | Tiene su espacio | `test_con_los_temas_arriba_la_cifra_no_pisa_su_texto` |

Al ver la segunda parte en una vista previa salió otra, que también estaba en esta:

| Qué pasaba | Qué hace ahora | Prueba |
|---|---|---|
| Con el titular más largo y una vista personal, el aviso «Vista personal» tapaba la hora de quien informa | Quien informa ocupa lo que mide su texto, y cede el aviso, en dos renglones | `test_con_vista_personal_y_titular_largo_nada_de_la_cabecera_se_encima` |

La segunda ronda externa, sobre las cuentas, halló ocho; seis eran de esta parte y se reprodujeron:

| Qué pasaba | Qué hace ahora | Prueba |
|---|---|---|
| Sin la historia del país, un departamento con el dato vencido hacía pasar por completa una semana de más, y otro salía en rojo | Solo cuentan los que tienen dato de hoy | `sin la historia del país, una semana de más…` |
| Al elegir las respiratorias de la semana, el mismo dato contaba dos veces: «1 de 2» pasaba a «2 de 3» | Se compara por la medida, no por el nombre del número | `elegir números no quita del tema…` |
| Más camas libres que camas no daba un porcentaje, pero sí «112 camas libres de 98» | Se descarta al leer el documento, para todas las cuentas. El recolector ya lo rechazaba | `más camas libres que camas…` |
| De seis precios en rojo que nadie eligió, tres quedaban en «y 3 más» | «precios de papa, cebolla, limón, tomate, zanahoria y pollo» | `los precios en rojo que nadie eligió…` |
| Si el país tenía menos de 5 en la última semana, no se comparaban las completas | Se comparan, igual que en un departamento | `que la última semana tenga menos de 5…` |
| Una baja de 19,6 % se escribía «20 %», que es el corte de mejora, sin decir que mejora | «bajó 19,6 %» | `un cambio que se redondea…` |

También señaló tres pruebas que pasaban sin su arreglo. Dos se completaron. La tercera pedía distinguir 24,96 % sin redondear, pero en los dos casos se escribe «25 %»: no hay nada que ver.

La tercera ronda externa miró qué pasa cuando una fuente cae, se atrasa o manda algo raro. Halló ocho; cinco se corrigieron aquí, uno es una compensación (T412) y los de «Lo que viene» van en la otra ronda:

| Qué pasaba | Qué hace ahora | Prueba |
|---|---|---|
| Si del aviso de lluvia faltaba justo el departamento en rojo, el tema quedaba en calma y la franja decía «Sin avisos ni eventos en rojo» | «Incompleto», y la franja dice que no se sabe. Cambia una decisión anterior: que la fuente responda no basta si no dejó ningún nivel | `si de la lluvia no llegaron todos…`, `la fuente de avisos cayó…` |
| Con el departamento en rojo y sin su provincia, la tarjeta decía «0, ninguna zona» | Cuenta departamentos; si solo faltan algunas, «ninguna de las que llegaron» | `si el departamento está en rojo y su provincia…` |
| Una fila repetida se contaba dos veces y podía dejar en verde un departamento en rojo en el mapa | Cuenta una vez, con el peor nivel | `una fila repetida…` |
| «−1 cierres», «−150 %» o más casos que el total se veían como datos | Sin dato, con su motivo | `una cifra imposible…` |
| Una fecha que no se entiende tumbaba la página y una de pasado mañana daba un rojo de hoy | Sin dato, con su motivo | `una fecha que no se entiende…` |
| «Rojo en Fantasma»: un código de departamento que no existe tomaba el nombre que trajera | «un lugar sin identificar», y el rojo se sigue viendo | `un código de departamento que no existe…` |

Todo pasa por una sola puerta, `entrada.js`. Con dos lecturas reales, del 24 y del 28 de diciembre, la pantalla sale idéntica con y sin ella.

La cuarta ronda externa miró esos arreglos, el diseño, el teléfono, el papel y la accesibilidad. Halló ocho. De esta parte:

| Qué pasaba | Qué hace ahora | Prueba |
|---|---|---|
| Con 24 departamentos en calma y un código que no existe, o con una sola provincia, la lluvia quedaba en calma | Cuenta los departamentos que existen y llegaron, y la tarjeta dice «ninguna de las que llegaron» | `si de la lluvia no llegaron todos…` |
| De dos filas iguales podía quedar la más vieja, si sus horas venían con otra zona; el 30 de febrero pasaba por fecha, y también un dato de hoy sin fecha | Compara el momento y no el texto; las otras dos quedan sin dato | `una fila repetida…`, `una fecha que no se entiende…` |
| Con otros tres rojos aparte, los seis precios quedaban en «y 1 más» | Los precios van primero | `los precios en rojo que nadie eligió…` |
| «Los mismos datos, puestos de otra manera» no ayudaba a decidir | Se quitó | |

Pidió volver a escribir «Oficial» o «Equipo» junto a cada luz. No se hizo: es la compensación T425.

La quinta ronda externa comparó el conjunto con los pedidos, uno por uno, y halló dos, los dos en «Lo que viene». Uno no ocurría: el código 99 ya se descarta, y ahora una prueba lo fija. El otro se corrigió: si una capa no trae el día elegido, el título del mapa lo dice (T426).

En GitHub fallaron tres pruebas que aquí pasaban, todas por la que mide el contraste: pedía numpy, que ese trabajo no instala, y esperaba con `wait_for_function`, que la CSP del sitio prohíbe. Saltarla donde falta numpy la dejaba sin correr justo en GitHub, así que la medida se rehizo sin esa biblioteca: da lo mismo que antes en 3300 casos al azar. Al cerrar una rama se corren también `test_extras.py` y `test_ci_gate.py`.

La primera corrida completa de navegador en GitHub halló dos fallas de la página que aquí no se veían:

- **Botones con el mismo nombre.** «Borrar» y «Agregar» de Tormentas llamaban a los de «Personalizar», porque la página escucha todos los clics. Ahora los de esa ventana no responden dentro de los datos públicos. «Mover» también se repetía. Las pruebas de Tormentas ya lo cubrían, pero aquí solo se corrían las del Tablero.
- **Pantallas que no entraban con otra letra.** Cada equipo pone la suya, y con DejaVu la pantalla se pasaba hasta 69 px. Ahora toda letra se muestra del tamaño de Arial (`font-size-adjust`), y se recortaron unos píxeles en la sala y en pantallas bajas. **T428, lo que cuesta:** en un equipo con letra de minúsculas grandes, como DejaVu o Inter, el texto se ve 5 % más chico que antes; con Segoe, la de Windows, 4 % más grande. No se midió en Windows. Un navegador anterior a 2024 no lo aplica y queda como estaba.

- **Botones del desglose.** Con la letra más pareja quedaban a menos de 24 px de sus vecinos; ahora cada fila mide 24.

Desde ahora, antes de entregar se corre el navegador con las dos letras y con las páginas públicas.

Después, lo menor que hallaron las dos revisiones de esa diferencia:

- Tocar un departamento en el mapa del dengue cambiaba también el del Tablero. Ahora la página no atiende ningún botón de los datos públicos, que ya escuchan los suyos. La prueba falla si se quita.
- En una pantalla 4K, los renglones del desglose se tocaban: su alto crece con la letra.
- **T429, lo que cuesta:** en «Con departamentos», a 1100 × 700 y a 1280 × 600 la página se desliza de 11 a 48 px. Entraba con filas de 12 px, que no se aciertan con el dedo. Es una vista que se elige, y en las demás medidas entra.

## Corrección del 29 de diciembre: lo que dicen las razones de los cortes

Una revisión de las citas halló cinco razones que decían más que su fuente. Cambió el texto y ninguna regla de rojo, ámbar o mejora: esas las deciden los expertos.

- **Dengue:** el boletín de Brasil suma todo el año; 150 y 50 en dos semanas son juicio nuestro.
- **Leptospirosis:** 21,9 por 100 mil estima a todos los enfermos (de 7,9 a 39,8), y aquí se cuentan los notificados.
- **Camas con dengue:** el alza de fines de diciembre no se explica solo por más hospitales que declaran (47 % en total, 37 % por hospital).
- **Camas UVICLIN:** «se llenan en días» no tenía fuente.
- **Mercado de Lima:** un feriado no siempre baja lo que llega. El lunes comparable de 2025 subió 35 %, y el 30 de noviembre de 2026, sin feriado, bajó 25 %.

La misma revisión halló cuatro textos más, también sin cambiar ninguna regla:

- **Cortes de agua e imprevistos:** 57 y 79, y 42 y 55, salen de contar los cortes de todo el día. El Tablero cuenta los abiertos a la vez, que en 439 días no pasaron de 51 y de 40. Lo que cuesta mientras no se acuerden otros: por cantidad, esos dos no cambian de color; solo pueden hacerlo por la comparación con el año pasado.
- **Precios:** la razón decía «subir en 4 semanas». Ahora dice que son las últimas 4 semanas contra las 4 anteriores.
- **Camas con dengue:** la razón no decía de dónde salen 200, 450 y 800. Ahora dice que son juicio nuestro; lo de los hospitales que declaran ya está en «Ojo».

Después, tres textos que no son razones de un corte:

- **«En 4 semanas»** decía dos cosas: el color compara las últimas 4 semanas contra las 4 anteriores, y la lista de precios, contra hace 4 semanas. El color ahora lo dice entero, también con 1 y 2 semanas. Lo que cuesta: la frase es más larga.
- **Total de los departamentos que elija:** avisa que puede no coincidir con el total del país.
- **Cuántos departamentos tienen desaparecidos:** con el total del país en cero mostraba el motivo de otra fila («Sin cifra al día»). Ahora dice «Ningún reporte leído los nombra».
