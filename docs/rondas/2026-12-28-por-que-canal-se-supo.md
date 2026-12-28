# 2026-12-28 · El aviso que sale al momento dice por qué canal se supo

Encargo del propietario: que el correo inmediato no dependa a ciegas de un solo canal. Puertas: G1, G1b, G2, G4 y G6. Roles:
ARC, DOM, DSV, ADV, UXA, QRE, SEC y PRL.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Un aviso rojo sale por correo con lo que diga un solo canal oficial, y el texto decía «del SENAMHI» viniera de su lista de avisos, de sus mapas o de su Telegram | Lectura de `boletin.py` |
| R1 | Meta: quien recibe el correo sabe por qué canal se supo del aviso y de dónde salió su nivel, sin que ningún aviso se atrase ni pierda el peligro o el lugar | `test_a_red_read_outside_the_list_and_the_maps_says_where`, escrita antes |
| R2 | Cada entrada ya trae el feed que la leyó (`source`) y de dónde salió su nivel (`severity.basis`); no hace falta deducir nada | Las publicaciones del 10 de noviembre y del 24 y 28 de diciembre |
| R3 | Una decisión, abajo | Abajo |
| R4 | Las objeciones, abajo | Abajo |
| R5 | `read_in`, `level_in`, `_through` y `_level_from`, en `boletin.py`. De paso, un aviso que otro canal sube de nivel ya no dice «Sube a naranja (sube a rojo: Tumbes)»: cambiaba el nivel y dejaba el nombre del anterior | `test_a_channel_that_raises_a_warning_is_named` |
| R6 | Hora por hora, 60 horas de cada publicación: mismas líneas, orden y urgencia que antes. Con la del 28 de diciembre solo cambia de quién son los mapas que pintan un boletín del COEN («en los mapas del SENAMHI, rojo»), porque lo demás se leyó en la lista, en los mapas o en el INDECI, que ya se decía; con la del 24 y la del 10 de noviembre aparecen el Telegram y el origen del nivel | Comparación de los textos, línea por línea |
| R7 | Un feed nuevo del SENAMHI sale con su nombre técnico, no callado, y hace fallar una prueba hasta que alguien le ponga uno | `test_every_senamhi_feed_has_a_name_for_the_reader` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

**Decir el canal de la entrada que se usó.** Alternativas: esperar a un segundo canal, que atrasa avisos de verdad (T18); y decir en
cuántos canales está cada aviso, por departamento y por día. Esta última se escribió completa (1.500 líneas) y tres revisiones
independientes la devolvieron: para afirmar que un canal trae un nivel en un lugar hay que entender cómo cada uno anuncia, corrige,
baja y retira, y siempre aparecía otra frase que nadie había previsto. La primera versión corta también se devolvió, por decir de más
en dos sitios (puntos 3 y 4).

1. Un canal oficial se equivoca o queda en otras manos. El aviso sale, porque callarlo callaría también los de verdad, con el nombre
   del canal. Trade-off T18.
2. Un canal sube el nivel de un aviso que otro tiene más bajo. Fixed: «(nivel según el INDECI)»,
   `test_a_channel_that_raises_a_warning_is_named`. Es una defensa: hoy cada copia toma el nivel de la lista y, sin la lista, las
   copias no se juntan.
3. «Lima sube a rojo: lluvias intensas y oleaje anómalo (según el SENAMHI)» decía de quién era el rojo, pero junto a peligros de
   avisos de otra institución o de otro nivel. Fixed: se quitó; esa línea vuelve a decir solo el departamento y los peligros, y la
   del aviso dice de quién es. Trade-off T18.
4. El asunto se corta a los 90 caracteres, y «en su Telegram, con el nivel de su lista de avisos» desplazaba al peligro y al lugar.
   Fixed: el origen del nivel va al final, y los mapas ya no se nombran; antes del lugar solo quedan los 12 caracteres de « en
   Telegram», menos que «, difundido por el INDECI», que ya estaba. `test_the_channel_leaves_the_hazard_and_the_place_in_the_subject`.
   Con «huaicos y activación de quebradas» el lugar todavía se pierde a veces. Trade-off T18.
5. Los mapas bajan hoy el nivel que dio el mensaje, y el naranja parece dicho en Telegram. Fixed:
   `test_a_level_that_the_maps_lower_is_not_put_in_the_mouth_of_the_message`. La lectura rápida tenía la misma falla. Fixed: la misma
   prueba la cubre.
6. La frase hace dudar de un aviso verdadero. Fixed: nombra un canal oficial y no dice «solo», «un único» ni «sin confirmar». Gap: no se
   ha probado con personas.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T18 | 2026-12-28 | Un aviso naranja o rojo sale en el sitio y por correo en cuanto lo trae un canal oficial. El texto dice cuál si no es la lista ni los mapas del SENAMHI, y no dice si es el único: se aparta de la regla de [REVIEW_ROLES.md](../process/REVIEW_ROLES.md), sección 6 («name the source and say it is the only one»). El rol que decide esa regla, DOM, lo aprobó el 28 de diciembre; su veredicto está en el PR que trajo esta fila | Si ese canal se equivoca, el error llega a todos los suscriptores, aunque con su nombre. Quien lee «en Telegram» no sabe si el aviso está además en otro lado. Hay líneas que no nombran el canal: «Lima sube a rojo», que da el departamento y el peligro, y que va sola en el correo cuando a un aviso ya anunciado le llega su día rojo; y la de un aviso cancelado o reemplazado. La de un aviso que empieza nombra el canal, pero no dice el nivel. En el asunto, que n8n corta a los 90 caracteres, « en Telegram» puede quitar el lugar si el peligro es largo: con «huaicos y activación de quebradas», con 6 de los 25 departamentos en un aviso rojo, con 17 en uno naranja y con 24 en uno de nivel 3 o 4; si nombra dos peligros también pasa, en los mismos con «lluvias intensas y caudal de ríos». Con lluvias solas el primer lugar cabe siempre, y de una lista se pueden perder los últimos («Arequipa, Moquegua y…»). El cuerpo del correo lo trae completo. Los mapas pueden venir de la copia que sirve el INDECI, y tampoco se dice | Esperar a un segundo canal atrasa o calla avisos de verdad: de los 44 cambios inmediatos a naranja o rojo de las ediciones 73 a 86 (20 al 24 de diciembre) se pudieron revisar 43, y 36 los decía una sola institución (`python/tests/fixtures/boletin/cambios-ediciones-73-86.csv`; cuenta instituciones, no canales). «Un solo canal» sería falso cuando otro lo trae y el sitio no lo pudo leer. Además, la lista, los mapas y el Telegram son del SENAMHI y el INDECI repite sus avisos: contarlos mide cuánto se difundió, no si es cierto | Si un aviso de un solo canal resulta equivocado, o si en la prueba con personas alguien deja de actuar por la frase |
