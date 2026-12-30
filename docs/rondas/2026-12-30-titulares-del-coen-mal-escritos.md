# 2026-12-30 · Titulares del COEN con errores de tecleo

**Pedido.** R18-357 del relevo, la incidencia 357: dos titulares del COEN salían con su rótulo administrativo, sin decir limpio el peligro ni el lugar.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Tercera vez con la misma causa: el 20 y el 23 de diciembre ya se corrigieron formas nuevas del rótulo, una por una | `test_december_titles_are_rewritten`, `test_hand_typed_labels_of_23_december_are_read` |
| R1 | Meta: que se lean los dos, y que un titular sin leer siempre avise | `test_un_error_de_tecleo_no_deja_el_titular_sin_leer` |
| R2 | Se leyeron los 527 titulares distintos que guardó `data-peru` desde el 20 de diciembre. Cinco salían mal y solo dos avisaban: «RREPORTE», «COMPLEMETARIO», «28 DIC2026», «LLUVIAS INTENSAS EL DISTRITO DE» y «-APURIMAC -» | La misma prueba, con los cinco tal como llegaron |
| R3 | Otras rutas, abajo | Sin prueba: es la comparación que decide |
| R4 | Equipo rojo, abajo | Las pruebas que nombra |
| R5 | El rótulo se compara con los cuatro que usa el COEN por `textnorm.lookup`, que tolera una letra. La fecha admite espacios y el lugar, la falta de «EN» | `test_un_error_de_tecleo_no_deja_el_titular_sin_leer` |
| R6 | En los 527, cambian esos cinco y ninguno más; quedan cero sin leer | `test_un_incendio_urbano_con_el_rotulo_mal_escrito_tampoco_pasa_por_peligro_natural` |
| R7 | Lo que no se reconoce se publica y abre incidencia, diga o no «REPORTE» | `test_lo_que_no_se_reconoce_se_publica_y_siempre_avisa` |
| R8 | La incidencia 357 se cierra sola en la publicación siguiente | Sin prueba: la cierra el flujo diario |

## Decision red team

**Alternativas.** (a) Sumar cada forma a la expresión, como las dos veces anteriores: el próximo error vuelve a salir mal. (b) Tomar el peligro y el lugar sin mirar el rótulo: un documento de otra
clase pasaría por un reporte de emergencia.

1. **Un documento distinto pasa por reporte.** `Fixed:` con dos letras de diferencia ya no se reconoce, y avisa (`test_lo_que_no_se_reconoce_se_publica_y_siempre_avisa`).
2. **Un incendio urbano con el rótulo mal escrito llega al mapa.** `Fixed:` se lee y se descarta (`test_un_incendio_urbano_con_el_rotulo_mal_escrito_tampoco_pasa_por_peligro_natural`).
3. **Un peligro inminente se cuenta como ocurrido.** `Does not apply:` se decide con el rótulo ya reconocido (`test_an_imminent_danger_report_is_read_and_says_it_has_not_happened`).
4. **Una fecha con un mes desconocido se adivina.** `Does not apply:` sigue sin leerse (`test_a_title_in_yet_another_form_is_published_clean_and_reported`).
5. **Más avisos por formas que no son reportes.** `Does not apply:` en los 527 titulares no aparece ninguno.

## Compensaciones

- **T823.** «Lluvas intensas» se publica como lo escribió el COEN: se corrige el rótulo, no lo que dice la institución.
