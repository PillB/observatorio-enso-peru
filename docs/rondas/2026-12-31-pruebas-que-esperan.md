# 2026-12-31 · Dos pruebas del navegador fallaban solo a veces, y otra cambiaba de nombre con la hora

**Pedido.** En los PR 529, 540 y 541 falló una prueba de una página que esos PR no tocan. Hallar la causa, saber si le puede pasar a una persona y
arreglarla de raíz. No cambia ninguna página.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se leyeron las corridas del navegador desde el 30 de diciembre. La del enlace del pie falló en una de 76 (después, también en el PR 540) y la del aviso de cambios sin guardar, en una de 139. Ninguna otra solicitud abierta las arregla | Sin prueba: es lectura |
| R1 | Meta: cada prueba espera el estado que necesita, no un tiempo, y se sabe si una persona puede perder algo | `test_si_las_noticias_llegan_tarde_el_enlace_sale_al_volver_al_pie`, `test_lo_escrito_no_se_borra_sin_preguntar` |
| R2 | Se repitieron en GitHub, con y sin carga en la máquina. Las causas y las cuentas, abajo | Las de R1 |
| R3 | Se dejaron otras rutas, abajo | Sin prueba: es una comparación |
| R4 | Equipo rojo, abajo | `test_con_las_noticias_lentas_las_pruebas_esperan_antes_de_bajar` |
| R5 | La prueba del pie baja cuando la vista terminó de cargar (`view:ready`). La del aviso lee lo escrito antes de recargar. Los archivos dentro de una prueba ya no le dan nombre | `test_un_archivo_hecho_a_otra_hora_no_cambia_el_nombre_de_la_prueba` |
| R6 | Con el ayudante de antes y las noticias lentas, la prueba nueva falla. Sin la regla de los nombres, la de los nombres falla | Las de R4 y R5 |
| R7 | Si el navegador dejara de preguntar a la velocidad de una persona, la prueba del aviso falla: sigue exigiendo la pregunta | `test_lo_escrito_no_se_borra_sin_preguntar` |
| R8 | Informe en la PR. Lo que no se sabe, al final | Sin prueba: es un informe |

## Causas

**El enlace «Avísenos de un error».** La prueba bajaba una sola vez, apenas salía la fecha de la publicación. En ese momento la página mide unos 1350 px. Las
noticias llegan después, la alargan a unos 7100 y el pie se aleja. El sitio recién mira si se llegó al pie cuando la vista terminó, así que el
enlace no salía. Con las noticias demoradas 0,6 segundos falló en 5 de 5, y en 0 de 5 si se espera la vista. A quien le pase, el enlace le sale al bajar
otra vez: salió en las 5.

**«¿Salir sin guardar?» al recargar.** En los intentos fallidos la página estaba bien: el formulario abierto, lo escrito en su lugar y el aviso pedido. Chromium
no lo consultó.

| Cuándo se recarga | Sin aviso |
|---|---|
| Enseguida después de la primera letra (el recorrido de la prueba) | 32 de 801 |
| Lo mismo, en otra corrida | 7 de 336 |
| 50 milésimas de segundo después | 0 de 323 |
| Después de leer lo escrito | 0 de 335 |
| Si ya había algo escrito | 0 de 330 |

Una persona tarda más de 50 milésimas entre escribir y recargar, y desde la segunda letra ya no pasa.

**Los nombres.** Un ZIP lleva dentro la hora en que se hizo. `test_cenepred_escenario.py` y `test_sinadef.py` lo ponían en el nombre de la prueba: dos procesos
que leían en segundos distintos veían pruebas distintas y no corría ninguna («Different tests were collected»). Se leyeron 9891
pruebas dos veces con la hora cambiada: solo las de esos dos archivos cambiaban de nombre. Los 30 archivos que no abren sin sus dependencias se miraron a mano.

## Rutas que se dejaron

- Esperar más tiempo o repetir la prueba: tapa la causa y vuelve a fallar en una máquina más lenta.
- Poner el aviso al abrir el formulario y no con la primera letra: el navegador dejaría de guardar la página para volver rápido aunque nadie haya escrito, para
  un caso que ninguna persona alcanza.
- Mirar el pie desde el inicio y no cuando la vista terminó: preguntaría al servidor en visitas que no llegaron al pie.
- Nombrar a mano cada caso de los dos archivos: el próximo ZIP en una prueba lo repetiría.

## Equipo rojo

| Cómo podría fallar | Qué pasa |
|---|---|
| 1. La espera esconde que el enlace no sale nunca | Fixed: la prueba nueva baja antes y después, y exige que salga la segunda vez |
| 2. La vista nunca termina | La prueba falla a los 20 segundos y lo dice |
| 3. Leer lo escrito esconde que el aviso dejó de pedirse | Fixed: la prueba sigue exigiendo la pregunta, y `tablero_recorridos.test.mjs` exige que se pida con la primera letra |
| 4. Un nombre nuevo rompe una lista de pruebas por saltar | No hay ninguna por nombre con archivos dentro |
| 5. Dos casos quedan con el mismo nombre | pytest los numera |

**Lo que no se sabe.** Por qué Chromium no consulta el aviso en esos primeros milisegundos. Se vio que no lo hace; la causa dentro del navegador no se comprobó.
