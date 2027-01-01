# Cuánto pone el diésel en el costo de traer la comida a Lima

**Es una cuenta del costo, no un efecto medido ni un cambio del precio.** Cuánto de ese costo paga quien compra y cuánto quien siembra no se sabe. Código: `python/enso/cadenas/flete.py`. Responde la primera parte de E6 ([efectos.md](efectos.md)).

**En una línea:** con el diésel a S/ 21,10 (30 de diciembre de 2026), 10 % más agrega **entre 0,5 y 2,1 céntimos** por kilo de cebolla y entre 0,2 y 1,1 por kilo de papa. En diciembre la papa subió 190 céntimos en el mayorista mientras el diésel bajaba 11 %.
**El diésel mueve céntimos; lo que deja de llegar, soles.**

| Alimento | Kilómetros que hace en promedio | Diésel por kilo, hoy | Con 10 % más de diésel |
|---|---|---|---|
| Limón | 1 014 | 6,9 a 24,9 céntimos | 0,6 a 2,5 |
| Cebolla | 839 | 5,7 a 20,6 | 0,5 a 2,1 |
| Papa | 415 | 2,8 a 10,2 | 0,2 a 1,1 |
| Tomate | 304 | 2,0 a 7,5 | 0,2 a 0,8 |
| Zanahoria | 245 | 1,6 a 6,0 | 0,1 a 0,6 |

Cada origen pesa por lo que mandó en las últimas 52 semanas.

## Una vía cortada y un diésel caro se multiplican

Cada kilómetro de la vuelta se paga al precio del día. Combustible de un viaje, contra el de febrero por la vía de siempre (S/ 14,49 el galón, el 4 de febrero de 2026, el primer precio que se guarda; cuando haya un año, se compara con el de un año antes):

| Desde | La vuelta sola | El diésel solo | Los dos juntos | De más por ir juntos | Céntimos por kilo que agregan los dos |
|---|---|---|---|---|---|
| **Arequipa** (992 km; 1 619 por la sierra) | +63 % | +46 % | **+138 %** | 29 puntos | 6,4 a 23,0 |
| Jauja | +71 % | +46 % | +149 % | 32 | 1,7 a 6,2 |
| Tarma | +61 % | +46 % | +134 % | 27 | 1,4 a 5,1 |
| Ambo | +56 % | +46 % | +127 % | 25 | 2,2 a 8,1 |
| Huancayo | +47 % | +46 % | +114 % | 21 | 1,5 a 5,6 |
| Huánuco | +41 % | +46 % | +105 % | 18 | 1,9 a 7,1 |

* **Los porcentajes no dependen de cuánto rinde el camión**, solo de los kilómetros y del precio. Si por la sierra gasta más por kilómetro, la vuelta cuesta más que esto.
* En soles pesan juntos más que sumados. En proporción es una multiplicación simple: **no hay un acelerador escondido**, y no se anota en `juntos`, que es para lo medido.
* Solo están los orígenes con otra ruta más larga **y por otras provincias**. Limón, Ica, Nazca y los valles de Lima no tienen: ahí un corte no encarece el viaje, lo impide.

Se renueva solo: es una etapa de la ronda (`ronda.py`), que toma el diésel del día y lo que mandó cada origen. En la pantalla la vuelta sale **solo en los orígenes con la vía cortada hoy y otra abierta** (`caminos[].origenes[].viaje`), y se va si el precio del
diésel tiene más de dos semanas.

## Lo que dicen los transportistas

El 31 de diciembre de 2026 una dirigente dijo que el flete entre Lima y Arequipa pasó de S/ 9 000 a cerca de S/ 17 000, con más de 1 600 km de recorrido ([Revelación](https://revelacion.pe/uncategorized/2026/12/31/fletes-de-carga-pesada-casi-duplican-costos-y-amenazan-precios-de-alimentos-149168)).

* **Calza con lo oficial.** S/ 9 000 en 30 toneladas son S/ 300 por tonelada; el valor del Ministerio, llevado a 2025, da S/ 296. Los kilómetros también calzan: 1 619.
* **El combustible es una parte.** El flete subió unos 27 céntimos por kilo, y la vuelta explica de 4 a 15 en diésel, al precio de hoy. Lo demás son días, chofer y riesgo.
* En esa semana la cebolla pasó de S/ 2,68 a 3,15 en el mayorista. No se dice cuánto es por el flete: su caso se sigue [aparte](caso-panamericana-sur.md).
* **Es una sola fuente, y no dijo cuántas toneladas lleva el camión.** Las 30 son un supuesto.

## No hay una cifra oficial del flete que sirva para la pantalla

Se buscó un flete que publique el Estado, por ruta y al día. No hay. Buscado el 1 de enero de 2027:

| Fuente | Qué da | Por qué no sirve |
|---|---|---|
| INEI, índice unificado 32, flete terrestre, de los precios de la construcción | Un índice al mes, en 13 áreas | No da soles ni ruta. Lo declaran cada trimestre empresas de Lima y Callao ([RJ 025-2023](https://busquedas.elperuano.pe/dispositivo/NL/2147274-1)): de marzo a mayo de 2026 salió **el mismo número** en las 13 áreas. Lo de fines de diciembre se vería recién pasado el 15 de enero. Y El Peruano le pide a un programa que pruebe que es una persona |
| MTC, valores referenciales (DS 020-2021, DS 022-2025) | Soles por tonelada, por ruta | Cambia una vez al año o menos, y es un piso para el impuesto, no lo que se cobra |
| MTC, Observatorio de Transporte Terrestre (DS 020-2025) | Publicaría los fletes | Está en marcha por etapas. No se encontró ninguna cifra ni la fecha de la primera |
| OSITRAN | Tránsito y peajes | No se encontró ningún flete. Sus boletines no se pudieron abrir para confirmarlo |

**Lo que sí cuenta el índice del INEI, y no va en la pantalla.** De diciembre de 2025 a agosto de 2026 el flete subió 10 % en Lima y el diésel (índice 53) 61 % ([RJ 200-2026](https://actualidadcivil.pe/normas-legales/resolucion-jefatural-200-2026-INEI/e2a436e8-36a5-49a9-bf87-b44dca5c6080)); en las
13 áreas, de 6 a 13 % contra 54 a 81 %. Si el combustible pesa 23,33 %, ese diésel solo ya ponía 14 % en Lima. **El costo no pasó entero al flete, o todavía no**: otra razón para decir «costo» y nunca «precio». Es una sola subida y una encuesta: no mide cuánto pasa.
El nombre de cada índice sale de una [lista anterior del INEI](https://www.inei.gob.pe/media/MenuRecursivo/publicaciones_digitales/Est/Lib1162/Cap13.pdf); la resolución de 2026 trae solo el número.

**Qué reabriría la pregunta:** que el Observatorio del MTC publique fletes por ruta, al menos cada mes.

## De dónde sale cada número

| Qué | Cuánto | De dónde | Qué lo haría falso |
|---|---|---|---|
| Kilómetros | De 92 a 1 619 | `rutas-a-lima.csv`, la ruta más rápida de un mapa | Que los camiones usen otra |
| Kilómetros por galón | 5,75 a 8,71 | Peor y mejor promedio de una flota de 18 tractos en Lima-Huancayo y Lima-Arequipa, ida y vuelta, agosto y noviembre de 2022 ([Acuña, UCV](https://repositorio.ucv.edu.pe/bitstream/handle/20.500.12692/110533/Acu%C3%B1a_VHM-SD.pdf?sequence=1)) | Es una sola empresa. Un camión chico gasta menos por kilómetro y más por tonelada |
| Toneladas | 30, y la frase lo dice | Configuración T3S3 del MTC ([DS 020-2021](https://busquedas.elperuano.pe/dispositivo/NL/1962212-2), anexo III) | Viajes a media carga o en un camión chico: uno de 10 toneladas que vuelve vacío gastaría cerca de 40 % más por kilo que el caso más caro, si rinde 12 km por galón (un supuesto de Validación, no un dato) |
| Regreso | De nada a todo | Con otra carga o vacío | |
| Precio | Con IGV o sin él | La empresa formal lo recupera | No cuenta la devolución de S/ 4 por galón que hubo en mayo y junio de 2026 |

**La comprobación, por otro camino.** El mismo decreto da un valor de flete por ruta y dice que el combustible pesa 23,33 %. Dividido entre el galón del primer semestre de 2021 (S/ 11,61 a 13,69), salen de 4,4 a 5,1 galones por tonelada desde Arequipa; la
cuenta da de 3,8 a 11,5. **En 12 de 13 rutas lo del Ministerio cae dentro del rango.** La que no, Huaral, es la más corta (92 km): ahí los camiones son más chicos y pesa más cargar que andar.

**Lo que no se usó:** una guía de 2009 y quienes la citan dicen que el combustible es 51 % del costo. Es la parte de los costos que cambian con los kilómetros, sin chofer ni camión.

## Por qué no se mide contra los precios

Un diésel 46 % más caro, lo que va de febrero a hoy, son de 1,8 a 6,5 céntimos por kilo de cebolla. Con la lluvia, el alza más chica que se podría ver en los precios de Lima es de 26 %: unos 80 céntimos. **Ningún método lo vería, y salir «no se ve» no diría nada.**

| Decisión | Por qué un especialista la rechazaría | Qué se hizo |
|---|---|---|
| Un rango de 1 a 4 | «Con un rango así no se decide» | Aun el extremo caro son céntimos: la decisión no cambia. Y los porcentajes de la vuelta son exactos |
| Solo el combustible | «El flete sube por más cosas» | Se dice, con el flete que se cobra al lado |
| La palabra `estudio` | «La cuenta es suya, no de un estudio» | **Validación le dio la razón:** quien abra el decreto no encuentra esos céntimos, y `estudio` deja dibujar curvas que mueven un precio. Es una clase aparte, `cuenta`, que no mueve nada |
| Decir la vuelta de Arequipa, +138 % | «Nadie midió ese viaje» | Validación repitió la cuenta y la firmó con tres condiciones: se dice «combustible de un viaje» y desde qué día, solo mientras esa vía esté cortada y la otra abierta, y no va en `juntos` |
| El flete de S/ 17 000 de la dirigente | «Es lo que de verdad se paga» | No va en la pantalla: es una sola fuente y no dijo cuántas toneladas |
