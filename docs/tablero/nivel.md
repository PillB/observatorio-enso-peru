# ¿Está el tablero al nivel de los mejores?

Escrito el 29 de diciembre de 2026. Compara el tablero con lo que piden artículos publicados y guías oficiales, no con la opinión de
ninguna persona. **Respuesta corta: en medir y contar lo que acierta, casi. En la técnica del pronóstico, no; y tampoco en probarlo con personas y con especialistas.**

«Sí» quiere decir que hay una prueba en el repositorio o un número medido. Lo que no se pudo comprobar dice «sin medir».

## Técnica

| Lo que se pide | De dónde sale | Dónde estamos | |
|---|---|---|---|
| Pronosticar la lluvia de las próximas horas con una red entrenada con satélite, radar y modelos de todo el mundo, hasta 12 horas | [Global MetNet](https://arxiv.org/abs/2510.13050) | Árboles, con satélite y dos modelos del tiempo, hasta 6 horas. No tenemos sus años de datos ni sus máquinas | No |
| Compararse con la referencia abierta y con una red neuronal, en días que nadie vio | [pySTEPS](https://doi.org/10.5194/gmd-12-4185-2019), [Global MetNet](https://arxiv.org/abs/2510.13050) | Hecho, con la regla escrita antes. pySTEPS pierde; una red mezclada con nuestros árboles gana 2,9 puntos, y se compara en esta temporada antes de usarla: [resultado](../tormentas.md#lo-que-salió). Los días del examen ya se habían mirado al comparar | En parte |
| Usar el radar donde lo hay | [Cómo se va a decidir](../tormentas.md#radar-cómo-se-va-a-decidir) | Hay una propuesta en la PR 348. Todavía no está en la página | En parte |
| Que el modelo de dengue gane a lo que cualquiera haría con un mapa | [Bracher y otros](https://doi.org/10.1371/journal.pcbi.1008618) | Su error es 23 % menor que repetir las últimas semanas. Para «más casos» la ventaja sobre un mapa es chica, y para «puede empezar» sale de dos años. Ver [dengue](dengue.md#cuánto-acierta) | Sí |

## Comprobación

| Lo que se pide | De dónde sale | Dónde estamos | |
|---|---|---|---|
| Probar con días que el modelo no vio, y con lo que vino después | [JWGFVR](https://jwgfvr.github.io/forecastverification) | Tres pruebas en tormentas y año por año en dengue. Al repetir el examen de tormentas desde los datos crudos salió 55 % donde se publicó 54 % | Sí |
| Dar el rango de cada número | JWGFVR | En los dos, sorteando grupos de días o de fechas | Sí |
| Que un 60 % ocurra 60 de cada 100 veces | JWGFVR; [Dimitriadis y otros](https://pmc.ncbi.nlm.nih.gov/articles/PMC7923594/) | Tormentas: por poco según el satélite. En el examen, donde la mezcla decía 44 % ocurrió 54. No según los pluviómetros de Colombia: decía 43 % y se midió 12 %, porque miden un punto y no 10 km a la redonda. Dengue se pasa, y por eso publica lo que ocurrió | En parte |
| Comprobar con una medida independiente | JWGFVR | Tormentas: con 546 pluviómetros del SENAMHI, 93 % de los días con 20 mm o más tenían una marca hecha 3 horas antes, y también 22 % de los días secos. Son dos semanas de una temporada | En parte |
| Medir también el acierto por zona vecina (FSS) y cuánto vale para quien decide | JWGFVR | No se calcula. Se dice cuántas lluvias se anuncian y cuántas marcas sobran | No |
| Seguir comprobando en vivo | [Lista de la OMM y la UNDRR](https://www.preventionweb.net/publications/view/57604) | Tormentas, cada día. Dengue, desde el 6 de febrero de 2027 | En parte |

## Lo que se ve

| Lo que se pide | De dónde sale | Dónde estamos | |
|---|---|---|---|
| Dibujar lo dicho contra lo ocurrido | JWGFVR | En tormentas, desde esta PR. En dengue, una tabla | En parte |
| Que la página no salte al cargar (0,1 o menos) | [web.dev](https://web.dev/articles/cls) | Tormentas daba 0,87 en computadora y 0,69 en celular. Corregido en esta PR; las demás pestañas públicas daban 0 | Sí |
| Que la use quien no ve bien o no usa ratón | [WCAG 2.2](https://www.w3.org/TR/WCAG22/) | Ninguna falla automática en la portada, tormentas y dengue. Nadie con lector de pantalla lo probó | En parte |
| Que lo principal aparezca en 2,5 segundos | [web.dev](https://web.dev/articles/lcp) | Sin medir en los celulares de la gente. Desde nuestro servidor tardó 3,1 a 4,2 | Sin medir |
| Probarlo con quienes lo van a usar | [OMM y UNDRR](https://www.preventionweb.net/publications/view/57604) | Hubo comentarios sueltos; ninguna prueba registrada | No |

## Informe y uso

| Lo que se pide | De dónde sale | Dónde estamos | |
|---|---|---|---|
| Decir para qué sirve, a quién le falla y dónde | [Model Cards](https://arxiv.org/abs/1810.03993) | En [tormentas](../tormentas.md) y [dengue](dengue.md), por zona o por año, con lo que se probó y no sirvió | Sí |
| Funcionar todo el día, con respaldo | OMM y UNDRR | Cálculo en la nube y dos respaldos | Sí |
| Avisar por varios canales y comprobar que llega | OMM y UNDRR | Tormentas avisa solo con la página abierta | No |
| Que lo revise un especialista y lo permita la autoridad | OMM y UNDRR; Ley 24031 | Ningún meteorólogo ni epidemiólogo lo revisó, según lo que consta aquí. Falta la consulta al SENAMHI (T38) | No |

## Qué sigue, por lo que más ayuda

1. **Un meteorólogo y la consulta al SENAMHI.** Ninguna técnica lo reemplaza.
2. **Cinco personas de las que deciden, usando la página** con una tarea concreta, y anotar en qué se traban.
3. **Avisar con la página cerrada.**
4. **Un año de pluviómetros del SENAMHI por hora**, si los comparte, para corregir los porcentajes por lo que se mide en tierra.
5. **El radar**, cuando pase su propia prueba (PR 348).
