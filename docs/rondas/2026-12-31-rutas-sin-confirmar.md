# 2026-12-31 · Treinta rutas alternas más, sin confirmar

Pedido del propietario: buscar los planes y las rutas de los demás departamentos, trazarlos sobre sus calles y revisarlo todo dos y tres veces. Esta parte suma las rutas del mapa de Sutran que faltaban, sin que ninguna parezca confirmada. Guía: [desvíos](../tablero/desvios.md). Sigue a [de Pisco a Huancayo, sin confirmar](2026-12-31-pisco-huancayo-sin-confirmar.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | 37 rutas de 18 grupos del mapa de Sutran, leídas del texto público y trazadas de nuevo sobre OpenStreetMap. Siete usan una vía que el mismo mapa marca cortada, o una sin paso ese día: no van | «lo publicado: las que no se deben dibujar no están en la lista, ni en las líneas, ni en el reparto», en `tablero-desvios-sin-confirmar.test.mjs` |
| R1 | Tres riesgos: que una sin confirmar parezca abierta, que se ofrezca para rodear un cierre teniendo ella otro, y que la misma ruta salga dos veces. Papeles: DOM, UXA, GEO | Las que se nombran abajo |
| R2 | Las 30 líneas se rehicieron aquí con el código del repositorio y se compararon con las recibidas: idénticas o a menos de 70 m, menos una curva cerrada en Sóndor, a 153 m | `test_cada_carretera_publicada_pasa_por_sus_puntos_y_va_en_los_pedazos_que_dice` |
| R3 y R4 | Rutas y objeciones, abajo | Las que se nombran |
| R5 | `red` y `sigue` en `build_trazos_desvios.py`; `interrumpida` en `desvios-lee.js`; `cortada` y `rodea` en `desvios-cortes.js`; `claseVia`, que decide el trazo una sola vez, en `desvios-vista.js` | `test_trazado.py`, `tablero-desvios-cortes.test.mjs` |
| R6 | 30 cambios hechos a propósito, en el código, en la lista y en las líneas. Las pruebas detienen los 30 | `test_una_carretera_en_dos_pedazos_no_rellena_el_hueco_y_un_punto_sin_nombre_no_sale` |
| R7 | Con las 30, la prueba del navegador que abre cada ruta dejaba de encontrar las que siguen a otra de su departamento: ahora vuelve a la lista del país cuando hace falta. La leyenda del mapa se acortó para que entre en una pantalla baja | `test_cada_ruta_y_cada_cierre_publicados_se_abren`, `test_con_la_lista_publicada_nada_se_sale_ni_se_encima` |
| R8 | Cada botón de los 57 planos, con las líneas nuevas | `test_cada_plano_publicado_se_dibuja_y_todos_sus_botones_hacen_algo` |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Copiar las líneas de Sutran | Su servicio contesta que no hay acceso autorizado. Hay que pedírselas |
| Enlazar el mapa y no poner nada | Quien está en Áncash no ve ninguna ruta, y el mapa oficial tampoco dice si están abiertas |
| Ponerlas como «Solo si se cierra» | Se leería como un plan listo. Nadie las confirmó |
| Sumar a las vías cerradas lo que Sutran marca cortado | Una sola fuente, que a la misma hora marcaba cortada una vía ya abierta |
| **Ponerlas «Sin confirmar», con su propio trazo, y no ofrecer la que tenga un corte** | Elegida |

1. Una línea sin confirmar se ve como una en uso. Fixed: va más delgada y cortada, en el mapa y en la ventana, y la leyenda lo dice (pruebas «en el mapa solo va llena la que se usa hoy» y «cada trazo que no es de una ruta en uso tiene su raya»).
2. La lista de vías cerradas ofrecía una ruta que tiene otro cierre. Fixed: se nombra con «No vaya por aquí» (prueba «una ruta con un corte no se propone para rodear otro cierre»). También cambia una ya publicada, por Santa Rosa, en Puno.
3. De la ruta de Contumazá solo se sabe la provincia, y se ofrecía para un cierre en Yonán, que está en otra vía. Fixed: prueba «una sin confirmar de la que solo se sabe la provincia no se propone para un distrito».
4. Un campo nuevo que llega mal escrito deja la ruta como libre. Fixed: si `interrumpida` no es sí o no, o no trae su explicación, la ruta se aparta y se nombra; un estado que no se conoce se dibuja como sin confirmar.
5. Dos rutas de Huancavelica ya estaban leídas en la prensa con otro nombre. Fixed: prueba «ninguna carretera va dos veces con dos nombres», que compara las líneas y no los nombres.
6. La Quebrada Honda de Sutran está en Huancayo y se había tomado por la de Arequipa. Fixed: su ventana lo dice, y no se une a la ruta de Arequipa.
7. Al mapa de calles le falta un tramo y el buscador lo cruza en línea recta. Fixed: la línea va en dos pedazos (`test_una_carretera_en_dos_pedazos_no_rellena_el_hueco_y_un_punto_sin_nombre_no_sale`).
8. Lo que Sutran marca cortado puede ir atrasado, y aquí una ruta deja de ofrecerse por eso. Trade-off T1010.
9. Las calles de estas 30 son de otro día. Trade-off T1011.
10. Nadie de aquí recorrió estas vías ni llamó para confirmarlas. Gap: solo lo puede cerrar quien administra cada carretera; mientras tanto, cada una pide preguntar antes de ir.
11. El sitio que se publica no se puede revisar desde aquí sin una cuenta. Gap: los botones se prueban en un navegador de verdad en GitHub, con la lista publicada.

## Compensaciones

- **T1010.** Una marca de corte de una sola fuente, que puede ir atrasada, basta para no ofrecer una ruta. Equivocarse así hace que alguien pregunte de más; al revés, lo manda a una vía cortada. No se suma a las vías cerradas, para no afirmar un cierre que nadie más dice.
- **T1011.** Las 30 rutas se trazaron con la copia de OpenStreetMap del 16 de diciembre, y las demás son del 30. Cada una dice su fecha en el plano. Una vía cambiada en esas dos semanas puede faltar.
