# 2026-12-30 · Desvíos, rutas alternas y contingencia en el mapa

Pedido del propietario: una capa con selector en el mapa de «Cómo amaneció» con los desvíos, las rutas alternas y los planes de contingencia por vías cerradas, para Lima y los demás departamentos. Detalle y fuentes: [desvíos](../tablero/desvios.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El mapa ya encendía los ríos con un botón: se siguió esa forma. El reporte del MTC ya traía una «Ruta alterna» en algunas vías y nadie la veía junta | `test_el_boton_enciende_y_apaga_la_capa_sin_cambiar_el_color_del_mapa` |
| R1 | Decir por dónde ir sin que parezca un aviso ni una vía abierta. Papeles: DOM, UX, QRE, SEC | `test_el_boton_enciende_y_apaga_la_capa_sin_cambiar_el_color_del_mapa` |
| R2 | Se abrieron las notas de la ATU, el MTC, Sutran y la prensa de los 25 lugares | Sin prueba: es una lectura |
| R3 | Rutas, abajo | `tablero-desvios.test.mjs` |
| R4 | Objeciones, abajo | Las que se nombran |
| R5 | `desvios.js` decide, `desvios-vista.js` dibuja, `desvios.json` es la lista | `tablero-desvios.test.mjs` |
| R6 | 25 cambios hechos a propósito en el código y la lista; las pruebas detienen los 25. Dos pasaban al principio y se ajustó su prueba | `tablero-desvios.test.mjs` |
| R7 | Una lista que no llega, o llega sin una parte, no detiene el Tablero; una indicación vieja lo dice sola | `tablero-desvios.test.mjs` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Copiar las líneas del mapa de Sutran | Su servicio contesta «Acceso no autorizado». Se enlaza el mapa |
| Dibujar el recorrido a ojo sobre el mapa del país | Una línea que cae en otra calle manda a la gente por donde no es |
| Solo lo que ya trae el reporte diario del MTC | No incluye las calles de Lima ni lo que dice la prensa regional |
| Una pestaña aparte | El pedido es una opción de este mapa, y el cierre se entiende junto a lo demás |
| **Lista revisada a mano más el reporte del día, con marcas y calles escritas** | Elegida |

1. Una ruta que tiene su propio corte se ve abierta. Fixed: estado «Con restricción», la restricción junto al nombre y antes del recorrido (prueba «una advertencia sale antes que el recorrido»).
2. Un plan para la próxima lluvia parece un cierre de hoy. Fixed: dice «Solo si se cierra», el pie dice que no indica un cierre y no usa colores de nivel (`test_el_boton_enciende_y_apaga_la_capa_sin_cambiar_el_color_del_mapa`).
3. La lista envejece y nadie la toca. Fixed: una indicación pasa a «Puede haber cambiado» a los tres días (prueba «una indicación envejece en tres días»). La revisión sigue siendo a mano: Trade-off T961.
4. Un departamento vacío se lee como «no hay desvíos». Fixed: dice cuándo se buscó y qué no se pudo leer (prueba «sin rutas se dice por qué»).
5. Una lista dañada deja el Tablero en blanco. Fixed: cuenta como que no cargó (prueba «una lista a la que le falta una parte»). Solo miraba si faltaba una parte entera; lo demás se corrigió en [la revisión siguiente](2026-12-30-desvios-lista-que-cambia.md).
6. La marca parece el lugar exacto. Fixed: el pie dice que es el centro del distrito o la provincia (`test_el_boton_enciende_y_apaga_la_capa_sin_cambiar_el_color_del_mapa`).
7. Una ruta que cruza seis departamentos se cuenta seis veces. Fixed: sale en cada uno y suma una (prueba «una ruta que cruza departamentos»).
8. Lo que dice un gremio pasa por oficial. Fixed: «(no oficial)» junto a quien lo dice.
9. Una ruta del MTC pasa por otro cierre. Trade-off T962.
10. El recorrido no se dibuja sobre las calles. Gap: el trazado sobre OpenStreetMap se revisa aparte y entra en otro cambio; mientras tanto va escrito, calle por calle.
11. En un teléfono los botones nuevos medían 24 px. Fixed: 44 px (`test_en_un_telefono_todo_se_puede_tocar_y_nada_se_sale`).
12. La ruta de Ilo a Tacna pasa por la vía que la Policía pide evitar. Fixed: lo advierte junto al nombre y dice que es una deducción (prueba «lo publicado no presenta como abierto»).
13. El mapa de la ATU y su nota dan sentidos contrarios en Gambetta con la Panamericana Norte. Fixed: van los dos y se pide confirmar (la misma prueba).
14. Faltaban puntos del plan de la ATU, y uno iba con calles de otro. Fixed: se cotejó con sus mapas, entró Pesquero y se corrigieron Pachacútec y Tingo María (prueba «los 20 puntos que la ATU dibujó»).

## Compensaciones

- **T960.** Los mapas de la ATU muestran 20 de los 21 puntos que anunció. La lista de Lima lo dice y no inventa el otro.
- **T961.** La lista se revisa a mano. Leer cada día las notas de prensa sin una persona arriesga a mandar a alguien por una vía cerrada.
- **T962.** No se cruza cada ruta del MTC con los demás cierres del día: el reporte da pueblos, no la vía. La ventana lo dice.
- **T963.** Dos marcas pueden caer en el mismo punto, porque la fuente no da coordenadas. Se juntan en una con su número, y al tocarla sale su lista.
