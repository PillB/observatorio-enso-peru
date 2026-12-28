# 2026-12-28 · Viviendas destruidas y fallecidos que no hubo, y a qué lugar va cada reporte del COEN

Encargo del propietario: corregir las debilidades abiertas. Esta entrada cubre el catálogo de «Memoria de desastres», que
publicaba 119 fallecidos y 3 175 viviendas destruidas en un incendio forestal con 1 fallecido y 3 viviendas destruidas.
El lector de esta rama y sus muestras se publicaron antes, el 26 de diciembre (#298 y #303, con su entrada en [ROUNDS.md](../ROUNDS.md)). Lo que esta
entrega agrega a ese catálogo: a qué lugar y a qué emergencia va cada reporte, lo que solo cuenta un segundo reporte, las viviendas
contadas dos veces y lo que la fila y la página dicen de cada cifra. Cambian las cifras de 206 filas.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El defecto es cierto y más grande que el reporte: 148 fallecidos y 24 871 viviendas destruidas de más en 2025-2026. El catálogo reconstruido con el lector anterior y la misma cosecha sale idéntico al publicado, así que todo cambio viene de este arreglo | `test_each_figure_lands_in_its_column` falla con el lector anterior |
| R1 | Meta: que ninguna cifra salga en una columna que no es la suya, y que lo que no se entiende quede en blanco y contado. Puertas: G0, G1, G4 (cambian las fichas de la página), G5 (cambian las sumas de daños), G6 y G7. G1b se revisó también, aunque la fuente y su uso son los mismos. Roles: DOM y DSV, QRE, ARC, SEC (cambia una fila de `AGENT.md` y la lista de complejidad) y UXA (dos frases de la página) | `test_no_published_coen_record_has_more_destroyed_homes_than_people`, sobre el catálogo publicado |
| R2 | Se leyeron los PDF originales de las siete emergencias sospechosas y se midieron los 7 662 textos: cada columna termina en una sola palabra de estado o en su unidad, y cada rubro está centrado sobre sus columnas | Sin prueba: son mediciones |
| R3 | Cuatro rutas, abajo | Abajo |
| R4 | Ocho objeciones, abajo | Abajo |
| R5 | `coen_cuadro.py` reemplaza la lectura por cercanía; `cuadrosSinLeer` y `reportesLeidos` en `fuentes.json` y en el informe de cada cosecha; «sin leer» en `ImpactoReportado`; lo que solo cuenta un segundo reporte se agrega; el código del SINPAD de un reporte solo vale en el lugar de su ficha; el PDF corrige el distrito que el listado escribe mal; las cifras de toda una provincia no cuentan en un distrito (menos los fallecidos, desaparecidos y heridos: siguen en el de la ficha, y hoy no hay ninguna así); catálogo reconstruido | `test_coen_cuadro.py`, `test_historico_cosecha.py` |
| R6 | 156 mutaciones: se quitó o se movió por separado cada regla de una lista escrita a mano. Con 154 falla una prueba y con 2 (el lector sin su memoria de cuentas ya hechas) las pruebas no terminan. La lista no es completa: las revisiones encontraron catorce cambios que ninguna prueba veía, y hoy tienen la suya. Con el lector ya terminado, cuatro sesiones que no lo vieron copiaron 360 reportes al azar: coinciden las 723 cifras (el anterior daba otras en 174 de los 315 con cifras) | `test_a_random_sample_matches_a_transcription_made_without_the_reader` |
| R7 | Si el INDECI cambia el cuadro o el título de la sección, el reporte queda sin cifras, su fila dice «sin leer» y el número sube en el informe de la cosecha siguiente | `test_a_new_harvest_says_how_many_reports_were_left_without_figures` |
| R8 | Informe en el PR | Sin prueba: es un informe |

**El mismo patrón en otras partes.** Ningún otro lector de `python/enso` ni de `python/tools` asigna cifras por el encabezado más cercano. Al
comparar el catálogo antes y después salieron dos cuentas dobles, que se corrigieron: las viviendas de una emergencia que está en el
COEN y en el IDMC se sumaban (70 filas), y dos fichas del SINPAD con la misma evaluación contaban como dos emergencias si
solo una traía las vías (2 pares). Y tres de los topes automáticos de población ocultaban el defecto: «no puede haber más
personas que habitantes» bajaba a 750 los 1 950 afectados de Yunga, que en el reporte son 50.

## Decision red team

**Rutas comparadas**

| Ruta | Por qué se descarta o se elige |
|---|---|
| Agregar al lector anterior los rubros que faltan | Es lo mínimo, pero sigue adivinando por cercanía: el próximo rubro desconocido vuelve a caer en «VIVIENDA», y nadie se entera |
| No publicar daños del COEN | Quita también los ciertos: 36 fallecidos que no estaban en ninguna fila, y casi todos los daños desde junio de 2026, cuando termina la copia de la EDAN |
| Leer el PDF con la posición de cada palabra (`pdftotext -bbox`) | Da coordenadas exactas, pero la cosecha guarda solo el texto: habría que volver a bajar los 7 662 PDF, unas 11 horas a uno cada 5 s. El texto con columnas basta para el 98,5 %. Trade-off T162 |
| **Contar las columnas, repartirlas entre los rubros y dejar en blanco lo que no calza** | Elegida: lo desconocido ocupa su columna en vez de prestársela a la vecina |

1. Un cuadro con otro orden o un rubro nuevo se lee mal con seguridad. Fixed: una palabra desconocida es un rubro que no se publica;
   si dos lecturas que dan cifras distintas quedan casi igual de centradas, no vale ninguna; y nunca se publican más viviendas destruidas que personas.
2. Los fallecidos no tienen una comprobación como la de las viviendas. Trade-off T161.
3. Un reporte sin cifras se lee como «no hubo daños». Fixed: la fila dice «sin leer» en `ImpactoReportado` y en su descripción, la
   página lo explica, y se cuenta en `cuadrosSinLeer` y en el informe de la cosecha. Trade-off T160.
4. El lector se ajustó mirando los mismos cuadros con que se prueba. Fixed: la muestra de 360 se sacó después del último cambio del
   lector y sin los reportes ya mirados; sin ninguna diferencia, los mal leídos pueden ser todavía hasta el 1,3 % (límite
   superior de una cola, 95 % de confianza, con el peso de cada grupo), de los 7 277 reportes que se leen y nadie había mirado. La primera muestra, de 140, tenía ese defecto. Las coincidencias exactas con la EDAN
   también suben en todas las columnas que esa evaluación trae.
5. Al quitar viviendas falsas, las cifras publicadas bajan y alguien puede leerlo como que se borraron daños. Fixed: la página de la
   metodología tiene la tabla de antes y ahora, con la causa.
6. Lo publicado antes ya lo copió alguien. Gap: no se sabe quién bajó los CSV; se cuenta en la página de la metodología.
7. Dos reportes de una emergencia dicen cosas distintas y se suman. Fixed: del segundo solo pasa lo que el primero no trae, un
   damnificado no se vuelve a contar como afectado (`test_a_second_coen_report_adds_only_what_the_first_does_not_count`), y la fila
   dice las cifras que no se usaron.
8. Un cuadro muy ancho deja al lector buscando sin fin. Fixed: ya no prueba todas las combinaciones de columnas;
   `test_a_table_wider_than_any_real_one_is_answered_in_time` lo mide.

**Lo que hallaron las revisiones de la primera versión** (seis sesiones; una la vetó) y se corrigió: 116 reportes con otro título
o que no son un cuadro ni se leían ni se contaban (70 se leen ahora); una fila sin leer se veía igual que una sin daños; el
fallecido de Tambo se perdía porque solo lo cuenta el segundo reporte, y esta entrada lo contaba entre los que no hubo; las
infecciones respiratorias salían como heridos sin decirlo; la muestra de 140 no medía el error; el porcentaje sin leer se
calculaba sobre reportes que aún no tienen texto; el lector podía tardar sin límite con un cuadro muy ancho; de dos filas
repetidas se quedaba la que no trae las vías; y las coincidencias con la EDAN no decían de cuántas. El detalle, en el PR.

**Lo que halló la segunda revisión** (cinco sesiones nuevas; una vetó) y se corrigió: al agregar lo que solo cuenta el segundo
reporte, ocho filas tomaron daños de otro distrito, porque el reporte traía el código del SINPAD de otra emergencia; una helada
sumaba a las mismas personas como lesionadas y como afectadas; las cifras sin unidad se perdían sin decirlo; las fichas «SI/NO»
marcadas se veían igual que un reporte sin daños; un cuadro que pasara a la sección 3.2 no se contaba; una línea enorme tardaba
minutos; y la comparación con la EDAN decía solo la mitad que mejor coincide. La unión por el código sin mirar el lugar venía de
antes de este cambio: la agregación solo la hizo visible.

**Lo que se halló al comparar el catálogo reconstruido fila por fila** y se corrigió: cuatro reportes que nombran un distrito
desconocido para el nomenclátor se unieron a la ficha de otro distrito de su provincia (Cayna tenía las tres viviendas destruidas
de San Francisco de Mosca); quince filas tenían en un distrito las cifras de toda su provincia; el Callao, que el COEN escribe como
Lima, quedaba en el departamento de Lima; y 39 títulos del listado nombran un distrito que su propio PDF desmiente. Son el mismo
defecto que el del código: tomar una sola señal del lugar sin compararla con las otras que trae el reporte. Ninguna prueba lo veía,
porque todas usaban reportes cuyo título, cuadro y código coinciden; ahora
`test_no_published_row_takes_its_damages_from_a_report_of_another_place` recorre el catálogo entero.

**Lo que halló la tercera revisión** (cuatro sesiones nuevas; ninguna vetó) y se corrigió:

- La regla de que un incendio solo se une a otro incendio cambiaba también, sin decirlo, los indicadores de prevención, que usan la
  misma función: 1 581 emergencias menos con el peligro ya documentado, y 648 menos tras una declaratoria en 2024. Ahora cada uso
  tiene la suya y esos indicadores se cuentan como antes.
- Un reporte de dos distritos daba a uno las viviendas del otro, por su cuadro de ubicación.
- Un segundo reporte con el código de otra emergencia sumaba sus cifras a la fila. Ahora solo se dicen.
- Un incendio de octubre en Langui iba a la fila de uno de julio porque el reporte repite el código. Lo mismo en Huancavelica, San
  Pedro y Omate.
- La fila decía que otro reporte «agrega» una cifra que la EDAN reemplazó después, o que una cifra «no está» cuando sí está. Las
  frases dicen ahora solo qué cuenta el otro reporte.
- Los reportes que marcan daños en cultivos o en una lista se veían igual que uno sin daños, y las hectáreas de toda una provincia
  salían en la ficha de un distrito sin que se viera la explicación.
- Los 350 km de vías dañadas en Celendín se publican como 350 metros: el camino entero tiene unos 20 km.

**Lo que halló la cuarta revisión** (las mismas cuatro partes, otras sesiones; todas aprueban) y se corrigió:

- Entre dos reportes ganaba el de fecha anterior, aunque el otro trajera el código de la fila: Chumpi tenía 4 hectáreas y su reporte
  dice 200. Ahora va primero el del código. Cambian las cifras de 19 filas.
- La ficha del sitio cortaba la descripción antes de la corrección del observatorio y de lo que cuenta otro reporte. Ahora los muestra
  aparte, también en 442 fichas con una corrección que ya salía cortada.
- Tres reglas nuevas no tenían prueba en su borde, y la tabla de alias dejaba en la provincia distritos con una sola lectura posible
  (Baños del Inca, Ascención, Kichki).
- La objeción más fuerte de dos sesiones: el error de la unión no estaba medido. Ahora se mide en cada construcción, escondiendo el
  código de los reportes que lo traen.

**Lo que halló la quinta revisión** (las mismas cuatro partes, solo sobre lo anterior; todas aprueban) y se corrigió:

- La ficha cortaba cada nota a los 260 caracteres. En Carapo (1997) quedaba «sería el desastre climático más mortal del Perú» y se
  perdía que ninguna otra fuente lo cuenta; en Celendín no se leía que los 350 metros están sin confirmar. Ahora se corta a los
  420 (43 de 631 notas siguen cortadas, casi todas solo en la cita de la población), y también van aparte las notas de un reporte
  que no se pudo leer o que no dice cuánto.
- Un reporte con el código de un incendio que ya terminó iba primero y podía quitarle el lugar al de su propia fecha. Va en el segundo
  turno. No pasa en ninguna fila publicada.
- Entre dos reportes con el código de la fila no estaba escrito cuál vale (T166), ni que la medida de la unión no ve las emergencias
  que no tienen fila, ni cuántas hectáreas faltarían en los totales (T163).
- El corte de la ficha y 13 alias no tenían prueba.

Una sexta, corta, confirmó esos arreglos y pidió tres precisiones en T163, T166 y la página de la metodología. El revisor automático
del PR halló otra falla: un reporte sin código borraba el que la fila ya había tomado, y el siguiente con ese mismo código se
descartaba como de otra emergencia, con sus fallecidos. Corregido; no pasa en ninguna fila publicada.

**Queda pendiente:**

- En la próxima construcción: que la revisión de Carapo empiece por «sus cifras no se suman», y que las notas digan «km de vías 350 →
  0,35» y no «KmVias 350 → 0.35».
- Que el reporte con el código de un incendio anterior espere también a los demás del COEN. Si llega antes que otro de sus mismos
  días y sin código, le da sus cifras al incendio viejo. Ya pasaba antes, y no pasa en ninguna fila publicada.
- Que una persona mire dos reportes cuyo código es de una ficha de otra fecha, y que tienen otra ficha en la suya: p0717-2025
  (Congalla, 0,22 km de vías) y c3728-2026 (Pallasca, 0,04 km).
- Cuatro cifras de menos de un metro o de 70 metros cuadrados se redondean a cero sin que la fila lo diga (c11010-2025, c12421-2025,
  sinpad-273417 y sinpad-261946).
- Que una persona compare una muestra de cuadros con el PDF (las sesiones copiaron del texto; de los PDF solo se abrieron siete,
  porque el portal del INDECI no respondió el 25 ni el 28 de diciembre) y diga si las cifras son las mismas (sección 7 de
  [REVIEW_ROLES.md](../process/REVIEW_ROLES.md): la lectura de una IA no cierra del todo G5).
- 273 filas propias del COEN, casi todas de antes de 2025, nombran un distrito mal escrito o con un nombre que se repite en su
  departamento (Huachocolpa, Pampas), y quedan en la provincia o el departamento.
- Una copia más nueva de la capa del GEOSINPAD: la que se usa termina en mayo de 2026.
- `obtenido` de una fuente a medias dice la fecha en que se armó el catálogo y no la de la descarga
  (`snapshot` en `build_historico.py`). Aquí se dejó a mano la fecha verdadera, 12 de noviembre.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T160 | 2026-12-25 | Si un cuadro de daños del COEN no se entiende, el reporte entero queda sin cifras en el catálogo | Los daños ciertos de 116 reportes de 2025 y 2026 no están en los totales, aunque parte de su cuadro se entienda; el de Acopia (Cusco, 12-10-2026) dice «1 persona fallecida» en una lista | Publicar solo la parte entendida puso 63 viviendas destruidas en Ica que eran de otra columna. El número se publica en `cuadrosSinLeer`, sale en el informe de cada cosecha, y las 64 filas sin cifras de otra fuente dicen «sin leer» | Si pasa del 3 % de los reportes con texto (una prueba lo exige); hoy es el 1,5 % |
| T161 | 2026-12-25 | Las viviendas destruidas se comprueban contra las personas del mismo cuadro; los fallecidos, no | Un fallecido mal leído solo se notaría si el resto del cuadro no calza, o a ojo | No hay una regla cierta: 2 de los 132 reportes con fallecidos no los mencionan en su descripción, y son ciertos | Cuando haya una copia nueva de la evaluación oficial (EDAN) con que compararlos |
| T162 | 2026-12-25 | El cuadro se lee del texto con columnas (`pdftotext -layout`) y no de la posición exacta de cada palabra (`-bbox`) | Los 116 reportes sin leer quizá se leerían con las posiciones, y hay que adivinar qué rubro va sobre qué columna | La cosecha guarda solo el texto: habría que volver a bajar los 7 662 PDF, a uno cada 5 s (unas 11 horas), y mantener dos lectores. Con el texto coinciden los 360 reportes de la muestra | Antes del 31 de marzo de 2027, o si los que no se leen pasan del 3 %: guardar también las posiciones de los PDF nuevos y volver a bajar solo los que no se leyeron |
| T163 | 2026-12-28 | Un reporte del COEN sin código se une a la ficha del SINPAD de su mismo distrito, peligro y días, y no se publica como otra emergencia | De las 17 filas que suman lo que cuenta un segundo reporte, en 15 los dos nombran localidades distintas: casi siempre son dos eventos en una fila (Tambo, octubre de 2026). Lo que los dos cuentan entra una vez, así que los totales pueden quedar cortos: en otras 93 filas el segundo reporte da otras cifras y no se suma (1 565 hectáreas; 422 son de reportes con el mismo código, o sea de la misma emergencia). Las cifras de 13 segundos reportes con un código que no está en el catálogo (61 damnificados, 14 afectados, 2 heridos, 13 viviendas, 88,7 hectáreas, 0,14 km de vías y 2 colegios) no están en ningún total. Con el código escondido, la regla lleva a otra fila 4,3 de cada 100 reportes; eso no mide las emergencias que no tienen fila | Publicarlos aparte contaría dos veces la emergencia que el SINPAD registra después, o con otro nombre de localidad. El distrito es el correcto, y la fila cita todos los reportes y dice sus cifras | Con una copia de la EDAN posterior a mayo de 2026: comparar esas 17 filas con ella |
| T164 | 2026-12-28 | El total de una provincia que da el COEN se suma aunque algunos de sus distritos tengan su propia evaluación | Una parte de las hectáreas de las heladas de diciembre de 2025 en cuatro provincias de Huánuco está contada dos veces | Los reportes no dicen qué distritos incluye el total, y restar las ocho fichas supondría que los incluye todos | Si el INDECI publica la evaluación por distrito de esas heladas |
| T165 | 2026-12-28 | Donde hay evaluación oficial (EDAN), sus cifras reemplazan las del COEN, también cuando trae menos fallecidos | 20 fallecidos que el COEN cuenta en 10 emergencias de 2025 y 2026 no están en los totales, porque la EDAN no trae ninguno | La EDAN es la evaluación final y así se tratan todas las demás columnas; tomar siempre el mayor sumaría errores de los reportes preliminares. El enlace al reporte está en la fila | Cuando una persona revise esas 10 emergencias con el INDECI |
| T166 | 2026-12-28 | Si dos reportes del COEN traen el código de la misma ficha, valen las cifras del primero por la fecha de la emergencia (el mismo día, el complementario antes que el preliminar) y no las del último que se publicó | En 21 filas los dos dan cifras distintas, y en 14 no hay una evaluación oficial (EDAN) que las reemplace. Dos del mismo tipo y día quedan en el orden del texto de su número, que no dice cuál es mejor (en Alto Pichigua, 300 hectáreas y no 350) | De las 7 con EDAN, en 3 queda entre los dos reportes; de las otras 4, 3 se parecen más al último y 1 al primero: muy pocas para cambiar la regla. La fila dice las cifras del otro reporte | Con una copia de la EDAN posterior a mayo de 2026: repetir la cuenta y, si gana el último, cambiar el orden |
