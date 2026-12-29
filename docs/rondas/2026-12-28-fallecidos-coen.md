# 2026-12-28 · Fallecidos por lluvias y huaicos, de los reportes del COEN

Encargo del propietario: «incluir y buscar cantidad de fallecidos por temas relevantes», con el lugar.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Las filas de impacto se anotaban a mano y nadie las anotaba. El recolector del Perú ya baja los reportes del COEN en PDF | Sin prueba: es una medición |
| R1 | Meta: fallecidos por tema y distrito, sin contar dos veces y sin guardar datos de las víctimas. Roles: DOM, DSV, QRE, SEC | `test_cuenta_por_pais_departamento_y_distrito_cada_emergencia_una_vez` |
| R2 | Se leyeron los 76 reportes de lluvias y huaicos del 24 al 28 de diciembre: 63 emergencias, las 63 con su cuadro | Sin prueba: es una medición |
| R3 | Rutas, abajo | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `ext_coen.py`, con el lector de cuadros que ya usa la Memoria de desastres; `tablero.yml` instala poppler | `test_tablero_externo_coen.py` |
| R6 | 18 mutaciones escritas a mano: con todas falla una prueba. Cuatro pasaban al principio y hoy tienen la suya | La de cada regla |
| R7 | Un reporte que no llega se pide en la corrida siguiente; sin poppler siguen los ya leídos | `test_un_reporte_leido_no_se_vuelve_a_bajar_y_lo_que_falto_si` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Notas de prensa del INDECI | Sin tabla ni fecha regular; cada nota habla de un hecho |
| Cifras de la prensa o de alcaldes | Más altas y sin una fuente única: en San Gabán, 73 según el alcalde y 64 según el COEN |
| Capa del SINPAD | Sin daños desde junio |
| **Reportes del COEN, como mínimo declarado** | Elegida. Oficial, por distrito, varias veces al día |

1. Una suma incompleta parecería el total del país. Fixed: el nombre empieza con «Al menos» y dice desde qué día. Trade-off T264: hasta que pasen 30 días
   faltan emergencias anteriores al 24 de diciembre sin un reporte nuevo.
2. Un mismo huaico tiene muchos reportes. Fixed: se juntan por código SINPAD; sin código, por título y fecha. Trade-off T265: dos emergencias
   distintas, en el mismo distrito, del mismo peligro y a menos de 3 días, se cuentan como una. Es un mínimo: el error va hacia abajo.
3. El texto puede nombrar el código de otra emergencia. Fixed: solo vale como propio el del cuadro de ubicación.
4. Los reportes traen nombres y edades. Fixed: el texto se corta antes de esa lista, no se guarda y las pruebas archivadas no la tienen. De paso se
   arregló un caso: la lista rompía la lectura del cuadro de Sapillica.
5. La cifra de San Gabán es del 25 de diciembre, aunque el reporte es del 28. Gap: la fecha que se da es la del último reporte.
6. Si el recolector del Perú se apaga, no hay reportes nuevos. La fuente vence a las 48 horas y lo dice.

## Después: el tiempo de la lectura

La primera corrida con las fuentes de salud usó 167 de sus 240 segundos en GitHub. En otras dos máquinas no alcanzó: los avisos del
SENAMHI gastaron 106 segundos y el dengue, las camas y las defunciones, que se piden después, quedaron sin leer. Los reportes del COEN
suman pedidos. La lectura tiene ahora 300 segundos, lo que cabe en los 6 minutos de su paso y los 10 de su trabajo. Toda fuente que tarda 15 segundos o más se
nombra en el registro. Una prueba comprueba que la lectura acabe antes de que GitHub corte el paso.

## Después: la revisión automática

Una revisión automática de los PR 364 y 369 halló cinco fallas, todas ciertas. Cada una tiene su prueba, y 8 mutaciones más fallan.

1. Sin ningún cuadro leído, el Tablero diría cero fallecidos. Fixed: la fuente sale como caída.
2. Un PDF que no se pudo convertir quedaba guardado como leído. Fixed: se pide otra vez en la corrida siguiente.
3. Una corrección del lector no llegaba a los reportes ya guardados. Fixed: cada lectura lleva la huella de su lector.
4. En la sala diaria del CDC, con menos totales que departamentos, los últimos quedaban en cero. Fixed: se rechaza la tabla.
5. En enero, con cero muertes el año anterior, la división rompía la fuente entera. Fixed: primero se comprueba el mínimo.
