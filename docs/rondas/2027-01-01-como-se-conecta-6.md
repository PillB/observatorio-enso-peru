# «Ruta de los alimentos», ronda 6: ¿y si El Niño dura todo 2027?

P pidió mirar cuánto puede durar este El Niño, qué le haría a las siembras, cómo se adaptan los agricultores y la industria, y el peor caso de un año entero; y traer lo que ya publicaron los expertos. La vista
nueva, «El Niño en 2027», pone arriba la tabla del ENFEN mes por mes y debajo cada siembra hasta su cosecha, en tres caminos: lo que se espera, hasta noviembre y todo el año.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Lo que ya falló: una cifra cierta que se lee mal, y una parte rota que se llevó la página. Aquí el riesgo es mayor: un peor caso dibujado en grande se lee como lo que va a pasar | `el calendario del año: tres caminos con el que se espera primero…` (`cadenas-documento.test.mjs`) |
| R1 | Hecho quiere decir: quien la mira dice que se espera que termine entre julio y agosto, sabe cuán seguro es, y la vista cambia sola cuando el ENFEN publica | `test_el_nino_en_2027_se_abre_con_lo_que_se_espera_y_el_peor_caso_no_lo_quita` |
| R2 | Desde 1950 ninguno de esta fuerza duró cálido todo el año siguiente. El peor caso junta dos años medidos, 1983 hasta agosto y 2015 desde setiembre, y va al lado de lo que da el ENFEN para setiembre: 38 de 100 de que siga y 5 de que siga fuerte | `test_cadenas_datos_duracion.py` |
| R3 | ¿Se puede decir el precio o la cosecha con seis o nueve meses? Se escribió el examen antes, y no: nada le gana a lo usual de cada mes y lo que ya venía pasando. La pantalla no da ese pronóstico | [La ronda de esa pregunta](2027-01-01-el-nino-seis-y-nueve-meses-antes.md) |
| R4 | Abajo, en «Decision red team» | La de cada punto |
| R5 | Cuatro partes nuevas, cada una con su regla y su vencimiento: cuánto dura (K22), siembras y cosechas (K24), la cadena de El Niño a la gente (K25) y qué se sembró en otros años (K26) | `cadenas-documento.test.mjs`, `test_cadenas_calendario.py`, `test_cadenas_arrastre.py` |
| R6 | Una parte que viene con el código y dejaba de pasar la revisión detenía el documento entero, con sus precios. Ahora sale sola y su renglón la nombra. Lo mismo en la pantalla: la vista que no se sabe dibujar se va, y las demás abren | `test_cadenas_ronda.py`, `test_tablero_publico.py` |
| R6, después | El calendario firmado ya no traía un campo que la vista leía, y la ruta entera quedó en blanco en el ensayo. No llegó a salir. Lo avisaron tres equipos a la vez | `test_tablero_publico.py`, con el documento de verdad |
| R6, después | Al juntar main, `tablero-alimentos.test.mjs` estaba vacío: una unión de ramas había borrado 39 pruebas, y un archivo vacío pasa. Se rehízo desde las dos ramas de esa unión | `tablero-alimentos.test.mjs` |
| R6, después | El ensayo del lunes y el calendario adelantado hasta enero de 2028 encontraron dos fallas más: la herramienta del ensayo no conocía los comunicados del ENFEN ni los informes del INEI, y cuando cambia el lector del INEI el informe, que es el mismo, no se volvía a leer | `test_cada_fuente_de_verdad_tiene_como_adelantarse`, `test_si_cambia_el_programa_se_vuelve_a_leer_el_mismo_informe` |
| R7 | El enlace «Ruta», en la lista de «Alimentos»: en un teléfono, ninguno de tres lectores simulados lo tocó primero; tocaron «Papa» en la tarjeta que dice que llega menos. Ahora está también ahí, y dice «De dónde viene la papa». En la segunda vuelta lo tocaron primero 5 de 5 | `donde se lee que de algo llega menos a Lima se abre la ruta…` (`cadenas-entrada.test.mjs`) |
| R7, después | Cuatro lectores simulados con «El Niño en 2027»: ninguno dice que durará todo el año, aunque a dos se les dio abierta en el peor caso. Los números de los botones se leían como la posibilidad de cada camino, y la frase grande callaba que hay 38 de 100 de que siga en setiembre: se corrigen | Sin prueba: es lectura, y quedó en las notas de quien prueba |
| R7, otra vez | Otros cuatro, con lo corregido: los cuatro dicen hasta cuándo y cuán seguro. El limón falla de nuevo: «casi todo», en setiembre, les suena a cosecha perdida, y solo dice de dónde vendría. En «Del mar a la gente», la caja del precio de la comida daba a todo 2027 una cifra que su fuente da para enero y febrero. Se corrigen las dos | Sin prueba: es lectura, y quedó en las notas de quien prueba |
| R7, al final | Seis lectores más, en dos vueltas, cada uno con una sola imagen y una sola pregunta abierta. El limón ya no se lee como perdido: 0 de 4, cuando eran 4 de 4. La frase grande de «Del mar a la gente» comparaba dos años con uno y se leía «este es peor que 1998»: ahora dice «en dos años» y «en un solo año», y nadie sale con eso | Sin prueba: es lectura, y quedó en las notas de quien prueba |
| R8 | Lo que no se ha probado: ninguna persona ha leído la vista, no se abrió en un iPhone ni con un lector de pantalla de verdad, y el trabajo de cada tres horas no ha corrido en GitHub | Sin prueba: es el informe de la ronda |

## Decision red team

1. **Un lector sale creyendo que durará todo el año.** `Fixed:` lo que se espera va primero y queda a la vista en los otros dos caminos. Los botones no llevan número: se leía como la posibilidad de cada uno. La frase grande da las dos de setiembre, y es la misma en los tres.
2. **Los precios de 1998 se leen como los de 2027.** `Fixed:` el renglón empieza con «En 1998», y al lado dice que en 2023 fue distinto (K22 no acepta una frase sin la otra).
3. **«83 de cada 100 kg de limón» se lee como que faltarán 83.** `Gap:` las casillas dicen una palabra y no un número, y aun así cuatro de cuatro lectores lo leyeron de primera intención como pérdida. Ahora la palabra nombra el calor; falta otra lectura.
4. **2026 repetido, que sería peor que los tres, queda escondido.** `Fixed:` va en una frase del peor caso, que dice que ningún pronóstico lo da. No es un camino: dibujado al lado de los otros parecería igual de posible.
5. **El ENFEN puede cambiar cuándo termina, y los años quedan fijos.** `Fixed:` qué camino es «lo que se espera» lo decide la fecha del comunicado, no un nombre.
6. **Los tres años se quedan cortos hasta marzo.** `Accepted:` no hay otro año más caliente con qué mirar. Se dice en el peor caso, y sale solo el 1 de abril.
7. **La temperatura de tres años no es un pronóstico del campo.** `Trade-off T1:` abajo.

8. **La cadena compara un año de este El Niño con el anterior entero.** `Fixed:` el titular y las tres cajas en puntos del PBI llevan 2026 y 2027.
9. **En 1998 el país cosechó más papa y costó el doble: la pantalla parece contradecirse.** `Gap:` la cosecha vino antes. De enero a abril, 45 % más que en 1997; de julio a setiembre, 27 % menos. Por qué el precio se dobló no se sabe: a Lima llegó 6,5 % menos, que es poco para eso. La frase espera firma.

## Lo que se descartó

* **Un pronóstico de precios o de cosechas a seis o nueve meses.** Perdió contra reglas simples en los tres exámenes.
* **El camino «se va temprano».** Ningún El Niño de esta fuerza lo hizo.
* **2026 repetido como cuarto camino.** Ningún modelo llega ahí.
* **Cuántos kilos del año pasan calor de más.** La cuenta está bien, pero al lado de los kilos que faltarían son dos cosas distintas con casi los mismos números.
* **La zanahoria.** 65 de cada 100 kilos vienen de donde no hay límite medido: su cero no hablaría de ellos.
* **Que el precio queda alto más tiempo si El Niño sigue.** De 50 veces que un precio se quedó al doble, en 23 había El Niño a los seis meses, y 11 de esas ya estaban en lo usual. No se ve diferencia.
* **Que los agricultores siembran menos cuando hace calor o sube el precio.** En 24 campañas no se ve. Con 30 % menos lluvia, la cifra oficial de papa sembrada suele ser 4 % menor.

## Lo que se paga

* **T1.** Cada camino es la temperatura de años que ya pasaron, puesta en 2027. Muestra qué siembras quedan expuestas, no qué cosecha habrá. Lo otro se probó y no se pudo.
* La cuenta de la papa es solo por el calor de las noches. La lluvia, las plagas y lo que se dejó de sembrar quedan fuera, y en 1983 pesaron más: se cosecharon 22 % menos hectáreas.
* Las partes que vienen con el código caducan. Si nadie las renueva, la pantalla se queda con menos cosas, y no con cosas viejas: el 1 de abril la cadena de los expertos se calla.
* La tabla del ENFEN llega a setiembre. De octubre a diciembre el dibujo no lleva posibilidades, porque nadie las da.
