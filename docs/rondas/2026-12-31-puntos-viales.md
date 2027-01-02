# 2026-12-31 · Los puntos de los mapas viales de Provías y del MTC

**Pedido.** Dos fuentes de vías cerradas rechazan a GitHub: el visor de Provías Nacional y el del MTC. No quedarse en el rechazo: hallar la causa,
probar otras rutas y dejar la mejor funcionando, con mensajes claros cuando falle.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Lo que ya había: el tablero lee el reporte del MTC en Excel, sus notas y la foto de `data-vias-mtc`. Ninguno usa los puntos de los mapas. El 30 de diciembre los dos visores abrieron en un navegador en el Perú, con nuestro nombre, y se vio qué archivo carga cada uno | Sin prueba: es una lectura |
| R1 | Meta: tener el lugar y el estado de cada punto cada noche, sin mostrar «cero cortes» cuando la lista falla. Papeles: SEC, DOM | `test_una_lista_vacia_o_corta_no_dice_que_no_hay_cortes` |
| R2 | Rutas comparadas, abajo | Sin prueba: es una comparación |
| R3 | Las dos listas entran al registro. Si GitHub no las alcanza, las pide el recolector del Perú, que lee el registro cada noche: ese equipo no se actualiza | `test_si_github_no_las_alcanza_las_pide_el_recolector_del_peru_y_nunca_el_detalle` |
| R4 | `python/enso/vias_puntos.py` lee las dos. Con las respuestas reales del 30 de diciembre: 204 puntos de Provías (14 interrumpidos, 162 restringidos, 20 por confirmar y 8 normales) y 163 del MTC (17, 140 y 6 normales), ninguno ilegible | `test_cada_punto_sale_con_su_estado_y_su_lugar` |
| R5 | Equipo rojo, abajo | Las pruebas que se nombran |
| R6 | `probe-sources.yml` acepta «solo»: medir una fuente nueva obligaba a pedirles otra vez a todas | `test_se_puede_medir_solo_una_fuente_y_un_nombre_mal_escrito_no_pasa_por_medido` |
| R7 | Lo que hacía falta decir: el motivo trae cuántos puntos llegaron y cuántos se esperaban, o cuántos no se pudieron leer | `test_si_cambia_de_forma_se_dice_y_no_se_cuenta_lo_que_quedo` |
| R8 | `docs/arquitectura.md`, `docs/infraestructura.md` y las dos entradas de `registry/candidatas.json` | Sin prueba: es documentación |

## Rutas comparadas

| Ruta | Qué da | Decisión |
|---|---|---|
| La página del visor, desde GitHub | Se corta o se agota el tiempo | No sirve |
| La lista que carga el visor, desde GitHub | Se agotó el tiempo en las dos, el 31 de diciembre a las 19:18 UTC, con nuestro nombre | No sirve |
| La lista, desde el recolector del Perú | Respondió en el Perú sin usuario ni página previa | **Elegida** |
| El detalle de cada evento del MTC | Fecha y vía, junto con nombres y correos de funcionarios | No se pide |
| Las rutas alternas de Provías | Respondió, sin ninguna ruta | No entra: no hay forma de saber si vacío es «ninguna» o «no se sabe» |

## Equipo rojo

1. La lista llega vacía con código 200 y el sitio dice que no hay cortes. Es el peor error posible aquí:
   `test_una_lista_vacia_o_corta_no_dice_que_no_hay_cortes`.
2. Llega una página de mantenimiento, un mensaje de error o un cuerpo ilegible: `test_lo_que_no_es_la_lista_no_se_lee_como_cero`.
3. Cambia el nombre de un campo y se cuenta solo lo que quedó: `test_si_cambia_de_forma_se_dice_y_no_se_cuenta_lo_que_quedo`.
4. Aparece un estado que no conocemos y el punto desaparece sin aviso: `test_un_estado_nuevo_no_desaparece_en_silencio`.
5. Las coordenadas llegan cambiadas de orden, en cero o con coma: `test_un_punto_sin_lugar_en_el_peru_no_se_dibuja`.
6. El mismo punto repetido infla la cuenta o alcanza el mínimo: `test_un_punto_repetido_se_cuenta_una_vez`.

## Trade-offs

- **T1060.** Con menos de 30 puntos no se dice nada. Si un día de verdad hubiera menos, el sitio diría «no se sabe» y no «pocos cortes». El
  30 de diciembre había 204 y 163, y un falso «casi no hay cortes» hace más daño.
- **T1061.** La lista del MTC no trae fecha ni vía, y la de Provías no trae el código de la vía. Sirven para ubicar puntos, no para reemplazar el
  reporte diario del MTC, que sí nombra la vía y sigue siendo el principal.
- **T1062.** Se bajan una vez por noche. Un corte de la mañana llega al día siguiente; quien viaja debe mirar el visor oficial.
- **T1063.** Todavía no se muestran en el tablero: su diseño lo lleva otra persona y se le pregunta antes. Hasta entonces el lector solo corre en
  sus pruebas, y un cambio de formato no abre un aviso.

**Queda.** Leer la primera copia que baje el recolector, acordar dónde se muestran los puntos y que alguien distinto de quien lo escribió lo revise
(SEC, DOM).
