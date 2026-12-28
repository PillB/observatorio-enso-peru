# 2026-12-28 · La vista de cada persona en el Tablero: plegar, ordenar y elegir, sin perder un aviso

Siete rondas del mismo cambio, la última arriba. Qué hace, por qué así y qué falta: [la vista de cada persona](../tablero/preferencias.md).

## La tabla de «Riesgo» abierta dice qué modelo no llegó entero

Lo que quedó escrito como falta en la ronda de abajo.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Con días que faltan del modelo de deslizamientos y ningún nivel en la zona, la fila callaba. Se leía como que no hay peligro; plegada, la tira sí lo decía | La de R1 |
| R1 | Meta: abierta o plegada, «Riesgo» dice de cada modelo si no llegó, si le faltan días o si está atrasado, también de un peligro que la página no conoce | «abierta, «Riesgo» dice bajo la tabla qué modelo no llegó entero…» |
| R2 | La tabla se arma por zona y la falta es de la corrida: no tenía dónde decirse | La misma |
| R3 | En cada fila (se repite hasta 24 veces y la hace más alta) o una vez, en el renglón de «Ver las N zonas» (elegida). Los de igual motivo van juntos y, sin ninguna zona, en la misma frase que lo dice | La misma |
| R4 | El experto objetaría que al pie se ve menos. Va también en la tira y el nivel que sí llegó sigue diciendo «faltan días» en su fila | «con días que el modelo no trajo…» |
| R5 | `falta` en `peorModelo`, `queFalta` y `cuerpoZonas` en `pantalla2.js` | `tablero-personal.test.mjs` |
| R6 | Alto medido antes y después con seis días, cuatro pliegues, cuatro tamaños y dos letras: igual. En el Modo sala, en ventanas de menos de 640 px de alto o 1100 de ancho, el renglón puede partirse y sumar hasta 21 px; a 1366 × 768 y en un televisor, nada | `test_en_un_dia_real_plegar_no_hace_mas_alto_lo_que_viene` |
| R7 | Se simuló: sin corrida, con días que faltan y sin nivel, con días que faltan y nivel en otra zona, una corrida de ayer y un peligro nuevo | La de R1 |
| R8 | Errores parecidos: la tira con las dos secciones de abajo plegadas ponía las cifras a 3 px una de otra y el «2» de «por decidir» se leía con «vencidas»: `test_con_las_dos_de_abajo_plegadas_cada_cifra_queda_junto_a_su_nombre_y_lejos_de_la_vecina`. La herramienta del mapa se detenía si dos secciones empezaban plegadas. «Todas las zonas», en el detalle, usa la misma tabla sin ese renglón. Se abre desde él, así que se acaba de leer | — |

**La revisión encontró que la letra ancha de las pruebas no era la de GitHub.** Era la misma familia sin las reglas de `/etc/fonts/conf.d`: los
altos cambiaban hasta 31 px y un caso que falló en GitHub aquí pasaba. Ahora las lleva y repite los píxeles de aquella corrida; con eso sobra la
última excusa de `test_un_dia_real_cabe_con_cada_pliegue_y_con_todo_quitado`. Al medir otra vez, con todos los órdenes, salió un defecto ya
publicado: «Vista personal: 1 plegada, orden propio» no partía, pasaba el titular a dos renglones y el pie quedaba hasta 25 px fuera de la
pantalla a 1920 × 1080. Ese aviso ahora cede antes que el titular, y a su lado también la etiqueta de datos de ejemplo. Las pruebas de altura
de las dos pantallas llevan también un orden propio, y así fallan con el estilo de antes. La herramienta del mapa abre cada sección por su nombre
y, si una no se abre, se detiene y la nombra:
`test_el_mapa_abre_todo_lo_que_empieza_plegado_o_dice_que_no_pudo`.

**Una revisión corta de eso mismo pidió seis cosas más.** Dos eran de fondo: un modelo atrasado que la página no conoce seguía callado, y si el
robot se detenía, un documento viejo seguía diciendo que su modelo llegó a su hora. Ahora, con más de 24 horas sin una proyección nueva, todos
sus modelos se leen como atrasados, y el renglón dice de qué día son: `si el robot se detiene, una corrida que llegó a su hora deja de
estarlo aunque el documento diga que sí`. Las otras: la etiqueta de datos de ejemplo ensanchaba un teléfono de 320 px, ya en el sitio
(`test_la_etiqueta_de_ejemplo_mas_larga_no_ensancha_un_telefono_de_320`); la prueba de altura volvió a nombrar el pliegue que falla; y T186.

**La última, ya unido con el nuevo «Afuera», aprobó sin nada pendiente antes de publicar.** Lo que anotó para después también está hecho. La
cabecera, la lluvia y «Riesgo» avisan que la proyección dejó de llegar a más tardar a las 24 horas (antes, 36, 36 y 24); la lluvia puede hacerlo
antes, porque además mira la edad de su corrida. Con «Riesgo» abierta, un aviso oficial ya no tapa que el modelo del mismo peligro no llegó. Y cuatro reglas que se podían romper sin que nada fallara tienen su prueba, entre ellas
`test_el_aviso_y_la_etiqueta_ceden_antes_que_el_titular`.

**Quedan tres casos que hoy no pueden pasar.** Ningún robot manda avisos oficiales en la proyección; el día que uno lo haga, la tira plegada debe
decir también que falta el modelo, y el renglón de abajo, «no llegó el modelo» en vez de «no llegó un pronóstico vigente». Y si la proyección
llegara sin su hora, que hoy la recepción rechaza, la lluvia diría que hay una corrida más nueva sin saberlo.

## La vista de cada persona: «No cuadra» empieza plegada

Pedido del propietario del 28 de diciembre, antes de publicar lo demás.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | «Afuera» tenía su ancho solo si alguien plegaba, y quien no lo sabía no veía lo que se agrega (T177) | La de R1 |
| R1 | Meta: al abrir por primera vez, «No cuadra» está plegada, dice cuántos casos hay y nombra los primeros; un clic la abre y así queda al volver | `test_no_cuadra_empieza_plegada_con_sus_casos_a_la_vista_y_quien_la_abre_la_encuentra_abierta` |
| R2 | «Lo de siempre» estaba escrito en dos lugares: la constante y `esDeSiempre`, que suponía que nada empieza plegado | ««No cuadra» empieza plegada; quien la abre la encuentra abierta al volver…» |
| R3 | Plegar solo en pantallas anchas (dos vistas originales, y la guardada en un equipo no se entendería en otro) o en todas (elegida) | La de R1, a 1366 y a 390 px |
| R4 | La objeción 7 de la decisión 1 en [el documento](../tablero/preferencias.md); T185 es nueva y T177 ya no corre para «Cómo amaneció» | En el documento |
| R5 | `DE_SIEMPRE` y `esDeSiempre` en `preferencias.js`; la cabecera cuenta solo lo que plegó la persona. En papel y en el Modo sala sigue abierta | Las de papel y sala, sin cambios |
| R6 | Doce pruebas esperaban la sección abierta. Diez la abren antes de mirar; dos comparan contra la vista nueva. Ninguna se quitó | Las mismas |
| R7 | Se simuló: dos pestañas, el navegador que no guarda y `localStorage` borrado: en los tres casos vuelve plegada | `test_dos_pestanas_del_mismo_navegador_no_se_pisan`, `test_si_el_navegador_no_deja_guardar_la_vista_sirve_y_se_dice` |
| R8 | Falta: ver con personas si alguien toma la tira por «no pasa nada» | Con la primera prueba con personas |

**En GitHub falló lo que aquí pasaba.** Este equipo tiene la letra Inter y el de GitHub usa DejaVu Sans: ahí «Lo que viene» salía hasta 23 px más
alta que la pantalla y «Cómo amaneció», 4 a 1366 × 625. Con ese juego de letras aquí salen los mismos píxeles. Los renglones de «Lo que viene»
van más juntos y, en ventanas de 540 a 680 px de alto, también los de «Cómo amaneció»; los límites de las pruebas no se tocaron. La prueba que pide que
entre entera excusaba a la letra ancha; ya no.

## La vista de cada persona, cuarta revisión: solo lo último, unido con `main`

Cinco sesiones nuevas miraron nada más lo que cambió desde la tercera y la unión con `main`. Ningún veto: SEC con PRL aprobó sin hallazgos; las
otras cuatro, con cambios. Todo lo que pidieron está corregido.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Dos cambios buenos por separado se leían mal juntos: `main` agregó las muertes por toda causa a la fila de «Salud», y al lado quedó «Donde más: Lima 5836», que son casos de dengue | «las muertes que ya dice la fila de Salud no se repiten al lado…» |
| R1 | Meta: cada cifra dice de qué es, aunque la frase vecina cambie | La misma |
| R2 | Un peligro que `QUE` no nombra dejaba sin dibujar todo el Tablero. El arreglo de la tercera quitó la salida de emergencia al hacer la tira general | «un peligro que esta página no conoce se nombra y no la deja en blanco» |
| R3 | Para «Donde más»: buscar el asunto en el nombre del indicador (vuelve a adivinar) o que lo diga quien arma la fila, en `asunto` (elegida). Un cambio en porcentaje no se compara entre lugares: 72 % más donde mueren pocos es casi nada | La de R0 |
| R4 | T175 lleva los máximos con el orden que cada persona ponga | `test_en_un_dia_real_plegar_no_hace_mas_alto_lo_que_viene` |
| R5 | `asunto` y `masVacio` en `modelo1.js`; `queEs` y `deQuien` en `modelo2.js`; `relee` en `personalizar.js` marca como viejo el dato si otra pestaña cambió la vista | `tablero-personal.test.mjs` |
| R6 | QRE probó 89 mutaciones nuevas y halló doce que pasaban; las que cambian lo que se lee tienen su prueba | `test_una_pestana_que_dejo_de_recibir_datos_no_deshace_lo_quitado_en_otra` |
| R7 | Se simuló: un peligro nuevo, un aviso oficial entre los modelos, un embalse sin cifra, el texto más espaciado que permite WCAG 1.4.12 | «un aviso oficial no se llama modelo…», `test_con_el_texto_mas_espaciado_el_nombre_de_una_senal_no_pisa_lo_que_dice` |
| R8 | La tabla abierta de «Riesgo» tampoco decía si al modelo le faltaban días; ahora lleva el mismo rótulo que la tira donde hay un nivel. Sin nivel no lo decía: es la ronda de arriba | «con días que el modelo no trajo no se dice que no hay nivel…» |

## La vista de cada persona, tercera revisión: lo que calla una tira, dicho por el que lo sabe

Otras cinco sesiones, sobre los arreglos de abajo. Ningún veto: SEC con PRL aprobó, y ARC, QRE, DOM con DSV y ADV con UXA aprobaron con
cambios. Todo lo que hallaron se corrigió aquí, también lo que ya fallaba antes.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | «Riesgo» plegada callaba los deslizamientos, en rojo en doce departamentos el 4 de enero; la línea de ríos no decía que al modelo le faltaban días; una pestaña que quedó atrás deshacía lo que en otra se acababa de quitar; en la ventana, el motivo tapaba el nombre y la casilla. El Modo sala no nombraba «Alerta de El Niño Costero» | Una por hallazgo, abajo |
| R1 | Meta: plegada, la tira nombra todo peligro con nivel que la sección abierta nombra, y lo que falta de una corrida se dice donde se lea su resultado | «todo peligro con nivel que «Riesgo» abierta nombra…», `test_con_los_modelos_de_verdad_riesgo_plegada_nombra_todo_peligro_de_la_tabla` |
| R2 | Tres revisiones seguidas hallaron algo que esa tira callaba: primero la crecida, después si faltaba su modelo, ahora los deslizamientos. Cada arreglo agregaba una línea para un peligro. La causa es la lista escrita a mano | La primera de R1 recorre todos los peligros del contrato |
| R3 | Reconsider: en vez de otra línea, la tira sale de lo que llegó en `prospectiva`. Para la pestaña de atrás: que no guarde si está oculta (dos ventanas lado a lado siguen fallando), no guardar nunca al dibujar (el peso viejo vuelve al recargar) o anotar solo con un dato que llegó después del cambio (elegida) | «una pestaña que quedó atrás, con un verde de hace horas…» |
| R4 | Objeciones nuevas en las decisiones 1, 4 y 5 del [documento](../tablero/preferencias.md); T175 lleva los píxeles medidos también con los modelos y con la letra ancha; T184 es nueva | En el documento |
| R5 | `modelos` y `reparo` en `modelo2.js`; `calma`, `muestra` y lo quitado, que ahora son solo identificadores, en `personalizar.js`; `estados` en `sala.js`; `deModelo` en `cifras.js`, que estaba escrito dos veces | `tablero-personal.test.mjs`, `tablero-vivo.test.mjs` |
| R6 | 208 mutaciones, con las de QRE; todas hacen fallar una prueba. En la primera pasada quedaron siete: dos eran reglas de estilo que no cambiaban nada y se borraron, y cuatro mostraron pruebas que no podían fallar. La séptima, el ancho de una fila sin nada que agregar, se borró y hubo que devolverla: al unir el PR 257, la fila de Salud creció y sin ella el día real se pasaba 5 px | `test_tablero_personal.py` |
| R7 | Se simuló: un modelo con días que faltan, uno atrasado, uno nuevo con cualquier peligro del contrato; dos pestañas con datos de distinta hora y el aviso entre ellas perdido; la memoria de la página después de salir | «con días que el modelo no trajo no se dice que no hay nivel…», «al salir no queda en la memoria de la página ningún dato de adentro» |
| R8 | Errores parecidos corregidos: «0 no cuadran» cuando no se pudo comparar nada; las señales no decían quién ni cuándo; la fila de ríos daba la hora de la estación más nueva y no la de la más vieja; «Nada junto a ríos con crecida» con días que faltan; qué daba «Agua» dependía del orden en que llegaban los datos | «qué da «Agua» no depende del orden…», «de varias estaciones en el mismo nivel…» |

## La vista de cada persona, segunda revisión: «Ninguna» dicho sin dato

Otras cinco sesiones revisaron los arreglos de abajo. Lo de la primera quedó bien, salvo tres cosas a medias. DOM con DSV y ADV con UXA
vetaron por un defecto que la primera ronda no vio y que los arreglos no tocaron.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | «Riesgo» plegada decía «Ninguna con lluvia fuerte o crecida probable» también cuando el modelo de ríos no había llegado o ya había vencido, y un río en rojo fuera de la primera zona no se veía. En un teléfono, «Mostrar todo» subía la página 1146 px. Al calmarse un dato, el tablero guardaba lo que tenía en memoria y borraba lo que otra pestaña acababa de cambiar | Una por hallazgo, abajo |
| R1 | Meta: una versión corta solo niega lo que leyó, y desde 720 px de alto plegar no deja «Lo que viene» más alta que no plegar; más bajo, T175 | «plegada, «Riesgo» no dice «Ninguna» de algo que no llegó o que venció», `test_en_un_dia_real_plegar_no_hace_mas_alto_lo_que_viene` |
| R2 | Causa común: una cuenta en cero salía de `zonas`, donde «no llegó» y «no hay» valen lo mismo. `peorModelo` ya los distinguía y nadie lo usaba en esa pantalla | `test_riesgo_plegada_dice_donde_esta_el_peor_rio_o_que_no_se_sabe` |
| R3 | Para los ríos: callar la palabra «crecida» (la falta seguiría sin verse) o una línea propia que va siempre (elegida). Para «Medidas»: ensanchar la tira otra vez, que le quita sitio a la vecina, o dejar solo qué señales tienen dato (elegida, T183) | Las mismas |
| R4 | Objeciones nuevas en las decisiones 1 y 4 del [documento](../tablero/preferencias.md); T181 a T183 son nuevas, y T171 y T176 dicen un costo que callaban | En el documento |
| R5 | `tiraZonas` y `cualesSenales` en `pantalla2.js`; `relee` y `calma` en `personalizar.js`; `corta` y `lugaresDe` en `modelo1.js`. Cada tira se calcula solo si se dibuja | `tablero-personal.test.mjs` |
| R6 | 138 mutaciones. QRE halló 19 que pasaban; aquí se probaron ocho y se escribió «seis, y todas tienen su prueba», que no era cierto: las otras once, arriba. Las 25 pruebas nuevas o cambiadas para corregir algo fallan con el código anterior | `test_tablero_personal.py` |
| R7 | Se simuló: sin modelo de lluvia, sin modelo de ríos, con el de ríos vencido, el navegador que deja de guardar y vuelve, y la ventana que se abre apenas se cierra | `test_el_aviso_de_que_no_se_guarda_se_va_cuando_vuelve_a_guardar`, `test_abrir_la_ventana_apenas_se_cierra_no_la_deja_vacia` |
| R8 | Errores parecidos que ya estaban en el Tablero y se corrigieron aquí: un desborde escrito a mano desaparecía si una estación tenía el mismo nivel; sin el dato de cortes, «Agua» daba el embalse más lleno; «lleno al 0 %» por 0,4 %; y «partes de» dicho de Tumbes, que estaba entero en rojo, también en el titular | «un desborde escrito a mano no desaparece…», «el titular y la columna nombran primero los departamentos enteros…» |

## La vista de cada persona, revisada: tres vetos y un día real

Cinco revisiones separadas del cambio de abajo, cada una en una sesión que no lo escribió. ARC y SEC con PRL pidieron cambios; DOM con
DSV, ADV con UXA y QRE vetaron. Los tres vetos eran ciertos.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Lo que hallaron: el ENFEN quitado en «No activo» seguía oculto en «Alerta»; una tira plegada decía «0 medidas vencidas» sin sesión; la fila de dengue sumaba muertes del año como si fueran casos de la semana; cifras del MTC bajo el nombre del SENAMHI; y el 24 de diciembre de verdad no entraba en la pantalla (849 de 768 px) | Una por hallazgo, abajo |
| R1 | Meta: que ningún estado oficial pueda quedar oculto al empeorar, que cada cifra lleve su fuente y su fecha, y que un día archivado entre con cada pliegue | `test_todo_estado_oficial_sin_color_es_de_un_tema_que_no_se_puede_quitar` |
| R2 | Causa común: las versiones cortas (tira, columna agregada, pie) volvían a sacar la cifra de la lista cruda o la buscaban por sus dígitos en la frase, en vez de recibirla de quien ya la calculó | «una tira dice que no hay dato: nunca cero ni vacía», ««Donde más» es de la misma cifra que da la fila…» |
| R3 | Para la cifra de la fila: buscarla mejor en el texto (vuelve a fallar con otra frase) o que `modelo1.js` diga qué indicadores ya usó, en `dichos` (elegida). Para el día real se midieron cuatro repartos de ancho y dos topes de letras | `test_un_dia_real_cabe_con_cada_pliegue_y_con_todo_quitado` |
| R4 | Las objeciones que se daban por resueltas y no lo estaban se corrigieron en el documento; T172 y T175 cambiaron, y T178 a T180 son nuevas | En [el documento](../tablero/preferencias.md) |
| R5 | `ultimoRango`, `lugaresDe`, `rangoDe` y `respaldo` salen de `modelo1.js` y los usan todos; `masdatos.js` se escribió de nuevo; la memoria de la visita se anota en cada dibujo, también en la sala | `tablero-personal.test.mjs` |
| R6 | 102 mutaciones, con las nueve que halló QRE. Seis sobrevivieron: cinco recibieron su prueba y la sexta mostró una regla de estilo que ya no hacía falta, y se borró. Faltaban otras: arriba | `test_tablero_personal.py` |
| R7 | Se simuló: la sesión que vence con cada tira plegada, amarillo, verde y otra vez amarillo, una alerta que calla durante la sala, y `localStorage` borrado desde otra pestaña | Las de arriba |
| R8 | Al volver a medir, la tira de «Medidas y señales» con sus tres señales estiraba la página a 813 px. Se hizo más ancha y corrida | `test_lo_que_viene_cabe_en_cada_orden_y_pliegue_y_dice_cuantas_faltan` |

Una prueba de este cambio falló una vez de cada treinta. No esperaba a que el dato nuevo estuviera dibujado; otras dos tenían el mismo
defecto y pasaban sin haber visto el cambio. Ahora las cinco que mandan un dato nuevo esperan a ver su hora en la cabecera (`_llega`).

### Decision red team

**`AGENTS.md`, un archivo que solo manda a leer `AGENT.md`.** Codex y otras herramientas buscan ese nombre. Alternativas: cambiarle el nombre
a `AGENT.md` (el propietario lo pidió así y hay unas setenta menciones) o un enlace simbólico (en Windows, git lo baja como un texto de una
palabra). Elegida: ocho líneas sin ninguna regla.

1. Las dos copias se separan. Fixed: no hay copia, y el archivo dice que las reglas van en `AGENT.md`.
2. Cambia lo que Codex lee al revisar. Does not apply: es lo que se busca, porque hasta ahora revisaba sin las reglas, y no le da ningún
   permiso nuevo.
3. Codex no abre el segundo archivo. Gap: no se comprobó en un PR; se verá en la próxima revisión que haga.
4. Un PR de afuera lo cambia para dar órdenes al revisor. Fixed en nuestro flujo, que baja `main` y no el PR. Gap en Codex: no se
   comprobó de dónde lo lee; solo comenta, no aprueba ni fusiona.
5. Alguien lo borra por parecer repetido. Fixed: dice por qué existe.

**Una sección nueva en `AGENT.md` sobre vistas que cada persona acomoda.** Alternativas: dejarlo solo en el documento del Tablero (el PR 304
y este se escribieron en la misma semana sin saber uno del otro) o solo en pruebas (una prueba no le dice a nadie que mire antes si ya
existe). Elegida: diez reglas, cada una con su prueba en el Tablero.

1. `AGENT.md` crece y se lee menos. Trade-off T181.
2. Una regla no describe lo que el código hace. Fixed: decía «solo identificadores» y se guarda también un peso; SEC lo halló.
3. Vale solo para el Tablero. Does not apply: están escritas para cualquier vista del sitio.
4. Nadie las aplica. Fixed: cada una tiene una prueba que falla sin ella.
5. Envejecen. Trade-off T182.

## Tablero: plegar, ordenar y elegir, sin perder un aviso

Pedido del propietario del 26 de diciembre. Decisiones, fuentes y objeciones: [la vista de cada persona](../tablero/preferencias.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El PR 304 ya plegaba «No cuadra» y quitaba temas de «Afuera», escrito mientras este hilo estaba en pausa. Faltaban las otras secciones, el orden y qué poner en el ancho ganado. Este cambio lo reemplaza y conserva sus reglas: guardar lo quitado y no lo visible, y papel completo | «lo guardado no se entiende…», `test_el_papel_y_la_sala_llevan_todo_en_su_orden_de_siempre` |
| R1 | Meta: «Afuera» gana ancho **y** datos; cada persona pliega, ordena y quita en las dos pantallas; ningún rojo o naranja se pierde, y nada se sale de la pantalla | `test_plegar_el_mapa_les_da_su_ancho_a_los_temas_sin_cambiar_lo_que_dicen` (antes, con «No cuadra») |
| R2 | Normas de salas de control, WCAG, y cómo lo hacen otros productos. Un segundo lector abrió las citas y corrigió cinco conclusiones que decían más que su fuente | Las direcciones están en el documento |
| R3 | Se midieron dos rutas para el ancho ganado en 44 combinaciones de pliegue, tamaño, letra y día: dos columnas de filas se pasaba en un mal día con una fuente callada (779 de 768 px); una columna más en cada fila entró en todas | `test_un_mal_dia_cabe_en_los_seis_ordenes_y_con_cada_pliegue` |
| R4 | Veintisiete objeciones en cinco decisiones | En el documento, cada una con la suya |
| R5 | `preferencias.js`, `disposicion.js`, `masdatos.js`, `paneles.js` y `personalizar.js`; `pantalla1.js` y `pantalla2.js` pasan a armar sus paneles con ellos | `tablero-personal.test.mjs` |
| R6 | 56 mutaciones. Cinco sobrevivieron y cada una recibió su prueba: la memoria de la visita, leer antes de escribir, las líneas de otros equipos, girar la pantalla y el tamaño de los botones | `test_tablero_personal.py` |
| R7 | Se simuló: una fuente que calla justo tras un naranja, un tema y un grupo nuevos, lo guardado en otra versión, el navegador que no guarda, dos pestañas, y la versión de «Afuera» por grupos del PR 293 | Las de arriba |
| R8 | Al medir se halló que en la ventana que deja una portátil de 1366 × 768 no había tres columnas, y se corrigió. Se buscaron errores parecidos en todo el sitio: 15; seis ya se arreglaron en «Modo sala», uno aquí y ocho quedaron avisados | `test_en_lo_que_el_navegador_deja_de_una_portatil_siguen_las_tres_columnas` |

**Tres rondas fallidas y un cambio de idea.** Con letra ancha, un mal día se pasaba 10 a 30 px. Se probó otra proporción de columnas, menos
nombres por fila y menos datos: ninguna alcanzó. Las tres suponían que sobraba texto; lo que sobraba eran renglones, porque la fuente iba
siempre en el suyo. Se cambió a texto corrido y entró, con los mismos datos.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T170 | 2026-12-28 | La vista personal del tablero se guarda en el navegador y no en la cuenta | En otro equipo hay que armarla de nuevo; en uno compartido la encuentra quien entra después; Safari la borra tras 7 días de uso sin abrir el tablero | No pide permisos, tablas ni datos nuevos, y si se pierde se ve todo. La cabecera dice «Vista personal» y se borra con un botón | Si más de una persona pide verla en otro equipo |
| T171 | 2026-12-28 | Lo que se quita de la vista no vuelve por fecha, solo si empeora | Un tema puede quedar fuera por meses. Que un amarillo terminó solo se anota si el tablero estaba abierto ese día: si pasó con la página cerrada, el amarillo siguiente se toma por el mismo y no vuelve | Una línea al pie lo nombra cada día con su cifra. Que vuelva solo cada semana haría quitarlo otra vez cada semana | Con la primera prueba con personas |
| T172 | 2026-12-28 | Lo rojo y lo naranja va arriba aunque la persona haya puesto otro orden, y «Impacto humano», «ENFEN» y «Agencias que atienden» no se quitan | Quien ordena ve cambiar de lugar un tema el día que sube de nivel | Un rojo décimo en la lista no se ve. Los muertos y desaparecidos y el estado de El Niño no llevan color, así que ninguna regla de nivel los traería de vuelta | Si alguien dice que lo confunde |
| T173 | 2026-12-28 | La hoja impresa y el Modo sala no siguen la vista de nadie | Quien ordenó su pantalla imprime otro orden | Van a otras personas, que no saben qué se quitó | Si alguien pide su hoja con su orden |
| T174 | 2026-12-28 | Cada cambio se guarda al momento, sin botón «Guardar» | Un toque sin querer queda guardado | Se ve en el acto, se deshace con un botón, y nadie pierde lo que ordenó por cerrar la ventana | Con la primera prueba con personas |
| T175 | 2026-12-28 | Las tres columnas se mantienen hasta 540 px de alto (antes 640), también en el Modo sala | Entre 540 y 640 px la letra de base es de 13 px (antes 16, en una columna; en la sala sigue en 16). Con los datos del 24 de diciembre, los modelos del SENAMHI y la cinta de alertas, todo entra desde 1280 × 720, plegado o no, con cualquier orden, con Inter y con DejaVu Sans, la letra de muchos Linux y de GitHub. Más bajo, no: «Lo que viene» pide bajar hasta 30 px a 1366 × 625, 55 a 1366 × 600 y 85 a 1280 × 600, y «Cómo amaneció», 9 a 1280 × 600. Con DejaVu Sans son 73, 98 y 110 (115 con un orden propio), y 33. Lo que más pide es un día en que al modelo de deslizamientos le faltan días. Medido con cuatro órdenes, cuatro pliegues y siete días, con la misma configuración de letras de GitHub; Segoe UI y San Francisco, las letras de Windows y de Mac, no se pudieron medir aquí | Es el alto que deja el navegador en una portátil de 1366 × 768: ahí todo iba en una columna de 1842 px | Si alguien dice que no lee la letra |
| T176 | 2026-12-28 | Que un tema quitado estuvo en alerta se recuerda durante la visita, no después de recargar | Si su fuente deja de nombrarlo y se recarga la página, puede volver a quedar fuera. Con lluvia, ríos, quebradas, agua y transporte no pasa: siguen a la vista con «Sin dato», pero en un orden propio ya no van arriba, sino en el lugar que la persona les dio | Guardarlo sería guardar datos junto a las preferencias. La línea del pie lo sigue nombrando «sin dato» | Si una fuente que no es de peligros empieza a dar nivel |
| T177 | 2026-12-28 | La información que se agrega a «Afuera» sale solo con otra sección plegada | Quien abre «No cuadra» y no pliega «Adentro» no sabe que está | Sin ese ancho no entra: está en el detalle de cada fila, a un toque | Con la primera prueba con personas |
| T178 | 2026-12-28 | El orden de las secciones que una persona guarda vale igual en columnas y apiladas | Quien ordena en una ventana ancha y después la angosta ya no ve primero «No cuadra», que es el orden original del teléfono | Dos órdenes guardados harían que mover algo en un lado no se vea en el otro. En otro equipo no se nota: la vista no viaja (T170) | Cuando la vista se guarde en la cuenta |
| T179 | 2026-12-28 | `disposicion.js` ya entiende «Afuera» partido en grupos, y hoy ninguna fila trae grupo | Tres condiciones y sus pruebas que la página no usa todavía | El PR 293 los propone y se probó con él: sin esto, al entrar, un conteo podía pasar sobre un rojo y una crisis se podía quitar | Cerrada el mismo día: el PR 344, que trae el 293, ya los usa |
| T180 | 2026-12-28 | «Salud», «Problemas sociales» y «Alimentos», cuando solo traen un conteo, no vuelven solos aunque la cifra se multiplique | El dengue puede subir diez veces y el tema seguir fuera de la vista de quien lo quitó | Ninguna institución publica un nivel para esas cifras, y poner un corte propio sería inventar una alerta. El pie dice la cifra de hoy todos los días | Si una de esas fuentes empieza a dar nivel |
| T181 | 2026-12-28 | `AGENT.md` lleva una sección de reglas para las vistas que cada persona acomoda | 30 líneas más en un archivo de unas 400, que así se lee menos | El PR 304 y este hicieron lo mismo la misma semana sin saber uno del otro. Las normas y las medidas quedan en el documento | Cuando pase de 450 líneas |
| T182 | 2026-12-28 | Ninguna prueba compara las reglas de esa sección con el código | Una regla puede dejar de describir lo que el código hace, como ya pasó una vez | Cada regla tiene su prueba en el Tablero; comparar un texto con el código daría una prueba de palabras. Se leen en cada R0 | Si vuelve a pasar |
| T183 | 2026-12-28 | Plegada, «Medidas y señales» dice de qué señales hay dato, no qué dicen | Para leer la señal hay que abrir la sección | Con las frases, el día real se pasaba 21 px a 1366 × 768 y plegar hacía la página más alta que no plegar | Con la primera prueba con personas |
| T184 | 2026-12-28 | Plegar una sección de «Lo que viene» les da ancho a las otras, no más filas. Solo con las dos plegadas la tabla crece, de 6 a 9 ciudades | Quien pliega «Medidas y señales» para ver más zonas sigue viendo tres | Con una cuarta zona, el día real con los modelos del SENAMHI se pasaba de la pantalla a 1366 × 768. Todas están a un toque | Con la primera prueba con personas |
| T185 | 2026-12-28 | «No cuadra» empieza plegada en todas las pantallas; en papel y en el Modo sala va abierta | Lo que hay que hacer con cada caso («Confirmar cómo entran y salen») y los que faltan nombrar quedan a un clic. Quien no lea la tira puede creer que no hay nada que verificar | Lo pidió el propietario: «Afuera» necesita el ancho desde que se abre la página. La tira dice la cuenta y nombra los primeros | Si en la primera prueba con personas alguien pasa por alto un caso |
| T186 | 2026-12-28 | En GitHub, las pruebas con «la letra del equipo» y con la letra ancha miden lo mismo: las dos son DejaVu Sans | Unas 32 pruebas se repiten allí, y ninguna mira el Tablero con Inter, Segoe UI o San Francisco; aquí sí corren con Inter | Es más ancha que Inter, y lo que entra con ella casi siempre entra con una más angosta | Si alguien ve un texto cortado con otra letra |
