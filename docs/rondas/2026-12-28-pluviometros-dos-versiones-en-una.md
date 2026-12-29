# 2026-12-28 · Dos versiones del control de pluviómetros, unidas en una

Dos sesiones siguieron a la vez la misma rama después de la cuarta revisión, sin saber una de la otra. Cada una arregló lo que
halló esa revisión y añadió lo suyo. Aquí se compararon y se unieron, y se corrigió lo que faltaba en los ríos. Las cifras de
[la ronda del 25](../ROUNDS.md) son las de ese día; las de hoy están aquí y en [estaciones-y-rios.md](../estaciones-y-rios.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Un solo encargo con dos autores a la vez no estaba en `AGENT.md` sección 6. Los dos arreglos parecían completos y cada uno perdía algo que el otro no | La comparación de R3 |
| R1 | Meta: que ninguna noche, por mala que sea, deje un valor en el día o en el aparato que no es. Perder un día es peor que tardar, y guardar uno mal es peor que perderlo. Puertas y roles: los de la ronda del 25 | `test_tras_una_noche_mala_y_una_buena_el_archivo_es_el_de_siempre` |
| R2 | El propio SENAMHI dio el caso. El 28 de diciembre su capa `prec_1_ac07d_all_points` faltó toda la mañana, y a las 10:56 de Lima se vio cómo rehace sus archivos: 17 de las 31 capas no estaban en una lectura y 13 segundos después sí, menos esa. Y en 2013 y 2014 publicó rojos más bajos para Contamana, Nauta y Requena que los que usa hoy | `test_el_error_del_servidor_se_dice_con_sus_palabras_y_sin_sus_carpetas` y `test_si_se_usa_el_de_la_ana_y_el_senamhi_publico_uno_se_dice_por_que` |
| R3 | Dos comparaciones. **Una lectura y descubrir después las capas de otro día, contra leer dos veces:** la primera falló en tres rondas seguidas, cada vez por otro caso, y se volvió a R1 (D5). **Las dos versiones,** con las mismas 224 noches, cada una leída a mitad del cambio de capas. Una guardaba días con la fecha de otro si la capa 1 ya era nueva y las demás no; la otra perdía la noche con 6 a 9 capas viejas. La unida, con la regla de ese día, no guarda ninguno mal: en 184 guarda, y en 40 falla, no guarda nada y la noche siguiente lo recupera | `test_un_cambio_en_cualquier_momento_no_mezcla_dos_dias_ni_cuesta_la_noche`, `test_la_capa_nueva_con_las_demas_de_ayer_no_entra_con_la_fecha_de_ayer` y `test_si_las_primeras_capas_se_leyeron_antes_del_cambio_de_dia_no_se_guarda_un_dia_por_otro` |
| R4 | El registro propio y la doble lectura tienen su decisión con cinco objeciones cada uno (D4 y D5). Lo que más cambió: un código repetido cuenta como si faltara, y lo que no se puede fechar espera en vez de entrar solo a la sexta noche (T309). Tras la séptima revisión se dio vuelta la pregunta: en vez de buscar qué capa es de otro día, se pide a cada una la prueba del suyo | `test_un_codigo_nuevo_a_un_kilometro_de_uno_que_hoy_falta_espera` y `test_un_mes_con_todo_lo_que_puede_fallar_no_deja_nada_mal` |
| R5 | Se une el código, se lee dos veces, y en los ríos se corrigen dos rojos, cuatro notas, la fecha de una crecida y los rojos que se callaban | 633 pruebas en los nueve archivos de este cambio, 240 más que el 25 |
| R6 | 211 roturas a propósito en los ríos: las pruebas las cazan todas. 298 en los pluviómetros, corridas por partes: 265 cazadas a la primera y 33 que ninguna prueba veía. Cada una de esas 33 tiene su prueba, y repetidas todas al final, las cazan | Las mismas |
| R7 | Quinta a octava revisión, solo de lo nuevo, siete sesiones de solo lectura cada una: ningún veto en ninguna. En la séptima y la octava aprueban SEC y ADV, y cinco piden cambios. Lo que hallaron va abajo | Las de las filas de arriba |
| R8 | Segunda corrida real, el 28 de diciembre a las 09:23, tras cuatro días sin correr: la fecha la confirmó el archivo, entraron 1.747 valores, ninguno corrigió uno guardado, y hay 4 ceros dudosos (San Marcos, Cochabamba Grande, San Pedro y Tinajones). Otra a las 17:51, sobre el archivo del 24, con la regla ya corregida por la octava revisión: 1.914 valores del 24 al 27, porque durante el día llegaron más. Los 9.016 que comparte con la de las 09:23 son iguales, y son los mismos 4. Con la regla final, las mismas capas dejan el mismo archivo. Sin verificar: ninguna estación visitada, y los rojos que solo están en PDF del SENAMHI | Sin prueba: es una corrida real, y el SENAMHI ya cambió esas capas |

**Lo que cada prueba nueva halló, y cómo quedó:**

- *Un aparato que se seguía por su lugar perdía días si otro traía su código.* Los códigos repetidos se vuelven a apartar
  después de reconocer por lugar.
- *Con los códigos cortados a cuatro letras, un aparato nuevo entraba con un código que no era el suyo.* Para saber si cambió la
  red se cuentan también los repetidos.
- *Donde hay dos aparatos, con las sumas de ayer se repartían mal de uno a cinco ceros.* Esa noche no se guarda ninguno de los
  dos.
- *El estudio de 45 años comparaba los desbordes del 29, 30 y 31 con el 28 de otros años.* Lo vio Codex en el PR. Cambian dos
  cifras de detalle, Sayán y Obrajillo, y ninguna conclusión.
- *Tres notas de ríos decían algo que su enlace no dice:* la hora de un máximo en el Rímac, lo que dijo un alcalde sobre el
  Chicama, y que el Rímac se midió después de limpiarlo.

**Lo que halló la quinta revisión, y cómo quedó:**

- *Tras cinco noches malas, a la sexta entraban días equivocados.* Cinco de siete lo vieron. La salida automática suponía que la
  fuente había cambiado, y si la falla era leer siempre a medias, guardaba mal. Se quitó: lo dudoso espera, y las capas crudas de
  90 días se vuelven a leer.
- *Un día publicado dos veces detenía el archivo 14 noches y después lo corría un día.* Se tomaba por una capa de ayer. Si la suma
  de la semana cuadra, las dos capas se leyeron juntas y el SENAMHI de verdad publicó dos días iguales.
- *Con las coordenadas redondeadas y sin códigos, siete valores iban al aparato de al lado.* Ya no se reconoce a uno por su lugar
  si falta un vecino que no trae su propia serie.
- *San Regis mostraba solo el rojo de la ANA, y faltaban dos rojos de la ANA que están en otra unidad.* Ahora se muestran todos los
  que no se usan, con su motivo, y una prueba recorre la tabla entera de la ANA.
- *El Ramis se desbordó en Huancané tras las lluvias del 13 de marzo de 2025, según el Indeci, y la medida es del 12.* La lectura
  decía que fue con ese caudal.

**Lo que halló la sexta revisión, y cómo quedó:**

- *En días secos, un cambio detenido a medio camino borraba días ya guardados.* Lo vieron cuatro de siete. Una capa se comparaba con
  el archivo solo en los pluviómetros con lluvia en los dos días, y en seco no hay. Ahora basta con lluvia en uno. Al buscarlo salió
  un error mío que lo agravaba: donde los días de un pluviómetro no daban la suma de la semana, se guardaba la parte que sí, y se
  olvidaba que la semana no cuadraba. Los meses inventados eran todos lluviosos, y por eso ninguna prueba lo vio. En 40 meses secos
  quedaba lluvia en otro día en 28. La regla que se eligió ese día bajó a 1 de 120; la de después de la séptima, a ninguno.
- *La copia de una noche en que el SENAMHI no paró de cambiar se podía volver a leer, y siempre salía igual.* Lleva una marca y se
  rechaza.
- *Una fila vacía en una capa tumbaba la corrida con un error que no decía cuál era.* Ahora esa fila no se usa y `filas_vacias`
  nombra la capa.
- *Si faltaba un archivo se leía ocho veces.* Basta con tres lecturas seguidas iguales.
- *El motivo por el que no se usa el rojo de San Regis no tenía enlace.* Tiene dos avisos del SENAMHI de 2025, en los
  boletines del MIMP que los repiten, y una prueba exige que sea un enlace oficial.

**Lo que halló la séptima revisión, y cómo quedó:**

- *Un día mal guardado, o que el SENAMHI corregía después, quedaba mal para siempre.* Lo vieron cuatro de siete. La capa que
  contradecía al archivo se rechazaba todas las noches. Ahora entra si se ve cuál es su día, y el día se corrige solo.
- *Un día nuevo podía entrar con la fecha de otro* si faltaba la suma más reciente y el día anterior casi no llovió, o si faltaba
  justo la capa donde se detuvo el cambio. La regla buscaba señales de que algo iba mal, y sin señal guardaba. Ahora sin prueba no
  guarda. Los casos de los tres revisores son pruebas: ninguna de sus 192 noches deja un valor mal.
- *Al buscar cómo romper la regla nueva salieron cinco casos más.* Se inventaron meses con todas las fallas a la vez, de 40 en 40 y
  siempre sin haberlos mirado antes. Cada grupo mostró algo, se corrigió y se pasó al siguiente: quedaron mal 1 mes de 100, luego 2 de
  200, luego 3 de 200, y en el último ninguno de 200. Cada caso es una prueba que falla sin su arreglo:
  - El SENAMHI para dos días o más, los corre de golpe y se queda a medio camino. Lo que falta correr no es de ayer y se tomaba por
    un día nuevo. Se compara con todos los días guardados.
  - Con el SENAMHI parado 11 noches en un mes seco, la fecha salió mal y entró una capa que el archivo contradecía. Si el archivo
    contradice a tantas como confirma, no entra ninguna.
  - El SENAMHI corrigió un día y se detuvo. La corrección esperó 15 días y se perdió. Si cuadran todas las sumas, entra.
  - Un día repetido justo donde se detuvo el cambio unía las capas nuevas con las viejas. Una semana que no cuadra las separa.
  - Un día seco de semanas atrás borraba el más viejo de los guardados. Sin sumas, una capa casi sin lluvia ya no corrige a otra.
- *La copia cruda guardaba, sin decirlo, una capa que esa noche no se usó.* Ya no la guarda.
- *Leer una copia marcada y dejar otra terminaba en 1, que quiere decir «el documento salió».* Termina en 2.
- *Tres frases decían más que su fuente:* el día en que salió el Ramis, quién publica los dos avisos de San Regis y de dónde salen
  los meses con que se eligió la regla. La tabla se rehízo con meses que nadie había mirado.

**Lo que halló la octava revisión, y cómo quedó** (ningún veto; aprueban SEC y ADV, y cinco piden cambios):

- *Una capa vieja podía entrar como nueva aunque lloviera mucho.* Lo hallaron cinco de siete, cada uno por su lado: tras dos noches
  sin guardar, bastaba que la capa 1 siguiera sin correr y faltara la suma más reciente. Ese día no está en el archivo, pero sí
  más atrás en la misma lectura, y nadie lo miraba ahí. Ahora se compara también con las otras capas de la noche.
- *Un día que subió en cero podía entrar como el siguiente.* Una capa casi sin lluvia ya no entra por ser distinta: necesita el
  archivo o las sumas.
- *Un día corregido podía quedar mal para siempre* si las noches completas llegaban cuando de lo guardado solo seguían en línea dos
  días. Con tantas capas a favor como en contra deciden las sumas. El caso salió de un mes que el autor no había mirado, el 1030.
- *Una capa casi seca borraba siete valores de un día con lluvia.* Lo mostró otro grupo de meses sin mirar, del 400 al 439: 1 de 200.
  Con lluvia en tan pocos aparatos, la suma de una sola semana cuadraba por casualidad. Ahora, si otra semana no cuadra, no corrige.
  En los meses 500 a 539, que se miraron después, ninguno de 200 quedó mal.
- *El límite escrito decía menos de lo que pasa,* y las cuentas no tenían su intervalo. Corregido.
- *T240 y T241 ya eran de otro cambio.* Las diez son ahora T301 a T309 y T319: T300 entró a `main` con otro cambio mientras esta esperaba.
- *Sin corregir:* que el SENAMHI corrija un día y no su suma (T309), y que un enlace a lo que «dijo» una autoridad no sea oficial
  (T306). Quedan escritos.

**Lo que hallaron las pruebas nuevas al corregirlo:** en meses inventados con noches malas al azar, 46 de 60 guardaban alguna vez
un valor en otro día. Tres reglas distintas bajaron la cuenta sin llegar a cero, siempre por los días casi secos. El patrón era
buscar el efecto. Leer dos veces quita la causa, y la regla que queda detrás se pudo hacer más corta.

## Compensaciones

Las nueve primeras son de la ronda del 25 y están aquí para que no choquen con otras ramas. Hasta el 28 llevaron los números T170 a
T179, y por unas horas T240 a T249, que ya usaban otros cambios.

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T319 | 2026-12-25 | Los cortes del control de pluviómetros salen de 14 meses de estaciones de Colombia, no del Perú ([estaciones-y-rios](../estaciones-y-rios.md#los-cortes)) | La tasa de falsos (de 1,4 a 4,2 % en 75 días, según a qué se llame sano; 12,3 % si se cuentan todos los que reportan) puede ser otra en los Andes secos o en la costa | El SENAMHI solo deja en línea 15 días. Los coeficientes de allá predicen la lluvia peruana casi igual que los propios (0,432 contra 0,427) | Con un año de `data-estaciones`, o antes si `seguimiento` pasa de 0,5 |
| T301 | 2026-12-25 | El estudio de 45 años compara el rojo con la media del día, no con el pico de unas horas | Una parte de los desbordes «por debajo del rojo» pudo pasarlo unas horas | Es el único registro largo y abierto. Se dice en cada texto que lo usa, y los casos con fecha sí llevan la medida de la hora | Si el SENAMHI abre los caudales por hora |
| T302 | 2026-12-25 | Los desbordes se cargan a mano, con dos enlaces cada uno, y no se leen solos de las noticias | El documento envejece si nadie agrega casos; dice hasta qué fecha llega | La segunda lectura cambió 42 de 266 crecidas, la tercera, 57 de los 80 desbordes, y la cuarta quitó dos casos que ya no se podían comprobar: un lector automático habría publicado esos errores | En abril de 2027, al cierre de la temporada |
| T303 | 2026-12-25 | El control solo busca pluviómetros que marcan cero ([estaciones-y-rios](../estaciones-y-rios.md#límites-de-los-pluviómetros)) | Uno que mide la mitad, o que marca 0,1 mm cada tanto, pasa por sano | Hallar una medida corta pide meses de comparación con las vecinas, y el SENAMHI deja 15 días en línea. El cero es la falla que engaña más: parece un día sin lluvia | Con un año de `data-estaciones` |
| T304 | 2026-12-25 | Solo cuentan los días en que lo más probable era que lloviera | Una avería se halla más tarde: 81 % a los 30 días en vez de 98 % | La versión anterior llegaba a esa cifra sumando muchos días de lluvia poco probable, y así señalaba a los secos de verdad | Con los cortes (T319) |
| T305 | 2026-12-25 | Las capas del SENAMHI tal como llegaron se guardan 90 días, en un artefacto; lo ya leído, para siempre | Un error del lector que se note más tarde no se puede corregir con el original | Pesan unos 400 kB al día, y dentro de los 90 se vuelven a leer con `--capas`. Comparar cada noche con lo ya guardado descubre un cambio de fecha o de unidad, no un error del lector, que se repite igual | Si el lector cambia por un error que no se vio en 90 días |
| T306 | 2026-12-25 | El rojo con que se compara cada río es el más nuevo que se halló del SENAMHI y que él mismo no contradijo después; si no hay, el que le atribuye la prensa o el de la ANA. Uno que no dice de quién es solo se muestra al lado. **Excepción:** en Contamana, Nauta y Requena se usa el de la ANA aunque el SENAMHI publicó uno más bajo en 2013 o 2014. Se revisa a mano | Si el SENAMHI cambia uno, el documento queda viejo hasta que alguien lo note. Va con su fecha. En esas tres se usa el rojo más alto de los dos, de 1,42, 1,49 y 0,72 m más: si el bajo siguiera valiendo, la comparación llegaría tarde; por eso se muestran los dos. Y ninguna prueba compara el enlace con el medio que se cita, ni en los colores ni en lo que «dijo» una autoridad (`dicho`): lo ve quien revisa el cambio. De los 137 colores declarados aquel día, 78 los cuenta la prensa y no un documento del Estado: el dato dice cuál | No publica una tabla vigente que se pueda leer sola. El detalle de sus avisos trae el rojo, pero su sitio no responde a los programas. Si una nota de prensa posterior nombra al SENAMHI, gana a un documento suyo más viejo, y la nota puede estar equivocada: hoy eso decide Ocoña. En las tres de la excepción, en enero de 2026 el SENAMHI puso en rojo casi las mismas cifras de la ANA (132,62, 123,99 y 129,25). En tres años cambiaron al menos Ocoña, Yonán, Tambogrande, Sánchez Cerro y Ñácara | En abril de 2027, con los casos (T302), o si una noticia da otro número |
| T307 | 2026-12-25 | Un pluviómetro que llega con otro código o en otro lugar espera tres noches antes de entrar, igual que uno nuevo a menos de 2 km de otro que esa noche falta. Si son muchos a la vez no entra ninguno. Un aviso que se va solo abre un issue recién a la tercera noche ([estaciones-y-rios](../estaciones-y-rios.md#la-idea)) | Un cambio de verdad se ve tres días tarde, y su racha de ceros empieza otra vez: uno que ya era dudoso puede seguir señalado hasta 15 días con el código viejo, y el nuevo sale sin prueba en su contra. Lo mostró la sexta revisión con San Marcos. Los huecos que el SENAMHI complete en esos días no se recuperan, y uno que nadie conocía y llega sin código puede perder los dos días más viejos. Uno que toque a más del 2 % de la red pide que una persona lo mire. Uno que se muda más lejos y cambia de código a la vez queda con dos nombres | La lluvia de esas tres noches no se pierde, porque el SENAMHI deja 15 días en línea. Aceptarlo enseguida duplicaría la red, y cada copia, a 0 km, le daría la razón a un aparato trabado: pasó en una prueba con las 669 estaciones | Si en tres meses de `data-estaciones` nunca aparece uno |
| T308 | 2026-12-25 | `rios.py` rechaza las formas usuales de escribir «no se desbordó», no todas, en los textos libres de los ríos: nota y lugar de cada caso, qué otro río fue, quién cita un rojo, por qué uno no se usa, qué dijo la autoridad y qué cambió en el cauce | Una frase que tranquilice con otras palabras puede llegar a publicarse si quien revisa no la ve | Ninguna lista de palabras las cubre todas; el revisor halló en cada vuelta una más. Los conteos y las lecturas se arman desde campos con valores fijos, así que el riesgo queda en esos textos libres | Si se cuela una, o si alguien que no sea del equipo empieza a agregar casos |
| T309 | 2026-12-28 | Lo que se lee del SENAMHI se usa solo si dos lecturas seguidas, con un minuto en medio, dicen lo mismo; y una capa entra solo con prueba de su día: el archivo, las sumas de 7 días, o que se vea que ya no es la de ayer ([estaciones-y-rios](../estaciones-y-rios.md#d5-leer-dos-veces-y-que-lo-dudoso-espere)) | El doble de pedidos: 62 por noche; 93 si falta una capa, y hasta 248 si no paran de cambiar. La copia de una noche en que nunca hubo dos iguales no se puede volver a leer. Si el SENAMHI cambia para siempre cómo suma la semana, no entra ningún día nuevo hasta que alguien corrija el lector, y hay 90 días para hacerlo. **Si casi no llueve en el país y faltan sumas, el día nuevo llega tarde:** una noche si falta la más reciente. Si faltan todas, un solo día casi sin lluvia detiene el archivo hasta que vuelvan, aunque después llueva; a las 15 noches ese día se pierde, y hay que rehacerlo desde las copias crudas. Un día puede tener la lluvia de otro hasta la noche siguiente si fallan varias cosas a la vez: no se halló ninguno en 1.260 noches inventadas así, pero los revisores hallaron un caso nuevo cada vez que buscaron. **Y una corrección del SENAMHI no entra, y queda lo primero que publicó, en tres casos:** si en 15 días ninguna noche llega completa, si llueve tan poco que ningún otro día confirma la fecha, o si corrige el día y no la suma de la semana | Leer una sola vez obligaba a adivinar después, y tres rondas de arreglos dejaron siempre algún caso. La sexta revisión halló otro en días secos: se juzgaba una capa solo por los pluviómetros con lluvia en los dos días que se comparan. La séptima vio que rechazar lo que contradice al archivo dejaba mal para siempre un día mal guardado o corregido después. Dejar entrar lo dudoso a la sexta noche, como antes, lo guardaba en el día equivocado si la falla era otra | Si `capas_en_movimiento` o `capas_a_medias` salen más de una vez en un mes |

**Para la próxima:** antes de seguir una rama, mirar quién más la empujó y cuándo. Dos arreglos completos de lo mismo cuestan más
que uno, porque compararlos es otra ronda. Una regla que busca la falla solo ve las que ya se conocen; la que pide una prueba para
guardar también para las que nadie pensó. Y las fallas se prueban juntas: por separado pasaban todas. Y si una fuente puede
cambiar mientras se lee, leerla dos veces antes de escribir reglas para adivinar qué parte era vieja.
