# 2026-12-30 · Cada ficha de umbrales dice de qué institución es y enlaza a su fuente

**Pedido.** Arriba, a la derecha del nombre de cada indicador, el logo o el escudo de la institución y el enlace a su reporte, revisado y al día.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se parte de la página de `8a72b5bc4`, que ya abre con la cifra del Tablero. Solo se agrega la fuente | `node valida.mjs`: 69 de 76 iguales, las mismas que antes del cambio |
| R1 | Meta: 134 de 134 fichas con institución y enlace a la derecha del nombre | `cada ficha queda con su institución y su enlace al lado del nombre, y sin ellos no se escribe la página` |
| R2 | Se abrieron los 43 enlaces de la página el 30 de diciembre. Dos no mostraban el dato: los ríos iban a la portada del SENAMHI y los cultivos, a la dirección de un servicio que responde con un error | `las fuentes apuntan a una institución que existe y a una página, no a la dirección de un servicio de datos` |
| R3 | Rutas: cambiar la página a mano, o un paso que se le aplica a cualquier versión. Se eligió el paso, porque la página se vuelve a armar en otro lado (T781: hay que correrlo tras cada versión nueva) | Sin prueba: es la decisión |
| R4 | Equipo rojo: una ficha nueva sin fuente, una página que cambió de forma, aplicarlo dos veces. En los tres casos avisa y no escribe | la prueba de R1 |
| R5 | `fuentes.json` tiene las instituciones, los enlaces y hasta cuándo llega cada dato; `pon-fuentes.mjs` lo pone | las dos pruebas de arriba, dentro de `test_la_pagina_de_umbrales_se_compara_con_la_cifra_del_tablero` |
| R6 | En un navegador: ninguna cifra ni corte cambió, un corte guardado con la versión anterior se sigue viendo, y no se desborda en 1366 ni en 390 px | Sin prueba guardada: se revisó a mano, con las 134 fichas |
| R7 | Las reglas nuestras dicen «Regla del equipo»: no son de la institución que da el dato | la prueba de R2 |
| R8 | Este registro | Sin prueba: es documentación |

**Queda.** Cuatro direcciones no se pudieron abrir desde fuera del Perú: dos páginas del SENAMHI, los reportes del COEN y la de los ríos de Piura, cuyo servidor manda un
certificado incompleto. La ficha lo dice. Donde no se pudo bajar un logo propio va el escudo de gob.pe. «Último dato» está fijo al 30 de diciembre.
