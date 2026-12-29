# Lo que viene: cómo se arma la prospectiva del tablero

`python/enso/tablero/prospectiva.py` escribe el documento `tablero-prospectiva/1` ([contrato](contrato/prospectiva.schema.json))
que dibuja la pantalla «Lo que viene». Junta tres modelos. Ninguno es un aviso oficial, y la pantalla lo dice.
Qué número lleva cada tema y cómo se pinta el mapa lo decide `porvenir.js`; el dengue llega aparte, con la lista de «Dengue por distrito».

| Peligro | Modelo | Días | Lugar | Qué da |
|---|---|---|---|---|
| Lluvia | ECMWF IFS, 51 pronósticos | 0 a 14 | 35 ciudades | Probabilidad de pasar de 20, 50 y 100 mm en 24 h |
| Crecida de ríos | SENAMHI SONICS | 0 a 6 | 25 departamentos | Nivel, centros de salud y km de vía nacional junto a esos ríos |
| Movimientos en masa | SENAMHI SILVIA | 0 a 2 | 25 departamentos | Nivel y número de cuencas |

## Correrlo

```
pip install -r python/requirements-tablero.txt
cd python
python -m enso.tablero.prospectiva --corridas /tmp/ecmwf --salida /tmp/prospectiva.json
python ../docs/tablero/contrato/validar.py prospectiva /tmp/prospectiva.json
```

La primera vez baja, de las ocho últimas corridas de las 00 y las 12 UTC, las que sigan en línea (cada una pesa de
38 a 41 MB y en GitHub baja en menos de 20 segundos); después, solo las nuevas. En GitHub lo corre `tablero-prospectiva.yml`, programado a las 04:40,
06:25, 16:40 y 18:25 de Lima. Comprueba el contrato y envía el documento a `/api/tablero/ingesta/prospectiva`. Del 25 al 28
de diciembre GitHub empezó esas corridas entre 3 y 7 horas tarde: ninguna de la mañana llegó antes de las 07:00.

## Cómo leer cada número

- **La de más de 20 mm va corregida** con lo que midieron los pluviómetros ([abajo](#la-corrección)). `pModelo` es la que dio el modelo; sin ese campo, `p`
  es la del modelo. Las de 50 y 100 mm van siempre como las da el modelo.
- **Una ciudad es una celda de unos 28 km.** Se toma la más cercana. `pVecindad` es el valor más alto de las 9 celdas de
  alrededor: dice que la lluvia puede caer unos kilómetros más allá. No es la probabilidad de la provincia.
- **Un día va de 07:00 a 07:00 de Lima**, como el día de lluvia del SENAMHI. El ECMWF publica también ventanas de 19:00 a
  19:00; se descartan porque no se pueden comparar con ninguna medición.
- **Los días 8 a 14 se dicen por semana.** El modelo no distingue un día de otro a esa distancia.
- **SONICS: 3 es rojo. SILVIA: 4 es rojo y 1 es normal.** Se traducen a la escala común en `pro_senamhi.py`.
- **El día de una capa del SENAMHI es el de su campo `fecha`.** El 24 de diciembre de 2026 la capa `-01` de SONICS era del 23.
  Lo ya pasado no se publica: ese día, SONICS llega hasta el día 5 y no hasta el 6.
- **El total de centros de salud y de vías es fijo**, del INEI (2022) y del MTC (junio de 2026). Las capas del SENAMHI solo
  listan lo afectado y su número de filas cambia de un día a otro. El INEI cuenta todos los sectores y el SENAMHI no dice
  cuáles incluye: la fracción es una referencia, no una tasa.
- **SONICS por departamento:** el nivel más alto que toca al menos un centro de salud o un tramo de vía nacional. Si no toca
  nada, «Sin crecida prevista».
- **SILVIA por departamento:** el nivel más alto que alcanza al menos una de cada diez cuencas. Con el máximo, 23 de 25
  departamentos salían en rojo entre el 24 y el 26 de diciembre. El corte es provisional.

## Cuando algo falla

| Qué pasa | Qué se ve |
|---|---|
| El servidor del ECMWF no entrega la corrida, o la entrega incompleta o cambiada | Se toma de su copia en Google Cloud, con las mismas comprobaciones. Si fallan los dos, el registro dice por qué cada uno |
| La corrección deja de ganarle al modelo en 10 días nuevos o más, o su archivo está dañado | `::warning::` con los dos puntajes. La de 20 mm sale sin corregir, sin `pModelo`, y «Qué significa» lo dice |
| Falta la rama `data-estaciones` o no se lee | `::warning::`. Sigue la corrección, que ya se probó, y la pantalla dice que falta la lluvia medida |
| No llegó la corrida nueva del ECMWF | La anterior, rotulada, hasta 48 horas; después, sin proyección |
| Falta un umbral, cambió la grilla o el índice | Esa corrida no se guarda; queda la anterior |
| Una capa del SENAMHI llega vacía, sin un campo o con un nivel nuevo | Ese día falta y la ficha del modelo dice por qué. Nunca «sin peligro» |
| A la corrida del SENAMHI le faltan días | Si lo que llegó no trae ningún nivel, «Sin dato: faltan días del modelo»: el día que falta puede ser el peor. Si trae alguno, va con «(modelo; faltan días)», y si la corrida es vieja, con «(modelo atrasado)» |
| El robot se detiene más de 24 horas | Todos sus modelos se leen como atrasados, aunque el documento diga que llegaron a su hora |
| Un modelo del SENAMHI no llegó, le faltan días o está atrasado | Lo dice un renglón bajo la tabla de «Riesgo», y si está atrasado, de qué día es. Sin ninguna zona, va en la misma frase |
| Dos capas traen la misma fecha | No se usa ninguna: no se sabe cuál vale |

## Archivo de corridas

El ECMWF conserva en línea las 12 últimas. Su copia en Google Cloud tenía en diciembre de 2026 las de octubre de 2025, pero nadie promete cuánto las guarda. La rama `data-ecmwf` guarda cada una recortada al Perú, con los siete umbrales
y los 14 días: unos 230 KB por corrida, 83 MB en 180 días. Con eso se puede rehacer cualquier pronóstico y compararlo con lo
que llovió. Los porcentajes se guardan enteros: con 51 pronósticos, el error de muestreo de un 50 % es de 7 puntos.

## Lo que no hace

- `calibrado` sigue siempre en `false`: se refiere a todos los umbrales de la fila, y los de 50 y 100 mm no están corregidos.
- No cubre huaicos en quebradas chicas ni inundación por lluvia dentro de una ciudad.
- SONICS tiene cerca de 27 % de la red sin estaciones de aforo y no encontramos una evaluación publicada de su acierto.

## Actualizar los totales

Cuando el INEI o el MTC publiquen una edición nueva, corra `python -m tools.build_tablero_padrones` (sus opciones están en
el propio archivo) y revise que la suma sea igual al total nacional publicado.

## ¿Acierta?

`verificacion.py` empareja cada pronóstico guardado con la lluvia que midió un pluviómetro del SENAMHI en la misma celda y el mismo día pluviométrico.

* **Sin medición no hay caso.** Un hueco no cuenta como «no llovió».
* **Puntaje de Brier** por umbral y tramo (días 1 a 3, 4 a 7 y 8 a 14), desde 30 casos; con menos dice «aún sin comprobar».
* **La frase de la pantalla** (`acierto.js`): de las veces que dijo 40 % o más de pasar de 20 mm en los días 1 a 3 (60 % si va sin corregir), en cuántas pasó en el pluviómetro. Con la corrección, solo cuentan los días posteriores al ajuste (desde el 28 de diciembre de 2026): los del ajuste la harían parecer mejor. Pide 30 casos y 5 días distintos, porque las estaciones de una misma tormenta no son casos independientes, y siempre dice cuántos días son.
* **Últimos 30 días.** Con más se mezclaría la temporada seca con la de lluvias.
* **No cuentan** los pluviómetros que `pluviometros.json` da hoy como `cero_dudoso` o `en_observacion`. Es su estado de hoy: para los días anteriores es solo una guía.
* **Referencia:** haber dicho siempre la frecuencia con que ocurrió en esos mismos casos. Conoce el resultado, así que es más difícil de ganar que una climatología de años anteriores y no favorece al modelo.
* **Límite:** una celda mide unos 28 km y un pluviómetro, un punto. Parte del error es esa diferencia. Las estaciones de una misma tormenta tampoco son casos independientes: 200 casos de un día dicen menos que 200 de cien días.

La lluvia medida sale de la rama `data-estaciones` (`estaciones.yml`), que guarda cada día con su fecha comprobada. Mientras esa rama no exista, o si no se puede leer, el documento sale con `verificacion` vacía y la pantalla dice que falta la lluvia medida: el pronóstico no se detiene.

Medido a mano el 28 de diciembre de 2026 con las 15 capas diarias del SENAMHI y las 15 corridas guardadas (del 21-12 12z al 28-12 12z): del 22 al 27 de diciembre, cuando el modelo dijo 60 % o más de pasar de 20 mm en los días 1 a 3 (76 % en promedio), pasó en el pluviómetro 36 de cada 100 veces, en 1553 casos. Son seis días de una misma racha de lluvias. La fecha de las capas se confirmó con los 130 mm del 22 de diciembre en Piura; corridas un día, el puntaje de esa fila empeora (0,094 frente a 0,103 y 0,117).

## La corrección

**El problema.** Del 13 al 27 de diciembre de 2026, en los días 1 a 3, cuando el modelo dijo 60 % o más de pasar de 20 mm (75 % en promedio), pasó en el pluviómetro 31 de
cada 100 veces (2 204 casos, 15 días). Su puntaje de Brier, 0,056, era peor que el de decir siempre la frecuencia media, 0,046. No era un error de
fechas ni de celdas: con tres pluviómetros o más en la celda, su promedio pasó de 20 mm 41 de cada 100 veces. Hay dos causas juntas: la celda promedia 28 km y el
pluviómetro es un punto, y el modelo da lluvia de más.

**Qué se publica.** `logit(q) = −4,552 + 4,551 · √p`, igual para los 14 días y para todo el país. Un 60 % del modelo pasa a 26 % y un 100 %, a 50 %. Nunca queda por
debajo de la probabilidad de pasar de 50 mm. La curva está en `python/enso/tablero/datos/pro_correccion.json`.

**Cuánto mejora** (baja del puntaje de Brier; intervalo del 95 % que remuestrea días enteros). En el Perú, cada día se predijo con una curva que no lo vio, ni al
anterior ni al siguiente. En Colombia, la curva peruana se aplicó tal cual a un día de cada cinco entre octubre de 2025 y diciembre de 2026.

| Días | Perú, 15 días | Colombia, 81 días |
|---|---|---|
| 1 a 3 | 28,8 % (23,8 a 33,6) | 19,1 % (16,2 a 22,1) |
| 4 a 7 | 23,3 % (17,2 a 30,5) | 15 % (11,9 a 18) |
| 8 a 14 | 20,9 % (11 a 31,5) | 10,2 % (7,3 a 13,3) |

**El reloj del IDEAM cambió sin aviso.** Sus lecturas llevan la hora en UTC hasta el 23 de julio de 2026 y la de Colombia desde el 12 de agosto; en medio, todo quedó con fecha del
24 de julio. Sus termómetros (`sbwg-7ju4`) lo muestran: la mínima cae a las 11 antes y a las 5 después. La primera cuenta tomaba todo como hora local, así que
sus días de antes de agosto iban corridos cinco horas, y sumaba dos veces las lecturas repetidas. Rehecha, la mejora baja cerca de un punto (era 20,3, 16 y 11,2 %) y la
conclusión es la misma. `ventana_ideam` pone la hora de cada época y rechaza los días de en medio.

Todo sale de [`prueba-lluvia.json`](prueba-lluvia.json), y se rehace con:

```
python -m tools.ajusta_lluvia --corridas CARPETA --estaciones CARPETA --colombia CARPETA --hasta 2026-12-28 --escribe
```

**En «Lo que viene».** Con el corte de 60 %, el número de ciudades sería siempre cero y parecería calma. Con la corrección se cuentan desde 40 %, y la tarjeta lo dice. El verde
se quita desde 20 %, porque lo que el modelo da como 60 % sale corregido en 26 %. Si el freno apaga la corrección, vuelven los cortes de antes.

**Lo que se probó y se dejó**

| Ruta | Por qué no |
|---|---|
| Dejar el número y poner una advertencia al lado | El número que se usa para decidir seguiría siendo más del doble de lo que pasa |
| La fórmula del ECMWF para pasar de celda a punto, sin ajustar nada ([Ben Bouallègue y otros, 2020](https://www.ecmwf.int/sites/default/files/elibrary/2020/19544-accounting-represenstativeness-verification-ensemble-forecasts.pdf)) | Corrige solo la diferencia de tamaño: en los días 1 a 3 seguía peor que la frecuencia media (−4 %) |
| [ecPoint](https://www.nature.com/articles/s43247-021-00185-9), el producto de lluvia puntual del ECMWF | Necesita variables que no vienen en estos archivos (la parte convectiva, el viento a 700 hPa) y unos 10 000 casos por cada tipo de tiempo |
| Una curva por región | Con 15 días, no mejoró a la común: en el norte, 7 % sobre la frecuencia media contra 13 % |
| Rehacer la curva en cada corrida | Con ventanas cortas, en los días 8 a 14 no se distinguía de no corregir, y el número cambiaría de un día a otro sin que cambie el tiempo |
| Regresión sobre el logit, o multiplicar por un factor | Empatan en el Perú. El logit lleva un 100 % a 84 % (pasó cerca de 44); el factor deja en cero lo que a veces pasa |
| Corregir también 50 y 100 mm | Ninguna de tres formas ganó en los tres plazos |

### Decision red team

1. **Quince días de una sola temporada, con El Niño, no son un clima.** `Fixed:` se probó en 81 días de 14 meses en otro país, y el freno la
   apaga si deja de ganar (`test_el_freno_pide_diez_dias_y_que_corregir_ya_no_ayude`).
2. **Bajar una probabilidad puede callar un peligro.** `Trade-off T390:` lo de 50 y 100 mm, que decide «actuar», no se baja, y el de 20 nunca queda por debajo del de 50
   (`test_pasar_de_50_es_tambien_pasar_de_20`).
3. **Comprobar la curva con los días de su ajuste la haría ver mejor.** `Fixed:` esos días no cuentan (`test_los_dias_del_ajuste_no_prueban_la_curva_y_los_demas_umbrales_si_los_usan`).
4. **Cuatrocientos pluviómetros de una tormenta no son cuatrocientas pruebas.** `Fixed:` los intervalos y el freno cuentan días (`test_cada_dia_pesa_igual_en_el_freno`).
5. **En Colombia lo alto sigue siendo alto: con 40 % o más pasó 28 de cada 100 veces.** `Gap:` la curva sirve para el Perú y allá se quedó corta. Un ajuste peruano con más días lo dirá mejor; se
   rehace con el comando de arriba cuando haya 60 días.
