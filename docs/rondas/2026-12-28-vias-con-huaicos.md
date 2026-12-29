# 2026-12-28 · Las vías cerradas de Arequipa salen el mismo día y dicen que hubo huaicos

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El 27 de diciembre un ministro contó [47 huaicos y derrumbes entre Atico y Ocoña](https://diariocorreo.pe/edicion/arequipa/arequipa-47-huaicos-afectan-62-kilometros-de-la-panamericana-sur-y-ministro-arnillas-piden-no-viajar-noticia/) y el MTC anunció [un cierre de 15 días](https://www.gob.pe/institucion/mtc/noticias/1492295-comando-fen-mtc-anuncia-ruta-alterna-que-conecta-lima-y-arequipa-tras-huaicos-que-han-afectado-la-panamericana-sur) (consultados el 28). El tablero no los mostraba como huaicos y daba 6 vías cerradas en el país | Lo que decía `main` contra la fuente viva, abajo |
| R1 | Que un tramo diga que hubo huaicos cuando el reporte del MTC lo cuenta, y que el reporte de la noche se lea el mismo día. Puertas G1b, G2 y G6. Papeles: QRE, DOM, DSV, ADV y PRL | `test_se_dice_que_hubo_huaicos_aunque_el_mtc_marque_otra_causa`, `test_el_reporte_de_la_noche_se_lee_aunque_la_tabla_no_lo_tenga` |
| R2 | Reporte del MTC de la noche del 28 de diciembre: 15 tramos cerrados y 124 restringidos. Las siete filas cerradas de Arequipa llevan otra causa en su primera línea y «huaico» en el relato. La página de la mañana no tenía reporte del 28 y la tabla del equipo seguía en la noche del 27 | El libro, leído con `ext_mtc` |
| R3 | 1: cambiar la causa a «Huaico» (contradice lo que marcó el MTC). 2: una familia nueva de indicador (cambia el contrato y todas las pantallas). Elegida 3: la causa del MTC y, entre paréntesis, «hubo huaicos». Para el atraso: 1, adelantar la hora del flujo del equipo (el MTC no tiene hora fija). Elegida 2: leer también la página de la noche | `tablero-vias.test.mjs` lee el texto nuevo |
| R4 | Dos revisiones independientes. Las etiquetas salieron bien en las 271 filas reales de los dos reportes, y hubo un veto: un reporte de la noche con la fecha del día que empieza dejaba las vías sin valor. Corregido | `test_un_reporte_de_la_noche_mal_fechado_no_borra_el_ultimo_bueno`, `test_el_libro_tambien_dice_que_hubo_huaicos` |
| R5 | Con el libro de la noche como respaldo, una vía que se cerró entre la mañana y la noche tiene que llevar la fecha de ese día, y si ese libro no sirve vale el de la mañana | `test_una_via_que_se_cerro_entre_la_manana_y_la_noche_se_cerro_ese_dia`, `test_si_el_libro_de_la_noche_no_sirve_vale_el_de_la_manana` |
| R6 | Contra la fuente viva, 28 de diciembre, 7:50 PM de Lima. `main`: noche del 27, 6 cerradas, 3 en Arequipa. Este cambio: noche del 28, 15 cerradas, 7 en Arequipa, las 7 con «hubo huaicos». Se quitó una por una cada palabra de la regla que descarta huaicos (28 cambios), y cada vez falla un caso | `test_solo_un_huaico_que_ocurrio_cambia_la_causa` |
| R7 | T300. El reporte cubre solo la red nacional: no trae la Costanera Norte de Ilo ni los km 613 y 614 de Atiquipa que la prensa atribuye a la SUTRAN, que responde 403 y no se evade | Sin prueba: es el alcance de la fuente |
| R8 | `docs/tablero/externo.md`. Lo que declaran las autoridades va aparte, en otro cambio, y nunca se suma a los conteos. Volver atrás: revertir el commit | `test_agent_md.py` |

## Decision red team

1. El relato nombra un huaico que se teme o que no ocurrió, o un sitio llamado Huayco. Fixed para las formas de la prueba `test_solo_un_huaico_que_ocurrio_cambia_la_causa`; una redacción nueva puede escapar (T300).
2. El relato recuerda un huaico viejo de un tramo que sigue restringido por otra causa. Gap: T300; el texto dice «hubo», en pasado.
3. El libro de la noche y el de la mañana se mezclan y una fecha retrocede. Fixed: el orden es por día y turno, y nunca se vuelve a uno más viejo que lo guardado.
4. La página de la noche cae y tumba la fuente. Fixed: `test_sin_la_pagina_de_la_noche_vale_el_libro_de_la_manana`.
5. Una pantalla que sume tramos por causa puede contar uno en derrumbes y otra vez en huaicos. Accepted: ocurrieron los dos; los totales de vías salen del estado, no de la causa. Hoy ninguna fila suma huaicos de las vías.
6. Un estado guardado por el código anterior conserva la causa sin huaicos. Accepted: dura hasta el siguiente reporte, medio día a lo más.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T300 | 2026-12-28 | Un tramo dice «hubo huaicos» si el relato del MTC nombra uno que ocurrió, aunque la causa marcada sea otra | El relato junta varios días: el huaico puede ser anterior al daño que hoy corta la vía | Callarlo escondía los siete cierres de Arequipa; el texto conserva la causa del MTC y habla en pasado | Si el MTC empieza a marcar más de una causa por tramo |
