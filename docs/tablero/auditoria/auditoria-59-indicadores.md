# Auditoría de la página «Umbrales del semáforo»: 59 indicadores

_Segunda parte del pedido del PR 234. Preparado el 29 de diciembre de 2026, con datos leídos el 28._

La página es una propuesta de trabajo de este observatorio. No es un aviso oficial, y ningún corte está decidido.

## Qué se pide

El mismo método de la primera parte: las cuatro comprobaciones de cada cifra, las 12 vueltas de cada indicador y el mismo formato de informe, en el PR 234. Se revisan los 59 indicadores, uno por uno, y también:

- los colores: `motor.js`, dentro de la página, aplica los cortes. Compararlo con `gravedad.js` del repositorio;
- los cambios que muestra cada ficha: día, semana, mes, trimestre, semestre y año;
- la banda «rango habitual»: promedio ± 2 desviaciones estándar de los 28 días, 12 semanas o 12 meses anteriores;
- los textos: que cada frase sea cierta y que la cita diga eso.

Primero, los hallazgos que cambian un color o que harían decidir mal a alguien. Los cortes no se cambian: los deciden los expertos. Si uno parece mal, es un hallazgo con su evidencia. Los indicadores que salen bien también se informan, y lo que no se pudo comprobar, con el motivo.

**Archivos:** `umbrales-del-semaforo.html` es la página completa; se baja y se abre sin conexión, y sus datos están en `window.DATOS`. Este documento trae, de cada indicador, qué dice, cálculo, código, fuente, unidad, escala, cortes, motivo y límites. Si falta el código de una serie que solo está en la página, pídanlo en el PR.

## Lo que ya comprobamos, y cómo

Es para no partir de cero. No reemplaza la revisión.

- Las muertes y los hospitalizados por cada 100 casos (dengue y leptospirosis) se recalcularon desde las series semanales: 48 semanas de cada uno, sin diferencias.
- Los departamentos donde crece 50 % o más: 50 semanas por enfermedad, con una diferencia en dengue (semana del 16 de agosto). Viene de Ica: la semana anterior tuvo entre 1 y 4 casos, y ese número no se muestra.
- En dengue y leptospirosis, los departamentos suman el total del país en todas las semanas en que ninguno tiene conteos ocultos.
- La banda se recalculó aparte en 50 indicadores, sin diferencias.
- La vía por la que se leyeron las fuentes es la misma en casi todos. Por eso falta, sobre todo, la comprobación contra la fuente original y contra un segundo documento.

## Dudas conocidas

1. **Cortes con poca historia:** electricidad (29 días), conexiones sin agua (27 días) y vías (9 días). Son puntos de partida.
2. **Conteos que dependen de quién anota:** agua (EPS Grau no anota desde el 11 de diciembre), luz (las empresas anotan tarde) y camas (cada vez declaran más hospitales).
3. **Camas:** se quitaron días y hospitales con datos dudosos, unos por regla y otros a mano. Conviene revisar ese criterio.
4. **La página y el Tablero no siempre cuentan lo mismo:** cortes de agua del día frente a cortes en curso; cortes de luz del día frente a 24 horas; nombres distintos para las mismas camas. La lista está en «Código».
5. **ICEN y Niño 1+2:** los cortes del ICEN son de tres meses. Usarlos en un dato semanal es criterio nuestro.
6. **Dengue por semana:** une dos fuentes, el Observatorio de Clima y Salud hasta 2025 y la sala diaria en 2026.
7. **Demanda eléctrica:** el 24 de diciembre se compara con la Navidad de 2025.
8. **Contraste con daños pasados:** el de dengue se apoya en un solo brote.
9. **Lluvia por distrito:** es el pronóstico de 24 horas del SENAMHI, no la probabilidad corregida del #399.
10. **Siete indicadores sin banda:** cuatro sin historia (`rio-umbral`, `fallecidos-lluvias`, `fallecidos-huaicos`, `desaparecidos-huaicos`) y tres de vías, con nueve días.

## Desde la entrega de las 7:57 de esta mañana

- En la página: el gráfico pasó arriba, con su banda, y el texto se revisó en español del Perú. Se corrigieron tres textos: cuántos días usa la banda, «60 años o más» en neumonías (decía «mayores de 60») y la fecha de las 15 estaciones de río.
- En la página, después de la revisión de las 10 dudas: diarreas, neumonías y respiratorias dejan fuera de los cambios sus dos últimas semanas, como el Tablero; se corrigieron los motivos de dengue, leptospirosis, camas con dengue y UVICLIN, y se nombra a EMAPICA en los cortes de agua. Ninguna regla de color cambió.
- En el sitio: #399 (lluvia de más de 20 mm corregida), #408 (electricidad, lagunas y radar) y #414 (viviendas destruidas y revisión de estaciones). **No cambian las series de esta página**, que se leyeron el 28 de diciembre.

## Cómo leer las fichas

- «Crecimiento en 2 semanas»: las 2 últimas semanas completas contra las 2 anteriores. «Cambio frente al año pasado»: las 2 últimas semanas completas contra las mismas del año anterior. Los períodos que todavía pueden cambiar no entran en esas cuentas.
- «Solo en la página»: el sitio no muestra ese indicador, y su cálculo no está en el repositorio.
- Todos los cortes están en estado «propuesta». Nadie ha guardado una decisión todavía.

## Enfermedades (18)

### Casos de dengue por semana · `dengue-se`

- **Qué dice:** Casos confirmados y probables según la semana en que empezaron los síntomas.
- **Cálculo:** Total del país de la sala diaria, por semana epidemiológica. En departamentos, de 1 a 4 casos queda sin dato. De 2018 a 2025, suma de los 25 archivos del Observatorio de Clima y Salud del CDC.
- **Código:** `ext_diaria.py`
- **Fuente:** CDC Perú (MINSA), https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=dengue
- **Unidad y escala:** casos. Personas enfermas en 7 días, de domingo a sábado. No es acumulado. Todo el país
- **Datos:** por semana; 469 valores, del 2017-12-31 al 2026-12-20. El último es 7510; los 2 últimos períodos todavía pueden cambiar.
- **Lo malo es que:** sube
- **Rojo:** casos por 100 000 en 2 semanas ≥ 150 **o** casos por 100 000 en 2 semanas ≥ 50 y crecimiento en 2 semanas, % ≥ 25 **o** casos por 100 000 en 2 semanas ≥ 10 y crecimiento en 2 semanas, % ≥ 100
- **Ámbar:** casos por 100 000 en 2 semanas ≥ 50 **o** casos por 100 000 en 2 semanas ≥ 10 y crecimiento en 2 semanas, % ≥ 25 **o** crecimiento en 2 semanas, % ≥ 100
- **Mejora:** crecimiento en 2 semanas, % ≤ -20
- **Mínimo para medir crecimiento:** 30
- **Por qué ese corte** (sustento nuestro): Junta cuánto hay y qué tan rápido sube, para que pasar de 1 a 2 casos no salga en rojo. No hallamos un corte publicado para dos semanas: 150 y 50, igual que los de crecimiento, son juicio nuestro. Como referencia, el boletín de salud de Mato Grosso del Sur (Brasil) llama alta a una incidencia de más de 300 casos por 100 mil habitantes y media desde 100, pero suma todo lo que va del año. Con estos cortes, el país habría estado en rojo 4 semanas en 2023 y 5 en 2024, los años de las epidemias, y ninguna entre 2018 y 2022.
- **Citas del corte:** Boletín de Mato Grosso del Sur, https://agenciadenoticias.ms.gov.br/wp-content/uploads/2026/08/Boletim-Epidemiologico-Dengue-SE32-2026.pdf
- **Contraste con daños pasados** (contrastado): En este brote las muertes por dengue pasaron de 6 por semana desde la semana del 11 de octubre y llegaron a 93. El ámbar salió dos semanas antes, el 27 de setiembre. El rojo salió el 1 de noviembre, cuando ya morían 19 personas por semana. Los datos se completan con unas dos semanas de atraso, así que en la práctica cada color se ve más tarde. Es un solo brote, así que orienta y no prueba. ¿Actuamos desde el ámbar, o adelantamos el rojo? Abajo hay un corte más temprano para comparar.
- **Límites que ya declara:** De 2018 a 2025, del Observatorio de Clima y Salud del CDC; 2026, de la sala diaria. Las dos últimas semanas todavía suben. En departamentos, los conteos de 1 a 4 casos no se publican.
- **Corte alterno en la página:** {"titulo": "Para comparar: un rojo más temprano", "texto": "Agrega una regla al rojo: 15 casos por 100 mil en dos semanas y, además, 25 % más que en las dos anteriores. Las reglas de ahora se quedan.", "regla": [{"mira": "tasa", "desde": 15}, {"mira": "crece-2", "desde": 25}], "cab": ["Primera semana en rojo, Perú", "Corte de ahora", "Más temprano"], "filas": [["2023", "30 abr", "19 mar"], ["2024", "18 feb", "28 ene"], ["2026", "1 nov", "27 set"], ["Muertes esa semana de 2026", "19", "5"], ["Semanas en rojo desde 2018", "15", "29"], ["Departamentos en rojo hoy", "12", "13"]], "pie": "Con los dos cortes, los años sin brote nacional no tienen ninguna semana en rojo en el país. En los departamentos sí hay más avisos: por ejemplo, 88 semanas en rojo contra 43 en 2020, sumando todos. Lo elegimos mirando esos mismos brotes, así que falta probarlo en uno nuevo."}
- **Cortes por periodo (propuesta):** El ritmo es el de los cortes de dos semanas que ya se propusieron, partido entre dos: el total cambia con las semanas, el color no. El crecimiento que se pide en cada periodo es el que en la historia del país pasa más o menos tan pocas veces como el corte de dos semanas.
  - Desde el 1 de noviembre (del 1 nov al 12 dic). Rojo: 75 por 100 mil a la semana o 25 por 100 mil a la semana y sube 100 % frente a las mismas fechas del año pasado. Ámbar: 25 por 100 mil a la semana o 5 por 100 mil a la semana y sube 100 % frente a las mismas fechas del año pasado. Sale rojo: 44,1 por 100 mil a la semana; +4 722 % frente al año pasado.
  - Último mes (del 15 nov al 12 dic). Rojo: 75 por 100 mil a la semana o 25 por 100 mil a la semana y sube 45 % frente a las 4 semanas anteriores o 5 por 100 mil a la semana y sube 250 % frente a las 4 semanas anteriores. Ámbar: 25 por 100 mil a la semana o 5 por 100 mil a la semana y sube 45 % frente a las 4 semanas anteriores o sube 250 % frente a las 4 semanas anteriores. Sale rojo: 50,8 por 100 mil a la semana; +97,8 % frente al anterior.
  - Última semana (del 6 dic al 12 dic). Rojo: 75 por 100 mil a la semana o 25 por 100 mil a la semana y sube 15 % frente a la semana anterior o 5 por 100 mil a la semana y sube 70 % frente a la semana anterior. Ámbar: 25 por 100 mil a la semana o 5 por 100 mil a la semana y sube 15 % frente a la semana anterior o sube 70 % frente a la semana anterior. Sale ámbar: 62,3 por 100 mil a la semana; +11,4 % frente al anterior.

### Hospitalizados por dengue, por semana · `dengue-hospital-se`

- **Qué dice:** Personas hospitalizadas, por semana.
- **Cálculo:** Total del país de la sala diaria, por semana.
- **Código:** `ext_diaria.py`
- **Fuente:** CDC Perú (MINSA), https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=dengue
- **Unidad y escala:** personas. Personas hospitalizadas en 7 días. No es acumulado. Todo el país
- **Datos:** por semana; 51 valores, del 2026-01-04 al 2026-12-20. El último es 578; los 2 últimos períodos todavía pueden cambiar.
- **Lo malo es que:** sube
- **Rojo:** casos por 100 000 en 2 semanas ≥ 10 **o** casos por 100 000 en 2 semanas ≥ 3 y crecimiento en 2 semanas, % ≥ 50
- **Ámbar:** casos por 100 000 en 2 semanas ≥ 3 **o** casos por 100 000 en 2 semanas ≥ 1 y crecimiento en 2 semanas, % ≥ 25
- **Mejora:** crecimiento en 2 semanas, % ≤ -20
- **Mínimo para medir crecimiento:** 20
- **Por qué ese corte** (sustento nuestro): Misma idea que los casos. No encontramos un corte publicado de hospitalizados por habitante.
- **Contraste con daños pasados** (contrastado): En este brote las muertes por dengue pasaron de 6 por semana desde la semana del 11 de octubre y llegaron a 93. El ámbar salió dos semanas antes, el 27 de setiembre. El rojo salió el 22 de noviembre, con 32 muertes por semana: tarde. Los datos se completan con unas dos semanas de atraso, así que en la práctica cada color se ve más tarde. Es un solo brote, así que orienta y no prueba. ¿Bajamos el rojo? Tuvo 4 semanas en ámbar antes, sin que subieran las muertes.
- **Límites que ya declara:** El CDC solo muestra el año en curso. Las dos últimas semanas todavía suben.
- **Cortes por periodo (propuesta):** El ritmo es el de los cortes de dos semanas que ya se propusieron, partido entre dos: el total cambia con las semanas, el color no. El crecimiento que se pide en cada periodo es el que en la historia del país pasa más o menos tan pocas veces como el corte de dos semanas. Desde noviembre solo mira el ritmo: su fuente no trae el año pasado.
  - Desde el 1 de noviembre (del 1 nov al 12 dic). Rojo: 5 por 100 mil a la semana. Ámbar: 1,5 por 100 mil a la semana. Sale ámbar: 3,9 por 100 mil a la semana.
  - Último mes (del 15 nov al 12 dic). Rojo: 5 por 100 mil a la semana o 1,5 por 100 mil a la semana y sube 80 % frente a las 4 semanas anteriores. Ámbar: 1,5 por 100 mil a la semana o 0,5 por 100 mil a la semana y sube 55 % frente a las 4 semanas anteriores. Sale rojo: 4,6 por 100 mil a la semana; +119,1 % frente al anterior.
  - Última semana (del 6 dic al 12 dic). Rojo: 5 por 100 mil a la semana o 1,5 por 100 mil a la semana y sube 30 % frente a la semana anterior. Ámbar: 1,5 por 100 mil a la semana o 0,5 por 100 mil a la semana y sube 15 % frente a la semana anterior. Sale rojo: 6,1 por 100 mil a la semana; +18,1 % frente al anterior.

### Muertes por dengue, por semana · `dengue-muertes-se`

- **Qué dice:** Muertes confirmadas y en investigación, por semana.
- **Cálculo:** Total del país de la sala diaria, por semana: confirmadas y en investigación.
- **Código:** `ext_diaria.py`
- **Fuente:** CDC Perú (MINSA), https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=dengue
- **Unidad y escala:** personas. Muertes en 7 días. No es acumulado. Todo el país
- **Datos:** por semana; 51 valores, del 2026-01-04 al 2026-12-20. El último es 64; los 2 últimos períodos todavía pueden cambiar.
- **Lo malo es que:** sube
- **Rojo:** casos por 100 000 en 2 semanas ≥ 0,2 **o** casos por 100 000 en 2 semanas ≥ 0,05 y crecimiento en 4 semanas, % ≥ 100
- **Ámbar:** casos por 100 000 en 2 semanas ≥ 0,05
- **Mejora:** crecimiento en 4 semanas, % ≤ -25
- **Mínimo para medir crecimiento:** 5
- **Por qué ese corte** (sustento nuestro): 0,2 por 100 mil en dos semanas es una muerte por semana por cada millón de habitantes. No hay un corte publicado por habitante.
- **Contraste con daños pasados** (directo): Cuenta el daño mismo. Salió rojo el 25 de octubre, con 13 muertes por semana. Cuando sale rojo, el daño ya ocurrió: para avisar antes hay que mirar los casos.
- **Límites que ya declara:** El CDC solo muestra el año en curso. Las dos últimas semanas todavía suben.
- **Cortes por periodo (propuesta):** Los cortes de dos semanas de la página de los expertos, partidos entre dos. Incluye muertes que todavía se investigan. Son pocas: en una semana no se mira cuánto crecen. Juicio nuestro.
  - Desde el 1 de noviembre (del 1 nov al 12 dic). Rojo: 1 por millón a la semana. Ámbar: 0,25 por millón a la semana. Sale ámbar: 0,99 por millón a la semana.
  - Último mes (del 15 nov al 12 dic). Rojo: 1 por millón a la semana o 0,25 por millón a la semana y sube 100 % frente a las 4 semanas anteriores. Ámbar: 0,25 por millón a la semana. Sale rojo: 1,2 por millón a la semana; +160,3 % frente al anterior.
  - Última semana (del 6 dic al 12 dic). Rojo: 1 por millón a la semana. Ámbar: 0,25 por millón a la semana. Sale rojo: 1,9 por millón a la semana.

### Muertes por cada 100 casos de dengue · `dengue-letalidad`

- **Qué dice:** Muertes entre casos, últimas 4 semanas juntas.
- **Cálculo:** 100 × muertes de 4 semanas ÷ casos de esas 4 semanas, a dos decimales. Sin dato si hay menos de 100 casos.
- **Código:** solo en la página
- **Fuente:** CDC Perú (MINSA), cálculo propio, https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=dengue
- **Unidad y escala:** %. De cada 100 casos de las últimas 4 semanas, cuántos murieron. Todo el país
- **Datos:** por semana; 48 valores, del 2026-01-25 al 2026-12-20. El último es 0,38; los 2 últimos períodos todavía pueden cambiar.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 0,2
- **Ámbar:** valor ≥ 0,1
- **Mejora:** sin regla
- **Por qué ese corte** (sustento publicado): La meta de la OPS para la región es 0,05 %. Todo 2026 estuvo por encima, así que los cortes son 2 y 4 veces la meta: ese múltiplo es juicio nuestro.
- **Citas del corte:** OPS, junio de 2024, https://www.paho.org/es/noticias/20-6-2024-pesar-record-casos-dengue-america-latina-caribe-mantiene-baja-tasa-letalidad
- **Contraste con daños pasados** (contrastado): En este brote las muertes por dengue pasaron de 6 por semana desde la semana del 11 de octubre y llegaron a 93. Estuvo en verde del 27 de setiembre al 10 de octubre, justo antes, y salió rojo recién el 29 de noviembre. Es un solo brote, así que orienta y no prueba. No sirve para avisar. Sirve para saber si la atención llega a tiempo.
- **Límites que ya declara:** Indicador calculado. Sube si crecen las muertes o si se detectan menos casos.

### Hospitalizados por cada 100 casos de dengue · `dengue-graves`

- **Qué dice:** Hospitalizados entre casos, últimas 4 semanas juntas.
- **Cálculo:** 100 × hospitalizados de 4 semanas ÷ casos de esas 4 semanas. Sin dato si hay menos de 100 casos.
- **Código:** solo en la página
- **Fuente:** CDC Perú (MINSA), cálculo propio, https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=dengue
- **Unidad y escala:** %. De cada 100 casos de las últimas 4 semanas, cuántos se hospitalizaron. Todo el país
- **Datos:** por semana; 48 valores, del 2026-01-25 al 2026-12-20. El último es 9,11; los 2 últimos períodos todavía pueden cambiar.
- **Lo malo es que:** sube
- **Rojo:** sin regla
- **Ámbar:** sin regla
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): Sin color a propósito: baja cuando se detectan más casos leves, y salía en verde mientras subían las muertes. ¿Le ponen corte?
- **Contraste con daños pasados** (contrastado): Con el corte que habíamos propuesto (10 y 15 %) salía rojo en 14 semanas de enero a setiembre, con pocas muertes, y verde desde el 25 de octubre, mientras las muertes subían de 13 a 93 por semana. Baja porque se detectan más casos leves. Por eso le quitamos el color. ¿Están de acuerdo?
- **Límites que ya declara:** Indicador calculado.

### Distritos con contagio local de dengue · `dengue-distritos-local`

- **Qué dice:** Distritos con 5 casos o más en al menos 3 de las últimas 4 semanas: señal de que el virus ya circula ahí. No confirma dónde se contagió cada persona.
- **Cálculo:** Distritos con 5 casos o más en al menos 3 de las últimas 4 semanas.
- **Código:** solo en la página (`mias.py`), con `casos/2026.json` de la rama `data-dengue`
- **Fuente:** CDC Perú, sala diaria por distrito, https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=dengue
- **Unidad y escala:** distritos. Cuenta de distritos, de 1891 en el país. Todo el país
- **Datos:** por semana; 47 valores, del 2026-01-25 al 2026-12-13. El último es 260; los 2 últimos períodos todavía pueden cambiar.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 189 **o** crecimiento en 4 semanas, % ≥ 50
- **Ámbar:** valor ≥ 95 **o** crecimiento en 4 semanas, % ≥ 25
- **Mejora:** crecimiento en 4 semanas, % ≤ -15
- **Por qué ese corte** (sustento nuestro): 189 distritos son 1 de cada 10 del país; 95, 1 de cada 20.
- **Contraste con daños pasados** (contrastado): En este brote las muertes por dengue pasaron de 6 por semana desde la semana del 11 de octubre y llegaron a 93. El ámbar salió tres semanas antes, el 20 de setiembre. El rojo salió el 22 de noviembre, con 32 muertes por semana. Los datos se completan con unas dos semanas de atraso, así que en la práctica cada color se ve más tarde. Es un solo brote, así que orienta y no prueba. ¿Actuamos desde el ámbar? También hubo 7 semanas en ámbar antes, sin que subieran las muertes.
- **Límites que ya declara:** Indicador calculado con el corte del 24 de diciembre. Los conteos de 1 a 4 casos no se publican por distrito y se tratan como tales. La regla de 5 casos en 3 de 4 semanas es juicio nuestro.

### Distritos con casos sueltos de dengue · `dengue-distritos-esporadico`

- **Qué dice:** Distritos con casos en las últimas 4 semanas, pero nunca 5 o más en una semana: pueden ser casos traídos de otro lugar.
- **Cálculo:** Distritos con algún caso en las últimas 4 semanas y ninguna semana con 5 o más.
- **Código:** solo en la página (`mias.py`), con `casos/2026.json` de la rama `data-dengue`
- **Fuente:** CDC Perú, sala diaria por distrito, https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=dengue
- **Unidad y escala:** distritos. Cuenta de distritos, de 1891 en el país. Todo el país
- **Datos:** por semana; 47 valores, del 2026-01-25 al 2026-12-13. El último es 251; los 2 últimos períodos todavía pueden cambiar.
- **Lo malo es que:** sube
- **Rojo:** sin regla
- **Ámbar:** sin regla
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): Sin color a propósito: que baje puede ser malo, porque un distrito también sale de aquí cuando ya tiene contagio local. ¿Le ponen corte?
- **Contraste con daños pasados** (sin): No tiene corte, así que no hay nada que contrastar.
- **Límites que ya declara:** Indicador calculado con el corte del 24 de diciembre. Los conteos de 1 a 4 casos no se publican por distrito y se tratan como tales. Que baje puede ser malo: un distrito sale de aquí también cuando pasa a tener contagio local.

### Departamentos donde el dengue crece 50 % o más en una semana · `dengue-dep-acelera`

- **Qué dice:** Cuántos departamentos con 20 casos o más subieron al menos 50 % frente a la semana anterior.
- **Cálculo:** Departamentos con casos ≥ 20 y casos ≥ 1,5 × los de la semana anterior. Usa los conteos sin ocultar los de 1 a 4; si la anterior es 0, la toma como 1. Con los datos que se ven en la página no siempre se puede repetir (Ica, semana del 16 de agosto).
- **Código:** solo en la página
- **Fuente:** CDC Perú (MINSA), cálculo propio, https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=dengue
- **Unidad y escala:** departamentos. Cuenta de departamentos, de 0 a 25. Todo el país
- **Datos:** por semana; 50 valores, del 2026-01-11 al 2026-12-20. El último es 0; los 2 últimos períodos todavía pueden cambiar.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 5
- **Ámbar:** valor ≥ 3
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): De 25 departamentos. En 2026 el máximo fue 5.
- **Contraste con daños pasados** (contrastado): En este brote las muertes por dengue pasaron de 6 por semana desde la semana del 11 de octubre y llegaron a 93. Salió rojo recién la semana del 1 de noviembre y volvió a verde la siguiente, con las muertes en alza. Los datos se completan con unas dos semanas de atraso, así que en la práctica cada color se ve más tarde. Es un solo brote, así que orienta y no prueba. Va y viene: no conviene decidir solo con este.
- **Límites que ya declara:** Indicador calculado.

### Casos de leptospirosis por semana · `leptospirosis-se`

- **Qué dice:** Casos confirmados y probables según la semana en que empezaron los síntomas.
- **Cálculo:** Total del país de la sala diaria, por semana epidemiológica. En departamentos, de 1 a 4 casos queda sin dato.
- **Código:** `ext_diaria.py`
- **Fuente:** CDC Perú (MINSA), https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=leptospirosis
- **Unidad y escala:** casos. Personas enfermas en 7 días, de domingo a sábado. No es acumulado. Todo el país
- **Datos:** por semana; 51 valores, del 2026-01-04 al 2026-12-20. El último es 372; los 2 últimos períodos todavía pueden cambiar.
- **Lo malo es que:** sube
- **Rojo:** casos por 100 000 en 2 semanas ≥ 5 **o** casos por 100 000 en 2 semanas ≥ 1 y crecimiento en 2 semanas, % ≥ 50
- **Ámbar:** casos por 100 000 en 2 semanas ≥ 1
- **Mejora:** crecimiento en 2 semanas, % ≤ -20
- **Mínimo para medir crecimiento:** 30
- **Por qué ese corte** (sustento nuestro): Un estudio mundial de 2015 estima 21,9 casos por 100 mil al año en la región andina, con un rango de 7,9 a 39,8: cerca de 0,8 cada dos semanas. Estima a todos los enfermos, y aquí se cuentan solo los notificados, que son menos. Ámbar es pasar de eso; rojo, unas 6 veces. Usarlo como corte y el múltiplo son juicio nuestro.
- **Citas del corte:** Estudio mundial de leptospirosis, https://pmc.ncbi.nlm.nih.gov/articles/PMC4574773
- **Contraste con daños pasados** (sin): Las muertes van de 0 a 8 por semana y no siguen una subida clara, así que no permiten probar el corte. El CDC solo muestra 2026.
- **Límites que ya declara:** El CDC solo muestra el año en curso. Las dos últimas semanas todavía suben.
- **Cortes por periodo (propuesta):** El ritmo es el de los cortes de dos semanas que ya se propusieron, partido entre dos: el total cambia con las semanas, el color no. El crecimiento que se pide en cada periodo es el que en la historia del país pasa más o menos tan pocas veces como el corte de dos semanas. Desde noviembre solo mira el ritmo: su fuente no trae el año pasado.
  - Desde el 1 de noviembre (del 1 nov al 12 dic). Rojo: 2,5 por 100 mil a la semana. Ámbar: 0,5 por 100 mil a la semana. Sale rojo: 3,7 por 100 mil a la semana.
  - Último mes (del 15 nov al 12 dic). Rojo: 2,5 por 100 mil a la semana o 0,5 por 100 mil a la semana y sube 85 % frente a las 4 semanas anteriores. Ámbar: 0,5 por 100 mil a la semana. Sale rojo: 3,9 por 100 mil a la semana; +43,4 % frente al anterior.
  - Última semana (del 6 dic al 12 dic). Rojo: 2,5 por 100 mil a la semana o 0,5 por 100 mil a la semana y sube 30 % frente a la semana anterior. Ámbar: 0,5 por 100 mil a la semana. Sale rojo: 4,2 por 100 mil a la semana; +14,7 % frente al anterior.

### Hospitalizados por leptospirosis, por semana · `leptospirosis-hospital-se`

- **Qué dice:** Personas hospitalizadas, por semana.
- **Cálculo:** Total del país de la sala diaria, por semana.
- **Código:** `ext_diaria.py`
- **Fuente:** CDC Perú (MINSA), https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=leptospirosis
- **Unidad y escala:** personas. Personas hospitalizadas en 7 días. No es acumulado. Todo el país
- **Datos:** por semana; 51 valores, del 2026-01-04 al 2026-12-20. El último es 31; los 2 últimos períodos todavía pueden cambiar.
- **Lo malo es que:** sube
- **Rojo:** casos por 100 000 en 2 semanas ≥ 1 **o** casos por 100 000 en 2 semanas ≥ 0,3 y crecimiento en 2 semanas, % ≥ 50
- **Ámbar:** casos por 100 000 en 2 semanas ≥ 0,3
- **Mejora:** crecimiento en 2 semanas, % ≤ -20
- **Mínimo para medir crecimiento:** 20
- **Por qué ese corte** (sustento nuestro): Salen de lo visto en 2026.
- **Contraste con daños pasados** (sin): Las muertes van de 0 a 8 por semana y no siguen una subida clara, así que no permiten probar el corte. El CDC solo muestra 2026.
- **Límites que ya declara:** El CDC solo muestra el año en curso. Las dos últimas semanas todavía suben.
- **Cortes por periodo (propuesta):** El ritmo es el de los cortes de dos semanas que ya se propusieron, partido entre dos: el total cambia con las semanas, el color no. El crecimiento que se pide en cada periodo es el que en la historia del país pasa más o menos tan pocas veces como el corte de dos semanas. Desde noviembre solo mira el ritmo: su fuente no trae el año pasado.
  - Desde el 1 de noviembre (del 1 nov al 12 dic). Rojo: 0,5 por 100 mil a la semana. Ámbar: 0,15 por 100 mil a la semana. Sale ámbar: 0,4 por 100 mil a la semana.
  - Último mes (del 15 nov al 12 dic). Rojo: 0,5 por 100 mil a la semana o 0,15 por 100 mil a la semana y sube 75 % frente a las 4 semanas anteriores. Ámbar: 0,15 por 100 mil a la semana. Sale ámbar: 0,4 por 100 mil a la semana; +73,9 % frente al anterior.
  - Última semana (del 6 dic al 12 dic). Rojo: 0,5 por 100 mil a la semana o 0,15 por 100 mil a la semana y sube 45 % frente a la semana anterior. Ámbar: 0,15 por 100 mil a la semana. Sale rojo: 0,6 por 100 mil a la semana; +33,1 % frente al anterior.

### Muertes por leptospirosis, por semana · `leptospirosis-muertes-se`

- **Qué dice:** Muertes confirmadas y en investigación, por semana.
- **Cálculo:** Total del país de la sala diaria, por semana: confirmadas y en investigación.
- **Código:** `ext_diaria.py`
- **Fuente:** CDC Perú (MINSA), https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=leptospirosis
- **Unidad y escala:** personas. Muertes en 7 días. No es acumulado. Todo el país
- **Datos:** por semana; 51 valores, del 2026-01-04 al 2026-12-20. El último es 1; los 2 últimos períodos todavía pueden cambiar.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 7
- **Ámbar:** valor ≥ 3
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): Son tan pocas por semana que un porcentaje engaña. El máximo de 2026 fue 8.
- **Contraste con daños pasados** (directo): Cuenta el daño mismo. El corte dice qué tan raro es, no avisa antes.
- **Límites que ya declara:** El CDC solo muestra el año en curso. Las dos últimas semanas todavía suben.

### Muertes por cada 100 casos de leptospirosis · `leptospirosis-letalidad`

- **Qué dice:** Muertes entre casos, últimas 4 semanas juntas.
- **Cálculo:** 100 × muertes de 4 semanas ÷ casos de esas 4 semanas, a dos decimales. Sin dato si hay menos de 100 casos.
- **Código:** solo en la página
- **Fuente:** CDC Perú (MINSA), cálculo propio, https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=leptospirosis
- **Unidad y escala:** %. De cada 100 casos de las últimas 4 semanas, cuántos murieron. Todo el país
- **Datos:** por semana; 48 valores, del 2026-01-25 al 2026-12-20. El último es 0,31; los 2 últimos períodos todavía pueden cambiar.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 1
- **Ámbar:** valor ≥ 0,5
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): Salen de lo visto en 2026: la mitad del año estuvo por debajo de 0,5 %.
- **Contraste con daños pasados** (directo): Mide el daño mismo, con muy pocas muertes: una más cambia el porcentaje.
- **Límites que ya declara:** Indicador calculado. Sube si crecen las muertes o si se detectan menos casos.

### Hospitalizados por cada 100 casos de leptospirosis · `leptospirosis-graves`

- **Qué dice:** Hospitalizados entre casos, últimas 4 semanas juntas.
- **Cálculo:** 100 × hospitalizados de 4 semanas ÷ casos de esas 4 semanas. Sin dato si hay menos de 100 casos.
- **Código:** solo en la página
- **Fuente:** CDC Perú (MINSA), cálculo propio, https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=leptospirosis
- **Unidad y escala:** %. De cada 100 casos de las últimas 4 semanas, cuántos se hospitalizaron. Todo el país
- **Datos:** por semana; 48 valores, del 2026-01-25 al 2026-12-20. El último es 11,77; los 2 últimos períodos todavía pueden cambiar.
- **Lo malo es que:** sube
- **Rojo:** sin regla
- **Ámbar:** sin regla
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): Sin color a propósito: baja cuando se detectan más casos leves, y salía en verde con los casos en rojo. ¿Le ponen corte?
- **Contraste con daños pasados** (sin): Las muertes son tan pocas por semana que no permiten probar un corte. Baja cuando se detectan más casos leves, igual que en el dengue, y salía verde con los casos en rojo. Por eso le quitamos el color. ¿Están de acuerdo?
- **Límites que ya declara:** Indicador calculado.

### Departamentos donde la leptospirosis crece 50 % o más en una semana · `leptospirosis-dep-acelera`

- **Qué dice:** Cuántos departamentos con 20 casos o más subieron al menos 50 % frente a la semana anterior.
- **Cálculo:** Departamentos con casos ≥ 20 y casos ≥ 1,5 × los de la semana anterior. Usa los conteos sin ocultar los de 1 a 4; si la anterior es 0, la toma como 1. Con los datos que se ven en la página no siempre se puede repetir (Ica, semana del 16 de agosto).
- **Código:** solo en la página
- **Fuente:** CDC Perú (MINSA), cálculo propio, https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=leptospirosis
- **Unidad y escala:** departamentos. Cuenta de departamentos, de 0 a 25. Todo el país
- **Datos:** por semana; 50 valores, del 2026-01-11 al 2026-12-20. El último es 0; los 2 últimos períodos todavía pueden cambiar.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 4
- **Ámbar:** valor ≥ 2
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): De 25 departamentos. En 2026 el máximo fue 4.
- **Contraste con daños pasados** (sin): Las muertes van de 0 a 8 por semana y no siguen una subida clara, así que no permiten probar el corte. El CDC solo muestra 2026.
- **Límites que ya declara:** Indicador calculado.

### Episodios de diarrea por semana · `diarreas-se`

- **Qué dice:** Diarreas agudas atendidas, todas las edades.
- **Cálculo:** Serie del país en la sala.
- **Código:** `ext_salas.py`
- **Fuente:** CDC Perú (MINSA), https://app7.dge.gob.pe/maps2/shiny_eda_web/
- **Unidad y escala:** episodios. Atenciones en 7 días. Una persona puede contar más de una vez. Todo el país
- **Datos:** por semana; 310 valores, del 2021-01-03 al 2026-12-13. El último es 31619; los 2 últimos períodos todavía pueden cambiar.
- **Lo malo es que:** sube
- **Rojo:** cambio frente al año pasado, % ≥ 30 **o** crecimiento en 2 semanas, % ≥ 20
- **Ámbar:** cambio frente al año pasado, % ≥ 15 **o** crecimiento en 2 semanas, % ≥ 10
- **Mejora:** cambio frente al año pasado, % ≤ -15
- **Mínimo para medir crecimiento:** 100
- **Por qué ese corte** (sustento nuestro): Sube y baja con la estación, por eso se compara con las mismas semanas del año pasado. El corte es juicio nuestro.
- **Contraste con daños pasados** (sin): Tenemos los casos desde 2021, pero no las muertes ni las hospitalizaciones de cada semana. El corte mira qué tan raro es el cambio, no qué daño causó. ¿El MINSA puede dar las muertes por semana?
- **Límites que ya declara:** Las dos últimas semanas todavía pueden subir, y no entran en los cambios. Es la misma regla del Tablero.
- **Cortes por periodo (propuesta):** Contra las mismas fechas del año pasado, los mismos 15 y 30 % en los tres periodos. El crecimiento que se pide en cada periodo es el que en la historia del país pasa más o menos tan pocas veces como el corte de dos semanas.
  - Desde el 1 de noviembre (del 1 nov al 5 dic). Rojo: sube 30 % frente a las mismas fechas del año pasado. Ámbar: sube 15 % frente a las mismas fechas del año pasado. Sale ámbar: +19,9 % frente al año pasado.
  - Último mes (del 8 nov al 5 dic). Rojo: sube 30 % frente a las mismas fechas del año pasado o sube 30 % frente a las 4 semanas anteriores. Ámbar: sube 15 % frente a las mismas fechas del año pasado o sube 15 % frente a las 4 semanas anteriores. Sale ámbar: +4,6 % frente al anterior; +21,5 % frente al año pasado.
  - Última semana (del 29 nov al 5 dic). Rojo: sube 30 % frente a las mismas fechas del año pasado o sube 20 % frente a la semana anterior. Ámbar: sube 15 % frente a las mismas fechas del año pasado o sube 10 % frente a la semana anterior. Sale ámbar: −5 % frente al anterior; +22,3 % frente al año pasado.

### Neumonías por semana, toda la población · `neumonias-se`

- **Qué dice:** Suma de los cinco grupos de edad del CDC.
- **Cálculo:** Suma de los cinco grupos de edad de la sala.
- **Código:** `ext_salas.py`
- **Fuente:** CDC Perú (MINSA), https://app7.dge.gob.pe/maps2/shiny_ira_web/
- **Unidad y escala:** episodios. Atenciones en 7 días, todas las edades. Todo el país
- **Datos:** por semana; 310 valores, del 2021-01-03 al 2026-12-13. El último es 2053; los 2 últimos períodos todavía pueden cambiar.
- **Lo malo es que:** sube
- **Rojo:** cambio frente al año pasado, % ≥ 30 **o** crecimiento en 2 semanas, % ≥ 20
- **Ámbar:** cambio frente al año pasado, % ≥ 15 **o** crecimiento en 2 semanas, % ≥ 10
- **Mejora:** cambio frente al año pasado, % ≤ -15
- **Mínimo para medir crecimiento:** 100
- **Por qué ese corte** (sustento nuestro): Sube y baja con la estación, por eso se compara con las mismas semanas del año pasado. El corte es juicio nuestro.
- **Contraste con daños pasados** (sin): Tenemos los casos desde 2021, pero no las muertes ni las hospitalizaciones de cada semana. El corte mira qué tan raro es el cambio, no qué daño causó. ¿El MINSA puede dar las muertes por semana?
- **Límites que ya declara:** Las dos últimas semanas todavía pueden subir, y no entran en los cambios. Es la misma regla del Tablero.
- **Cortes por periodo (propuesta):** Contra las mismas fechas del año pasado, los mismos 15 y 30 % en los tres periodos. El crecimiento que se pide en cada periodo es el que en la historia del país pasa más o menos tan pocas veces como el corte de dos semanas.
  - Desde el 1 de noviembre (del 1 nov al 5 dic). Rojo: sube 30 % frente a las mismas fechas del año pasado. Ámbar: sube 15 % frente a las mismas fechas del año pasado. Sale verde: −8,3 % frente al año pasado.
  - Último mes (del 8 nov al 5 dic). Rojo: sube 30 % frente a las mismas fechas del año pasado o sube 30 % frente a las 4 semanas anteriores. Ámbar: sube 15 % frente a las mismas fechas del año pasado o sube 15 % frente a las 4 semanas anteriores. Sale verde: +10,1 % frente al anterior; −6,4 % frente al año pasado.
  - Última semana (del 29 nov al 5 dic). Rojo: sube 30 % frente a las mismas fechas del año pasado o sube 20 % frente a la semana anterior. Ámbar: sube 15 % frente a las mismas fechas del año pasado o sube 10 % frente a la semana anterior. Sale verde: +3,1 % frente al anterior; −0,9 % frente al año pasado.

### Neumonías en personas de 60 años o más · `neumonias-60-se`

- **Qué dice:** Episodios por semana.
- **Cálculo:** Serie de 60 años o más.
- **Código:** `ext_salas.py`, sin mostrarse por semana
- **Fuente:** CDC Perú (MINSA), https://app7.dge.gob.pe/maps2/shiny_ira_web/
- **Unidad y escala:** episodios. Atenciones en 7 días, solo personas de 60 años o más. Todo el país
- **Datos:** por semana; 310 valores, del 2021-01-03 al 2026-12-13. El último es 880; los 2 últimos períodos todavía pueden cambiar.
- **Lo malo es que:** sube
- **Rojo:** cambio frente al año pasado, % ≥ 30 **o** crecimiento en 2 semanas, % ≥ 20
- **Ámbar:** cambio frente al año pasado, % ≥ 15 **o** crecimiento en 2 semanas, % ≥ 10
- **Mejora:** cambio frente al año pasado, % ≤ -15
- **Mínimo para medir crecimiento:** 100
- **Por qué ese corte** (sustento nuestro): Sube y baja con la estación, por eso se compara con las mismas semanas del año pasado. El corte es juicio nuestro.
- **Contraste con daños pasados** (sin): Tenemos los casos desde 2021, pero no las muertes ni las hospitalizaciones de cada semana. El corte mira qué tan raro es el cambio, no qué daño causó. ¿El MINSA puede dar las muertes por semana?
- **Límites que ya declara:** Las dos últimas semanas todavía pueden subir, y no entran en los cambios. Es la misma regla del Tablero.

### Infecciones respiratorias en menores de 5 años · `respiratorias-se`

- **Qué dice:** Episodios por semana, solo menores de 5 años.
- **Cálculo:** Serie del país en la sala; solo menores de 5 años.
- **Código:** `ext_salas.py`
- **Fuente:** CDC Perú (MINSA), https://app7.dge.gob.pe/maps2/shiny_ira_web/
- **Unidad y escala:** episodios. Atenciones en 7 días, solo menores de 5 años. Todo el país
- **Datos:** por semana; 310 valores, del 2021-01-03 al 2026-12-13. El último es 31095; los 2 últimos períodos todavía pueden cambiar.
- **Lo malo es que:** sube
- **Rojo:** cambio frente al año pasado, % ≥ 30 **o** crecimiento en 2 semanas, % ≥ 20
- **Ámbar:** cambio frente al año pasado, % ≥ 15 **o** crecimiento en 2 semanas, % ≥ 10
- **Mejora:** cambio frente al año pasado, % ≤ -15
- **Mínimo para medir crecimiento:** 100
- **Por qué ese corte** (sustento nuestro): Sube y baja con la estación, por eso se compara con las mismas semanas del año pasado. El corte es juicio nuestro.
- **Contraste con daños pasados** (sin): Tenemos los casos desde 2021, pero no las muertes ni las hospitalizaciones de cada semana. El corte mira qué tan raro es el cambio, no qué daño causó. ¿El MINSA puede dar las muertes por semana?
- **Límites que ya declara:** El CDC no publica todas las edades. Las dos últimas semanas todavía pueden subir, y no entran en los cambios. Es la misma regla del Tablero.
- **Cortes por periodo (propuesta):** Contra las mismas fechas del año pasado, los mismos 15 y 30 % en los tres periodos. El crecimiento que se pide en cada periodo es el que en la historia del país pasa más o menos tan pocas veces como el corte de dos semanas.
  - Desde el 1 de noviembre (del 1 nov al 5 dic). Rojo: sube 30 % frente a las mismas fechas del año pasado. Ámbar: sube 15 % frente a las mismas fechas del año pasado. Sale verde: −5,9 % frente al año pasado.
  - Último mes (del 8 nov al 5 dic). Rojo: sube 30 % frente a las mismas fechas del año pasado o sube 30 % frente a las 4 semanas anteriores. Ámbar: sube 15 % frente a las mismas fechas del año pasado o sube 15 % frente a las 4 semanas anteriores. Sale verde: +10,2 % frente al anterior; −4,6 % frente al año pasado.
  - Última semana (del 29 nov al 5 dic). Rojo: sube 30 % frente a las mismas fechas del año pasado o sube 20 % frente a la semana anterior. Ámbar: sube 15 % frente a las mismas fechas del año pasado o sube 10 % frente a la semana anterior. Sale verde: −5,9 % frente al anterior; −2,9 % frente al año pasado.


## Inundación pluvial (4)

### Distritos con aviso naranja o rojo de lluvia · `lluvia-distritos-naranja`

- **Qué dice:** Distritos donde el pronóstico de lluvia de 24 horas del SENAMHI llega a ese nivel en al menos el 5 % de su superficie.
- **Cálculo:** Última copia guardada del mapa de cada día; distritos con nivel 2 o 3 en al menos 5 % de su superficie (`enso.zonas.district_levels`).
- **Código:** solo en la página (`lluvia.py`), con la rama `data-archive`
- **Fuente:** SENAMHI, aviso de lluvia de 24 horas, https://www.senamhi.gob.pe/?p=aviso-24h
- **Unidad y escala:** distritos. Cuenta de distritos, de 1891 en el país. Es pronóstico, no lluvia medida. Todo el país
- **Datos:** por día; 57 valores, del 2026-10-21 al 2026-12-28. El último es 336.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 378
- **Ámbar:** valor ≥ 189
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): El nivel de cada distrito es oficial, del SENAMHI. Cuántos distritos hacen un ámbar o un rojo nacional es juicio nuestro: 1 de cada 10 y 1 de cada 5.
- **Contraste con daños pasados** (sin): Los avisos guardados empiezan el 21 de octubre y los daños del INDECI que tenemos llegan al 27: solo coinciden 7 días. Se podrá probar cuando se actualicen los daños de noviembre y diciembre.
- **Límites que ya declara:** Indicador calculado con los mapas guardados. Un día sin mapa guardado queda sin dato: no quiere decir que no hubo aviso.

### Distritos con aviso rojo de lluvia · `lluvia-distritos-rojo`

- **Qué dice:** Distritos donde el pronóstico de lluvia de 24 horas del SENAMHI llega a ese nivel en al menos el 5 % de su superficie.
- **Cálculo:** Última copia guardada del mapa de cada día; distritos con nivel 3 en al menos 5 % de su superficie (`enso.zonas.district_levels`).
- **Código:** solo en la página (`lluvia.py`), con la rama `data-archive`
- **Fuente:** SENAMHI, aviso de lluvia de 24 horas, https://www.senamhi.gob.pe/?p=aviso-24h
- **Unidad y escala:** distritos. Cuenta de distritos, de 1891 en el país. Es pronóstico, no lluvia medida. Todo el país
- **Datos:** por día; 57 valores, del 2026-10-21 al 2026-12-28. El último es 149.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 95
- **Ámbar:** valor ≥ 19
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): El nivel de cada distrito es oficial, del SENAMHI. Los cortes son 1 de cada 100 distritos y 1 de cada 20.
- **Contraste con daños pasados** (sin): Los avisos guardados empiezan el 21 de octubre y los daños del INDECI que tenemos llegan al 27: solo coinciden 7 días. Se podrá probar cuando se actualicen los daños de noviembre y diciembre.
- **Límites que ya declara:** Indicador calculado con los mapas guardados. Un día sin mapa guardado queda sin dato: no quiere decir que no hubo aviso.

### Ríos sobre su umbral · `rio-umbral`

- **Qué dice:** Estaciones de río que hoy pasan alguno de sus umbrales (amarillo, naranja o rojo), según el SENAMHI.
- **Cálculo:** Estaciones sobre cualquiera de sus umbrales: amarillo, naranja o rojo. Sin historia ni cifra en la página.
- **Código:** `ext_senamhi.py`
- **Fuente:** SENAMHI, https://www.senamhi.gob.pe/
- **Unidad y escala:** estaciones. Cuenta de estaciones de río. Solo ríos con estación del SENAMHI.
- **Datos:** por día; sin historia guardada.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 20
- **Ámbar:** valor ≥ 5
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): El umbral de cada estación es oficial. Cuántas estaciones hacen un rojo nacional es una primera idea nuestra, sin historia que la respalde. Además, cuenta igual una estación en amarillo que una en rojo: el 29 de diciembre a las 11 a. m. eran 14, con 5 en rojo oficial, 2 en naranja y 7 en amarillo, y sale ámbar. Tumbes tiene 2 estaciones y las 2 estaban en rojo. ¿Contamos solo las de naranja y rojo (7 ese día)? ¿Desde cuántas?
- **Contraste con daños pasados** (parcial): En 8 de 19 estaciones el río se desbordó con menos agua que su rojo oficial (arriba están una por una). El número de estaciones que hace un rojo nacional no se puede probar: el SENAMHI no guarda los días anteriores. Arriba está el umbral que proponemos para cada estación. ¿Cuáles aceptan? Pueden anotarlo en «Por qué» y guardar.
- **Límites que ya declara:** El SENAMHI publica solo el último valor.
- **Banda «rango habitual»:** no tiene, porque no hay historia.
- **Cortes por periodo (propuesta):** Promedio de estaciones sobre su umbral. Los mismos 5 y 20, sin historia que los respalde.
  - Desde el 1 de noviembre (Falta historia. Sin color). Rojo: sin regla. Ámbar: sin regla. Sale sin color.
  - Último mes (Falta historia. Sin color). Rojo: sin regla. Ámbar: sin regla. Sale sin color.
  - Última semana (Falta historia en esta página). Rojo: promedio desde 20. Ámbar: promedio desde 5. Sale sin color.

### Fallecidos por lluvias e inundaciones · `fallecidos-lluvias`

- **Qué dice:** Mínimo de la temporada: lo que dicen los reportes del COEN que se pudieron leer.
- **Cálculo:** Suma de una lectura por emergencia, con el último reporte entendido. Sin historia ni cifra en la página.
- **Código:** `ext_coen.py`
- **Fuente:** INDECI, COEN, https://www.gob.pe/indeci
- **Unidad y escala:** personas. Personas en toda la temporada. Es acumulado y es un mínimo. Todo el país
- **Datos:** por día; sin historia guardada.
- **Lo malo es que:** sube
- **Rojo:** sin regla
- **Ámbar:** sin regla
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): El 28 de diciembre iban al menos 3. Un acumulado nunca baja, así que un corte sobre el total quedaría en rojo para siempre. Sugerimos mirar los nuevos por semana: ámbar desde 1 y rojo desde 5, cuando haya historia.
- **Contraste con daños pasados** (contrastado): Desde 2016 hubo al menos un fallecido registrado por lluvias o inundaciones en 107 de 565 semanas, y 5 o más en 16. La peor fue la del 12 de marzo de 2017, con 45. Con esa historia, 1 nuevo por semana para ámbar y 5 para rojo separan bien lo grave. Es un registro incompleto: pudo haber más.
- **Límites que ya declara:** La lectura empezó el 24 de diciembre.
- **Banda «rango habitual»:** no tiene, porque no hay historia.


## Huaicos (5)

### Tramos de vías nacionales cerrados · `vias-cerradas`

- **Qué dice:** Tramos con el tránsito interrumpido, por cualquier causa climática o derrumbe.
- **Cálculo:** Registros «interrumpido» del reporte de la noche.
- **Código:** `ext_mtc.py`, medida `vias`
- **Fuente:** MTC, COE, https://www.gob.pe/institucion/mtc/informes-publicaciones/3449434-reportes-diarios-nocturnos
- **Unidad y escala:** tramos. Registros del MTC, sin importar su largo. Un mismo cierre puede tener varios: los 15 del 28 de diciembre son 11 lugares. Solo carreteras nacionales.
- **Datos:** por día; 9 valores, del 2026-12-20 al 2026-12-28. El último es 15.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 10
- **Ámbar:** valor ≥ 3
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): Solo hay nueve días de historia, todos en plena emergencia. Cuenta registros del MTC, y un mismo cierre puede tener varios: si anotan más daños en el mismo lugar, sube sin que haya otro cierre. Tampoco dice si una región queda aislada: un solo cierre que deje sin salida a una ciudad puede ser más grave que diez.
- **Contraste con daños pasados** (directo): Cuenta el daño mismo, pero no qué causó: pueblos aislados, o comida y medicinas que no llegaron. Solo hay nueve días de historia. ¿Alguien registra los pueblos aislados por cada cierre?
- **Límites que ya declara:** Según el reporte de la noche de cada día. Solo desde el 20 de diciembre: el MTC retira los reportes viejos. Cuenta los registros del MTC: varios pueden caer en un mismo cierre, y no son huaicos.
- **Banda «rango habitual»:** no se dibuja; el texto usa 8 días.
- **Cortes por periodo (propuesta):** Promedio de tramos cerrados a la vez. Los mismos 3 y 10, sin historia que los respalde.
  - Desde el 1 de noviembre (Hay datos desde el 20 de diciembre, no desde noviembre. Sin color). Rojo: sin regla. Ámbar: sin regla. Sale sin color.
  - Último mes (Hay datos desde el 20 de diciembre: no alcanza para un mes. Sin color). Rojo: sin regla. Ámbar: sin regla. Sale sin color.
  - Última semana (del 22 dic al 28 dic). Rojo: promedio desde 10. Ámbar: promedio desde 3. Sale ámbar: promedio 6,7.

### Departamentos con una vía nacional cerrada · `vias-departamentos-cerradas`

- **Qué dice:** Departamentos con al menos un tramo cerrado esa noche.
- **Cálculo:** Departamentos con al menos un registro «interrumpido» esa noche.
- **Código:** solo en la página
- **Fuente:** MTC, COE, cálculo propio, https://www.gob.pe/institucion/mtc/informes-publicaciones/3449434-reportes-diarios-nocturnos
- **Unidad y escala:** departamentos. Cuenta de departamentos, de 0 a 25. Solo carreteras nacionales.
- **Datos:** por día; 9 valores, del 2026-12-20 al 2026-12-28. El último es 4.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 5
- **Ámbar:** valor ≥ 3
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): Solo hay nueve días de historia, todos en plena emergencia: de 2 a 4 departamentos. Tómenlo como punto de partida.
- **Contraste con daños pasados** (directo): Cuenta el daño mismo, pero no qué causó: pueblos aislados, o comida y medicinas que no llegaron. Solo hay nueve días de historia. ¿Alguien registra los pueblos aislados por cada cierre?
- **Límites que ya declara:** Indicador calculado, con el reporte de la noche de cada día. Solo desde el 20 de diciembre.
- **Banda «rango habitual»:** no se dibuja; el texto usa 8 días.

### Tramos de vías nacionales con paso restringido · `vias-restringidas`

- **Qué dice:** Tramos donde se pasa con restricciones.
- **Cálculo:** Registros «restringido» del reporte de la noche.
- **Código:** `ext_mtc.py`
- **Fuente:** MTC, COE, https://www.gob.pe/institucion/mtc/informes-publicaciones/3449434-reportes-diarios-nocturnos
- **Unidad y escala:** tramos. Cuenta de tramos, sin importar su largo. Solo carreteras nacionales.
- **Datos:** por día; 9 valores, del 2026-12-20 al 2026-12-28. El último es 124.
- **Lo malo es que:** sube
- **Rojo:** sin regla
- **Ámbar:** sin regla
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): Solo hay nueve días de historia y casi no cambia: entre 116 y 126. Mejor no ponerle corte todavía.
- **Contraste con daños pasados** (directo): Cuenta el daño mismo, pero no qué causó: pueblos aislados, o comida y medicinas que no llegaron. Solo hay nueve días de historia. ¿Alguien registra los pueblos aislados por cada cierre?
- **Límites que ya declara:** Según el reporte de la noche de cada día. Solo desde el 20 de diciembre: el MTC retira los reportes viejos. Cuenta los registros del MTC: varios pueden caer en un mismo cierre, y no son huaicos.
- **Banda «rango habitual»:** no se dibuja; el texto usa 8 días.

### Fallecidos por huaicos · `fallecidos-huaicos`

- **Qué dice:** Mínimo de la temporada: lo que dicen los reportes del COEN que se pudieron leer.
- **Cálculo:** Suma de una lectura por emergencia, con el último reporte entendido. Sin historia ni cifra en la página.
- **Código:** `ext_coen.py`
- **Fuente:** INDECI, COEN, https://www.gob.pe/indeci
- **Unidad y escala:** personas. Personas en toda la temporada. Es acumulado y es un mínimo. Todo el país
- **Datos:** por día; sin historia guardada.
- **Lo malo es que:** sube
- **Rojo:** sin regla
- **Ámbar:** sin regla
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): El 28 de diciembre iban al menos 90. Un acumulado nunca baja, así que un corte sobre el total quedaría en rojo para siempre. Sugerimos mirar los nuevos por semana: ámbar desde 1 y rojo desde 5, cuando haya historia.
- **Contraste con daños pasados** (contrastado): Desde 2016 hubo al menos un fallecido registrado por huaicos o deslizamientos en 106 de 565 semanas, y 5 o más en 20. Las peores fueron las del 5 y el 12 de marzo de 2017, con 21 cada una. Con esa historia, 1 nuevo por semana para ámbar y 5 para rojo separan bien lo grave. Es un registro incompleto: pudo haber más.
- **Límites que ya declara:** La lectura empezó el 24 de diciembre.
- **Banda «rango habitual»:** no tiene, porque no hay historia.

### Desaparecidos por huaicos · `desaparecidos-huaicos`

- **Qué dice:** Mínimo de la temporada: lo que dicen los reportes del COEN que se pudieron leer.
- **Cálculo:** Suma de una lectura por emergencia, con el último reporte entendido. Sin historia ni cifra en la página.
- **Código:** `ext_coen.py`
- **Fuente:** INDECI, COEN, https://www.gob.pe/indeci
- **Unidad y escala:** personas. Personas en toda la temporada. Es acumulado y es un mínimo. Todo el país
- **Datos:** por día; sin historia guardada.
- **Lo malo es que:** sube
- **Rojo:** sin regla
- **Ámbar:** sin regla
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): El 28 de diciembre iban al menos 44. Un acumulado nunca baja, así que un corte sobre el total quedaría en rojo para siempre. Sugerimos mirar los nuevos por semana: ámbar desde 1 y rojo desde 5, cuando haya historia.
- **Contraste con daños pasados** (directo): Cuenta el daño mismo. Falta su historia por semana para saber qué cantidad es rara.
- **Límites que ya declara:** La lectura empezó el 24 de diciembre.
- **Banda «rango habitual»:** no tiene, porque no hay historia.


## Servicios esenciales (22)

### Cortes de agua del día · `agua-cortes`

- **Qué dice:** Cortes de agua potable con alguna hora de ese día, programados e imprevistos.
- **Cálculo:** Un corte cuenta en cada día entre su inicio y su retorno previsto, hasta 60 días. Sin los anulados. Servicio que incluye agua. El Tablero cuenta otra cosa: los que están en curso en el momento.
- **Código:** `ext_sunass.py`
- **Fuente:** SUNASS, registro de interrupciones, https://aplicaciones.sunass.gob.pe/Interrupciones/consultaInterrupcion.html
- **Unidad y escala:** cortes. Cortes activos en el día. Uno de varios días cuenta en cada día. Solo lo que anotan las empresas de agua; si una deja de anotar, parece que no hay cortes.
- **Datos:** por día; 446 valores, del 2025-10-08 al 2026-12-27. El último es 37.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 79 **o** cambio frente al año pasado, % ≥ 40
- **Ámbar:** valor ≥ 57 **o** cambio frente al año pasado, % ≥ 20
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): 57 y 79 se pasaron 1 de cada 4 días y 3 de cada 100 días de los últimos 15 meses. Valen para los cortes de todo el día, que es lo que cuenta esta página. El Tablero cuenta los que están abiertos a la vez, y ahí el máximo fue 51: con esa cuenta, la misma frecuencia da 32 y 43. ¿Con cuál se quedan?
- **Contraste con daños pasados** (directo): Cuenta el daño mismo, pero no a cuánta gente enfermó o dejó sin agua. El corte dice qué tan raro es. Falta cruzarlo con las diarreas por ciudad.
- **Límites que ya declara:** Cuenta lo que cada empresa anota. Si una empresa deja de anotar, parece que no hay cortes: EPS Grau (Piura) no anota ninguno desde el 11 de diciembre, aunque la ciudad sigue sin agua según la prensa. De EMAPICA (Ica) no hay ninguno que empiece después del 17 de diciembre. Cuenta el día entero; el Tablero cuenta los que están en curso en el momento.
- **Cortes por periodo (propuesta):** Promedio de los cortes abiertos a la vez. El ámbar se pasó 1 de cada 4 veces y el rojo, 3 de cada 100, en los últimos 15 meses. En periodos largos el promedio se mueve menos, por eso el corte baja un poco. Ojo: el gráfico de arriba cuenta los cortes de todo el día, que son más.
  - Desde el 1 de noviembre (del 1 nov al 27 dic). Rojo: promedio desde 32 o sube 40 % frente a las mismas fechas del año pasado. Ámbar: promedio desde 28 o sube 20 % frente a las mismas fechas del año pasado. Sale rojo: promedio 32,1; +19,4 % frente al año pasado.
  - Último mes (del 30 nov al 27 dic). Rojo: promedio desde 34 o sube 40 % frente a las mismas fechas del año pasado. Ámbar: promedio desde 29 o sube 20 % frente a las mismas fechas del año pasado. Sale ámbar: promedio 30,8; +27,7 % frente al año pasado.
  - Última semana (del 21 dic al 27 dic). Rojo: promedio desde 37 o sube 40 % frente a las mismas fechas del año pasado. Ámbar: promedio desde 30 o sube 20 % frente a las mismas fechas del año pasado. Sale ámbar: promedio 27,9; +22,6 % frente al año pasado.

### Cortes de agua imprevistos del día · `agua-imprevistos`

- **Qué dice:** Cortes de agua potable no avisados, con alguna hora de ese día.
- **Cálculo:** Un corte cuenta en cada día entre su inicio y su retorno previsto, hasta 60 días. Sin los anulados. Solo los imprevistos.
- **Código:** `ext_sunass.py`
- **Fuente:** SUNASS, registro de interrupciones, https://aplicaciones.sunass.gob.pe/Interrupciones/consultaInterrupcion.html
- **Unidad y escala:** cortes. Cortes activos en el día. Uno de varios días cuenta en cada día. Solo lo que anotan las empresas de agua; si una deja de anotar, parece que no hay cortes.
- **Datos:** por día; 446 valores, del 2025-10-08 al 2026-12-27. El último es 37.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 55 **o** cambio frente al año pasado, % ≥ 40
- **Ámbar:** valor ≥ 42 **o** cambio frente al año pasado, % ≥ 20
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): 42 y 55 se pasaron 1 de cada 4 días y 3 de cada 100 días de los últimos 15 meses. Valen para los cortes de todo el día, que es lo que cuenta esta página. El Tablero cuenta los que están abiertos a la vez, y ahí el máximo fue 40: con esa cuenta, la misma frecuencia da 22 y 30. ¿Con cuál se quedan?
- **Contraste con daños pasados** (directo): Cuenta el daño mismo, pero no a cuánta gente enfermó o dejó sin agua. El corte dice qué tan raro es. Falta cruzarlo con las diarreas por ciudad.
- **Límites que ya declara:** Cuenta lo que cada empresa anota. Si una empresa deja de anotar, parece que no hay cortes: EPS Grau (Piura) no anota ninguno desde el 11 de diciembre, aunque la ciudad sigue sin agua según la prensa. De EMAPICA (Ica) no hay ninguno que empiece después del 17 de diciembre. Cuenta el día entero; el Tablero cuenta los que están en curso en el momento.
- **Cortes por periodo (propuesta):** Promedio de los cortes abiertos a la vez. El ámbar se pasó 1 de cada 4 veces y el rojo, 3 de cada 100, en los últimos 15 meses. En periodos largos el promedio se mueve menos, por eso el corte baja un poco. Ojo: el gráfico de arriba cuenta los cortes de todo el día, que son más.
  - Desde el 1 de noviembre (del 1 nov al 27 dic). Rojo: promedio desde 23 o sube 40 % frente a las mismas fechas del año pasado. Ámbar: promedio desde 19 o sube 20 % frente a las mismas fechas del año pasado. Sale rojo: promedio 23,1; +27,5 % frente al año pasado.
  - Último mes (del 30 nov al 27 dic). Rojo: promedio desde 24 o sube 40 % frente a las mismas fechas del año pasado. Ámbar: promedio desde 20 o sube 20 % frente a las mismas fechas del año pasado. Sale ámbar: promedio 22,3; +25,6 % frente al año pasado.
  - Última semana (del 21 dic al 27 dic). Rojo: promedio desde 25 o sube 40 % frente a las mismas fechas del año pasado. Ámbar: promedio desde 21 o sube 20 % frente a las mismas fechas del año pasado. Sale ámbar: promedio 23; +30,9 % frente al año pasado.

### Fallas de desagüe del día · `desague-cortes`

- **Qué dice:** Interrupciones del alcantarillado con alguna hora de ese día.
- **Cálculo:** Un corte cuenta en cada día entre su inicio y su retorno previsto, hasta 60 días. Sin los anulados. Servicio que incluye alcantarillado.
- **Código:** solo en la página
- **Fuente:** SUNASS, registro de interrupciones, https://aplicaciones.sunass.gob.pe/Interrupciones/consultaInterrupcion.html
- **Unidad y escala:** cortes. Cortes activos en el día. Solo lo que anotan las empresas de agua; si una deja de anotar, parece que no hay cortes.
- **Datos:** por día; 446 valores, del 2025-10-08 al 2026-12-27. El último es 0.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 4
- **Ámbar:** valor ≥ 2
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): Es raro que haya más de uno. Salen de los últimos 15 meses.
- **Contraste con daños pasados** (directo): Cuenta el daño mismo, pero no a cuánta gente enfermó o dejó sin agua. El corte dice qué tan raro es. Falta cruzarlo con las diarreas por ciudad.
- **Límites que ya declara:** Cuenta lo que cada empresa anota. Si una empresa deja de anotar, parece que no hay cortes: EPS Grau (Piura) no anota ninguno desde el 11 de diciembre, aunque la ciudad sigue sin agua según la prensa. De EMAPICA (Ica) no hay ninguno que empiece después del 17 de diciembre.

### Empresas de agua que dejaron de anotar cortes · `agua-empresas-calladas`

- **Qué dice:** Empresas que anotaban cortes cada mes y llevan 14 días o más sin anotar ninguno.
- **Cálculo:** Empresas sin anotar en 14 días que en los 90 anteriores anotaron 12 veces o más, en 3 meses distintos.
- **Código:** solo en la página
- **Fuente:** SUNASS, registro de interrupciones, cálculo propio, https://aplicaciones.sunass.gob.pe/Interrupciones/consultaInterrupcion.html
- **Unidad y escala:** empresas. Cuenta de empresas de agua. Empresas que anotan en el registro de la SUNASS.
- **Datos:** por día; 347 valores, del 2026-01-15 al 2026-12-27. El último es 3.
- **Lo malo es que:** sube
- **Rojo:** sin regla
- **Ámbar:** sin regla
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): Mide si las empresas avisan, no si falta agua. Más que un semáforo, dice cuánto creerle a los otros. ¿Le ponen corte?
- **Contraste con daños pasados** (sin): Mide si las empresas avisan, no un daño.
- **Límites que ya declara:** Indicador calculado. Es una alerta sobre el dato: cuando sube, un cero de cortes no es confiable.

### Cortes de luz que empezaron ese día · `luz-cortes`

- **Qué dice:** Interrupciones que reportan las empresas eléctricas, todas las causas.
- **Cálculo:** Cortes según el día en que empezaron. El Tablero cuenta las últimas 24 horas.
- **Código:** `ext_luz_directo.py`
- **Fuente:** Osinergmin, https://gisem.osinergmin.gob.pe/InterrupcionesxSE/
- **Unidad y escala:** cortes. Cortes del día, por todas las causas, no solo por El Niño. Todo el país
- **Datos:** por día; 29 valores, del 2026-11-29 al 2026-12-27. El último es 22; los 2 últimos períodos todavía pueden cambiar.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 41
- **Ámbar:** valor ≥ 24
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): Solo hay un mes de historia: tómenlo como punto de partida.
- **Contraste con daños pasados** (directo): Cuenta el daño mismo, con un mes de historia. No permite probar qué cantidad causa un daño mayor.
- **Límites que ya declara:** Osinergmin solo da los últimos 30 días. Las empresas anotan tarde: los últimos días suben.

### Usuarios afectados por cortes de luz que empezaron ese día · `luz-usuarios`

- **Qué dice:** Suma de usuarios de cada corte.
- **Cálculo:** Suma de usuarios de esos cortes.
- **Código:** solo en la página
- **Fuente:** Osinergmin, https://gisem.osinergmin.gob.pe/InterrupcionesxSE/
- **Unidad y escala:** usuarios. Usuarios sumados corte por corte. Uno con dos cortes cuenta dos veces. Todo el país
- **Datos:** por día; 29 valores, del 2026-11-29 al 2026-12-27. El último es 330159; los 2 últimos períodos todavía pueden cambiar.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 450000
- **Ámbar:** valor ≥ 300000
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): Solo hay un mes de historia: tómenlo como punto de partida.
- **Contraste con daños pasados** (directo): Cuenta el daño mismo, con un mes de historia. No permite probar qué cantidad causa un daño mayor.
- **Límites que ya declara:** Osinergmin solo da los últimos 30 días. Las empresas anotan tarde: los últimos días suben. Un usuario con dos cortes cuenta dos veces.

### Demanda eléctrica frente al año pasado · `demanda-electrica-cambio`

- **Qué dice:** Demanda promedio de 7 días comparada con la de los mismos 7 días de hace 52 semanas. No usa la máxima del día.
- **Cálculo:** 100 × (promedio de 7 días ÷ promedio de los mismos 7 días de hace 364 días − 1). Promedia la demanda media diaria.
- **Código:** solo en la página
- **Fuente:** COES, cálculo propio, https://www.coes.org.pe/Portal/portalinformacion/demanda
- **Unidad y escala:** %. Porcentaje de más o de menos que hace 52 semanas. Usa la demanda promedio de cada día, no la máxima. El 24 de diciembre se compara con la Navidad de 2025 y sale inflado. Sistema eléctrico nacional interconectado.
- **Datos:** por día; 721 valores, del 2025-01-06 al 2026-12-27. El último es 7,5.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 9
- **Ámbar:** valor ≥ 6
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): En dos años se pasó de 6 % cerca de 3 de cada 10 días y de 9 % pocos días. Un corte de verdad necesita la reserva del sistema, que todavía no tenemos.
- **Contraste con daños pasados** (sin): No tenemos los apagones por falta de energía ni la reserva del sistema para comparar.
- **Límites que ya declara:** Indicador calculado. El 24 de diciembre está inflado: hace 52 semanas cayó en Navidad.

### Demanda eléctrica máxima del día · `demanda-electrica-max`

- **Qué dice:** La mayor demanda del sistema nacional en ese día.
- **Cálculo:** Máximo de la demanda ejecutada del día; solo días con 48 lecturas.
- **Código:** solo en la página
- **Fuente:** COES, https://www.coes.org.pe/Portal/portalinformacion/demanda
- **Unidad y escala:** MW. Megavatios en el momento de mayor consumo del día. Sistema eléctrico nacional interconectado.
- **Datos:** por día; 1091 valores, del 2024-01-02 al 2026-12-27. El último es 8394.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 8700
- **Ámbar:** valor ≥ 8400
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): Cerca del récord de los tres últimos años (9 090 MW). Falta la capacidad disponible para decir cuánto margen queda.
- **Contraste con daños pasados** (sin): No tenemos los apagones por falta de energía ni la reserva del sistema para comparar.
- **Límites que ya declara:** Baja los domingos y feriados: compare con el mismo día de la semana.

### Alza de los alimentos en un año, Lima · `precio-alimentos-anual`

- **Qué dice:** Índice de precios de alimentos y bebidas frente al mismo mes del año anterior.
- **Cálculo:** 100 × (índice ÷ índice de 12 meses antes − 1).
- **Código:** solo en la página; el Tablero usa el del INEI por ciudad
- **Fuente:** INEI, por el BCRP, https://estadisticas.bcrp.gob.pe/estadisticas/series/mensuales/resultados/PN39445PM/html
- **Unidad y escala:** %. Porcentaje de alza frente al mismo mes del año anterior. Solo Lima.
- **Datos:** por mes; 24 valores, del 2024-12-01 al 2026-11-01. El último es 7,37.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 6
- **Ámbar:** valor ≥ 3
- **Mejora:** valor ≤ 1
- **Por qué ese corte** (sustento publicado): 3 % es el techo del rango meta de inflación del Banco Central, que es para todos los precios y no solo alimentos. El doble, para el rojo, es juicio nuestro.
- **Citas del corte:** Banco Central, folleto institucional, https://www.bcrp.gob.pe/docs/sobre-el-bcrp/folleto/folleto-institucional-2.pdf
- **Contraste con daños pasados** (sin): No tenemos un dato por semana de familias que dejaron de comer o de comprar. El corte mira qué tan raro es el cambio, no qué daño causó. ¿Hay una encuesta de hambre o de ollas comunes que se pueda usar?
- **Límites que ya declara:** Solo Lima Metropolitana.

### Alza de los alimentos en un mes, Lima · `precio-alimentos-mes`

- **Qué dice:** Índice de precios de alimentos y bebidas frente al mes anterior.
- **Cálculo:** 100 × (índice ÷ índice del mes anterior − 1).
- **Código:** solo en la página
- **Fuente:** INEI, por el BCRP, https://estadisticas.bcrp.gob.pe/estadisticas/series/mensuales/resultados/PN39445PM/html
- **Unidad y escala:** %. Porcentaje de alza frente al mes anterior. Solo Lima.
- **Datos:** por mes; 35 valores, del 2024-01-01 al 2026-11-01. El último es 2,29.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 1,2
- **Ámbar:** valor ≥ 0,6
- **Mejora:** valor ≤ -0,3
- **Por qué ese corte** (sustento nuestro): En tres años, uno de cada diez meses pasó de 1,2 %.
- **Contraste con daños pasados** (sin): No tenemos un dato por semana de familias que dejaron de comer o de comprar. El corte mira qué tan raro es el cambio, no qué daño causó. ¿Hay una encuesta de hambre o de ollas comunes que se pueda usar?
- **Límites que ya declara:** Solo Lima Metropolitana.

### Cortes de agua de más de 18 horas · `agua-mas-18h`

- **Qué dice:** Cortes de agua potable que ese día ya pasaban de 18 horas, según la hora prevista de reposición.
- **Cálculo:** Cortes con retorno previsto 18 horas o más después del inicio, contados desde que cumplen 18 horas.
- **Código:** solo en la página
- **Fuente:** SUNASS, registro de interrupciones, cálculo propio, https://aplicaciones.sunass.gob.pe/Interrupciones/consultaInterrupcion.html
- **Unidad y escala:** cortes. Cortes activos en el día que ya pasaban de 18 horas. Solo lo que anotan las empresas de agua; si una deja de anotar, parece que no hay cortes.
- **Datos:** por día; 446 valores, del 2025-10-08 al 2026-12-27. El último es 8.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 16
- **Ámbar:** valor ≥ 10
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): Desde las 18 horas, el reglamento de la SUNASS (artículo 76) pide a la empresa dar agua por otro medio; donde el servicio ya dura menos de 18 horas al día, el plazo es de 24. Cuántos cortes hacen un ámbar o un rojo es juicio nuestro: 10 y 16 se pasaron 1 de cada 5 y 1 de cada 20 días desde octubre de 2025.
- **Citas del corte:** Resolución 095-2022-SUNASS-CD, https://busquedas.elperuano.pe/dispositivo/NL/2115294-1; Infobae, marzo de 2026, https://www.infobae.com/peru/2026/03/16/corte-de-agua-en-lima-y-callao-empresas-deben-informar-48-horas-antes-de-suspension-en-que-casos-se-envia-una-cisterna/
- **Contraste con daños pasados** (directo): Cuenta el daño mismo, pero no a cuánta gente enfermó o dejó sin agua. El corte dice qué tan raro es. Falta cruzarlo con las diarreas por ciudad.
- **Límites que ya declara:** Indicador calculado. Desde las 18 horas la empresa debe dar agua por cisterna (artículo 76 del Reglamento de Calidad, https://busquedas.elperuano.pe/dispositivo/NL/2115294-1); donde el servicio diario ya es menor a 18 horas, el plazo es 24. La empresa anota la hora en que prevé reponer: el corte real puede durar más. Cuenta lo que cada empresa anota. Si una empresa deja de anotar, parece que no hay cortes: EPS Grau (Piura) no anota ninguno desde el 11 de diciembre, aunque la ciudad sigue sin agua según la prensa. De EMAPICA (Ica) no hay ninguno que empiece después del 17 de diciembre.

### Conexiones sin agua en el día · `agua-conexiones`

- **Qué dice:** Suma de conexiones de los cortes con alguna hora de ese día.
- **Cálculo:** Suma de conexiones de los cortes con alguna hora del día, sin los de cifra dudosa. La tabla no trae el tipo de servicio, así que no se puede separar un corte de solo alcantarillado.
- **Código:** solo en la página, con la rama `data-cortes-agua`
- **Fuente:** SUNASS, registro de interrupciones, https://aplicaciones.sunass.gob.pe/Interrupciones/consultaInterrupcion.html
- **Unidad y escala:** conexiones. Conexiones: una casa o un edificio cuenta como una. Una con dos cortes cuenta dos veces. Solo lo que anotan las empresas de agua; si una deja de anotar, parece que no hay cortes.
- **Datos:** por día; 27 valores, del 2026-12-01 al 2026-12-27. El último es 361065.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 450000
- **Ámbar:** valor ≥ 400000
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): Solo hay un mes de historia: tómenlo como punto de partida.
- **Contraste con daños pasados** (directo): Cuenta el daño mismo, con un mes de historia. No permite probar qué cantidad causa un daño mayor.
- **Límites que ya declara:** Solo desde diciembre: las conexiones se guardan desde hace un mes. Cuenta lo que cada empresa anota. Si una empresa deja de anotar, parece que no hay cortes: EPS Grau (Piura) no anota ninguno desde el 11 de diciembre, aunque la ciudad sigue sin agua según la prensa. De EMAPICA (Ica) no hay ninguno que empiece después del 17 de diciembre.

### Conexiones con más de 18 horas sin agua · `agua-conexiones-18h`

- **Qué dice:** Suma de conexiones de los cortes que ese día ya pasaban de 18 horas.
- **Cálculo:** Lo mismo, desde que el corte cumple 18 horas. Los que duran menos no entran.
- **Código:** solo en la página, con la rama `data-cortes-agua`
- **Fuente:** SUNASS, registro de interrupciones, cálculo propio, https://aplicaciones.sunass.gob.pe/Interrupciones/consultaInterrupcion.html
- **Unidad y escala:** conexiones. Conexiones: una casa o un edificio cuenta como una. Una con dos cortes cuenta dos veces. Solo lo que anotan las empresas de agua; si una deja de anotar, parece que no hay cortes.
- **Datos:** por día; 27 valores, del 2026-12-01 al 2026-12-27. El último es 97209.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 75000
- **Ámbar:** valor ≥ 25000
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): Las 18 horas vienen del reglamento de la SUNASS (artículo 76); la cantidad de conexiones es juicio nuestro, con solo un mes de historia.
- **Citas del corte:** Resolución 095-2022-SUNASS-CD, https://busquedas.elperuano.pe/dispositivo/NL/2115294-1; Infobae, marzo de 2026, https://www.infobae.com/peru/2026/03/16/corte-de-agua-en-lima-y-callao-empresas-deben-informar-48-horas-antes-de-suspension-en-que-casos-se-envia-una-cisterna/
- **Contraste con daños pasados** (directo): Cuenta el daño mismo, con un mes de historia. No permite probar qué cantidad causa un daño mayor.
- **Límites que ya declara:** Indicador calculado. Solo desde diciembre. Cuenta lo que cada empresa anota. Si una empresa deja de anotar, parece que no hay cortes: EPS Grau (Piura) no anota ninguno desde el 11 de diciembre, aunque la ciudad sigue sin agua según la prensa. De EMAPICA (Ica) no hay ninguno que empiece después del 17 de diciembre.

### Alimentos en Lima frente a lo usual · `mercado-total-cambio`

- **Qué dice:** Cambio frente al promedio de los últimos cuatro días iguales.
- **Cálculo:** El porcentaje que escribe el boletín, no uno recalculado. Con los totales de la página, 90 de 94 días coinciden a un punto. No coinciden el 26 de enero, el 2 y el 9 de febrero y el 28 de octubre de 2026.
- **Código:** `ext_midagri.py`
- **Fuente:** MIDAGRI, boletín diario, https://www.gob.pe/institucion/midagri/informes-publicaciones/8885736
- **Unidad y escala:** %. Porcentaje frente a los últimos cuatro días iguales. Negativo es menos comida. Un solo mercado, en Lima.
- **Datos:** por día; 194 valores, del 2025-10-14 al 2026-12-28. El último es -25.
- **Lo malo es que:** baja
- **Rojo:** valor ≤ -25
- **Ámbar:** valor ≤ -13
- **Mejora:** valor ≥ 10
- **Por qué ese corte** (sustento nuestro): Bajó de −13 % 1 de cada 10 días en el último año, y muy pocos días de −25 %. Es el mercado de Lima: no dice si falta comida en Piura.
- **Contraste con daños pasados** (sin): No tenemos un dato por semana de familias que dejaron de comer o de comprar. El corte mira qué tan raro es el cambio, no qué daño causó. ¿Hay una encuesta de hambre o de ollas comunes que se pueda usar?
- **Límites que ya declara:** Ya es una comparación. Queda sin dato cuando el boletín dice «similar» y no da el porcentaje.
- **Cortes por periodo (propuesta):** Promedio de los días del periodo. Con menos de 5 días de mercado no hay color: en la semana de Navidad solo hubo 3. En las semanas con 5 días o más, bajó de −8 % cerca de 1 de cada 10 veces y nunca de −12 %.
  - Desde el 1 de noviembre (Igual que el mes: sin color). Rojo: sin regla. Ámbar: sin regla. Sale sin color.
  - Último mes (Cada día se compara con las 4 semanas de antes: promediar un mes de esas comparaciones no dice nada claro. Sin color). Rojo: sin regla. Ámbar: sin regla. Sale sin color.
  - Última semana (del 22 dic al 28 dic). Rojo: promedio hasta −12 %. Ámbar: promedio hasta −8 %. Sale sin color: hay menos de 5 días de mercado, y así no da color.

### Alimentos que entran al mercado mayorista de Lima · `mercado-total`

- **Qué dice:** Toneladas que entraron de madrugada al Gran Mercado Mayorista.
- **Cálculo:** Total que dice la frase del boletín.
- **Código:** `ext_midagri.py`
- **Fuente:** MIDAGRI, boletín diario, https://www.gob.pe/institucion/midagri/informes-publicaciones/8885736
- **Unidad y escala:** toneladas. Toneladas que entraron en una madrugada. Un solo mercado, en Lima.
- **Datos:** por día; 269 valores, del 2025-10-01 al 2026-12-28. El último es 4494.
- **Lo malo es que:** baja
- **Rojo:** sin regla
- **Ámbar:** sin regla
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): Unos días entra mucho más que otros, así que un corte en toneladas engaña. Sugerimos decidir sobre «Alimentos en Lima frente a lo usual».
- **Contraste con daños pasados** (sin): No tenemos un dato por semana de familias que dejaron de comer o de comprar. El corte mira qué tan raro es el cambio, no qué daño causó. ¿Hay una encuesta de hambre o de ollas comunes que se pueda usar?
- **Límites que ya declara:** Mide Lima. Solo días hábiles; unos días entra mucho más que otros: compare con el mismo día de la semana.

### Papa que entra al mercado mayorista de Lima · `mercado-papa`

- **Qué dice:** Toneladas de papa que entraron de madrugada.
- **Cálculo:** Total de papa de la misma frase.
- **Código:** `ext_midagri.py`
- **Fuente:** MIDAGRI, boletín diario, https://www.gob.pe/institucion/midagri/informes-publicaciones/8885736
- **Unidad y escala:** toneladas. Toneladas que entraron en una madrugada. Un solo mercado, en Lima.
- **Datos:** por día; 269 valores, del 2025-10-01 al 2026-12-28. El último es 779.
- **Lo malo es que:** baja
- **Rojo:** sin regla
- **Ámbar:** sin regla
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): Unos días entra mucho más que otros, así que un corte en toneladas engaña. ¿Le ponen corte?
- **Contraste con daños pasados** (sin): No tenemos un dato por semana de familias que dejaron de comer o de comprar. El corte mira qué tan raro es el cambio, no qué daño causó. ¿Hay una encuesta de hambre o de ollas comunes que se pueda usar?
- **Límites que ya declara:** Solo días hábiles.

### Precio de papa blanca al por mayor en Lima · `precio-papa`

- **Qué dice:** Soles por kilo de papa blanca, promedio de los boletines de la semana que empieza ese domingo.
- **Cálculo:** Promedio de los boletines de la semana que empieza el domingo, en soles por kilo. Antes de octubre de 2026, una lectura por semana.
- **Código:** `ext_precios.py`
- **Fuente:** MIDAGRI, reporte diario del Gran Mercado Mayorista de Lima, https://www.gob.pe/institucion/midagri/colecciones/335-reporte-de-ingreso-y-precios-en-el-gran-mercado-mayorista-de-lima
- **Unidad y escala:** soles por kilo. Soles por kilo al por mayor, promedio de la semana. No es lo que paga la familia en su mercado. Solo Lima. No dice el precio en Piura ni en Arequipa.
- **Datos:** por semana; 108 valores, del 2024-12-01 al 2026-12-27. El último es 4,25; el último período todavía puede cambiar.
- **Lo malo es que:** sube
- **Rojo:** crecimiento en 4 semanas, % ≥ 50 y cambio frente al año pasado, % ≥ 50
- **Ámbar:** crecimiento en 4 semanas, % ≥ 25 y cambio frente al año pasado, % ≥ 25 **o** cambio frente al año pasado, % ≥ 100
- **Mejora:** crecimiento en 4 semanas, % ≤ -25
- **Por qué ese corte** (sustento nuestro): Rojo es subir la mitad o más en 4 semanas y estar también 50 % por encima del año pasado. Se piden las dos cosas porque estos precios saltan mucho de una semana a otra y también con la cosecha. El segundo ámbar mantiene la señal si el precio se queda alto. Son dos años de historia.
- **Contraste con daños pasados** (sin): No tenemos un dato por semana de familias que dejaron de comer o de comprar. El corte mira qué tan raro es el cambio, no qué daño causó. ¿Hay una encuesta de hambre o de ollas comunes que se pueda usar?
- **Límites que ya declara:** Antes de octubre de 2026 hay una sola lectura por semana; desde entonces, el promedio de los días con boletín. La semana del 27 de diciembre solo tiene el lunes 28. Son precios de Lima, no de las zonas afectadas.
- **Cortes por periodo (propuesta):** Precio promedio del periodo. En la semana y el mes se piden las dos cosas: que suba y que esté por encima del año pasado. Desde noviembre, solo contra las mismas fechas del año pasado. Juicio nuestro, con dos años de historia.
  - Desde el 1 de noviembre (del 1 nov al 26 dic). Rojo: sube 100 % frente a las mismas fechas del año pasado. Ámbar: sube 50 % frente a las mismas fechas del año pasado. Sale rojo: promedio 2,5; +259,9 % frente al año pasado.
  - Último mes (del 29 nov al 26 dic). Rojo: sube 50 % frente a las 4 semanas anteriores y sube 50 % frente a las mismas fechas del año pasado. Ámbar: sube 25 % frente a las 4 semanas anteriores y sube 25 % frente a las mismas fechas del año pasado o sube 100 % frente a las mismas fechas del año pasado. Sale rojo: promedio 3,3; +79,6 % frente al anterior; +370,8 % frente al año pasado.
  - Última semana (del 20 dic al 26 dic). Rojo: sube 20 % frente a la semana anterior y sube 50 % frente a las mismas fechas del año pasado. Ámbar: sube 10 % frente a la semana anterior y sube 25 % frente a las mismas fechas del año pasado o sube 100 % frente a las mismas fechas del año pasado. Sale rojo: promedio 4,1; +54,5 % frente al anterior; +487,1 % frente al año pasado.

### Precio de cebolla roja al por mayor en Lima · `precio-cebolla`

- **Qué dice:** Soles por kilo de cebolla roja, promedio de los boletines de la semana que empieza ese domingo.
- **Cálculo:** Promedio de los boletines de la semana que empieza el domingo, en soles por kilo. Antes de octubre de 2026, una lectura por semana.
- **Código:** `ext_precios.py`
- **Fuente:** MIDAGRI, reporte diario del Gran Mercado Mayorista de Lima, https://www.gob.pe/institucion/midagri/colecciones/335-reporte-de-ingreso-y-precios-en-el-gran-mercado-mayorista-de-lima
- **Unidad y escala:** soles por kilo. Soles por kilo al por mayor, promedio de la semana. No es lo que paga la familia en su mercado. Solo Lima. No dice el precio en Piura ni en Arequipa.
- **Datos:** por semana; 108 valores, del 2024-12-01 al 2026-12-27. El último es 2,68; el último período todavía puede cambiar.
- **Lo malo es que:** sube
- **Rojo:** crecimiento en 4 semanas, % ≥ 50 y cambio frente al año pasado, % ≥ 50
- **Ámbar:** crecimiento en 4 semanas, % ≥ 25 y cambio frente al año pasado, % ≥ 25 **o** cambio frente al año pasado, % ≥ 100
- **Mejora:** crecimiento en 4 semanas, % ≤ -25
- **Por qué ese corte** (sustento nuestro): Rojo es subir la mitad o más en 4 semanas y estar también 50 % por encima del año pasado. Se piden las dos cosas porque estos precios saltan mucho de una semana a otra y también con la cosecha. El segundo ámbar mantiene la señal si el precio se queda alto. Son dos años de historia.
- **Contraste con daños pasados** (sin): No tenemos un dato por semana de familias que dejaron de comer o de comprar. El corte mira qué tan raro es el cambio, no qué daño causó. ¿Hay una encuesta de hambre o de ollas comunes que se pueda usar?
- **Límites que ya declara:** Antes de octubre de 2026 hay una sola lectura por semana; desde entonces, el promedio de los días con boletín. La semana del 27 de diciembre solo tiene el lunes 28. Son precios de Lima, no de las zonas afectadas.
- **Cortes por periodo (propuesta):** Precio promedio del periodo. En la semana y el mes se piden las dos cosas: que suba y que esté por encima del año pasado. Desde noviembre, solo contra las mismas fechas del año pasado. Juicio nuestro, con dos años de historia.
  - Desde el 1 de noviembre (del 1 nov al 26 dic). Rojo: sube 100 % frente a las mismas fechas del año pasado. Ámbar: sube 50 % frente a las mismas fechas del año pasado. Sale rojo: promedio 2,8; +121,1 % frente al año pasado.
  - Último mes (del 29 nov al 26 dic). Rojo: sube 50 % frente a las 4 semanas anteriores y sube 50 % frente a las mismas fechas del año pasado. Ámbar: sube 25 % frente a las 4 semanas anteriores y sube 25 % frente a las mismas fechas del año pasado o sube 100 % frente a las mismas fechas del año pasado. Sale ámbar: promedio 3,1; +33,1 % frente al anterior; +144,2 % frente al año pasado.
  - Última semana (del 20 dic al 26 dic). Rojo: sube 20 % frente a la semana anterior y sube 50 % frente a las mismas fechas del año pasado. Ámbar: sube 10 % frente a la semana anterior y sube 25 % frente a las mismas fechas del año pasado o sube 100 % frente a las mismas fechas del año pasado. Sale ámbar: promedio 3,1; −9,1 % frente al anterior; +138,5 % frente al año pasado.

### Precio de limón al por mayor en Lima · `precio-limon`

- **Qué dice:** Soles por kilo de limón, promedio de los boletines de la semana que empieza ese domingo.
- **Cálculo:** Promedio de los boletines de la semana que empieza el domingo, en soles por kilo. Antes de octubre de 2026, una lectura por semana.
- **Código:** `ext_precios.py`
- **Fuente:** MIDAGRI, reporte diario del Gran Mercado Mayorista de Lima, https://www.gob.pe/institucion/midagri/colecciones/335-reporte-de-ingreso-y-precios-en-el-gran-mercado-mayorista-de-lima
- **Unidad y escala:** soles por kilo. Soles por kilo al por mayor, promedio de la semana. No es lo que paga la familia en su mercado. Solo Lima. No dice el precio en Piura ni en Arequipa.
- **Datos:** por semana; 108 valores, del 2024-12-01 al 2026-12-27. El último es 1,72; el último período todavía puede cambiar.
- **Lo malo es que:** sube
- **Rojo:** crecimiento en 4 semanas, % ≥ 50 y cambio frente al año pasado, % ≥ 50
- **Ámbar:** crecimiento en 4 semanas, % ≥ 25 y cambio frente al año pasado, % ≥ 25 **o** cambio frente al año pasado, % ≥ 100
- **Mejora:** crecimiento en 4 semanas, % ≤ -25
- **Por qué ese corte** (sustento nuestro): Rojo es subir la mitad o más en 4 semanas y estar también 50 % por encima del año pasado. Se piden las dos cosas porque estos precios saltan mucho de una semana a otra y también con la cosecha. El segundo ámbar mantiene la señal si el precio se queda alto. Son dos años de historia.
- **Contraste con daños pasados** (sin): No tenemos un dato por semana de familias que dejaron de comer o de comprar. El corte mira qué tan raro es el cambio, no qué daño causó. ¿Hay una encuesta de hambre o de ollas comunes que se pueda usar?
- **Límites que ya declara:** Antes de octubre de 2026 hay una sola lectura por semana; desde entonces, el promedio de los días con boletín. La semana del 27 de diciembre solo tiene el lunes 28. Son precios de Lima, no de las zonas afectadas.
- **Cortes por periodo (propuesta):** Precio promedio del periodo. En la semana y el mes se piden las dos cosas: que suba y que esté por encima del año pasado. Desde noviembre, solo contra las mismas fechas del año pasado. Juicio nuestro, con dos años de historia.
  - Desde el 1 de noviembre (del 1 nov al 26 dic). Rojo: sube 100 % frente a las mismas fechas del año pasado. Ámbar: sube 50 % frente a las mismas fechas del año pasado. Sale verde: promedio 1,3; −16,9 % frente al año pasado.
  - Último mes (del 29 nov al 26 dic). Rojo: sube 50 % frente a las 4 semanas anteriores y sube 50 % frente a las mismas fechas del año pasado. Ámbar: sube 25 % frente a las 4 semanas anteriores y sube 25 % frente a las mismas fechas del año pasado o sube 100 % frente a las mismas fechas del año pasado. Sale verde: promedio 1,4; +18,2 % frente al anterior; +3,8 % frente al año pasado.
  - Última semana (del 20 dic al 26 dic). Rojo: sube 20 % frente a la semana anterior y sube 50 % frente a las mismas fechas del año pasado. Ámbar: sube 10 % frente a la semana anterior y sube 25 % frente a las mismas fechas del año pasado o sube 100 % frente a las mismas fechas del año pasado. Sale verde: promedio 1,5; +1,4 % frente al anterior; +19,7 % frente al año pasado.

### Precio de tomate al por mayor en Lima · `precio-tomate`

- **Qué dice:** Soles por kilo de tomate, promedio de los boletines de la semana que empieza ese domingo.
- **Cálculo:** Promedio de los boletines de la semana que empieza el domingo, en soles por kilo. Antes de octubre de 2026, una lectura por semana.
- **Código:** `ext_precios.py`
- **Fuente:** MIDAGRI, reporte diario del Gran Mercado Mayorista de Lima, https://www.gob.pe/institucion/midagri/colecciones/335-reporte-de-ingreso-y-precios-en-el-gran-mercado-mayorista-de-lima
- **Unidad y escala:** soles por kilo. Soles por kilo al por mayor, promedio de la semana. No es lo que paga la familia en su mercado. Solo Lima. No dice el precio en Piura ni en Arequipa.
- **Datos:** por semana; 108 valores, del 2024-12-01 al 2026-12-27. El último es 3,89; el último período todavía puede cambiar.
- **Lo malo es que:** sube
- **Rojo:** crecimiento en 4 semanas, % ≥ 50 y cambio frente al año pasado, % ≥ 50
- **Ámbar:** crecimiento en 4 semanas, % ≥ 25 y cambio frente al año pasado, % ≥ 25 **o** cambio frente al año pasado, % ≥ 100
- **Mejora:** crecimiento en 4 semanas, % ≤ -25
- **Por qué ese corte** (sustento nuestro): Rojo es subir la mitad o más en 4 semanas y estar también 50 % por encima del año pasado. Se piden las dos cosas porque estos precios saltan mucho de una semana a otra y también con la cosecha. El segundo ámbar mantiene la señal si el precio se queda alto. Son dos años de historia.
- **Contraste con daños pasados** (sin): No tenemos un dato por semana de familias que dejaron de comer o de comprar. El corte mira qué tan raro es el cambio, no qué daño causó. ¿Hay una encuesta de hambre o de ollas comunes que se pueda usar?
- **Límites que ya declara:** Antes de octubre de 2026 hay una sola lectura por semana; desde entonces, el promedio de los días con boletín. La semana del 27 de diciembre solo tiene el lunes 28. Son precios de Lima, no de las zonas afectadas.
- **Cortes por periodo (propuesta):** Precio promedio del periodo. En la semana y el mes se piden las dos cosas: que suba y que esté por encima del año pasado. Desde noviembre, solo contra las mismas fechas del año pasado. Juicio nuestro, con dos años de historia.
  - Desde el 1 de noviembre (del 1 nov al 26 dic). Rojo: sube 100 % frente a las mismas fechas del año pasado. Ámbar: sube 50 % frente a las mismas fechas del año pasado. Sale verde: promedio 3,3; +46,2 % frente al año pasado.
  - Último mes (del 29 nov al 26 dic). Rojo: sube 50 % frente a las 4 semanas anteriores y sube 50 % frente a las mismas fechas del año pasado. Ámbar: sube 25 % frente a las 4 semanas anteriores y sube 25 % frente a las mismas fechas del año pasado o sube 100 % frente a las mismas fechas del año pasado. Sale verde: promedio 3,4; +6,8 % frente al anterior; +72,5 % frente al año pasado.
  - Última semana (del 20 dic al 26 dic). Rojo: sube 20 % frente a la semana anterior y sube 50 % frente a las mismas fechas del año pasado. Ámbar: sube 10 % frente a la semana anterior y sube 25 % frente a las mismas fechas del año pasado o sube 100 % frente a las mismas fechas del año pasado. Sale ámbar: promedio 3,7; +10,4 % frente al anterior; +52,2 % frente al año pasado.

### Precio de zanahoria al por mayor en Lima · `precio-zanahoria`

- **Qué dice:** Soles por kilo de zanahoria, promedio de los boletines de la semana que empieza ese domingo.
- **Cálculo:** Promedio de los boletines de la semana que empieza el domingo, en soles por kilo. Antes de octubre de 2026, una lectura por semana.
- **Código:** `ext_precios.py`
- **Fuente:** MIDAGRI, reporte diario del Gran Mercado Mayorista de Lima, https://www.gob.pe/institucion/midagri/colecciones/335-reporte-de-ingreso-y-precios-en-el-gran-mercado-mayorista-de-lima
- **Unidad y escala:** soles por kilo. Soles por kilo al por mayor, promedio de la semana. No es lo que paga la familia en su mercado. Solo Lima. No dice el precio en Piura ni en Arequipa.
- **Datos:** por semana; 108 valores, del 2024-12-01 al 2026-12-27. El último es 2,23; el último período todavía puede cambiar.
- **Lo malo es que:** sube
- **Rojo:** crecimiento en 4 semanas, % ≥ 50 y cambio frente al año pasado, % ≥ 50
- **Ámbar:** crecimiento en 4 semanas, % ≥ 25 y cambio frente al año pasado, % ≥ 25 **o** cambio frente al año pasado, % ≥ 100
- **Mejora:** crecimiento en 4 semanas, % ≤ -25
- **Por qué ese corte** (sustento nuestro): Rojo es subir la mitad o más en 4 semanas y estar también 50 % por encima del año pasado. Se piden las dos cosas porque estos precios saltan mucho de una semana a otra y también con la cosecha. El segundo ámbar mantiene la señal si el precio se queda alto. Son dos años de historia.
- **Contraste con daños pasados** (sin): No tenemos un dato por semana de familias que dejaron de comer o de comprar. El corte mira qué tan raro es el cambio, no qué daño causó. ¿Hay una encuesta de hambre o de ollas comunes que se pueda usar?
- **Límites que ya declara:** Antes de octubre de 2026 hay una sola lectura por semana; desde entonces, el promedio de los días con boletín. La semana del 27 de diciembre solo tiene el lunes 28. Son precios de Lima, no de las zonas afectadas.
- **Cortes por periodo (propuesta):** Precio promedio del periodo. En la semana y el mes se piden las dos cosas: que suba y que esté por encima del año pasado. Desde noviembre, solo contra las mismas fechas del año pasado. Juicio nuestro, con dos años de historia.
  - Desde el 1 de noviembre (del 1 nov al 26 dic). Rojo: sube 100 % frente a las mismas fechas del año pasado. Ámbar: sube 50 % frente a las mismas fechas del año pasado. Sale rojo: promedio 2,8; +107,1 % frente al año pasado.
  - Último mes (del 29 nov al 26 dic). Rojo: sube 50 % frente a las 4 semanas anteriores y sube 50 % frente a las mismas fechas del año pasado. Ámbar: sube 25 % frente a las 4 semanas anteriores y sube 25 % frente a las mismas fechas del año pasado o sube 100 % frente a las mismas fechas del año pasado. Sale verde: promedio 2,4; −26,3 % frente al anterior; +95,1 % frente al año pasado.
  - Última semana (del 20 dic al 26 dic). Rojo: sube 20 % frente a la semana anterior y sube 50 % frente a las mismas fechas del año pasado. Ámbar: sube 10 % frente a la semana anterior y sube 25 % frente a las mismas fechas del año pasado o sube 100 % frente a las mismas fechas del año pasado. Sale rojo: promedio 2,1; +20,2 % frente al anterior; +77,8 % frente al año pasado.

### Precio de pollo vivo al por mayor en Lima · `precio-pollo`

- **Qué dice:** Soles por kilo de pollo vivo, promedio de los boletines de la semana que empieza ese domingo.
- **Cálculo:** Promedio de los boletines de la semana que empieza el domingo, en soles por kilo. Antes de octubre de 2026, una lectura por semana.
- **Código:** `ext_precios.py`
- **Fuente:** MIDAGRI, boletín diario de aves, https://www.gob.pe/institucion/midagri/colecciones/4-boletin-diario-de-comercializacion-y-precio-de-aves
- **Unidad y escala:** soles por kilo. Soles por kilo al por mayor, promedio de la semana. No es lo que paga la familia en su mercado. Solo Lima. No dice el precio en Piura ni en Arequipa.
- **Datos:** por semana; 107 valores, del 2024-12-01 al 2026-12-27. El último es 7,4; el último período todavía puede cambiar.
- **Lo malo es que:** sube
- **Rojo:** crecimiento en 4 semanas, % ≥ 25 y cambio frente al año pasado, % ≥ 25
- **Ámbar:** crecimiento en 4 semanas, % ≥ 15 y cambio frente al año pasado, % ≥ 15 **o** cambio frente al año pasado, % ≥ 50
- **Mejora:** crecimiento en 4 semanas, % ≤ -15
- **Por qué ese corte** (sustento nuestro): El pollo varía menos que las verduras, así que los cortes son la mitad. Se pide que suba en 4 semanas y que esté también por encima del año pasado. Son dos años de historia.
- **Contraste con daños pasados** (sin): No tenemos un dato por semana de familias que dejaron de comer o de comprar. El corte mira qué tan raro es el cambio, no qué daño causó. ¿Hay una encuesta de hambre o de ollas comunes que se pueda usar?
- **Límites que ya declara:** Antes de octubre de 2026 hay una sola lectura por semana; desde entonces, el promedio de los días con boletín. La semana del 27 de diciembre solo tiene el lunes 28. Son precios de Lima, no de las zonas afectadas.
- **Cortes por periodo (propuesta):** Precio promedio del periodo. En la semana y el mes se piden las dos cosas: que suba y que esté por encima del año pasado. Desde noviembre, solo contra las mismas fechas del año pasado. Juicio nuestro, con dos años de historia.
  - Desde el 1 de noviembre (del 1 nov al 26 dic). Rojo: sube 50 % frente a las mismas fechas del año pasado. Ámbar: sube 25 % frente a las mismas fechas del año pasado. Sale verde: promedio 6,6; +5,2 % frente al año pasado.
  - Último mes (del 29 nov al 26 dic). Rojo: sube 25 % frente a las 4 semanas anteriores y sube 25 % frente a las mismas fechas del año pasado. Ámbar: sube 15 % frente a las 4 semanas anteriores y sube 15 % frente a las mismas fechas del año pasado o sube 50 % frente a las mismas fechas del año pasado. Sale verde: promedio 7,2; +19,5 % frente al anterior; +3 % frente al año pasado.
  - Última semana (del 20 dic al 26 dic). Rojo: sube 12 % frente a la semana anterior y sube 25 % frente a las mismas fechas del año pasado. Ámbar: sube 6 % frente a la semana anterior y sube 15 % frente a las mismas fechas del año pasado o sube 50 % frente a las mismas fechas del año pasado. Sale verde: promedio 7,4; 0 % frente al anterior; 0 % frente al año pasado.


## Sistema sanitario (8)

### Ocupación de camas de hospital · `hospitalizacion-ocupacion`

- **Qué dice:** Camas de hospitalización ocupadas entre operativas.
- **Cálculo:** 100 × ocupadas ÷ operativas. Días mal declarados, quitados a mano o por regla (`lim.py`).
- **Código:** `ext_camas.py`, medida `camas-ocupacion`, que usa 100 × (1 − libres ÷ todas)
- **Fuente:** MINSA, panel de camas, https://app.powerbi.com/view?r=eyJrIjoiODhjODhjN2ItMTFlYy00M2VjLWE2ZDAtNjAzODc1MzMwMmE1IiwidCI6Ijc5MDVjMWZjLTkzM2MtNDUyYS04YjgzLWIyZTU2NDU1ZDE2YSIsImMiOjR9
- **Unidad y escala:** %. De cada 100 camas en uso, cuántas están ocupadas. Hospitales del MINSA y de los gobiernos regionales. No incluye EsSalud ni clínicas.
- **Datos:** por día; 670 valores, del 2025-02-01 al 2026-12-28. El último es 70,1.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 90
- **Ámbar:** valor ≥ 85
- **Mejora:** sin regla
- **Por qué ese corte** (sustento publicado): La guía británica NICE pide planificar para no pasar de 90 %; 85 % es el límite seguro que se usaba antes.
- **Citas del corte:** Guía NICE, https://www.nice.org.uk/guidance/ng94/documents/draft-guideline-39
- **Contraste con daños pasados** (sin): El corte viene de una guía británica. No tenemos cuántos pacientes se quedaron sin cama ni las muertes por hospital. ¿El MINSA registra los pacientes rechazados o en espera?
- **Límites que ya declara:** Solo hospitales del MINSA y regionales. Domingos y feriados declaran menos hospitales. Se quitaron los días en que casi nadie declaró y los errores de hospitales que anotaron todas sus camas como dengue (Las Mercedes de Chiclayo, 171 camas fijas a fines de 2025, entre otros).
- **Cortes por periodo (propuesta):** Un porcentaje no se suma: es el promedio del periodo, con los mismos cortes de un día. La guía británica NICE pide planificar para no pasar de 90 %; 85 % es el límite seguro que se usaba antes.
  - Desde el 1 de noviembre (del 1 nov al 28 dic). Rojo: promedio desde 90 %. Ámbar: promedio desde 85 %. Sale verde: promedio 73,9.
  - Último mes (del 1 dic al 28 dic). Rojo: promedio desde 90 %. Ámbar: promedio desde 85 %. Sale verde: promedio 73.
  - Última semana (del 22 dic al 28 dic). Rojo: promedio desde 90 %. Ámbar: promedio desde 85 %. Sale verde: promedio 70,2.

### Ocupación de cuidados intensivos (UCI) · `uci-ocupacion`

- **Qué dice:** Camas UCI ocupadas entre operativas.
- **Cálculo:** 100 × (1 − libres ÷ operativas). Días mal declarados, quitados a mano o por regla (`lim.py`).
- **Código:** `ext_camas.py`, medida `camas-uci-ocupacion`
- **Fuente:** MINSA, panel de camas, https://app.powerbi.com/view?r=eyJrIjoiODhjODhjN2ItMTFlYy00M2VjLWE2ZDAtNjAzODc1MzMwMmE1IiwidCI6Ijc5MDVjMWZjLTkzM2MtNDUyYS04YjgzLWIyZTU2NDU1ZDE2YSIsImMiOjR9
- **Unidad y escala:** %. De cada 100 camas UCI en uso, cuántas están ocupadas. Hospitales del MINSA y de los gobiernos regionales. No incluye EsSalud ni clínicas.
- **Datos:** por día; 682 valores, del 2025-02-01 al 2026-12-28. El último es 84,9.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 90
- **Ámbar:** valor ≥ 85
- **Mejora:** sin regla
- **Por qué ese corte** (sustento publicado): Los mismos 85 y 90 % de hospitalización (NICE). Usarlos para UCI es juicio nuestro. El país puede salir en verde con departamentos llenos: el 28 de diciembre, Piura, Lambayeque, Tumbes y Tacna no tenían ninguna cama UCI libre. Además, en domingos declaran menos hospitales y el número sube: en el último año llegó a 85 % en 32 de 52 domingos y en 11 de 52 miércoles. ¿Prefieren el promedio de 7 días?
- **Citas del corte:** Guía NICE, https://www.nice.org.uk/guidance/ng94/documents/draft-guideline-39
- **Contraste con daños pasados** (sin): El corte viene de una guía británica. No tenemos cuántos pacientes se quedaron sin cama ni las muertes por hospital. ¿El MINSA registra los pacientes rechazados o en espera?
- **Límites que ya declara:** Solo hospitales del MINSA y regionales. Domingos y feriados declaran menos hospitales. Se quitaron los días en que casi nadie declaró y los errores de hospitales que anotaron todas sus camas como dengue (Las Mercedes de Chiclayo, 171 camas fijas a fines de 2025, entre otros).
- **Cortes por periodo (propuesta):** Un porcentaje no se suma: es el promedio del periodo, con los mismos cortes de un día. Usar 85 y 90 % para UCI es juicio nuestro.
  - Desde el 1 de noviembre (del 1 nov al 28 dic). Rojo: promedio desde 90 %. Ámbar: promedio desde 85 %. Sale ámbar: promedio 85,2.
  - Último mes (del 1 dic al 28 dic). Rojo: promedio desde 90 %. Ámbar: promedio desde 85 %. Sale verde: promedio 84,8.
  - Última semana (del 22 dic al 28 dic). Rojo: promedio desde 90 %. Ámbar: promedio desde 85 %. Sale verde: promedio 84,8.

### Camas de hospital disponibles · `camas-disponibles`

- **Qué dice:** Camas de hospitalización libres.
- **Cálculo:** Camas de hospitalización libres. Días mal declarados, quitados a mano o por regla (`lim.py`).
- **Código:** `ext_camas.py`
- **Fuente:** MINSA, panel de camas, https://app.powerbi.com/view?r=eyJrIjoiODhjODhjN2ItMTFlYy00M2VjLWE2ZDAtNjAzODc1MzMwMmE1IiwidCI6Ijc5MDVjMWZjLTkzM2MtNDUyYS04YjgzLWIyZTU2NDU1ZDE2YSIsImMiOjR9
- **Unidad y escala:** camas. Camas libres en el día. Hospitales del MINSA y de los gobiernos regionales. No incluye EsSalud ni clínicas.
- **Datos:** por día; 670 valores, del 2025-02-01 al 2026-12-28. El último es 4826.
- **Lo malo es que:** baja
- **Rojo:** cambio frente al año pasado, % ≤ -15
- **Ámbar:** cambio frente al año pasado, % ≤ -5
- **Mejora:** cambio frente al año pasado, % ≥ 10
- **Por qué ese corte** (sustento nuestro): Compara con las mismas semanas del año pasado. De un día a otro engaña: en domingos y feriados declaran menos hospitales y parece que se acaban las camas. Para eso, miren la ocupación.
- **Contraste con daños pasados** (sin): No tenemos cuántos pacientes se quedaron sin cama. El corte mira qué tan raro es, no qué daño causó. ¿El MINSA registra los pacientes rechazados o en espera?
- **Límites que ya declara:** Solo hospitales del MINSA y regionales. Domingos y feriados declaran menos hospitales. Se quitaron los días en que casi nadie declaró y los errores de hospitales que anotaron todas sus camas como dengue (Las Mercedes de Chiclayo, 171 camas fijas a fines de 2025, entre otros).
- **Cortes por periodo (propuesta):** Una cama libre hoy y mañana es la misma: no se suma, se promedia. Contra las mismas fechas del año pasado.
  - Desde el 1 de noviembre (del 1 nov al 28 dic). Rojo: baja 15 % frente a las mismas fechas del año pasado. Ámbar: baja 5 % frente a las mismas fechas del año pasado. Sale ámbar: promedio 4 002; −9,9 % frente al año pasado.
  - Último mes (del 1 dic al 28 dic). Rojo: baja 15 % frente a las mismas fechas del año pasado. Ámbar: baja 5 % frente a las mismas fechas del año pasado. Sale ámbar: promedio 4 124; −11,2 % frente al año pasado.
  - Última semana (del 22 dic al 28 dic). Rojo: baja 15 % frente a las mismas fechas del año pasado. Ámbar: baja 5 % frente a las mismas fechas del año pasado. Sale ámbar: promedio 4 452; −13,8 % frente al año pasado.

### Camas UCI disponibles · `uci-disponibles`

- **Qué dice:** Camas UCI libres.
- **Cálculo:** Camas UCI libres. Días mal declarados, quitados a mano o por regla (`lim.py`).
- **Código:** `ext_camas.py`, medida `camas-uci-disponibles`
- **Fuente:** MINSA, panel de camas, https://app.powerbi.com/view?r=eyJrIjoiODhjODhjN2ItMTFlYy00M2VjLWE2ZDAtNjAzODc1MzMwMmE1IiwidCI6Ijc5MDVjMWZjLTkzM2MtNDUyYS04YjgzLWIyZTU2NDU1ZDE2YSIsImMiOjR9
- **Unidad y escala:** camas. Camas UCI libres en el día. Hospitales del MINSA y de los gobiernos regionales. No incluye EsSalud ni clínicas.
- **Datos:** por día; 682 valores, del 2025-02-01 al 2026-12-28. El último es 179.
- **Lo malo es que:** baja
- **Rojo:** cambio frente al año pasado, % ≤ -20
- **Ámbar:** cambio frente al año pasado, % ≤ -10
- **Mejora:** cambio frente al año pasado, % ≥ 10
- **Por qué ese corte** (sustento nuestro): Compara con las mismas semanas del año pasado.
- **Contraste con daños pasados** (sin): No tenemos cuántos pacientes se quedaron sin cama. El corte mira qué tan raro es, no qué daño causó. ¿El MINSA registra los pacientes rechazados o en espera?
- **Límites que ya declara:** Solo hospitales del MINSA y regionales. Domingos y feriados declaran menos hospitales. Se quitaron los días en que casi nadie declaró y los errores de hospitales que anotaron todas sus camas como dengue (Las Mercedes de Chiclayo, 171 camas fijas a fines de 2025, entre otros).
- **Cortes por periodo (propuesta):** Una cama libre hoy y mañana es la misma: no se suma, se promedia. Contra las mismas fechas del año pasado.
  - Desde el 1 de noviembre (del 1 nov al 28 dic). Rojo: baja 20 % frente a las mismas fechas del año pasado. Ámbar: baja 10 % frente a las mismas fechas del año pasado. Sale verde: promedio 166,8; −8,3 % frente al año pasado.
  - Último mes (del 1 dic al 28 dic). Rojo: baja 20 % frente a las mismas fechas del año pasado. Ámbar: baja 10 % frente a las mismas fechas del año pasado. Sale verde: promedio 171,9; −5,7 % frente al año pasado.
  - Última semana (del 22 dic al 28 dic). Rojo: baja 20 % frente a las mismas fechas del año pasado. Ámbar: baja 10 % frente a las mismas fechas del año pasado. Sale verde: promedio 170,3; −6,4 % frente al año pasado.

### Camas con dengue por hospital que declara · `camas-dengue-por-hospital`

- **Qué dice:** Camas ocupadas por dengue entre hospitales que declararon ese día.
- **Cálculo:** Camas con dengue ÷ hospitales que declararon ese día. Días mal declarados, quitados a mano o por regla (`lim.py`).
- **Código:** solo en la página
- **Fuente:** MINSA, panel de camas, https://app.powerbi.com/view?r=eyJrIjoiODhjODhjN2ItMTFlYy00M2VjLWE2ZDAtNjAzODc1MzMwMmE1IiwidCI6Ijc5MDVjMWZjLTkzM2MtNDUyYS04YjgzLWIyZTU2NDU1ZDE2YSIsImMiOjR9
- **Unidad y escala:** camas por hospital. Promedio por hospital. Un 8 quiere decir 8 camas con dengue en cada hospital que informó. Hospitales del MINSA y de los gobiernos regionales. No incluye EsSalud ni clínicas.
- **Datos:** por día; 1058 valores, del 2024-01-01 al 2026-12-28. El último es 7,24.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 4 y crecimiento en 2 semanas, % ≥ 20 **o** valor ≥ 2 y crecimiento en 2 semanas, % ≥ 50
- **Ámbar:** valor ≥ 3 **o** valor ≥ 1,5 y crecimiento en 2 semanas, % ≥ 20
- **Mejora:** crecimiento en 2 semanas, % ≤ -20
- **Por qué ese corte** (sustento nuestro): Casi nunca pasó de 4 en los últimos tres años. Pide nivel y crecimiento a la vez.
- **Contraste con daños pasados** (contrastado): En este brote las muertes por dengue pasaron de 6 por semana desde la semana del 11 de octubre y llegaron a 93. El ámbar salió el 28 de octubre y el rojo el 9 de noviembre, con 22 muertes por semana. Es un solo brote, así que orienta y no prueba. Avisa después que los casos. Sirve para medir la presión en los hospitales.
- **Límites que ya declara:** Indicador calculado: quita el efecto de que declaren más hospitales. Solo hospitales del MINSA y regionales. Domingos y feriados declaran menos hospitales. Se quitaron los días en que casi nadie declaró y los errores de hospitales que anotaron todas sus camas como dengue (Las Mercedes de Chiclayo, 171 camas fijas a fines de 2025, entre otros).

### Camas ocupadas por dengue · `camas-dengue-ocupadas`

- **Qué dice:** Personas con dengue en cama, según lo que declara cada hospital.
- **Cálculo:** Camas ocupadas por dengue en cualquier servicio. Días mal declarados, quitados a mano o por regla (`lim.py`).
- **Código:** `ext_camas.py`
- **Fuente:** MINSA, panel de camas, https://app.powerbi.com/view?r=eyJrIjoiODhjODhjN2ItMTFlYy00M2VjLWE2ZDAtNjAzODc1MzMwMmE1IiwidCI6Ijc5MDVjMWZjLTkzM2MtNDUyYS04YjgzLWIyZTU2NDU1ZDE2YSIsImMiOjR9
- **Unidad y escala:** camas. Camas ocupadas en el día. Hospitales del MINSA y de los gobiernos regionales. No incluye EsSalud ni clínicas.
- **Datos:** por día; 1058 valores, del 2024-01-01 al 2026-12-28. El último es 2209.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 800 y crecimiento en 2 semanas, % ≥ 20 **o** valor ≥ 200 y crecimiento en 2 semanas, % ≥ 75
- **Ámbar:** valor ≥ 450 **o** valor ≥ 200 y crecimiento en 2 semanas, % ≥ 20
- **Mejora:** crecimiento en 2 semanas, % ≤ -20
- **Por qué ese corte** (sustento nuestro): A lo largo de los meses sube también porque declaran más hospitales. Pero en dos semanas, a fines de diciembre de 2026, subió 46 %, y por hospital que declara, 37 %: esa alza no se explica solo por eso. Sugerimos mirar también las camas por hospital. Los 200, 450 y 800 son juicio nuestro. Hoy ninguna cantidad da rojo por sí sola: si las camas se quedan en su punto más alto sin crecer, el color baja a ámbar. ¿Desde cuántas camas es rojo aunque ya no crezca?
- **Contraste con daños pasados** (contrastado): En este brote las muertes por dengue pasaron de 6 por semana desde la semana del 11 de octubre y llegaron a 93. El ámbar salió el 28 de octubre y el rojo el 24 de noviembre, con 32 muertes por semana. Es un solo brote, así que orienta y no prueba. Avisa después que los casos y que las camas por hospital.
- **Límites que ya declara:** Ahora declaran más hospitales que antes: para comparar, use camas-dengue-por-hospital. Solo hospitales del MINSA y regionales. Domingos y feriados declaran menos hospitales. Se quitaron los días en que casi nadie declaró y los errores de hospitales que anotaron todas sus camas como dengue (Las Mercedes de Chiclayo, 171 camas fijas a fines de 2025, entre otros).
- **Cortes por periodo (propuesta):** Promedio de camas ocupadas por día: sumar los días contaría varias veces a la misma persona. 200, 450 y 800 son juicio nuestro. El crecimiento que se pide en cada periodo es el que en la historia del país pasa más o menos tan pocas veces como el corte de dos semanas.
  - Desde el 1 de noviembre (del 1 nov al 28 dic). Rojo: promedio desde 800 y sube 100 % frente a las mismas fechas del año pasado. Ámbar: promedio desde 450 o promedio desde 200 y sube 100 % frente a las mismas fechas del año pasado. Sale rojo: promedio 1 065; +2 646 % frente al año pasado.
  - Último mes (del 1 dic al 28 dic). Rojo: promedio desde 800 y sube 30 % frente a las 4 semanas anteriores o promedio desde 200 y sube 200 % frente a las 4 semanas anteriores. Ámbar: promedio desde 450 o promedio desde 200 y sube 30 % frente a las 4 semanas anteriores. Sale rojo: promedio 1 522; +131,1 % frente al anterior.
  - Última semana (del 22 dic al 28 dic). Rojo: promedio desde 800 y sube 15 % frente a la semana anterior o promedio desde 200 y sube 45 % frente a la semana anterior. Ámbar: promedio desde 450 o promedio desde 200 y sube 15 % frente a la semana anterior. Sale ámbar: promedio 1 906; +11,7 % frente al anterior.

### Ocupación de las camas de vigilancia por dengue (UVICLIN) · `uviclin-ocupacion`

- **Qué dice:** Camas UVICLIN ocupadas entre habilitadas.
- **Cálculo:** 100 × UVICLIN ocupadas ÷ habilitadas. Días mal declarados, quitados a mano o por regla (`lim.py`).
- **Código:** `ext_camas.py`, medida `camas-uviclin-ocupacion`
- **Fuente:** MINSA, panel de camas, https://app.powerbi.com/view?r=eyJrIjoiODhjODhjN2ItMTFlYy00M2VjLWE2ZDAtNjAzODc1MzMwMmE1IiwidCI6Ijc5MDVjMWZjLTkzM2MtNDUyYS04YjgzLWIyZTU2NDU1ZDE2YSIsImMiOjR9
- **Unidad y escala:** %. De cada 100 camas de vigilancia por dengue, cuántas están ocupadas. Hospitales del MINSA y de los gobiernos regionales. No incluye EsSalud ni clínicas.
- **Datos:** por día; 1080 valores, del 2024-01-01 al 2026-12-28. El último es 75,1.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 80
- **Ámbar:** valor ≥ 60
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): Más bajo que en hospitalización, por precaución. Es juicio nuestro: no tenemos una fuente que diga qué tan rápido se llenan estas camas.
- **Contraste con daños pasados** (sin): No tenemos cuántos pacientes se quedaron sin cama. El corte mira qué tan raro es, no qué daño causó. ¿El MINSA registra los pacientes rechazados o en espera?
- **Límites que ya declara:** Solo hospitales del MINSA y regionales. Domingos y feriados declaran menos hospitales. Se quitaron los días en que casi nadie declaró y los errores de hospitales que anotaron todas sus camas como dengue (Las Mercedes de Chiclayo, 171 camas fijas a fines de 2025, entre otros).
- **Cortes por periodo (propuesta):** Un porcentaje no se suma: es el promedio del periodo, con los mismos cortes de un día. 60 y 80 % son juicio nuestro.
  - Desde el 1 de noviembre (del 1 nov al 28 dic). Rojo: promedio desde 80 %. Ámbar: promedio desde 60 %. Sale ámbar: promedio 60.
  - Último mes (del 1 dic al 28 dic). Rojo: promedio desde 80 %. Ámbar: promedio desde 60 %. Sale ámbar: promedio 64,2.
  - Última semana (del 22 dic al 28 dic). Rojo: promedio desde 80 %. Ámbar: promedio desde 60 %. Sale ámbar: promedio 69,3.

### Camas de vigilancia por dengue habilitadas (UVICLIN) · `uviclin-camas`

- **Qué dice:** Camas UVICLIN que declararon los hospitales.
- **Cálculo:** UVICLIN habilitadas. Días mal declarados, quitados a mano o por regla (`lim.py`).
- **Código:** solo en la página
- **Fuente:** MINSA, panel de camas, https://app.powerbi.com/view?r=eyJrIjoiODhjODhjN2ItMTFlYy00M2VjLWE2ZDAtNjAzODc1MzMwMmE1IiwidCI6Ijc5MDVjMWZjLTkzM2MtNDUyYS04YjgzLWIyZTU2NDU1ZDE2YSIsImMiOjR9
- **Unidad y escala:** camas. Camas habilitadas en el día. Hospitales del MINSA y de los gobiernos regionales. No incluye EsSalud ni clínicas.
- **Datos:** por día; 1080 valores, del 2024-01-01 al 2026-12-28. El último es 1029.
- **Lo malo es que:** sube
- **Rojo:** crecimiento en 2 semanas, % ≥ 75
- **Ámbar:** crecimiento en 2 semanas, % ≥ 25
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): Habilitar camas es respuesta y también señal de que hacen falta. ¿Le ponen corte?
- **Contraste con daños pasados** (sin): No tenemos cuántos pacientes se quedaron sin cama. El corte mira qué tan raro es, no qué daño causó. ¿El MINSA registra los pacientes rechazados o en espera?
- **Límites que ya declara:** Solo hospitales del MINSA y regionales. Domingos y feriados declaran menos hospitales. Se quitaron los días en que casi nadie declaró y los errores de hospitales que anotaron todas sus camas como dengue (Las Mercedes de Chiclayo, 171 camas fijas a fines de 2025, entre otros).


## El Niño (2)

### Índice Costero El Niño (ICEN) · `icen`

- **Qué dice:** Cuánto más caliente que lo normal está el mar frente a la costa norte, en promedio de tres meses.
- **Cálculo:** Valor publicado por el IGP. La fecha es la del mes central.
- **Código:** solo en la página (`mias.py`)
- **Fuente:** IGP, ICEN, http://met.igp.gob.pe/datos/icen.txt
- **Unidad y escala:** °C. Grados por encima o por debajo de lo normal; 0 es normal. Es el promedio de tres meses: octubre junta setiembre, octubre y noviembre. Mar frente a la costa norte.
- **Datos:** por mes; 154 valores, del 2014-01-01 al 2026-10-01. El último es 5,08.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 2,11
- **Ámbar:** valor ≥ 1,31
- **Mejora:** sin regla
- **Por qué ese corte** (sustento oficial): Categorías del ENFEN: más de 1,3 es El Niño moderado; más de 2,1, fuerte; más de 3,5, extraordinario.
- **Contraste con daños pasados** (contrastado): El rojo oficial no coincide con los peores daños por lluvias. Marzo de 2017, el mes con más damnificados desde 2014 (207 mil), tuvo 1,31: ámbar. Marzo de 2023, el segundo, tuvo 1,53: ámbar. En marzo de 2025 hubo 83 mil damnificados, más de un tercio en Loreto, con 0,72: verde. Y de junio a diciembre de 2015 estuvo entre 2,0 y 2,2, sin daños grandes registrados. Son las categorías del ENFEN y no las cambiamos. Entre enero y abril, ¿tratamos el ámbar como grave? Además, este índice llega con más de un mes de atraso.
- **Límites que ya declara:** Cada valor es el promedio de tres meses: el mes anterior, el propio y el siguiente. Por eso llega con más de un mes de atraso.

### Mar frente a la costa norte, esta semana · `nino12-semana`

- **Qué dice:** Diferencia de temperatura del mar con lo normal en la zona Niño 1+2.
- **Cálculo:** Anomalía semanal de Niño 1+2 que publica la NOAA. La fecha guardada es 3 días antes de la que da el archivo, para que empiece en domingo.
- **Código:** solo en la página (`mias.py`)
- **Fuente:** NOAA CPC, https://www.cpc.ncep.noaa.gov/data/indices/wksst9120.for
- **Unidad y escala:** °C. Grados por encima o por debajo de lo normal. 0 es normal. Mar frente al norte del Perú y Ecuador.
- **Datos:** por semana; 573 valores, del 2016-01-03 al 2026-12-20. El último es 5,2.
- **Lo malo es que:** sube
- **Rojo:** valor ≥ 2,1
- **Ámbar:** valor ≥ 1,3
- **Mejora:** sin regla
- **Por qué ese corte** (sustento nuestro): Casi los mismos números del ICEN, que es de tres meses y pide pasar de 1,3 y de 2,1; aquí basta con llegar. Usarlos para una semana es juicio nuestro.
- **Contraste con daños pasados** (contrastado): En 2017 salió ámbar desde la semana del 22 de enero, con dos semanas en verde en febrero, y rojo solo la del 12 de marzo, la de más fallecidos por lluvias. En 2023 salió ámbar el 5 de marzo, al empezar las lluvias fuertes, y rojo en abril. En 2025 casi todo el año fue verde, pero en marzo salió ámbar 3 de 5 semanas, y ese mes hubo 83 mil damnificados, más de un tercio en Loreto. Entre enero y abril, ¿tratamos el ámbar como grave? No sirve para la selva.
- **Límites que ya declara:** Es más rápido que el ICEN y más ruidoso. No tiene categorías oficiales propias.
