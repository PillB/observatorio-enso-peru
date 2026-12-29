# 2026-12-28 · Lo que dice una autoridad llega al tablero, aparte de lo comprobado

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El 27 de diciembre un ministro contó [47 huaicos y derrumbes entre Atico y Ocoña](https://diariocorreo.pe/edicion/arequipa/arequipa-47-huaicos-afectan-62-kilometros-de-la-panamericana-sur-y-ministro-arnillas-piden-no-viajar-noticia/). El sitio guardó esa nota a las 9:15 PM de Lima y el tablero no la mostró en ninguna parte | El histórico de noticias, `items.jsonl` |
| R1 | Listar lo que dijo o decidió una autoridad con quién, texto, medio, lugar, hora y enlace, sin sumarlo a nada. Puertas G1b, G2 y G6. Papeles: QRE, DOM, DSV, ADV, PRL y ARC | `test_en_el_tablero_dice_quien_el_texto_el_medio_la_hora_y_el_enlace_sin_ninguna_cifra` |
| R2 | `clusters.json` guardaba de cada grupo solo las ocho notas más viejas. El grupo de la Panamericana Sur no enlazaba el cierre de 15 días, la ruta alterna ni los 47 huaicos | `test_un_grupo_grande_enlaza_la_primera_nota_y_las_siete_mas_nuevas` |
| R3 | 1: leer `items.jsonl` desde el tablero (38 MB por corrida). 2: buscar en los grupos (sus enlaces son ocho a lo más). 3: leer solo gob.pe (no tiene lo que un ministro dice a la prensa). Elegida 4: armar la lista al publicar, con todo el histórico, y dejarla en `clusters.json`, que el tablero ya baja | `test_declaraciones.py` |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | Con la fila en el contrato, «Impacto humano» pasaba de «Sin cifra al día» a mostrar una declaración como si fuera su dato. Ahora no entra en `indicadores` y la pantalla la pide aparte | `tablero-declaraciones.test.mjs` |
| R6 | La regla se escribió con titulares del 10 al 28 de diciembre y se midió con los 74 que eligió del 1 de octubre al 9 de diciembre: 63 aciertos, 85 % (de 75 a 92 %). Eran 65: la revisión cambió a error dos titulares sobre «evacuación de aguas». Después se midió con 29 titulares de las lluvias de 2017 y 2023 a 2025, que tampoco conocía: 25 aciertos. En otros 21 fuera de las lluvias elegía paros, sismos y obras. Se cerró la regla y se midió una vez más con titulares nuevos: 26 de 27: 21 de 22 emergencias (de 78 a 99 %) y 5 de 5 cifras (de 57 a 100 %), etiquetados dos veces por separado. Ninguno trata de la emergencia eléctrica. En vías y evacuaciones no hubo con qué medirla y no se muestran | `test_con_titulares_que_no_conocia_la_regla_acierta_en_nueve_de_cada_diez`, `test_no_elige_lo_que_ya_se_sabe_que_es_un_error`, «las de vías y evacuaciones no salen: ahí la regla no se ha medido» |
| R6b | La revisión independiente vetó dos cosas. La lista usaba todas las versiones de una nota, y un titular ya corregido seguía saliendo. Y bastaba con nombrar a una autoridad para atribuirle la cifra. Ahora se usa la versión vigente y la autoridad tiene que hablar o decidir | `test_el_sitio_publica_la_lista_con_el_titular_corregido_y_no_con_el_de_antes`, `test_nombrar_a_una_autoridad_no_es_citarla` |
| R6c | El sitio decía «Al día» a las 9 PM del 28 sobre el reporte de vías del 27: su plazo es de 36 horas y salen dos por día. Ahora la ficha pasa a «Atrasado» tres horas después de que debía salir el siguiente | `test_la_ficha_de_vias_no_dice_al_dia_si_ya_debia_haber_otro_reporte` |
| R6d | Al unir el retiro de notas a pedido (#321): en una corrida que no leía noticias, `declaraciones` se volvía a publicar tal cual, con el titular de una nota retirada. Ahora se quita también de ahí | `test_what_an_authority_said_goes_with_the_withdrawn_note_it_came_from` |
| R7 | T310 a T313 | Sin prueba: son lo que se pierde |
| R8 | `docs/tablero/externo.md`, `docs/arquitectura.md`. Volver atrás: revertir el commit. Hasta que el sitio se publique con este cambio, la fuente dice que no se pudo leer | `test_una_copia_vieja_se_dice_y_una_sin_la_lista_no_pasa_por_un_dia_sin_declaraciones` |

## Decision red team

1. Una declaración se toma por un dato oficial. Fixed: sin valor ni nivel, con «quién», el medio y la hora, y fuera de todo conteo y color.
2. Un pedido, un pronóstico o lo de otro país pasa por declaración. Fixed para las formas de la prueba `test_un_pedido_un_pronostico_o_lo_de_otro_pais_no_es_una_declaracion`; quedan errores (T310).
3. Diez medios repiten un anuncio y llenan la lista. Fixed: una por tema y lugar, la más nueva, hasta 15; en las cifras, una por autoridad.
4. El lugar sale del medio y no del hecho: uno de Huánuco cuenta lo que pasa en Arequipa. Fixed: el lugar es el que nombra el titular.
5. La autoridad se equivoca o se desdice. Gap: se muestra con su hora y desaparece a los tres días; el tablero no juzga quién tiene razón.
6. Cambiar los ocho enlaces de cada grupo cambia otro número. Fixed al decirlo: `titulares-transporte:PE` pasa de 19 a 26 notas en la copia de prueba, y Áncash de 4 a 8, porque antes las notas nuevas de un grupo grande no se contaban.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T310 | 2026-12-28 | Una regla de palabras sobre el titular decide qué es una declaración | Alguna puede no serlo: hasta una de cada cinco emergencias y, con solo cinco cifras medidas, hasta dos de cada cinco cifras, según el intervalo. Y no se sabe cuántas quedan fuera. Lo dicho sobre vías y evacuaciones no se muestra, tampoco el cierre de 15 días de la Panamericana Sur. El texto es del medio, no una cita, y la hora es la de la nota | Callarlas dejaba sin mostrar lo más grave del día; cada una lleva su enlace | Con 30 titulares nuevos de vías y evacuaciones, o 50 etiquetados por una persona |
| T311 | 2026-12-28 | Sale una declaración por tema y lugar, la más nueva; en las cifras, una por autoridad | Si dos autoridades hablan de la misma vía o evacuación, se ve solo la última. Un conteo de muertos con más de un día de atraso frente a otro del mismo lugar no sale; dentro de un día pueden verse hasta cuatro distintos | Sin eso, la misma emergencia eléctrica ocupaba once filas | Si alguien pide ver las dos versiones |
| T312 | 2026-12-28 | Vale el titular de cualquier medio peruano que ya lee el sitio | Un titular equivocado de un medio chico puede tapar durante horas uno correcto de otro | Todos llevan medio, hora y enlace, y ninguno entra en un conteo | Si se ve un caso |
| T313 | 2026-12-28 | Un reporte de vías con otro ya vencido marca la fuente «Atrasado», pero sus cifras siguen a la vista hasta las 36 horas | Los días en que el MTC no publica uno de los dos, la fuente sale atrasada sin que falle nada nuestro | Quitar los cierres sería peor que mostrarlos con esa advertencia | Si el MTC pasa a publicar uno al día |
