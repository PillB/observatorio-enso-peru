# Ríos y quebradas en el mapa de «Cómo amaneció»

El botón «Ríos y quebradas», debajo del mapa, dibuja los cauces sobre la capa que se esté mirando. Viene apagado. En el país salen los ríos principales; al tocar un departamento, sus ríos y sus quebradas.

**No son avisos.** Un cauce no dice que hoy haya peligro. Por eso no usan los colores de los niveles y no cambian ninguna cifra, titular ni color del mapa.

## Fuentes, revisadas el 29 de diciembre de 2026

| Fuente | Qué trae | Vigencia | Uso |
|---|---|---|---|
| IGN, Carta Nacional 1:100 000, `PERU_100K/13` y `/15` ([IDEP](https://www.idep.gob.pe/geoportal/rest/services/DATOS_GEOESPACIALES/PERU_100K/MapServer)) | 235 043 tramos (48 601 con nombre) y 2 897 áreas de ríos anchos | **No publica la fecha de edición.** Los metadatos del servicio dicen que se creó el 20 de noviembre de 2019 | El trazo por departamento |
| IGN, 1:500 000, `PERÚ_500K/23` | 162 tramos de «Río Principal» | No publica fecha | El trazo del país |
| ANA, [Ríos y quebradas](https://geosnirh.ana.gob.pe/server/rest/services/ws_Rios_Quebradas/MapServer) | 1 224 cursos clasificados, 279 quebradas | Elaborado el 30 de enero de 2018 | No se usa: es más vieja y tiene muchas menos quebradas |

Un cauce cambia poco de un año a otro y sirve aunque la Carta sea antigua, pero una quebrada pudo desviarse u ocuparse después. La página dice que el IGN no publica la fecha.

## Qué se dibuja

- Ríos con nombre. Con menos de 30 km en el departamento, en línea delgada, como las quebradas; la leyenda lo dice.
- Desde qué largo se dibuja un cauce depende del departamento, y el pie lo dice. Con 5 km en todas partes, los cauces y su borde tapaban el 70 % de Lima a 1366 × 768 y ya no se veía el color. Se toma el menor mínimo con el que tapan un 38 % o menos con la letra ancha de Linux, que deja el mapa más bajo: 10 km en varios, 15 en Lima, 30 en Cusco y 50 en Ucayali. Loreto (200 km) y Madre de Dios (30 km) van más arriba, para tener margen. La lista completa es `MINIMO_KM`, en `build_rios_tablero.py`.
- Los cauces anchos, que la Carta trae como áreas, siguen el mismo mínimo: su largo es el de sus líneas más media vuelta de sus áreas. Las áreas sin nombre no se dibujan, y por eso un río puede verse cortado donde la Carta no lo nombra. De una quebrada ancha se dibuja solo el borde, en línea delgada.
- El largo, también el de los ríos, es la suma de todos los cauces con ese nombre en el departamento: dos quebradas cortas que se llaman igual cuentan juntas.
- Un mismo río escrito con y sin tilde se junta, con la forma de la cartografía 1:500 000 o, si no está ahí, la más usada. Tres nombres muy conocidos se corrigen a mano (`BIEN_ESCRITOS`).
- «UNK», «N/P» y «Qda.» son relleno de la Carta y no cuentan como nombre.
- Un río a 300 m o menos de un límite departamental sale en los dos departamentos.
- En el Callao, el Rímac y el Chillón salen de la cartografía 1:500 000, menos detallada: la Carta 1:100 000 corta el Rímac 6 km antes del mar y trae el Chillón a pedazos.

## Qué se comprobó

- Cada trazo empieza dentro de su departamento, y los ríos más conocidos están en el suyo.
- La Carta no nombra varias quebradas conocidas: no aparecen San Ildefonso, Carossio ni Quirio.

## Cómo se actualiza

A mano: los cauces no cambian cada día.

```bash
cd python
python -m tools.build_rios_tablero --paginas CARPETA   # baja el IGN y escribe public/assets/capas/rios/
```

## Concesión: los nombres de provincia en modo sala

En un televisor de 1920 × 1080, los nombres de provincia del mapa de un departamento miden entre 14,5 px (Tacna) y 22,5 px (Cajamarca),
menos que los 24 px que pide la sala. A 24 px, «Mariscal Ramón Castilla» ocuparía dos tercios del ancho del mapa y taparía los cauces.
Antes medían 24 unidades de un dibujo de unas 100, y tapaban el departamento. La lista de al lado sí va a 24 px.
