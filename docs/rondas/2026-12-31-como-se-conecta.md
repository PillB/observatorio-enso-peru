# «Cómo se conecta», ronda 1: el documento que une modelos y pantalla

Primera entrega de un proyecto de varios días: mostrar cómo se empujan lluvia, vías, combustible, cosechas, lo que llega a Lima y precios, y
qué es probable en las próximas semanas. Aquí solo está el contrato. La pantalla y los modelos llegan en las rondas que siguen.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas pasadas que toca: una frase escrita a mano que decía más que su número (25 de diciembre), y la prueba y la página con dos copias de una regla | `cadenas-documento.test.mjs` |
| R1 | Hecho quiere decir: un documento que afirme de más no se dibuja, y dice qué regla rompió | `cadenas-documento.test.mjs` |
| R2 | [Mullainathan y Spiess, 2017](https://www.aeaweb.org/articles?id=10.1257/jep.31.2.87): pronosticar bien y medir un efecto son problemas distintos. El tablero del SIEA (MIDAGRI) da precios e ingresos a Lima desde 2019, comprobado en semanas de 2019, 2023 y 2026 | Sin prueba: la comprobación del SIEA fue un pedido a su servidor; su lector llega con los datos |
| R3 | Dos rutas: un JSON Schema con reglas en Python, como los demás contratos, o una sola revisión en JavaScript, como Alimentos. Gana la segunda: la página no puede correr Python y serían dos copias | `cadenas-documento.test.mjs` |
| R4 | Cinco formas de afirmar de más, en [contrato.md](../tablero/cadenas/contrato.md): tres cerradas y dos quedan como huecos con nombre | `cadenas-documento.test.mjs` |
| R5 | `documento.js`, sin HTML y sin dependencias | `cadenas-documento.test.mjs` |
| R6 | 19 mutaciones a mano, las 19 cazadas, con la copia intacta en verde antes. La primera versión no reconocía «subió» como verbo de causa, por la tilde, y dejaba aportar hacia un nodo que nadie había probado | `cadenas-documento.test.mjs` |
| R7 | Si llega otro esquema, una lista menos o una fecha imposible, la página lo dice y no dibuja | `cadenas-documento.test.mjs` |
| R8 | Falta todo lo que se ve. No revisado todavía por los roles de `docs/process/REVIEW_ROLES.md` | Sin prueba: es el informe de la ronda |
