# Con qué se decidió cada umbral

<!-- Lo escribe genera.mjs: no se cambia a mano. -->

**Son propuestas: el equipo todavía no las aprueba.** El Tablero muestra los cortes en la ventana de cada número, sin este sustento. Qué se propone se escribe en `propuestas.mjs`; cómo se calcula está en `README.md`.

## Casos de dengue por semana

`dengue-se`

**Nivel.** Juicio nuestro. Casos por 100 000 habitantes en 2 semanas. Son los mismos cortes con que el semáforo mira solo la cantidad. No hallamos un corte publicado para dos semanas. Como referencia, el [boletín de Mato Grosso del Sur, Brasil](https://agenciadenoticias.ms.gov.br/wp-content/uploads/2026/08/Boletim-Epidemiologico-Dengue-SE32-2026.pdf) llama media a una incidencia desde 100 y alta desde 300, pero en todo el año. Contra la historia: en 466 semanas (7 ene 2018 a 6 dic 2026), por 100 000 en 2 semanas, 3 de cada 4 no pasaron de 8,95 y 19 de cada 20, de 59,8. Con esta propuesta, el nivel habría sido medio o alto en 6 de cada 100, y alto, nunca.

**Cambio.** Se comparó cada semana con la anterior (459 veces), 3 de cada 4 no pasaron de 12,8 % y 19 de cada 20, de 33,7 %: quedan 15 y 30 %; cada 4 semanas con las 4 anteriores (460 veces), 3 de cada 4 no pasaron de 39,2 % y 19 de cada 20, de 99,9 %: quedan 40 y 100 %; cada fecha con la misma del año anterior (412 veces), 3 de cada 4 no pasaron de 279 % y 19 de cada 20, de 1030 %: quedan 50 y 100 %. Con un límite nuestro: subir la mitad (50 %) siempre es medio y duplicarse (100 %) siempre es alto, aunque haya pasado seguido.

## Casos de dengue en el año

`dengue-casos`

**Nivel.** Calculado con su propia historia. Es un total del año y nunca baja: solo se puede juzgar frente a otros años en la misma fecha. Para saber si empeora ahora, use «Casos de dengue por semana». En 8 años (2018 a 2025), 3 de cada 4 no pasaron de 110 231 y 19 de cada 20, de 264 288; redondeado, 110 000 y 260 000. Lo más alto fue 269 522 (2024). Es poca historia para darlo por firme.

**Cambio.** No tiene historia propia que comparar: usa los de «Casos de dengue por semana», que cuenta lo mismo o se mueve con él: día, 15 y 30 %; semana, 15 y 30 %; mes, 40 y 100 %; año, 50 y 100 %.

## Hospitalizados por dengue, por semana

`dengue-hospital-se`

**Nivel.** Juicio nuestro. Hospitalizados por 100 000 habitantes en 2 semanas. Son los mismos cortes con que el semáforo mira solo la cantidad. No hallamos un corte publicado. Contra la historia: en 48 semanas (11 ene 2026 a 6 dic 2026), por 100 000 en 2 semanas, 3 de cada 4 no pasaron de 1,82 y 19 de cada 20, de 6,81. Con esta propuesta, el nivel habría sido medio o alto en 19 de cada 100, y alto, en 2. Es poca historia para darlo por firme.

**Cambio.** Se comparó cada semana con la anterior (48 veces), 3 de cada 4 no pasaron de 17,1 % y 19 de cada 20, de 30,8 %: quedan 15 y 30 %; cada 4 semanas con las 4 anteriores (42 veces), 3 de cada 4 no pasaron de 60 % y 19 de cada 20, de 78 %: quedan 50 y 75 %. Con un límite nuestro: subir la mitad (50 %) siempre es medio y duplicarse (100 %) siempre es alto, aunque haya pasado seguido. Para un año no hay 20 comparaciones y se usa el plazo más cercano. Es poca historia: puede moverse al juntar más. Si antes había menos de 20 personas, se compara contra 20, para que una cifra chica no dé un porcentaje grande.

## Muertes por dengue en el año, con las que se investigan

`dengue-muertes`

**Nivel.** Cuenta nuestra a partir de otro dato. Es un total del año. Son 0,1 % y 0,2 % de los 211 492 casos de 2026, los cortes de «Muertes por cada 100 casos de dengue»: 211 y 423, redondeados. Para saber si empeora ahora, mire las muertes por semana. Contra la historia no se puede probar todavía: hay 1 día de historia.

**Cambio.** No tiene historia propia que comparar: usa los de «Muertes por dengue, por semana», que cuenta lo mismo o se mueve con él: día, 50 y 100 %; semana, 50 y 100 %; mes, 50 y 100 %; año, 50 y 100 %.

## Muertes confirmadas por dengue en el año

`dengue-muertes-confirmadas`

**Nivel.** Cuenta nuestra a partir de otro dato. Es un total del año. Son 0,1 % y 0,2 % de los 211 492 casos de 2026, los cortes de «Muertes por cada 100 casos de dengue»: 211 y 423, redondeados. Cambia si cambia el total de casos. Contra la historia no se puede probar todavía: hay 1 día de historia.

**Cambio.** No tiene historia propia que comparar: usa los de «Muertes por dengue, por semana», que cuenta lo mismo o se mueve con él: día, 50 y 100 %; semana, 50 y 100 %; mes, 50 y 100 %; año, 50 y 100 %.

## Casos de dengue por cada 100 mil personas en el año

`dengue-incidencia`

**Nivel.** Apoyado en una fuente publicada. Es un total del año por 100 000 habitantes, y el [boletín de Mato Grosso del Sur, Brasil](https://agenciadenoticias.ms.gov.br/wp-content/uploads/2026/08/Boletim-Epidemiologico-Dengue-SE32-2026.pdf) lo juzga igual: media desde 100 y alta desde 300. Contra la historia no se puede probar todavía: hay 1 día de historia.

**Cambio.** No tiene historia propia que comparar: usa los de «Casos de dengue por semana», que cuenta lo mismo o se mueve con él: día, 15 y 30 %; semana, 15 y 30 %; mes, 40 y 100 %; año, 50 y 100 %.

## Casos de leptospirosis por semana

`leptospirosis-se`

**Nivel.** Juicio nuestro. Casos por 100 000 habitantes en 2 semanas. Un [estudio mundial de leptospirosis](https://pmc.ncbi.nlm.nih.gov/articles/PMC4574773) estima para la región andina 21,9 al año, cerca de 0,8 cada dos semanas. Medio es pasar de eso; alto, unas 6 veces: el múltiplo es juicio nuestro. Contra la historia: en 48 semanas (11 ene 2026 a 6 dic 2026), por 100 000 en 2 semanas, 3 de cada 4 no pasaron de 3,06 y 19 de cada 20, de 7,47. Con esta propuesta, el nivel habría sido medio o alto en 88 de cada 100, y alto, en 13. Es poca historia para darlo por firme.

**Cambio.** Se comparó cada semana con la anterior (48 veces), 3 de cada 4 no pasaron de 21,4 % y 19 de cada 20, de 30,9 %: quedan 20 y 30 %; cada 4 semanas con las 4 anteriores (42 veces), 3 de cada 4 no pasaron de 47,7 % y 19 de cada 20, de 90 %: quedan 50 y 100 %. Para un año no hay 20 comparaciones y se usa el plazo más cercano. Es poca historia: puede moverse al juntar más. Si antes había menos de 30 casos, se compara contra 30, para que una cifra chica no dé un porcentaje grande.

## Casos de leptospirosis en el año

`leptospirosis-casos`

**Nivel.** Cuenta nuestra a partir de otro dato. Es un total del año, y no hay años anteriores con que compararlo. Son los cortes por semana de «Casos de leptospirosis por semana» sostenidos todo el año: 1 y 5 por 100 000 cada 2 semanas × 26 × 346,4 = 9006 y 45 032. Contra la historia no se puede probar todavía: hay 1 día de historia.

**Cambio.** No tiene historia propia que comparar: usa los de «Casos de leptospirosis por semana», que cuenta lo mismo o se mueve con él: día, 20 y 30 %; semana, 20 y 30 %; mes, 50 y 100 %; año, 50 y 100 %.

## Muertes por leptospirosis en el año

`leptospirosis-muertes`

**Nivel.** Cuenta nuestra a partir de otro dato. Es un total del año. Son 0,5 % y 1 % de los 25 264 casos de 2026, los cortes de su letalidad: 126 y 253, redondeados. Contra la historia no se puede probar todavía: hay 1 día de historia.

**Cambio.** Su historia todavía no alcanza para comparar cambios. Mientras tanto se usa lo que una cuenta de 107 cambia por pura casualidad de una lectura a otra (Poisson): 1,28 × √(2 ÷ 107) = 17,5 % y 1,96 × √(2 ÷ 107) = 26,8 %. Redondeado, 20 y 25 %. Vale para cualquier plazo hasta que haya 20 lecturas. Si antes había menos de 5 personas, se compara contra 5, para que una cifra chica no dé un porcentaje grande.

## Hospitalizados por leptospirosis, por semana

`leptospirosis-hospital-se`

**Nivel.** Juicio nuestro. Hospitalizados por 100 000 habitantes en 2 semanas. Son los mismos cortes con que el semáforo mira solo la cantidad. Salen de lo visto en 2026. Contra la historia: en 48 semanas (11 ene 2026 a 6 dic 2026), por 100 000 en 2 semanas, 3 de cada 4 no pasaron de 0,29 y 19 de cada 20, de 0,71. Con esta propuesta, el nivel habría sido medio o alto en 25 de cada 100, y alto, nunca. Es poca historia para darlo por firme.

**Cambio.** Se comparó cada semana con la anterior (42 veces), 3 de cada 4 no pasaron de 23 % y 19 de cada 20, de 45,3 %: quedan 25 y 50 %; cada 4 semanas con las 4 anteriores (42 veces), 3 de cada 4 no pasaron de 37,2 % y 19 de cada 20, de 103 %: quedan 40 y 100 %. Con un límite nuestro: subir la mitad (50 %) siempre es medio y duplicarse (100 %) siempre es alto, aunque haya pasado seguido. Para un año no hay 20 comparaciones y se usa el plazo más cercano. Es poca historia: puede moverse al juntar más. Si antes había menos de 20 personas, se compara contra 20, para que una cifra chica no dé un porcentaje grande.

## Episodios de diarrea por semana

`diarreas-se`

**Nivel.** Juicio nuestro. Las diarreas suben y bajan con la estación: por eso se comparan con las mismas semanas del año pasado y no con un número fijo. No hallamos un corte publicado; 15 % y 30 % son los que ya usa el semáforo. Contra la historia: en 250 semanas (3 ene 2021 a 29 nov 2026), en % frente al año anterior, 3 de cada 4 no pasaron de 36,8 y 19 de cada 20, de 74,1. Con esta propuesta, el nivel habría sido medio o alto en 43 de cada 100, y alto, en 32.

**Cambio.** Se comparó cada semana con la anterior (306 veces), 3 de cada 4 no pasaron de 3,81 % y 19 de cada 20, de 12,6 %: quedan 5 y 15 %; cada 4 semanas con las 4 anteriores (294 veces), 3 de cada 4 no pasaron de 6,3 % y 19 de cada 20, de 14,7 %: quedan 7 y 15 %; cada fecha con la misma del año anterior (250 veces), 3 de cada 4 no pasaron de 36,8 % y 19 de cada 20, de 74,1 %: quedan 40 y 75 %. Con un límite nuestro: por debajo de 5 % no se marca medio, ni alto por debajo de 10 %, aunque sea raro, porque no cambia una decisión.

## Cambio de las diarreas en una semana

`diarreas-se-cambio`

**Nivel.** Calculado con su propia historia. Ya es un cambio: esta semana frente a la anterior. Su nivel es el mismo corte del cambio de una semana de las diarreas.

**Cambio.** Son los mismos cortes de su nivel, en puntos: pasar de no crecer a crecer 5 % es medio y a crecer 15 %, alto.

## Episodios de diarrea en el año

`diarreas-casos`

**Nivel.** Calculado con su propia historia. Es un total del año y nunca baja: solo se puede juzgar frente a otros años en la misma fecha. Para saber si empeora ahora, use «Episodios de diarrea por semana». En 5 años (2021 a 2025), 3 de cada 4 no pasaron de 1 313 122 y 19 de cada 20, de 1 354 129; redondeado, 1 310 000 y 1 350 000. Lo más alto fue 1 364 381 (2024). Es poca historia para darlo por firme.

**Cambio.** No tiene historia propia que comparar: usa los de «Episodios de diarrea por semana», que cuenta lo mismo o se mueve con él: día, 5 y 15 %; semana, 5 y 15 %; mes, 7 y 15 %; año, 40 y 75 %.

## Hospitalizados por diarrea en el año

`diarreas-hospital`

**Nivel.** Cuenta nuestra a partir de otro dato. Es un total del año. La fuente dice que son 13 578, un 10,6 % más que en la misma fecha de 2025: entonces eran 12 277. Medio es 15 % más que eso (14 118) y alto, 30 % más (15 960), redondeados. Contra la historia no se puede probar todavía: hay 1 semana de historia.

**Cambio.** No tiene historia propia que comparar: usa los de «Episodios de diarrea por semana», que cuenta lo mismo o se mueve con él: día, 5 y 15 %; semana, 5 y 15 %; mes, 7 y 15 %; año, 40 y 75 %.

## Muertes por diarrea en el año

`diarreas-muertes`

**Nivel.** Juicio nuestro. Es un total del año, y solo tenemos el de 2026 (32). Medio y alto son lo que ya no se explica por azar si lo normal fuera eso: 32 + 1,28 × √32 = 39 y 32 + 2,5 × √32 = 46, redondeados hacia arriba. Falta el total de otros años. Contra la historia no se puede probar todavía: hay 1 semana de historia.

**Cambio.** Su historia todavía no alcanza para comparar cambios. Mientras tanto se usa lo que una cuenta de 32 cambia por pura casualidad de una lectura a otra (Poisson): 1,28 × √(2 ÷ 32) = 32 % y 1,96 × √(2 ÷ 32) = 49 %. Redondeado, 30 y 50 %. Vale para cualquier plazo hasta que haya 20 lecturas. Si antes había menos de 5 personas, se compara contra 5, para que una cifra chica no dé un porcentaje grande.

## Neumonías por semana, toda la población

`neumonias-se`

**Nivel.** Juicio nuestro. Las neumonías suben y bajan con la estación: por eso se comparan con las mismas semanas del año pasado y no con un número fijo. No hallamos un corte publicado; 15 % y 30 % son los que ya usa el semáforo. Contra la historia: en 250 semanas (3 ene 2021 a 29 nov 2026), en % frente al año anterior, 3 de cada 4 no pasaron de 29,6 y 19 de cada 20, de 54,5. Con esta propuesta, el nivel habría sido medio o alto en 48 de cada 100, y alto, en 24.

**Cambio.** Se comparó cada semana con la anterior (306 veces), 3 de cada 4 no pasaron de 5,28 % y 19 de cada 20, de 16,5 %: quedan 5 y 15 %; cada 4 semanas con las 4 anteriores (294 veces), 3 de cada 4 no pasaron de 9,25 % y 19 de cada 20, de 29,2 %: quedan 10 y 30 %; cada fecha con la misma del año anterior (250 veces), 3 de cada 4 no pasaron de 29,6 % y 19 de cada 20, de 54,5 %: quedan 30 y 50 %. Si antes había menos de 100 episodios, se compara contra 100, para que una cifra chica no dé un porcentaje grande.

## Episodios de neumonía en el año

`neumonias-casos`

**Nivel.** Calculado con su propia historia. Es un total del año y nunca baja: solo se puede juzgar frente a otros años en la misma fecha. Para saber si empeora ahora, use «Neumonías por semana, toda la población». En 5 años (2021 a 2025), 3 de cada 4 no pasaron de 105 313 y 19 de cada 20, de 122 733; redondeado, 110 000 y 120 000. Lo más alto fue 127 088 (2025). Es poca historia para darlo por firme.

**Cambio.** No tiene historia propia que comparar: usa los de «Neumonías por semana, toda la población», que cuenta lo mismo o se mueve con él: día, 5 y 15 %; semana, 5 y 15 %; mes, 10 y 30 %; año, 30 y 50 %.

## Hospitalizados por neumonía en el año

`neumonias-hospital`

**Nivel.** Cuenta nuestra a partir de otro dato. Es un total del año. La fuente dice que son 33 806, un 9,6 % menos que en la misma fecha de 2025: entonces eran 37 396. Medio es 15 % más que eso (43 006) y alto, 30 % más (48 615), redondeados. Contra la historia no se puede probar todavía: hay 1 semana de historia.

**Cambio.** No tiene historia propia que comparar: usa los de «Neumonías por semana, toda la población», que cuenta lo mismo o se mueve con él: día, 5 y 15 %; semana, 5 y 15 %; mes, 10 y 30 %; año, 30 y 50 %.

## Muertes por neumonía en el año

`neumonias-muertes`

**Nivel.** Cuenta nuestra a partir de otro dato. Es un total del año, y solo tenemos el de 2026 (3218). Medio y alto son 15 % y 30 % más, los mismos pasos de los episodios: 3701 y 4183, redondeados. Falta el total de otros años. Contra la historia no se puede probar todavía: hay 1 semana de historia.

**Cambio.** No tiene historia propia que comparar: usa los de «Neumonías por semana, toda la población», que cuenta lo mismo o se mueve con él: día, 5 y 15 %; semana, 5 y 15 %; mes, 10 y 30 %; año, 30 y 50 %.

## Muertes por neumonía en personas de 60 años o más en el año

`neumonias-60-muertes`

**Nivel.** Cuenta nuestra a partir de otro dato. Es un total del año, y solo tenemos el de 2026 (2617). Medio y alto son 15 % y 30 % más, los mismos pasos de los episodios: 3010 y 3402, redondeados. Falta el total de otros años. Contra la historia no se puede probar todavía: hay 1 semana de historia.

**Cambio.** No tiene historia propia que comparar: usa los de «Neumonías en personas de 60 años o más», que cuenta lo mismo o se mueve con él: día, 7 y 20 %; semana, 7 y 20 %; mes, 7 y 25 %; año, 40 y 60 %.

## Infecciones respiratorias en menores de 5 años

`respiratorias-se`

**Nivel.** Juicio nuestro. Las infecciones respiratorias suben y bajan con la estación: por eso se comparan con las mismas semanas del año pasado y no con un número fijo. No hallamos un corte publicado; 15 % y 30 % son los que ya usa el semáforo. Contra la historia: en 250 semanas (3 ene 2021 a 29 nov 2026), en % frente al año anterior, 3 de cada 4 no pasaron de 23,7 y 19 de cada 20, de 149. Con esta propuesta, el nivel habría sido medio o alto en 28 de cada 100, y alto, en 24.

**Cambio.** Se comparó cada semana con la anterior (306 veces), 3 de cada 4 no pasaron de 6,2 % y 19 de cada 20, de 18,4 %: quedan 7 y 20 %; cada 4 semanas con las 4 anteriores (294 veces), 3 de cada 4 no pasaron de 11,6 % y 19 de cada 20, de 36,5 %: quedan 10 y 40 %; cada fecha con la misma del año anterior (250 veces), 3 de cada 4 no pasaron de 23,7 % y 19 de cada 20, de 149 %: quedan 25 y 100 %. Con un límite nuestro: subir la mitad (50 %) siempre es medio y duplicarse (100 %) siempre es alto, aunque haya pasado seguido.

## Infecciones respiratorias en menores de 5 años en el año

`respiratorias-casos`

**Nivel.** Calculado con su propia historia. Es un total del año y nunca baja: solo se puede juzgar frente a otros años en la misma fecha. Para saber si empeora ahora, use «Infecciones respiratorias en menores de 5 años». En 5 años (2021 a 2025), 3 de cada 4 no pasaron de 1 932 324 y 19 de cada 20, de 2 066 605; redondeado, 1 930 000 y 2 070 000. Lo más alto fue 2 100 175 (2023). Es poca historia para darlo por firme.

**Cambio.** No tiene historia propia que comparar: usa los de «Infecciones respiratorias en menores de 5 años», que cuenta lo mismo o se mueve con él: día, 7 y 20 %; semana, 7 y 20 %; mes, 10 y 40 %; año, 25 y 100 %.

## Infecciones respiratorias por cada 10 mil menores de 5 años en el año

`respiratorias-razon`

**Nivel.** Cuenta nuestra a partir de otro dato. Es un total del año por 10 000 menores de 5. Son los cortes de los episodios en lo que va del año pasados a tasa: 1 740 291 episodios son 7790 por 10 000, así que 1 930 000 son 8640 y 2 070 000 son 9266, redondeados. Contra la historia no se puede probar todavía: hay 1 semana de historia.

**Cambio.** No tiene historia propia que comparar: usa los de «Infecciones respiratorias en menores de 5 años», que cuenta lo mismo o se mueve con él: día, 7 y 20 %; semana, 7 y 20 %; mes, 10 y 40 %; año, 25 y 100 %.

## Ocupación de camas de hospital

`camas-ocupacion`

**Nivel.** Apoyado en una fuente publicada. La [guía NG94 de NICE](https://www.nice.org.uk/guidance/ng94/documents/draft-guideline-39), del Reino Unido, pide planificar para no pasar de 90 %; 85 % es el límite que se usaba antes. Contra la historia: en 671 días (1 feb 2025 a 29 dic 2026), 3 de cada 4 no pasaron de 73,5 y 19 de cada 20, de 74,9. Con esta propuesta, el nivel siempre habría sido bajo.

**Cambio.** Se comparó cada día con el anterior (655 veces), 3 de cada 4 no pasaron de 0,9 y 19 de cada 20, de 1,9: quedan 1 y 2 puntos; cada semana con la anterior (646 veces), 3 de cada 4 no pasaron de 0,52 y 19 de cada 20, de 1,75: quedan 0,5 y 2 puntos; cada 4 semanas con las 4 anteriores (634 veces), 3 de cada 4 no pasaron de 0,58 y 19 de cada 20, de 1,52: quedan 0,5 y 1,5 puntos; cada fecha con la misma del año anterior (307 veces), 3 de cada 4 no pasaron de 2,29 y 19 de cada 20, de 3,51: quedan 2 y 4 puntos. En puntos y no en porcentaje, porque el dato ya es un porcentaje o una temperatura.

## Camas de hospital disponibles

`camas-disponibles`

**Nivel.** Juicio nuestro. Lo malo es que baje. Compara con las mismas semanas del año pasado: de un día a otro engaña, porque en domingos y feriados informan menos hospitales. Contra la historia: en 307 días (1 feb 2025 a 29 dic 2026), en % frente al año anterior, 3 de cada 4 no bajaron de −5,66 y 19 de cada 20, de −11,6. Con esta propuesta, el nivel habría sido medio o alto en 26 de cada 100, y alto, en menos de 1.

**Cambio.** Se comparó cada día con el anterior (655 veces), 3 de cada 4 no pasaron de 7,21 % y 19 de cada 20, de 14,6 %: quedan 7 y 15 %; cada semana con la anterior (646 veces), 3 de cada 4 no pasaron de 1,96 % y 19 de cada 20, de 6,28 %: quedan 5 y 10 %; cada 4 semanas con las 4 anteriores (634 veces), 3 de cada 4 no pasaron de 2,11 % y 19 de cada 20, de 6,31 %: quedan 5 y 10 %; cada fecha con la misma del año anterior (307 veces), 3 de cada 4 no pasaron de 5,66 % y 19 de cada 20, de 11,6 %: quedan 5 y 10 %. Con un límite nuestro: por debajo de 5 % no se marca medio, ni alto por debajo de 10 %, aunque sea raro, porque no cambia una decisión. Lo que cuenta es cuánto baja.

## Ocupación de cuidados intensivos (UCI)

`camas-uci-ocupacion`

**Nivel.** Apoyado en una fuente publicada. Se usan los de hospitalización, de la [guía NG94 de NICE](https://www.nice.org.uk/guidance/ng94/documents/draft-guideline-39); llevarlos a cuidados intensivos es juicio nuestro. Una [revisión sobre la ocupación de cuidados intensivos](https://figshare.utas.edu.au/articles/journal_contribution/Optimal_occupancy_in_the_ICU_a_literature_review/22986377) pone lo ideal en 70 a 75 %: con ese criterio, todo el último año estaría por encima. Contra la historia: en 683 días (1 feb 2025 a 29 dic 2026), 3 de cada 4 no pasaron de 84,7 y 19 de cada 20, de 86,1. Con esta propuesta, el nivel habría sido medio o alto en 21 de cada 100, y alto, nunca.

**Cambio.** Se comparó cada día con el anterior (673 veces), 3 de cada 4 no pasaron de 0,9 y 19 de cada 20, de 2,04: quedan 1 y 2 puntos; cada semana con la anterior (662 veces), 3 de cada 4 no pasaron de 0,67 y 19 de cada 20, de 1,67: quedan 0,75 y 1,5 puntos; cada 4 semanas con las 4 anteriores (642 veces), 3 de cada 4 no pasaron de 0,72 y 19 de cada 20, de 2,02: quedan 0,75 y 2 puntos; cada fecha con la misma del año anterior (316 veces), 3 de cada 4 no pasaron de 3,7 y 19 de cada 20, de 5,29: quedan 4 y 5 puntos. En puntos y no en porcentaje, porque el dato ya es un porcentaje o una temperatura.

## Camas UCI disponibles

`camas-uci-disponibles`

**Nivel.** Juicio nuestro. Lo malo es que baje. Compara con las mismas semanas del año pasado. Contra la historia: en 316 días (1 feb 2025 a 29 dic 2026), en % frente al año anterior, 3 de cada 4 no bajaron de −15,5 y 19 de cada 20, de −22,8. Con esta propuesta, el nivel habría sido medio o alto en 47 de cada 100, y alto, en 11.

**Cambio.** Se comparó cada día con el anterior (673 veces), 3 de cada 4 no pasaron de 8,13 % y 19 de cada 20, de 18,5 %: quedan 7 y 20 %; cada semana con la anterior (662 veces), 3 de cada 4 no pasaron de 3,77 % y 19 de cada 20, de 10,3 %: quedan 5 y 10 %; cada 4 semanas con las 4 anteriores (642 veces), 3 de cada 4 no pasaron de 4,9 % y 19 de cada 20, de 9,94 %: quedan 5 y 10 %; cada fecha con la misma del año anterior (316 veces), 3 de cada 4 no pasaron de 15,5 % y 19 de cada 20, de 22,8 %: quedan 15 y 25 %. Con un límite nuestro: por debajo de 5 % no se marca medio, ni alto por debajo de 10 %, aunque sea raro, porque no cambia una decisión. Lo que cuenta es cuánto baja.

## Ocupación de las camas de vigilancia por dengue (UVICLIN)

`camas-uviclin-ocupacion`

**Nivel.** Juicio nuestro. Más bajo que en hospitalización, por precaución: no tenemos una fuente que diga qué tan rápido se llenan estas camas. Contra la historia: en 1081 días (1 ene 2024 a 29 dic 2026), 3 de cada 4 no pasaron de 30,9 y 19 de cada 20, de 53,8. Con esta propuesta, el nivel habría sido medio o alto en 2 de cada 100, y alto, nunca.

**Cambio.** Se comparó cada día con el anterior (1074 veces), 3 de cada 4 no pasaron de 2,4 y 19 de cada 20, de 7: quedan 2 y 7 puntos; cada semana con la anterior (1055 veces), 3 de cada 4 no pasaron de 2,16 y 19 de cada 20, de 6,35: quedan 2 y 7 puntos; cada 4 semanas con las 4 anteriores (1039 veces), 3 de cada 4 no pasaron de 5,24 y 19 de cada 20, de 9,8: quedan 5 y 10 puntos; cada fecha con la misma del año anterior (704 veces), 3 de cada 4 no pasaron de 24,7 y 19 de cada 20, de 48,9: quedan 25 y 50 puntos. En puntos y no en porcentaje, porque el dato ya es un porcentaje o una temperatura.

## Camas libres solo para dengue

`camas-uviclin-libres`

**Nivel.** Calculado con su propia historia. Lo malo es que baje. También baja cuando se cierran unidades: mírelo junto con la ocupación. En 380 días (7 set 2025 a 28 dic 2026), 3 de cada 4 no bajaron de 74 y 19 de cada 20, de 60; redondeado, 74 y 60. Lo más bajo fue 46 (2 nov 2025).

**Cambio.** Se comparó cada día con el anterior (377 veces), 3 de cada 4 no pasaron de 9,47 % y 19 de cada 20, de 31 %: quedan 10 y 30 %; cada semana con la anterior (359 veces), 3 de cada 4 no pasaron de 3,06 % y 19 de cada 20, de 10,5 %: quedan 5 y 10 %; cada 4 semanas con las 4 anteriores (287 veces), 3 de cada 4 no pasaron de 3,88 % y 19 de cada 20, de 9,1 %: quedan 5 y 10 %; cada fecha con la misma del año anterior (108 veces), 3 de cada 4 no pasaron de 5,82 % y 19 de cada 20, de 27,5 %: quedan 5 y 30 %. Con un límite nuestro: por debajo de 5 % no se marca medio, ni alto por debajo de 10 %, aunque sea raro, porque no cambia una decisión. Lo que cuenta es cuánto baja. Si antes había menos de 5 camas, se compara contra 5, para que una cifra chica no dé un porcentaje grande.

## Camas ocupadas por dengue

`camas-dengue-ocupadas`

**Nivel.** Juicio nuestro. Sube también porque informan más hospitales: mire a la vez las camas por hospital. El semáforo pide además que crezca para llegar a rojo. Contra la historia: en 1059 días (1 ene 2024 a 29 dic 2026), 3 de cada 4 no pasaron de 189 y 19 de cada 20, de 588. Con esta propuesta, el nivel habría sido medio o alto en 9 de cada 100, y alto, en 3.

**Cambio.** Se comparó cada día con el anterior (1037 veces), 3 de cada 4 no pasaron de 12,5 % y 19 de cada 20, de 66,9 %: quedan 15 y 60 %; cada semana con la anterior (1030 veces), 3 de cada 4 no pasaron de 14,2 % y 19 de cada 20, de 41,6 %: quedan 15 y 40 %; cada 4 semanas con las 4 anteriores (1039 veces), 3 de cada 4 no pasaron de 30,9 % y 19 de cada 20, de 173 %: quedan 30 y 100 %; cada fecha con la misma del año anterior (675 veces), 3 de cada 4 no pasaron de 136 % y 19 de cada 20, de 1680 %: quedan 50 y 100 %. Con un límite nuestro: subir la mitad (50 %) siempre es medio y duplicarse (100 %) siempre es alto, aunque haya pasado seguido.

## Camas de UCI con pacientes de dengue

`camas-dengue-uci`

**Nivel.** Cuenta nuestra a partir de otro dato. Son 5 % y 10 % de las camas de cuidados intensivos que informan: 171 libres con 85,3 % de ocupación son 171 ÷ 0,147 = 1163 camas; salen 58 y 116, redondeados. Los porcentajes son juicio nuestro. Contra la historia no se puede probar todavía: hay 1 día de historia.

**Cambio.** No tiene historia propia que comparar: usa los de «Camas ocupadas por dengue», que cuenta lo mismo o se mueve con él: día, 15 y 60 %; semana, 15 y 40 %; mes, 30 y 100 %; año, 50 y 100 %.

## El aviso de lluvia de cada provincia

`lluvia-provincias`

**Nivel.** Corte oficial. El aviso de lluvia de cada provincia ya trae un nivel oficial del SENAMHI: amarillo es bajo; naranja, medio, y rojo, alto. Contra la historia no se puede probar todavía: no hay historia guardada.

**Cambio.** Se mide en niveles y no en porcentaje: subir uno, de amarillo a naranja, es medio; subir dos, alto. Es juicio nuestro.

## El aviso de lluvia de cada departamento

`lluvia-departamentos`

**Nivel.** Corte oficial. El aviso de lluvia de cada departamento ya trae un nivel oficial del SENAMHI: amarillo es bajo; naranja, medio, y rojo, alto. Contra la historia no se puede probar todavía: no hay historia guardada.

**Cambio.** Se mide en niveles y no en porcentaje: subir uno, de amarillo a naranja, es medio; subir dos, alto. Es juicio nuestro.

## Avisos de lluvia vigentes

`avisos-lluvia`

**Nivel.** Juicio nuestro. Con unos 5 avisos nuevos por semana que duran 2 o 3 días, lo usual son 2 a la vez; por azar se llega a 3 o más 1 de cada 3 días y a 5 o más, 1 de cada 19. El nivel de cada aviso, que es oficial, importa más que cuántos hay. Contra la historia no se puede probar todavía: hay 1 día de historia.

**Cambio.** Su historia todavía no alcanza para comparar cambios. Mientras tanto se usa lo que una cuenta de 3 cambia por pura casualidad de una lectura a otra (Poisson): 1,28 × √(2 ÷ 3) = 105 % y 1,96 × √(2 ÷ 3) = 160 %. Con el tope nuestro (subir la mitad ya es medio y duplicarse, alto), quedan 50 y 100 %. Vale para cualquier plazo hasta que haya 20 lecturas. Si antes había menos de 5 avisos, se compara contra 5, para que una cifra chica no dé un porcentaje grande.

## Estaciones sobre su umbral de lluvia

`umbral-lluvia`

**Nivel.** Juicio nuestro. Había 194 estaciones con dato: 10 es 1 de cada 20 y 20, 1 de cada 10. Hay una sola lectura. Contra la historia no se puede probar todavía: hay 1 día de historia.

**Cambio.** Su historia todavía no alcanza para comparar cambios. Mientras tanto se usa lo que una cuenta de 7 cambia por pura casualidad de una lectura a otra (Poisson): 1,28 × √(2 ÷ 7) = 68,4 % y 1,96 × √(2 ÷ 7) = 105 %. Con el tope nuestro (subir la mitad ya es medio y duplicarse, alto), quedan 50 y 100 %. Vale para cualquier plazo hasta que haya 20 lecturas. Si antes había menos de 5 estaciones, se compara contra 5, para que una cifra chica no dé un porcentaje grande.

## El umbral de cada estación de río

`rio-estaciones`

**Nivel.** Corte oficial. El umbral de cada estación de río ya trae un nivel oficial del SENAMHI: amarillo es bajo; naranja, medio, y rojo, alto. Contra la historia no se puede probar todavía: no hay historia guardada.

**Cambio.** Se mide en niveles y no en porcentaje: subir uno, de amarillo a naranja, es medio; subir dos, alto. Es juicio nuestro.

## Ríos sobre su umbral

`rio-umbral`

**Nivel.** Juicio nuestro. El umbral de cada estación es oficial, del SENAMHI. Cuántas estaciones hacen un nivel nacional es juicio nuestro, sin historia que lo respalde. Cuenta igual una en amarillo que una en rojo. Contra la historia no se puede probar todavía: no hay historia guardada.

**Cambio.** Su historia todavía no alcanza para comparar cambios. Mientras tanto se usa lo que una cuenta de 14 cambia por pura casualidad de una lectura a otra (Poisson): 1,28 × √(2 ÷ 14) = 48,4 % y 1,96 × √(2 ÷ 14) = 74,1 %. Redondeado, 50 y 75 %. Vale para cualquier plazo hasta que haya 20 lecturas. Si antes había menos de 5 estaciones, se compara contra 5, para que una cifra chica no dé un porcentaje grande.

## Río Chira en Sullana

`caudal-sullana`

**Nivel.** Juicio nuestro. Corte provisional del equipo, del 31 de diciembre de 2026: no hay un umbral oficial para este punto. Se comparó con los reportes de desborde desde 2016: en 11 crecidas de 1300 a 1799 no hubo ninguno; de 1800 a 2499 hubo en 1 de 3 (12 de marzo de 2026: [1850 en Sullana, según el operador](https://servicios.regionpiura.gob.pe/datosh/pdf/2026-03-12), y [los cultivos arrasados, según El Tiempo](https://eltiempo.pe/local/sullana-crecida-del-rio-arraso-con-cultivos-de-arroz-y-platano/)) y desde 2500, en 4 de 6. Son pocos casos. Vale para lo más alto en 24 horas, que es lo que se comparó. Aguas abajo, en el puente Simón Rodríguez, la prensa cita 1300 como rojo del SENAMHI. Contra la historia: en 60 días (1 nov 2026 a 30 dic 2026), 3 de cada 4 no pasaron de 1478 y 19 de cada 20, de 2575. Con esta propuesta, el nivel habría sido medio o alto en 15 de cada 100, y alto, en 10.

**Cambio.** Se comparó cada día con el anterior (59 veces), 3 de cada 4 no pasaron de 22,3 % y 19 de cada 20, de 91,4 %: quedan 20 y 100 %; cada semana con la anterior (47 veces), 3 de cada 4 no pasaron de 167 % y 19 de cada 20, de 414 %: quedan 50 y 100 %. Con un límite nuestro: subir la mitad (50 %) siempre es medio y duplicarse (100 %) siempre es alto, aunque haya pasado seguido. Para un mes y un año no hay 20 comparaciones y se usa el plazo más cercano. Es poca historia: puede moverse al juntar más. Si antes había menos de 900 m³/s, se compara contra 900, para que una cifra chica no dé un porcentaje grande.

## Hectáreas inundadas en Piura

`inundado-ha`

**Nivel.** Juicio nuestro. Hay una sola pasada del satélite, 17 702 hectáreas, y no hallamos una publicación que diga desde cuánto es grave. 10 000 hectáreas son 100 km². Es el umbral con menos sustento de la inundación: pide el criterio de quien conoce Piura. Contra la historia no se puede probar todavía: hay 1 día de historia.

**Cambio.** No hay otra pasada con que comparar. 25 % y 50 % son juicio nuestro: el radar no ve toda el agua, y un cambio menor puede ser de la imagen y no del agua.

## El aviso de activación de quebradas

`quebradas-aviso`

**Nivel.** Corte oficial. El aviso de activación de quebradas ya trae un nivel oficial del SENAMHI: amarillo es bajo; naranja, medio, y rojo, alto. Contra la historia no se puede probar todavía: no hay historia guardada.

**Cambio.** Se mide en niveles y no en porcentaje: subir uno, de amarillo a naranja, es medio; subir dos, alto. Es juicio nuestro.

## Distritos con aviso de quebradas

`quebradas-distritos`

**Nivel.** Juicio nuestro. El aviso es oficial, del SENAMHI. Cuántos distritos hacen un nivel nacional es juicio nuestro: 1 de cada 10 y 1 de cada 5 de los 1892. Aquí también entra el amarillo. Contra la historia no se puede probar todavía: hay 1 día de historia.

**Cambio.** No tiene historia propia que comparar: usa los de «Distritos con aviso naranja o rojo de lluvia», que cuenta lo mismo o se mueve con él: día, 50 y 100 %; semana, 50 y 100 %; mes, 50 y 100 %; año, 50 y 100 %.

## Centros poblados en zona de aviso de quebradas

`expuestos-ccpp`

**Nivel.** Cuenta nuestra a partir de otro dato. No pudimos leer un total de centros poblados. Se llevan los cortes de las escuelas con la proporción del aviso del 29 de diciembre: 14 546 centros por 8435 escuelas = 1,72; 8710 × 1,72 y 17 420 × 1,72, redondeados. Contra la historia no se puede probar todavía: hay 1 día de historia.

**Cambio.** No tiene historia propia que comparar: usa los de «Distritos con aviso naranja o rojo de lluvia», que cuenta lo mismo o se mueve con él: día, 50 y 100 %; semana, 50 y 100 %; mes, 50 y 100 %; año, 50 y 100 %.

## Locales educativos en zona de aviso de quebradas

`expuestos-escuelas`

**Nivel.** Cuenta nuestra a partir de otro dato. Es 1 de cada 10 y 1 de cada 5 de los [87 101 servicios educativos públicos en 2025](https://escale.minedu.gob.pe/documents/inicio/Publicaciones/Boletin%20regional/Magnitudes-PERU.pdf): 8710 y 17 420, redondeados. La misma proporción que se usa para los distritos en aviso. Contra la historia no se puede probar todavía: hay 1 día de historia.

**Cambio.** No tiene historia propia que comparar: usa los de «Distritos con aviso naranja o rojo de lluvia», que cuenta lo mismo o se mueve con él: día, 50 y 100 %; semana, 50 y 100 %; mes, 50 y 100 %; año, 50 y 100 %.

## Establecimientos de salud en zona de aviso de quebradas

`expuestos-salud`

**Nivel.** Cuenta nuestra a partir de otro dato. No pudimos leer un total de establecimientos. Se llevan los cortes de las escuelas con la proporción del aviso del 29 de diciembre: 1593 establecimientos por 8435 escuelas = 0,19; 8710 × 0,19 y 17 420 × 0,19, redondeados. Contra la historia no se puede probar todavía: hay 1 día de historia.

**Cambio.** No tiene historia propia que comparar: usa los de «Distritos con aviso naranja o rojo de lluvia», que cuenta lo mismo o se mueve con él: día, 50 y 100 %; semana, 50 y 100 %; mes, 50 y 100 %; año, 50 y 100 %.

## Kilómetros de vía nacional en zona de aviso de quebradas

`expuestos-vias`

**Nivel.** Cuenta nuestra a partir de otro dato. Son 1 de cada 10 y 1 de cada 5 de los [27 525 km de red vial nacional](https://elbuho.pe/?p=430764): 2753 y 5505, redondeados. Contra la historia no se puede probar todavía: hay 1 día de historia.

**Cambio.** No tiene historia propia que comparar: usa los de «Distritos con aviso naranja o rojo de lluvia», que cuenta lo mismo o se mueve con él: día, 50 y 100 %; semana, 50 y 100 %; mes, 50 y 100 %; año, 50 y 100 %.

## Cortes de agua del día

`agua-cortes`

**Nivel.** Juicio nuestro. Vale para los cortes de todo el día. El Tablero cuenta los que están abiertos a la vez, y ahí la misma frecuencia da 32 y 43. Contra la historia: en 448 días (8 oct 2025 a 29 dic 2026), 3 de cada 4 no pasaron de 58 y 19 de cada 20, de 73. Con esta propuesta, el nivel habría sido medio o alto en 27 de cada 100, y alto, en 3.

**Cambio.** Se comparó cada día con el anterior (447 veces), 3 de cada 4 no pasaron de 22,6 % y 19 de cada 20, de 77,4 %: quedan 25 y 75 %; cada semana con la anterior (435 veces), 3 de cada 4 no pasaron de 10,4 % y 19 de cada 20, de 29,8 %: quedan 10 y 30 %; cada 4 semanas con las 4 anteriores (393 veces), 3 de cada 4 no pasaron de 12,1 % y 19 de cada 20, de 34,6 %: quedan 10 y 30 %; cada fecha con la misma del año anterior (78 veces), 3 de cada 4 no pasaron de 23,9 % y 19 de cada 20, de 41,8 %: quedan 25 y 40 %. Si antes había menos de 5 cortes, se compara contra 5, para que una cifra chica no dé un porcentaje grande.

## Cortes de agua imprevistos del día

`agua-imprevistos`

**Nivel.** Juicio nuestro. Vale para los cortes de todo el día. El Tablero cuenta los que están abiertos a la vez, y ahí la misma frecuencia da 22 y 30. Contra la historia: en 448 días (8 oct 2025 a 29 dic 2026), 3 de cada 4 no pasaron de 42 y 19 de cada 20, de 54. Con esta propuesta, el nivel habría sido medio o alto en 28 de cada 100, y alto, en 4.

**Cambio.** Se comparó cada día con el anterior (447 veces), 3 de cada 4 no pasaron de 21,4 % y 19 de cada 20, de 70,4 %: quedan 20 y 75 %; cada semana con la anterior (435 veces), 3 de cada 4 no pasaron de 12,4 % y 19 de cada 20, de 26,9 %: quedan 15 y 25 %; cada 4 semanas con las 4 anteriores (393 veces), 3 de cada 4 no pasaron de 14,2 % y 19 de cada 20, de 30,3 %: quedan 15 y 30 %; cada fecha con la misma del año anterior (78 veces), 3 de cada 4 no pasaron de 25,8 % y 19 de cada 20, de 40,8 %: quedan 25 y 40 %. Si antes había menos de 5 cortes, se compara contra 5, para que una cifra chica no dé un porcentaje grande.

## Cortes de agua anunciados

`cortes-anunciados`

**Nivel.** Juicio nuestro. Hay una sola lectura (8). Medio y alto son lo que ya no se explica por azar si lo normal fuera eso: 8 + 1,28 × √8 = 11,6 y 8 + 1,96 × √8 = 13,5, redondeados hacia arriba. Un corte anunciado deja prepararse: pesa menos que uno imprevisto. Contra la historia no se puede probar todavía: hay 1 día de historia.

**Cambio.** Su historia todavía no alcanza para comparar cambios. Mientras tanto se usa lo que una cuenta de 8 cambia por pura casualidad de una lectura a otra (Poisson): 1,28 × √(2 ÷ 8) = 64 % y 1,96 × √(2 ÷ 8) = 98 %. Con el tope nuestro (subir la mitad ya es medio y duplicarse, alto), quedan 50 y 100 %. Vale para cualquier plazo hasta que haya 20 lecturas. Si antes había menos de 5 cortes, se compara contra 5, para que una cifra chica no dé un porcentaje grande.

## Agua almacenada en cada embalse

`embalses`

**Nivel.** Juicio nuestro. Mira el riesgo de quedarse sin espacio para frenar una crecida, no la falta de agua: 100 % es sin espacio y 90 %, casi. Es juicio nuestro. Contra la historia no se puede probar todavía: no hay historia guardada.

**Cambio.** Se mide en puntos de su capacidad. Entre el nivel medio y el alto hay 10 puntos: subir 5 es la mitad del camino y 10, todo. Es juicio nuestro.

## Cortes de luz que empezaron ese día

`luz-cortes`

**Nivel.** Juicio nuestro. Hay un mes de historia: es un punto de partida. Contra la historia: en 29 días (29 nov 2026 a 27 dic 2026), 3 de cada 4 no pasaron de 26 y 19 de cada 20, de 50,6. Con esta propuesta, el nivel habría sido medio o alto en 34 de cada 100, y alto, en 10. Es poca historia para darlo por firme.

**Cambio.** Se comparó cada día con el anterior (28 veces), 3 de cada 4 no pasaron de 31,4 % y 19 de cada 20, de 95,7 %: quedan 30 y 100 %. Para una semana, un mes y un año no hay 20 comparaciones y se usa el plazo más cercano. Es poca historia: puede moverse al juntar más. Si antes había menos de 5 cortes, se compara contra 5, para que una cifra chica no dé un porcentaje grande.

## Tramos de vías nacionales cerrados

`vias`

**Nivel.** Juicio nuestro. Hay 9 días de historia, todos en plena emergencia. Un solo cierre que aísle una ciudad puede ser más grave que diez. Contra la historia: en 9 días (20 dic 2026 a 28 dic 2026), 3 de cada 4 no pasaron de 7 y 19 de cada 20, de 11,8. Con esta propuesta, el nivel habría sido medio o alto en 89 de cada 100, y alto, en 11. Es poca historia para darlo por firme.

**Cambio.** Su historia todavía no alcanza para comparar cambios. Mientras tanto se usa lo que una cuenta de 15 cambia por pura casualidad de una lectura a otra (Poisson): 1,28 × √(2 ÷ 15) = 46,7 % y 1,96 × √(2 ÷ 15) = 71,6 %. Redondeado, 50 y 75 %. Vale para cualquier plazo hasta que haya 20 lecturas. Si antes había menos de 5 tramos, se compara contra 5, para que una cifra chica no dé un porcentaje grande.

## Vía nacional junto a ríos con crecida prevista

`vias-crecida`

**Nivel.** Cuenta nuestra a partir de otro dato. Son 5 % y 10 % de los [27 525 km de red vial nacional](https://elbuho.pe/?p=430764): 1376 y 2753 km, redondeados. El modelo puede avisar de más y hay una sola lectura; los porcentajes son juicio nuestro. Contra la historia no se puede probar todavía: hay 1 día de historia.

**Cambio.** Hay una sola lectura. 25 % y 50 % son juicio nuestro, altos a propósito: el modelo cambia de una corrida a otra.

## Emergencias de suministro abiertas

`combustible`

**Nivel.** Juicio nuestro. Una declaratoria del MINEM ya es una alerta oficial. Dos a la vez, el alto, es juicio nuestro. Contra la historia no se puede probar todavía: hay 1 día de historia.

**Cambio.** Su historia todavía no alcanza para comparar cambios. Mientras tanto se usa lo que una cuenta de 2 cambia por pura casualidad de una lectura a otra (Poisson): 1,28 × √(2 ÷ 2) = 128 % y 1,96 × √(2 ÷ 2) = 196 %. Con el tope nuestro (subir la mitad ya es medio y duplicarse, alto), quedan 50 y 100 %. Vale para cualquier plazo hasta que haya 20 lecturas. Si antes había menos de 5 declaratorias, se compara contra 5, para que una cifra chica no dé un porcentaje grande.

## Alimentos que entran al mercado mayorista de Lima

`mercado-total`

**Nivel.** Calculado con su propia historia. Lo malo es que baje. Unos días de la semana entra mucho más que otros: para un día suelto es mejor «Alimentos en Lima frente a lo usual», que ya lo descuenta. En 270 días (1 oct 2025 a 29 dic 2026), 3 de cada 4 no bajaron de 5793 y 19 de cada 20, de 4836; redondeado, 5800 y 4800. Lo más bajo fue 3913 (18 nov 2026).

**Cambio.** Se comparó cada día con el anterior (199 veces), 3 de cada 4 no pasaron de 24,9 % y 19 de cada 20, de 36,2 %: quedan 25 y 40 %; cada semana con la anterior (144 veces), 3 de cada 4 no pasaron de 5,2 % y 19 de cada 20, de 12,2 %: quedan 5 y 10 %; cada fecha con la misma del año anterior (27 veces), 3 de cada 4 no pasaron de 10,8 % y 19 de cada 20, de 13,8 %: quedan 10 y 15 %. Lo que cuenta es cuánto baja. Para un mes no hay 20 comparaciones y se usa el plazo más cercano. Es poca historia: puede moverse al juntar más.

## Alimentos en Lima frente a lo usual

`mercado-total-cambio`

**Nivel.** Juicio nuestro. Lo malo es que baje. De −13 % se bajó 1 de cada 10 días en el último año, y de −25 %, muy pocos. Es el mercado de Lima: no dice si falta comida en otra región. Contra la historia: en 195 días (14 oct 2025 a 29 dic 2026), 3 de cada 4 no bajaron de −7 y 19 de cada 20, de −16. Con esta propuesta, el nivel habría sido medio o alto en 10 de cada 100, y alto, en 2.

**Cambio.** Se comparó cada día con el anterior (104 veces), 3 de cada 4 no pasaron de 7 y 19 de cada 20, de 23,4: quedan 7 y 25 puntos. En puntos y no en porcentaje, porque el dato ya es un porcentaje o una temperatura. Lo que cuenta es cuánto baja. Para una semana, un mes y un año no hay 20 comparaciones y se usa el plazo más cercano.

## Precio de papa blanca al por mayor en Lima

`precio-papa`

**Nivel.** Calculado con su propia historia. El [método ALPS del Programa Mundial de Alimentos](https://documents.wfp.org/stellent/groups/public/documents/manual_guide_proced/wfp264186.pdf) y el [indicador 2.c.1 de la FAO](https://unstats.un.org/sdgs/metadata/files/Metadata-02-0C-01.pdf) comparan cada precio con lo usual de su propia historia, y la FAO pide al menos 5 años. Aquí hay dos: usamos el mismo principio con percentiles, sin quitar la estación. En 107 semanas (1 dic 2024 a 20 dic 2026), 3 de cada 4 no pasaron de 1,25 y 19 de cada 20, de 2,09; redondeado, 1,3 y 2,1. Lo más alto fue 4,11 (20 dic 2026).

**Cambio.** Se comparó cada semana con la anterior (105 veces), 3 de cada 4 no pasaron de 8,2 % y 19 de cada 20, de 39,2 %: quedan 7 y 40 %; cada 4 semanas con las 4 anteriores (101 veces), 3 de cada 4 no pasaron de 13,5 % y 19 de cada 20, de 64 %: quedan 15 y 60 %; cada fecha con la misma del año anterior (53 veces), 3 de cada 4 no pasaron de 79,8 % y 19 de cada 20, de 214 %: quedan 50 y 100 %. Con un límite nuestro: subir la mitad (50 %) siempre es medio y duplicarse (100 %) siempre es alto, aunque haya pasado seguido. Es poca historia: puede moverse al juntar más.

## Precio de cebolla roja al por mayor en Lima

`precio-cebolla`

**Nivel.** Calculado con su propia historia. El [método ALPS del Programa Mundial de Alimentos](https://documents.wfp.org/stellent/groups/public/documents/manual_guide_proced/wfp264186.pdf) y el [indicador 2.c.1 de la FAO](https://unstats.un.org/sdgs/metadata/files/Metadata-02-0C-01.pdf) comparan cada precio con lo usual de su propia historia, y la FAO pide al menos 5 años. Aquí hay dos: usamos el mismo principio con percentiles, sin quitar la estación. En 107 semanas (1 dic 2024 a 20 dic 2026), 3 de cada 4 no pasaron de 1,92 y 19 de cada 20, de 2,65; redondeado, 1,9 y 2,6. Lo más alto fue 3,41 (13 dic 2026).

**Cambio.** Se comparó cada semana con la anterior (105 veces), 3 de cada 4 no pasaron de 7,27 % y 19 de cada 20, de 25 %: quedan 7 y 25 %; cada 4 semanas con las 4 anteriores (101 veces), 3 de cada 4 no pasaron de 15,6 % y 19 de cada 20, de 51,2 %: quedan 15 y 50 %; cada fecha con la misma del año anterior (53 veces), 3 de cada 4 no pasaron de 85 % y 19 de cada 20, de 113 %: quedan 50 y 100 %. Con un límite nuestro: subir la mitad (50 %) siempre es medio y duplicarse (100 %) siempre es alto, aunque haya pasado seguido. Es poca historia: puede moverse al juntar más.

## Precio de limón al por mayor en Lima

`precio-limon`

**Nivel.** Calculado con su propia historia. El [método ALPS del Programa Mundial de Alimentos](https://documents.wfp.org/stellent/groups/public/documents/manual_guide_proced/wfp264186.pdf) y el [indicador 2.c.1 de la FAO](https://unstats.un.org/sdgs/metadata/files/Metadata-02-0C-01.pdf) comparan cada precio con lo usual de su propia historia, y la FAO pide al menos 5 años. Aquí hay dos: usamos el mismo principio con percentiles, sin quitar la estación. En 107 semanas (1 dic 2024 a 20 dic 2026), 3 de cada 4 no pasaron de 1,83 y 19 de cada 20, de 3,2; redondeado, 1,8 y 3,2. Lo más alto fue 3,89 (17 ago 2025).

**Cambio.** Se comparó cada semana con la anterior (105 veces), 3 de cada 4 no pasaron de 6,94 % y 19 de cada 20, de 23,6 %: quedan 7 y 25 %; cada 4 semanas con las 4 anteriores (101 veces), 3 de cada 4 no pasaron de 12,6 % y 19 de cada 20, de 62,7 %: quedan 15 y 60 %; cada fecha con la misma del año anterior (53 veces), 3 de cada 4 no pasaron de 6,05 % y 19 de cada 20, de 76,5 %: quedan 7 y 75 %. Es poca historia: puede moverse al juntar más.

## Precio de tomate al por mayor en Lima

`precio-tomate`

**Nivel.** Calculado con su propia historia. El [método ALPS del Programa Mundial de Alimentos](https://documents.wfp.org/stellent/groups/public/documents/manual_guide_proced/wfp264186.pdf) y el [indicador 2.c.1 de la FAO](https://unstats.un.org/sdgs/metadata/files/Metadata-02-0C-01.pdf) comparan cada precio con lo usual de su propia historia, y la FAO pide al menos 5 años. Aquí hay dos: usamos el mismo principio con percentiles, sin quitar la estación. En 107 semanas (1 dic 2024 a 20 dic 2026), 3 de cada 4 no pasaron de 3,2 y 19 de cada 20, de 4,08; redondeado, 3,2 y 4,1. Lo más alto fue 4,81 (6 set 2026).

**Cambio.** Se comparó cada semana con la anterior (105 veces), 3 de cada 4 no pasaron de 9,75 % y 19 de cada 20, de 26,2 %: quedan 10 y 25 %; cada 4 semanas con las 4 anteriores (101 veces), 3 de cada 4 no pasaron de 18,1 % y 19 de cada 20, de 59,6 %: quedan 20 y 60 %; cada fecha con la misma del año anterior (53 veces), 3 de cada 4 no pasaron de 45,3 % y 19 de cada 20, de 77 %: quedan 50 y 75 %. Es poca historia: puede moverse al juntar más.

## Precio de zanahoria al por mayor en Lima

`precio-zanahoria`

**Nivel.** Calculado con su propia historia. El [método ALPS del Programa Mundial de Alimentos](https://documents.wfp.org/stellent/groups/public/documents/manual_guide_proced/wfp264186.pdf) y el [indicador 2.c.1 de la FAO](https://unstats.un.org/sdgs/metadata/files/Metadata-02-0C-01.pdf) comparan cada precio con lo usual de su propia historia, y la FAO pide al menos 5 años. Aquí hay dos: usamos el mismo principio con percentiles, sin quitar la estación. En 107 semanas (1 dic 2024 a 20 dic 2026), 3 de cada 4 no pasaron de 1,36 y 19 de cada 20, de 2,28; redondeado, 1,4 y 2,3. Lo más alto fue 3,59 (22 nov 2026).

**Cambio.** Se comparó cada semana con la anterior (105 veces), 3 de cada 4 no pasaron de 12,5 % y 19 de cada 20, de 41,8 %: quedan 15 y 40 %; cada 4 semanas con las 4 anteriores (101 veces), 3 de cada 4 no pasaron de 22,2 % y 19 de cada 20, de 45,1 %: quedan 20 y 50 %; cada fecha con la misma del año anterior (53 veces), 3 de cada 4 no pasaron de 73,4 % y 19 de cada 20, de 120 %: quedan 50 y 100 %. Con un límite nuestro: subir la mitad (50 %) siempre es medio y duplicarse (100 %) siempre es alto, aunque haya pasado seguido. Es poca historia: puede moverse al juntar más.

## Precio de pollo vivo al por mayor en Lima

`precio-pollo`

**Nivel.** Calculado con su propia historia. El [método ALPS del Programa Mundial de Alimentos](https://documents.wfp.org/stellent/groups/public/documents/manual_guide_proced/wfp264186.pdf) y el [indicador 2.c.1 de la FAO](https://unstats.un.org/sdgs/metadata/files/Metadata-02-0C-01.pdf) comparan cada precio con lo usual de su propia historia, y la FAO pide al menos 5 años. Aquí hay dos: usamos el mismo principio con percentiles, sin quitar la estación. En 106 semanas (1 dic 2024 a 20 dic 2026), 3 de cada 4 no pasaron de 6,8 y 19 de cada 20, de 7,8; redondeado, 6,8 y 7,8. Lo más alto fue 8,1 (8 mar 2026).

**Cambio.** Se comparó cada semana con la anterior (103 veces), 3 de cada 4 no pasaron de 4,72 % y 19 de cada 20, de 24,6 %: quedan 5 y 25 %; cada 4 semanas con las 4 anteriores (101 veces), 3 de cada 4 no pasaron de 13,4 % y 19 de cada 20, de 31,8 %: quedan 15 y 30 %; cada fecha con la misma del año anterior (53 veces), 3 de cada 4 no pasaron de 26,7 % y 19 de cada 20, de 58,4 %: quedan 25 y 60 %. Con un límite nuestro: por debajo de 5 % no se marca medio, ni alto por debajo de 10 %, aunque sea raro, porque no cambia una decisión. Es poca historia: puede moverse al juntar más.

## Lugares con ayuda alimentaria

`ayuda-alimentos`

**Nivel.** Juicio nuestro. Son 1 de cada 100 y 1 de cada 20 de los 1892 distritos. Aquí el nivel mide cuánta ayuda se mueve, no un peligro: que suba puede ser bueno, porque llega, o malo, porque hace falta. Contra la historia no se puede probar todavía: hay 1 día de historia.

**Cambio.** Su historia todavía no alcanza para comparar cambios. Mientras tanto se usa lo que una cuenta de 15 cambia por pura casualidad de una lectura a otra (Poisson): 1,28 × √(2 ÷ 15) = 46,7 % y 1,96 × √(2 ÷ 15) = 71,6 %. Redondeado, 50 y 75 %. Vale para cualquier plazo hasta que haya 20 lecturas. Si antes había menos de 5 lugares, se compara contra 5, para que una cifra chica no dé un porcentaje grande.

## Notas sobre protestas o bloqueos

`protestas`

**Nivel.** Juicio nuestro. Cuenta notas de la Defensoría en 7 días, no protestas. Hay una sola lectura: es un punto de partida. Contra la historia no se puede probar todavía: hay 1 día de historia.

**Cambio.** Su historia todavía no alcanza para comparar cambios. Mientras tanto se usa lo que una cuenta de 1 cambia por pura casualidad de una lectura a otra (Poisson): 1,28 × √(2 ÷ 1) = 181 % y 1,96 × √(2 ÷ 1) = 277 %. Con el tope nuestro (subir la mitad ya es medio y duplicarse, alto), quedan 50 y 100 %. Vale para cualquier plazo hasta que haya 20 lecturas. Si antes había menos de 5 notas, se compara contra 5, para que una cifra chica no dé un porcentaje grande.

## Alza de todos los precios en un año

`precios-anual`

**Nivel.** Apoyado en una fuente publicada. 3 % es el techo del rango meta de inflación del [Banco Central](https://www.bcrp.gob.pe/docs/sobre-el-bcrp/folleto/folleto-institucional-2.pdf). El doble, para el alto, es juicio nuestro. Contra la historia: en 38 meses (oct 2023 a nov 2026), 3 de cada 4 no pasaron de 3,5 y 19 de cada 20, de 4,57. Con esta propuesta, el nivel habría sido medio o alto en 32 de cada 100, y alto, nunca. Es poca historia para darlo por firme.

**Cambio.** Se comparó cada mes con el anterior (37 veces), 3 de cada 4 no pasaron de 0,23 y 19 de cada 20, de 0,73: quedan 0,2 y 0,75 puntos; cada mes con el del año anterior (26 veces), 3 de cada 4 no pasaron de 1,98 y 19 de cada 20, de 3,38: quedan 2 y 3 puntos. En puntos y no en porcentaje, porque el dato ya es un porcentaje o una temperatura. Es poca historia: puede moverse al juntar más.

## Conflictos sociales activos

`conflictos-activos`

**Nivel.** Calculado con su propia historia. Sale de los reportes [251](https://www.defensoria.gob.pe/wp-content/uploads/2025/02/Reporte-Mensual-de-Conflictos-Sociales-N-251-Enero-2025.pdf), [262](https://www.defensoria.gob.pe/wp-content/uploads/2026/01/Reporte-de-conflictos-sociales-n.%C2%BA-262-%E2%80%93-diciembre-2025.pdf) y [270](https://www.defensoria.gob.pe/wp-content/uploads/2026/09/Reporte-de-conflictos-sociales-n-270.pdf) de la Defensoría, mes a mes desde enero de 2024. En 32 meses (ene 2024 a ago 2026), 3 de cada 4 no pasaron de 164 y 19 de cada 20, de 168; redondeado, 164 y 168. Lo más alto fue 169 (ene 2024). Es poca historia para darlo por firme.

**Cambio.** Se comparó cada mes con el anterior (31 veces), 3 de cada 4 no pasaron de 1,2 % y 19 de cada 20, de 3,6 %: quedan 5 y 10 %; cada mes con el del año anterior (20 veces), 3 de cada 4 no pasaron de 9,52 % y 19 de cada 20, de 12,4 %: quedan 10 y 15 %. Con un límite nuestro: por debajo de 5 % no se marca medio, ni alto por debajo de 10 %, aunque sea raro, porque no cambia una decisión. Es poca historia: puede moverse al juntar más.

## Conflictos sociales registrados

`conflictos`

**Nivel.** Calculado con su propia historia. Sale de los reportes [251](https://www.defensoria.gob.pe/wp-content/uploads/2025/02/Reporte-Mensual-de-Conflictos-Sociales-N-251-Enero-2025.pdf), [262](https://www.defensoria.gob.pe/wp-content/uploads/2026/01/Reporte-de-conflictos-sociales-n.%C2%BA-262-%E2%80%93-diciembre-2025.pdf) y [270](https://www.defensoria.gob.pe/wp-content/uploads/2026/09/Reporte-de-conflictos-sociales-n-270.pdf) de la Defensoría, mes a mes desde enero de 2024. Incluye los latentes, que no están ocurriendo: para decidir pesa más los activos. En 32 meses (ene 2024 a ago 2026), 3 de cada 4 no pasaron de 206 y 19 de cada 20, de 210; redondeado, 206 y 210. Lo más alto fue 214 (ene 2024). Es poca historia para darlo por firme.

**Cambio.** Se comparó cada mes con el anterior (31 veces), 3 de cada 4 no pasaron de 1,24 % y 19 de cada 20, de 2,35 %: quedan 5 y 10 %; cada mes con el del año anterior (20 veces), 3 de cada 4 no pasaron de 0 % y 19 de cada 20, de 4,14 %: quedan 5 y 10 %. Con un límite nuestro: por debajo de 5 % no se marca medio, ni alto por debajo de 10 %, aunque sea raro, porque no cambia una decisión. Es poca historia: puede moverse al juntar más.

## Alertas por falta de medicinas

`medicinas`

**Nivel.** Juicio nuestro. Cuenta notas de la Contraloría, no medicinas. La [ficha 30 del MINSA](https://hndac.gob.pe/wp-content/uploads/FICHA-30-DISPONIBILIDAD-DE-MEDICAMENTOS.pdf) mide otra cosa, la disponibilidad: pide 90 % y da por malo menos de 80 %. Con ese dato habría un corte oficial; con las notas es juicio nuestro. Contra la historia no se puede probar todavía: hay 1 día de historia.

**Cambio.** Su historia todavía no alcanza para comparar cambios. Mientras tanto se usa lo que una cuenta de 3 cambia por pura casualidad de una lectura a otra (Poisson): 1,28 × √(2 ÷ 3) = 105 % y 1,96 × √(2 ÷ 3) = 160 %. Con el tope nuestro (subir la mitad ya es medio y duplicarse, alto), quedan 50 y 100 %. Vale para cualquier plazo hasta que haya 20 lecturas. Si antes había menos de 5 notas, se compara contra 5, para que una cifra chica no dé un porcentaje grande.

## Fallecidos por lluvias e inundaciones

`fallecidos-lluvias`

**Nivel.** Juicio nuestro. Se cuenta lo nuevo de cada semana (fallecidos), no el total. Sale de las semanas de noviembre a abril desde 2016, en el [catálogo de emergencias del observatorio](https://enso-peru.pages.dev/). Ese catálogo reúne más reportes que los del COEN que lee el Tablero: lo del COEN es un mínimo y puede quedar un nivel por debajo. Una sola víctima ya sube el nivel a medio, sea o no frecuente: eso es juicio nuestro. Contra la historia: en 276 semanas (3 ene 2016 a 26 abr 2026), 3 de cada 4 no pasaron de 2 y 19 de cada 20, de 5,25. Con esta propuesta, el nivel habría sido medio o alto en 49 de cada 100, y alto, en 6.

**Cambio.** Se comparó cada 4 semanas con las 4 anteriores (88 veces), 3 de cada 4 no pasaron de 31,4 % y 19 de cada 20, de 160 %: quedan 30 y 100 %; cada fecha con la misma del año anterior (86 veces), 3 de cada 4 no pasaron de 19,2 % y 19 de cada 20, de 255 %: quedan 20 y 100 %. Con un límite nuestro: subir la mitad (50 %) siempre es medio y duplicarse (100 %) siempre es alto, aunque haya pasado seguido. Para una semana no hay 20 comparaciones y se usa el plazo más cercano. Si antes había menos de 5 personas, se compara contra 5, para que una cifra chica no dé un porcentaje grande.

## Desaparecidos por lluvias e inundaciones

`desaparecidos-lluvias`

**Nivel.** Juicio nuestro. Se cuenta lo nuevo de cada semana (desaparecidos), no el total. Sale de las semanas de noviembre a abril desde 2016, en el [catálogo de emergencias del observatorio](https://enso-peru.pages.dev/). Ese catálogo reúne más reportes que los del COEN que lee el Tablero: lo del COEN es un mínimo y puede quedar un nivel por debajo. Una sola víctima ya sube el nivel a medio, sea o no frecuente: eso es juicio nuestro. Contra la historia: en 276 semanas (3 ene 2016 a 26 abr 2026), 3 de cada 4 no pasaron de 0 y 19 de cada 20, de 1. Con esta propuesta, el nivel habría sido medio o alto en 13 de cada 100, y alto, nunca.

**Cambio.** Su historia todavía no alcanza para comparar cambios. Mientras tanto se usa lo que una cuenta de 1 cambia por pura casualidad de una lectura a otra (Poisson): 1,28 × √(2 ÷ 1) = 181 % y 1,96 × √(2 ÷ 1) = 277 %. Con el tope nuestro (subir la mitad ya es medio y duplicarse, alto), quedan 50 y 100 %. Vale para cualquier plazo hasta que haya 20 lecturas. Si antes había menos de 5 personas, se compara contra 5, para que una cifra chica no dé un porcentaje grande.

## Viviendas destruidas por lluvias e inundaciones

`viviendas-destruidas-lluvias`

**Nivel.** Calculado con su propia historia. Se cuenta lo nuevo de cada semana (viviendas destruidas), no el total. Sale de las semanas de noviembre a abril desde 2016, en el [catálogo de emergencias del observatorio](https://enso-peru.pages.dev/). Ese catálogo reúne más reportes que los del COEN que lee el Tablero: lo del COEN es un mínimo y puede quedar un nivel por debajo. En 276 semanas (3 ene 2016 a 26 abr 2026), 3 de cada 4 no pasaron de 123 y 19 de cada 20, de 999; redondeado, 120 y 1000. Lo más alto fue 14 176 (12 mar 2017).

**Cambio.** Se comparó cada semana con la anterior (205 veces), 3 de cada 4 no pasaron de 95 % y 19 de cada 20, de 631 %: quedan 50 y 100 %; cada 4 semanas con las 4 anteriores (192 veces), 3 de cada 4 no pasaron de 299 % y 19 de cada 20, de 1330 %: quedan 50 y 100 %; cada fecha con la misma del año anterior (210 veces), 3 de cada 4 no pasaron de 213 % y 19 de cada 20, de 2310 %: quedan 50 y 100 %. Con un límite nuestro: subir la mitad (50 %) siempre es medio y duplicarse (100 %) siempre es alto, aunque haya pasado seguido. Si antes había menos de 5 viviendas, se compara contra 5, para que una cifra chica no dé un porcentaje grande.

## Heridos por lluvias e inundaciones

`heridos-lluvias`

**Nivel.** Calculado con su propia historia. Se cuenta lo nuevo de cada semana (heridos), no el total. Sale de las semanas de noviembre a abril desde 2016, en el [catálogo de emergencias del observatorio](https://enso-peru.pages.dev/). Ese catálogo reúne más reportes que los del COEN que lee el Tablero: lo del COEN es un mínimo y puede quedar un nivel por debajo. En 276 semanas (3 ene 2016 a 26 abr 2026), 3 de cada 4 no pasaron de 7 y 19 de cada 20, de 165; redondeado, 7 y 160. Lo más alto fue 639 (9 feb 2025).

**Cambio.** Se comparó cada semana con la anterior (91 veces), 3 de cada 4 no pasaron de 29,9 % y 19 de cada 20, de 924 %: quedan 30 y 100 %; cada 4 semanas con las 4 anteriores (136 veces), 3 de cada 4 no pasaron de 130 % y 19 de cada 20, de 1320 %: quedan 50 y 100 %; cada fecha con la misma del año anterior (138 veces), 3 de cada 4 no pasaron de 364 % y 19 de cada 20, de 4710 %: quedan 50 y 100 %. Con un límite nuestro: subir la mitad (50 %) siempre es medio y duplicarse (100 %) siempre es alto, aunque haya pasado seguido. Si antes había menos de 5 personas, se compara contra 5, para que una cifra chica no dé un porcentaje grande.

## Damnificados por lluvias e inundaciones

`damnificados-lluvias`

**Nivel.** Calculado con su propia historia. Se cuenta lo nuevo de cada semana (damnificados), no el total. Sale de las semanas de noviembre a abril desde 2016, en el [catálogo de emergencias del observatorio](https://enso-peru.pages.dev/). Ese catálogo reúne más reportes que los del COEN que lee el Tablero: lo del COEN es un mínimo y puede quedar un nivel por debajo. En 276 semanas (3 ene 2016 a 26 abr 2026), 3 de cada 4 no pasaron de 1676 y 19 de cada 20, de 12 070; redondeado, 1700 y 12 000. Lo más alto fue 102 464 (12 mar 2017).

**Cambio.** Se comparó cada semana con la anterior (254 veces), 3 de cada 4 no pasaron de 115 % y 19 de cada 20, de 796 %: quedan 50 y 100 %; cada 4 semanas con las 4 anteriores (198 veces), 3 de cada 4 no pasaron de 347 % y 19 de cada 20, de 1460 %: quedan 50 y 100 %; cada fecha con la misma del año anterior (218 veces), 3 de cada 4 no pasaron de 328 % y 19 de cada 20, de 2860 %: quedan 50 y 100 %. Con un límite nuestro: subir la mitad (50 %) siempre es medio y duplicarse (100 %) siempre es alto, aunque haya pasado seguido. Si antes había menos de 200 personas, se compara contra 200, para que una cifra chica no dé un porcentaje grande.

## Afectados por lluvias e inundaciones

`afectados-lluvias`

**Nivel.** Calculado con su propia historia. Se cuenta lo nuevo de cada semana (afectados), no el total. Sale de las semanas de noviembre a abril desde 2016, en el [catálogo de emergencias del observatorio](https://enso-peru.pages.dev/). Ese catálogo reúne más reportes que los del COEN que lee el Tablero: lo del COEN es un mínimo y puede quedar un nivel por debajo. En 276 semanas (3 ene 2016 a 26 abr 2026), 3 de cada 4 no pasaron de 10 204 y 19 de cada 20, de 52 187; redondeado, 10 000 y 52 000. Lo más alto fue 510 077 (12 mar 2017).

**Cambio.** Se comparó cada semana con la anterior (260 veces), 3 de cada 4 no pasaron de 101 % y 19 de cada 20, de 546 %: quedan 50 y 100 %; cada 4 semanas con las 4 anteriores (198 veces), 3 de cada 4 no pasaron de 325 % y 19 de cada 20, de 1890 %: quedan 50 y 100 %; cada fecha con la misma del año anterior (218 veces), 3 de cada 4 no pasaron de 192 % y 19 de cada 20, de 2440 %: quedan 50 y 100 %. Con un límite nuestro: subir la mitad (50 %) siempre es medio y duplicarse (100 %) siempre es alto, aunque haya pasado seguido. Si antes había menos de 1000 personas, se compara contra 1000, para que una cifra chica no dé un porcentaje grande.

## Fallecidos por huaicos

`fallecidos-huaicos`

**Nivel.** Juicio nuestro. Se cuenta lo nuevo de cada semana (fallecidos), no el total. Sale de las semanas de noviembre a abril desde 2016, en el [catálogo de emergencias del observatorio](https://enso-peru.pages.dev/). Ese catálogo reúne más reportes que los del COEN que lee el Tablero: lo del COEN es un mínimo y puede quedar un nivel por debajo. Una sola víctima ya sube el nivel a medio, sea o no frecuente: eso es juicio nuestro. Contra la historia: en 276 semanas (3 ene 2016 a 26 abr 2026), 3 de cada 4 no pasaron de 1 y 19 de cada 20, de 5. Con esta propuesta, el nivel habría sido medio o alto en 28 de cada 100, y alto, en 7.

**Cambio.** Se comparó cada 4 semanas con las 4 anteriores (65 veces), 3 de cada 4 no pasaron de 16,7 % y 19 de cada 20, de 124 %: quedan 15 y 100 %; cada fecha con la misma del año anterior (63 veces), 3 de cada 4 no pasaron de 0 % y 19 de cada 20, de 138 %: quedan 5 y 100 %. Con dos límites nuestros: por debajo de 5 % no se marca medio, ni alto por debajo de 10 %, aunque sea raro, porque no cambia una decisión; y subir la mitad (50 %) siempre es medio y duplicarse (100 %) siempre es alto, aunque haya pasado seguido. Para una semana no hay 20 comparaciones y se usa el plazo más cercano. Si antes había menos de 5 personas, se compara contra 5, para que una cifra chica no dé un porcentaje grande.

## Desaparecidos por huaicos

`desaparecidos-huaicos`

**Nivel.** Juicio nuestro. Se cuenta lo nuevo de cada semana (desaparecidos), no el total. Sale de las semanas de noviembre a abril desde 2016, en el [catálogo de emergencias del observatorio](https://enso-peru.pages.dev/). Ese catálogo reúne más reportes que los del COEN que lee el Tablero: lo del COEN es un mínimo y puede quedar un nivel por debajo. Una sola víctima ya sube el nivel a medio, sea o no frecuente: eso es juicio nuestro. Contra la historia: en 276 semanas (3 ene 2016 a 26 abr 2026), 3 de cada 4 no pasaron de 0 y 19 de cada 20, de 1. Con esta propuesta, el nivel habría sido medio o alto en 6 de cada 100, y alto, en menos de 1.

**Cambio.** Su historia todavía no alcanza para comparar cambios. Mientras tanto se usa lo que una cuenta de 1 cambia por pura casualidad de una lectura a otra (Poisson): 1,28 × √(2 ÷ 1) = 181 % y 1,96 × √(2 ÷ 1) = 277 %. Con el tope nuestro (subir la mitad ya es medio y duplicarse, alto), quedan 50 y 100 %. Vale para cualquier plazo hasta que haya 20 lecturas. Si antes había menos de 5 personas, se compara contra 5, para que una cifra chica no dé un porcentaje grande.

## Viviendas destruidas por huaicos y deslizamientos

`viviendas-destruidas-huaicos`

**Nivel.** Calculado con su propia historia. Se cuenta lo nuevo de cada semana (viviendas destruidas), no el total. Sale de las semanas de noviembre a abril desde 2016, en el [catálogo de emergencias del observatorio](https://enso-peru.pages.dev/). Ese catálogo reúne más reportes que los del COEN que lee el Tablero: lo del COEN es un mínimo y puede quedar un nivel por debajo. En 276 semanas (3 ene 2016 a 26 abr 2026), 3 de cada 4 no pasaron de 8,25 y 19 de cada 20, de 53; redondeado, 8 y 53. Lo más alto fue 1299 (12 mar 2017).

**Cambio.** Se comparó cada semana con la anterior (99 veces), 3 de cada 4 no pasaron de 38,8 % y 19 de cada 20, de 502 %: quedan 40 y 100 %; cada 4 semanas con las 4 anteriores (159 veces), 3 de cada 4 no pasaron de 157 % y 19 de cada 20, de 984 %: quedan 50 y 100 %; cada fecha con la misma del año anterior (178 veces), 3 de cada 4 no pasaron de 88,3 % y 19 de cada 20, de 1140 %: quedan 50 y 100 %. Con un límite nuestro: subir la mitad (50 %) siempre es medio y duplicarse (100 %) siempre es alto, aunque haya pasado seguido. Si antes había menos de 5 viviendas, se compara contra 5, para que una cifra chica no dé un porcentaje grande.

## Heridos por huaicos y deslizamientos

`heridos-huaicos`

**Nivel.** Calculado con su propia historia. Se cuenta lo nuevo de cada semana (heridos), no el total. Sale de las semanas de noviembre a abril desde 2016, en el [catálogo de emergencias del observatorio](https://enso-peru.pages.dev/). Ese catálogo reúne más reportes que los del COEN que lee el Tablero: lo del COEN es un mínimo y puede quedar un nivel por debajo. El medio se sube de 1 a 3: un solo herido no distingue una semana mala. En 276 semanas (3 ene 2016 a 26 abr 2026), 3 de cada 4 no pasaron de 1 y 19 de cada 20, de 14; redondeado, 3 y 14. Lo más alto fue 83 (29 dic 2024).

**Cambio.** Se comparó cada semana con la anterior (25 veces), 3 de cada 4 no pasaron de −66,7 % y 19 de cada 20, de 74,7 %: quedan 5 y 75 %; cada 4 semanas con las 4 anteriores (82 veces), 3 de cada 4 no pasaron de 9,84 % y 19 de cada 20, de 249 %: quedan 10 y 100 %; cada fecha con la misma del año anterior (79 veces), 3 de cada 4 no pasaron de 38,2 % y 19 de cada 20, de 753 %: quedan 40 y 100 %. Con dos límites nuestros: por debajo de 5 % no se marca medio, ni alto por debajo de 10 %, aunque sea raro, porque no cambia una decisión; y subir la mitad (50 %) siempre es medio y duplicarse (100 %) siempre es alto, aunque haya pasado seguido. Es poca historia: puede moverse al juntar más. Si antes había menos de 5 personas, se compara contra 5, para que una cifra chica no dé un porcentaje grande.

## Damnificados por huaicos y deslizamientos

`damnificados-huaicos`

**Nivel.** Calculado con su propia historia. Se cuenta lo nuevo de cada semana (damnificados), no el total. Sale de las semanas de noviembre a abril desde 2016, en el [catálogo de emergencias del observatorio](https://enso-peru.pages.dev/). Ese catálogo reúne más reportes que los del COEN que lee el Tablero: lo del COEN es un mínimo y puede quedar un nivel por debajo. En 276 semanas (3 ene 2016 a 26 abr 2026), 3 de cada 4 no pasaron de 99,3 y 19 de cada 20, de 479; redondeado, 99 y 480. Lo más alto fue 6031 (12 mar 2017).

**Cambio.** Se comparó cada semana con la anterior (206 veces), 3 de cada 4 no pasaron de 155 % y 19 de cada 20, de 974 %: quedan 50 y 100 %; cada 4 semanas con las 4 anteriores (193 veces), 3 de cada 4 no pasaron de 237 % y 19 de cada 20, de 2010 %: quedan 50 y 100 %; cada fecha con la misma del año anterior (213 veces), 3 de cada 4 no pasaron de 193 % y 19 de cada 20, de 2400 %: quedan 50 y 100 %. Con un límite nuestro: subir la mitad (50 %) siempre es medio y duplicarse (100 %) siempre es alto, aunque haya pasado seguido. Si antes había menos de 20 personas, se compara contra 20, para que una cifra chica no dé un porcentaje grande.

## Afectados por huaicos y deslizamientos

`afectados-huaicos`

**Nivel.** Calculado con su propia historia. Se cuenta lo nuevo de cada semana (afectados), no el total. Sale de las semanas de noviembre a abril desde 2016, en el [catálogo de emergencias del observatorio](https://enso-peru.pages.dev/). Ese catálogo reúne más reportes que los del COEN que lee el Tablero: lo del COEN es un mínimo y puede quedar un nivel por debajo. En 276 semanas (3 ene 2016 a 26 abr 2026), 3 de cada 4 no pasaron de 248 y 19 de cada 20, de 1477; redondeado, 250 y 1500. Lo más alto fue 63 329 (19 mar 2017).

**Cambio.** Se comparó cada semana con la anterior (218 veces), 3 de cada 4 no pasaron de 127 % y 19 de cada 20, de 1130 %: quedan 50 y 100 %; cada 4 semanas con las 4 anteriores (193 veces), 3 de cada 4 no pasaron de 269 % y 19 de cada 20, de 1140 %: quedan 50 y 100 %; cada fecha con la misma del año anterior (213 veces), 3 de cada 4 no pasaron de 172 % y 19 de cada 20, de 2300 %: quedan 50 y 100 %. Con un límite nuestro: subir la mitad (50 %) siempre es medio y duplicarse (100 %) siempre es alto, aunque haya pasado seguido. Si antes había menos de 50 personas, se compara contra 50, para que una cifra chica no dé un porcentaje grande.
