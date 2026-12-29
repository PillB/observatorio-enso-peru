# Ríos y quebradas en el mapa de «Cómo amaneció»

El botón «Ríos y quebradas», debajo del mapa, dibuja los cauces sobre la capa que se esté mirando. Viene apagado. En el país salen los ríos principales; al tocar un departamento, sus ríos, sus quebradas y, si están cargados, los puntos críticos de la ANA.

**No son avisos.** Un cauce no dice que hoy haya peligro. Por eso no usan los colores de los niveles y no cambian ninguna cifra, titular ni color del mapa.

## Fuentes, revisadas el 29 de diciembre de 2026

| Fuente | Qué trae | Vigencia | Uso |
|---|---|---|---|
| IGN, Carta Nacional 1:100 000, `PERU_100K/13` y `/15` ([IDEP](https://www.idep.gob.pe/geoportal/rest/services/DATOS_GEOESPACIALES/PERU_100K/MapServer)) | 235 043 tramos (48 601 con nombre) y 2 897 áreas de ríos anchos | **No publica la fecha de edición.** Los metadatos del servicio dicen que se creó el 20 de noviembre de 2019 | El trazo por departamento |
| IGN, 1:500 000, `PERÚ_500K/23` | 162 tramos de «Río Principal» | No publica fecha | El trazo del país |
| ANA, [Puntos críticos](https://geosnirh.ana.gob.pe/server/rest/services/P%C3%BAblico/PuntosCriticos/FeatureServer/125) | 11 023 puntos de 2016 a 2026 con su nivel de peligro | **Al día: 1 771 del periodo 2026** | Los puntos, solo 2026 |
| ANA, [Ríos y quebradas](https://geosnirh.ana.gob.pe/server/rest/services/ws_Rios_Quebradas/MapServer) | 1 224 cursos clasificados, 279 quebradas | Elaborado el 30 de enero de 2018 | No se usa: es más vieja y tiene muchas menos quebradas |

Un cauce cambia poco de un año a otro y sirve aunque la Carta sea antigua, pero una quebrada pudo desviarse u ocuparse después. La página dice que el IGN no publica la fecha.

## Qué se dibuja

- Ríos con nombre. Con menos de 30 km en el departamento, en línea delgada, como las quebradas; la leyenda lo dice.
- Quebradas con nombre de 5 km o más, y toda quebrada, con nombre o sin él, a 250 m o menos de un punto crítico de la ANA que sea de quebrada.
- «UNK», «N/P» y «Qda.» son relleno de la Carta y no cuentan como nombre.

- Un río a 300 m o menos de un límite departamental sale en los dos departamentos.
- En el Callao, el Rímac y el Chillón salen de la cartografía 1:500 000, menos detallada: la Carta 1:100 000 corta el Rímac 6 km antes del mar y trae el Chillón a pedazos.

## Qué se comprobó

- De los 1 771 puntos, 1 684 caen dentro de su distrito y 87 a 2 km o menos de él. Ninguno más lejos.
- En 13 filas de la ANA el ubigeo es de un departamento y el nombre escrito, de otro. Se revisaron una por una con sus coordenadas. Diez están en el límite, a 210 m o menos del distrito que la fila nombra, y salen en el departamento de ese nombre: cinco del río Santa en Áncash, dos en Lima y una en Huánuco, en Pasco y en Ayacucho. Tres de Matalaque dicen Arequipa, pero caen en Moquegua, a más de 14 km del límite, y salen en Moquegua. El CSV queda como lo da la ANA; la lista está en `REVISADOS`, y una fila nueva que se contradiga detiene la herramienta.
- La mitad de los puntos está a menos de 70 m de algún cauce de la Carta; cerca de 9 de cada 10, a 500 m o menos. Son dos entidades que levantaron el dato por separado.
- La Carta no nombra varias quebradas conocidas: no aparecen San Ildefonso, Carossio ni Quirio.

## Cómo se actualiza

A mano: los cauces no cambian cada día y la ANA publica un periodo por año.

```bash
cd python
python -m tools.build_rios_tablero --paginas CARPETA   # baja el IGN y escribe public/assets/capas/rios/
```

Los puntos salen de `data/rios/puntos-criticos-ana-2026.csv`. Si el archivo no está, la capa se arma sin ellos y la página no menciona a la ANA.
