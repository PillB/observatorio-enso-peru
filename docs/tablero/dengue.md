# Dengue por distrito: dónde mirar primero

Cada día, `python/enso/tablero/dengue.py` escribe dos listas para las cuatro semanas que vienen. Son un pronóstico propio, no un
aviso oficial, y los dos documentos lo dicen en su campo `nota`. Se ven en la subpestaña pública «Dengue por distrito» del
tablero (`/tablero/#/publico/dengue`), y una línea de «Lo que viene» las resume. Qué hay en cada parte: [La página](#la-página).

| Lista | Qué responde | Quiénes entran |
|---|---|---|
| **Más casos** (`alto`) | Donde ya hay dengue, dónde se esperan más casos | De los distritos con 10 casos o más en cuatro semanas, los 50 con más casos esperados. En semanas tranquilas son menos |
| **Puede empezar** (`entra`) | Dónde puede empezar un brote | Todos los distritos con menos de 10 casos en cuatro semanas a los que el modelo da 10 % o más de llegar a 30 en las cuatro del pronóstico |
| Otros con casos (`otros`) | ¿Y el mío? | Los demás distritos con 10 casos o más, con lo esperado y su rango |

Ningún distrito sale en dos listas. «Menos de 10 casos» cuenta los que faltan por llegar y 2 por cada semana con 1 a 4 casos, que no se dan.

Las dos primeras piden cosas distintas: en la primera hay que atender y cortar la transmisión; en la segunda todavía se puede
llegar antes. Un mapa de casos contesta la primera casi igual de bien, y la segunda, peor.

Estar fuera de las listas no es estar libre de dengue: en las pruebas, 44 de cada 100 brotes empezaron en un distrito que no
estaba en «puede empezar».

## Correrlo

```
pip install -r python/requirements.txt
cd python
python -m enso.tablero.dengue --archivo /tmp/dengue --salida /tmp/dengue/publico
```

Tarda medio minuto. En GitHub lo corre `tablero-dengue.yml`, programado a las 14:20 y a las 20:40 de Lima; del 25 al 28 de
diciembre GitHub lo empezó entre 3 y 7 horas tarde. Cada publicación del sitio copia lo último de la rama `data-dengue` en
`/tablero/dengue/lista.json` y `resumen.json`, abiertos a cualquiera.

## De dónde salen los datos

| Dato | Fuente | Cuándo se lee |
|---|---|---|
| Casos confirmados y probables por distrito y semana de este año | CDC Perú (MINSA), [Sala situacional diaria de dengue](https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=dengue) | Cada día |
| Casos por distrito y semana desde 2018 | CDC Perú (MINSA), [Observatorio de Clima y Salud](https://app7.dge.gob.pe/maps2/shiny_observatorio_web/) | Al ajustar el modelo, y en enero para cerrar el año |
| Temperatura habitual de cada semana del año | La misma página, que la saca de [ERA5-Land](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land) (Copernicus, ECMWF; licencia CC BY 4.0) | Al ajustar el modelo |
| Población, viviendas y servicio de agua | INEI, [Censos Nacionales 2025](https://redatamcpv2025.inei.gob.pe/) | Al ajustar el modelo |

- **El distrito es el lugar probable de infección**, no el de residencia ni el del hospital. Lo dice la página del Observatorio;
  la sala diaria no lo dice. Comparamos las dos: en las semanas 1 a 40 de 2026 suman 66 431 y 66 339 casos, y las
  diferencias distrito por distrito, sin restar unas con otras, suman 364. Es la misma serie.
- **No hay muertes aquí.** Las muertes por dengue del tablero salen de otra tabla del CDC ([externo](externo.md)).
- **Cada lectura se comprueba.** La suma de los distritos de cada departamento tiene que dar la tabla nacional de la misma
  sala, con 1 % de tolerancia.
- **De 1 a 4 casos no se da el número.** Es la regla del tablero para todo dato de personas, aunque la sala sí lo publique. La
  casilla se tapa antes del cálculo: el modelo recibe 2, así que tampoco se puede deducir de lo que pronostica. La semana que
  corre no se guarda: con tan pocos distritos, el total del país descubriría las casillas tapadas. Esto vale para los archivos de
  este programa: con la tabla que publica el CDC, los números de 1 a 4 se ven.
- **El periodo de la temperatura habitual no está claro.** La página dice «1981–2020» en un lugar y «2001–2020» en otro. Para el
  modelo solo cuenta si hace más o menos calor en cada época.

## Cómo se calcula

Es un modelo endémico-epidémico, la familia que usan los servicios de vigilancia
([Held y Paul](https://doi.org/10.1002/bimj.201200037)). Los casos esperados son la suma de dos partes:

1. **Lo propio.** Los casos de las últimas 2, 4 y 12 semanas, corregidos por si suben o bajan en el distrito, a su alrededor, en
   el departamento y en el país, y por la época del año.
2. **Lo que entra.** La tasa de los distritos a menos de 60 km, la de su provincia y un fondo si hubo transmisión en los cuatro
   años anteriores al último. Cuenta más donde la temperatura habitual de esas semanas favorece al zancudo.

Con esa suma y su dispersión (binomial negativa) sale la probabilidad de llegar a 30 casos. Son 19 coeficientes, guardados en
`python/enso/tablero/datos/den_modelo.json`. Ninguno se eligió a mano.

**El atraso.** Los casos de una semana siguen llegando después de que termina. Se midió con cinco cortes de la sala diaria, del
18 al 24 de diciembre de 2026:

| Días desde que terminó la semana | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 16 | 18 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Parte ya notificada | 64 % | 72 % | 79 % | 82 % | 86 % | 89 % | 93 % | 94,5 % | 95,5 % | 96 % | 96,5 % | 98 % | 100 % |

Una semana entra al cálculo desde el cuarto día, dividida por esa parte. Después de unas tres semanas los totales ya no suben:
bajan por los casos que se descartan. La semana 46 de 2026 pasó de 14 769 a 13 768 casos en ocho días, 7 % menos, y eso no se
corrige. Con otra tabla (65 % u 80 % en vez de 72 %), de los 50 primeros cambia uno como mucho, y en «puede empezar» salen 100 o
117 distritos en vez de 105. La tabla sale de una sola semana de un brote grande; la rama `data-dengue` guarda cada corte para
rehacerla.

**El periodo** son las cuatro semanas completas que siguen a la que corre: de la segunda a la quinta después de la última cerrada.

**El cambio de año.** La sala solo muestra el año en curso. En enero, las semanas de diciembre salen de lo guardado en la rama, y
desde el 16 de enero la corrida diaria baja del Observatorio el año que terminó y lo completa (25 libros; en una prueba completa
tardó 12 minutos y medio). Lo repite con cada edición nueva hasta que una sea del 16 de enero o de después, cuando ya casi no llegan
casos. Entre tanto, hasta dos semanas que nadie alcanzó a leer cerradas se estiman con las de los lados, y se avisa. Si faltan más,
no hay lista y el Observatorio se baja desde los primeros días de enero.

## Cuánto acierta

Para cada año de 2021 a 2026 se ajustó solo con lo anterior y se pronosticó cada cuatro semanas, viendo la última semana
incompleta y sin los conteos de 1 a 4: 76 fechas, 789 698 casos y 505 brotes que empezaron. Se compara con lo que cualquiera haría
sin modelo: tomar los distritos con más casos en las últimas cuatro o dos semanas. Entre paréntesis, el intervalo del 95 %.

| Lista | Modelo | Mapa de 4 semanas | Mapa de 2 semanas | Lo máximo posible |
|---|---|---|---|---|
| **Más casos:** parte de los casos del país que cayó en sus distritos | 68,1 % | 65,9 % | 67,3 % | 73,1 % |
| **Puede empezar:** parte de los brotes que empezaron en ella | 55,6 % (47,8 a 62,5) | 42,4 % (34,1 a 51,0) | 47,5 % (42,4 a 53,7) | |

- **En «más casos» la ventaja es chica:** 2,1 puntos sobre el mapa de cuatro semanas (0,6 a 3,1) y 0,8 sobre el de dos (0,1 a 1,2).
  Quien ya mira un mapa de dos semanas casi no gana con esta lista. En 2025, un año tranquilo, el de cuatro acertó un poco más. Los
  mapas y el máximo se miden con tantos distritos como tuvo la lista ese día: 50 en 57 de las 76 fechas y entre 19 y 46 en las otras 19,
  las de semanas tranquilas. En esas, la lista son todos los distritos con 10 casos o más: el modelo no elige a ninguno, y los dos
  mapas captaron algo más (67,6 y 67,1 % contra 66,8).
- **En «puede empezar» es clara contra un mapa y menor contra el otro:** 13,3 puntos (4,2 a 19,4) sobre el de cuatro semanas y 8,1
  (0,6 a 12,7) sobre el de dos. Los mapas marcan aquí el mismo número de distritos que el modelo: una mediana de 24 por fecha, entre
  0 y 111. **Esa ventaja sale de 2023 y 2024, los años de brotes grandes.** En los otros cuatro no hubo una diferencia clara con el
  mapa de dos semanas: 120 brotes contra 118, de 233 (0,9 puntos, de −4,6 a 4,1). En 2021 y 2025 la lista encontró uno y dos menos.
- **La regla del tablero ayuda un poco a esa cifra.** De los 505 inicios, 72 fueron en distritos que ya tenían 10 casos o más, repartidos
  en semanas de 1 a 4 que aquí cuentan 2. Sin ellos, la lista encontró 50,6 % (219 de 433) y los mapas, 33,3 y 40,2 %.
- **Una marca no es una certeza.** De cada 100 marcados, un brote empezó en 14 (8 a 21). La probabilidad del modelo se pasa; por eso
  el documento da lo que pasó de verdad con los marcados así:

  | Probabilidad del modelo | Distritos marcados | Empezó un brote | De cada 100 |
  |---|---|---|---|
  | 10 a 20 % | 1 479 | 143 | 10 (5 a 15) |
  | 20 a 30 % | 387 | 89 | 23 (13 a 33) |
  | 30 % o más | 171 | 49 | 29 (11 a 43) |

- **El número esperado es grueso.** Con 300 o más casos esperados, 8 de cada 10 veces hubo entre la mitad y 2,25 veces lo dicho. Por
  eso cada número va con su rango. Cuando el rango de un año se saca de los otros, lo ocurrido cae dentro 76 a 79 de cada 100 veces; con
  menos de 10 casos esperados, 87: el rango empieza en cero, y en 11 de cada 100 no hubo ninguno.
- **Como pronóstico entero, su error es 23 % menor** (14 a 32) que el de repetir las últimas cuatro semanas con su propia
  incertidumbre. Ganó los seis años, en 2026 por 8 %. La medida es el error ponderado de intervalos en escala logarítmica
  ([Bracher y otros](https://doi.org/10.1371/journal.pcbi.1008618), [Bosse y otros](https://doi.org/10.1371/journal.pcbi.1011393)).
- **Con el brote creciendo rápido se queda corto.** En una prueba con los casos hasta el 14 de noviembre de 2026, y ajustado sin
  nada de 2026, el modelo esperaba 10 997 casos en la provincia de Lima y hubo 18 568. Aun así, sus 50 primeros captaron 63,7 %
  de los casos del país, contra 56,6 y 60,1 % de los mapas, y «puede empezar» encontró 43 de 54 inicios con 85 distritos, contra 34 y
  37. Por eso el total del país no es la suma de los distritos: lo da una regla aparte ([abajo](#la-proyección-del-país)).
- **No se dice si un distrito sube o baja.** Se probó: en 2026, de 171 veces que decía «baja», acertó en 43 de cada 100.

Año por año. En «puede empezar», cuántos brotes encontró cada lista, todas con el mismo número de distritos:

| Año | Fechas | Casos | Más casos: modelo | Mapa de 4 y de 2 semanas | Brotes que empezaron | Distritos marcados | Encontró el modelo | El mapa de 4 y el de 2 semanas |
|---|---|---|---|---|---|---|---|---|
| 2021 | 13 | 43 882 | 68,7 % | 68,3 y 68,6 % | 64 | 250 | 28 | 25 y 29 |
| 2022 | 13 | 64 708 | 69,4 % | 68,7 y 69,3 % | 72 | 270 | 32 | 30 y 31 |
| 2023 | 13 | 256 600 | 67,5 % | 65,1 y 66,4 % | 158 | 371 | 83 | 44 y 62 |
| 2024 | 13 | 268 332 | 67,8 % | 64,4 y 67,0 % | 114 | 471 | 78 | 62 y 60 |
| 2025 | 13 | 33 221 | 70,7 % | 71,0 y 70,3 % | 16 | 383 | 10 | 11 y 12 |
| 2026 | 11 | 122 955 | 68,3 % | 67,3 y 67,6 % | 81 | 292 | 50 | 42 y 46 |

Los intervalos salen de remuestrear fechas enteras en bloques de seis, porque los distritos de una misma fecha no son
independientes. Hay tres razones para esperar algo menos en la realidad: las pruebas usan los casos ya corregidos y simulan el
atraso; la forma del modelo se eligió mirando esos mismos años; y seis años son pocos. Por eso existe el registro que sigue.

### La proyección del país

`pais.proyeccion` da cuántos casos se notificarían en todo el país en las cuatro semanas del pronóstico, con su rango. Es una estimación de este sitio, **no un
pronóstico oficial**. Si un día no se puede dar, `pais.sinProyeccion` dice por qué.

La regla ([`den_pais.py`](../../python/enso/tablero/den_pais.py)) parte de la última semana cerrada y promedia dos cambios: el habitual de esa época, que es la
mediana de las temporadas anteriores, y el de las dos últimas semanas, que cada semana pesa 0,7 de la anterior.

«Esa época» es la misma fecha de cada año: se toma el domingo más cercano, a cuatro días o menos. No se cuentan 52 semanas por año, porque son 364 días y a los
26 años la comparación quedaría un mes corrida. Tampoco se usan números de semana, así que la semana 53 y los años bisiestos no necesitan un trato aparte.

Se comparó con otras siete en 331 fechas de 10 temporadas, de 2015 a 2026. Cada fecha usa solo lo que se sabía antes, con un atraso simulado como el de la sala.
La medida es el mismo error de intervalos en escala logarítmica de arriba, y cada temporada pesa igual:

| Regla | Error frente a «sigue igual», primer mes | Ancho del rango | Segundo mes |
|---|---|---|---|
| **La que se usa** | 0,81 | 4,7 | 0,80 |
| Solo lo habitual de la época | 0,82 | 4,6 | 0,78 |
| El ritmo de 2 semanas, apagándose | 0,90 | 4,6 | 0,92 |
| El ritmo de 4 semanas, apagándose | 0,92 | 5,6 | 0,94 |
| «Sigue igual» | 1,00 | 5,6 | 1,00 |
| Sigue el ritmo de 4 semanas | 1,12 | 9,4 | 1,23 |
| Sigue el ritmo de 2 semanas | 1,14 | 6,2 | 1,27 |
| Sigue el ritmo de 8 semanas (noviembre y diciembre) | 1,21 | 12,8 | 1,34 |

- **La que se usa gana por muy poco** a mirar solo lo habitual de la época. Mirar además las dos últimas semanas casi no mejora el promedio.
- **Prolongar el crecimiento reciente falla más que suponer que nada cambia.** Las curvas doblan, y ninguna ventana corta dice cuándo.
- **Hay un mes y no dos.** El rango del primero, con el margen que se publica, va de casi la mitad a casi el doble (3,6 veces de punta a punta). El del segundo sería de 9,7 veces: no
  sirve para decidir. Se publica un bloque solo si mejora a «sigue igual» en 10 % o más, si el rango acierta 7 de cada 10 veces y si no pasa de 5 veces.
- **El rango acertó 80 de cada 100 fechas** en temporadas que no se usaron para calcularlo.
- **Elegir la regla con lo que se sabía cada año** da casi lo mismo: 0,82, y siempre salió la misma en el primer mes. En el segundo, que no se da, siempre salió «solo lo habitual de la época».
- **Se quedó corta** en octubre y noviembre de 2026. Con más casos por semana que en toda la historia, `sinPrecedente` lo dice.
- **No se da** con menos de 500 casos por semana, ni si la fuente no trae las semanas que la regla usa, ni si dejaron de venir lugares que sumaban 5 % o más del país:
  sin Lima, los casos esperados bajarían un tercio. Si alguien [comprobó](../operaciones.md) que esos lugares de verdad no traen casos, se da.

En el Tablero está en la ventana de los casos de dengue, con un botón para verla o no que cada navegador recuerda
([`proyeccion-dengue.js`](../../public/assets/js/tablero/proyeccion-dengue.js)). Va primero el rango. Con diez días sin corte nuevo o con sus semanas ya pasadas, la
ventana lo dice en vez de la cifra.

Se sella con la lista de cada semana y se comprueba igual que ella. Si en las últimas doce semanas comprobadas acierta menos de 65 de cada 100, sale `den-proyeccion-fuera`.

Los casos por semana de 2000 a 2025 son una adaptación de [OpenDengue](https://doi.org/10.1038/s41597-024-03120-7) y siguen con su licencia, CC BY-SA 4.0. Los de 2026 son de la sala del CDC.

### Lo dicho contra lo que pasó

La primera lista de cada semana se sella en `emitidos/AAAA-SS.json` y no se vuelve a escribir. Dos semanas después de que
termina su periodo se compara con los casos: cuántos captó «más casos», cuántos de los brotes que empezaron estaban en
«puede empezar», lo mismo con los dos mapas de ese día y si el rango se cumplió. Sale en `acierto.vivo`. La primera comprobación será
posible desde el 6 de febrero de 2027. Si 90 días después del periodo falta una de sus semanas, la lista se cuenta como perdida.

Con seis semanas comprobadas se empieza a juzgar, y se miran las últimas doce del modelo en uso. Se abre una incidencia si capta 2
puntos menos de casos que el mejor de los dos mapas, si encuentra 5 puntos menos de brotes o si lo ocurrido cayó dentro del rango
menos de 65 de cada 100 veces. En la prueba hacia atrás, con los mapas que guarda este registro, la primera alarma no habría sonado en
ninguno de 74 tramos de doce semanas ni de 75 de unas seis; la segunda, en 0 de 20 y en 1 de 14. La segunda espera a que haya unos 30
brotes (80 contando los repetidos: cada uno sale en 2,5 listas en promedio), porque con menos, uno o dos lo cambian todo.

**Los dos mapas de este registro ven algo menos que uno de verdad:** cuentan 2 por cada semana con 1 a 4 casos, como el modelo, porque
guardar su lista con los conteos completos dejaría deducir algunos. En la prueba hacia atrás, donde sí los ven, encuentran 1,2 puntos más
de los inicios (el de cuatro semanas) y 2,4 más (el de dos). Hay que restarle eso a la ventaja que salga aquí, y la página lo dice. Contra esos mapas, la
primera alarma habría sonado en 4 de los 74 tramos y en 6 de los 75. Y en las semanas con menos de 50 distritos en «más casos», el mapa
de cuatro semanas del registro es la misma lista: ahí no compara nada. Fuera de esas semanas, que la primera alarma no suene dice que el
modelo no se dañó, no que le gane a un mapa: con el orden del modelo cambiado al azar o puesto al revés, habría sonado en 62 de los 74
tramos y en 59 de los 75.

**Límite de esa medida.** Si alguien fumiga donde la lista dice, habrá menos casos ahí y parecerá que la lista falló. Para saberlo
hace falta anotar qué se hizo en cada distrito, y ese registro no existe.

## Qué se probó y se descartó

Con 155 fechas de 2015 a 2026 y 679 brotes que empezaron, y cada año pronosticado solo con lo anterior. Son las pruebas con que se
eligió la ruta, antes de tapar los conteos de 1 a 4; por eso sus cifras no son las de arriba. No se pueden rehacer con lo que hay en
este repositorio: los casos hasta 2017 salieron de una
[copia pública](https://github.com/MartinZapanaBerrospi/dengue-peru-analytics) de los datos abiertos del CDC, y el código de las rutas
descartadas no se guardó. Sí se puede rehacer lo que imprime `tools.dengue_entrena`: las dos tablas de «Cuánto acierta», la de cada 100
marcados, los rangos y el error, con sus intervalos. No están en esa herramienta la prueba de noviembre de 2026, las alarmas de los tramos
de semanas, los 72 inicios que ya tenían casos ni lo de «baja».

| Ruta | 50 primeros: casos | 50 primeros: brotes | Qué se decidió |
|---|---|---|---|
| Índice compuesto con pesos fijos (casos, agua, pobreza, clima) | 3,9 % | 14,2 % | Descartado: casi no acierta |
| Mapa de casos de cuatro semanas | 69,9 % | 57,6 % | La vara que hay que ganar |
| Mapa de casos de dos semanas | 71,1 % | 59,2 % | La vara más difícil |
| Modelo de teoría, versión básica | 71,7 % | 64,2 % | Punto de partida |
| Modelo de teoría con el efecto de la temperatura | 72,5 % | 66,3 % | **Elegido** |
| … con el agua del censo | 72,4 % | 66,3 % | No mejora el orden |
| … con la lluvia y la temperatura de esas semanas | 72,5 % | 65,8 % | No mejora, y su signo cambia de un año a otro |
| Árboles de decisión, solo casos | 72,2 % | 68,5 % | 2 puntos más en brotes, sin poder explicar cada distrito |
| Árboles de decisión con clima | 72,2 % | 71,1 % | 5 puntos más en brotes, igual |

- **Los cortes de agua de la SUNASS** (76 mil desde 2020) tampoco se asociaron con más dengue en las semanas siguientes: −0,02
  (entre −0,08 y 0,04). No prueba que no influyan. Los estudios que lo ven hablan de meses, y el registro no trae todos los
  cortes.
- **Que el agua no ordene no quiere decir que no importe.** El agua guardada es donde se cría el zancudo. Cada distrito dice
  cuántas viviendas tienen que guardarla (sin red ni pilón, con cisterna, sin servicio diario o con seis horas o menos), para
  saber qué revisar ahí. Quien usa un pilón público se dice aparte.
- Otros encontraron algo parecido. En [Singapur](https://pmc.ncbi.nlm.nih.gov/articles/PMC6091171/), con 315 barrios, el clima casi
  no sumó una vez conocidos los casos. En la [costa norte del Perú](https://pmc.ncbi.nlm.nih.gov/articles/PMC12588092/), modelar
  ayudó poco con los casos y más con los inicios, aunque con unos 11 inicios la prueba es corta. En
  [más de 180 lugares](https://medrxiv.org/content/10.1101/2024.10.22.24315925.full.pdf) casi ningún modelo por separado y sin
  ajustar ganó a repetir el último dato; los conjuntos de modelos, sí.

## Lo que no hace

- **No está probado que ordenar distritos evite casos o muertes.** No encontramos ningún estudio que lo muestre. Lo probado es
  dónde caen los casos.
- **No reemplaza las alertas del CDC Perú.** La única lista oficial por distrito que encontramos es la de la
  [alerta 001-2026](https://epipublic.dge.gob.pe/uploads/alertas/alertas_20261_09_145341.pdf), del 9 de enero: nombra 33 distritos con
  casos en aumento. En las semanas siguientes captaron 64 % de los casos; los 31 que habría tenido esta lista, 69 %, lo mismo que los 31 primeros de un mapa de cuatro semanas. Es
  una sola fecha, con pocos casos (1 835 en el país), y aquella lista no buscaba ordenar por número de casos.
- **No dice cuándo ni dónde dentro del distrito.** La fuente no baja de distrito.
- **No mide gravedad, camas ni capacidad de respuesta.**
- **No conoce lo que se hizo:** fumigación, vacunas o recojo de recipientes.
- **No ha visto un año como este.** Cuando los casos superan lo que hubo desde 2018, el modelo extrapola.
- **La probabilidad favorece algo a los distritos con más gente,** porque llegar a 30 casos es más fácil con más personas.
- **No reemplaza a otros puntajes.** Un puntaje por departamento que mezcla peligro, daños y capacidad contesta otra pregunta. Si
  los dos salen juntos, cada uno dice qué ordena.

## La página

Es pública: sale de datos que el CDC ya publica por distrito. Tiene tres partes, cada una con su dirección. El departamento elegido
va al final (`#/publico/dengue/puede-empezar/20`), para guardarla o enviarla.

| Dirección (`/tablero/…`) | Qué muestra |
|---|---|
| `#/publico/dengue` | «Más casos esperados»: el mapa y la tabla, con el rango, lo notificado y qué revisar del agua en cada distrito |
| `#/publico/dengue/puede-empezar` | «Puede empezar un brote»: en cuántos de cada 100 distritos marcados así empezó de verdad, y por qué está cada uno |
| `#/publico/dengue/aciertos` | «¿Cuánto acierta?»: la prueba con los años pasados y, desde que haya listas comprobadas, lo dicho contra lo que pasó |

- **El mapa y la tabla son lo mismo.** Tocar un círculo lleva a su fila, y tocar una fila marca su círculo. Al elegir un
  departamento, el mapa se acerca y la tabla se queda con los suyos; debajo salen los otros distritos con 10 casos o más, para quien
  busca uno que no está en la lista.
- **Los que no están en la lista que se ve, pero tienen 10 casos o más, van en gris** en su mapa. En «Puede empezar» eso incluye a los de
  «Más casos»: en blanco se leerían como sin dengue.
- **El número del círculo que se toca con el puntero sale en un renglón fijo**, sobre el mapa, para no tapar a los vecinos.
- **Por habitante** ordena por los casos esperados entre la población, y solo a los de la lista: fuera de ella puede haber otros con un
  número mayor. Ese orden no se probó aparte: lo probado son los casos esperados.
- **El área del círculo dice cuánto**, no el color. Lima y Callao van en su propio mapa: a la escala del país sus distritos se tapan.
- **«Puede empezar» no muestra la probabilidad del modelo**, que se pasa, sino en cuántos de cada 100 marcados así empezó un brote.
- **La lista vencida no se esconde:** si el corte tiene más de 10 días o el periodo ya pasó, lo primero que se lee es que no sirve
  para decidir hoy, en las tres partes y también si la pestaña quedó abierta. La línea de «Lo que viene» dice entonces «Sin dato al día».
- **La línea de «Lo que viene»** nombra el primer distrito y cuántos hay en cada lista. Con las sedes cargadas, dice cuántas están
  en esos distritos: la cuenta se hace en el navegador y no sale de ahí. Si la lista trae un aviso, la línea dice «ver aviso» y no nombra
  a ningún distrito.
- **«Brote» es una medida de esta página:** llegar a 30 casos o más en cuatro semanas donde había menos de 10. El MINSA no pone esa
  cifra: «incremento o aparición inusual de casos de una enfermedad en un área geográfica delimitada, durante un periodo de tiempo y que
  afecta a un número determinado de personas» ([NTS 230-MINSA/CDC-2025, numeral
  5.1.5](https://cdn.www.gob.pe/uploads/document/file/8371925/6965655-nts-n-230-minsa-cdc-2025.pdf), vigente desde julio de 2025).
- **Si algo no llega, lo demás sigue:** sin el mapa queda la tabla, y sin los límites de un departamento quedan sus círculos. En
  los dos casos se dice qué faltó.

Los límites de los distritos (`public/assets/distritos/`, un archivo por departamento) se arman con
`python -m tools.build_distritos_mapa` desde los del INDECI que ya usa el sitio. Solo se piden los del departamento que se elige y
los de Lima y Callao.

## Cuando algo falla

Si la sala no responde o su lectura no es creíble, la corrida falla y no toca la lista: quedan la anterior y su fecha. Si la lista nueva
no cumple su contrato, se deshace todo lo de esa lectura: no se guarda ni se sella nada que nadie vio. La incidencia «La lista de dengue
por distrito necesita revisión» se abre en cuatro casos: un corte de más de 7 días, un código marcado con «sí», una corrida que falló
por algo que no es la fuente, o un sitio que lleva más de 36 horas sin recoger la lista nueva. Si ya está abierta y aparece otro motivo,
lo comenta. La cierra la siguiente corrida que termina bien y sin motivos. Los avisos que nacen al comparar un corte con el anterior
(`den-cambio-grande`, `den-total-baja`, `den-borrado` y parte de `den-salto`) duran siete días; el de un departamento o una provincia que falta, hasta que vuelva. Qué hacer con cada uno: [operaciones](../operaciones.md#dengue-por-distrito).

| Código | Qué pasó | ¿Incidencia? |
|---|---|---|
| `den-sala-caida` | La sala no respondió, cambió o llegó incompleta. También si cuadra y no puede ser: tiene más del 1 % de sus casos en semanas que no habían empezado el día de su corte, o todas las casillas son múltiplos de un mismo número. No se escribe nada | Tras 7 días |
| `den-lectura-rechazada` | Llegó entera, pero no es creíble. No se escribe nada. Una semana ya cerrada que creció más de lo que explica el atraso, un total que bajó más de 20 %, las semanas corridas un lugar, más del 30 % de los casos en otro distrito o semana, o una semana que antes venía bien y ahora no puede ser (cero casos en el país, o los mismos que la anterior en todos los distritos) se aceptan si tres cortes distintos lo repiten: los mismos totales, con 5 % de diferencia o menos, y siete de cada diez de los 50 distritos con más casos. La misma tabla con otra fecha no cuenta como otro corte. Un corte más viejo que el ya guardado, uno con fecha futura, uno con menos semanas, o uno en que la que no puede ser es la última semana que se usa, no se acepta nunca | Tras 7 días |
| `den-sin-anio-anterior` | Es enero y faltan más de dos semanas de diciembre: el archivo del año anterior no está o quedó corto. No se escribe nada hasta que el Observatorio lo complete | Tras 7 días |
| `den-cambio-grande` | Tres cortes repitieron un cambio grande y se aceptó | Sí |
| `den-total-baja` | Las semanas ya cerradas bajaron entre 3 y 20 %. Se usa, y se dice | No |
| `den-salto` | Un distrito tiene 100 casos o más en una de las dos últimas semanas, cinco veces los de cualquiera de las cuatro anteriores: pasó 3 veces en 455 semanas desde 2018. O de un corte al siguiente tiene el doble o más de casos en las mismas doce semanas o en las cuatro últimas, con 100 o más de diferencia, o en las dos últimas, con 500 o más. En enero, mientras el año tenga menos de cuatro semanas, se piden 500 en todas. Puede ser una carga de casos atrasados. Cuántas veces avisará sin motivo no se sabe hasta tener meses de cortes: entre dos lecturas del CDC de diciembre, a ocho días, no avisó ninguna, pero los límites de 200 y 500 se eligieron con esas mismas dos lecturas, y el mayor aumento sin aviso fue de 492 | Sí |
| `den-borrado` | De un corte al siguiente, un distrito quedó con la mitad o menos de sus casos en las mismas doce semanas o en las cuatro últimas, y son 100 o más, o en las dos últimas, y son 200 o más. En enero, mientras el año tenga menos de cuatro semanas, se piden 200 en todas. Puede ser una corrección o un error: que salga de la lista no quiere decir que el brote terminó. También si un departamento o una provincia, con 40 casos o más en esas doce semanas, queda en menos de la cuarta parte; si un departamento tenía 10 o más en el año y ya no trae ninguno; o si, en las tres primeras semanas del año, no trae ninguno un lugar del que se esperaban 20 o más, al paso de las cuatro últimas del año anterior, o si en la primera, que se mira hasta que haya cuatro, trae menos de la mitad de los que se esperaban, y eran 40 o más: los de la última semana de diciembre que se leyó, multiplicados por lo que cambió desde entonces el departamento del medio entre los demás. Ese aviso sale hasta que el lugar traiga la mitad o más de lo que traía en esas mismas semanas el último corte que lo tenía completo, 84 días a lo más. Si cambió el año, se le pide la mitad del paso de sus cuatro últimas semanas, multiplicado por lo que cambió desde entonces el departamento del medio entre los demás; el aviso dice con qué se compara, o que todavía no hay una semana cerrada con que saberlo. No se dice de un lugar que alguien ya comprobó (`comprobados.json`), hasta que vuelva y falte otra vez, o hasta que en las primeras semanas de enero pasen los 84 días y el año cerrado sí tenga sus casos: ahí la cuenta empieza otra vez, con fecha nueva | Sí |
| `den-doble` | Todas las cifras de 5 casos o más de un departamento o una provincia son múltiplos de un mismo número, en ocho casillas o más. La sala se pide departamento por departamento, y uno solo puede venir contado varias veces. Las casillas de 1 a 4, que no se publican, no se miran: el aviso diría cuánto vale cada una. Desde 2018 no pasó nunca | Sí |
| `den-semana-futura` | La fuente trae unos pocos casos, hasta el 1 %, en semanas que no habían empezado. No se cuentan | No |
| `den-corte-repetido` | La sala cambió la fecha de su corte y sus casos son los mismos, distrito por distrito. La lista sigue con la fecha de antes: con la nueva daría por llegados los casos que faltan, y bajaría sin que nada haya cambiado | Tras 7 días |
| `den-pais-salta` | El total del país cambió entre dos semanas seguidas más de 1,8 veces, hacia arriba o hacia abajo (2,4 si en medio hay una que no se leyó; 3,5 si hay dos). Desde 2018 lo más que cambió fue 1,7, 2,3 y 3,3 veces. Sirve sobre todo en enero, cuando no hay un corte del mismo año con qué comparar. Se mide con los casos que se estiman, y si los feriados atrasan la notificación más que de costumbre puede salir sin que la fuente esté mal. La lista sale igual, con el aviso | Sí |
| `den-silencio` | Un departamento con 100 casos o más bajó a menos de la mitad de una semana a otra, aunque en medio haya una que no se leyó, y no se ha recuperado, o tenía 40 o más en cuatro semanas y ya no trae ninguno. Se avisa hasta cuatro semanas. Puede faltar notificación o puede ser un brote que termina: la historia no los distingue. De 2018 a 2026 habría salido en 43 de 456 semanas, con todas leídas. Con una sin leer en medio, como en enero, no habría salido en ninguno de 21 casos, pero con semanas que ya tenían todo: si los feriados atrasan la notificación, puede salir sin que falte nada ([cuánto](#si-la-fuente-cambia-y-sigue-cuadrando)). Un departamento con `den-borrado` no lleva además este aviso | No |
| `den-suma` | Los distritos de un departamento no suman lo que dice la tabla nacional | No |
| `den-sin-codigo` | Un distrito de la sala no está en la lista de distritos. Sus casos no se cuentan. Se nombran los diez con más casos, y de los demás se dice cuántos son. Si juntos pasan del 1 % de los casos, la lectura se rechaza | Sí |
| `den-semana-hueco` | Una o dos semanas de las doce que mira el modelo no se pudieron leer cerradas o no pueden ser, y se estimaron con las de al lado. Con más de dos no sale lista | No |
| `den-semana-vieja` | El corte es nuevo, pero la última semana que entra al cálculo terminó hace más de 10 días. Se espera del 6 al 12 de enero: la sala ya no muestra diciembre y la primera semana del año aún no tiene cuatro días de cerrada | No |
| `den-corte-viejo` | La sala lleva más de 5 días sin un corte nuevo | Tras 7 días |
| `den-anio-sin-cerrar` | Pasaron más de 35 días del fin de año y no se pudo completar con el Observatorio: las listas de diciembre no se pueden comprobar hasta que se complete, y se pierden 90 días después de su periodo | Sí |
| `den-modelo-viejo` | El modelo se ajustó hace más de 400 días | Sí |
| `den-peor-que-el-mapa` | Un mapa de casos acertó más, en casos o en brotes, en las últimas semanas comprobadas | Sí |
| `den-fuera-de-rango` | Lo que pasó cayó fuera del rango mucho más de lo previsto | Sí |
| `den-proyeccion-fuera` | Los casos del país cayeron fuera del rango de su proyección en más de un tercio de las últimas semanas comprobadas | Sí |
| `den-proyeccion-vieja` | La prueba de la proyección del país tiene más de 400 días | Sí |
| `den-sin-proyeccion` | Hoy no hay proyección del país, y dice por qué. Con pocos casos en el país no es un aviso: se dice en su lugar | No |
| `den-cierre-caido` | Solo en el registro: el Observatorio no respondió al cerrar el año, y se reintenta en la corrida siguiente; o sus libros llegaron enteros y no sirven, y se espera a su edición siguiente. La lista sale igual | Con `den-anio-sin-cerrar` |
| `den-comprobado` | Solo en el registro: una línea por cada marca de `comprobados.json`, con el nombre del lugar y si calla un aviso. Si no calla nada, dice por qué: ese lugar no falta, o la fecha del aviso es otra, y cuál | No |
| `den-comprobados-ilegible` | Solo en el registro: `comprobados.json` está mal escrito y no se usa. Dice qué falló y cómo se escribe. La lista sale igual, con todos sus avisos | No |
| `den-sin-copia` | Solo en el registro de `observatory.yml`: la publicación salió sin recoger la lista | Tras 36 horas |

### Si la fuente cambia y sigue cuadrando

`python -m tools.deriva_dengue --show` toma la lectura de muestra, la cambia de 324 maneras y dice qué pasa con la lista: se rechaza o avisa, queda
igual, o cambia sin que nadie se entere. Prueba un día de diciembre, tres de enero (el 14, cuando la primera semana del año entra al cálculo; el 22,
con un corte del año ya guardado; y el 28, si la sala no se pudo leer desde diciembre) y el cierre del año con el Observatorio. Corre dos veces con cada
cambio, como el robot en un día, y se queda con la que menos avisa: la primera corrida guarda lo que leyó, y la segunda ya compara con eso. Lo que pasa si
el cambio dura semanas está en las pruebas, no aquí. Corre con las demás pruebas y falla si algo cambia en silencio y no está en su lista de
excepciones, si una excepción sobra, o si mueve más distritos de los que se aceptaron.

Antes de estas comprobaciones, 164 de los 324 cambiaban la lista sin aviso: 144 eran un departamento o una provincia que falta o que cuenta doble.
Quedan 22:

* **Uno mueve muchos distritos**: el 14 de enero, la fuente numera las semanas corridas un lugar **y** le falta la última. Los números son creíbles y no hay
  con qué compararlos: el país casi no cambia y en «más casos» cambian 4 o 5 de los 50 primeros, pero **de «puede empezar» sale la mitad de los distritos**
  (54 de 106) y entran otros 27. Se vería comparándola a mano con otra fuente. El 28 de enero el mismo cambio ya no pasa callado, pero casi: salen tres avisos
  de provincias a las que les faltan casos, y ninguno dice lo que de verdad pasa.
* **21 son departamentos con pocos casos** que faltan (6) o cuentan doble (15): Ayacucho, Puno, Apurímac y Huancavelica, casi siempre en enero, y Madre de
  Dios, Pasco y Arequipa, que el 14 de enero cuentan doble sin que se note. Eso no se distingue de una semana tranquila o de una mala. En cada uno entran o
  salen de la lista tres distritos o menos. Siete de los 21 se veían mirando también las casillas de 1 a 4, y se dejaron de ver para no descubrirlas.

Eso es lo que se probó, no todo lo que puede pasar. Lo que se sabe que se ve a medias (`python -m tools.deriva_dengue --a-medias`), con cada uno de los
23 departamentos de la muestra, y a cuántos distritos mueve el peor:

| Pasa sin aviso | Diciembre | 14 de enero | 22 de enero | 28 de enero, sin leer desde diciembre |
|---|---|---|---|---|
| Un departamento que trae un quinto de sus casos | 5 de 23, 3 distritos | 5 de 23, 5 distritos | 3 de 23, 3 distritos | 4 de 23, 2 distritos |
| Uno que trae un tercio | 5 de 23, 3 distritos | 7 de 23, 6 distritos | 3 de 23, 3 distritos | 4 de 23, 2 distritos |
| Uno que cuenta doble, menos en una casilla | 6 de 23, 7 distritos | 15 de 23, 12 distritos | 10 de 23, 12 distritos | 9 de 23, 8 distritos |

Con un quinto solo pasan los que tienen pocos casos. Con un tercio pasan además Ica y Cusco el 14 de enero: ahí los casos crecieron casi el doble que en el
departamento del medio, y un tercio de los suyos parece más de la mitad de lo que tocaba. **El que cuenta doble no se puede ver mejor en enero**: en esa misma lectura,
sin que nada esté mal, tres departamentos traen entre 1,7 y 1,9 veces lo que tocaba.
Tampoco se avisa de un distrito suelto que falta y tenía menos de 100 casos en las doce semanas, ni de uno de cualquier tamaño que falta desde el primer
día del año.

Lo que ve el salto del país, si la fuente cambia de una semana a otra, en las semanas de 2018 a 2026 con 100 casos o más:

| La fuente cuenta | En dos semanas seguidas | Con una sin leer en medio, como a mediados de enero |
|---|---|---|
| El triple | 438 de 439 | 342 de 438 |
| Un tercio | 439 de 439 | 391 de 438 |
| El doble | 284 de 439 | 102 de 438 |
| La mitad | 384 de 439 | 160 de 438 |
| Los casos acumulados desde la anterior | 392 de 439 | 88 de 438 |

El doble y el triple los ve además la comprobación de los múltiplos, si toda la tabla viene así.

Los límites se midieron con la historia: `python -m tools.deriva_dengue --umbrales /tmp/dengue` (con los libros del Observatorio, abajo) pasa por las
semanas de 2018 a 2026 los mismos avisos de cada día, cuenta cuántas veces habrían salido y da la tabla de arriba. Lo que hay que saber de esas cuentas:

* **El límite del salto del país se escogió con esas mismas semanas**, y por eso con ellas no avisa ni una vez. Si se deja fuera un año, se saca el límite de
  los demás con el mismo margen y se prueba en ese año, habría avisado sin motivo en 1 de 439 semanas seguidas, en 0 de 438 con una sin leer en medio y en
  2 de 437 con dos.
* **Esa historia ya tiene todos sus casos.** Si a la primera semana de enero, por los feriados, le llegara el 70 % de lo que se supone, el salto del país
  habría avisado sin motivo en 1 de 8 cambios de año; con la mitad, en 3. Nadie ha medido cuánto llega de verdad, y por eso avisa y no detiene la lista.
* **Con `den-silencio` pasa lo mismo.** Si además la última semana del año no se alcanzó a leer, no habría salido en ninguno de los 21 departamentos con 100
  casos o más en un cambio de año. Con el 80 % de lo que se supone, en 3 de esos 21; con el 70 %, en 6; con la mitad, en 10.
* **Que un lugar no traiga ningún caso desde enero** no habría parecido nunca: 0 de 230 veces en los departamentos y 0 de 426 en las provincias, con una, dos o tres
  semanas de cada año desde 2019.
* **A quién le faltan casos en la primera semana del año.** Se compara con lo que traía la última de diciembre que se leyó, multiplicado por lo que cambió desde
  entonces el departamento del medio entre los demás. En los ocho cambios de año desde 2019, de los que esperaban 40 casos o más:

  | | Con la última semana de diciembre leída | Si no se alcanzó a leer, como se espera en 2027 |
  |---|---|---|
  | Departamentos que traen un tercio, y se nota | 41 de 48 | 37 de 48 |
  | Que traen un quinto, y se nota | 46 de 48 | 45 de 48 |
  | **Completos, y se dice que les faltan casos** | 1 de 48 | 5 de 48 |
  | Provincias que traen un tercio, y se nota | 52 de 53 | 48 de 53 |
  | Que traen un quinto, y se nota | 53 de 53 | 52 de 53 |
  | **Completas, y se dice que les faltan casos** | 4 de 53 | 6 de 53 |

  Son semanas que ya tenían todos sus casos. **Las de verdad llegan a medias, y no en todas partes igual**: en la lectura de muestra, puesta como la primera de enero,
  La Libertad y Lambayeque traen el 60 y el 53 % de lo que tocaría, y la semana siguiente el 97 y el 84 %. Por eso el límite no puede ser más alto, y en esa primera lectura
  salen sin motivo dos provincias, Lambayeque y Ucayali (Loreto), que a la semana ya no salen. Un aviso sin motivo sigue
  mientras a la primera semana no le llegue la mitad de lo que se esperaba; con cuatro semanas del año, se va si todas juntas la traen. Si sus casos de verdad bajaron, sale hasta 84 días o hasta
  que alguien lo anote.

  Son 48 departamentos y ocho eneros, y con esos mismos se escogió con quién comparar. Escogiéndolo con siete y probando en el octavo, sale lo mismo con la última semana leída; sin leerla, a los
  departamentos les ganaría por poco la suma de los demás (nota 38, y 4 avisos sin motivo). Con tan pocos, 5 de 48 puede ser entre el 3 y el 23 %. **Por enero, fueron de ninguno a cuatro lugares
  avisados sin motivo**, contando departamentos y provincias.
* `den-doble` no habría salido en ninguna de 6 083 tablas de un departamento ni de 14 727 de una provincia con ocho casillas o más de 5 casos.
* **Cuándo se da por vuelto un lugar que faltaba**, la mitad: en el mismo año no se midió, porque harían falta meses de cortes guardados, y hay uno. Al
  cambiar el año ya no están esas semanas, y se le pide la mitad de lo que traía por semana en las cuatro últimas, **multiplicado por lo que cambiaron los
  demás departamentos**: la mediana de los que traían 40 casos o más en esas cuatro semanas y no les falta nada. Si en todas partes hay el doble, se le pide
  el doble. Eso sí se midió, en los ocho cambios de año desde 2019, con los lugares que tenían 40 casos o más en las doce últimas semanas, y **se equivoca hacia
  los dos lados**:

  | Con estas semanas del año nuevo | 1 | 2 | 4 | 8 |
  |---|---|---|---|---|
  | Un departamento que volvió completo y se sigue diciendo que falta | 15 de 104 | 7 de 104 | 6 de 104 | 6 de 104 |
  | Uno que trae la quinta parte y ya no se dice | 14 de 104 | 15 de 104 | 17 de 104 | **24 de 104** |
  | El mismo, si además el departamento con más casos trae la cuarta parte sin que se note | 18 de 104 | 21 de 104 | 23 de 104 | **30 de 104** |
  | Una provincia completa que se sigue diciendo | 42 de 243 | 25 de 243 | 23 de 243 | 19 de 243 |
  | Una con la quinta parte que ya no se dice | 31 de 243 | 42 de 243 | 48 de 243 | 61 de 243 |

  Son ocho cambios de año, no 104 casos aparte, y la regla se escogió con ellos mismos: 9 de los 15 de la primera semana son de 2024 y 2025, y en 2019
  y 2020, cuando pocos departamentos tenían casos, mirar solo a ese lugar perdía menos. Si por los feriados a la primera semana le llegara, en todo el
  país, el 80, el 70 o la mitad de los casos que se suponen, se seguirían diciendo 14, 11 y 8 departamentos completos; si a unos les llegara más que a
  otros, más (unos 18, entre 12 y 25 según el sorteo, con partes al azar del 30 al 100 %; se contó aparte y no lo imprime ninguna orden). El que no
  trae ningún caso se dice hasta los 84 días, salvo que tampoco tuviera ninguno en las cuatro últimas semanas del año: a ese no se le espera nada. Si
  a la mitad o más de los demás les falta algo y nadie lo ha notado, no hay con quién comparar, y puede callarse el que falta.
* Con `--sala` y una lectura guardada mide cuánto se aparta la sala de esos libros. Es **una sola pareja de lecturas**, de diciembre de 2026, mirada en 44
  tramos de doce semanas que se cruzan: 41 se apartan menos de 5 %, y los tres últimos, que son los que cuentan cada día, 5,8, 7,7 y 14,4 %. El límite es 30 %.

## Reajustar el modelo

Una vez al año, cuando el CDC cierre el año anterior, o antes si se abre una de las incidencias con «sí»:

```
pip install -r python/requirements-dengue.txt
cd python
python -m tools.dengue_fuentes observatorio --carpeta /tmp/dengue   # unos 12 minutos
python -m tools.dengue_fuentes censo --carpeta /tmp/dengue
python -m tools.dengue_entrena --carpeta /tmp/dengue --escribir
```

La última orden imprime la comparación con los mapas de casos, año por año. No fusione un ajuste que pierda contra el mapa en las
dos listas. Compare también los coeficientes: uno que cambie de signo pide una explicación antes que un cambio. Después rehaga los
ejemplos del contrato con `python tests/dengue_muestra.py` y corrija las cifras de esta página y los dos descuentos que dice `dengue-aciertos.js` (1,2 y
2,4). El promedio de 2,5 listas por brote se contó aparte, con una lista por semana de 2021 a 2026 y la regla de «puede empezar»; ninguna
herramienta del repositorio lo calcula.

La proyección del país se rehace el mismo día. `python -m tools.dengue_pais --help` dice las dos órdenes: `historia` arma la serie con los CSV de OpenDengue y el
corte de la sala, y `prueba` compara las reglas y escribe `datos/den_pais.json`. Con `--revisa`, `prueba` no escribe: falla si el archivo no es el que sale de sus datos.

## Los archivos de la rama `data-dengue`

| Archivo | Qué es |
|---|---|
| `publico/lista.json` | El documento `tablero-dengue/1` ([contrato](contrato/dengue.schema.json), [ejemplo](contrato/ejemplos/dengue.json)) |
| `publico/resumen.json` | `tablero-dengue-resumen/1`: lo mínimo para la línea de «Lo que viene» ([contrato](contrato/dengue-resumen.schema.json)) |
| `casos/AAAA.json` | La última lectura de cada año, con las casillas de 1 a 4 tapadas (`null`) y el total del país por semana |
| `cortes.json` | De cada corte (de los dos, si la sala mostró un año y luego el otro con la misma fecha; el primero queda en `otro`): el total del país en las doce últimas semanas, los avisos que salieron al compararlo con el anterior, un resumen (`huella`) que solo sirve para saber si otra tabla es la misma, y los departamentos y provincias que dejaron de traer casos (`faltan`): desde qué corte, y cuántos traía cada uno por semana en el último que los tenía, con 2 por cada casilla tapada |
| `comprobados.json` | **El único que se escribe a mano**, y el programa solo lo lee: los lugares de `den-borrado` que alguien ya comprobó, con la fecha del corte desde el que faltan, la que da el aviso: `{"20": "2027-01-14"}`. Con otra fecha no calla nada. Cada marca responde a esa falta, y la de un departamento cubre a sus provincias: si el lugar vuelve y se pierde otra vez, se avisa. El aviso no sale, pero se sigue guardando que el lugar falta. No está hasta que alguien lo crea |
| `pendiente.json` | Una lectura que cambió demasiado y espera a que otros cortes la repitan: el total del país en sus doce últimas semanas, su `huella` y cuáles son los 50 distritos con más casos, en orden de código. **No lleva casos por distrito**: si la fuente publicara acumulados, restar dos semanas daría las casillas de 1 a 4 que se tapan. Solo está mientras espera |
| `cierre-rechazado.json` | De qué fecha era el Observatorio que no sirvió para cerrar el año, para no bajarlo otra vez. Solo está hasta que uno sirva |
| `emitidos/AAAA-SS.json` | La lista sellada de cada semana |

La historia de la rama conserva cada lectura diaria por distrito, que ninguna fuente guarda: con ella se podrá medir el atraso de
cada departamento por separado.

## El código

| Archivo | Qué hace |
|---|---|
| `python/enso/tablero/dengue.py` | La corrida: lee, comprueba, pronostica, sella y escribe |
| `den_sala.py`, `den_archivo.py` | La lectura de la sala; lo guardado en la rama, las lecturas que esperan y el cierre del año |
| `den_modelo.py`, `den_lista.py` | El modelo; las semanas, el atraso, las casillas tapadas y las tres listas |
| `den_aciertos.py` | Lo sellado contra lo que pasó |
| `python/tools/dengue_fuentes.py`, `dengue_entrena.py` | Lo que se baja una vez al año; el ajuste y la prueba hacia atrás |
| `python/tools/deriva_dengue.py` | Qué pasa con la lista si la fuente cambia, y cuántas veces habría avisado sin motivo |
| `.github/workflows/tablero-dengue.yml`, `.github/scripts/dengue-vigila.cjs` | El robot y su vigilancia |
| `public/assets/js/tablero/publico/dengue.js` | La página: lo que pasa al tocar cada cosa |
| `dengue-vistas.js`, `dengue-mapa.js`, `dengue-geo.js` | Las dos listas y sus tablas; los círculos y los nombres; el mapa que se pide |
| `dengue-aciertos.js`, `dengue-textos.js` | «¿Cuánto acierta?»; cómo se escriben los números, las fechas y si la lista ya venció |
| `dengue-pie.js` | Lo que rodea a las tres partes: las advertencias, quién la hace, qué quiere decir cada cosa y las fuentes |
| `dengue-tarjeta.js` | La línea de «Lo que viene» |
| `python/tools/build_distritos_mapa.py` | Los límites de los distritos, por departamento |
