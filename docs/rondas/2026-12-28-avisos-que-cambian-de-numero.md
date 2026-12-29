# 2026-12-28 · «Sube a rojo: Aviso N° 544», y lo que pasó es que el SENAMHI le cambió el número

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | A las 4:12 de la tarde el sitio leyó dos avisos nuevos en los mapas del SENAMHI: el 543 (rojo, desde el 30) y el 544 (naranja, desde el 29). Antes de las 4:47 el SENAMHI les había cambiado el número entre ellos. Los niveles y los días de cada uno eran los mismos | Los mapas de los dos, comparados distrito por distrito con los de la edición 110 |
| R1 | Meta: que un cambio de número no se cuente como una subida, sin callar ninguna subida de verdad. Puerta G2. Roles DOM, ADV | La de R5 |
| R2 | El Boletín compara cada aviso con el que tenía su número. Con lo que el SENAMHI publica ahora, la edición siguiente decía «Sube a rojo: Aviso meteorológico N° 544», con correo inmediato | La edición 110 y los mapas de las 4:47 |
| R3 | Comparar los avisos por su contenido y no por su número: dos avisos iguales de días seguidos se confundirían. No decir subidas de los avisos leídos de los mapas: callaría las de verdad. Elegida: se cambia el número solo si cada aviso trae justo las fechas, distintas, y el nivel que tenía el otro, y si los dos estaban y siguen | T206 |
| R4 | Cinco formas de fallar, abajo | Abajo |
| R5 | `_renumbered` en `boletin.py`, y las fechas de cada aviso en `state.events` | `test_dos_avisos_que_el_senamhi_cambia_de_numero_no_suben` |
| R6 | Seis cambios puestos a propósito en la regla, uno por uno: las pruebas notaron los seis. Quitar «uno sin fechas no se compara» juntaba dos ríos, uno que subía y otro que bajaba | `test_un_rio_que_sube_mientras_otro_baja_se_dice` |
| R6, segunda | Una revisión encontró que la regla también juntaba dos avisos con las mismas fechas y nivel: «Vuelve a regir» en cada edición, y un aviso rojo nuevo sin anunciar si otro igual salía de la lista. Ahora los dos números tienen que estar en las dos ediciones y sus fechas tienen que ser distintas | `test_un_aviso_igual_a_otro_reemplazado_no_vuelve_a_regir_en_cada_edicion`, `test_dos_avisos_de_los_mismos_dias_que_cruzan_su_nivel_si_cambian` |
| R7 y R8 | Se mira en la próxima edición en que el SENAMHI cambie dos números | Sin prueba: es una revisión del sitio |

## Decision red team

1. Un aviso sube de verdad a la vez que otro baja, y se toma por un cambio de número. Fixed: tienen que coincidir también las fechas, `test_dos_avisos_que_el_senamhi_cambia_de_numero_no_suben`.
2. Un número nuevo trae lo que tenía otro, y no se anuncia. Fixed: los dos números tienen que estar en las dos ediciones; el que no estaba siempre se anuncia, en la misma prueba.
3. Dos ríos cambian de nivel en la misma edición. Fixed: `test_un_rio_que_sube_mientras_otro_baja_se_dice`.
4. El estado publicado antes no trae las fechas. Fixed: se compara por el número, como hasta ahora, `test_un_estado_sin_fechas_no_cambia_ningun_numero`.
5. El departamento sí cambia de nivel por el camino. Fixed: esa línea sale del nivel del departamento y no del número, y no se toca.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T206 | 2026-12-28 | Si el SENAMHI cambia el número y a la vez una fecha o el nivel más alto, se cuenta como hasta ahora: el aviso «sube» | Una línea de más en ese caso | Callarla podría esconder una subida de verdad | Si vuelve a pasar con las fechas cambiadas |
