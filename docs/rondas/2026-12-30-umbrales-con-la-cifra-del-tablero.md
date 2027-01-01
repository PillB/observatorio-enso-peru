# 2026-12-30 · La página de umbrales abre con la cifra del Tablero

**Pedido.** El Tablero muestra 125 296 casos de dengue desde noviembre y la página de los expertos, 21 586 de una semana. Tiene que abrir con lo mismo que el
Tablero y dejar elegir otros periodos. La página la cambia quien la arma; aquí está cómo se comprueba, sin depender de cómo quede escrita.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se leyó cómo cuenta el Tablero cada periodo (`periodo.js`, `periodo-temas.js`) y cómo elige su número la página | Sin prueba: es lectura del código |
| R1 | Meta: las 76 fichas que tienen cifra en el Tablero abren con esa misma cifra. Hoy son 31 | `node valida.mjs`, con la página de `aa2551a1e` |
| R2 | Una enfermedad suma también la semana en curso; el agua cuenta cortes nuevos; las camas y los precios van en promedio | `la ficha del dengue lleva el total desde noviembre hasta hoy, y la última semana cerrada aparte` |
| R3 | Otra ruta: repetir la cuenta con los puntos de la página. Se descartó, porque el error sería el mismo en los dos lados. Se usa el código del Tablero (T780: necesita un documento de datos recién leído, o el guardado) | Sin prueba: es la decisión |
| R4 | Equipo rojo: una ficha sin número, un signo cambiado, un separador distinto | `dos cifras son iguales con los decimales de la que muestra menos, sin mirar moneda ni separador` |
| R5 | `visor.mjs` da lo esperado y `valida.mjs` abre cada ficha en un navegador y lee su número grande | `la página que abre con una semana no coincide con el Tablero; con el total, sí` |
| R6 | La misma prueba, dentro de la suite de Python | `test_la_pagina_de_umbrales_se_compara_con_la_cifra_del_tablero` |
| R7 | `cifras-del-tablero.json` guarda lo leído el 30 de diciembre a las 11:59, hora de Lima, para comparar sin volver a leer las fuentes | `node valida.mjs pagina.html cifras-del-tablero.json` |
| R8 | Este registro | Sin prueba: es documentación |

**Queda.** Las otras 58 fichas no tienen un número igual en el Tablero: esta comprobación no dice nada de ellas. Las cifras que cambian cada hora (ríos, cortes en
curso) solo coinciden si la página y el documento se leyeron a la vez. Los totales del COEN salieron con un reporte pendiente de leer.
