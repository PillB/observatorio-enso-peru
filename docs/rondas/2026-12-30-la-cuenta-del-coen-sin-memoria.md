# 2026-12-30 · La cuenta del COEN no baja si el robot pierde su memoria

**Pedido.** R17 del relevo: leída desde cero, la cuenta de fallecidos por huaicos daba 89 y no 90, y nada lo decía.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | La memoria del robot vive solo en la caché de GitHub, y `data-peru` guarda los reportes de los últimos días. Reproducido el 30 de diciembre con las ocho versiones de la rama que traen reportes: 90 fallecidos por huaicos y 1951 damnificados por lluvias con memoria; 89 y 1726 sin ella, y ningún aviso | `test_un_reporte_que_ya_salio_de_la_rama_se_pide_de_la_version_que_lo_tuvo` (falla con el código anterior: 89) |
| R1 | Meta: sin memoria, las doce cifras del país vuelven a ser las mismas, y mientras no lo sean, la pantalla lo dice | La misma, y `test_sin_memoria_ni_lista_la_cuenta_dice_que_esta_a_medias_hasta_que_la_lista_llega` |
| R2 | Ninguna versión de `data-peru` se borra: 77 desde el 21 de octubre, casi una por día. git entrega solo la lista y los índices (`--filter=blob:none`) | Sin prueba: es una medida, 6,6 s para las once versiones desde el 24 de diciembre |
| R3 | Otras rutas, abajo | Sin prueba: es la comparación que decide |
| R4 | Equipo rojo, abajo | Las pruebas que nombra |
| R5 | `ext_coen_historia` junta los índices de todas las versiones, una vez al día, en `tablero-lento.yml`. `ext_coen` pide de ahí los que no recuerda | `test_junta_los_de_todas_las_versiones_y_de_cada_uno_la_mas_nueva` |
| R6 | Con la rama real y la memoria vacía: 57, 89 y 90 en tres corridas, y las doce cifras del país iguales a las de hoy | `test_la_lista_de_reportes_del_coen_va_antes_de_guardar_y_no_frena_a_los_boletines` |
| R7 | Un índice de otra forma, una rama que no responde y una lista vacía dejan lo que ya se sabía y fallan con su motivo | `test_un_indice_que_no_se_entiende_no_se_lleva_a_los_demas_y_se_dice`, `test_no_pasa_por_lista_vacia_una_rama_que_no_se_pudo_leer` |
| R8 | `docs/tablero/externo.md`, operaciones, infraestructura y el diagrama del Tablero | Sin prueba: es documentación |

**Errores parecidos.** La página del reporte 17906 empieza con «eporte-complementario» y no se contaba: se corrigió (`test_un_reporte_cuya_pagina_esta_mal_escrita_tambien_cuenta`).
Ese reporte no trae cifras, así que ningún total cambia. Otras dos cuentas de la temporada viven en la misma memoria: los avisos de lluvia por día (`ext_avisos_dias`) ya vuelven a leer los números que faltan antes de sumar, y
las series diarias (`ext_serie`) dejan el día en blanco, no en cero, después de su archivo de referencia. No se tocaron.

## Decision red team

**Alternativas.** (a) Guardar en el repositorio lo ya leído, como lo de noviembre: hay que renovarlo a mano, y lo nuevo se perdería igual. (b) Que el recolector del Perú no quite los
reportes: la rama crecería cada día en PDF de hasta 3 MB, y depende de que se actualice un equipo que no controlamos. (c) Pedir la lista de versiones a la API de GitHub cada hora: sin
clave son 60 pedidos por hora y por dirección, y las máquinas de Actions comparten la suya. (d) Hacerlo en la corrida de cada hora: no cabe en sus diez minutos.

1. **La lista también se pierde.** `Trade-off T820`: está en dos cachés, y si se pierden las dos, la cuenta dice que está a medias hasta la corrida diaria.
2. **La primera corrida sin lista se da por completa.** `Fixed:` la marca queda hasta que la lista llegue (`test_sin_memoria_ni_lista_la_cuenta_dice_que_esta_a_medias_hasta_que_la_lista_llega`).
3. **Al estrenar el cambio avisa de una pérdida que no hubo.** `Fixed:` con memoria no hace falta la lista (`test_con_la_memoria_completa_no_hace_falta_la_lista`).
4. **Los PDF viejos se bajan en cada corrida.** `Fixed:` lo leído se recuerda mientras esté en la lista (`test_uno_viejo_que_ya_no_vale_no_se_vuelve_a_bajar_en_cada_corrida`). `Trade-off T821`.
5. **Los daños del lugar salen dos veces, del reporte viejo y del nuevo.** `Does not apply:` se juntan por emergencia, como los de la rama de hoy; las doce cifras coinciden.

## Compensaciones

- **T820.** Si se pierden a la vez la memoria y la lista, la cuenta queda corta hasta un día. Lo dice en cada cifra y no se compara con ayer. Se adelanta con una corrida a mano de `tablero-lento.yml`.
- **T821.** La memoria guarda todos los reportes de la temporada y no solo el que vale de cada emergencia. A 25 por día son unos 3000 en abril, cerca de 1,5 MB en la caché.
- **T822.** Una corrección del lector vuelve a leer los reportes que siguen en la rama, como antes, y no los que ya salieron.
