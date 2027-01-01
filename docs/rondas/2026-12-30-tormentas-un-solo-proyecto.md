# Tormentas: actualizar en Google Cloud no crea un segundo proyecto

30 de diciembre de 2026. Al ensayar la actualización del cálculo contra el Google de mentira de las pruebas salieron dos fallas de la línea que da la guía. Desde otra
cuenta de Google que también tiene la facturación, el proyecto que ya existe no se ve, y el instalador creaba otro completo. Y la línea empezaba con
`rm -rf observatorio-enso-peru`: pegada por error en la Mac, borra la copia de trabajo que se llame así, con lo que no se haya guardado.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El 28 de diciembre la terminal ya se había abierto con otra cuenta; se arregló para la que no contesta, no para la que contesta y no tiene nada. Los PR 533, 406, 309 y 307 tocan `docs/tormentas.md`; ninguno, el instalador | `test_con_otra_cuenta_o_sin_autorizar_se_dice_que_revisar_y_no_se_crea_nada` |
| R1 | Meta: repetir la línea de actualizar nunca crea un proyecto ni borra un archivo | `test_las_lineas_de_la_guia_no_borran_nada_y_una_sola_crea_el_proyecto` |
| R2 | Antes del cambio, con la otra cuenta: nueve cosas creadas, entre ellas el proyecto y el reloj | `test_actualizar_desde_otra_cuenta_de_google_no_crea_un_segundo_proyecto` |
| R3 | Preguntar «¿crear uno?»: quien pega una línea contesta sí sin mirar. Solo cambiar la guía: quien ya copió la línea vieja sigue igual. Elegida: crear solo con `--nuevo` | Sin prueba: es una elección |
| R4 | Cinco críticas, abajo | Abajo |
| R5 | `--nuevo` en `instala.sh`, dos líneas en la guía, y el mismo aviso para `--estado` y `--quitar` | `test_sin_nada_instalado_no_hay_que_mirar_ni_que_quitar` |
| R6 | 7 mutaciones a mano en el instalador y en la guía: cada una hace fallar una prueba | `test_pedir_uno_nuevo_donde_ya_hay_actualiza_ese` |
| R7 | Si una instalación nueva se corta después de crear el proyecto, la línea de actualizar la termina | `test_un_proyecto_recien_creado_que_la_lista_no_muestra_no_se_crea_otra_vez` |
| R8 | Informe en el PR, con lo que no se probó | Sin prueba: es un informe |

## Decision red team

Decisión: el instalador crea el proyecto solo si se le pide con `--nuevo`.

1. Quien instala por primera vez y no pone `--nuevo` se queda sin instalar. Trade-off T903: el mensaje dice qué agregar.
2. Alguien pone `--nuevo` desde la otra cuenta. Gap: desde ahí no hay forma de ver el proyecto. La guía da esa línea solo para la primera vez.
3. Alguien pone `--nuevo` donde ya hay uno. Fixed: actualiza ese (`test_pedir_uno_nuevo_donde_ya_hay_actualiza_ese`).
4. La carpeta de paso queda en el disco. Does not apply: la borra el sistema, y en Cloud Shell no cuenta contra la carpeta propia.
5. Quien tenga guardada la línea de antes la sigue usando. Fixed a medias: baja el instalador nuevo y ya no crea otro proyecto. Gap: el `rm -rf` de esa línea sigue siendo suyo.

## Lo que se cede

| N.º | Fecha | Decisión | Qué se pierde | Por qué | Cuándo revisarla |
|---|---|---|---|---|---|
| T903 | 2026-12-30 | El instalador de Google Cloud crea el proyecto solo con `--nuevo` | La primera vez hay que escribir una palabra más | Un segundo proyecto envía a la vez que el primero, y juntos pasan de lo gratis | Si alguien se traba en la primera instalación |

No se probó con Google de verdad. Not reviewed by OWN, ARC, QRE, SEC, DOM, DSV, PRL, ADV, UXA.
