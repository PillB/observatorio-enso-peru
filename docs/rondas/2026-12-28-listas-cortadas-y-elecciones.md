# 2026-12-28 · Listas cortadas sin decirlo y elecciones que no quedaban guardadas

Una revisión del Tablero halló catorce errores con dos causas: una lista se corta y nadie escribe cuántos faltan, o una
elección se muestra como guardada sin comprobarlo. Aquí van los ocho de las páginas públicas y los que se hallaron al buscar
las mismas causas en los mismos archivos. El de la consola de carga se arregló en la rama que la cambia (PR 273).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Es la causa de «Los avisos del SENAMHI que el sitio no mostraba» y de «Mi zona escondía un aviso rojo» (25 de diciembre): se corrigió la lista que alguien miró y quedaron las demás. Lo mismo hacen PR 260 (tormentas) y PR 273 (consola); se acordó con esas ramas quién toca qué | Las de abajo |
| R1 | Meta: ninguna lista cortada de estas páginas se lee como completa, y nada se da por guardado sin comprobarlo. Puertas G1, G1b, G2, G3a, G4 y G6. Roles: ARC, QRE, SEC, PRL, ADV, UXA, DOM y DSV, en sesiones que no escribieron el cambio | Una por error, que falla con el código anterior |
| R2 | Se reprodujo cada error con los datos del repositorio. En Piura faltaban 12 de 20 peligros, entre ellos los huaicos; Áncash salía con 4 de sus 20 provincias en aviso; con el almacenamiento bloqueado, la casilla «No participar» se marcaba y se seguía midiendo | Las mismas |
| R3 | Rutas: mostrar todo (la ficha de Piura en la Memoria pasa de 11 a 15 pantallas de un teléfono de 390 × 844); escribir «y N más» en cada lugar (así nació el error: cada quien lo olvida una vez); una sola función que corta y cuenta. **Elegida** la tercera: `corta` y `joinEs` (`lib/lista.js`) y `join_es` (`boletin.py`). Para medir a quien no puede guardar su «no»: medir hasta que lo diga en cada visita (tendría que repetirlo siempre); contar solo la página vista, fuera de los experimentos (sigue siendo medir a quien ya dijo que no); no medirlo. **Elegida** la última, T200 | `test_cortes.py` |
| R4 | Abajo | Abajo |
| R5 | `lib/lista.js`, `lib/dom.js` (`storage` dice si guardó), `ab.js`, `sitio.js`, `zona.js`, `alertmap.js`, `historico.js`, `historico-detalle.js`, `boletin.js`, `boletin.py`, `boletin_img.py`, `app.js` y las tormentas | Las mismas |
| R6 | Las pruebas nuevas fallan con el código anterior y con una mutación cada una (tabla del PR) | Las mismas |
| R7, prueba que cuida la causa | Una lista nueva cortada a mano hace fallar `test_cortes.py`. La primera versión disculpaba todo corte de 2, 4, 7 o 10 por ser largos de un código o una fecha: volver a `joinEs(s.places.slice(0, 4))` pasaba. Ahora se disculpa por el nombre de lo que se corta | `test_cada_corte_dice_cuantos_faltan_o_por_que_no_es_una_lista` |
| R7, revisión | Cinco sesiones revisaron el cambio y una lo vetó. **Tres fallas graves, todas del cambio:** `test_cortes.py` corría también en la publicación, y un corte sin anotar en `main` habría detenido los avisos (ahora solo corre en los PR, T193); al juntar los avisos del nivel más alto en una frase, una alarma de tsunami para todo el litoral se leía «Rojo de DHN y SENAMHI en Cusco»; y al quitar un lugar de Tormentas el foco caía en el porcentaje, y la flecha para bajar cambiaba el umbral de los avisos. También del cambio, y menor: «Borrar todos» decía que borró sin poder. Ya estaban y salieron ahí: la fila de Tumbes nombraba provincias de Piura; un lugar que agregaba otra pestaña se perdía si esta tenía algo sin guardar; lo hecho mientras valía el «no» se mandaba al desmarcarlo | `alertmap.test.mjs`, `test_tormentas_pagina.py`, `test_boletin.py`, `ab-session.test.mjs`, `test_uso.py` |
| R7, segunda revisión | Tres sesiones miraron solo los arreglos y levantaron el veto. Hallaron que el arreglo del foco traía otra: con «Borrar todos», pulsar Enter dos veces caía en «Deshacer» y los lugares volvían, justo en el equipo compartido para el que existe el botón. Ahora el foco se mueve solo si se perdió. Y que `test_cortes.py` no veía un tope calculado (`n \|\| 5`) ni `[0:4]` | `test_pulsar_dos_veces_borrar_todos_no_los_trae_de_vuelta`, `test_cortes.py` |
| R7, pruebas que no corrían | Cuatro archivos de `python/tests/js/` no los lanzaba nadie, uno de este mismo cambio: pasaban en el equipo de quien los escribió y en CI no existían. Los que no tienen quién los lance corren ahora en `test_js_sueltas.py`, sin anotarlos | `test_js_sueltas.py` |
| R8 | De los 31 errores que halló la búsqueda se arreglan 18, y de la revisión uno más del servidor (los lugares de una noticia, `news.py`). Quedan 13 y dos que agregó la revisión (`sourcefeed.py` corta en tres los peligros y los lugares de un titular), en la lista del PR | Sin prueba: es un informe |

## Decision red team

Medir o no a quien no puede guardar su «no»:

1. Se pierden visitas de navegadores con el almacenamiento bloqueado. Trade-off T200.
2. Un navegador puede leer y no escribir (sin espacio), o aceptar y no guardar. Fixed: se comprueba leyendo de vuelta, aquí y en los lugares de Tormentas; tres casos en `ab-session.test.mjs`.
3. El «no» que no cupo se olvidaría al cambiar de página. Fixed: vale en esa visita y se vuelve a intentar cada vez.
4. Si no se puede borrar un «no» viejo, desmarcar la casilla mentiría. Fixed: la casilla vuelve a mostrar lo que quedó guardado.
5. Quien desmarca la casilla mandaría de golpe lo que hizo mientras valía el «no». Fixed: se vuelve a medir desde la carga siguiente, y la página lo dice.
6. Una ventana privada guarda y olvida al cerrar: ahí el «no» dura una visita. Gap: desde la página no se distingue de una primera visita. Trade-off T200.
7. Sin memoria, el sorteo cambiaría la página en cada carga. Fixed: ahí se ve siempre la primera versión.

Cortar y contar en una sola función:

1. «Y 1 más» ocupa lo mismo que nombrar al que falta. Fixed: si sobra uno, se muestra; en la imagen del Boletín, si cabe.
2. Contar no basta si no se puede llegar a los demás. Fixed: se abren ahí mismo o el texto dice dónde están. Trade-off T191.
3. En papel, un botón no sirve. Fixed: la hoja nombra a los departamentos que no entraron; y sigue en una hoja A4.
4. Un lector de pantalla no sabría que hay más. Fixed: son `details` y botones con `aria-expanded`, con el número en el texto.
5. Alguien puede cortar de otra forma (un bucle, el CSS o el servidor). Gap: `test_cortes.py` solo ve `.slice(0, N)` y `[:N]`. Trade-off T193.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T200 | 2026-12-28 | En un navegador que no deja guardar no se mide nada, y se ve siempre la primera versión | Esas visitas no salen en la analítica ni en los experimentos; no se sabe cuántas son. Una ventana privada sí guarda mientras está abierta: se mide, y el «no» se olvida al cerrarla | Quien diga que no quiere ser medido tendría que repetirlo en cada visita. Además, sin memoria cada visita contaría como la primera de otra persona | Si las sesiones medidas caen de golpe sin que baje el uso en Cloudflare |
| T191 | 2026-12-28 | Las listas largas siguen cortadas, con la cuenta de lo que falta y cómo verlo, en vez de salir enteras | Ver el resto cuesta un toque; en el correo y la imagen del Boletín, abrir el sitio | Entera, la ficha de Piura en la Memoria pasa de 11 a 15 pantallas de un teléfono, y Gmail corta los correos de más de 102 KB | Con la primera prueba de lectura con personas |
| T192 | 2026-12-28 | En la hoja impresa del Boletín, «ninguno» sale junto al título del periodo y la frase larga no | Quien solo tiene el papel no lee por qué no hay avisos en ese periodo | Con la frase entera la ficha pasa a dos hojas | Si alguien pide el detalle en papel |
| T193 | 2026-12-28 | Un `.slice(0, N)` o `[:N]` nuevo en las páginas públicas o en el Boletín hace fallar el PR hasta que se anota en `test_cortes.py` | Quien lo escribe agrega una línea, también cuando no es una lista; y un PR ya abierto puede fallar al unir `main`. No ve los cortes hechos con un bucle, con CSS o en otros archivos del servidor. No corre en la publicación: uno que llegue a `main` sin PR se nota en el PR siguiente, como en T13 | El mismo error salió en más de treinta lugares, y corregir solo el que se ve ya falló dos veces | Si frena más de un PR por semana sin hallar un corte callado |
