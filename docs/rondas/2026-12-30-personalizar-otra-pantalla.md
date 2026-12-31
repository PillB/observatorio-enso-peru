# 2026-12-30 · «Personalizar» en una pantalla aparte

Pedido del propietario: que la pantalla de alimentos, que prepara otro equipo, funcione como «Cómo amaneció»: tres secciones con bordes que se arrastran, dentro de
«Personalizar». Esta ronda prepara lo común. En el sitio no cambia nada: ninguna subpestaña declara secciones todavía.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Los anchos existían solo para tres secciones con nombre fijo, y «Personalizar» solo abría en «Cómo amaneció» y «Lo que viene» | Ninguna: es la lectura del código |
| R1 | Que otra pantalla solo declare sus secciones, y que lo guardado de una no toque a la otra. Papeles: UXA, ARC, QRE | `test_con_sesion_cada_pantalla_guarda_lo_suyo_y_al_ir_y_volver_no_se_mezclan` |
| R2 | Una página abierta con el código de antes deja toda la vista guardada si en `orden` hay una lista que no conoce, y todos los anchos si hay uno que no conoce | `lo guardado de una pantalla no se entiende…` |
| R3 | Dónde guardarlo. 1: en `orden` y `anchos` (R2). 2: en otra clave del navegador (dos avisos entre pestañas y dos «Deshacer»). 3: cada módulo por su cuenta (se repite todo y se desvía). Elegida 4: un campo nuevo, `pantallas`, que el código de antes ignora | `una vista guardada antes, sin ese campo, se lee igual y sin aviso` |
| R4 | Abajo | Las que se nombran |
| R5 | `anchos.js` y `paneles.js` reciben qué secciones hay; `pantallas-suyas.js` decide, `pantalla-suya.js` dibuja, y `publico.js` se la pasa al módulo | `tablero-pantallas-suyas.test.mjs`, `test_tablero_pantalla_suya.py` |
| R6 | Una pantalla de prueba: ratón, teclado, ventana, papel, otra pestaña, con y sin sesión, en tres tamaños | `test_tablero_pantalla_suya.py` |
| R6b | Diez cambios hechos a propósito en el código. Ocho hacían fallar una prueba y dos no: al salir de la pantalla, la de antes seguía oyendo los toques o dueña de la ventana. Ya tienen la suya y los diez fallan | `test_al_salir_y_volver_la_ventana_es_la_de_cada_una_y_un_toque_cuenta_una_vez` |
| R6c | La revisión automática halló dos faltas, reproducidas antes de corregir: con dos pestañas, «Deshacer» no quitaba el pliegue propio si la otra había plegado otra sección; y sin sesión el estilo se guardaba pero no se veía hasta recargar | `deshacer va pliegue por pliegue…`, `test_el_estilo_cambia_al_momento_aunque_no_haya_datos_de_las_pantallas_con_cuenta` |
| R6d | Unida con #490, que cambia de clase lo que se corre por dentro, una lista larga alargaba la página. Git no marcaba conflicto. La pantalla lleva ahora las dos clases | `test_una_lista_larga_se_corre_dentro_de_su_seccion_y_la_pagina_no_crece` |
| R6e | Una revisión con Codex halló nueve faltas. Las nueve se reprodujeron con una prueba antes de corregir. Las dos graves: con dos secciones plegadas el aviso en rojo no se veía, y un tema que pasaba a rojo podía quedar último en un orden propio. La prueba del pliegue leía también lo escondido: ahora mira solo lo visible | `test_se_pliega_dice_lo_suyo…`, `test_lo_que_pasa_a_rojo_va_primero…`, `test_mostrar_todo_de_esta_pantalla…`, `test_una_lista_de_mas_de_cien…`, `test_ensanchar_parte_de_los_anchos…`, `test_deshacer_devuelve_un_tema_quitado…`, `test_la_ventana_abierta_sigue_a_la_lista`, `test_el_boton_no_cuenta…`, `test_plegar_con_enter…` |
| R6f | Codex leyó la versión unida: siete faltas corregidas y dos a medias, reproducidas las dos. Mover un borde con el ratón o las flechas partía de los anchos que esta pestaña conocía y borraba los de otra; en «Cómo amaneció» pasaba igual. Ahora se guarda cuánto se movió ese borde, sobre lo último guardado. Y la ventana abierta seguía nombrando una lista que el módulo ya no entrega | `test_mover_un_borde_parte_de…`, `test_mover_un_borde_no_pisa…`, `test_la_ventana_abierta_deja_de_nombrar…` |
| R7 | Una sección que deja de existir no estorba, y un valor que no se entiende devuelve solo esa pantalla a la de siempre | `queda siempre una sección abierta…` |
| R8 | Falta probarla con la pantalla de verdad, en Safari y Firefox, y con un lector de pantalla | Ninguna |

## Decision red team

- **¿Y si alguien quita un tema y ese tema se pone en rojo?** Vuelve solo. También si bajó y volvió a subir. `test_lo_quitado_vuelve_si_empeora_tambien_despues_de_haber_mejorado`.
- **¿Y si lo rojo está en una sección plegada?** Con una plegada lo dice su lista; con dos, la tira angosta. Depende de que el módulo lo marque en `resumen` y dé su `rango`. `test_se_pliega_dice_lo_suyo_y_siempre_queda_una_abierta`.
- **¿Y si el módulo no dice la gravedad?** Se toma como sin dato y no se puede quitar. `lo rojo, lo que no tiene dato y lo que empeoró se ven aunque se hayan quitado`.
- **¿Y si pliega todo?** La última abierta no se pliega. `test_se_pliega_dice_lo_suyo_y_siempre_queda_una_abierta`.
- **¿Y si manda una captura?** La cabecera dice «Vista personal» y qué cambió. La misma prueba.

## Compensaciones

- **T770.** Una pestaña con el código de antes ignora lo de esta pantalla, pero si guarda un cambio suyo, lo borra. Pasa solo mientras quede una pestaña abierta sin recargar.
- **T771.** «Volver a la vista original» en una pantalla aparte también quita el estilo elegido, que es de todo el Tablero, como ya lo hace en las otras. No toca lo guardado de otra pantalla.
- **T772.** Las marcas de color, los efectos, los indicadores propios y el Modo sala siguen siendo solo de las pantallas con cuenta.
- **T773.** Si dos pestañas muestran datos de horas distintas, la que baja la gravedad de un tema quitado la anota para las dos: a lo sumo el tema vuelve antes.
- **T774.** Lo rojo sube al principio aunque la persona lo haya puesto último, igual que en «Cómo amaneció». La ventana lo dice.
- **T775.** Si otra pestaña cambió los anchos y su aviso no llegó, el borde puede quedar en otro lugar que donde se soltó: se mueve lo mismo, sobre lo que la otra dejó. Si la otra plegó esa sección, no se mueve nada.
