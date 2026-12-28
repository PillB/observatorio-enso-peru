# 2026-12-28 · El Tablero contaba los avisos de lluvia que el SENAMHI ya había reemplazado

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El PR 322 enseñó al sitio y al Boletín a quitar los días que el SENAMHI cancela o reemplaza. El Tablero lee los mismos mapas con otro lector (`ext_senamhi.py`), que no miraba el campo `closed`: el mismo error en otro lugar. Ningún PR abierto toca ese lector | `git diff` de los seis PR del Tablero |
| R1 | Meta: el nivel de lluvia del Tablero es el de los avisos que rigen. No cambia nada más del Tablero. Puertas ARC y QRE | La de R5 |
| R2 | Medido en el GeoServer a las 13:50 de Lima: hoy, 28, los avisos 540 (reemplazado) y 541 dan el mismo nivel en todos los distritos. Desde la medianoche, 274 distritos tendrían uno de más; por departamento, Cusco en naranja, y es amarillo, e Ica en amarillo, y no tiene aviso. Una primera cuenta sin el aviso 542 daba también Arequipa: con él está en rojo | Los mapas del 29 de los avisos 540, 541 y 542 |
| R3 | Quitar todo lo cerrado sin mirar más: si el aviso nuevo no se leyó, el Tablero diría «sin aviso» donde lo hay. Leer el nivel de la copia del sitio: ataría el Tablero a una publicación que tarda más. Elegida: la regla del sitio, con su mismo límite (`SHARE`) | T205 |
| R4 | ¿Y si el nuevo es de otra zona, de otro fenómeno o anterior? No reemplaza. ¿Y si no se ve? El viejo sigue contando y se anota (`tablero-reemplazo-sin-ver`). ¿Y si lo cancelaron? No cuenta, haya otro o no. ¿Y si cancelan el que lo reemplazó? El viejo no vuelve: así lo hace el sitio, y la revisión encontró que el Tablero no | Una prueba por cada caso |
| R5 | `_zona`, `_cerrado` y `_rigen` en `ext_senamhi.py` | `test_el_aviso_que_el_senamhi_reemplazo_no_pinta_encima_del_nuevo` y las cinco siguientes |
| R6 | Catorce fallos puestos a propósito en el código nuevo: las pruebas notaron los catorce | — |
| R7 y R8 | El lector nuevo, corrido contra el GeoServer con la hora del 29: cita los avisos 541 y 542, con Cusco en amarillo e Ica sin aviso | Se vuelve a mirar en la primera corrida de `tablero.yml` después de unir |

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T205 | 2026-12-28 | En el Tablero, un aviso de lluvia reemplazado sigue contando mientras no se vea el que lo reemplaza | Ese rato puede haber un nivel más alto que el del SENAMHI, y solo lo dice el resumen de la corrida | Es lo mismo que decidió el sitio (T152): un nivel de más se corrige solo, y un aviso que nadie ve no | Si el SENAMHI publica qué aviso reemplaza a cuál |
