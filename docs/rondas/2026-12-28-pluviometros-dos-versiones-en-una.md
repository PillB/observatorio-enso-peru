# 2026-12-28 · Dos versiones del control de pluviómetros, unidas en una

Dos sesiones siguieron a la vez la misma rama después de la cuarta revisión, sin saber una de la otra. Cada una arregló lo que
halló esa revisión y añadió lo suyo. Aquí se compararon y se unieron, y se corrigió lo que faltaba en los ríos. Las cifras de
[la ronda del 25](../ROUNDS.md) son las de ese día; las de hoy están aquí y en [estaciones-y-rios.md](../estaciones-y-rios.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Un solo encargo con dos autores a la vez no estaba en `AGENT.md` sección 6. Los dos arreglos parecían completos y cada uno perdía algo que el otro no | La comparación de R3 |
| R1 | Meta: que ninguna noche, por mala que sea, deje un valor en el día o en el aparato que no es. Perder un día es peor que tardar, y guardar uno mal es peor que perderlo. Puertas y roles: los de la ronda del 25 | `test_tras_una_noche_mala_y_una_buena_el_archivo_es_el_de_siempre` |
| R2 | El propio SENAMHI dio el caso. El 28 de diciembre su capa `prec_1_ac07d_all_points` faltó toda la mañana, y a las 10:56 de Lima se vio cómo rehace sus archivos: 17 de las 31 capas no estaban en una lectura y 13 segundos después sí, menos esa. Y en 2013 y 2014 publicó rojos más bajos para Contamana, Nauta y Requena que los que usa hoy | `test_el_error_del_servidor_se_dice_con_sus_palabras_y_sin_sus_carpetas` y `test_si_se_usa_el_de_la_ana_y_el_senamhi_publico_uno_se_dice_por_que` |
| R3 | Dos comparaciones. **Una lectura y descubrir después las capas de otro día, contra leer dos veces:** la primera falló en tres rondas seguidas, cada vez por otro caso, y se volvió a R1 (D5). **Las dos versiones,** con las mismas 224 noches, cada una leída a mitad del cambio de capas. Una guardaba días con la fecha de otro si la capa 1 ya era nueva y las demás no; la otra perdía la noche con 6 a 9 capas viejas. La unida no guarda ninguno mal: en 184 guarda, y en 40 falla, no guarda nada y la noche siguiente lo recupera | `test_un_cambio_en_cualquier_momento_no_mezcla_dos_dias_ni_cuesta_la_noche`, `test_la_capa_nueva_con_las_demas_de_ayer_no_entra_con_la_fecha_de_ayer` y `test_si_las_primeras_capas_se_leyeron_antes_del_cambio_de_dia_no_se_guarda_un_dia_por_otro` |
| R4 | El registro propio y la doble lectura tienen su decisión con cinco objeciones cada uno (D4 y D5). Lo que más cambió: un código repetido cuenta como si faltara, y lo que no se puede fechar espera en vez de entrar solo a la sexta noche (T179) | `test_un_codigo_nuevo_a_un_kilometro_de_uno_que_hoy_falta_espera` |
| R5 | Se une el código, se lee dos veces, y en los ríos se corrigen dos rojos, cuatro notas, la fecha de una crecida y los rojos que se callaban | 542 pruebas en los nueve archivos de este cambio, 149 más que el 25 |
| R6 | 227 roturas a propósito en los pluviómetros y 208 en los ríos. En marcha al escribir esto: la cuenta final va en el PR | Las mismas |
| R7 | Quinta y sexta revisión, solo de lo nuevo, por las mismas siete sesiones de solo lectura: ningún veto en ninguna, SEC aprueba y seis piden cambios. Lo que hallaron va abajo | Las de las filas de arriba |
| R8 | Segunda corrida real, el 28 de diciembre a las 09:23, tras cuatro días sin correr: la fecha la confirmó el archivo, entraron 1.747 valores, ninguno corrigió uno guardado, y hay 4 ceros dudosos (San Marcos, Cochabamba Grande, San Pedro y Tinajones). Sin verificar: ninguna estación visitada, y los rojos que solo están en PDF del SENAMHI | Sin prueba: es una corrida real, y el SENAMHI ya cambió esas capas |

**Lo que cada prueba nueva halló, y cómo quedó:**

- *Un aparato que se seguía por su lugar perdía días si otro traía su código.* Los códigos repetidos se vuelven a apartar
  después de reconocer por lugar.
- *Con los códigos cortados a cuatro letras, un aparato nuevo entraba con un código que no era el suyo.* Para saber si cambió la
  red se cuentan también los repetidos.
- *Donde hay dos aparatos, con las sumas de ayer se repartían mal de uno a cinco ceros.* Esa noche no se guarda ninguno de los
  dos.
- *El estudio de 45 años comparaba los desbordes del 29, 30 y 31 con el 28 de otros años.* Lo vio Codex en el PR. Cambian dos
  cifras de detalle, Sayán y Obrajillo, y ninguna conclusión.
- *Tres notas de ríos decían algo que su enlace no dice:* la hora de un máximo en el Rímac, lo que dijo un alcalde sobre el
  Chicama, y que el Rímac se midió después de limpiarlo.

**Lo que halló la quinta revisión, y cómo quedó:**

- *Tras cinco noches malas, a la sexta entraban días equivocados.* Cinco de siete lo vieron. La salida automática suponía que la
  fuente había cambiado, y si la falla era leer siempre a medias, guardaba mal. Se quitó: lo dudoso espera, y las capas crudas de
  90 días se vuelven a leer.
- *Un día publicado dos veces detenía el archivo 14 noches y después lo corría un día.* Se tomaba por una capa de ayer. Si la suma
  de la semana cuadra, las dos capas se leyeron juntas y el SENAMHI de verdad publicó dos días iguales.
- *Con las coordenadas redondeadas y sin códigos, siete valores iban al aparato de al lado.* Ya no se reconoce a uno por su lugar
  si falta un vecino que no trae su propia serie.
- *San Regis mostraba solo el rojo de la ANA, y faltaban dos rojos de la ANA que están en otra unidad.* Ahora se muestran todos los
  que no se usan, con su motivo, y una prueba recorre la tabla entera de la ANA.
- *El Ramis se desbordó tras las lluvias del 13 de marzo de 2025, y la medida es del 12.* La lectura decía que fue con ese caudal.

**Lo que halló la sexta revisión, y cómo quedó:**

- *En días secos, un cambio detenido a medio camino borraba días ya guardados.* Lo vieron cuatro de siete. Una capa se comparaba con
  el archivo solo en los pluviómetros con lluvia en los dos días, y en seco no hay. Ahora basta con lluvia en uno. Al buscarlo salió
  un error mío que lo agravaba: donde los días de un pluviómetro no daban la suma de la semana, se guardaba la parte que sí, y se
  olvidaba que la semana no cuadraba. Los meses inventados eran todos lluviosos, y por eso ninguna prueba lo vio. En 40 meses secos
  quedaba lluvia en otro día en 28; ahora, en 1 de 120, y un solo valor. Se probaron ocho reglas con las mismas noches y quedó la
  más corta de las que daban lo mismo.
- *La copia de una noche en que el SENAMHI no paró de cambiar se podía volver a leer, y siempre salía igual.* Lleva una marca y se
  rechaza.
- *Una fila vacía en una capa tumbaba la corrida con un error que no decía cuál era.* Ahora sale `capa_ilegible` con el nombre.
- *Si faltaba un archivo se leía ocho veces.* Basta con tres lecturas seguidas iguales.
- *El motivo por el que no se usa el rojo de San Regis no tenía enlace.* Tiene dos avisos del SENAMHI de 2025, y una prueba exige que
  sea un enlace oficial.

**Lo que hallaron las pruebas nuevas al corregirlo:** en meses inventados con noches malas al azar, 46 de 60 guardaban alguna vez
un valor en otro día. Tres reglas distintas bajaron la cuenta sin llegar a cero, siempre por los días casi secos. El patrón era
buscar el efecto. Leer dos veces quita la causa, y la regla que queda detrás se pudo hacer más corta.

**Para la próxima:** antes de seguir una rama, mirar quién más la empujó y cuándo. Dos arreglos completos de lo mismo cuestan
más que uno, porque compararlos es otra ronda. Y si una fuente puede cambiar mientras se lee, leerla dos veces antes de escribir
reglas para adivinar qué parte era vieja.
