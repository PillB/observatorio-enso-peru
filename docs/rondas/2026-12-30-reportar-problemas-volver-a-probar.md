# 2026-12-30 · Reportar problemas desde la pantalla: volver a probar (etapa 4 de 4)

Las reglas están en [docs/qa-reportes.md](../qa-reportes.md#estados). Sigue apagado hasta que se configure el servidor.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | En PyArcana se podía cerrar un reporte sin que nadie lo volviera a probar | `test_de_reportar_a_cerrar_con_dos_cuentas` |
| R1 | Volver a probar, la lista de lo que toca probar, cerrar como arreglado y su historia. Papeles: PRL, UXA, SEC, QRE | `qa_api.test.mjs` |
| R2 | El análisis de la etapa 1; ninguna fuente nueva | Sin prueba: es lectura |
| R3 | Dos decisiones con dos alternativas cada una; abajo | Abajo |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | `qa-pruebas.js` y `reportes-prueba.js`. De paso, a quien reporta algo grave desde fuera se le decía que salió un correo cuando ese correo era anterior a su reporte: lo halló la lectura de #495 | `qa_api.test.mjs` |
| R5, segunda lectura | Codex halló cinco fallas en la etapa 3 y pillb1 las reprodujo: «Guardar» podía enviar; lo abierto podía verse en la cuenta siguiente; una captura borrada podía volver; se decía que salió un correo de otro reporte; uno del público podía llevar un usuario. Corregidas aquí, cada una con una prueba que falla sin su arreglo | `test_guardar_no_envia_aunque_el_servidor_conteste_mientras_se_guarda`, `test_lo_de_una_cuenta_no_aparece_en_la_siguiente`, `test_quien_leyo_sin_cuenta_no_envia_con_nombre_si_entro_en_otra_pestana`, `qa_api.test.mjs` |
| R7, después de #509 | Una imagen que aún cargaba al apretar el botón quedaba fuera y aparecía en el borrador siguiente: ahora se la espera, y si no se puede leer no se guarda sin ella. Una captura que ya se borró no se ofrece otra vez | `test_la_imagen_que_aun_carga_va_en_su_reporte_y_no_en_el_siguiente`, `test_si_la_imagen_no_se_puede_leer_no_sale_sin_ella`, `test_una_captura_que_se_borro_no_se_ofrece_otra_vez` |
| R7, al encenderlo | Quien no había entrado solo veía «Guardar», sin saber por qué: pasó en la primera prueba real. Ahora la ventana dice que falta entrar, con el enlace, y al volver ya deja enviar. Si al volver falla la conexión, pregunta otra vez en la siguiente vuelta | `test_sin_entrar_lo_dice_y_al_volver_de_entrar_se_puede_enviar_sin_recargar` |
| R6 | De reportar a cerrar con dos cuentas; teclado, `axe` y teléfono de 320 px. En ese teléfono el formulario se salía de la pantalla: corregido | `test_probar_con_teclado_en_un_telefono_y_si_vio_algo_anterior_se_le_dice` |
| R7 | T780 a T783 | Abajo |
| R8 | Falta la revisión de pillb1, y probarlo en Cloudflare cuando se encienda | Sin prueba: espera la revisión |

## Decision red team

### D1 — Una prueba vale según la hora de lo que se vio

Alternativas: comparar el código publicado, descartada porque el sitio se vuelve a publicar con el mismo código y datos nuevos; creerle a
quien prueba, descartada porque una pestaña vieja muestra el error ya corregido.

1. La pestaña mostraba lo de antes. Fixed: se guarda, no cuenta y se dice (`test_probar_con_teclado_en_un_telefono_y_si_vio_algo_anterior_se_le_dice`).
2. Se arregló un dato sin código nuevo. Fixed: se mide con la hora del dato (`qa_api.test.mjs`).
3. Quien prueba abre la pantalla con el botón y mira otra pestaña. Trade-off T780.
4. Quien supervisa pone la hora del reloj y ninguna prueba vale. Fixed: la página propone la hora de la publicación (`test_de_reportar_a_cerrar_con_dos_cuentas`).
5. El arreglo falla y se arregla otra vez. Fixed: las pruebas de la vuelta anterior no valen, tampoco la que llega tarde: lo halló la revisión automática (`qa_api.test.mjs`).

### D2 — No cierra quien reportó ni quien hizo la única prueba

Alternativas: cerrar solo con la primera prueba buena, descartada porque una persona sola podría reportar, probar y cerrar; pedir dos
pruebas, descartada porque son pocas personas y los reportes quedarían abiertos.

1. No hay otra persona. Trade-off T781.
2. Llega un «todavía pasa» mientras alguien cierra. Fixed: se mira otra vez al guardar (`qa_api.test.mjs`).
3. Alguien cierra mientras otra persona prueba. Fixed: la prueba queda en la historia (`qa_api.test.mjs`).
4. Quien prueba conoce a otros por la historia. Fixed: no recibe nombres ni notas de otros (`qa_api.test.mjs`).
5. Nadie entra a probar. Trade-off T782.

## Compensaciones

- **T780.** La consola sabe qué publicación había al abrir la pantalla, no qué miró la persona. Se confía en ella.
- **T781.** Quien administra puede reportar, probar y cerrar sola. Tiene que marcarlo y decir por qué, y queda en la historia.
- **T782.** No hay correo que avise que algo espera una prueba. Hay que entrar a la consola.
- **T783.** Quien prueba no puede borrar su propia captura: se lo pide a quien supervisa.
