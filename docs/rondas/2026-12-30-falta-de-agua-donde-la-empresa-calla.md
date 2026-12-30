# La falta de agua donde la empresa no anota sus cortes

30 de diciembre de 2026. Lo pidió el equipo: que el Tablero tenga todas las alertas de agua, vías y lagunas. Las lagunas, las vías y los cortes de agua ya
estaban. Faltaba Piura: la EPS Grau no anota en el registro de SUNASS desde el 11 de diciembre, y el Tablero decía «no se sabe si hay».

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | El Tablero ya nombraba a la empresa callada, y lo dice bien: un cero no es un cero. Faltaba lo que sí se sabe. Ninguna PR abierta lo toca | Sin prueba: es una lectura del código y de las PR |
| R1 | Decir, donde la empresa calla, qué cuentan las entidades oficiales, con sus palabras, su fecha y su enlace | `test_la_falta_de_agua_de_piura_sale_con_el_titulo_la_fecha_y_el_enlace_de_cada_entidad` |
| R2 | [Vivienda](https://www.gob.pe/institucion/vivienda/noticias/1492248-piura-ministerio-de-vivienda-lidera-acciones-para-acelerar-el-restablecimiento-del-servicio-de-agua-potable), la [ANA](https://www.gob.pe/institucion/ana/noticias/1492173-piura-ana-interviene-canal-inoperativo-desde-1990-para-habilitar-ruta-alterna-de-agua-ante-emergencia) y [Defensa](https://www.gob.pe/institucion/mindef/noticias/1492289-ministerio-de-defensa-20-buzos-de-la-marina-de-guerra-intensifican-trabajos-para-lograr-dotar-de-agua-potable-a-distritos-de-piura) lo publicaron entre el 25 y el 27 de diciembre. Se archivó lo que gob.pe dio esa noche, con cada texto cortado a 620 letras | `test_las_notas_archivadas_que_hablan_de_una_falta_de_agua` |
| R3 | 1: anotarlo a mano en la consola (depende de que alguien lo haga y lo retire). 2: buscar en todo gob.pe «agua potable Piura» (de 25 resultados, ninguno hablaba de la falta de agua: la búsqueda junta palabras sueltas). 3: contarlo como un corte rojo (la nota no da horas ni conexiones). Elegida 4: cuatro entidades, solo donde una empresa calla, sin color y sin sumar | `test_donde_la_empresa_anota_manda_el_registro_y_no_se_pide_nada` |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | `ext_agua_notas.py`; en la tarjeta de Servicios, una frase junto a «sin dato de Piura»; en el detalle de Agua, las notas debajo de los cortes | «si una nota oficial habla de una falta de agua donde la empresa calla, la tarjeta lo dice sin sumarla a los cortes» |
| R6 | Mutaciones a mano: quitar la condición de empresa callada, ocho días en vez de siete, no quitar las repetidas, buscar el departamento como parte de otra palabra y no mirar «evitar». Cada una hace fallar una prueba | `test_pasada_una_semana_la_nota_no_se_muestra`, `test_el_departamento_es_una_palabra_entera`, `test_la_misma_nota_de_dos_entidades_va_una_vez` y `test_que_nota_habla_de_una_falta_de_agua` |
| R7 | Si una entidad no responde salen las demás y se dice; si no responde ninguna, la fuente falla. La deriva de formato corre sobre las cuatro búsquedas | `test_si_una_entidad_no_responde_salen_las_demas_y_se_dice` y `test_se_prueban_todas_las_fuentes_que_se_piden` |
| R8 | `docs/tablero/externo.md`. Volver atrás: revertir el commit; la tarjeta vuelve a decir solo «sin dato de Piura» | `test_cada_ronda_de_docs_rondas_dice_con_que_se_probo` |

## Decision red team

1. El agua ya volvió y la nota sigue. Trade-off T680: se ve hasta 7 días, con su fecha.
2. La nota habla de otro lugar y nombra al departamento de paso. Fixed: solo cuentan el título y las primeras 520 letras.
3. «Obras para evitar la falta de agua» cuenta como una falta. Fixed: `test_que_nota_habla_de_una_falta_de_agua`.
4. Dos entidades publican la misma nota. Fixed: va una vez.
5. La empresa vuelve a anotar. Fixed: manda el registro y las notas no se piden.
6. La regla se midió con las mismas notas con que se escribió. Trade-off T681.

## Segunda vuelta: la revisión automática y la EPS Grau

La [revisión](https://github.com/PillB/observatorio-enso-peru/pull/481) halló que la regla tomaba por falta de agua una obra, la lluvia empozada y
un servicio ya repuesto, y que «San Martín de Porres» pasaba por San Martín. Los cuatro casos eran ciertos y ahora son pruebas:
`test_que_nota_habla_de_una_falta_de_agua` y `test_el_departamento_es_una_palabra_entera`.

Se buscó dónde se publican los cortes de Piura. La EPS Grau escribe en gob.pe (`epssgrau`, con doble ese) y se agregó:
`test_las_notas_de_la_empresa_salen_aunque_no_nombren_al_departamento`. El 29 de diciembre su última nota sobre la falta de agua era del
18, así que ese día no suma ninguna. El horario por zona está en su consulta de cisternas, que aquí no se lee. Mutaciones de esta vuelta: no mirar si
el agua volvió, no quitar los lugares con nombre de departamento, pedir a la EPS Grau siempre y no aceptar sus notas. Cada una falla.

Una segunda revisión halló dos cosas más. «No hay desabastecimiento de agua» contaba como una falta: ya no
(`test_que_nota_habla_de_una_falta_de_agua`). Y con notas de Piura y de Ica a la vez, la pantalla pasaba 6 px del alto a 1366 × 768 en su medición (aquí no se reprodujo): ahora dice
«sin dato de Ica y Piura (hay notas oficiales)», y en cuáles va en el texto largo («con notas de dos departamentos la tarjeta no se alarga»).

Una tercera vuelta de la revisión automática: «mientras se restablece» y «aún no se ha restablecido» se leían como agua repuesta, y el agua de
riego contaba como potable. Los dos casos están en `test_que_nota_habla_de_una_falta_de_agua`.

Siguieron más titulares de ejemplo (cortes por deuda, obras, clases suspendidas, Lima como origen, «vuelve el agua»). Cada uno es un caso de la misma
prueba, pero una lista de frases nunca los cubre todos. Por eso el Tablero dejó de afirmar que falta agua: dice «notas oficiales sobre el agua en
Piura», y el título de cada nota cuenta lo demás («si una nota oficial habla de una falta de agua donde la empresa calla, la tarjeta lo dice sin sumarla a los cortes»).

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T680 | 2026-12-30 | Una nota se muestra 7 días o hasta que la empresa vuelva a anotar | Si el agua vuelve y nadie lo publica, la nota sigue hasta una semana. Si la falta dura y nadie publica, desaparece | El Tablero no sabe cuándo vuelve el agua. La nota lleva su día y su enlace | Si se ve una nota de algo ya resuelto |
| T681 | 2026-12-30 | La regla busca frases, y se ajustó con las 125 notas de una noche | Puede perder una nota escrita de otra forma, y no se midió con otras | Lo que sale es el título de la entidad, no un dato que se deduzca | Tras una semana de corridas |
| T682 | 2026-12-30 | No va en rojo ni entra en la cinta, el mapa o los conteos | Piura no se ve como crisis de agua aunque lo sea | El rojo es por horas seguidas, y la nota no las dice | Si el equipo acuerda un color para esto |
| T683 | 2026-12-30 | No sale en «Datos públicos» | Sin cuenta no se ve | Lo que se agrega ahí se aprueba aparte | Cuando el equipo lo decida |
