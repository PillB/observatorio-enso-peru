# 2026-12-28 · Lo que el MTC dice de un tramo cerrado, junto al tramo

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | La Panamericana Sur está cerrada entre Atico y Ocoña. El [MTC dijo el 27 de diciembre](https://www.gob.pe/institucion/mtc/noticias/1492295-comando-fen-mtc-anuncia-ruta-alterna-que-conecta-lima-y-arequipa-tras-huaicos-que-han-afectado-la-panamericana-sur) que serían unos 15 días y por dónde ir. La página de vías decía «El reporte no da ruta alterna», que es cierto y no ayuda | Página pública de vías, 28 de diciembre, 9:25 PM de Lima |
| R1 | Poner junto a cada tramo cerrado lo que el ministerio dice de él, con sus palabras, su fecha y su enlace. Puertas G1b, G2, G3a, G4 y G6. Papeles: QRE, DOM, DSV, ADV, UXA, SEC y PRL | `test_el_plazo_de_15_dias_sale_con_las_palabras_del_ministerio_y_su_enlace` |
| R2 | El plazo y la ruta alterna no están en el libro de Excel ni en la tabla del equipo. Están en las notas de prensa, y gob.pe da las nueve últimas en JSON | `mtc-notas.json`, la respuesta de esa noche |
| R3 | 1: leer el cuerpo de cada nota y sacar el plazo y la ruta (texto libre: un error manda a alguien por una vía cortada). 2: buscarlo en los titulares de la prensa (la regla no se ha medido en vías, T310). 3: anotarlo a mano (nadie lo hace de madrugada). Elegida 4: el título y el resumen tal cual, con enlace | `test_tablero_notas_mtc.py` |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | La nota habla de todo el tramo, y Atico-Ocoña tiene siete cierres: va una vez por tramo y no siete, antes de los cierres | «en la página de vías va una vez por tramo, antes de los cierres, con su día y el del reporte» |
| R6 | De las nueve notas de esa noche salen dos, las dos de Atico-Ocoña. Las otras siete no nombran un tramo cerrado: una dice que Pativilca-Conococha ya tiene paso y otra habla de la vía Costanera de Tacna sin nombrar el tramo | `test_no_se_guardan_las_notas_que_no_hablan_de_un_cierre` |
| R6b | La revisión independiente (cuatro sesiones) encontró cinco fallas, todas corregidas: una nota con fecha de hace años frenaba el envío entero; «puentes en Olmos y Piura» contaba como el tramo; con la lista caída la fuente podía decir «Al día»; el mismo tramo con y sin tilde repetía la nota; y unas comillas en el resumen lo partían mal | `test_una_nota_con_fecha_de_hace_anios_no_frena_el_documento` y las demás de ese archivo |
| R7 | T314 a T317 | Sin prueba: son lo que se pierde |
| R8 | `docs/tablero/externo.md`. Volver atrás: revertir el commit; las vías se siguen viendo igual, sin notas | `tablero-notas-mtc.test.mjs` |

## Decision red team

1. Una nota vieja se muestra sobre un cierre nuevo del mismo tramo. Fixed: no sale si es de antes del cierre.
2. El tramo abre y la nota sigue. Fixed: solo mientras el reporte lo dé por cerrado; la pantalla también lo comprueba.
3. La nota sale de la lista de gob.pe a los dos días y el cierre dura 15. Fixed: se guarda hasta 30 días.
4. La nota dice que ya hay paso y el reporte dice que no. Trade-off T316: se ven las dos, y junto a la nota se dice de qué día es el reporte que da el cierre.
5. La ruta alterna también se corta. Trade-off T316: la nota lleva su fecha y dice «Confirme la ruta antes de salir».
6. Dos nombres sueltos coinciden por azar («Olmos» y «Piura»). Fixed: tienen que ir con guion o con «entre … y …».

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T314 | 2026-12-28 | Salen el título y el resumen de la nota, sin separar el plazo ni la ruta | gob.pe corta el resumen a unas 150 letras: la ruta entera se lee solo al abrir la nota. También se pierden los matices del plazo: la nota del 27 de diciembre dice que en el km 765+900 las obras tomarán más de 15 días. La página dice que el resumen viene cortado | Sacarla de un texto libre puede equivocarse, y ese error manda a alguien por una vía cortada | Si el MTC publica las rutas alternas en una tabla |
| T315 | 2026-12-28 | Una nota cuenta solo si su título o su resumen nombran el tramo como lo escribe el reporte | No salen las que dicen «Panamericana Sur» o «la vía Costanera», las que lo nombran solo en el cuerpo ni las que invierten el orden («Ocoña-Atico»). Esa noche fueron tres. Al pie de la página va el enlace a todas | Con menos, una nota de otra vía quedaría junto a un cierre que no le toca | Si en una semana se pierden más de las que salen |
| T316 | 2026-12-28 | Una nota se muestra mientras el reporte dé el tramo por cerrado, aunque diga otra cosa o su ruta alterna ya no sirva | Durante horas pueden verse «hay paso» y «Cerrada», o una ruta alterna que también se cortó | El tablero no sabe cuál vale. Dice de qué día es cada una y pide confirmar la ruta | Si se ve un caso que confunda |
| T317 | 2026-12-28 | Una nota que ya no está en la lista de gob.pe se guarda hasta 30 días | Si el ministerio la corrige o la retira después de esos dos días, aquí siguen las palabras de antes | Un cierre de 15 días dura más que la lista | Si el MTC corrige una |
