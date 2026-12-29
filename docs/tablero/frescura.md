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

## Lo que no tiene cifra

| Dato | Por qué | Qué se muestra |
|---|---|---|
| Total nacional de fallecidos y damnificados por lluvias (INDECI) | Sale en notas de prensa, no en una tabla. Su capa del SINPAD respondía sin ninguna emergencia desde junio | «Al menos», sumado de los reportes del COEN (`coen-reportes`), y la fila para anotar el total a mano |

## Lo que está al día

| Ritmo de la fuente | Cuáles |
|---|---|
| Varias veces al día | Avisos, lluvia y ríos del SENAMHI; cortes de agua de la SUNASS; vías del MTC; reportes del COEN; notas de la Defensoría; normas del MINEM; notas de la Contraloría; titulares |
| Una vez al día | Quebradas y lo expuesto (SENAMHI); embalses de la AUTODEMA; camas para dengue (MINSA); defunciones (SINADEF) |
| De lunes a viernes | Dengue y leptospirosis (CDC); ingreso y precios del mercado mayorista (MIDAGRI) |

## Lo que una persona en Lima puede revisar a mano

1. El total nacional de daños en las [notas del INDECI](https://www.gob.pe/institucion/indeci/noticias), con la fecha de la nota.
2. El reporte de embalses de la ANA (SNIRH), que solo abre desde el Perú: Sistema de Lagunas, Jarumas y Lagunillas.
3. El almacenamiento de las lagunas de Lima, con SEDAPAL.
4. La temperatura diaria frente a la costa, en la página del [IMARPE](https://www.imarpe.gob.pe/), que no permite leerla con un programa.
