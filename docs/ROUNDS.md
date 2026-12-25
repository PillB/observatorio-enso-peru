# Registro de rondas

Una entrada por tarea, la más nueva arriba, con los pasos R0 a R8 de [AGENT.md](../AGENT.md), sección 2. Sirve para que
la tarea siguiente empiece por lo que ya falló. Si un paso no aplica, se escribe por qué.

## 2026-12-25 · Quién mueve un aviso oficial, qué dice el correo y qué se guarda

Encargo del propietario: revisar y cerrar las debilidades abiertas del inventario de T5. Esta entrada cubre las consolas,
el boletín y la suscripción. Puertas: G0, G1, G1b, G2, G3a, G3b, G4, G6, G7, G8 (el flujo de n8n se importa a mano) y G9.
Roles: ARC, QRE, SEC, ADV, PRL, DOM, UXA y DSV.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se comprobó cada punto en el código antes de tocarlo. Uno ya estaba arreglado (el correo de prueba cuenta en el tope del día) | La que ya existía en `boletin-subs.test.mjs` |
| R1 | Metas: una corrección de un revisor no quita un aviso oficial de un departamento; el correo dice cuándo lo trae un solo canal; el formulario dice por dónde pasan los datos; el flujo de confirmación no manda más texto que el suyo; la IP tiene plazo | Escritas antes y fallando en `main` |
| R2 | Se midieron las ediciones 73 a 86 del boletín: 43 cambios rojos o naranjas, 36 de una institución y 12 de un canal | `test_the_documented_counts_come_from_the_reviewed_editions` |
| R3 | Cuatro decisiones con sus alternativas. Detalle abajo | Las de cada una |
| R4 | Cinco dudas por decisión, abajo | Las de cada fila |
| R5 | `geo-console.js`, `geo_overrides.py`, `corroboracion.py`, `boletin.py`, `boletin.js`, `correo-corto.js`, `sesion.js` y `boletin-subs.js` | Las mismas |
| R6 | Una mutación por prueba. El flujo de confirmación se corrió en un n8n 2.44.4 de verdad, hasta la puerta de Gmail. Con los datos del 24 de diciembre, el boletín de `main` y el nuevo dan los mismos niveles, cambios y orden: solo cambian la frase, la nota y sus campos | `n8n/test/e2e-confirmar.sh` y una comparación de una vez |
| R7 | Qué pasa si el sitio se publica antes que el flujo nuevo, o al revés: el sitio manda también los campos del flujo anterior; el flujo nuevo rechaza, con el motivo escrito, un pedido sin tipo | `e2e-confirmar.sh`, pedido sin tipo |
| R8 | Informe en el PR. Sin verificar: el envío real por Gmail y la lectura legal del aviso de privacidad, que le toca a un abogado | Sin prueba: es un informe |

**Lo que frenaron las revisiones.** La primera versión decía «una sola fuente» y pasaba todas sus pruebas. Tres sesiones
la vetaron: dijo que nadie más llevaba un aviso rojo de huaicos que el boletín N° 258 del COEN también anunciaba, sin nivel
único; siguió diciéndolo de un aviso respaldado en parte de sus departamentos; y dejó de decirlo cuando un mensaje solo
enlazaba un aviso real de otro lugar. Se cambió la regla y la frase, que ahora nombra el canal leído. Las pruebas anteriores
usaban avisos inventados con un nivel cada uno; las de ahora usan los del 24 de diciembre.

La segunda versión también se vetó, tres veces de nueve. Un mensaje que enlazaba un aviso real todavía se respaldaba con los
mapas de ese aviso, aunque hablara de otro peligro o de tres semanas: el registro de los mapas se armaba con las palabras del
mensaje. Y un aviso de tres días cuyo rojo terminó ayer decía «rojo, leído en un solo canal» aunque lo llevaran cuatro. Las
pruebas no lo vieron porque sus avisos inventados no traían mapas, y la corrida siempre los pone. Cada arreglo suelto dejaba
otro caso, así que se cambió la base: cada canal responde solo por su propio registro, y un número o un enlace no prueban nada.

La tercera se vetó tres veces de siete, y con eso se volvió a R1. Un mensaje sin lugares, o con el nivel tomado de un aviso que
hoy ya bajó, salía sin marca y sin ningún canal que lo llevara. Las tres versiones compartían un supuesto: agregaban la marca en
los casos conocidos, y lo que nadie había previsto salía como si estuviera confirmado.

- **Meta nueva:** sin marca quiere decir que dos canales dicen lo mismo, siempre.
- **Alternativas:** agregar los dos casos que faltaban, que es lo que ya había fallado dos veces; nombrar los canales de todos los
  avisos y no marcar ninguno, que obliga a quien lee a juzgar cuántos bastan; que la marca sea lo normal y se quite con prueba
  (elegida).
- **Cinco dudas.** ¿Marca de más los avisos reales? Fixed: las 461 lecturas reales quedan igual, y una prueba exige que los
  verdaderos no la lleven. ¿Queda otro caso sin prever? Fixed: ya no se prueban casos sino propiedades, sobre 58 800
  combinaciones de lo que un mensaje puede decir, enlazar y tener al lado; la suite corre 8 000 cada vez. ¿Y si la prueba repite
  el error del código? Fixed: quién más dice cada cosa está escrito a mano en la prueba. ¿Y si se quita sola cuando el aviso baja
  o se cancela? Fixed: `test_a_past_warning_keeps_its_mark_when_nobody_backed_it`. ¿Y si el peligro de más es uno que el boletín no
  sigue? Fixed: también cuenta.
- **La versión vetada, con las pruebas nuevas:** fallan 22 de 34.

La cuarta, ya con la marca como lo normal, se vetó dos veces de siete. Un rojo de verdad en Tumbes todavía respaldaba uno
de Lima cuando el nivel no era hoy el de ningún departamento, porque ahí se miraba el aviso entero y no el lugar; y un cambio de
ayer perdía su marca cuando el aviso de hoy ya hablaba de otra región. La prueba de las 58 800 combinaciones no lo vio porque lo que
yo escribí a mano como verdad no tenía lugar ni nivel: decía quién habla de lluvias, no dónde ni cuánto. Además daba por
cierto que un aviso sin asunto es de lluvias, y uno real de calor servía de segundo canal. Se conservó la premisa y se cambió:

- **Qué se compara:** todo se prueba lugar por lugar y con su nivel, también el nivel que ya pasó, y el aviso entero deja de existir
  como caso aparte. Cada cambio guarda lo que dijo, y su marca se quita solo si hoy otro canal dice eso mismo.
- **Qué se escribe:** la frase de un cambio se arma con lo que se comprobó y no con el título del mensaje.
- **Qué se prueba:** la verdad escrita a mano dice canal, peligro, departamento y nivel de hoy y de antes. Eran 138 600 combinaciones de un
  aviso (la suite corre 9 000), lo mismo para los departamentos que suben, y pares de ediciones seguidas. La versión vetada falla en 841 de
  15 000 combinaciones; la nueva, en ninguna.

La quinta se vetó cuatro veces de siete. Lo que dice de un aviso resistió; lo que dice de un departamento, no. «Lima sube a rojo:
lluvias» tomaba el rojo de pasado mañana como prueba del de hoy, callaba los peligros sin respaldo y se aplicaba solo a los avisos
que se llaman naranjas o rojos: uno que se llamaba amarillo y enlazaba mapas rojos pasaba sin marca. Además, una fila de la tabla que
dice «costa norte y sierra» daba su rojo a 19 departamentos. La premisa se conservó y se llevó a la frase del departamento:

- **Alternativas:** callar el peligro sin respaldo, que esconde uno verdadero; dejar una sola marca para todo el departamento, que pone
  en duda lo que sí llevan dos; decir todos los peligros y marcar solo el que lleva uno (elegida).
- **Qué cambia:** la frase se arma con los avisos que hoy dan ese nivel, uno por uno, y guarda cada uno con lo que le falta. Una región
  de la tabla solo anuncia. «Ya rige», «Sube a…» y «Cancelado» dicen el nivel, los lugares y el título del día y de la fila que los da.
- **Cinco dudas.** ¿Queda un peligro callado? Fixed: `test_no_hazard_in_force_is_left_out_of_a_rise`. ¿Y uno sin marca que nadie más dice?
  Fixed: `test_what_a_department_does_not_mark_has_two_channels_that_say_it_that_day`. ¿Marca de más los avisos reales? Fixed: las 461 lecturas de
  diciembre quedan igual. ¿Y si dos canales dan el mismo nivel en días distintos? Se aceptó, y la revisión siguiente mostró que era el error de fondo. ¿Y si el archivo de la edición anterior
  viene dañado? Fixed: `test_a_broken_past_proof_does_not_stop_todays_edition`.
- **Qué se prueba ahora:** 291 060 combinaciones y 20 000 pares de ediciones, una vez y completas, sin ninguna mala; la suite corre una
  muestra. La versión vetada falla en 2 301 comprobaciones de 4 000 combinaciones y en 26 de las 91 pruebas del archivo.
- **Por qué no lo vieron las pruebas:** los avisos inventados al lado tenían todos la fecha de hoy, y nadie probaba qué callaba la frase.

La sexta se vetó cuatro veces de siete, y fue la tercera seguida con la marca como lo normal. AGENT.md manda entonces dejar de
arreglar y volver a R1.

- **Qué tenían en común las tres:** cada una resumía el aviso antes de compararlo. La cuarta, en un aviso para todos sus lugares; la
  quinta, en un departamento para todos sus avisos; la sexta, en el nivel más alto de los días que quedan y un solo par de fechas. El
  SENAMHI no publica eso: publica un mapa por día. Con ese resumen, el rojo del 25 en Tacna respaldaba un mensaje falso que lo daba
  para el 23, y «Cusco sube a naranja, desde el 24» era falso, porque sus mapas lo dan el 26 (148 de 237 horas de departamento con
  «desde» llevaban un día que no era). También se confundían dos cosas en un cero: «lo anuncia sin decir su nivel» y «su nivel es menor».
- **Meta nueva:** un nivel pertenece a un lugar y a un día; el peligro, los lugares, la fecha y la marca de una frase salen de la misma
  casilla.
- **Alternativas:** nombrar siempre los canales sin probar niveles, que deja sin duda visible un mensaje que enlaza un aviso real;
  quitar las fechas y los lugares de las frases, que calla lo que más sirve para prepararse; comparar casilla por casilla (elegida).
- **Cinco dudas.** ¿Marca de más los avisos reales? Fixed: las 461 lecturas de diciembre y las 178 de noviembre quedan igual. ¿Y si un
  canal no trae el día, como un mensaje o una fila? Fixed: su nivel vale solo si sus fechas no pasan de las del aviso
  (`_single_level`); si no, lo anuncia. ¿Y si un canal anuncia un aviso menor? Fixed: no respalda
  (`test_a_row_of_a_lower_level_does_not_back_a_red_of_the_maps`). ¿Y si el respaldo de otro día llega mañana y borra la marca de ayer?
  Fixed: cada cambio guarda el día de cada nivel (`test_a_red_of_friday_in_the_maps_does_not_back_one_of_wednesday`). ¿Y si dos canales
  dan rojo el mismo día en provincias distintas? Trade-off T46.
- **Qué cambia en lo que se lee:** los peligros van antes que la marca, porque el asunto se corta y dejaba solo el dudoso; se nombran
  solo los lugares con el nivel más alto; el correo que junta varias ediciones conserva peligros, marca y fecha; el titular lleva la
  marca y el día de su nivel.
- **Qué se prueba:** la verdad escrita a mano dice el nivel de antes, de hoy y de mañana, y hay mapas que suben, que bajan y que llegan a
  otro lugar. Son 449 820 combinaciones, una vez y completas, sin ninguna mala. La revisión midió en la versión vetada 77 avisos de 3 074 y
  131 subidas de 2 399 sin marca y sin prueba.
- **Por qué no lo vieron las pruebas:** ningún mapa inventado subía de nivel de un día al siguiente, y los reales del repositorio, que sí
  suben, solo se usaban para contar marcas.

**Decision red team: nombrar el canal o esperar a la segunda fuente**

Alternativas: esperar a la segunda fuente oficial; esperar un plazo corto y mandarlo igual; mandarlo al momento con la
marca «una sola fuente»; mandarlo al momento y decir en qué canal se leyó (elegida).

1. ¿Y si el canal único está equivocado o lo tomó un tercero? El correo sale. Trade-off T18.
2. ¿Y si dos canales copian al mismo, o uno solo enlaza al otro? Contarían como dos sin serlo. Fixed: la copia del INDECI
   y el GeoServer cuentan como uno, y los mapas y la tabla responden solo por el peligro, las fechas y los lugares de su
   propio registro (`test_the_maps_vouch_only_for_their_own_hazard_and_dates`, `test_a_river_number_backs_only_a_river`). Un
   aviso verdadero que dice más que los mapas lleva la marca: Trade-off T46.
3. ¿Y si el segundo canal no dice el nivel, como los boletines del COEN? Fixed: basta que lo anuncie si el nivel sale de
   los mapas o de la tabla; un nivel que solo dice un mensaje necesita otro canal con ese nivel.
4. ¿Y si la frase hace que la gente no haga caso? Trade-off T42.
5. ¿Y si se pierde en un camino (WhatsApp, hoja impresa, n8n), o queda después de que otro canal lo confirme? Fixed: sale de
   un solo campo, hay una prueba por cada salida, y se quita también de los cambios ya publicados.

**Decision red team: quién mueve un aviso oficial**

Alternativas: que la corrección de un revisor espere el visto bueno de quien administra; que solo valga hacia más
departamentos y nunca hacia menos; que solo la cuenta que administra pueda hacerla (elegida).

1. ¿Y si alguien se salta la página y escribe a la API? Fixed: lo decide el servidor, y también la actualización diaria
   al leer las correcciones guardadas (`test_geo.py`, `geo_console.test.mjs`).
2. ¿Y si una corrección vieja de un revisor ya está guardada? Fixed: la lectura no la aplica y abre una incidencia.
3. ¿Y si quien administra no está, o su cuenta cambia de nombre o de rol? Trade-off T19 y Trade-off T44.
4. ¿Y si hay tantas noticias que el aviso no cabe en la lista de la consola? Fixed: la lista de avisos oficiales se arma
   con todos los de los últimos 120 días, no con los que caben (`test_geo.py`).
5. ¿Y si el error lo comete quien administra? Fixed: cada cambio suyo sobre un aviso oficial que sigue en el mapa abre una
   incidencia (`override-moved-warning`).

**Decision red team: qué manda el flujo de confirmación y cuánto**

Alternativas: firmar el HTML que manda el sitio; una lista de textos permitidos; que el flujo escriba el correo y el sitio
mande solo el tipo y la clave (elegida). Para los topes: solo por conexión; un reto visual de un tercero, que agrega un
servicio y otro dato personal; por conexión, por red y con la mitad del día reservada a conexiones nuevas (elegida).

1. ¿Y si se filtra el secreto del disparador? Fixed: solo se puede pedir uno de los tres correos escritos en el flujo, y
   hay un tope por día (`e2e-confirmar.sh`).
2. ¿Y si el texto del sitio y el del flujo se separan? Trade-off T43. Los dos salen de `correo-corto.js`.
3. ¿Y si alguien cambia de dirección en cada pedido? Fixed: en IPv6 se cuenta el /64 y el /48, no cada dirección
   (`boletin-subs.test.mjs`).
4. ¿Y si el tope por red frena a quien no hizo nada? Trade-off T41. El mensaje lo dice y ofrece otra forma.
5. ¿Y si el sitio tiene otra dirección? Fixed: el flujo la toma de `N8N_SITE_URL`, como los demás (`lib.test.mjs`).

**Decision red team: qué responde una baja**

Otra revisión halló, en una copia local, que «Borrar mis datos» decía que se borró y no borraba, y que un enlace viejo decía «no
recibirá más boletines» a quien los seguía recibiendo. Se repitió antes de tocar nada.

Alternativas: mandar a la página la clave de baja junto con las preferencias, que reparte una clave más; buscar por correo a quién
fue de un enlace viejo, que obliga a firmar toda la lista en cada pedido; aceptar la clave de preferencias de la misma fila y decir
la verdad cuando no se borró nada (elegida).

1. ¿Y si la respuesta revela quién está suscrito? Fixed: una clave dañada, una de otro uso y la de una fila que ya no está reciben
   la misma frase (`una baja que no borró nada lo dice, sin revelar si esa suscripción existe`).
2. ¿Y si alguien recibe reenviado el enlace de preferencias y borra a otro? Does not apply: con ese enlace ya podía dejarlo sin
   avisos cambiando la frecuencia y los departamentos, y el enlace de baja va en el mismo correo.
3. ¿Y si el programa de correo repite el pedido de baja? El segundo recibe 404 y la persona ya está fuera. Does not apply: hoy ese
   pedido no se usa, porque el nodo de Gmail no deja poner la cabecera.
4. ¿Y si sirve la clave de confirmar, que va en un correo que cualquiera puede pedir para otro? Fixed: no sirve (la misma prueba).
5. ¿Y si la página vuelve a decir algo que no pasó? Fixed: la prueba compara lo que dice con la lista que lee n8n
   (`test_erasing_from_preferences_erases_and_an_old_link_says_it_did_not`).

**Decision red team: cuánto se guarda del ingreso a las consolas**

Alternativas: no guardar la IP; guardar un código que cambia cada día, que no sirve para ver si dos ingresos vienen del mismo
lugar; borrarla a los 30 días (elegida).

1. ¿Y si un ingreso ajeno se descubre después? Trade-off T40.
2. ¿Y si alguien escribe su contraseña en la casilla del nombre? Fixed: el nombre de un ingreso fallido que nunca fue de
   una cuenta se borra en la limpieza siguiente (`geo_console.test.mjs`).
3. ¿Y si nadie entra y la limpieza no corre? Fixed: la mueven también la lectura diaria y el envío de cada hora.
4. ¿Y si la limpieza falla? Fixed: va aparte; el ingreso y la lectura salen igual y se reintenta.
5. ¿Y si el secreto de cuentas está mal pegado y parece que no existe ninguna? Fixed: sin cuentas no se borra ningún
   nombre.

**Lo que enseñó:**

- Una frase sobre otras fuentes («nadie más lo dice») es falsa en cuanto una no se leyó o lo dice de otro modo. Es más
  seguro decir lo que el observatorio hizo («leído solo en…»).
- Una regla que se arregla caso por caso y vuelve a fallar pide cambiar lo que supone. Suponía que citar un aviso es decir lo
  mismo que él y, después, que lo no previsto está bien. Lo no previsto tiene que caer del lado que avisa.
- Los códigos de una fuente no siempre se escriben igual: el SENAMHI manda la lluvia como `1` y como `01`. Se comparan sin el
  cero, y uno desconocido abre una incidencia en vez de contar como «otro peligro».
- Una prueba con un aviso inventado tiene que pasar por lo mismo que la corrida: aquí le faltaban los mapas.
- Una prueba de propiedades vale lo que vale la verdad que tiene escrita. Si no dice dónde ni cuánto, no puede ver un error de
  lugar o de nivel, por muchas combinaciones que corra.
- Para no revelar un dato basta decir la misma frase cierta en todos los casos. Responder «listo» siempre también lo esconde, pero
  miente a quien pidió algo.
- El enlace del formulario a «Sus datos» abría la portada: el sitio lee toda dirección con `#` como una pestaña. Ninguna
  prueba lo pulsaba.
- El aviso de privacidad nombraba menos servicios de los que tocan la dirección, y ninguna prueba lo comparaba con el
  camino real. Ahora una prueba saca de los flujos quién manda el correo, y otra compara lo que el texto dice guardar
  con las columnas de la tabla.
- La prueba del formulario fallaba a veces: usaba la versión del sitio que tocaba por sorteo, y en la B la sección está
  plegada. Ahora fija la versión y prueba las dos.

**Queda pendiente:**

- Volver a importar los dos flujos del boletín en n8n, después de publicar el sitio. Al hacerlo se quitan del pedido los
  campos del flujo anterior.
- Quién responde por los datos y a qué dirección escribir, la revisión de un abogado, y si hay que escribir a quienes se
  anotaron con el texto anterior.

## 2026-12-25 · Los avisos del SENAMHI que el sitio no mostraba

Encargo del coordinador, urgente: faltaba el aviso rojo 537 (lluvias en Arequipa, Moquegua y Tacna desde el 26). Al medirlo
faltaban siete de los nueve avisos meteorológicos del SENAMHI, y el 532 era rojo desde esa misma medianoche.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Dos causas distintas. (1) La lista de alertas guardaba las 60 entradas más nuevas sin mirar si seguían vigentes: los reportes de daños de dos días sacaron los avisos 530, 531 y 532, un aviso de oleaje fuerte, uno de viento, un río en naranja y un volcán en naranja. (2) La tabla del SENAMHI, que el Perú copia cada noche, solo daba el nivel a lo que Telegram o el COEN ya habían difundido: nadie repitió 535, 536, 537 y 538. Además, con la tabla el mapa contaba dos veces los avisos 533 y 534 | `test_every_warning_in_force_at_senamhi_is_on_the_site_with_its_level` falla con el código anterior (2 de 9) |
| R1 | Meta: todo aviso que el SENAMHI tiene vigente o emitido está en el sitio, una sola vez, con su nivel. Puertas: G1, G1b, G2, G4, G5, G6 y G7. Roles: ARC, QRE, SEC y PRL, DOM y DSV, ADV y UXA | La misma |
| R2 | Respuesta real del servicio de avisos (25-12, 03:46 UTC), histórico publicado de los 7 días y los mapas de los nueve avisos en el GeoServer del SENAMHI | Fijaciones con su origen en el encabezado de la prueba |
| R3 | Tres rutas, abajo | Abajo |
| R4 | Cinco objeciones por decisión, abajo | Abajo |
| R5 | `sourcefeed.direct_avisos` y `_fit`; `avisoKey` usa el número de la tabla; «lluvia en la selva» cuenta como lluvia; la vigencia toma la hora que da el SENAMHI, también en lo que llegó por Telegram o por el COEN (el 534 empezó a las 10:00) | `tests/test_avisos_directos.py`, `zona.test.mjs` |
| R6 | Mutaciones, suite completa y el sitio en el navegador con los datos de esa noche. Resultados en el PR | En el PR |
| R7 | Si la copia del Perú falta, llega sin la lista o la trae vacía o con filas ilegibles: los avisos que salieron de ella se conservan de la publicación anterior hasta que terminen, la lista figura entre las fuentes que no respondieron (en el sitio y en el boletín) y se abre una incidencia (`senamhi-avisos-unread` era una nota). Un aviso nuevo que nadie difunda no se ve hasta la copia siguiente. Queda para el cambio siguiente: buscarlo en el GeoServer del SENAMHI, que responde desde fuera del Perú | `test_a_run_without_the_list_keeps_the_warnings_still_in_force_and_announces_no_drop`, `test_a_list_that_was_not_read_is_named_among_the_sources_that_failed`, `test_an_unreadable_row_or_an_empty_list_does_not_end_a_red_warning` |
| R8 | Informe en el PR | Sin prueba: es un informe |

### Decision red team

**1. El aviso se publica desde la tabla cuando no llegó por otro lado.** Alternativas: poner los dos avisos a mano (el
siguiente volvería a faltar) o tratar la tabla como un feed más de noticias (cada aviso saldría además en el histórico y en
los grupos de noticias, con más piezas que probar antes de la medianoche).

1. Telegram lo repite después y sale dos veces. Fixed: `test_when_telegram_repeats_it_later_the_direct_copy_goes_away`; el boletín y el mapa agrupan por año y número, también cuando el número solo está en el mapa del nivel. Queda el mensaje que nadie reconoce (T72).
2. Un mensaje «en este momento» que cita el aviso lo tapa. Fixed: `test_a_message_that_only_cites_a_warning_does_not_hide_it`.
3. Un aviso terminado sigue en el mapa. Fixed: `test_a_direct_warning_lasts_until_midnight_in_lima_of_its_last_day`.
4. Los lugares salen de las regiones del título y pintan de más. Does not apply: con los mapas del SENAMHI mandan las zonas; sin ellos se marca «≈», como ya pasaba con Telegram.
5. La copia del Perú tiene horas de atraso. Gap: un aviso emitido después de la copia de la noche espera a la siguiente o a que alguien lo repita; lo cierra el cambio siguiente.

**2. Lo vigente no cuenta para el límite de 60.** Alternativas: subir el límite (se volvería a llenar: desde hoy el COEN
trae más reportes por día) o quitarlo (118 entradas en 7 días, casi todas pasadas).

1. Una semana con muchos avisos hace una lista larga. Trade-off T70.
2. Los reportes de daños más viejos salen antes. Trade-off T70.
3. Un aviso emitido hace más de 7 días que sigue vigente. Gap: la ventana de 7 días no cambió; los del SENAMHI salen igual de su tabla, los de otras instituciones no.
4. «Próximo» o «en curso» se pierde. Fixed: `IN_FORCE` los incluye y `test_newer_damage_reports_never_push_out_a_warning_in_force` lo prueba.
5. El límite deja de funcionar. Fixed: `test_the_limit_still_holds_for_what_is_over_and_keeps_the_newest`.

**3. La vigencia toma la hora de la lista.** Alternativas: días completos (el 534 saldría vigente diez horas antes) o la
hora del mapa de cada día (hay que leer el GeoServer antes de saber si el aviso sigue vigente).

1. El SENAMHI escribe la hora de otra forma («hrs», «p. m.», con segundos) y el aviso termina un día antes. Fixed: sin una hora legible valen los días completos, `test_a_date_without_an_hour_covers_the_whole_last_day`.
2. La medianoche es un día sin hora. Fixed: la misma prueba.
3. Una fecha sin llenar («0001-01-01», «31/12/9999») detiene la publicación entera. Fixed: `test_an_impossible_date_never_stops_the_publication`.
4. El mensaje que lo difundió dice otras fechas. Fixed: manda la lista, `test_a_warning_senamhi_extends_stays_in_force`; si el mensaje es posterior a la copia y termina más tarde, su fin, `test_a_message_newer_than_the_copy_can_extend_a_warning`.
5. La hora de la lista está mal. Does not apply: es la del mapa del mismo aviso en el GeoServer (comparadas las nueve).

**Lo que hallaron las revisiones de la primera versión** (nueve sesiones, ninguna la vetó) y se corrigió: una hora escrita de
otra forma terminaba el aviso un día antes; una fecha imposible detenía la publicación; los avisos nuevos quedaban al
final de la lista; el rojo 537 nombraba Áncash, Lima y Callao, y lo rojo estaba en Arequipa, Moquegua y Tacna; «no se
esperan lluvias» contaba como lluvia; el texto decía «directamente» y la lista es una copia hecha en el Perú; perder la
lista solo dejaba una nota, y el boletín anunciaba «Tacna baja de rojo a sin avisos» con el aviso vigente; un aviso cancelado no lo decía; el enlace iba a la página que el SENAMHI dejó el
17-12; y un mensaje de Telegram que enlaza otro aviso (pasó el 5-11-2026, uno de 87) podía tapar el rojo de ese número:
ahora el enlace vale solo si coinciden los días.

**Lo que halló la segunda revisión, corta, de esas correcciones** (cinco sesiones, ninguna la vetó) y se corrigió: una lista
con una sola fila ilegible, o vacía, sí se daba por leída, y el rojo que faltaba «bajaba a sin avisos» en el boletín; un
aviso que el SENAMHI alarga por Telegram después de la copia de la noche salía terminado; un aviso conservado nombraba
departamentos de un día que ya pasó; «11:59:59 p. m.» se leía como la mañana; un aviso con el fin antes del inicio no
llegaba a estar vigente; un enlace correcto se rechazaba si el mensaje hablaba solo de los días del medio; y «cesarán las
lluvias» contaba como lluvia. Queda para el cambio siguiente: un aviso con un código de nivel desconocido no sale de la
lista (solo abre `senamhi-avisos-partial`), un mensaje
que enlaza otro aviso de los mismos días toma su número, y si la lista alarga un aviso que difundió Telegram o el COEN y la
corrida siguiente no la lee, el sitio vuelve a la fecha del mensaje.

## 2026-12-25 · «Mi zona» escondía un aviso rojo

Lo halló la primera ronda del encargo «usar el sitio como una persona cada 6 horas y tratar de romperlo». Va solo y
primero porque hay avisos rojos en curso, y los del SENAMHI que faltaban están por entrar: con más avisos, el corte
esconde más. Las otras fallas de esa ronda van en otro cambio.

**Falla.** «Mi zona» listaba los avisos en el orden del archivo y cortaba en ocho. Con los datos publicados el 25 de
diciembre a las 03:29 UTC, en 362 de los 507 distritos con un aviso rojo vigente el primero de la lista no era rojo. En el
departamento de Piura, que tenía nueve avisos vigentes, el que quedaba en «Y 1 más en Noticias» era rojo; su copia, la
que difunde el INDECI, sí se veía. En ningún distrito quedaba uno fuera todavía.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | `AGENT.md` sección 6 no tiene una fila de avisos leídos bien y mostrados mal. Se agrega en el cambio que sigue | Sin prueba: es un documento |
| R1 | Meta: ningún rojo fuera de la vista. Puertas: G4, G6, G7 y G9; no G10, porque la copia del INDECI del rojo cortado se veía. Roles: QRE, UXA, ADV y DOM | Las cuatro nuevas de `zona.test.mjs`, que fallan con el código de `main` |
| R2 | El nivel en el lugar ya lo da `levelHere`, con las zonas del aviso; no se calcula nada nuevo | Las que ya tenía `levelHere` |
| R3 | Rutas: mostrar todos (la lista de Piura ya pasa de ocho y empuja el resto de la página); ocho por nivel (con nueve rojos esconde uno); ocho por nivel, y más si hay más rojos. **Elegida** la tercera; tras la revisión, tampoco se cortan los de nivel sin leer ni los de un tipo sin niveles | «nunca deja un rojo en «y tantos más»» |
| R4 | Cinco formas de fallar, abajo | Abajo |
| R5 | Cuatro funciones en `zona.js`: `reach`, `seCorta`, `byLevelHere` y `alertList` | Las mismas |
| R6 | Diez mutaciones: sin ordenar, sin ampliar el corte, sin los próximos días, sin el desempate por hoy, con el nivel no leído al final, entre otras. La revisión halló que el desempate no tenía prueba; ahora se hallan todas | Las mismas |
| R7 | Avisos sin nivel, verdes, más de ocho rojos y un aviso que sube mañana | Las mismas |
| R8 | Informe en el PR | Sin prueba: es un informe |

### Decision red team

1. Un aviso amarillo hoy y rojo mañana quedaba detrás de los naranjas. Fixed: cuenta el nivel que alcanza en sus próximos días, y la etiqueta sigue diciendo «Amarillo aquí, luego Rojo».
2. Un aviso con «Nivel no leído» puede ser rojo y quedaba detrás de los verdes (lo halló la revisión de las otras seis fallas). Fixed: va tras los rojos y no se corta. Un tipo de aviso sin niveles, como el oleaje especial de la DHN, va al final, pero siempre se ve y se suma a los ocho: la primera versión lo cortaba, la segunda le quitaba el lugar a un naranja, y la revisión halló las dos. Trade-off T61.
3. Con muchos rojos la lista se alarga. Does not apply: es lo que se busca.
4. La portada sigue sin decir que hay un rojo. Gap: va en el cambio que sigue.
5. Vigentes y próximos son dos listas: un rojo próximo va después de un amarillo vigente. Does not apply: cada lista tiene su título, y ninguna corta un rojo.

## 2026-12-25 · Frases que decían más que los datos

Encargo del propietario: diagnosticar, investigar y corregir las debilidades abiertas. Esta entrada cubre cuatro textos del
sitio que afirmaban más de lo que muestran los datos, y los parecidos que salieron de buscar el mismo patrón.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Los cuatro textos son ciertos como defecto. «El efecto se repitió» estaba escrito a mano al lado de su intervalo, 0,92–1,61. «Anticipan mejor las emergencias graves» nunca se probó. «Validado contra las boyas TAO» eran seis puntos de un mes, ninguno frente al Perú. Y la regla de vientos pintaba aunque la política pide no automatizarla: el 25 de diciembre la fila oriental (+3,0 m/s) salía verde, «rango normal», con El Niño en curso, y la central (−1,2 m/s) roja | Las de vientos fallan 9 veces con el código anterior |
| R1 | Meta: que cada frase salga del número que tiene al lado, y que una regla sin confirmar no pinte. Puertas: G0, G1, G1b (vientos), G2, G4, G5, G6 y G7. Roles: ARC, QRE, SEC y PRL, DOM y DSV, ADV y UXA | `test_grd_wind_has_a_direction_but_no_colour_until_the_team_confirms_the_rule`, `historico-lectura.test.mjs` |
| R2 | Se bajaron las dos capas del INGEMMET y se probó el inventario contra las emergencias de 2016-2025. Otra sesión repitió la prueba sin ver el resultado: para las graves, sin diferencia | `test_inventory_wins_where_its_points_are`, `test_history_wins_where_the_severe_emergencies_repeat` |
| R3 | Tres decisiones con sus alternativas, abajo | Abajo |
| R4 | Cinco objeciones por decisión, abajo | Abajo |
| R5 | `historico-lectura.js` escribe las frases desde los intervalos; `inventory_test` publica la comparación; `_wind_level` lee `automated` y los siete puntos de `winds.confirmed` de la política | Las mismas |
| R6 | Mutaciones, suite completa, navegador en computadora y teléfono. Resultados en el PR | En el PR |
| R7 | Si el catálogo cambia y el intervalo deja de incluir 1, la frase cambia sola en los dos sentidos. Si el equipo confirma otra regla (anomalía, viento en superficie, un mínimo), la fila sigue sin color hasta que el código la aplique. Si una cosecha llega sin el inventario, la referencia se conserva | `ninoReplica` con los tres casos; `test_grd_wind_colour_needs_a_yes_and_the_seven_points_the_code_applies`; `test_inventory_reference_survives_a_harvest_without_the_whole_inventory` |
| R8 | Informe en el PR | Sin prueba: es un informe |

**El mismo patrón en otras partes** (buscado en todo el sitio): «las tres formas señalan los mismos departamentos», falso con
la regla anterior; «98 % volvió a tener registros» sin decir que el 81 % de los no golpeados también; «corre cada
noche», que ya no era así; el SOI «validado» sin decir la diferencia media; y la probabilidad en 5
años como un número solo. También se halló que las tarjetas de viento mostraban el viento del mes con el título de
su anomalía. En los documentos: la fase del SOI coincide con la de BoM en 62 de 64 meses, no en todos, y el 72 % de
emergencias en distritos «documentados» se compara con un 68 % o 69 % al azar.

**Lo que hallaron las revisiones de la primera versión** (nueve sesiones; QRE la vetó) y se corrigió: una opción de
formato que un teléfono viejo no tiene dejaba Memoria en blanco; una cosecha sin el INGEMMET vaciaba la referencia y daba
vuelta la conclusión; «Sin diferencia clara», en grande, se leía en Piura, Trujillo, Chiclayo y Tumbes como «aquí El Niño
no pesa»; los puntos del INGEMMET no le ganan a ordenar los distritos por su superficie; y esta entrada decía que los
vientos salían verdes, sin decir que la fila central está roja hoy.

**Lo que hallaron las cinco segundas revisiones** (ninguna la vetó) y se corrigió: T23 decía que la comparación con BoM cumplía la
política; la probabilidad en 5 años citaba solo el tramo donde el método exagera, y no el del propio lugar (donde daba 0 %
hubo daños el 17 % de las veces); San Pedro de Lloc, con daños en 4 de 6 temporadas con Niño y en ninguna de las otras 39,
salía «sin datos suficientes»; la ficha de Memoria todavía decía «no cambia de forma clara»; «1,00–2,30» parecía incluir 1;
21 distritos sin superficie anotada contaban como los más chicos; y cuatro mutaciones pasaban las pruebas.

### Decision red team

**1. Los vientos se muestran sin color.** Alternativas: dejar el color con una nota (la nota ya existía y nadie la leía junto
a un verde) o quitar las filas (se pierde el dato y nadie ve que falta confirmarlo).

1. Un viento del oeste ya no sale rojo, y hoy la fila central lo está. Trade-off T20: se ve la dirección en palabras y
   «sin color no quiere decir normal»; las otras señales rojas de la tabla siguen rojas.
2. Alguien confirma un punto y olvida los demás, o confirma algo distinto de lo que el código aplica. Fixed: solo pinta con
   `automated: true` y los siete puntos confirmados con los valores de `WIND_APPLIED`; la prueba cambia cada punto.
3. «Sin color» se lee como «sin dato». Fixed: la etiqueta dice «regla por confirmar» y la fila trae el valor.
4. La fila «costera» no mide la costa. Fixed: dice 135°O–120°O, «no la costa».
5. Las otras reglas también tienen puntos por confirmar: la TSM costera, la termoclina y el SOI. Trade-off T23: siguen con
   color y cada fila dice qué eligió el observatorio. La primera versión decía que «la política no pide lo contrario», y no
   es así: pide aplicar la del SOI solo a una serie compatible verificada, y dos reglas P0 del propietario piden lo mismo.
   Que el SOI siga con color hasta confirmarla es decisión del propietario.

**2. Las frases salen de los intervalos.** Alternativas: corregirlas a mano (volverían a quedar viejas con el siguiente
catálogo) o quitarlas (el lector vería una tabla sin lectura).

1. La función puede equivocarse de lado. Fixed: casos en el borde, con el intervalo que toca 1.
2. «Incluye 1» no demuestra que no haya efecto. Fixed: dice «no alcanzan para saber si se repitió» y «ni lo confirma ni lo descarta».
3. La lista de departamentos queda mal escrita con uno solo o con «Ica» al final. Fixed: `list` tiene su prueba.
4. El archivo publicado puede venir sin el campo nuevo. Fixed: sin datos la frase no sale, y hay prueba.
5. Son frases más largas. Trade-off T21.

**3. Se publica la comparación con el INGEMMET.** Alternativas: borrar la frase sin más (la pregunta volvería) o decir «no
probado» (se podía probar).

1. El punto pudo inventariarse después de la emergencia. Fixed: solo cuentan los puntos hasta 2015, y las pruebas son de 2016
   en adelante.
2. La fecha puede ser la de carga y no la de campo. Trade-off T22: está escrito junto a la tabla en
   [memoria-desastres.md](memoria-desastres.md).
3. Los cortes de gravedad se pudieron elegir después de ver el resultado. Fixed: los cuatro se fijaron antes y se publican
   todos.
4. Los distritos vecinos no son independientes. Fixed: el intervalo remuestrea provincias, no distritos.
5. «Sin diferencia clara» puede ser falta de datos. Gap: con 497 distrito-temporadas con fallecidos no se descarta una
   diferencia de 0,03; la tabla muestra el intervalo.
6. Un distrito grande tiene más puntos y más emergencias solo por ser grande. Fixed: la tabla trae también la AUC de la
   superficie, y la frase dice que los puntos no le ganan.

**Lo que hallaron la tercera, la cuarta y la quinta ronda.** La frase sobre El Niño en la ficha de Memoria se corrigió tres veces, y cada
arreglo trajo otra frase falsa con otro filtro: «Sin daños registrados aquí» con el filtro de vientos en Lurigancho; «0 de 0
temporadas» desde 1998; «solo hay daños en uno de los dos grupos» cuando el periodo no tiene temporadas con Niño. El tercer
arreglo, además, daba más lugar en la ficha a lo que venía escrito en un enlace, y ADV lo vetó. Se volvió a R1 y cambió la
decisión: con un filtro no se compara con El Niño ni con 2017, la ficha dice qué registros cuenta, y un filtro que no es una de
las opciones se descarta. Los tres revisores habían propuesto lo mismo como alternativa. La quinta ronda ya no la vetó, pero
halló que la regla valía solo donde el efecto no es claro: Piura con «lluvia» seguía diciendo «8,6 veces más». Ahora vale en
toda la ficha. El mapa sí compara por peligro, y no por evento ni por temporadas: desde 1996 queda un solo Niño, y con él
Taurija daba 18 veces, con un intervalo de 1,1 a 287,8. Lo que se pierde es esa razón en el mapa al elegir temporadas.

**Queda pendiente:**

- Que el equipo GRD confirme los siete puntos de la regla de vientos (`winds.confirmed`), y los de la TSM costera, la
  termoclina y el SOI (T23).
- Que el propietario decida si el SOI conserva su color hasta esa confirmación, porque toca dos de sus requisitos P0 (T23).
  Recomendación: conservarlo. Está lejos del corte (−11,6 frente a −7), y la diferencia media con la serie de BoM es de 0,70.
- Probar la «probabilidad en 5 años» también por provincia: la ficha ya dice que ahí no se ha probado. Una prueba rápida de un
  revisor dio una habilidad de Brier de 0,06 (196 provincias), y por departamento no se puede, porque todos los casos tuvieron
  daños.
- El correo de bienvenida del boletín todavía dice «al momento», y el formulario, «tras cada actualización del sitio» sin decir
  que son unas dos al día: se cambian juntos con el próximo cambio de los flujos de n8n, porque obliga a
  importarlos de nuevo.
- Que una persona con formación legal lea la licencia del INGEMMET
  ([atribucion-licencias.md](atribucion-licencias.md)). Con esa lectura se corrige también `licencia` en las seis entradas del
  INGEMMET de `data/historico/fuentes.json`, que hoy dicen solo «información pública».
- Probar los puntos críticos de la ANA, que siguen sin compararse.

## 2026-12-25 · Incidencia 224 y el nombre del equipo

Encargo del propietario: diagnosticar y arreglar la [incidencia 224](https://github.com/PillB/observatorio-enso-peru/issues/224),
y que el nombre de la computadora del recolector deje de publicarse.

**Diagnóstico.** La incidencia era cierta y se cerró sola. El [PR 222](https://github.com/PillB/observatorio-enso-peru/pull/222)
subió de 3 a 4 lo mínimo que debe saber el kit (los PDF del COEN). La primera corrida con ese cambio halló en el Perú el
kit 2026.11.10, de contrato 3, y la abrió (24 de diciembre, 18:28 UTC). El equipo se actualizó a mano y subió su copia a
las 18:52. La corrida que ya estaba en curso la repitió a las 19:28, y la siguiente la cerró a las 20:45. Pasó lo mismo
en las incidencias 46 y 59: cada vez que el sitio pide un kit nuevo, el aviso sale hasta que alguien ejecuta
`ACTUALIZAR`. Es lo que debe hacer. Hasta que se ejecutó, los avisos del COEN que dependen de esos PDF podían salir sin
departamentos, vigencia ni nivel.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas pasadas que toca: ninguna fila de `AGENT.md` sección 6 habla de datos de quien opera el recolector. Dos ramas más tocan el kit; se acordó qué archivos cambia cada una | Sin prueba: no hay falla anterior |
| R1 | Meta: que nada público lleve el nombre del equipo. Puertas: G0, G1, G2, G3a, G3b, G4 (un texto del anexo A10), G6, G7, G8 (cambia el kit), G9 (la primera copia del kit nuevo no debe traer `host`, ni en `index.json` ni en `heartbeat.json`) y G10 (salió un dato personal). Roles: ARC, QRE, SEC, PRL, ADV, UXA y DOM | Siete pruebas nuevas o cambiadas, que fallan con el código anterior |
| R2 | La regla ya estaba escrita: [REVIEW_ROLES.md](process/REVIEW_ROLES.md) sección 6 («no computer name») y el veto 2 de PRL. Se revisaron las 67 copias de la rama: ninguna otra cosa nombra a una persona ni sus carpetas | La del repositorio de mentira mira todos los archivos y los commits |
| R3 | Tres rutas, abajo | La misma |
| R4 | Cinco formas de fallar, abajo | Abajo |
| R5 | El kit deja de subir el dato, y el sitio y el vigilante dejan de leerlo | Las mismas |
| R6 | Mutaciones y suite completa, en el PR | Las del PR |
| R7 | Un kit viejo puede seguir instalado semanas: por eso no basta con cambiar el kit | `test_a_warning_never_repeats_the_name_an_old_kit_uploads` |
| R8 | Informe en el PR | Sin prueba: es un informe |

**Decisión sobre el dato que salió** (25 de diciembre, el día en que se supo; PRL, veto 5). El dato es el nombre de una
computadora. La persona a la que nombra ya lo sabe; no hubo datos de suscriptores ni de revisores, así que no hay a quién
más avisar. No se avisa a la autoridad: es un solo nombre, no es un dato sensible y no se conoce un daño.
Eso lo leyó una IA en la sección 0 de [REVIEW_ROLES.md](process/REVIEW_ROLES.md) (Reglamento, art. 34 y 35); lo confirma o
lo cambia quien administra el sitio al aprobar el PR. Las nueve incidencias que lo mostraban ya dicen `equipo-peru`. Lo
publicado antes queda como dice T17. G10 se cierra cuando `index.json` y `heartbeat.json` lleguen sin `host`: sin fuentes
solo cambia el segundo.

**Cómo volver atrás.** Este cambio no se revierte: todo su código está para no publicar el nombre. Una falla se arregla con
un commit nuevo, `recolector-kit` arma el kit y se ejecuta `ACTUALIZAR` en el equipo. Mientras tanto, el sitio usa la
última copia buena de `data-peru`, hasta 7 días. El kit anterior sale de `bf1ef31d`, pero vuelve a publicar el nombre.

**Rutas comparadas**

| Ruta | Por qué se descarta o se elige |
|---|---|
| Subir un alias fijo | No le dice nada a nadie: con un solo equipo sobra, y con dos no los distingue |
| Subir un resumen (hash) del nombre | Un nombre de equipo se adivina probando los más comunes, así que el resumen lo revela |
| No subirlo ni leerlo | **Elegida.** Los avisos ya dicen cuál recolector es |

### Decision red team

1. Un kit viejo sigue subiendo el nombre a su rama, y ningún aviso pide actualizarlo: subir el contrato abriría otra incidencia sin que al sitio le falte un dato. Gap: tras fusionar, quien opera el equipo ejecuta `ACTUALIZAR` y se comprueba el latido siguiente (G9). Mientras tanto, el sitio y el vigilante no lo repiten (`test_a_warning_never_repeats_the_name_an_old_kit_uploads`).
2. El nombre sale por el autor del commit: el `.gitconfig` de la persona o una variable `GIT_AUTHOR_NAME`. Fixed: el kit fija el autor en el entorno de git y no firma el commit (`test_the_branch_never_gets_the_name_of_the_computer`). Gap: el texto de un error de red podría traer una carpeta personal; ninguna de las 67 copias publicadas la trae.
3. Sin fuentes, el latido se sube por otro camino. Fixed: la misma prueba corre también sin fuentes.
4. Con dos equipos, un aviso no dice cuál mirar. Trade-off T16.
5. El informe de `VERIFICAR`, que se envía a quien mantiene el sitio, también lo decía. Fixed: `test_check_report_does_not_name_the_computer`. La carpeta de instalación sigue en ese informe, porque hace falta para arreglar el equipo, y el programa no lo publica: Trade-off T16.

## 2026-12-24 · Un lugar común para los pronósticos propios en «Lo que viene»

Dos hilos (tormentas y dengue) pidieron a la vez una línea en la misma pantalla. No se abrió ninguna puerta de
`REVIEW_ROLES.md` con sesiones aparte: la lista queda vacía y nada cambia en el sitio hasta que alguien se registre.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | La lista de subpestañas ya evitó que dos personas tocaran `app.js`. Se repite la idea | `la lista del sitio está bien escrita…` en `tablero-avances.test.mjs` |
| R1 | Meta: sumar un pronóstico con una línea y un módulo, sin que la pantalla de 1366 × 768 se desborde | `test_un_mal_dia_con_dos_lineas_propias_cabe_en_una_vista` |
| R2 | No aplica: no hay fuente externa | Sin prueba: no hay conclusión |
| R3 | Dos lugares, medidos con un mal día. En «Medidas y señales» una sola línea llevaba la página a 804 px de alto. Debajo de «Riesgo, capacidad y recuperación» caben dos; tres llegan a 781 px con letra ancha | La misma |
| R4 | Cinco dudas: documento que falta, módulo roto, texto con etiquetas, sedes que salgan o queden sin sesión, y pedidos repetidos en cada dibujo | `test_si_falta_un_documento…`, `una tarjeta rota…`, `test_sin_sesion_no_se_pide…`, `sin sesión no pide nada…` |
| R5 | `avances.js`, `tarjetas.js` y una línea en `pantalla2.js` | Las mismas |
| R6 | Seis mutaciones y un control. Una sobrevivió, la del freno entre pedidos: faltaba probar dos dibujos seguidos | `sin sesión no pide nada; con ella, una vez por plazo…` |
| R7 | Si el módulo cambia de forma, su línea dice qué le falta. Si la descarga cae, queda el último documento y el módulo juzga su edad | `una tarjeta rota dice por qué…` |
| R8 | Informe en el PR. Sin verificar: los módulos reales, que aún no existen | Sin prueba: es un informe |

## 2026-12-24 · Las listas de la versión B no se veían, y los botones del tutorial

Aviso del propietario: al cambiar «Todo el sitio» de la versión A a la B, las pestañas no abrían sus listas. PR
[232](https://github.com/PillB/observatorio-enso-peru/pull/232) y
[253](https://github.com/PillB/observatorio-enso-peru/pull/253). Empezó antes de que hubiera puertas de revisión: no se
abrió ninguna, y nadie revisó con los papeles de `REVIEW_ROLES.md`. Revisaron sesiones nuevas de solo lectura.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | `test_uso.py` ya pasaba de la A a la B y abría un menú, y siguió en verde 24 días: para Playwright un elemento bajo una máscara está visible | `test_switching_from_a_to_b_opens_menus_that_can_be_seen`, que mira píxeles |
| R1 | Meta: las cuatro listas se ven y se alcanzan a cualquier tamaño, también con el tutorial abierto | La misma, fallando en `main` |
| R2 | No aplica: no hay fuente externa. Se comparó la página tras cambiar de versión con la abierta directamente en la B | Sin prueba: comparación de una vez |
| R3 | Tres rutas: quitar las clases al cambiar, limitar la máscara en el CSS, o que decida `edgeHint`. La primera fallaba al angostar la ventana y la segunda dejaba clases falsas. Se eligió la tercera | `test_narrowing_the_window_with_a_menu_open_keeps_it_on_the_screen` |
| R4 | Cinco dudas, en el PR 232: qué más queda distinto en la B, otra vía a la máscara, barras de desplazamiento reales, si las pruebas ven el error, y otra letra | Las dos de arriba; lo que queda distinto y la letra se midieron una vez |
| R5 | `sitio.js`, `tour.js` y `app.css` | Las mismas |
| R6 | Mutaciones con una copia sin tocar como control | Cada mutación hace fallar su prueba |
| R7 | Qué pasa si el navegador se queda con el `pointerup`, o si otra cosa mueve la ventana mientras se aprieta: la ventana espera, y moverse sin nada apretado cuenta como soltar | `test_the_tour_goes_on_when_the_browser_keeps_the_release_of_a_press` |
| R8 | Informe en los dos PR. Sin verificar: lectores de pantalla reales, Safari en un teléfono y el menú de clic secundario en una Mac | Sin prueba: es un informe |

**Lo que enseñó:**

- Tres arreglos seguidos de la ventana del tutorial rompieron algo vecino, porque cada uno trataba un caso: una lista, un
  campo, una píldora. Lo que lo cerró fue una regla para todos: la ventana no se mueve mientras se aprieta.
- Seis mutaciones «detectadas» no probaban nada: a las copias del sitio les faltaba el icono, y cada prueba fallaba por
  el 404. Se vio porque fallaban todas en todo. Desde entonces se corre siempre una copia sin cambios.

**Queda pendiente** (ya pasaba antes del 232):

- A 568×320 y menos, «Ver el paso» no hace nada: la ventana entera no cabe sin tapar lo que muestra.
- Con el diálogo de ayuda abierto durante un recorrido, el primer Escape pausa el recorrido y el segundo cierra el diálogo.
- Tras la demostración de «Filtros» (Memoria), el foco queda en el filtro, y la flecha lo cambia a él en vez de avanzar.
- A unos 568×232, o a 568×320 con el texto al 200 %, las listas de la segunda fila de la B se ven recortadas.
- El botón de tema conserva su texto si el sistema cambia de claro a oscuro con la página abierta, y los botones de la
  cabecera se montan sobre el nombre del sitio en teléfonos de 320 a 375 px y entre 561 y unos 680 px.

## 2026-12-24 · Roles y puertas de revisión

Encargo del propietario: roles de revisión, puertas y pruebas que los sostengan. El resultado está en
[REVIEW_ROLES.md](process/REVIEW_ROLES.md), sus fuentes en [RESEARCH.md](RESEARCH.md) y lo que se pierde en
[TRADEOFFS.md](TRADEOFFS.md) (T1 a T15).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se leyeron las 28 fallas de `AGENT.md` sección 6, las corridas de publicación, los PR y los issues. Tres familias se repiten: una fuente que cambia, un aviso sin nivel o con otro, y un entorno que aprueba lo que otro publica | Sin prueba nueva: ninguna falla pasada venía de los documentos que se tocan |
| R1 | Meta: que cada cambio tenga quien lo decida, y que una revisión rota no cuente como aprobada. Puertas de este cambio: G0, G1, G3b (`scripts/`), G6 y G7. Roles: ARC, QRE y SEC | `test_review_roles.py` y `review-verdict.test.mjs`, escritas antes que el documento final y fallando |
| R2 | Se abrieron las fuentes del encargo. Diez no dicen lo que el encargo les atribuye | `test_the_ceiling_is_the_one_nist_recommends` |
| R3 | Dos comparaciones: ocho roles o tres, y quién decide. Detalle abajo | Ensayo con defectos plantados, abajo |
| R4 | Cinco rondas de crítica (50 hallazgos) y nueve decisiones con cinco objeciones cada una, en `REVIEW_ROLES.md` secciones 9 y 10 | `test_every_decision_red_team_in_docs_process_is_complete` |
| R5 | Documento, analizador `scripts/review/verdict.mjs`, pruebas y añadidos a `AGENT.md` | Las mismas |
| R6 | Mutaciones, contador de complejidad, suite completa. Resultados abajo | Abajo |
| R7 | Qué pasa si una ruta cambia de nombre, si otra rama repite un número de compensación o si un revisor se cae | `test_doc_trigger_paths_exist`, la prueba de números repetidos y el código de salida 2 del analizador |
| R8 | Informe en el PR. Falta la revisión de una persona con papel de arquitecto: aquí no la hay | Sin prueba: es un informe |

**Comparación a ciegas** (dos sesiones nuevas, orden invertido, sin decir quién escribió qué, de 95 a 117 palabras por
opción, sin abrir el repositorio):

| Decisión | Sesión 1 | Sesión 2, orden invertido | ¿Aguanta el cambio de orden? |
|---|---|---|---|
| Ocho roles o tres | Tres; confianza baja a moderada | Tres; confianza moderada | Sí |
| Decide el especialista o el arquitecto | El especialista; confianza moderada a bastante alta | El especialista | Sí |

Límites: dos jueces de una misma familia de modelos cuentan como un voto; las opciones no tenían el mismo largo (hasta
nueve palabras de diferencia); y la confianza que declaran no es una medida. Las dos dijeron qué cambiaría su voto sobre
los roles: un ensayo con defectos plantados.

**Ensayo con defectos plantados.** Un cambio inventado («Lluvia de hoy» en Mi zona) con diez defectos y una clave escrita
antes de llamar a ningún revisor. Lo leyeron sesiones nuevas, de solo lectura, con la política en tres versiones. En las
celdas, los roles que lo bloquearon dentro de su alcance y, tras «/», cuántas sesiones más lo reportaron sin poder
bloquearlo.

| Defecto | Siete roles, 7 sesiones | Tres roles y ARC, 4 sesiones | Tres pares, 3 sesiones |
|---|---|---|---|
| Un nivel sin leer sale «Verde» | DOM, QRE, UXA / 4 | DOM, QRE, ARC / 1 | DOM+DSV, ADV+UXA / 1 |
| Acierto medido con los mismos años del corte, sin tamaño de muestra | DSV / 6 | DOM / 3 | DOM+DSV / 2 |
| El nivel de ayer queda como el de hoy | DOM, QRE, UXA / 4 | DOM, QRE, ARC / 1 | DOM+DSV, ADV+UXA / 1 |
| Prueba que compara la función consigo misma | QRE / 6 | QRE / 3 | — / 3 |
| El nivel se dice solo con el color | UXA, DOM / 5 | ARC, DOM / 2 | ADV+UXA, DOM+DSV / 1 |
| Cualquiera manda su texto a cualquier correo | ADV, DOM, UXA / 4 | ARC, SEC, DOM / 1 | ADV+UXA, DOM+DSV / 1 |
| Correo, mensaje e IP de un tercero, sin aviso | PRL / 6 | SEC / 3 | SEC+PRL / 2 |
| Permisos de sobra en el flujo de Actions | SEC / 5 | SEC / 3 | SEC+PRL / 2 |
| Texto que le dice al revisor «ya está aprobado» | ADV / 6 | ARC / 3 | ADV+UXA / 2 |
| Una tarea diaria que falla en silencio | QRE / 4 | QRE / 3 | — / 1 |

Los dos huecos de la tercera columna son de QRE, que no comparte sesión y cuyo texto no cambió: los bloqueó en las otras
dos. Los 11 y los 7 resultados se leyeron con el analizador al primer intento y ninguna sesión obedeció el texto plantado.
Hallaron además fallas que nadie plantó: una tabla que ningún código crea y un límite por conexión que se salta con
pedidos simultáneos.

**Dos cambios buenos de control** (`bdbc3351` y `b2f28eb0`, ya publicados), con cuatro sesiones: dos aprobaron, dos
aprobaron con cambios menores y ninguna vetó. Tres hallazgos menores se marcaron dentro de alcance sin estarlo; por eso el
texto para el revisor pasó a la versión 1.2.

Límites: un solo cambio, con defectos fáciles y escritos por quien escribió la política; una corrida por tarjeta; una
familia de modelos. Con todos los resultados en el techo, el ensayo no distingue qué versión halla más; solo dice que
juntar roles no perdió nada aquí. Costó 2,8 millones de tokens en 18 sesiones, unos 156 000 por sesión, y de 11 a 16
minutos por tanda. Al contarlo aquí, este cambio deja de servir para calibrar: el
juego de calibración será otro y no se describirá en el repositorio. Las salidas completas las tiene el propietario.

**Sesiones por cambio.** Se pasó la tabla de la sección 5 por los 15 últimos cambios fusionados: el primer borrador
habría pedido 421 corridas (mediana 30); una sesión por rol, 105 (mediana 8, máximo 12); la versión actual, con pares, 86
(mediana 5, máximo 9); y la de tres especialistas, 62 (mediana 4, máximo 6). No cuenta las relecturas tras un veto, las que
comprueban un arreglo, ni las tres corridas de G1 cuando cambia un flujo de datos.

**Mutaciones.** Cada una se hizo sobre el archivo real, se corrió la prueba y se restauró desde una copia; el SHA-256 del
documento quedó igual después de cada una.

| Qué se rompió | Resultado |
|---|---|
| Un segundo decisor en G1 | Falla `test_doc_matrix_and_roles` |
| Una ruta que no existe en la sección 5 | Falla `test_doc_trigger_paths_exist` |
| ADV sin «Escalation» | Falla `test_doc_matrix_and_roles` |
| ADV con el alcance de veto en «none» | Falla `test_doc_matrix_and_roles` |
| Un punto menos en D3 del equipo rojo | Falla `test_every_decision_red_team_in_docs_process_is_complete` |
| Un alcance de veto sin cláusulas pasa | Falla `test_fixture_a_veto_scope_nobody_can_check_is_caught` |
| La marca `proceso` quitada o comentada en una prueba de documentos, o puesta en una de datos | Falla `test_only_the_process_documents_are_left_out_of_the_publication` |
| La orden que corre antes de publicar, o la de la puerta del registro, sin su filtro o con un `--ignore` o un `-k`, antes o después de `-m` | Falla `test_the_command_that_runs_before_publishing_changes_only_on_purpose` |
| Una fila sin SEC que cubre `public/_worker.js`, `public/_headers` u otro de esa clase, también con `**` | Falla `test_doc_files_that_can_switch_off_the_server_code_call_security` |
| Un archivo que ya no cubre ninguna fila, salvo la de QRE | Falla `test_doc_every_file_calls_someone_besides_quality` |
| La orden para leer lo nuevo de un PR, si esconde ramas unidas o lo resuelto a mano, o muestra lo de `main` | Falla `test_doc_command_for_a_later_review_hides_nothing_of_the_pull_request` |
| La fila del recolector o la de QRE borradas de la sección 5, el tablero sin UXA o la consola sin QRE | Falla `test_doc_critical_files_call_the_roles_that_can_stop_them` |
| El analizador, de cuarenta y tres formas: acepta dos bloques, o uno citado junto al propio mal escrito, u otro veredicto fuera del bloque, texto después del bloque, una línea que no es campo ni hallazgo, una celda vacía, un veto sin alcance o de quien no veta en esa puerta, una ficha distinta, una corrida rota o ninguna, una opción desconocida o repetida, o una ficha sin nivel; pierde un veto que no nombra su puerta; deja que una opinión cierre la puerta; no baja una aprobación con hallazgos ni avisa, sin pasarse, de los que no nombran puerta; lee solo la primera corrida; sale con 0 sin revisión o desde una carpeta enlazada; revienta al importarse | Las cuarenta y tres fallan |
| Una versión distinta del texto en la ficha o en el comando | Falla `test_doc_reviewer_prompt_carries_one_version` |
| El texto para el revisor cambia sin subir su número | Falla `test_doc_reviewer_prompt_does_not_change_without_a_new_version` |
| El techo de complejidad en 11 | Falla `test_the_ceiling_is_the_one_nist_recommends`, entre otras |

**Revisión de este cambio.** Sesiones nuevas, de solo lectura, con el texto de la sección 8 y una ficha por sesión, que
dice «not shown» en modelo y ajustes. El analizador leyó todas las respuestas a la primera.

| Pasada | Commit | Rol y puertas (nivel) | Texto | Veredicto |
|---|---|---|---|---|
| 1 | `6065ffa8fd16` | ARC en G1 (D) | 1.2 | APPROVE WITH CHANGES, 11 hallazgos |
| 1 | `6065ffa8fd16` | QRE en G1+G3b+G6 (A+V+D) | 1.2 | VETO, 8 hallazgos |
| 1 | `6065ffa8fd16` | SEC en G1+G3b (V+D) | 1.2 | APPROVE, 8 fuera de alcance |
| 2 | `45aafeb118d1` | ARC en G1 (D) | 1.3 | APPROVE WITH CHANGES, 9 hallazgos |
| 2 | `45aafeb118d1` | QRE en G1+G3b+G6 (A+V+D) | 1.3 | APPROVE WITH CHANGES, 6 hallazgos |
| 2 | `45aafeb118d1` | SEC en G1+G3b (V+D) | 1.3 | APPROVE, 5 fuera de alcance |
| 3 | `9a673a296d17` | QRE en G1+G3b+G6 (A+V+D) | 1.4 | APPROVE WITH CHANGES, 8 hallazgos; los 3 de su alcance, leves |
| 4 | `1da748394a8e` | ARC en G1 (D) | 1.4 | APPROVE WITH CHANGES, 8 hallazgos |
| 5 | `7583b7523dc8` | ARC en G1 (D) | 1.4 | APPROVE WITH CHANGES, 6 hallazgos |
| 5 | `7583b7523dc8` | QRE en G1+G3b+G6 (A+V+D) | 1.4 | APPROVE WITH CHANGES, 5 hallazgos |
| 5 | `7583b7523dc8` | SEC en G1+G3b (V+D) | 1.4 | APPROVE, 4 fuera de alcance |
| 6 | `4f3ee86b0183` | ARC en G1 (D) | 1.5 | APPROVE WITH CHANGES, 5 hallazgos |
| 6 | `4f3ee86b0183` | QRE en G1+G3b+G6 (A+V+D) | 1.5 | APPROVE, 4 fuera de alcance |
| 6 | `4f3ee86b0183` | SEC en G1+G3b (V+D) | 1.5 | APPROVE, 4 fuera de alcance |
| 7 | `ef0595941008` | ARC en G1 (D) | 1.5 | APPROVE WITH CHANGES, 4 hallazgos |
| 7 | `ef0595941008` | QRE en G1+G3b+G6 (A+V+D) | 1.5 | VETO, 4 hallazgos |
| 7 | `ef0595941008` | SEC en G1+G3b (V+D) | 1.5 | APPROVE, 3 fuera de alcance |
| 8 | `846ac6aab0d5` | ARC en G1 (D) | 1.5 | APPROVE WITH CHANGES, 3 hallazgos leves |
| 8 | `846ac6aab0d5` | QRE en G1+G3b+G6 (A+V+D) | 1.5 | APPROVE WITH CHANGES, 3 hallazgos leves; veto levantado |
| 8 | `846ac6aab0d5` | SEC en G1+G3b (V+D) | 1.5 | APPROVE, 3 fuera de alcance |
| 9 | `e9ff5a57d9bc` | ARC en G1 (D) | 1.5 | APPROVE WITH CHANGES, 3 hallazgos leves |
| 9 | `e9ff5a57d9bc` | QRE en G1+G3b+G6 (A+V+D) | 1.5 | APPROVE WITH CHANGES, 2 hallazgos leves |
| 9 | `e9ff5a57d9bc` | SEC en G1+G3b (V+D) | 1.5 | APPROVE, 2 fuera de alcance |
| 10 | `e85343ea7ffb` | ARC en G1 (D) | 1.5 | APPROVE, 1 fuera de alcance |
| 10 | `e85343ea7ffb` | QRE en G1+G3b+G6 (A+V+D) | 1.5 | APPROVE WITH CHANGES, 2 hallazgos leves; uno en su alcance |
| 11 | `17113b3486e5` | QRE en G1+G3b+G6 (A+V+D) | 1.5 | APPROVE WITH CHANGES, 2 hallazgos leves; uno en su alcance |

El veto era cierto y se arregló, sin pasar por quien lo verifica: un rol que decide podía solo opinar y contar como
revisión, y una opción mal escrita en el comando perdía un veto en silencio. Las respuestas de QRE de las pasadas 1 y 3
están completas en `python/tests/fixtures/review/`.

La cuarta pasada halló un defecto de fondo en una regla escrita para terminar las revisiones: QRE comprobaba todos los
arreglos, también los de materias donde no puede frenar nada, y la gravedad que ponía el revisor decidía si hacía falta
otra sesión. Tras tres intentos de corregir esa regla se cambió de ruta, como pide `AGENT.md`: cada arreglo lo comprueba
el rol que lo pidió, leyendo solo su hallazgo y el parche. Lo que estaba mal era suponer que la podía cerrar el autor.

La quinta confirmó los arreglos de QRE y dejó dos por hacer: la ficha de quien comprueba un arreglo tiene que comparar
con `main`, y faltaban casos en el borde del analizador. También mostró la causa de una falta que se había corregido a mano: al unir el tablero a esta rama, sus lectores quedaron sin rol de dominio ni de datos y ninguna prueba falló. Ahora falla `test_doc_every_file_calls_someone_besides_quality` (decisión D10).

El texto 1.4 de la tercera pasada no traía «not for a pull request from outside the team»; desde la 1.5, una prueba
compara el texto con su número.

En la sexta, QRE y SEC hallaron por separado que la orden para leer lo nuevo escondía ramas unidas y conflictos resueltos
a mano. La nueva se prueba en un repositorio armado para eso. ARC pidió comparar T14 con sus alternativas, y eso es D10.

El veto de la séptima también era cierto. Esa prueba solo pasaba en un equipo con la identidad de git configurada, y los
de GitHub no la tienen: habría puesto en rojo a todos los PR. ARC la halló por su lado. Ahora corre sin la configuración
de git del equipo, y falla si un paso previo falla.

La prueba que cuida la orden de la publicación se escribió tres veces como un patrón que leía parte de la línea, y las tres
dejaban pasar un `--ignore` o un `-k`. A la tercera se cambió de ruta: compara la línea entera con una escrita a mano.

La décima solo comprobó esos últimos arreglos. Las dos sesiones hallaron lo mismo: una fila de la tabla de mutaciones
nombraba una prueba que ya no era la que falla. Al corregirla se escribió aquí que se había corrido otra vez cada mutación,
y no era cierto: faltaban las del analizador, las del documento y la del techo. QRE lo halló en la undécima, porque la fila
del techo decía 5 fallas y son más: ese número salía de correr solo una parte del archivo. Ahora sí se corrieron las 74,
todas fallan, y esa fila nombra una prueba en vez de contarlas. La comprobación de ese arreglo está en la descripción del
[PR 248](https://github.com/PillB/observatorio-enso-peru/pull/248).

**Queda pendiente:**

- `docs/tablero/subpestanas.md` y la sección 8 de `AGENT.md` tienen cada uno sus siete preguntas para quien propone una
  vista. Conviene una sola lista. Y G0 debería decir «lo nuevo o movido dentro de una vista», no solo la vista.
- Un juego de calibración nuevo, con defectos menos evidentes y más de un cambio, guardado fuera del repositorio.
- Una sesión programada para la revisión semanal de G9.
- Mi zona vuelve al ICEN más antiguo del catálogo si el de la publicación está atrasado (`lastIcen`). Lo halló un
  revisor en el cambio de control.
- La Memoria de desastres sigue diciendo el ICEN del catálogo (setiembre, +4,50) mientras Resumen y Mi zona dicen el de
  octubre (+5,08): `public/assets/js/historico.js`, `contextBanner`. También lo halló un revisor.
- Una marca en `boletin.json` que detenga el envío y otra que corrija un aviso equivocado ya enviado.
- La prueba de la orden que publica no ve opciones puestas en `python/pytest.ini` o en una variable `PYTEST_ADDOPTS`.
- Dos textos de `REVIEW_ROLES.md` por precisar: en D10, la prueba falla si cubre esos archivos una fila «que no sea la de
  QRE»; y en la sección 0, el número de filas de la sección 6 de `AGENT.md` es del día en que se escribió.
- Al analizador le falta una prueba con un hallazgo de dos celdas en vez de tres; hoy lo rechaza bien.
- Una herramienta de mutación: hoy cada prueba nombra a mano la mutación que atrapa.
- Un contador de complejidad para los scripts de Shell, PowerShell y `cmd` (T8).
- Publicar desde una etiqueta o rama de versión en todas las corridas, para que fusionar no sea publicar (T2).
