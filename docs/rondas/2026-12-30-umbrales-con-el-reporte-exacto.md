# 2026-12-30 · Cada enlace de umbrales abre el reporte exacto

**Pedido.** El enlace debe ir al reporte mismo (archivo, página o visor), no a un catálogo ni a un buscador de documentos.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se parte de la versión con una fuente por ficha. Muchos enlaces iban a colecciones de gob.pe, listas de notas o portadas | `cada enlace abre el archivo, la nota o el visor del dato, no la lista donde buscarlo`: con los enlaces de antes falla |
| R1 | Meta: ningún enlace a una lista, una colección, un conjunto de datos o una portada | la misma prueba |
| R2 | Se buscó el archivo de donde sale cada cifra: boletines del MIDAGRI, Excel del MTC, informe del INEI, resoluciones del MINEM, PDF del día del Chira y el Piura, mapa de cada aviso del SENAMHI, pasada del satélite sobre Piura | Se abrieron los 166 enlaces |
| R3 | Rutas para una cifra que suma muchos reportes (COEN, ayuda alimentaria): enlazar uno, o todos. Se eligió todos: dos a la vista y el resto en una lista que se abre (T780: la ficha crece solo si el experto la abre) | `desde la tercera fuente van en una lista que se abre, y ninguna se pierde` |
| R4 | Equipo rojo: el enlace al reporte de un día se queda viejo cuando sale otro. Se acepta, porque la cifra de la ficha es la de ese día; la fecha va escrita. Al releer la página hay que rehacer `fuentes.json` | Sin prueba: es la decisión |
| R5 | `fuentes.json`, `fuentes.js` y `fuentes.css`; la página se rehízo con `pon-fuentes.mjs` | las siete pruebas, dentro de `test_la_pagina_de_umbrales_se_compara_con_la_cifra_del_tablero` |
| R6 | En un navegador, con las 134 fichas: ninguna cifra ni corte cambió, un corte guardado se sigue viendo, sin desborde en 1366 ni 390 px | Sin prueba guardada: se revisó a mano |
| R7 | En los 30 reportes del Congreso se comprobó que el PDF nombra los distritos que dice el enlace | Sin prueba guardada: se revisó a mano |
| R8 | Este registro | Sin prueba: es documentación |

**Queda.** Los PDF del INDECI y la página del aviso de 24 horas del SENAMHI no se pudieron abrir desde fuera del Perú; sus direcciones son las que leyó el colector.
Los cortes de agua y de luz, las camas, la demanda eléctrica y las salas del CDC no tienen un archivo por día: el enlace va al visor de la institución. Las reglas nuestras enlazan a la línea
donde están escritas. La lista de reportes del COEN sale de nuestra lectura, que en siete fichas no da la misma cifra que la página.
