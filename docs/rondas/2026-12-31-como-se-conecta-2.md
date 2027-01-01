# «Cómo se conecta», ronda 2: de dónde dejó de llegar, y un pronóstico simple con un margen cierto

Ya hay cifras de verdad: de qué departamento y provincia salió lo que llega a Lima, el precio de una variedad con nombre, las noches en los valles de Lima y un
pronóstico simple que dice su margen. Ningún vínculo está medido todavía.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas propias de esta tarde que se repiten fácil: sumar provincias y llamarlo el total de la región (faltaban 201 t de 4 100), y una frase que le ponía dueño a toda la papa que falta | `test_cadenas_origenes.py` |
| R1 | Hecho quiere decir: los lugares suman el total, el precio es uno que alguien pagó, y un pronóstico desmentido lo dice | `cadenas-documento.test.mjs` |
| R2 | Del 1 al 27 de diciembre la región Lima mandó 4 100 t de papa al Gran Mercado Mayorista; en esos días de 2019 a 2025, de 16 667 a 22 435. El resto del país mandó 18 % más que en 2025 y no alcanzó: el total bajó 15 %. Lo confirmó otra lectura de la fuente, hecha aparte. **La causa no está medida** | Sin prueba: es una lectura de la fuente, repetida por quien valida |
| R3 | Pronóstico simple: repetir el último día con un margen parejo contenía 73 de cada 100 precios, y se piden de 75 a 85. Abrirlo según cuánto se viene moviendo el precio lo llevó a 78; corregirlo cada lunes según cuánto falló, a 76, con 2,7 % menos de pérdida. Va la segunda, por la regla escrita antes de correrlas: la de menos pérdida entre las que cumplen ([ronda del pronóstico](2026-12-31-pronostico-simple.md)) | `test_cadenas_pronostico.py` |
| R4 | Cinco formas de engañar con estas cifras, cerradas: mostrar como precio un índice que nadie pagó; juntar departamentos y provincias en una sola suma; callar lo que pasó después del pronóstico; promediar las noches con un valle menos; y mostrar toneladas completadas por el modelo | `cadenas-documento.test.mjs` |
| R5 | `origenes.py`, `calor.py`, `reciente` y `paso` en el documento, y el pronóstico simple | `test_cadenas_documento.py` |
| R6 | 43 mutaciones, las 43 cazadas; cinco vivieron en la primera pasada y cada una pidió un caso nuevo. La vara más dura la puso el limón: con el pronóstico hecho el 27 de diciembre, el 30 pasó de 1,94 a 5,47 soles y salió del rango de 95 % | `test_lo_que_ya_paso_va_al_lado_del_pronostico_tambien_si_lo_desmiente` |
| R7 | Si la fuente deja de dar una variedad, un valle o las hectáreas del censo, el programa se detiene y la nombra | `test_sin_los_valles_o_sin_sus_hectareas_falla_con_el_nombre` |
| R8 | Falta: la firma de quien valida el pronóstico, la pantalla y el primer vínculo medido. El calor de los valles es una estimación y no prueba que sea la causa | Sin prueba: es el informe de la ronda |

## Lo que se descartó

* **Ensanchar el margen por igual hasta que contenga 80.** No se corrió: con el mismo ancho para todas, las semanas quietas dirían menos de lo que se sabe y las movidas seguirían cortas.
* **Medir el calor con las semanas desde 2019.** Hay un solo año caliente, 2023: contaría semanas y no hechos. Se hará por campaña, con décadas de cosechas.
* **Esconder el pronóstico del limón hasta el 4 de enero.** Ya se sabe que falló. Se muestra con el precio real encima: enseña qué es un margen mejor que cualquier explicación.
