# Unir los modelos en un sistema: catorce pruebas

La regla de cada una se escribió antes de mirar. Todo se elige con semanas hasta diciembre de 2023; nadie vuelve a abrir 2024 a 2026 sin Validación. Resultados hasta el miércoles 6 de enero al mediodía, hora de Lima.

| N.º | Pregunta | Dueño | La ataca | Pasa si | Qué salió (2 de enero, 01:20) |
|---|---|---|---|---|---|
| S1 | ¿Los errores de toneladas, mayorista y puesto van juntos? | Modelos | Métodos | Un par llega a 0,3 con su rango | **Pasa por un par:** mayorista y puesto, 0,71. Las toneladas, −0,26 y −0,14 |
| S2 | Caminos juntos, ordenados como en semanas pasadas | Modelos | Validación | Menos pérdida en el margen del puesto sobre el mayorista, y el rango de 80 % acierta 75 a 85 | **No pasa, sin sello.** El 7,0 % de ganancia (de −1,7 a 13,4) salía de un rival que partía de la razón de una semana antes. Contra la última que se sabía ese lunes, pierde 3,0 % más (de 10,6 más a 3,2 menos) |
| S3 | El puesto, desde los caminos del mayorista | Modelos, Efectos | Métodos | 2 % menos pérdida que el modelo que ya se usa, sin perder con los otros dos | **No pasa:** los caminos pierden 4,2 % más que el modelo que ya se usa (1,3 a 7,4). Enseña algo: sin corregir el ancho, pasar el valor del medio acierta 64 de 100, y los caminos, 76 |
| S4 | Precio menos lo pronosticado antes, en cada cierre con fecha | Efectos | Métodos | Le gana a 95 de 100 fechas falsas | **No pasa:** 2,6 % (−1,1 a 6,7); le gana a 91,5 |
| S5 | Vía cerrada y precio: directo, o multiplicando eslabones | Efectos | Validación | La diferencia incluye el cero y es angosta | **No se puede saber** (−3,7 a 4,0). El producto no se publica |
| S6 | Una tabla de todas las cajas: error, y aciertos en calma, subiendo y bajando | Validación | Métodos | Están todas | **Hecha:** nueve de los diez pronósticos mantienen su rango en calma, subiendo y bajando. El del puesto no, cuando ese alimento ya venía subiendo: acierta 71 de 100 (63 a 79) |
| S7 | Una regla para retirar un modelo que se pueda mirar cada lunes | Métodos | Validación | 5 falsas alarmas de 100 o menos | **Firmada:** se retira si la suma pasa de 423, fijado una sola vez. Las toneladas van por 66 |
| S8 | Diez fallas puestas en copias de las entradas | Datos | Lectores | Diez de diez detienen lo que depende de ellas | **No pasa.** De las primeras seis, dos se detienen y cuatro entran sin verse: toneladas en kilos, limón por cajón, un precio que se repite cuatro días y un día contado dos veces. Las cuatro empiezan un día nuevo, y la revisión compara días que ya se tenían. Datos hace el arreglo de cada una |
| S9 | La mediana simple de los modelos terminados | Aprendizaje profundo | Modelos | 2 % menos pérdida que el elegido | **Toneladas no pasa** (0,8 % peor). En el mayorista le gana a la regla simple (5,8 %) y no al mejor modelo solo: no se sella |
| S10 | Mar y lluvia contra la regla de la estación, a seis meses | Macro | Cultivos | 5 % menos error en 3 de 5 alimentos | En curso, con precios en chacra |
| S11 | Del calor de noche a lo que paga una familia, en caminos | Cultivos, Hogares | Validación | Está la tabla de qué eslabón ensancha más | Borrador: el de la cosecha a lo que mandan los valles. La cadena **no explica** el precio de la papa: a fines de 2022 llegó 2 % menos y costó 89 % más |
| S12 | «Actúe cuando la posibilidad pase costo ÷ pérdida» | Lectores | Diseño | Deciden mejor que con el rango solo | La posibilidad ayuda (12 de 12, y 8 de 12 con el rango cuando está cargado a un lado). La regla no agrega nada. Lectores simulados |
| S13 | Lo que puede durar El Niño, en caminos mes por mes | Expertos | Métodos | Devuelve lo del ENFEN, y el enlace entre meses sale de lo que ya pasó | **Pasa:** mil caminos de enero a diciembre de 2027 que devuelven los porcentajes del ENFEN a 0,1 puntos. El último mes cálido cae en julio o agosto en 28 de cada 100, antes en 34 y después en 38 |
| S14 | Pronosticar toneladas y precio a la vez | Aprendizaje profundo | Modelos | 2 % menos pérdida que cada uno solo | **No pasa:** 1,5 % menos en el mayorista (−1,0 a 4,4) y 1,8 % más en toneladas |

**Lo que se aprendió hasta ahora.** Cada modelo, solo, ya sabe casi todo lo que la unión le podría dar: juntarlos no mejora el pronóstico de ninguno. Lo que sí deja la unión es saber qué pasa junto (mayorista y puesto fallan hacia el mismo lado) y pasar el rango entero cuando hay pocos casos, como en cosechas y hogares.

**Lo que se arregla por esto:** el rango del puesto cuando un alimento viene subiendo. Mientras se ensancha, la pantalla dirá «7 de cada 10» en ese caso y no «8 de cada 10» (entrega del domingo 3).

**Por qué se prueba esto.** Pasar solo el valor del medio de un modelo a otro deja un rango de 80 % que acierta entre 37 y 46 de cada 100; con cien caminos, entre 65 y 74 ([preprint de noviembre de 2026](https://arxiv.org/abs/2611.39397); energía y tiendas, no comida).

**Descartado:** mapas de causas que aprende un programa (en ríos, donde se sabe la verdad, varios sacan entre 0,50 y 0,65, y 0,50 es lanzar una moneda; un modelo lineal simple, 0,82, y una regla de sentido común, 0,79: [CausalRivers, 2025](https://arxiv.org/pdf/2503.17452)), redes que aprenden el mapa, una sola red para todo, y entrenar para la decisión en vez del error.

**En espera:** aprendizaje automático doble, pesos aprendidos para juntar modelos, condicionar los caminos (necesita S2) y un modelo de varios mercados, solo para escenarios.
