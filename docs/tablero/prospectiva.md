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

La primera vez baja las corridas en línea (una tarda cerca de un minuto y pesa unos 27 MB); después, solo las nuevas. En
GitHub lo corre `tablero-prospectiva.yml` cuatro veces al día.

## Cómo leer cada número

- **Una ciudad es una celda de unos 28 km.** Se toma la más cercana. `pVecindad` es el valor más alto de las 9 celdas de
  alrededor: dice que la lluvia puede caer unos kilómetros más allá. No es la probabilidad de la provincia.
- **Un día va de 07:00 a 07:00 de Lima**, como el día de lluvia del SENAMHI. El ECMWF publica también ventanas de 19:00 a
  19:00; se descartan porque no se pueden comparar con ninguna medición.
- **Los días 8 a 14 se dicen por semana.** El modelo no distingue un día de otro a esa distancia.
- **SONICS: 3 es rojo. SILVIA: 4 es rojo y 1 es normal.** Se traducen a la escala común en `pro_senamhi.py`.
- **El día de una capa del SENAMHI es el de su campo `fecha`.** El 24 de diciembre de 2026 la capa `-01` de SONICS era del 23.
- **El total de centros de salud y de vías es fijo**, del INEI (2022) y del MTC (junio de 2026). Las capas del SENAMHI solo
  listan lo afectado y su número de filas cambia de un día a otro. El INEI cuenta todos los sectores y el SENAMHI no dice
  cuáles incluye: la fracción es una referencia, no una tasa.
- **SILVIA por departamento:** el nivel más alto que alcanza al menos una de cada diez cuencas. Con el máximo, 23 de 25
  departamentos salían en rojo entre el 24 y el 26 de diciembre. El corte es provisional.

## Cuando algo falla

| Qué pasa | Qué se ve |
|---|---|
| No llegó la corrida nueva del ECMWF | La anterior, rotulada, hasta 48 horas; después, sin proyección |
| Falta un umbral, cambió la grilla o el índice | Esa corrida no se guarda; queda la anterior |
| Una capa del SENAMHI llega vacía, sin un campo o con un nivel nuevo | Ese día falta y la ficha del modelo dice por qué. Nunca «sin peligro» |
| A la corrida del SENAMHI le faltan días | Si lo que llegó no trae ningún nivel, «Sin dato: faltan días del modelo»: el día que falta puede ser el peor. Si trae alguno, va con «(modelo; faltan días)», y si la corrida es vieja, con «(modelo atrasado)» |
| El robot se detiene más de 24 horas | Todos sus modelos se leen como atrasados, aunque el documento diga que llegaron a su hora |
| Un modelo del SENAMHI no llegó, le faltan días o está atrasado | Lo dice un renglón bajo la tabla de «Riesgo», y si está atrasado, de qué día es. Sin ninguna zona, va en la misma frase |
| Dos capas traen la misma fecha | No se usa ninguna: no se sabe cuál vale |

## Archivo de corridas

El ECMWF conserva en línea las 12 últimas. La rama `data-ecmwf` guarda cada una recortada al Perú, con los siete umbrales
y los 14 días: unos 230 KB por corrida, 83 MB en 180 días. Con eso se puede rehacer cualquier pronóstico y compararlo con lo
que llovió. Los porcentajes se guardan enteros: con 51 pronósticos, el error de muestreo de un 50 % es de 7 puntos.

## Lo que no hace

- No mide todavía si acierta: `calibrado` es siempre `false` hasta tener 30 casos o más por tramo.
- No cubre huaicos en quebradas chicas ni inundación por lluvia dentro de una ciudad.
- SONICS tiene cerca de 27 % de la red sin estaciones de aforo y no encontramos una evaluación publicada de su acierto.

## Actualizar los totales

Cuando el INEI o el MTC publiquen una edición nueva, corra `python -m tools.build_tablero_padrones` (sus opciones están en
el propio archivo) y revise que la suma sea igual al total nacional publicado.

## ¿Acierta?

`verificacion.py` empareja cada pronóstico guardado con la lluvia que midió un pluviómetro del SENAMHI en la misma celda y el mismo día pluviométrico.

* **Sin medición no hay caso.** Un hueco no cuenta como «no llovió».
* **Puntaje de Brier** por umbral y tramo (días 1 a 3, 4 a 7 y 8 a 14), desde 30 casos; con menos dice «aún sin comprobar».
* **La frase de la pantalla** (`acierto.js`): de las veces que dijo 60 % o más de pasar de 20 mm en los días 1 a 3, en cuántas pasó en el pluviómetro. Pide 30 casos y 5 días distintos, porque las estaciones de una misma tormenta no son casos independientes, y siempre dice cuántos días son.
* **Últimos 30 días.** Con más se mezclaría la temporada seca con la de lluvias.
* **No cuentan** los pluviómetros que `pluviometros.json` da hoy como `cero_dudoso` o `en_observacion`. Es su estado de hoy: para los días anteriores es solo una guía.
* **Referencia:** haber dicho siempre la frecuencia con que ocurrió en esos mismos casos. Conoce el resultado, así que es más difícil de ganar que una climatología de años anteriores y no favorece al modelo.
* **Límite:** una celda mide unos 28 km y un pluviómetro, un punto. Parte del error es esa diferencia. Las estaciones de una misma tormenta tampoco son casos independientes: 200 casos de un día dicen menos que 200 de cien días.

La lluvia medida sale de la rama `data-estaciones` (`estaciones.yml`), que guarda cada día con su fecha comprobada. Mientras esa rama no exista, o si no se puede leer, el documento sale con `verificacion` vacía y la pantalla dice que falta la lluvia medida: el pronóstico no se detiene.

Medido a mano el 28 de diciembre de 2026 con las 15 capas diarias del SENAMHI y las 15 corridas guardadas (del 21-12 12z al 28-12 12z): del 22 al 27 de diciembre, cuando el modelo dijo 60 % o más de pasar de 20 mm en los días 1 a 3 (76 % en promedio), pasó en el pluviómetro 36 de cada 100 veces, en 1553 casos. Son seis días de una misma racha de lluvias. La fecha de las capas se confirmó con los 130 mm del 22 de diciembre en Piura; corridas un día, el puntaje de esa fila empeora (0,094 frente a 0,103 y 0,117).
