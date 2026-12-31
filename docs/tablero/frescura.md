# Qué tan fresco es cada dato

Medido el 28 de diciembre de 2026 a las 21:50 de Lima, con una lectura completa de las fuentes del tablero y la copia publicada del sitio. Es una
foto de ese día: lo de hoy está en la ventana de fuentes del tablero y en `freshness` de `data/dashboard.json`. Los plazos y de quién es cada
atraso están en [externo](externo.md#fuentes-atrasadas).

El tablero intenta leer todo cada hora. Leer más seguido no trae nada más nuevo de una fuente que publica una vez por semana o por mes.

## Lo que pasa de cuatro días

| Dato | Último dato | Cada cuánto publica | De quién es la edad | Qué hay más nuevo |
|---|---|---|---|---|
| Alza de precios por ciudad (INEI) | 30 de noviembre | Una vez al mes, el día 1 | De la institución, dentro de su ritmo | Precio diario de seis alimentos en Lima (`midagri-precios`), al 28 de diciembre. Se suma, no reemplaza: el INEI mide todo el consumo en 26 ciudades |
| Conflictos sociales (Defensoría) | 30 de noviembre | Una vez al mes, durante el mes siguiente | De la institución, dentro de su ritmo | Las notas diarias de la misma Defensoría (`defensoria-notas`). Cuentan notas, no conflictos |
| Estado de El Niño Costero (ENFEN) | 14 de diciembre | Cada dos semanas; anunció el siguiente para el 30 de diciembre | De la institución, dentro de su ritmo | Nada oficial. El estado vale hasta que el ENFEN lo cambie |
| Diarreas y respiratorias (CDC) | 19 de diciembre | Una vez por semana | De la institución, dentro de su ritmo | Nada. La sala interactiva ya va por delante del boletín en PDF |
| Embalses: Sistema de Lagunas, Jarumas y Lagunillas | 30 de noviembre, 15 y 17 de diciembre | Lo decide cada operador | Del operador: es un atraso de verdad | Nada que se pueda leer ([qué se buscó](externo.md#embalses)) |
| Embalses: Paucarani, Viconga y San Lorenzo | 22, 23 y 24 de diciembre | Lo decide cada operador | Del operador, dentro de los siete días | Nada que se pueda leer |
| Temperatura del mar, semanal (NOAA) | Semana del 23 de diciembre | Cada lunes | De la institución, dentro de su ritmo | La diaria existe, pero no se puede leer: [catálogo](../catalogo-fuentes.md#fuentes-evaluadas-y-no-usadas) |
| Índices mensuales del mar y del viento (NOAA) | Noviembre | A inicios del mes siguiente | De la institución, dentro de su ritmo | La semanal, que ya se muestra |
| ICEN | Octubre | Una vez al mes, con dos meses de atraso | De la institución, dentro de su ritmo | La semanal de Niño 1+2 |
| Discusión de NOAA | 10 de diciembre | Una vez al mes | De la institución: la siguiente es el 14 de enero | Nada |

Un corte de agua, un tramo cerrado o una emergencia que sigue abierta lleva la fecha en que empezó. No es un dato viejo.

## Lo que va hasta hoy de cada enfermedad

El número grande de una enfermedad en «Hoy» y en «Desde el 1 nov» es todo lo notificado desde el 1 de noviembre hasta el último corte de su fuente: lo de
antes más lo nuevo. Como los últimos días aún se completan, la tarjeta dice «parcial».

| Enfermedad | Hasta cuándo suma | De dónde sale |
|---|---|---|
| Dengue y leptospirosis | El día del corte del CDC, de lunes a viernes. El 29 de diciembre: 125 296 y 9 497 | `*-a-hoy:PE` ([código](../../python/enso/tablero/ext_a_hoy.py)) |
| Diarreas, neumonía y respiratorias | El último sábado que publicó la sala, que sale una vez por semana | La historia por semana más `*-avance:PE` |

La tarjeta del dengue dice hasta qué día llega cada total y cuánto aumentó. Son dos cuentas, y cada una dice contra qué:

| Total | Contra qué se compara | Qué cuenta |
|---|---|---|
| Acumulado del año | El corte anterior de la sala (`dengue-casos-antes:PE`), que se guarda en cada corrida: el lunes, el del viernes | Los casos **notificados** entre los dos cortes. No son los que enfermaron ese día: muchos son de semanas anteriores |
| Desde el 1 de noviembre | Su última semana completa contra la anterior. Terminó de 14 a 20 días antes del corte | Los casos según la semana en que empezaron los síntomas |

Los dos cortes son siempre de la misma sala: la diaria y la semanal no cuentan igual. Si el total baja, la ventana lo dice, sin suponer por qué. Si baja más de
2 %, no hay aumento ese día ni el siguiente, y quien mantiene el robot recibe el aviso `tablero-total-cayo`: puede ser una corrección o una tabla a medio
cargar. Tampoco hay aumento con una diferencia de 1 a 4 personas, ni en enero, cuando la sala vuelve a empezar, ni con el dato atrasado.
Una tabla a la que le falta un departamento que ya tenía 20 casos o más no se usa: se sigue con el corte anterior. El reparto en confirmados y probables, con su porcentaje, está en la ventana.

Los demás porcentajes no usan ese total: comparan solo semanas completas. Debajo del total va la última semana publicada, con sus fechas.

Al abrir el número, el dengue y la leptospirosis dicen cuántos casos son confirmados y cuántos probables, hasta hoy y en la última semana publicada.
«Probable» es la palabra del CDC para el caso que muchos llaman sospechoso. Sale de la figura de tendencia de la misma sala, y solo se usa si los dos
suman, semana por semana, lo mismo que su tabla. Con 1 a 4 personas de un tipo no se dan los números.

La sala no da el dengue por día, solo por semana: el corte de cada día actualiza la semana en curso.

## Por qué una enfermedad muestra una semana más vieja que su fuente

Los casos se notifican tarde: la última semana siempre sale más baja de lo que será. La pantalla da la última que ya tuvo tiempo de
completarse, y el cambio compara solo semanas cerradas. Lo que va de la semana siguiente sale aparte, en las filas `*-avance:PE`: solo del país,
con «puede subir» en su nombre y sin compararlo con nada.

| Lo que se ve | La fuente llega al | Periodo que se muestra | La semana más nueva, hasta ahora |
|---|---|---|---|
| Dengue, casos de la semana | 28 de diciembre | 13 al 19: 21 620 | 20 al 26: 7 510, faltan muchos |
| Dengue, hospitalizados de la semana | 28 de diciembre | 13 al 19: 1 907 | 20 al 26: 578, faltan muchos |
| Leptospirosis, casos de la semana | 28 de diciembre | 13 al 19: 1 125 | 20 al 26: 372, faltan muchos |
| Leptospirosis, hospitalizados de la semana | 28 de diciembre | 13 al 19: 115 | 20 al 26: 31, faltan muchos |
| Dengue y leptospirosis, casos y muertes del año | 28 de diciembre | Hasta el 28 | La misma |
| Diarreas, episodios de la semana | 19 de diciembre | 6 al 12: 31 205 | 13 al 19: 31 619, puede subir |
| Respiratorias en menores de 5 años, episodios de la semana | 19 de diciembre | 6 al 12: 32 922 | 13 al 19: 31 095, puede subir |
| Neumonía, toda la población, episodios de la semana | 19 de diciembre | 6 al 12: 2 108 | 13 al 19: 2 053, puede subir |
| Diarreas, respiratorias y neumonía, totales del año | 19 de diciembre | Hasta el 19 | La misma |
| Muertes por toda causa | 27 de diciembre | Noviembre contra noviembre de 2025; del 1 al 27 de diciembre, aparte | Diciembre sigue completándose |

La semana de dengue del 13 al 19 iba en 15 540 casos el 23 de diciembre y en 21 620 el 28. En los boletines de diarreas y respiratorias, la última
semana se corrigió después cerca de 10 % hacia arriba.

## Lo que no tiene cifra

| Dato | Por qué | Qué se muestra |
|---|---|---|
| Total nacional de fallecidos y damnificados por lluvias (INDECI) | Sale en notas de prensa, no en una tabla. Su capa del SINPAD respondía sin ninguna emergencia desde junio | «Al menos», sumado de los reportes del COEN (`coen-reportes`), y la fila para anotar el total a mano |
| Altura del agua en una inundación | Ninguna institución la mide ni la publica | Las hectáreas inundadas que ve el radar en Piura, cada 6 días ([externo](externo.md#tierra-inundada)) |
| Zonas sin alimentos | Ninguna institución las publica | Los lugares a donde va la ayuda oficial en alimentos ([externo](externo.md#combustible-medicinas-y-precios-por-ciudad)) |

## Lo que está al día

| Ritmo de la fuente | Cuáles |
|---|---|
| Varias veces al día | Avisos, lluvia y ríos del SENAMHI; cortes de agua de la SUNASS; vías del MTC; reportes del COEN; notas de la Defensoría; normas del MINEM; notas de la Contraloría; titulares |
| Una vez al día | Quebradas y lo expuesto (SENAMHI); embalses de la AUTODEMA; caudales, Poechos y lluvia del Chira Piura (PECHP); camas para dengue (MINSA); defunciones (SINADEF) |
| Cada 6 días | Tierra inundada en Piura (Copernicus) |
| De lunes a viernes | Dengue y leptospirosis (CDC); ingreso y precios del mercado mayorista (MIDAGRI) |

## Lo que una persona en Lima puede revisar a mano

1. El total nacional de daños en las [notas del INDECI](https://www.gob.pe/institucion/indeci/noticias), con la fecha de la nota.
2. El reporte de embalses de la ANA (SNIRH), que solo abre desde el Perú: Sistema de Lagunas, Jarumas y Lagunillas.
3. El almacenamiento de las lagunas de Lima, con SEDAPAL.
4. La temperatura diaria frente a la costa, en la página del [IMARPE](https://www.imarpe.gob.pe/), que no permite leerla con un programa.
