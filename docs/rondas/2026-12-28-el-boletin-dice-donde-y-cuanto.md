# 2026-12-28 · El boletín no da a un lugar el nivel de otro ni calla un aviso sin lugar

Encargo del propietario: ordenar por prioridad las fallas que encontraron las revisiones y arreglarlas. Puertas: G1, G1b, G2, G4 y G6.
Roles: DOM, ADV, UXA, ARC y QRE.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Cinco fallas de los textos del boletín, de la que más puede engañar sobre un peligro a la que menos | El 9 de noviembre un mensaje sobre Canta pintó de rojo la provincia de Lima (`feed-alertas-2026-11-10.json`) |
| R1 | Meta: ningún lugar recibe el nivel de otro, y ningún texto dice que no hay avisos si hay uno | `test_a_current_report_does_not_take_the_level_of_the_aviso_it_cites` y `test_a_warning_whose_place_was_not_read_is_never_a_calm_day`, escritas antes |
| R2 | `docs/niveles-de-aviso.md` ya decía que los mensajes de «en este momento» no tienen escala; el código no lo cumplía | Lectura de `severity.assess` |
| R3 | Dos decisiones, abajo | Abajo |
| R4 | Las objeciones, abajo | Abajo |
| R5 | `severity._level_of`; en `boletin.py`, `aviso_line`, `_starting_line`, `unplaced_text`, `_with_unread` y `_official_link`; el enlace, también en `boletin.js` y en el correo de n8n. Las líneas de cambios de ese correo no se leían en modo oscuro (contraste 1,1 a 1; ahora 7,6 o más) | `test_boletin.py`, `test_senamhi_avisos.py`, `boletin.test.mjs`, y en el navegador `test_boletin_a_warning_without_a_readable_place_is_said_where_there_would_be_nothing` |
| R6 | Con los 462 mensajes archivados del canal y dos listas del SENAMHI, la del 29 de noviembre y la del 25 de diciembre: de 46 «en este momento», 15 llevaban un nivel (11 rojo) y ahora ninguno; los demás mensajes no cambian. Sin ese nivel, las 31 horas del 9 y 10 de noviembre: ningún departamento cambia de nivel, porque a Lima la cubría otro aviso; «Nuevo aviso rojo del SENAMHI en Telegram: lluvias en curso en Lima» pasa de inmediato al resumen diario y sin «rojo», y en 12 horas cambian los peligros de Lima y el orden de la tabla. Los textos, en 60 horas de dos publicaciones reales (9 de noviembre y 28 de diciembre), que ya traen el nivel guardado y no muestran ese cambio: mismas reglas y orden. Cambian «Ya rige: Aviso meteorológico N° 542 del SENAMHI: precipitaciones en la costa sur (SENAMHI), hasta jue 31 dic» por «Empieza el aviso rojo del SENAMHI: lluvias intensas en Arequipa, Moquegua y Tacna, hasta mar 29 dic», y «oleaje anómalo y inundaciones» por «oleaje anómalo e inundaciones» | Comparación mensaje por mensaje y línea por línea |
| R7 | Una regla nueva de cambio sin institución a la que enlazar sale sin enlace, y no hace fallar la edición | `test_each_change_links_what_the_institution_published` recorre las reglas |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

**Un mensaje de «en este momento» no lleva nivel.** Alternativa: darle el que los mapas del aviso citado ponen en el lugar del mensaje
ese día. Es más preciso y repite lo que ya dice la entrada del propio aviso, que está en la misma lista con sus mapas; a cambio pide
buscar esa entrada, sus mapas y el lugar, y cada uno puede faltar.

1. Un peligro real pierde su color. Fixed: el aviso citado, mientras rige, sale por su cuenta con el nivel de cada lugar. El mensaje que
   nombra un color y no enlaza el aviso lo pierde solo si la lista trae en curso uno de ese color, por el mismo peligro y en la misma
   región; si no lo trae o no se leyó, lo conserva:
   `test_a_current_report_keeps_the_color_it_names_only_if_that_warning_is_not_listed`. El 25 de diciembre había cuatro rojos en curso y
   el mensaje de Camaná hablaba de uno: `test_the_real_list_of_that_day_has_the_warning_the_message_names`. Trade-off T156.
2. Un mensaje que no es del aviso, sino que lo cita, sigue contando como aviso del departamento, «sin nivel». Accepted: el SENAMHI dice
   que ahí está lloviendo. El aviso citado puede haber terminado: el 456 rigió del 6 al 8 de noviembre y el mensaje de Canta es del 9.
   Ese día a Lima la cubría otro, el 462.

**Un aviso sin lugar se nombra en una frase, y no se pinta.** Alternativa: pintar todo el país o la región que diga el título. Pintar de
rojo 25 departamentos por un aviso de la sierra es la falla 1 en grande.

3. La frase alarma a quien no le toca. Accepted: dice que no se sabe dónde y da el título, que suele nombrar la región. Trade-off T157.
4. Tapa el resto del resumen en un día con muchos avisos. Fixed: nombra uno, el más alto, y cuenta los demás:
   `test_the_highest_warning_without_a_place_is_named_and_the_rest_are_counted`.
5. La frase queda cuando el aviso ya terminó y la pestaña sigue abierta. Fixed: `test_the_note_leaves_when_the_warning_ends`.

**Un cambio enlaza el aviso que lo explica, si tiene una página para leer.** Alternativa: enlazar la página de avisos de cada institución. No cambia ni se rompe,
y obliga a quien lee a buscar entre decenas de avisos cuál es el suyo.

6. Una fuente alterada mete un enlace que no es de una página. Fixed: solo `http` y `https`, y se mira otra vez al armar cada correo:
   `test_a_change_without_a_safe_link_goes_without_it` y su par en `n8n/test`.
7. Un departamento que sube enlaza un aviso que no explica la subida. Fixed: solo uno del nivel que dice la línea, y si no tiene página,
   ninguno: `test_a_department_links_the_highest_of_its_warnings_that_has_a_link`.
8. El enlace abre datos y no una página. Fixed: los avisos de ríos, quebradas y lluvias de 24 horas salen del GeoServer del SENAMHI, y su
   dirección es una consulta que devuelve un JSON; esos cambios van sin enlace: `test_a_data_query_is_not_a_link_for_a_reader`.
   En las 60 horas repetidas, 20 de 61 cambios lo llevan; de los otros, 26 son bajas y 15 solo tienen esa consulta.

**Un aviso que empieza por debajo de su nivel más alto dice primero el de ese día.** 9. «Empieza el aviso rojo en Piura, desde mañana»
calla que ya rige en Tumbes. Fixed: «Empieza el aviso del SENAMHI: lluvias intensas, el mar 10 nov naranja en Tumbes; rojo en Piura,
desde mié 11 nov»: `test_a_warning_that_starts_below_its_highest_level_says_todays_first`. Va la fecha y no «hoy», porque un resumen del
correo puede llegar otro día.

**Un aviso cuyos mapas ya terminaron.** 10. Rige, y los días de sus mapas pasaron: el resumen decía que no había avisos. Fixed: se nombra
con lo que se sabe, «lluvias intensas (los mapas no dicen dónde ni con qué nivel)», y el asunto dice «un aviso sin nivel ni lugar conocidos»:
`test_a_warning_whose_maps_are_over_is_still_named_and_says_why_it_has_no_place`.

**Un nivel que no se sabe.** 11. El asunto decía «sin avisos rojos ni naranjas» con un aviso cuyo nivel el observatorio no conoce. Fixed:
«un aviso de nivel desconocido en Tumbes». El primer arreglo miraba tres etiquetas y dejaba fuera «Nivel pendiente», que dura hasta 48
horas; dos revisores lo encontraron con el aviso rojo N° 462. Ahora cuentan todas las razones de `severity.STATUS`, menos las tres que
descartan un nivel (`WITHOUT_LEVEL`, la misma lista que `SIN_NIVEL` de `lib/aviso-lugar.js`): `test_the_subject_is_not_calm_with_a_warning_whose_level_is_not_known`
y `test_the_site_and_the_bulletin_agree_on_what_has_no_level`. Va también al lado de «0 en rojo, 1 en naranja», que tampoco se sabe.

**Al unirlo con las correcciones y los cambios netos (#321).** 12. Una revisión (ADV, DOM, SEC, PRL) de la unión encontró cuatro fallas. Fixed:
un aviso rojo con mapas que solo llegan a naranja salía «rojo en Tumbes (nivel según los mapas)»
(`test_a_warning_that_starts_gives_no_place_a_level_that_no_map_gives`); una subida que sigue siendo cierta enlazaba el aviso corregido
(`test_a_rise_that_was_true_does_not_link_the_warning_that_was_wrong`), y en el correo de varias ediciones, uno ya cancelado; la línea
escrita de nuevo perdía su enlace (`test_a_line_that_is_written_again_keeps_its_link`). Un cambio neto lleva enlace solo si dice lo mismo que su última edición.

**Lo que queda.** Cuando los mapas de un aviso terminan y el aviso sigue, el cambio dice «Tumbes baja de rojo a sin avisos»: el resumen y el asunto sí lo nombran.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T156 | 2026-12-28 | Un mensaje «en este momento» del SENAMHI no toma el nivel del aviso que cita, ni el color que nombra si la lista trae en curso uno de ese color, ese peligro y esa región. Los cambios enlazan su fuente en la página, en los correos y en Atom, y no en WhatsApp | Un departamento que solo aparece en ese mensaje, y no en el aviso, sale «sin nivel». Si la lista del SENAMHI no se leyó o no trae ese aviso, el color que nombra el texto queda, y puede ser el de otro lugar. Un mensaje que no nombra una región pierde el color por cualquier aviso de lluvia de ese color en curso. Un departamento que baja, y un aviso que solo tiene una consulta de datos (ríos, quebradas y lluvias de 24 horas), van sin enlace. Quien lee por WhatsApp abre el boletín para llegar al aviso. El correo que manda n8n trae el enlace solo desde que se vuelva a importar el flujo | El nivel del aviso es el más alto de todo su mapa, y el aviso, mientras rige, está en la misma lista. Sin la lista, exagerar es mejor que callar. WhatsApp arma la vista previa con el primer enlace, y se perdería el mapa | Si el SENAMHI empieza a dar un nivel en esos mensajes |
| T157 | 2026-12-28 | Un aviso sin un departamento legible, o cuyos mapas ya terminaron, se nombra en una frase y en el asunto si es naranja, rojo o de nivel desconocido; no pinta el mapa, no entra en los contadores ni en la tabla | El mapa y el contador de «sin avisos» siguen en verde para los 25 departamentos, con la frase al lado; la leyenda y la etiqueta de un departamento verde dicen «Sin avisos». A quien pidió solo algunos departamentos le llega igual, porque no se sabe si es el suyo | Pintar un lugar que nadie nombró da a un sitio el nivel de otro. Pasa poco: ninguno en las publicaciones del 9 de noviembre y del 28 de diciembre | Si aparece en más de una edición al mes |
