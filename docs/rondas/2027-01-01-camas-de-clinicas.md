# La página de camas suma las clínicas: cuántas camas tienen

La página decía cuántas camas hay en los hospitales del MINSA y en EsSalud, y nada de las clínicas. SUSALUD publica cada mes cuántas camas tiene cada establecimiento privado, no cuántas están libres.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Una cantidad de camas sin ocupación puede leerse como camas libres | `las clínicas dicen cuántas camas tienen, nunca cuántas están ocupadas, y no cambian lo demás`, en `tablero-camas.test.mjs` |
| R1 | El total del país va arriba, con su mes y su fuente. Cada zona y cada departamento llevan el suyo, sin color ni porcentaje | La misma prueba |
| R2 | Solo se escribe lo que SUSALUD cuenta: una zona o un departamento sin dato no lleva un cero | La misma prueba |
| R3 | Otras dos rutas. Sumarlas con las del MINSA: bajaría la ocupación del país con camas de las que no se sabe si están libres. Una capa propia del mapa: los otros mapas son de ocupación y usan sus colores | La cifra del país sigue siendo la del MINSA, en la misma prueba |
| R4 | Maneras de equivocarse, abajo | `sin el total de las clínicas, la página queda como estaba` |
| R5 | `camas.js` lee la familia `clinicas-camas`, y la fuente entra en las dos listas de lo que se ve sin cuenta | `test_la_lista_publica_solo_nombra_fuentes_que_existen_y_ninguna_manual` |
| R6 | Dos mutaciones: escribir el cero de una zona sin clínicas y seguir sin el total del país. Cada una hace fallar su prueba | `tablero-camas.test.mjs` |
| R7 | Con un renglón más, la página se salía 36 px a 1366×600 y a 1920×1080. El total pasó a la línea de las fuentes y cada zona lo lleva junto a EsSalud | `test_todo_entra_en_la_pantalla` |
| R8 | La fila nacional puede llegar antes o después que esta página: sin ella no se dibuja nada | `sin el total de las clínicas, la página queda como estaba` |

## Revisión en contra

| Qué puede salir mal | Qué se hizo |
|---|---|
| Se leen como camas libres | Fixed: dice «en total», sin color. `las clínicas dicen cuántas camas tienen, nunca cuántas están ocupadas, y no cambian lo demás` |
| Llegan departamentos sin el total del país, o sin mes | Fixed: no se dibuja ninguno. `sin el total de las clínicas, la página queda como estaba` |

## Lo que se cede

| Nº | Qué | Por qué se acepta |
|---|---|---|
| T1905 | En cada zona las clínicas van sin su mes | El mes está arriba y en la cabecera de la tabla; repetirlo en cada zona pasaba a otro renglón y la página dejaba de entrar en una portátil |
| T1906 | «Clínicas» nombra a todos los establecimientos privados | Es la palabra que se usa, y la línea de arriba dice «establecimientos privados» |
