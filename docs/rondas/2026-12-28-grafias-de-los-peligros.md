# 2026-12-28 · Un peligro escrito de otra forma sigue siendo ese peligro

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | `news.hazards` leía «huaico» y no «huayco» ni «alud». Un medio de todo el país solo entra si el peligro está en el titular, así que esas notas se perdían, también las del alud de San Gabán (Puno) de diciembre de 2026. La causa no era una palabra: cada patrón traía una sola forma («lluvias torrenciales» y no «lluvia torrencial», «activación de quebradas» y no «se activaron cinco quebradas») | `test_a_real_headline_carries_the_hazard_a_reader_sees` |
| R1 | Meta: leer las demás formas de cada peligro sin perder ninguna nota de las que ya entraban, y que el barrio Huayco de Tarapoto no sea un huaico. Puertas y roles: los de `docs/process/REVIEW_ROLES.md` para el lector de noticias | `test_a_place_or_a_figure_of_speech_is_not_the_hazard` |
| R2 | 4 808 titulares de Google Noticias (28 de diciembre de 2026, marzo de 2023 y marzo de 2017), buscados por peligro y con palabras que el lector no tenía | `fixtures/news-grafias/titulares.json` (56 titulares, con el peligro que lee una persona) |
| R3 | Rutas, abajo. Las búsquedas de Google no se tocan: «huaico» ya trae las notas de «huayco» | Tabla de rutas |
| R4 | Cinco formas de fallar, abajo | Abajo |
| R5 | `HAZARDS`, `ENSO_RE`, `FOREST_FIRE_RE` y `_HUAICO_LUGAR_RE` en `enso/news.py`; el tipo de la tabla del equipo en `enso/news_equipo.py` | `test_news_grafias.py`, `test_the_type_follows_what_the_note_says` |
| R6 | Con un medio nacional, de los 4 808 titulares entran 328 más y no se pierde ninguno. Otros 471, buscados aparte para hallar errores: entran 73 más y sale uno, «centro de salud del barrio El Huaico», que no era un huaico. En 2 121 entradas de 80 medios leídas ese día entran 8 más y no sale ninguna. En las 27 256 notas del Perú ya guardadas, una pierde «calor» (hablaba del mar) y sigue como nota de El Niño. En los 52 avisos de la portada ningún peligro cambia. 101 roturas a propósito: las pruebas no notaron 13; 11 llevaron a un caso nuevo y dos a quitar la palabra («marejadas», «superficial») | `test_two_spellings_of_the_same_news_have_the_same_hazards` |
| R7 | Que mañana un medio escriba «huayco» donde hoy escribe «huaico» no cambia nada: en cada titular archivado se cambia la letra y salen los mismos peligros. Un texto hecho para atascar los patrones no detiene la lectura | `test_i_and_y_are_the_same_word_in_every_archived_headline`, `test_a_hostile_text_does_not_stall_the_reader` |
| R8 | Informe en el PR. Para volver atrás: revertir el PR. Las notas perdidas no vuelven solas: entran las que sigan en el canal de su medio | Sin prueba: es un informe |

## Rutas

| Ruta | Qué se midió | Decisión |
|---|---|---|
| Agregar «huayco» y nada más | De las 328 notas perdidas, menos de diez decían «huayco»; unas 150 decían «alud» o «avalancha de lodo» | No: deja la causa |
| Las formas de cada peligro, con sus lugares y frases hechas aparte | 328 más, ninguna perdida | Elegida |
| Comparar raíces de palabras en vez de patrones | «Activ-» junta «se activó la quebrada» con «actividades en la quebrada»; «desbord-», un río con «desbordar el techo de gasto» | No: confunde lo que hay que separar |
| Sumar «huayco» y «alud» a las 26 búsquedas de Google | Cada búsqueda trae 100 como máximo y ya venía llena. En seis búsquedas (la nacional y cinco regionales), la nacional cambia 39 notas por otras tantas, casi todas de medios de otros países sobre el mismo alud. Una búsqueda aparte de «huayco» trae 2 notas que no estaban, ninguna de un huaico | No |

## Decision red team

1. Un barrio, un mercado o un santuario que se llama Huayco enciende una alerta. Fixed: `test_a_place_or_a_figure_of_speech_is_not_the_hazard`.
2. Quitar el nombre del lugar esconde un huaico de verdad en ese lugar. Fixed: `test_a_neighbourhood_name_does_not_hide_a_real_hazard`.
3. «Alud de críticas», «avalancha de turistas» o «actividades en la quebrada» cuentan como evento. Fixed: `test_words_that_look_like_a_hazard_and_are_not`.
4. «Desbordar» metió 30 notas de política y deporte en la segunda búsqueda. Fixed: ahora pide un río al lado, `test_a_place_or_a_figure_of_speech_is_not_the_hazard`.
5. Una caída de rocas queda como «Huayco/Alud» en la tabla del equipo de prevención. Fixed: `test_the_type_follows_what_the_note_says`.
6. Un caserío llamado Huerta huayco convierte el reporte oficial de un incendio en quebrada activada. Fixed: `test_the_official_fire_report_of_a_hamlet_called_huayco_is_only_a_fire`.
7. El filtro de lugares esconde un huaico real («destruye puente huaico»). Fixed: `test_a_real_huaico_next_to_a_place_word_is_still_a_huaico`.
8. El mar que se calienta sale como ola de calor. Fixed: `test_a_warmer_sea_is_el_nino_and_not_a_heat_wave`.
9. Una nota de otro país («alud en Suiza») entra por un medio peruano. Trade-off T201.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T201 | 2026-12-28 | Leer más formas de cada peligro, y dejar fuera las que en los titulares revisados casi siempre decían otra cosa: «vendaval» (fútbol), «tornado» (Estados Unidos), «marejada» (Chile), «frío extremo» (otros países), «emergencia hídrica» (en Argentina es una inundación). El incendio va antes que la sequía en la tabla del equipo | «Decenas de muertos por lluvias», que no dice que fueran fuertes, solo entra por los medios regionales y las búsquedas. Un alud o una avalancha en otro país entra por un medio peruano, como ya entraba un huaico. Un titular todo en mayúsculas no distingue «ALUD DE CRÍTICAS» ni «BARRIO HUAYCO», y otras frases hechas («desbordamiento de hospitales», «empresa quebrada se reactiva») también entran. Un lugar llamado Huayco sin «barrio», «sector» u otra palabra así delante cuenta como huaico. Un huaico en un titular con el nombre en mayúscula tras esas palabras («cae puente Huaico arrasa») se pierde. Trece notas guardadas de sequía que también hablan de incendios forestales pasarían a «Incendio forestal». Una caída de rocas y un oleaje en la misma nota quedan como deslizamiento | Es peor callar un hecho que mostrar una nota de más, y casi siempre otro medio cuenta el mismo hecho con otra palabra | Si un hecho grave falta en el sitio, o cada temporada de lluvias |

## Revisiones

Tres sesiones independientes leyeron el primer commit: QRE (G6), DOM y ADV (G2). Las tres aprobaron con cambios. Los hallazgos dentro del alcance están corregidos arriba, y los que quedan están en T201. Las correcciones no tuvieron una segunda revisión.
