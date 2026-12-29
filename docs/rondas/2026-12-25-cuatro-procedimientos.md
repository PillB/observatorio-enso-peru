# 2026-12-25 · Cuatro procedimientos que faltaban para cuando algo sale mal

Encargo del propietario: cerrar las debilidades abiertas. Esta entrada cubre cuatro cosas que nadie sabía cómo hacer: corregir un
aviso ya mandado por correo, volver a una publicación anterior, saber si n8n corre una versión vieja, y retirar una nota a pedido de
la persona que nombra. Puertas: G0, G1, G1b, G2, G3a (qué datos guarda el retiro: PRL con SEC), G3b, G4, G5, G6, G7, G8 (los
flujos se importan a mano) y G9. Roles: ARC, QRE, SEC y PRL, DOM y DSV, ADV y UXA.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Cada falta se comprobó en el código. Un rojo quitado salía como «baja de rojo» y quien pidió solo los importantes no recibía nada. Volver a una publicación anterior era una frase, y el flujo del boletín tomaba la edición de número menor por una serie nueva: el boletín completo a todos. El recolector de n8n corría el código del 21 de noviembre y nada lo decía. Una nota borrada volvía desde otras tres copias | `test_the_note_would_come_back_from_every_copy_without_the_list`, `boletin.test.mjs` |
| R1 | Meta: cada procedimiento se puede seguir sin saber cómo está hecho el código, y lo que se puede olvidar lo hace o lo avisa el código | Las de cada parte |
| R2 | Se leyó cómo corrigen otros (la falsa alarma de Hawái de 2018), la Ley 29733 y su reglamento, y las guías de Cloudflare y de GitHub para volver atrás. Se miraron las 253 corridas de `main`: nadie había repetido nunca un despliegue | Enlaces en [operaciones.md](../operaciones.md) |
| R3 | Cuatro decisiones con sus alternativas, abajo | Las de cada una |
| R4 | Cinco dudas por decisión, abajo | Las de cada fila |
| R5 | La primera versión de las correcciones se rehízo después de la segunda ronda: una por aviso, con una fila por departamento. `correcciones.py`, `corregir_aviso.py`, `retiradas.py`, `retirar_nota.py`, `n8n_flujos.py`, `sync_issues.py`, `n8n/build.mjs`, `n8n/lib/boletin.js`, `boletin-subs.js`, `merge_history.py` y la pestaña Boletín | Las mismas |
| R6 | La vuelta atrás se ensayó en una computadora con dos publicaciones reales. El retiro, con el histórico real de 29 277 notas. Las correcciones, con 5 000 secuencias al azar que no se usaron para corregir. Mutaciones y suites, en el PR | [Ensayo](../operaciones.md#volver-a-una-publicación-anterior) |
| R7 | El ensayo mostró que después de volver atrás el correo siguiente repite lo que ya salió entre las dos publicaciones (T26). Una corrección ya publicada volvía a quedar en espera si el mismo aviso subía después de verdad: corregido. Las revisiones hallaron más, abajo | `test_the_last_wrong_edition_is_remembered` |
| R8 | Informe en el PR. Sin verificar: los botones de Cloudflare y de GitHub, el envío real por Gmail y la lectura legal del retiro | Sin prueba: es un informe |

**El mismo patrón en otras partes.** «Al momento» prometía de más en el correo de bienvenida, el formulario y seis documentos: el sitio
se actualiza normalmente dos o más veces al día y n8n lo mira cada hora. En Memoria de desastres, un filtro de evento o de temporadas dejaba textos que hablaban de todos los años («Sin registros … 1970 a 2014»):
ahora dicen que hay un filtro puesto (`test_browser.py`).

**Lo que hallaron las revisiones de la primera versión** (nueve sesiones; ocho la detuvieron) y se corrigió:

- La corrección hablaba del aviso entero. Un aviso rojo en cinco departamentos y equivocado en uno se corregía en los cinco, y
  quien vive en los otros cuatro podía creer que el suyo tampoco valía. Ahora dice en qué departamentos y con qué nivel
  estaba mal, y que en los demás no se encontró error.
- Después de volver atrás, los números de edición se repiten. Quien se suscribió mientras lo equivocado estaba en línea se
  quedaba sin el siguiente aviso rojo, y una corrección podía no llegarle a nadie. Ahora las ediciones, las bienvenidas y las
  correcciones se comparan por fecha.
- El primer retiro habría dejado en rojo las pruebas que corren antes de publicar, y con ellas parado el sitio entero, alertas
  incluidas. Y el commit de `data-archive` habría mostrado la nota retirada como la única línea borrada. Las pruebas usan ahora
  su propia lista, y los archivos de cada día se vacían todos.
- Un aviso que el sitio dio por cancelado y volvía no salía como nuevo.
- La hoja impresa del boletín pasaba a dos páginas cuando había un cambio, con corrección o sin ella.
- El flujo del boletín podía estar apagado días enteros sin que nada lo dijera (`n8n-bulletin-quiet`).

**Lo que hallaron las segundas revisiones** (cinco sesiones) y se corrigió:

- Dos correcciones del mismo aviso podían contradecirse: una decía «sin confirmar» y otra «era amarillo», y según el orden salía una
  u otra. Ahora hay una sola por aviso y la siguiente trae la tabla completa.
- Quien escribía la corrección redactaba la frase, y había que revisar que no pareciera «ya no hay peligro». Ahora elige entre
  niveles y motivos fijos.
- El retiro de una nota podía llevarse un aviso oficial de un grupo de noticias, y vaciaba los archivos de cada día aunque la copia no
  se hubiera podido escribir.
- El procedimiento de volver atrás no decía que una corrida programada vuelve a activar el vigilante, ni que una publicación vieja
  trae las notas retiradas después. El del retiro no nombraba las ramas públicas que guardan lo que publican los medios.
- Para un nivel correcto en la fecha equivocada mandaba escribir una corrección que llamaba error a un rojo verdadero.

**Lo que halló la simulación.** Las pruebas escritas a mano pasaban. Al recorrer secuencias al azar aparecieron quince errores más,
cada uno con su prueba. Los de más peso:

- El mismo error dos veces se corregía una sola, porque la segunda corrección decía lo mismo que la primera.
- Quien pidió solo los importantes recibía también cambios menores cuando otro departamento adelantaba el correo, y si uno estaba
  mal no le llegaba su corrección. Ahora recibe solo los importantes, como dice el formulario.
- Si fallaba el correo de una persona, otra podía recibir dos veces la misma corrección, o quedarse sin una.
- Un nivel confirmado que la institución quitó mientras el sitio leía otro más alto seguía en el resumen semanal.
- «Áncash baja de rojo a naranja», con el naranja mal leído, seguía en los resúmenes. Apareció al juntar este cambio con otro, y por
  eso la simulación se repite después de cada unión.

**Lo que hallaron las terceras revisiones** (cinco sesiones; cuatro la detuvieron) y se corrigió:

- El nodo de n8n le pasaba a la biblioteca una lista fija de campos, y faltaba el que dice quién recibió una edición que quedó a medias:
  esa persona se quedaba sin la segunda corrección. Las pruebas y la simulación llamaban a la biblioteca y no al nodo. Ahora el nodo
  pasa el estado entero, y la simulación corre los nodos tal como se importan.
- Quien pidió solo los importantes podía recibir «Nuevo aviso rojo» y no que ya había bajado, si el correo se atrasaba. Lo había
  causado este mismo cambio.
- Una corrección escrita antes de que el sitio dijera algo peor salía contando el nivel viejo. Ahora espera y avisa (`correccion-vieja`,
  T55).
- La frase «baja de rojo» de una edición intermedia seguía en los resúmenes, también para quien nunca recibió el rojo. Ahora cada baja
  guarda qué nivel daba cada aviso, y se dice desde cuál bajó de verdad.
- Una frase con «hoy» se guarda y se lee al día siguiente. Las de este cambio se quitaron, y «amarillo hoy y rojo en los próximos días»,
  que ya estaba en `main`, pasó a decir hasta cuándo dura el amarillo. Eso también estaba mal: lo hallaron las cuartas revisiones, abajo.
- El procedimiento mandaba pegar un titular entre comillas en la terminal, y 451 de las 29 288 notas tienen un apóstrofo.
- «Cero fallas» estaba medido con las mismas secuencias que se habían usado para corregir. Con otras había una de cada mil.

**Lo que halló la simulación con secuencias nuevas**, 7 000 que nadie había mirado: seis fallas, por cuatro causas.

- Un correo que sale tarde decía «Tumbes baja de rojo a amarillo» con Tumbes otra vez en rojo: la segunda subida iba dentro de la línea del
  aviso nuevo, y la frase que junta las ediciones no la veía. **Le pasa hoy al flujo que está en marcha**, sin ningún error nuestro de por
  medio. Ahora esa frase mira el nivel del boletín que se manda (`un correo que sale tarde dice el nivel de ahora`).
- Al revés: con la baja quitada por una corrección, el semanal decía «sube a amarillo» de un lugar que ya no tenía aviso.
- Con una corrección escrita que todavía no había salido, el error siguiente se fechaba una edición tarde
  (`test_an_error_said_while_another_correction_waits_counts_from_its_own_edition`).
- Dos eran de la prueba, que exigía una corrección a quien no sigue ese departamento.

La prueba le creía además a cada corrección la fecha del error. Ahora la compara con lo que el sitio mostraba y con lo que el aviso
decía de verdad, y halló otro caso, en una de cada mil: con una duda que se publicó y se retiró mientras n8n estaba parado, quien
recibió solo el primer nivel se quedaba sin la corrección (`test_a_doubt_that_the_site_no_longer_shows_is_answered_since_its_first_level`).

La simulación comprueba ahora también que ningún correo diga un nivel que ya no es: con la frase de antes, falla en 357 de 1 000
secuencias. Queda como prueba con 120 (`test_correcciones_simuladas.py`). Las tasas con el código final están
[más abajo](#tasas-de-la-simulación).

**Lo que hallaron las cuartas revisiones** (cinco sesiones; tres la detuvieron) y se corrigió:

- «Áncash: amarillo hasta lun 28 dic, 23:59; en los días siguientes llega a naranja», con el naranja de otro aviso desde ese lunes a las
  00:00. Lo que importa es cuándo empieza el nivel más alto, y ahora es lo que se dice: «Áncash: amarillo; llega a naranja desde lun 28
  dic, 00:00» (`test_the_level_of_today_ends_where_a_higher_one_of_another_warning_starts`).
- Un rojo mal leído tapaba una subida cierta a naranja: al corregirlo se quitaba la frase entera, y quien no había recibido el rojo
  tampoco se enteraba del naranja (`test_a_true_rise_under_a_level_read_too_high_is_told`).
- La respuesta a una duda no salía si era la misma que se había dado antes de la duda
  (`test_the_answer_to_a_doubt_goes_out_even_if_it_is_the_first_one_again`).
- Un rojo anunciado para pasado mañana y después cancelado seguía en el correo siguiente. **También le pasa al flujo que está en marcha.**
- Al unir este cambio con `main` se había perdido la regla que esconde en pantalla los textos para el papel.
- Las tasas de T26 no decían con qué secuencias se midieron, y con otras salían el doble.

Ninguna de las cuatro primeras la veía la simulación. Ahora lleva la cuenta del nivel que cree cada persona según lo que leyó, y comprueba
que nadie termine creyendo menos que el naranja o el rojo que hay, que nadie se quede con una duda ya respondida, y que cada «llega a rojo
desde…» coincida con los días de los avisos. Con eso fallaban 29 de 1 000 secuencias, y aparecieron más casos, cada uno con su prueba:

- «Sube a rojo: aviso N° 470 (sube a rojo: Tumbes)», con el 470 en amarillo en Tumbes: el rojo era de otro aviso. **El sitio de hoy
  también puede decirlo** (`test_a_rise_goes_in_the_line_of_the_warning_that_gives_that_level_there`).
- Un correo que sale tarde se saltaba la subida que iba dentro de la frase de un aviso
  (`la subida que iba dentro de la frase de un aviso cuenta en el cambio neto`).
- Después de una corrección que decía «Piura, amarillo», la vuelta a rojo no se contaba: del rojo equivocado al rojo de ahora no había
  cambio (`la subida que sigue a una corrección se cuenta, aunque el nivel sea el de antes de ella`).
- Quien se suscribió entre dos correos no se enteraba de una subida que, desde el último correo de los demás, era una baja
  (`a quien se suscribió en medio, el cambio se le cuenta desde su bienvenida`).

**Lo que hallaron más secuencias**, y desde la unión con el PR 322, avisos que el SENAMHI cancela o reemplaza. Cada caso tiene su prueba:

- El nodo «Guardar estado» le pasaba también una lista fija de campos a la biblioteca, y faltaba el que dice que el sitio volvió atrás.
- Después de volver a una publicación anterior, quien leyó «baja a naranja» en la retirada se quedaba con eso, con el sitio en rojo. El
  primer correo dice ahora los niveles que rigen.
- A quien le llegó una baja en una revisión que no terminó no se le contaba que el lugar volvió a subir.
- Un aviso reemplazado o cancelado lleva en su línea los departamentos que bajan. Si uno estaba mal leído, la corrección no lo tocaba, y un
  correo que salía tarde decía un nivel que ya no era (`la línea de un aviso que terminó dice el nivel de ahora…`).
- Un aviso que se dio por cancelado y volvió salía como «Vuelve a regir» también a quien no supo del primero.
- Un correo de corrección puede salir una edición más tarde que ella. Si ahí decía «sin avisos» y el rojo volvió después, el semanal callaba.
- Si a una persona le llegaba otra vez el rojo equivocado mientras fallaba el correo de otra, la segunda corrección se daba por contada.
- El rojo se puso en duda, el aviso salió del sitio y volvió en amarillo: confirmar ese amarillo no le contestaba a quien leyó «rojo, sin
  confirmar» (`test_the_level_of_a_warning_that_is_back_answers_the_doubt_it_left`).

**Lo que hallaron las quintas revisiones** (cinco sesiones; una la detuvo) y se corrigió:

- El primer correo después de volver atrás decía solo los niveles de hoy. Quien había leído «Cancelado» en la edición retirada no se
  enteraba del rojo que empezaba al día siguiente. Ahora lo dice con su fecha
  (`tras volver atrás, quien leyó «Cancelado» en la retirada se entera del rojo de mañana`).
- Una subida mal leída y corregida quedaba anotada como aviso nuevo, y la cancelación que venía después no se decía
  (`test_a_corrected_rise_does_not_make_the_warning_new`).
- Si fallaba el correo de una persona y salía otra edición, todos leían «Hubo ediciones que este correo no alcanzó a cubrir», y no
  faltaba ninguna (`una edición que ya se leyó en una revisión a medias no se da por perdida`).
- Repetir una duda la fechaba desde un error anterior ya corregido, y salía dos veces
  (`test_a_doubt_does_not_reach_back_to_an_error_already_corrected`). Y la orden no miraba `--decia` al contestar una duda
  (`test_a_level_given_in_decia_wins_over_the_doubt`).
- El correo de la corrección no decía cuándo empieza el nivel que viene, y decía que «sigue» uno que aún no empezaba.
- La revisión de una publicación anterior decía «0 reapariciones» de notas retiradas aunque no hubiera bajado los archivos o la lista de
  esa copia fuera vieja (`test_the_check_does_not_pass_without_having_checked`).

La simulación comprueba ahora también que nadie se quede sin saber que se canceló un aviso que leyó en naranja o rojo, que el rojo que
viene se diga después de volver atrás y que ningún correo diga que faltan ediciones. Con el código de antes fallaban 72 de 1 000 secuencias.

Con eso corregido se midió con 5 000 secuencias nuevas (semillas 30000 a 34999): fallaron ocho. Cuatro eran dos errores más, y los dos son del flujo:

- Piura subía a rojo por un aviso que se cancelaba antes del correo siguiente, y seguía en rojo por otro que volvía a regir. Lo decía solo
  la línea del que volvió, que va en el resumen, y quien pidió solo los importantes no se enteraba
  (`una subida a rojo se dice aunque el aviso que la trajo terminó y otro la repite solo en el resumen`).
- Un aviso que volvía a regir y se cancelaba entre dos correos no se contaba. Quien pidió solo los importantes pudo no saber de la primera
  vez que terminó (`un aviso que terminó y volvió se dice como nuevo a quien no supo de él`).

Las otras cuatro son de la misma clase que las que están escritas debajo de la tabla de [tasas](#tasas-de-la-simulación), que se midió con
otras semillas.

Al unir los avisos de ríos (PR 334), una baja que nadie pudo confirmar no se puede contar como «baja», tampoco después de una corrección ni
al juntar varias ediciones en un correo (`test_a_drop_nobody_could_confirm_still_says_so_after_a_correction`,
`una baja que nadie pudo confirmar no se dice «baja» al juntar varias ediciones`).

**Lo que hallaron las sextas revisiones** (cinco sesiones; dos la detuvieron, por lo mismo) y se corrigió:

- Piura estaba en rojo por un río, la lista de ríos se dejó de leer y otro aviso puso ahí amarillo antes del correo: la frase «no se pudo
  confirmar si el aviso sigue» desaparecía. La simulación no tenía ningún aviso que se dejara de leer
  (`un rojo que nadie pudo confirmar se dice aunque otro aviso haya movido después el departamento`).
- El primer correo después de volver atrás tampoco lo decía, y le mostraba a cada persona los departamentos de todos. Ahora van los
  suyos, con los rojos primero.
- Un aviso que no se pudo leer unos días contaba como uno que bajó, y la respuesta a la duda no le llegaba a quien la había leído
  (`test_a_warning_nobody_could_read_for_a_while_did_not_go_down`).
- `--decia` tampoco se respetaba si otro aviso mantenía el departamento en rojo
  (`test_a_level_given_in_decia_wins_though_another_warning_kept_the_place_red`).
- La corrección decía «el nivel naranja viene de otro aviso» cuando ese otro daba rojo.
- Con n8n apagado mucho tiempo y el correo de una persona fallando, a ella no se le decía que faltaban ediciones.
- Las órdenes con `read` ejecutaban la segunda línea de lo que se pegaba.

La simulación tiene ahora un río que se deja de leer y vuelve en cuatro de cada diez secuencias. Con el código que leyeron esas revisiones
fallaban 18 de 400. Al corregirlo, y al medir otra vez con 5 000 secuencias nuevas (50000 a 54999, cinco fallas), aparecieron tres casos más:

- Un río rojo que se dejó de leer mientras otro aviso también daba rojo ahí no se decía nunca: ese día el departamento no bajó. Al terminar
  el otro, el correo decía «baja a sin avisos». **Le pasa hoy al sitio en línea**
  (`test_a_river_nobody_could_read_under_another_red_is_told_when_that_one_ends`).
- Lo mismo si lo que lo tapaba era un error nuestro, para quien no había recibido ese error
  (`lo que nadie pudo confirmar mientras lo tapaba un error se dice a quien no recibió ese error`).
- El semanal decía «Nuevo aviso rojo» de uno que después nadie pudo volver a leer
  (`la frase de un aviso nuevo dice si después nadie pudo volver a leerlo`).

**Lo que hallaron las séptimas revisiones** (cuatro sesiones; ninguna la detuvo) y se corrigió:

- El primer correo después de volver atrás, y el de la corrección, callaban un rojo que nadie pudo confirmar hoy si otro aviso traía rojo
  para mañana (`tras volver atrás, el rojo de mañana no tapa el de hoy que nadie pudo volver a leer`).
- El rojo de un río se dejó de leer, otro aviso nuevo puso naranja y la lista volvió sin ese río: el correo decía «sube a naranja», y nada
  del rojo que había terminado (`la subida que iba dentro de la frase de un aviso cuenta en el cambio neto`).
- El rojo de un río fue un error nuestro y se corrigió con su lista sin leer. El correo siguiente decía otra vez «estaba en rojo y no se pudo
  confirmar si el aviso sigue» (`test_a_corrected_warning_that_nobody_can_read_keeps_the_level_we_checked`).
- `--decia` no servía si el nivel de antes ya se había confirmado (`test_a_level_given_in_decia_counts_from_the_confirmation`).
- Un aviso que sí terminó no contaba como terminado si ese mismo día otro no se pudo leer ahí
  (`test_a_warning_that_ended_while_another_could_not_be_read_did_go_down`).
- La corrección decía «había un aviso rojo» sin aclarar que es otro.

Una revisión objetó que la simulación mira si alguien cree que hay menos peligro del que hay, y nunca si cree que hay más. Ahora lleva también
esa cuenta (está en la tabla de abajo), y al escribirla apareció un error que le daba por leído a cada persona el nivel de lugares que la frase no
nombra. Con eso corregido fallaban 51 de 1 000 secuencias:

- Un aviso sube a naranja en Piura y Tumbes, y antes del correo siguiente a rojo en Tumbes. El correo decía solo «Sube a rojo… (sube a rojo:
  Tumbes)», y quien sigue Piura no se enteraba de su naranja. **Le pasa hoy al flujo que está en marcha**, en los resúmenes y en todo correo que
  junte varias ediciones (`la subida de un lugar que la frase del aviso ya no nombra se dice aparte`).

**Lo que hallaron las octavas revisiones** (tres sesiones, solo sobre los arreglos de las séptimas; ninguna la detuvo) y se corrigió:

- Un río rojo que nadie puede leer hoy desaparecía si se había corregido antes un error suyo, aunque el rojo fuera de después: se comparaba el
  nivel de la copia guardada con el del error, y no cuándo se leyó. El Boletín decía «sin avisos rojos» y no contaba ninguno sin confirmar.
  Ahora cada aviso sin confirmar trae la hora de su última lectura (`test_a_red_read_after_we_checked_is_not_taken_for_our_error`,
  `test_only_a_copy_with_the_error_takes_the_level_we_checked`).
- Con `--decia` se podía reemplazar una confirmación que todavía no había salido, y quien leyó la duda se quedaba sin la respuesta. La orden
  se detiene y pide publicarla primero (`test_an_answer_that_did_not_go_out_is_not_replaced_by_decia`).
- Al corregir el error que tapaba un río rojo sin leer, la baja que lo decía se borraba de las ediciones
  (`test_a_river_hidden_by_our_error_is_still_told_when_that_is_corrected`).
- «Había otro aviso rojo, distinto de este» se podía leer como distinto del amarillo que se acababa de nombrar.
- La cuenta de quién se queda creyendo un nivel que ya no está dejaba fuera a quien pidió solo los importantes, sin decirlo.

**Lo que halló la comprobación de esos arreglos** (los mismos tres revisores, cada uno solo sobre lo que había pedido) y se corrigió:

- Un río que se leyó mal en naranja, después subió a rojo de verdad y hoy nadie puede leer se contaba bien, pero el correo decía «estaba en
  amarillo» (`test_a_true_red_above_the_error_is_still_told_as_red`).
  El primer arreglo daba por cierto cualquier nivel más alto que el error, y la simulación mostró seis secuencias con una baja que no hubo: vale solo
  para lo que nadie pudo leer (`test_a_level_we_had_only_announced_does_not_stand_as_true`).
- Un rojo leído otra vez después de la comprobación se contaba sin confirmar, y ninguna frase decía dónde
  (`test_a_red_read_after_we_checked_is_not_taken_for_our_error`, `test_only_the_reading_of_that_same_warning_makes_its_level_true`).
- La orden con `--decia` se detenía por una respuesta que ya había salido, si faltaba publicar la fila de otro departamento
  (`test_an_answer_that_went_out_does_not_wait_for_the_row_of_another_place`).
- Con ``told``, un nivel ya dicho salía como «llega a rojo en los próximos días».
- La hoja del Boletín con una corrección pasaba a una segunda página con la letra de GitHub (DejaVu Sans, más ancha); aquí cabía con la nuestra. Se
  achicó un poco más y se probó con esa letra (`test_boletin_each_form_prints_on_one_a4_page`).
- Volver con GitHub a una publicación de la mañana del 28 de diciembre también cerraba incidencias: el paso 5 dice ahora «del 28 o de antes».

**Cinco cosas que usará el cambio del pronóstico de 24 horas del SENAMHI**, que entra después y así no pide importar el flujo otra vez:

- Una baja puede traer en ``why`` su porqué («El pronóstico de 24 horas que regía hasta… le daba rojo.»). Al juntar varias ediciones el flujo
  escribe la frase de nuevo, y ahora lo pone detrás (`el porqué de una baja (``why``), que solo la edición sabe, no se pierde…`). Ninguna edición
  lo trae todavía.
- Una frase igual en dos ediciones, con otros departamentos en cada una, iba solo a los de la última. Va a los de las dos
  (`una frase que se repite con otros departamentos le llega a los de todas las ediciones`).
- Cuando termina un pronóstico y falta el siguiente, la página muestra un nivel más bajo que nadie anunció. El departamento puede traer en
  ``told`` el último nivel que dio el boletín, y el cambio neto se cuenta hasta ese (`mientras falta el pronóstico siguiente, el nivel es el
  último que se dijo…`). Tampoco lo trae todavía ninguna edición.
- Lo que pasó mientras faltaba un pronóstico (regla `pronostico-falta`) se copia tal cual, al final y en el orden en que pasó.
- Al juntar ediciones, un departamento sin nada hoy y con un naranja que empieza otro día decía «baja de rojo a naranja». Dice «sin avisos hoy; llega
  a naranja desde…» (`un departamento sin nada hoy y con un nivel que empieza otro día no «baja a naranja»`). Vale desde ahora cuando el correo junta varias ediciones.
  Si ese día hay un aviso que nadie pudo leer, dice eso en lugar de «sin avisos hoy»; si falta una fuente, solo lo que viene.

**Al unir `main`** (PR 346), otro flujo empezó a pedir publicaciones: `tablero`, si falta en el sitio el pronóstico nuevo del SENAMHI. Al volver
a una publicación de otro día falta siempre, y habría publicado otra vez lo que se acababa de quitar. El paso 6 lo dice, y una prueba falla si
aparece otro flujo que el procedimiento no nombre (`test_going_back_names_every_workflow_that_can_publish_again`).

**Lo que hallaron las mutaciones.** En trece vueltas se rompió el código a propósito en 93, 76, 91, 11, 73, 155, 42, 16, 73, 23, 10, 24 y 18 lugares. Lo que pasó sin que nada
fallara tiene ahora su prueba, o era una condición que sobraba y se quitó. Al escribir esas pruebas aparecieron otros tres errores:

- Una corrección, una duda y otra vez la corrección, con el correo de otra persona fallando siempre: la última se repetía en cada
  revisión (`las tres salen también si ninguna revisión termina`).
- Un aviso salió rojo en Piura y Tumbes antes de que se leyera su mapa, y con el mapa Piura era amarillo. La orden escribía «en Piura
  dijimos nivel amarillo, y es correcto» (`test_a_warning_that_got_its_maps_later_keeps_what_the_mail_said`).
- Al repetir la orden por otro departamento, un rojo que ya se había dado por cierto con `--decia` volvía a contar como error
  (`test_the_level_that_was_wrong_can_be_the_lower_one`).

## Tasas de la simulación

Con el código final y secuencias que no se usaron para corregir. Se repiten con
`ENSO_SIMULA=desde:hasta python -m pytest tests/test_correcciones_simuladas.py`:

| Qué se cuenta | Sin volver atrás: semillas 80000 a 84999 | Volviendo atrás con el correo andando y la corrección escrita después: semillas 5080000 a 5083999 |
|---|---|---|
| Secuencias con alguna falla (T54 sin volver atrás, T26 volviendo) | Ninguna de 5 000. Intervalo del 95 %: hasta 0,7 de cada 1 000 | 52 de 4 000: 9,7 a 17 de cada 1 000 |
| Secuencias en que una corrección se quedó vieja antes de salir (T55) | 25 de 5 000: 3,2 a 7,4 de cada 1 000 | 32 de 4 000: 5,5 a 11 de cada 1 000 |
| Lugares corregidos o puestos en duda que le llegaron a quien no había recibido la frase equivocada (T54) | 8 225 de 73 456: 10,7 a 11,7 de cada 100 | 6 052 de 56 552: 10,2 a 11,2 de cada 100 |
| Secuencias en que alguien que recibe también los cambios menores se quedó creyendo un naranja o un rojo que ya no estaba (T54) | 125 de 5 000: 21 a 30 de cada 1 000 | 104 de 4 000: 21 a 31 de cada 1 000 |
| Lo mismo, a alguien que pidió solo los importantes: una baja no lo es, y no se le manda (T54) | 758 de 5 000: 14 a 16 de cada 100 | 562 de 4 000: 13 a 15 de cada 100 |

En la primera columna se recibieron 111 661 correcciones. Que no fallara ninguna no quiere decir que no pueda pasar: en una medición
anterior (semillas 40000 a 44999) fallaron cuatro, y una de otras 5 000 (64106) falla también con el código final. En casi todas, alguien se
queda sin la respuesta a una duda sobre un aviso que terminó en ese lugar, volvió y se leyó mal otra vez: si ese segundo error no le llegó,
la respuesta tampoco. En una, quien se suscribió con la duda a la vista no recibe el correo que la repite, y la lee en la frase que resume el
boletín siguiente.

Pasó 68 veces en las primeras 1 200 secuencias que alguien creyera un nivel que ya no estaba: 35 lo había leído en un correo de corrección, que
dice también lo que rige ese día, y 28 era un nivel anunciado para los días siguientes que se canceló antes de empezar. El intervalo de los lugares cuenta que los de una misma secuencia se
parecen. La simulación se equivoca mucho más seguido que el sitio, así que las tasas sirven para comparar versiones y no dicen cuántas veces
pasará. Y no usa `--decia`: esa opción se cuida solo con casos escritos a mano.

## Decision red team

**1. Una corrección la escribe una persona y la fusiona el propietario.** Alternativas: deducirla cuando un aviso desaparece (la
institución también cancela los suyos, y se diría «error nuestro» de un aviso verdadero) o mandar el correo a mano desde Gmail
(nadie sabe quién recibió esa edición, y el resumen pendiente lo anunciaría otra vez).

1. Alguien lee la corrección como «no hay peligro». Fixed: el texto empieza por lo que sigue vigente, y todas las frases son fijas:
   nadie escribe una a mano.
2. El correo dice «estaba mal» con el sitio todavía en rojo. Fixed: espera a que el dato esté arreglado y lo avisa
   (`correccion-sin-arreglo`). Trade-off T24: mientras tanto nadie la recibe.
3. Aún no se sabe qué dice la institución, o se sabe de un departamento y de otro no. Fixed: cada fila puede ser «sin confirmar», que
   pide tratar el aviso como vigente y no espera al arreglo.
4. La recibe quien no recibió el error, o dos veces. Fixed: el flujo compara la fecha de lo último que mandó por cada vía y anota
   cada corrección por departamento; la simulación lo recorre con correos que fallan. Trade-off T54: decide por fechas, y a veces la
   recibe quien no leyó la frase equivocada. Trade-off T26: después de volver atrás con el correo andando, alguien puede perderla.
5. Quien cambió su frecuencia después del correo equivocado. Gap: puede quedarse sin ella; el flujo no guarda cada correo. Llega
   tarde para todos: Trade-off T28, y el correo a mano queda como salida cuando no se puede esperar.

**2. Cada flujo lleva su versión, y el del boletín la dice al leer la lista.** Alternativas: preguntarle a n8n por su API (hace falta
otra clave con permiso para ver todos los flujos) o una sola versión para todos (cada cambio del registro pediría importarlos
todos).

1. La versión cambia cada noche con el registro de fuentes, y nadie hace caso. Fixed: el registro no entra en la huella; una prueba
   lo cuida.
2. Anotar la versión falla y con ella la lista. Fixed: la lista sale igual, con prueba.
3. Alguien sin la clave escribe una versión. Fixed: se anota después de comprobar la clave, y solo si parece una versión.
4. El sitio no responde y se abre una incidencia falsa. Fixed: sin respuesta no se dice nada.
5. Los otros flujos. Gap: no dicen su versión fuera de n8n; está escrito en [n8n.md](../n8n.md). El del boletín puede tener la
   versión correcta y estar apagado. Fixed: se avisa si lleva un día sin leer la lista.

**3. Volver atrás se hace desde Cloudflare, con el correo y las corridas parados.** Alternativas: revertir el commit (de 45 a 85
minutos, y si una fuente no contesta repite el valor equivocado) o un botón propio que lo haga todo (otra pieza con permiso para
publicar, sin ensayar).

1. La corrida siguiente vuelve a publicar el error. Fixed: el paso 4 desactiva primero el vigilante, que si no la reactiva.
2. El correo manda el boletín completo a todos. Fixed en el flujo nuevo, con prueba; el paso 1 para el envío mientras n8n tenga el
   viejo. Trade-off T26: lo que salió entre las dos publicaciones se repite una vez.
3. Repetir el despliegue sincroniza las incidencias de entonces y cierra las de ahora. Fixed en `main` (PR 347): las
   incidencias van en `despues-de-publicar.yml`, que no escribe nada si otra corrida más nueva ya terminó. Aquí había una regla propia
   (no sincronizar un informe de más de 4 horas); se quitó, porque ya no hacía falta y habría callado las de una corrida que esperó una
   máquina más de ese tiempo. Gap: las corridas de antes de ese PR llevan el flujo viejo; para esas, el paso 5 manda usar Cloudflare.
4. Se olvida volver a activar algo. Fixed en parte: el paso 8 lo dice en orden. Gap: con los dos flujos desactivados, nada avisa.
5. El paso falla el día que hace falta. Trade-off T27: se ensayó lo que no toca producción; los botones, no.

**4. Las notas retiradas van en una lista pública con claves que no dicen cuáles son.** Alternativas: una lista privada en Cloudflare
(si no responde, la nota vuelve) o borrarla de cada copia (vuelve desde el feed del medio).

1. La lista delata a quien pidió el retiro. Fixed para la lista: guarda HMAC con una clave que solo está en un secreto; un hash
   simple se descubre probando las notas publicadas. Gap: quien guardó el histórico de ayer y lo compara con el de hoy ve qué nota
   falta. No se puede evitar en un sitio que publica sus datos completos.
2. La clave se pierde o falta. Trade-off T25: esa corrida sale sin ninguna nota de prensa, con los avisos oficiales y una
   incidencia.
3. Se lleva un aviso oficial con el mismo titular. Fixed: los feeds de avisos nunca se filtran.
4. Se lleva notas de otra persona. Fixed: la herramienta muestra todas y no toma un titular que se repite por más de siete días.
   Trade-off T29: la pide alguien que no es la persona nombrada, y se retira igual.
5. Queda en el historial de git y en los despliegues viejos. Gap: está escrito qué no se puede borrar, y hay que decírselo a la
   persona.

**Queda pendiente:**

- Importar en n8n los flujos del recolector y del boletín después de publicar (G8). Hasta entonces habrá dos incidencias
  `n8n-flow-old`, y no hay correcciones por correo.
- Crear el secreto `RETIRADAS_CLAVE` antes del primer retiro.
- Que un abogado lea «Retirar una nota a pedido de una persona», también el plazo de dos años del registro privado.
- Que el propietario decida si se ensayan los botones de Cloudflare y de GitHub en el sitio en línea.
- Una dirección donde pedir un retiro o avisar de un aviso equivocado.

**Lo que vieron las revisiones en el boletín de siempre y este cambio no toca.** Cada uno pide su propia ronda:

- Gap: si a un aviso que ya es rojo en un departamento se le agrega otro en rojo desde mañana, no hay edición nueva ni correo hasta que
  empieza ahí. Las ediciones guardan de cada departamento el nivel de hoy, no el que viene. Por lo mismo, si un rojo anunciado para mañana se
  cancela antes y otro aviso mantiene hoy el mismo nivel ahí, el correo dice que ese aviso terminó y no nombra el lugar; y si un río rojo se deja de leer con otro rojo anunciado para
  mañana, solo lo cuenta la frase que resume el boletín.
- Gap: «Piura sube de sin avisos a amarillo» no dice que mañana llega a rojo. Lo dicen la frase que resume el correo y el sitio.
- Gap: quien pidió solo los importantes se entera de que un aviso naranja o rojo no se pudo confirmar solo si el próximo cambio importante de ese
  lugar sale antes que el resumen del día. Si no, después puede leer «Piura baja a sin avisos». Y a quien leyó «no se pudo confirmar» nadie le dice después que el aviso terminó: el sitio deja de mostrarlo sin confirmar.
- Gap: si se corrige un aviso de ríos con su lista sin leer, el Boletín dice el nivel que se comprobó, y las demás pestañas siguen mostrando
  la copia con el nivel equivocado, sin confirmar. Si el sitio leyó otra vez ese nivel después de la comprobación, el Boletín también lo cuenta
  sin confirmar, y el correo siguiente puede decir «estaba en rojo y no se pudo confirmar» de lo que la corrección llamó un error. Se prefiere
  eso a callar un rojo que volvió a ser cierto.
- Gap: «Vuelve a regir el aviso rojo» va en el resumen del día, así que quien pidió solo los importantes, y ya había leído «Cancelado», se
  entera cuando el rojo empieza.

- Gap: con una sola edición, o en la línea de un aviso que terminó, un departamento sin nada hoy y con un naranja que empieza mañana todavía dice
  «baja a naranja». Lo primero lo cambia el PR del pronóstico de 24 horas; es de antes, y dice de más y no de menos.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T24 | 2026-12-25 | La corrección de un aviso ya mandado espera a que el sitio deje de mostrar el nivel equivocado, y nadie puede saltarse esa espera | Si el arreglo del dato tarda, quien recibió el correo sigue con el aviso equivocado | Un correo que dice «estaba mal» con el sitio todavía en rojo deja a la persona sin saber a cuál creerle. Si no se sabe qué dice la institución, la corrección «sin confirmar» sale sin esperar. Tampoco espera la de un aviso de ríos cuya lista hoy nadie puede leer: el sitio ya no lo cuenta como vigente | Si una corrección esperó más de dos horas |
| T25 | 2026-12-25 | Si la lista de notas retiradas no se puede leer (falta su clave), la corrida publica los avisos oficiales, con sus correcciones de lugar, y ninguna nota de prensa. La cosecha de Memoria se detiene | Un día sin prensa ni su histórico por un secreto que falta | Lo contrario publica otra vez la nota que se prometió retirar. El histórico vuelve entero cuando la clave está | Si pasa más de una vez |
| T26 | 2026-12-25 | Después de volver a una publicación anterior, el correo siguiente repite los avisos que salieron entre las dos y dice los niveles de ahora y los que vienen | Quien ya los recibió los recibe otra vez, en un solo correo, y quien recibe el resumen diario o semanal puede recibir la corrección de una edición que no le llegó. Si nadie paró el envío ni escribió la corrección antes de volver, alguien puede quedarse sin ella, recibirla dos veces o no saber que un aviso se canceló: pasó en unas 13 de cada 1 000 secuencias simuladas ([tasas](#tasas-de-la-simulación)). Y si los datos arreglados son iguales a los de esa publicación, no hay edición nueva: nadie recibe nada hasta que cambie otra cosa, y hay que escribir a mano | Antes recibía el boletín completo. Callarlos exige guardar cada correo de cada persona, y un aviso repetido hace menos daño que uno perdido | Si alguna vez se vuelve atrás de verdad |
| T27 | 2026-12-25 | La vuelta atrás se ensayó en una computadora, sin tocar los botones de Cloudflare ni de GitHub | Puede fallar un paso que aquí no se ve: un permiso, un botón que cambió de nombre | Ensayarlo cambia el sitio que la gente está mirando durante un aviso rojo, y eso lo decide el propietario | Cuando el propietario elija una fecha sin avisos rojos |
| T28 | 2026-12-25 | La corrección de un aviso ya mandado sale por el mismo camino que los avisos: una fusión, una publicación y la revisión de n8n | Tarda hasta dos horas y media después de fusionada, y antes hay que esperar a quien fusiona | Un camino más corto (un botón que mande correos a todos) puede mandar por error a toda la lista, sin que nadie más lo lea. Si no se puede esperar, el procedimiento da el correo a mano | La primera vez que se use |
| T29 | 2026-12-25 | Una nota deja de mostrarse el día que llega el pedido, sin pedir el DNI | Alguien puede hacerse pasar por la persona nombrada y esconder unos días una nota cierta | La nota sigue en su medio, los avisos oficiales nunca se retiran y un retiro equivocado se deshace. Guardar copias de DNI es un riesgo mayor para quien pide | Si llega un pedido falso, o más de cinco en un mes |
| T54 | 2026-12-25 | La corrección de un aviso ya mandado se decide por fechas, no por un registro de cada correo de cada persona | A veces la corrección le llega a quien recibió correos de esas fechas pero no la frase equivocada: 11 de cada 100 veces en la simulación ([tasas](#tasas-de-la-simulación)), que se equivoca mucho más seguido que el sitio. Y la confirmación de un amarillo no le llega a quien pidió solo los importantes. Al revés, alguien puede quedarse sin la respuesta a una duda (en 4 de 5 000 secuencias de una medición y en ninguna de 5 000 de la última): si el aviso terminó ahí, volvió y se leyó mal otra vez sin que ese segundo error le llegara, o si se suscribió con la duda a la vista y no recibió el correo que la repite. Si se confirma un nivel y después lo leemos más alto por error, quien solo recibió el primero no se entera cuando el aviso baja. Si un aviso se extiende a un departamento que otro ya tenía en ese nivel, ninguna edición lo anuncia: la corrección cuenta desde la primera que lo dijo, y quien antes de esa recibió solo el boletín completo (el de bienvenida) no la recibe. Y en unas 25 de cada 1 000 secuencias alguien que recibe también los cambios menores se queda creyendo un naranja o un rojo que ya no está; con quien pidió solo los importantes, que no recibe las bajas, pasa en unas 15 de cada 100 | Guardar qué frase le llegó a cada persona exige llevar un historial de cada suscriptor. Una corrección de más dice algo cierto; una de menos deja a alguien con el error. Creer que hay más peligro del que hay hace menos daño que lo contrario | Si alguien se queja de una corrección que no entiende |
| T55 | 2026-12-28 | Una corrección que se quedó vieja (antes de salir, el boletín dijo algo peor de esos departamentos) espera a que una persona repita la orden | Mientras tanto nadie recibe la corrección: pasó en unas 5 de cada 1 000 secuencias simuladas, y en 8 si además se volvió atrás ([tasas](#tasas-de-la-simulación)) | El nivel más alto pudo ser cierto, y el programa no lo sabe: si se corrigiera solo, llamaría error a un rojo verdadero. La incidencia `correccion-vieja` lo avisa en esa misma corrida | Si una estuvo así más de dos horas |
