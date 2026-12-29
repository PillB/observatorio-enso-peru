# 2026-12-28 · La historia corta de cada indicador, dentro del documento del Tablero

Encargo del propietario: ver la velocidad de crecimiento y el acumulado desde noviembre, no solo el último número.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Las salas del CDC ya traían las semanas del año y el lector usaba dos. En agua y camas solo quedaba la lectura del momento | Sin prueba: es una medición |
| R1 | Meta: `serie` opcional, con lo incompleto marcado y el año anterior donde exista. Roles: DOM, DSV, ARC, QRE | `test_la_serie_dice_lo_mismo_que_su_fila_en_la_semana_que_la_fila_nombra` |
| R2 | Se leyó cada fuente hasta donde llega: dengue 2018, diarreas 2021, camas 2024 y 2025, agua octubre de 2025. Leptospirosis de 2025 no tiene fuente | `test_el_anio_pasado_sale_de_la_sala_o_de_la_referencia` |
| R3 | Rutas, abajo | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `ext_serie.py`: no pide nada, usa lo leído en la corrida y una memoria por semana y por día | `test_tablero_serie.py` |
| R6 | 17 mutaciones escritas a mano: con todas falla una prueba. La poda de la memoria pasaba al principio y hoy tiene la suya | La de cada regla |
| R7 | Si se pierde la memoria, la referencia cubre hasta el 27 de diciembre y lo demás sale `null` | `test_del_dia_vale_la_lectura_mas_cercana_al_mediodia_y_hoy_no_entra` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Otro archivo con toda la historia | Un documento más que enviar, vencer y vigilar; las pantallas necesitan unas semanas |
| Pedir la historia en cada corrida | Suma pedidos a una lectura que ya va justa de tiempo |
| **Dentro de cada indicador, con lo ya leído** | Elegida. Unos 30 kB en un documento de 1,2 MB |

1. Las últimas semanas de dengue siempre suben: parecería que baja. Fixed: `incompletos` dice cuántas no comparar.
2. En enero el CDC borra el año de su pantalla. Fixed: la memoria guarda las semanas ya leídas.
3. Los cortes de agua en curso cambian con la hora. Fixed: vale la lectura más cercana al mediodía, y la referencia se calculó a las 12:00.
4. Tres hospitales anotaron todas sus camas como dengue en 2025. Fixed: la referencia no los trae. Gap: si pasa de nuevo, la lectura diaria sí lo tomaría.
5. Una semana sin leer en medio de la serie. Fixed: va como `null`, nunca como cero.

## Después: la prueba de cambios de formato

`test_deriva_tablero.py` cambia las respuestas archivadas y halló una falla que mis pruebas no vieron: con una semana imposible
(«2025-512») en una sala del CDC, la historia fallaba y con ella el documento entero, las 34 fuentes. Fixed en dos lugares: la sala
se rechaza antes de guardarse, y si la historia falla por otra causa, el documento sale sin ella y el reporte de la corrida lo dice.
Tres pruebas nuevas y tres mutaciones, que fallan.

## Después: un departamento con pocos casos perdía su historia

Con 1 a 4 personas en la última semana, la fila de un departamento sale sin número y sin fecha, y por eso tampoco traía su serie. En
Tumbes se perdían así 23 casos de leptospirosis de las dos semanas anteriores, que sí se conocen. Fixed: esa fila usa la fecha del
país, que sale de la misma sala. Las semanas de 1 a 4 personas siguen como `null`. Dos pruebas nuevas y una mutación, que falla.
