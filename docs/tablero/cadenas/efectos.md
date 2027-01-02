# Efectos entre indicadores: causas supuestas y diseño, escritos antes de ver resultados

Versión 11, 31 de diciembre de 2026, 19:06 de Lima, con un cambio del 1 de enero anotado al final. Autor: hilo de Efectos. **Cuando se escribió no se había estimado nada**; lo que salió está en [efectos-resultados.md](efectos-resultados.md). De los datos se miró: cuántos días reporta el SIEA, de qué lugar viene cada alimento, cuánto
varían solas las toneladas y los precios, y cuántas semanas muy lluviosas hubo. Ninguna causa se cruzó con ningún resultado: las pruebas de la sección 7 usan lluvia de **otros** años. Lo que cambie desde aquí va al final, con fecha y motivo.

## 1. Las causas que suponemos

```mermaid
flowchart LR
  ENSO[El Niño y estación] --> LL[Lluvia en el origen]
  ENSO --> CAMPO
  LL -->|a: días| VIA[Vía cerrada por huaico o río]
  LL -->|b: días| COS[No se puede cosechar ni cargar]
  LL -->|c: semanas a meses| CAMPO[Cultivo perdido, menos rendimiento]
  PRO[Protesta] --> VIA2[Vía bloqueada]
  VIA -->|d| ING[Toneladas que llegan a Lima]
  VIA2 -->|d| ING
  COS --> ING
  CAMPO -->|e| ING
  DIE[Diésel] -->|f| FLE[Flete] --> PM
  VIA -->|g: rodeo, demora| FLE
  ING -->|h| PM[Precio al por mayor en Lima]
  PM -->|i| PC[Precio al consumidor]
  LL -.->|j: expectativa, calidad| PM
  PRO -.->|k| DEM[Demanda y combustible en regiones]
  DEM -.-> PM
  FER[Feriados, ingresos, inflación] -.-> PM
  FER -.-> ING
  PM -.->|l: el precio atrae carga| ING
```

Las líneas punteadas son las que arruinan una cuenta simple:

* **l y h a la vez.** El precio alto atrae camiones y los camiones bajan el precio. Regresar precio sobre toneladas mezcla las dos cosas: su signo no dice nada. Es el problema clásico de oferta y
  demanda; la salida es algo que mueva la oferta y no la demanda, como el mal tiempo en el mar para el pescado
  ([Angrist, Graddy e Imbens 2000](https://www.nber.org/papers/t0178)).
* **j.** Si el mercado anticipa la lluvia, el precio sube antes de que falte carga: la lluvia toca el precio sin pasar por las toneladas.
* **k.** Los bloqueos de 2022-2023 cortaron también combustible y demanda. No son un simple cierre de vía.
* **Estación.** La lluvia, la cosecha y el precio tienen el mismo calendario. Sin quitarlo, todo parece causa de todo.

**Qué está en el camino y por eso no se controla.** Para el efecto total de la lluvia no se controla por cierres, cosecha perdida, flete ni toneladas: son parte de él. Para el efecto de un cierre sí se controla
por la lluvia en el origen, que causa el cierre y además daña la cosecha.

## 2. Reglas comunes

| Tema | Decisión |
|---|---|
| Semana | De lunes a domingo. **Se estima con 7 ene 2019 a 28 dic 2025.** Réplica: todo 2026, que incluye el El Niño de ahora; no se toca y la corre Validación una sola vez. Si pasa, el número que se publica se vuelve a calcular con todos los años y se muestran los dos |
| Alimentos | Familia principal: papa, limón, cebolla, zanahoria y tomate. Los otros (choclo, arveja, zapallo, camote, yuca, plátano, ajo) sirven para ampliar y para placebos |
| Origen | Provincia con 2 % o más de las toneladas del alimento entre 2019 y 2025 **y donde la lluvia de PISCO sirve** (`clima-provincias-servibles.csv`, de Cultivos, que miró solo la lluvia): fuera los valles de costa donde el campo recibe 5 mm menos de una semana al año. Se dice cuánto del total cubren. Un mes entra si la provincia manda en él 10 % o más de su promedio |
| Toneladas | Porcentaje de lo normal: toneladas de la semana entre el promedio de esa provincia en ese mes en los **otros** años. Admite ceros verdaderos y suma: pesando por lo normal, los efectos de las provincias dan el del total. No se usa log(1+x), que cambia con la unidad ([Chen y Roth 2024](https://www.arxiv.org/abs/2212.06080)); la comprobación es Poisson con efectos fijos |
| Precio | El de `series.py`, uno solo para todos, en logaritmos y también en soles. **Se mide como cambio desde la semana anterior a la lluvia**, porque un precio alto dura meses: así el efecto más chico que se ve baja de 50 a 23 %. Las semanas −6 a −2 siguen sirviendo de prueba; la −1 es cero por definición y no cuenta |
| Lluvia | Semanal, sobre la zona cultivada (la entrega Cultivos). Categorías del [SENAMHI](https://www.senamhi.gob.pe/pdf/clim/umbrales-recipitaciones-absol.pdf) aplicadas a la semana: percentiles 75, 90, 95 y 99 de esa provincia en esos 31 días del año, 1991-2020, con un piso de 5 mm para que en el desierto una llovizna no cuente. **Contraste principal: semana muy lluviosa (más del percentil 95 y, además, por encima de la cantidad que hace daño) contra una hasta el 75.** Esa cantidad la fija Cultivos mirando solo la lluvia, antes de estimar: 6 mm en agosto no cierran una vía y 80 mm en febrero sí. Lo que queda entre el 75 y el 95, o sobre el 95 sin llegar a esa cantidad, va en la regresión como categoría aparte. Segundo resultado: el efecto por cantidad |
| Cantidad que hace daño | La que puede causar **huaicos**, en mm por semana, por provincia: `clima-umbral-dano.csv`, sacada por Cultivos de un estudio del SENAMHI con 377 deslizamientos, sin mirar toneladas ni precios. Principal, la lectura media: 28 en la costa norte y centro, 9 de Cañete al sur, 29 en la sierra norte, 30 en la sierra central, 38 de Ayacucho a Cusco y 98 en la selva central. Se repite con la baja y la alta. **Límites:** el estudio suma días seguidos de lluvia y aquí son semanas; en la sierra norte y en la costa norte y centro separa mal, y eso se dice junto a E2 y E9 del limón. No hay cantidad publicada para «no se puede cosechar ni cargar», así que no se usa ninguna |
| Fuente de la lluvia | **PISCO**, del SENAMHI, para la estimación, la referencia 1991-2020 y las campañas desde 1981. No llega a 2026. Por eso la réplica se hace con **IMERG**, de la NASA, en los dos tramos: se estima 2019-2025 con IMERG, con sus propios percentiles, y con eso se mira 2026. Nunca se unen las dos series: de las semanas que PISCO marca como muy lluviosas, IMERG marca 30 % en la provincia del medio. Como la cantidad que hace daño se fijó con PISCO, en IMERG se usa la que se supera con la misma frecuencia en cada provincia entre 1998 y 2025. **Con una sola versión del satélite, la rápida, en toda la historia:** la definitiva termina el 30 de setiembre de 2025, y estimar con una y mirar 2026 con la otra compararía dos aparatos. Nadie corrió esa réplica. La lluvia de hoy y «lo más que se vio» salen también de la rápida. IMERG es además la segunda fuente de la condición 3 |
| Estimador | Proyecciones locales de panel, de 6 semanas antes a 12 después, con la causa de las 10 semanas anteriores y la lluvia de las semanas intermedias, sin rezagos del resultado (versión b de la sección 7; la que los lleva, de −7 a −10, se publica al lado): da el efecto de **una** semana aislada, que es lo que un escenario puede sumar ([Alloza, Gonzalo y Sanz](https://arxiv.org/abs/2006.14047v1)). Al lado va la respuesta total, «con la lluvia que suele seguir». Se comprueba que sumar semanas aisladas reproduzca las rachas reales de tres semanas o más. **En E4 con protestas y en E7 no se controla lo intermedio**, porque ahí reacciona a lo que ya pasó. Comprobación: rezagos distribuidos en una sola regresión |
| Rangos | Errores por semana y por departamento a la vez, con corrección de muestra chica ([Almuzara y Sancibrián](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr1090.pdf)); al lado, el remuestreo por grupos (*wild cluster*) que pide Validación |
| Prueba de azar | Se reemplaza la lluvia por la de otras campañas enteras desde 1981 (de julio a junio, para no partir la temporada en diciembre), con su mapa y su orden, y se vuelve a estimar 999 veces, comparando el efecto entre su error para que 1983 y 1998 no estiren el rango: así se respeta que llueva junto en provincias vecinas ([Cooperman 2017](https://www.cambridge.org/core/journals/political-analysis/article/randomization-inference-with-rainfall-data-using-historical-weather-patterns-for-variance-estimation/2F86BE9EB79FDFF9FF97C8C5CC4A2ED3); [Borusyak y Hull 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC10795685)). Si este rango sale más ancho que el de la fila de arriba, se publica este. **No se intercambia lluvia entre departamentos** como prueba principal, que es lo que pide el protocolo: la de Sullana y la de Huancayo no son intercambiables. Se cambian los años dentro de cada lugar, y como segunda prueba se intercambia dentro de la costa y dentro de la sierra |
| Muchos enlaces | Las hipótesis principales son ocho, las marcadas **P** en la sección 3: E1 en papa, dos en E2, E3, E4, dos en E7 y E9. Holm entre ellas. Lo demás es exploratorio y se dice |
| Se cuentan hechos, no filas | Cada resultado lleva el número de episodios separados por 4 semanas o más. Con 8 o más puede ser `efecto`; de 4 a 7, `asociacion`; con menos, `sin-dato` |

## 3. Un diseño por enlace

### E1 · Lluvia en el origen → toneladas de ese origen (P, solo papa)
* **Alimento por alimento, nunca juntos:** el promedio sería casi pura papa. Solo la papa puede llegar a `efecto`: 8 provincias de 5 departamentos, 76 % de lo que llega (Huánuco, Tarma, Huancayo, Huamanga, Arequipa, Ambo, Jauja y Pasco), con 76 semanas-provincia muy lluviosas en **18 episodios**. Se repite sin las tres dudosas (Huamanga, Arequipa y Pasco): 5 provincias, 16 episodios. El tomate tiene provincias de sobra (10, como 8,7), pero en sus valles de costa casi no llovió fuerte entre 2019 y 2025: mirando solo la lluvia, ninguna semana de noviembre a abril pasó a la vez el percentil 95 y 20 mm en Cañete, Lima, Pisco ni Huaral. Descansa en E2 y E9. Limón (3, como 1,8; Sullana pone 72 %), cebolla (8, como 2,1) y zanahoria (5, como 2,9) no tienen con quién compararse y descansan en E2. El número va junto a los episodios.
* **Compara** el mismo alimento en la misma semana, entre provincias con lluvia fuerte y sin ella. Efectos fijos: alimento por semana (se lleva precio, demanda, diésel, feriados), alimento por provincia por mes, y alimento por provincia por campaña (julio a junio).
* **Hay que creer:** que, dado el lugar y el mes, llueva más de lo usual en una semana es azar para el agricultor.
* **Esperado:** −10 a −40 % de lo normal en las semanas 0 y 1; rebote en 2 a 4 (cosecha aplazada); en 5 a 12, de 0 a −20 % si se dañó el cultivo. **Resumen principal:** el promedio de las semanas 0 a 1 y el acumulado de 0 a 8.
* **Puede engañar:** las provincias sin lluvia mandan **más** cuando otra falla; eso infla la diferencia. Por eso E1 dice cuánto deja de llegar «de ese origen comparado con los otros» y no cuánto falta en Lima. Eso lo dice E2.
* **Placebos:** semanas −6 a −1; la lluvia de provincias que no producen ese alimento a la misma distancia.
* **Se descarta si** las semanas previas ya «reaccionan», o si el signo cambia al sacar un año.
* **Con 5 departamentos** los errores por grupo son poco de fiar: manda la prueba de azar, y se publica el rango más ancho de los dos.
* **Sale más chico de lo que es.** De las semanas que un aeropuerto de la sierra mide entre las más lluviosas, PISCO marca entre 24 y 57 %. Si se confunden semanas, el efecto medido puede ser la mitad o menos del verdadero. «No se vio» no querrá decir «la lluvia no importa».

### E2 · Lluvia en los orígenes → toneladas totales y precio en Lima (P, dos hipótesis)
* **Exposición** del alimento en la semana: suma de (parte que cada provincia aporta en ese mes, con años **anteriores**) por (1 si tuvo semana muy lluviosa). Va de 0 a 1. Solo suman provincias donde la lluvia sirve; las demás cuentan como «sin dato de lluvia». La muestra empieza en 2020 porque 2019 da las primeras partes. Cada alimento pesa lo mismo: por toneladas sería casi pura papa. Hay 11 episodios con 10 % o más de un alimento bajo lluvia dañina; 10 son de papa. Limón y zanahoria ponen 3 cada uno y cebolla 1; tomate no pone ninguno y solo sirve de comparación. Se controla la suma de partes ([guía](https://www.nber.org/system/files/working_papers/w33236/w33236.pdf)).
* **Compara** semanas del mismo alimento y mes con más y menos exposición (versión A), y además alimentos entre sí en la misma semana (versión B). **La principal es B**, porque se lleva lo que golpea a todos los alimentos a la vez; A se publica al lado y tiene que coincidir en el signo. Si difieren mucho, los alimentos se reemplazan entre sí o hay un golpe común.
* **Hay que creer:** que nada más mueve ese alimento justo cuando llueve en sus orígenes y no en los de otros.
* **Esperado:** toneladas abajo, precio arriba. Es el efecto **total**: vías, cosecha y expectativa juntas.
* **Desvío:** el mismo cálculo con las toneladas de las provincias que no tuvieron lluvia. Esperado: positivo. Dice cuánto reemplazan.
* **El calor es otra causa.** En 2023 la costa estuvo caliente y a la vez llovió fuerte en el norte. Se repite descontando la temperatura de los valles de costa (E10).
* **Placebos:** semanas −6 a −1; aceite y fideos, que no dependen de la lluvia de esas provincias.

### E3 · Menos toneladas → precio al por mayor (P)
* **Instrumento:** la exposición de E2. Se publica con el intervalo de Anderson y Rubin, que vale aunque el instrumento sea débil, y con el F efectivo.
* **Hay que creer:** que la lluvia toca el precio solo por las toneladas. **No es del todo cierto** (j y g). La expectativa y el flete empujan el precio hacia arriba; la carga mojada, de menor calidad, lo empuja hacia abajo. Lo que salga es **probablemente** un techo, no con seguridad. Se repite
  suponiendo que una parte del cambio (de −25 a +50 %) vino por fuera de las toneladas, y con una sola variedad y calidad donde el SIEA la separe.
* **Esperado:** 10 % menos de ingreso, entre 10 y 40 % más de precio en productos que se malogran; menos en papa y cebolla.
* **Se muestra también** la regresión simple, solo para que se vea cuánto engaña.

### E4 · Vía cerrada → toneladas del origen que queda detrás (P)
* **Cierre:** tránsito interrumpido 24 horas o más en la ruta que une esa provincia con Lima. Huaico o río, y protesta, van **separados**. Restricción no es cierre. Que duró 24 horas solo se sabe después: el primer día nadie lo sabe, y el texto del escenario lo dice («si la vía sigue cerrada N días»). Se repite con todo cierre, dure lo que dure.
* **Compara** por día, de 14 días antes a 28 después, la provincia que queda cortada con las que tenían la vía abierta en toda la ventana ([diferencias con controles limpios](https://www.nber.org/papers/w31184)), con la lluvia del origen controlada.
  El mejor caso es un cierre **lejos** del origen: el huaico cae en la sierra de Lima y en Junín no llovió.
* **Esperado:** de −30 a −100 % en los días cerrados sin desvío; rebote al abrir.
* **Mínimo para estimar:** 8 cierres separados, 3 orígenes y 2 años. Hoy hay una historia desde el 20 de diciembre de 2026: **con eso no se puede**, depende de lo que consiga Datos.

### E5 · Vía cerrada → precio en Lima y brecha con la ciudad cortada
* Como E2, con cierres en vez de lluvia. Además, la brecha de precio entre la ciudad que queda detrás y las demás. En Colombia, el cierre de una sola vía clave movió los precios 0,8 % en el país: un efecto así **no se vería** en Lima con nuestros datos, y habría que decirlo.
* **La brecha entre ciudades, aquí y en E6, solo con papa, cebolla y zanahoria**, que tienen precio al por mayor en 28 ciudades todos los años. El tomate entra cuando se una su serie: entre diciembre de 2023 y diciembre de 2024 las ciudades pasaron de «Tomate Marzano» a «Tomate», y en los 132 días con los dos nombres el precio mayorista del medio es el mismo. El limón queda fuera: varias ciudades pasaron de cajón a bolsa, que cuesta 14 % menos. Un cambio de nombre no es una vía cerrada.

### E6 · Diésel → precio
* **Piso por aritmética**, que se escribe primero: litros por tonelada desde cada origen, por el precio del galón, entre el precio del alimento. Es un piso y no un techo: deja fuera la falta de camiones y lo que agrega quien vende.
  En Estados Unidos, el doble de diésel fue con fletes 46 a 48 % más caros en rutas largas ([Volpe y otros 2013](https://ageconsearch.umn.edu/record/161355/files/err160.pdf)); es una asociación, en rutas más largas que las nuestras.
* **Resultado:** la **brecha** entre el precio en Lima y el de la ciudad de origen, que deja fuera la cosecha. Se comparan orígenes lejanos y cercanos en la misma semana.
* **Esperado:** 10 % más de diésel, desde 0,2 % más de precio. Es poco frente a lo que se mueve un precio en un mes (de 24 a 29 %): **lo probable es que no se pueda medir** y quede como rango de costo, no como efecto. Que **falte** combustible es otra cosa y no hay historia pública.

### E7 · Precio al por mayor → precio al consumidor (P, dos hipótesis: alzas y bajas)
* Lima, mismo alimento y variedad, lunes, miércoles y viernes. Proyecciones locales en **soles**, porque el margen suele ser un monto y no un porcentaje. Se comparan alzas con bajas: ¿sube más rápido de lo que baja?
* **Hay que creer:** que el mayorista va primero. Una demanda alta mueve los dos, por eso se repite con el instrumento de E2.
* **Esperado:** de S/ 0,7 a 1,1 por cada S/ 1, en 0 a 3 semanas.

### E8 · Hectáreas perdidas → toneladas → precio
* Mensual, por departamento, con rezagos de 1 a 6 meses. Las hectáreas del SINPAD son un reporte de emergencia, con error y con demora. **Esperado:** señal débil. Si no pasa, manda lo que Cultivos traiga de estudios (`estudio`).

### E9 · Lluvia fuerte en la ruta con el origen seco → toneladas de ese origen (P)
* **Compara** el mismo alimento en la misma semana, entre provincias cuya ruta a Lima recibió lluvia dañina fuera de su zona de cultivo y provincias con la ruta seca; las dos, con el origen seco. Separa la carretera del campo y se puede calcular desde 2019, sin historia de cierres.
* **Se llama «lluvia en la ruta» y nunca «vía cerrada»:** no se sabe si se cerró. **Esperado:** abajo en las semanas 0 y 1, rebote después, y nada de 5 a 12, porque el cultivo no se mojó.
* También corrige E1: una provincia seca detrás de la misma vía cortada no cuenta como «sin problema».

### E10 · Calor en la costa durante el crecimiento → toneladas que salen de esos valles semanas después (exploratoria)
* **Qué se había visto al agregarla:** la idea **salió de 2026**. Del 1 al 27 de diciembre llegaron 4 100 t de papa de la región Lima, contra 16 667 a 22 435 t en los mismos días de 2019 a 2025, con la costa entre 4 y 6 °C más caliente de lo normal desde octubre. También bajaron zanahoria, apio y choclo; los envíos de la sierra no. Como de ahí salió, **2026 no puede confirmarla**.
* **Lo que rechazo:** repetir E1 con semanas desde 2019 y temperatura en vez de lluvia. Hay un solo año caliente, 2023: un episodio, por muchas semanas que tenga. Contaría filas y no hechos, y el calor de un año se confunde con todo lo que pasó ese año.
* **Lo que defiendo:** por **campaña** y no por semana. Rendimiento (t por hectárea cosechada) de papa, zanahoria, tomate y choclo en los departamentos de costa desde los años noventa, contra los grados por encima de lo que aguanta cada cultivo **en sus propios meses de crecimiento**. Efectos fijos: cultivo por departamento y año. Compara cultivos que crecieron en los meses calientes con los que no, el mismo año. El azar reparte años enteros de temperatura.
* **Hectáreas y rendimiento, separados.** Menos siembra y menos cosecha por hectárea se ven igual en las toneladas: el calor puede bajar lo segundo y el precio de la campaña anterior, lo primero. Se estiman aparte, y sin dato de siembra por valle solo se dice «llegó menos».
* **Hasta dónde puede llegar:** años calientes en la costa desde 1990 hay unos cinco (1992, 1997-98, 2015-16, 2017 y 2023). Con menos de 8 episodios es `asociacion` como mucho. Si no aparecen los rendimientos por departamento, manda lo que Cultivos traiga de ensayos (`estudio`). Lo de 2026 se muestra como lo que pasó y no como prueba.
* **Lo de ahora está fuera de lo visto:** desde julio de 2026 la costa está más caliente que cualquier semana de 2012 a 2025. Ningún escenario de calor puede dar un número para esas semanas.

## 4. ¿Dos problemas juntos pesan más que su suma?

* **Se confirman solo dos**, elegidas antes de mirar, como propone Métodos: cierre por alimento que se malogra, y cierre por origen sin desvío. Las dos comparan dentro de la misma semana.
* **Exploratorias, y así se dirán:** lluvia y cierre en el mismo origen; dos orígenes golpeados a la vez contra uno solo con la misma exposición total; si el efecto crece más que en proporción al pasar de 20 a 40 y 60 % de la oferta bajo lluvia fuerte.
* **En qué escala.** Dos alzas de 10 % dan 21 % por pura multiplicación, y eso no es un acelerador. Pero en soles y toneladas, que es lo que se siente, la escala cambia la respuesta
  ([VanderWeele y Knol 2014](https://www.degruyterbrill.com/document/doi/10.1515/em-2013-0005/html)). Regla: `claro: true` solo si el extra es positivo en las **dos** escalas y su rango de 95 % no toca el cero. Si no, la pantalla dice «se suman».
* **Cuánta fuerza tenemos.** Antes de estimar se calcula el extra más chico que se podría detectar, con lluvia de otros años. Si es mayor que el efecto principal, se escribe «no se puede saber» y no se prueba.

## 5. Qué hace falta para decir `efecto`

Las seis, o baja a `asociacion` o `sin-dato`. La palabra final la da el programa y no quien lo corre, así Validación puede medir cuántas veces el conjunto se equivoca:

1. Las semanas −6 a −1 no reaccionan. No basta con «no significativo»: su **promedio** es menor que un tercio del efecto, su rango de 95 % deja fuera el efecto completo, y ninguna semana sale de la banda simultánea de 95 %. Se publica ese promedio con su rango.
2. Signo esperado, 8 episodios o más, y p < 0,05 con Holm en las **dos** pruebas: errores por semana y provincia, y azar con lluvia de otros años.
3. Los placebos no reaccionan, con la misma vara del punto 1. Una segunda fuente de lluvia y un segundo estimador dan rangos que se cruzan.
4. Al sacar cada episodio, cada año, cada departamento y la cuarentena de 2020 el signo no cambia, y ninguno aporta más de la mitad.
5. Una causa escondida tendría que ser más fuerte que la mayor de las que sí medimos, contada por episodio y no por fila ([Cinelli y Hazlett](https://arxiv.org/pdf/2206.02303v5)).
6. **2026 no lo desmiente.** Calculado sin 2026, se mira qué pasó ese año, con tres respuestas. «Falla»: cayó fuera del rango de predicción, con las semanas de la versión rápida y sin ellas; entonces no es `efecto`. «No dice nada»: cayó dentro, pero suponer que no hay efecto erraba menos; el efecto se queda y la pantalla dice que 2026 no lo confirma. «Pasa»: dentro y más cerca. En E2 se da con y sin noviembre y diciembre, cuando a la lluvia se le sumó el calor de la costa.

**Un resultado nulo se publica como tal**, con lo que descarta: «no vemos efecto, y si lo hubiera sería menor que X».

## 6. Lo que ya sé que puede salir mal

| Riesgo | Qué se hace |
|---|---|
| El origen del SIEA es desde dónde se despachó, no siempre dónde se cosechó. La provincia de Lima aparece como origen de zanahoria y papa | Se repite sin la provincia de Lima ni «procedencia desconocida» |
| La lluvia de satélite falla en la sierra y en la costa seca | Se repite con la segunda fuente. El error de medida achica el efecto, no lo inventa |
| Un día sin fila: ¿no llegó o no se reportó? | Vale la marca de Datos. Se exige que ese día el mercado haya reportado otros alimentos |
| Pocos episodios fuertes: Yaku y El Niño costero de 2023 pueden ser todo el resultado | Regla 4, y se dice cuántos son |
| Una ciudad deja de reportar justo cuando se corta su vía: faltan los peores casos y el efecto sale chico | Cada efecto dice cuántos lugares callaron en sus episodios |
| El promedio mezcla variedades: si solo llega la cara, el precio sube sin que nada suba | Se repite con variedades fijas |
| Encadenar E1, E3 y E7 multiplica errores y supuestos | Los escenarios usan el efecto total de E2. La cadena se muestra como explicación, y se comprueba que dé parecido (esto último no prueba nada: [D16](efectos-resultados.md)) |
| La lluvia de hoy es mayor que cualquiera de 2019 a junio de 2026 | Cada respuesta lleva el rango visto; fuera de él, el escenario se niega |

## 7. Orden de trabajo

El estimador sale como una sola función que recibe la tabla larga del contrato y devuelve efecto, rangos de 80 y 95 % y número de episodios, para que Validación la ataque con datos inventados.

1. Probar los programas con datos inventados donde se conoce la respuesta: tienen que devolverla, y su rango del 95 % tiene que contenerla unas 95 de cada 100 veces.
2. Correr la prueba de azar **sin** ver la estimación verdadera: da el tamaño mínimo que se puede detectar.
3. Recién ahí, estimar E1, E2, E3 y E7. E4 y E5 cuando haya historia de vías. E6 y E8 al final.

### ¿Los rezagos del resultado tuercen la respuesta en temporadas cortas?

Con efectos fijos por provincia, mes y campaña, los rezagos de las toneladas (semanas −7 a −10) quedan correlacionados con el error, y el sesgo crece cuando cada grupo tiene pocas semanas. Una provincia que solo despacha
diez semanas al año es el peor caso. Se comprueba **antes de estimar**, con datos inventados de respuesta conocida:

* **Qué se inventa:** los mismos años, provincias y calendario; temporadas de 10, 20 y 52 semanas; persistencia de 0, 0,5 y 0,9; lluvia que se repite de una semana a otra. 500 paneles por caso.
* **Qué se compara:** (a) con los rezagos −7 a −10 del resultado; (b) sin ellos, con errores por departamento; (c) con ellos y corregido partiendo las campañas en dos mitades.
* **Pasa si**, en cada semana de 0 a 12 y en el acumulado de 0 a 8, el sesgo es menor que el 5 % del efecto máximo y el rango de 95 % contiene la verdad entre 93 y 97 veces de cada 100.
* **Si (a) no pasa** en temporadas cortas, el principal es el que sí pase, (b) antes que (c). Se elige con datos inventados y se anota aquí antes de abrir los reales.
* **Salió (antes de abrir los datos):** 504 paneles por caso, con la lluvia de 63 repartos de campañas. Entre la semana 0 y la 12 ningún sesgo pasa de 1,21 (el límite era 1,25). En el acumulado de 0 a 8, (a) pasa el límite en temporadas cortas (hasta 2,81) y (b) no (hasta 1,02). **Queda (b) como principal**, que era la regla. La (c) se probó con 100 paneles: su rango contiene la verdad entre 76 y 98 de cada 100 veces, y se descarta.
* **Los rangos salen anchos, no angostos:** en cada semana contienen la verdad entre 95 y 100 de cada 100 veces, y no entre 93 y 97, porque con 5 departamentos la corrección es fuerte. Se acepta: se pierde algo de fuerza y no se inventan efectos. El acumulado, entre 92 y 98.
* **Con los datos reales** se publican (a) y (b). Si se apartan más de un tercio del efecto, el enlace no llega a `efecto`.
* Las semanas en que la provincia no despacha por calendario no entran: ahí no hay nada que la lluvia pueda cortar.

### El efecto más chico que se podría ver

Con la lluvia de otras campañas puesta en los datos de verdad, 1 000 repartos, sin mirar nunca el reparto verdadero. Es el efecto que pasaría la prueba 8 de cada 10 veces. Programa: `python/enso/cadenas/efectos_azar.py`.

| Hipótesis | En qué se mide | Una sola prueba | La más exigente de Holm (8 pruebas) | Lo esperado |
|---|---|---|---|---|
| E1, papa, 8 provincias, semanas 0 y 1 | % de lo que esa provincia manda en una semana normal | **−15** | **−18** | −10 a −40 |
| E1, sin las tres dudosas | igual | −17 | −21 | igual |
| E1 con la cantidad de daño baja y alta | igual | −13 y −16 | −17 y −23 | igual |
| E1, acumulado de 0 a 8 | semanas enteras de envío perdidas | −1,1 | −1,5 | 0 a −0,8 |
| E2, toneladas en Lima, semanas 0 y 1 | % de lo normal si **toda** la oferta estuviera bajo lluvia dañina | −14 | −19 | −10 a −40 |
| E2, precio, semanas 0 y 1 | % de precio, igual | +23 | +29 | +10 a +80 |

* **Se puede seguir con E1 y E2, con esta advertencia:** solo se vería la mitad más fuerte de lo esperado. Un «no se vio» en E1 descarta caídas medidas de más de 18 %, no de 10.
* **El acumulado de 0 a 8 no se puede saber:** haría falta perder más de una semana entera de envíos. No se podrá decir si lo que dejó de llegar se recupera después. Se publica su rango y nada más.
* **La papa nunca tuvo más de 63 % de su oferta bajo lluvia dañina,** y lo usual son 16 %. Con eso, el efecto más chico visible en el precio de una semana usual es 4 %.
* **Si PISCO confunde semanas,** la caída verdadera tendría que ser mayor que esas cifras para verse.

## Cambios

* v12, 1 ene 2027, 10:19: el satélite, en una sola versión también para la réplica de 2026. Ya había [resultados](efectos-resultados.md); la réplica de la lluvia no se corrió.
* v11, 31 dic 2026, 19:06: versión principal sin rezagos del resultado, por la comprobación de la sección 7; el efecto más chico que se ve; provincias donde la lluvia sirve; precio como cambio desde la semana anterior; tres respuestas para 2026 (Validación); E10, calor en la costa, a pedido de quien coordina y con 2026 ya visto. Sin haber estimado nada.
* v10, 31 dic 2026, 18:46: corrige a v9. Las ciudades no dejaron de reportar tomate: cambió el nombre de la variedad. Sin haber estimado nada.
* v9, 31 dic 2026, 18:45: la brecha entre ciudades, solo con los alimentos que siguen en las 28. Sin haber estimado nada.
* v8, 31 dic 2026, 18:43: cantidad de lluvia que hace daño, por zona, y cómo se lleva a IMERG. Sin haber estimado nada.
* v7, 31 dic 2026, 18:39: E1 queda solo para papa, por una revisión que miró solo la lluvia. Sin haber estimado nada.
* v6, 31 dic 2026, 18:36: qué fuente de lluvia va en cada parte. Sin haber estimado nada.
* v5, 31 dic 2026, 18:29: revisión de Métodos. Rezagos del resultado en −7 a −10, E1 alimento por alimento, cantidad de lluvia que hace daño, E6 con piso y brecha entre ciudades, respuesta total al lado, y E9, lluvia en la ruta con el origen seco. Sin haber estimado nada.
* v4, 31 dic 2026, 18:24: cambios de Validación. E2 tiene versión principal (B), E3 es «probablemente» un techo, la réplica tiene que ganarle a «sin efecto», el cierre de 24 horas se conoce después, campañas enteras, nueva vara de las semanas previas y palabra final automática. Sin haber estimado nada.
* v3, 31 dic 2026, 18:22: se agrega cómo se comprueba el sesgo de los rezagos en temporadas cortas, a pedido de quien coordina. Sin haber estimado nada.
* v2, 31 dic 2026, 16:10: se ajusta al protocolo de Validación (episodios, vara de los placebos, 2026 entero como réplica, remuestreo por grupos). Sin haber estimado nada.
* v1, 31 dic 2026, 16:08: primera versión.
