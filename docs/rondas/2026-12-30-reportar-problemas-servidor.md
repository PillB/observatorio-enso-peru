# 2026-12-30 · Reportar problemas desde la pantalla: servidor y consola (etapa 3 de 4)

El diseño, cómo se usa y cómo se enciende están en [docs/qa-reportes.md](../qa-reportes.md). Al publicar esto no cambia nada para quien
visita el sitio: sin `QA_DB` y `QA_SECRETO`, el servidor responde que está apagado.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas pasadas que tocan: una cuenta que conserva lo que ya no puede ver, un despliegue anterior con la misma base, un correo que falla sin que nadie se entere | `qa_api.test.mjs` |
| R1 | Recibir, clasificar y cerrar reportes, con las cuentas del tablero. pillb1 aprobó programarlo en borrador. La base, los papeles y el correo no se encienden sin el propietario. Papeles: SEC, PRL, ADV, UXA, QRE | `test_reportes_consola.py` |
| R2 | Las fuentes de la etapa 1, y los límites de D1 y de Pages Functions que el repositorio ya usa | Sin prueba: es lectura |
| R3 | Tres decisiones con dos alternativas cada una; abajo | Abajo |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | `functions/_lib/qa*.js`, `public/admin/reportes*`, `reportar/envio.js` y el enlace del pie | `qa_api.test.mjs`, `test_reportes_consola.py` |
| R6 | Recorridos con navegadores separados: visitante, dos que prueban y quien supervisa. Doce cambios a mano en el código; once hicieron fallar su prueba. Uno no: mostrar «Qué pasó» como código en vez de texto. La prueba solo miraba el título; ahora mira los dos y falla | `test_un_visitante_avisa_desde_el_pie_y_quien_supervisa_lo_lee_como_texto` |
| R7 | Respuesta que se pierde, imagen que no llega, sesión vencida, base llena, correo caído: se dice y no se pierde ni se duplica nada. T720 a T724 | `test_si_el_envio_falla_no_se_pierde_y_reintentar_no_duplica`, `test_si_falla_la_imagen_se_dice_y_se_manda_solo_lo_que_falta`, `test_si_la_sesion_vencio_no_sale_como_del_publico` |
| R8 | Falta la revisión de pillb1. No se probó en Cloudflare ni salió un correo de verdad: ninguna de las dos cosas está encendida | Sin prueba: espera el permiso |

## Decision red team

### D1 — Primero se guarda en el navegador y después se envía

Alternativas: enviar directo, descartada porque sin red se pierde lo escrito; reintentar solo por detrás, descartada porque alguien
puede haber cambiado de idea o de cuenta, y el reporte saldría sin que lo sepa.

1. El servidor lo guardó y la respuesta se perdió. Fixed: el número del reporte es el mismo y no se duplica (`test_si_el_envio_falla_no_se_pierde_y_reintentar_no_duplica`).
2. La sesión venció y sale como del público. Fixed: la página dice con qué cuenta creía estar (`test_si_la_sesion_vencio_no_sale_como_del_publico`).
3. Llega el texto y no la imagen. Fixed: se anota qué falta y se manda solo eso (`test_si_falla_la_imagen_se_dice_y_se_manda_solo_lo_que_falta`).
4. En una computadora compartida, otra persona lee lo que quedó. Trade-off T720.
5. Quien ya tenía reportes de la etapa 2 los pierde. Fixed: `test_lo_guardado_con_la_version_anterior_sigue_ahi_y_se_puede_enviar`.

### D2 — El público entra por el pie, y se pregunta al servidor recién ahí

Alternativas: un botón flotante para todos, descartada porque tapa la página en un teléfono; escribir en el sitio publicado si está
encendido, descartada porque apagarlo obligaría a publicar de nuevo.

1. Cada visita hace un pedido más y gasta el cupo. Fixed: solo si se llega al pie (`test_el_publico_no_ve_el_enlace_si_no_se_recibe_ni_se_pregunta_antes_de_llegar_al_pie`).
2. Se ofrece y no hay quien reciba. Fixed: la misma prueba.
3. Casi nadie llega al pie, y un problema grave no se reporta. Trade-off T721.
4. Alguien cree que pide auxilio. Fixed: la ventana dice arriba que no es para emergencias, con los teléfonos. Queda T648.
5. Un navegador llena solo el campo escondido contra robots. Fixed: la ventana no dice «enviado» si no recibió un número.

### D3 — La consola usa las cuentas del tablero

Alternativas: las cuentas de la consola de lugares, descartada porque no tienen papeles por área; un código compartido, descartada porque no dice quién hizo qué.

1. Quien prueba ve lo que escribió un desconocido. Fixed: solo desde que alguien lo acepta (`test_lo_del_publico_no_lo_ve_quien_prueba_hasta_que_alguien_lo_acepta`).
2. Dos personas cambian el mismo reporte. Fixed: la segunda ve lo que hizo la primera, y se le avisa (`test_dos_personas_a_la_vez_la_segunda_ve_lo_que_hizo_la_primera`).
3. Una cuenta de otra área entra. Fixed: `test_otra_cuenta_del_tablero_no_entra_y_se_le_dice`.
4. Se cae la base del tablero y nadie puede entrar. Trade-off T722.
5. El texto de un desconocido se ejecuta, en la página o en una hoja de cálculo. Fixed: `test_un_visitante_avisa_desde_el_pie_y_quien_supervisa_lo_lee_como_texto`, `test_anotar_buscar_descargar_y_borrar_lo_escrito`.

## Compensaciones

- **T720.** El reporte enviado deja una copia en el navegador. En una computadora compartida, otra persona puede leerla. Se borra en «Mis reportes».
- **T721.** El enlace está al pie de páginas largas y poca gente lo verá. A cambio no estorba ni gasta. Si llegan pocos reportes, se busca otro lugar.
- **T722.** Con la base del tablero caída no se puede entrar a clasificar ni enviar. El reporte queda en el navegador.
- **T723.** No se puede cerrar como «arreglado» hasta la etapa 4, que trae volver a probar. Hasta entonces, lo arreglado queda en «Por probar». Resuelta en la etapa 4.
- **T724.** Los reportes vencidos se borran cuando el robot del tablero corre, cada hora, o cuando llega otro. Si el robot se detiene, se borran tarde.
