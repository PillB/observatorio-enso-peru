# 2027-01-02 · El ingreso ya no borra lo que se anunció

**Pedido.** La PR #630 falló en una prueba de tormentas que no toca: había que hallar la causa, no solo repetirla.

**Lo que se halló.** Una página pública escribe en `#anuncio` lo que dice el lector de pantalla. Cuando `/api/tablero/me` contesta que no hay sesión, `dibujaIngreso` borra ese texto.
Si contesta tarde, quien usa un lector de pantalla puede perder «más vieja de lo normal» o el lugar en riesgo.

**Causa.** El borrado existe para que no quede nada interno al cerrar la sesión, pero también corría sin que hubiera nada dibujado.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se demoró esa respuesta 1,2 s: el anuncio aparece a los 474 ms y queda vacío a los 1.627 ms | `test_lo_anunciado_sigue_ahi_cuando_la_sesion_contesta_despues` |
| R1 | Meta: lo anunciado sigue igual después de que la sesión contesta, y al cerrar la sesión se sigue borrando | `test_lo_anunciado_sigue_ahi_cuando_la_sesion_contesta_despues`, `test_tablero_efectos.py` |
| R2 | [WCAG 2.2, 4.1.3](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): un mensaje de estado tiene que llegarle al lector de pantalla | Sin prueba: es una fuente |
| R3 | Otra ruta: que la prueba espere el texto. Se descartó, porque taparía la falla. Otra: una zona de anuncios por página. Es más cambio del que hace falta | Sin prueba: es una comparación |
| R4 | Equipo rojo: que quede algo interno al salir. Con una vista dibujada se borra igual que antes | `test_tablero_efectos.py`, `test_tablero_acceso.py` |
| R5 | `dibujaIngreso` borra los avisos de cambios solo si había una vista | `test_lo_anunciado_sigue_ahi_cuando_la_sesion_contesta_despues` |
| R6 | Sin el arreglo, la prueba nueva falla las dos veces; con él, pasa | `test_lo_anunciado_sigue_ahi_cuando_la_sesion_contesta_despues` |
| R7 | La prueba retiene la respuesta hasta que la página habló: no depende de la velocidad de la máquina | `test_lo_anunciado_sigue_ahi_cuando_la_sesion_contesta_despues` |
| R8 | Informe en la PR. No se probó con un lector de pantalla de verdad | Sin prueba: es un informe |

## Lo que se cede

Nada nuevo.
