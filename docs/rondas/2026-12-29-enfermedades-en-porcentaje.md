# Las enfermedades en porcentaje, y un mapa que muestra dónde hay más casos (29 de diciembre de 2026)

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El encargo: en «Enfermedades» tiene que verse cuánto cambió cada una entre semanas y cuánto desde noviembre; y al abrir el mapa se tiene que ver qué departamento tiene más infectados, porque en azul todo parecía del mismo tono | `test_la_primera_vez_abre_con_lo_que_suma_desde_noviembre_y_cada_boton_cambia_numero_y_variacion`, `test_el_mapa_del_dengue_deja_ver_que_departamento_tiene_mas` |
| R1 | Quien decide a las 7 de la mañana lee si la enfermedad acelera y a dónde mandar ayuda. Papeles: epidemiología, QRE, diseño | Las dos de arriba |
| R2 | Las dos últimas semanas del CDC todavía suben: 7510 contra 21.620 diría −65 % cuando el dengue crece. Solo se comparan semanas completas | `compara la última semana completa con la anterior y con la primera de noviembre` |
| R3 | «Desde noviembre»: 1, comparar el acumulado con el de 2025 (ya estaba: +5199 %, no dice cómo va hoy). 2, el crecimiento de la suma (siempre sube). Elegida 3: la última semana completa contra la del 1 al 7 de noviembre. Mapa: 1, solo cambiar de colores (Lima seguía igual que otros tres). 2, círculos por tamaño (tapan la costa norte). Elegida 3: por casos, con un tono solo para el primero, su borde y su cifra | `el departamento con más casos es el único del último tono…` |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | `variacion.js` calcula, `variacion-vista.js` la escribe y `capa-casos.js` arma el mapa. La ventana suma dos tablas: semana por semana y por departamento | `semana por semana: la que aún puede subir va sin porcentaje…` |
| R6 | La primera versión llevaba el porcentaje en grande. Las dos partes acordaron el total en grande y los dos cambios debajo: «+121 % vs. 1.ª sem. nov», y no «desde nov», que al lado de un total se lee como si hubiera crecido el total. En una portátil baja con letra ancha se pasaba 5 px; se acortó el texto. En la sala los dos cambios no caben: va solo el de la semana | `test_con_un_dia_de_verdad_la_pantalla_entra_en_cada_periodo`, `test_en_la_sala_va_el_cambio_de_la_semana_y_no_alarga_la_pantalla` |
| R6 | «Dengue frente a su peor semana» ponía primero a Arequipa, con 14 casos y 5 en su peor semana. Si ninguna de las dos semanas llega a 30, ya no se comparan | `frente a su peor semana, 14 casos contra 5 no se comparan, y 30 contra 5 sí` |
| R6 | La revisión automática y pillb1 hallaron que «menos de 5» se decía sin saberlo, que sin Lima se nombraba a otro como el primero, que las muertes elegidas saldrían en %, y que el círculo (7218) y el color (6009) eran de semanas distintas. Se corrigieron los cuatro. El círculo se quitó del todo: la tarjeta abre el mapa por casos y la ventana escribe de qué semana es su cifra. «Por habitante» usa la misma semana completa | `sin número no se dice «menos de 5»…`, `si no llegó el departamento con más casos…`, `las muertes no van en porcentaje…`, `test_hoy_deja_las_enfermedades_en_cantidad` |
| R6 | La segunda revisión halló que unas muertes elegidas en «Personalizar» salían en el mapa con los casos de la semana, que al tocar un departamento faltaba su cantidad y que la sala no decía hasta qué día llegaba cada cambio. Se corrigieron | `unas muertes elegidas en «Personalizar» conservan sus lugares…`, `test_el_mapa_del_dengue_deja_ver_que_departamento_tiene_mas`, `test_en_la_sala_va_el_cambio_de_la_semana_y_no_alarga_la_pantalla` |
| R6 | La tercera revisión halló que la ventana de la neumonía mostraba 25 departamentos «sin número» cuando la fuente solo da el país, y que se perdía cuántos departamentos están en rojo. Se corrigieron | `si la fuente solo da el país, la ventana no inventa 25 departamentos…`, `test_al_pie_del_tema_se_dice_en_cuantos_departamentos_esta_en_rojo` |
| R7 | T560 a T566. Se saltan los que ya usan otros cambios abiertos: T530 a T542, T550 y T551 | Ver abajo |
| R8 | Falta el mapa por casos de las respiratorias: el CDC no da su historia semanal por departamento, y siguen por habitante | Ninguna |

## Con los datos del 29 de diciembre

| Enfermedad | Última semana completa | Contra la anterior | Contra la del 1 al 7 de noviembre |
|---|---|---|---|
| Dengue | 21.590, al 12 dic | +11 % | +121 % |
| Leptospirosis | al 12 dic | +15 % | +40 % |
| Neumonía | al 5 dic | +3 % | +15 % |
| Diarrea | al 5 dic | −5 % | +1 % |

Lima tiene 6009 casos de dengue en esa semana, 28 % del país, y subió 35 %. El promedio del país no lo dejaba ver.

## Compensaciones

- **T560.** El cambio de una semana salta más que el de un mes. Por eso va siempre con el de noviembre al lado, y sin decimales.
- **T561.** La última semana completa tiene más de dos semanas de atraso. La tarjeta dice hasta qué día llega; se prefiere tarde y cierto.
- **T562.** Los dos porcentajes son los mismos en los tres periodos; con el periodo cambian el total, los fallecidos y el color. La flecha sigue al cambio de la semana y su texto lo dice: no es el semáforo. «Hoy» queda como estaba.
- **T563.** El cambio contra 2025, de donde sale el color desde noviembre, pasa al primer renglón de la ventana. En la tarjeta no cabe con los otros dos.
- **T564.** Contar casos favorece a los departamentos con más gente. Es la pregunta que se hizo; «Por habitante» queda a un toque.
- **T565.** Los tonos se miden contra el que tiene más: el mismo color no vale lo mismo otro día. La leyenda escribe los cortes de hoy, y cada departamento desde el segundo tono lleva su cifra.
- **T566.** Cuántos departamentos están en rojo sale de la tarjeta de una enfermedad y va al pie del tema; en una ventana de menos de 800 px de alto, en el botón del tema. En la sala no se ve el cambio desde noviembre: con un renglón más, la pantalla se pasaba 38 px. Con una letra más ancha se pasa 31; sin este cambio, 33.

## Decision red team

1. Se compara una semana a medio contar y parece que el dengue cae. Fixed: esas semanas no entran, y en la tabla dicen «puede subir» (`compara la última semana completa…`).
2. De 2 a 6 casos sale «+200 %» y alarma. Fixed: debajo del mínimo que ya usa el semáforo no hay porcentaje (`lo que no se puede comparar no lleva porcentaje`).
3. La historia empieza a mitad de noviembre y se toma otra semana como la primera. Fixed: no se dice nada de noviembre (`si la historia empieza después…`).
4. Un departamento con menos de 5 casos deja ver su número en el mapa o en la tabla. Fixed: dice «sin número» y va con la trama, porque también se ocultan algunos con 5 o más y puede faltar la semana (`sin número no se dice «menos de 5»…`).
5. Quien notifica más rápido sale primero por la semana que aún sube. Fixed: el mapa usa la misma semana completa de la tarjeta (`el departamento con más casos es el único…`).
6. Dos empatan y el mapa señala a uno. Fixed: van los dos (`si dos empatan, los dos van como primeros`).
7. La fuente deja de traer la historia por departamento y el mapa queda vacío. Fixed: vuelve a la capa por habitante, también si falta uno que podría ser el primero (`si no llegó el departamento con más casos…`).
8. Quien no distingue colores no ve al primero. Fixed: lleva borde grueso, su cifra más grande y su nombre en la leyenda (`test_el_mapa_del_dengue_deja_ver…`).
9. Un color de enfermedad se confunde con un aviso oficial. Fixed: no se usan el amarillo, el naranja ni el rojo.
10. Alguien lee «+121 %» como el crecimiento de lo acumulado. Fixed: dice «vs. 1.ª sem. nov», y la ventana escribe las dos cantidades (`test_la_primera_vez_abre…`).

## Mutaciones

Se rompió el código a propósito y cayó al menos una prueba cada vez: comparar con dos semanas antes, quitar el mínimo, aceptar una historia que empieza después del 1 de noviembre
(la prueba no lo veía; se le agregó el caso del 3 de noviembre), tratar como completa la semana que aún sube, bajar los cortes de los tonos, dar el número de quien tiene menos de 5
y quitar el mínimo de 30 casos.
