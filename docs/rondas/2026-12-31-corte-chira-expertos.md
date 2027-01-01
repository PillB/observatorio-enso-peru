# 2026-12-31 · El corte provisional del Chira en la página de los expertos

**Pedido.** Usar 1800 y 2500 m³/s como cortes del río Chira, con la etiqueta «provisional».

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Causa: la ficha «Río Chira en Sullana» no tenía color y su umbral propuesto decía que nadie lo había aprobado | `el Chira en Sullana lleva el corte provisional de su umbral propuesto, y la represa sigue sin color` |
| R1 | Meta: ámbar desde 1800 y rojo desde 2500, «Provisional» a la vista y los pocos casos dichos; las otras 158 fichas, con su mismo valor, color y corte | `prueba-pagina.mjs` |
| R2 | Fuente: el estudio del equipo con los reportes del proyecto Chira Piura desde 2016. Su enlace solo abría para su dueño: se quitó de la página y del umbral, y la cuenta va escrita | `el Chira en Sullana lleva el corte provisional de su umbral propuesto, y la represa sigue sin color` |
| R3 | Rutas: escribir el corte a mano en la página, o leerlo del umbral propuesto. Lo segundo: un solo lugar para cambiarlo | las mismas |
| R4 | Abajo, «Decision red team» | las mismas |
| R5 | `chira.mjs`, que `pon-alimentos.mjs` aplica cada vez, y los textos de `propuestas.mjs` | `tablero-umbrales.test.mjs` (23): `la página publicada trae las fichas de alimentos tal como salen de sus archivos` |
| R6 | Mutaciones: cruzar los cortes, pintar la represa y volver a poner el enlace; cada una hace fallar la prueba | las mismas |
| R7 | Visto con ojos en la página | `prueba-pagina.mjs` |
| R8 | Este registro y `docs/tablero/umbrales/README.md`. El color en el Tablero va en otro cambio. Sin revisar por DOM, QRE ni UXA | Sin prueba: es documentación |

## Decision red team

1. El corte parece confirmado. Fixed: la ficha dice «Provisional», el estado sigue en «propuesta» y pregunta a los expertos.
2. El corte se compara con otra medida. Fixed: el estudio usó lo más alto en 24 horas, y la ficha muestra eso mismo. No vale igual para el caudal de las 7 a. m., y el sustento lo dice.
3. Se contagia a Poechos sin prueba. Fixed: la represa sigue sin color, y su umbral dice que no se probó.
4. Un experto ya guardó otro corte. Does not apply: lo guardado vive con el nombre de la ficha y manda sobre la propuesta.
5. El río se desborda con menos de 1800. Gap: La Huaca se inundó en 1993, un año cuyo mayor caudal diario fue 1400. Lo debe resolver un ingeniero del río.
6. El enlace no dice lo que se le atribuye: la noticia del 12 de marzo de 2026 da el caudal de otro punto. Fixed: lo halló la revisión automática de la #602. El 1850 cita el informe del operador de ese día, leído, y la noticia queda solo para el daño.

**Después, el 1 de enero.** El Tablero muestra el indicador desde la #605, y la ficha decía que no. Ahora lleva lo que dice el Tablero en cada periodo, con los datos hasta el 30 de diciembre, como las demás fichas:
`el Chira en Sullana dice en cada periodo lo mismo que el Tablero, con el mismo color`.
