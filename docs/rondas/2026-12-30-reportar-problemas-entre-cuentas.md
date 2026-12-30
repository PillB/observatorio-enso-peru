# 2026-12-30 · Reportar problemas desde la pantalla: cinco fallas, casi todas por cambiar de cuenta

Las reglas están en [docs/qa-reportes.md](../qa-reportes.md#cuando-cambia-la-cuenta). Sigue apagado: esto no enciende nada.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Cinco fallas halladas al leer la etapa 3 (`main`) y la 4 (#509). Se reprodujeron contra el código de #509: cuatro siguen. La quinta, el correo que decía «se reintenta solo» cuando ya no iba a salir ese día, la había corregido #509 | `qa_api.test.mjs` |
| R1 | Que nada de una cuenta llegue a otra persona, que lo borrado no vuelva y que «Guardar» no envíe. Papeles: PRL, SEC, QRE, UXA | `reportes_recorridos.test.mjs` |
| R2 | Ninguna fuente nueva | Sin prueba: es lectura |
| R3 | Dos decisiones con dos alternativas cada una; abajo | Abajo |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | `qa.js`, `qa-recibe.js`, `reportes.js`, `ventana.js` y `envio.js`. La ventana y la consola reales corren en un navegador de mentira contra las Functions reales, y la prueba decide cuándo llega cada respuesta | `reportes_recorridos.test.mjs`, `qa_api.test.mjs` |
| R6 | Cada prueba nueva falla con el código de #509. Once cambios a mano en el código, uno por vez: todos hicieron fallar una prueba | `reportes_recorridos.test.mjs` |
| R7 | T870 a T872 | Abajo |
| R8 | Falta la revisión de pillb1. Las pruebas con navegador de verdad (`test_reportes_consola.py`, `test_reportar.py`) no se corrieron en el equipo donde se escribió esto: las corre la CI | Sin prueba: espera la revisión |

## Decision red team

### D1 — La cuenta de un reporte es la que la página nombra, no la que esté abierta

Alternativas: que la página pregunte otra vez al servidor justo antes de enviar, descartada porque la cuenta puede cambiar entre la
pregunta y el envío; rechazar el envío si hay una sesión que la página no conoce, descartada porque la persona leyó «sin cuenta» y no hizo nada mal.

1. En otra pestaña entró una cuenta después de abrir la ventana. Fixed: sale como del público (`qa_api.test.mjs`).
2. Al revés: la ventana dice la cuenta y la sesión venció. Does not apply: ya se rechazaba (`test_si_la_sesion_vencio_no_sale_como_del_publico`).
3. La ventana dice una cuenta y entró otra. Does not apply: ya se rechazaba con 409 (`qa_api.test.mjs`).
4. Con el público cerrado y una sesión abierta, un envío sin cuenta entraba a nombre de ella. Fixed: se rechaza (`qa_api.test.mjs`).
5. Alguien con cuenta quita el nombre para que no se sepa quién reportó. Trade-off T870.

### D2 — Una respuesta que llega después de cambiar de cuenta no llega a nadie

Alternativas: cancelar los pedidos al salir, descartada porque uno que ya terminó no se cancela; comprobar la cuenta en cada función que
pinta, descartada porque así estaba y faltaba en tres. Se comprueba en un solo lugar, por donde pasa todo lo que se pide.

1. Llega la ficha, con notas internas, y ya entró otra persona. Fixed: `reportes_recorridos.test.mjs`.
2. Vuelve a entrar la misma cuenta. Fixed: cada ingreso cuenta como nuevo.
3. Un «su sesión venció» atrasado saca a quien acaba de entrar. Fixed: los errores tampoco llegan (`reportes_recorridos.test.mjs`).
4. Lo que se guardó queda guardado y nadie lo dice. Trade-off T871.
5. Queda escrito lo que buscó la persona anterior, que puede ser un nombre. Fixed: se borra al salir (`reportes_recorridos.test.mjs`).

## Compensaciones

- **T870.** Quien tiene cuenta puede enviar un reporte como del público. Rigen los topes y las reglas del público, y la persona no ve su reporte en la consola.
- **T871.** Si alguien guarda algo y sale antes de la respuesta, el cambio puede haberse guardado sin que la página lo diga. Lo ve al volver a abrir el reporte.
- **T872.** Una captura que se queda sin enviar porque alguien borró el reporte no se ofrece otra vez. Sigue en el navegador de quien reportó y se puede exportar.
