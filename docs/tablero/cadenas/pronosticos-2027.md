# Lo que se dijo de 2027 antes de saberlo

Cuatro pronósticos de una sola vez, escritos el 1 de enero de 2027. La fecha de este archivo en el historial es su sello: no se corrige ninguna cifra, solo se llena la última columna. Son beta. Ninguno sale en la página.

## Los de quien juntó los datos

| Qué | Cuánto | De dónde sale | Lo que se le objeta | Cuándo se abre, y dónde | Qué pasó |
|---|---|---|---|---|---|
| **Cosecha de aceituna de 2027.** Firmado por la validación | 57 mil toneladas; entre 29 y 113 mil (8 de cada 10) | El calor del invierno de 2026 en la costa (ICEN de 3,6) y que el olivo alterna. Cada cosecha desde 1985, calculada solo con las de antes: 21 % menos de error que sin mirar el invierno | Tras los tres inviernos parecidos cayó 56, 64 y 87 %, que aquí daría de 18 a 60 mil: 57 está en lo alto | Setiembre de 2027, MIDAGRI, «El agro en cifras» | |
| **Anchoveta para harina, de abril a setiembre de 2027.** Sin firma | 1,2 millones de toneladas; entre 390 mil y 1,6 millones | Las cinco temporadas cálidas que siguieron a otra cálida desde 1990 dieron de 15 a 61 de cada 100 toneladas usuales | Son cinco casos de cuatro El Niño, y el rango es el mínimo y el máximo. Se cae si el mar se enfría antes de abril | 20 de noviembre de 2027, BCRP, serie PN01848AM | |
| **Pobreza de 2026.** Sin firma | 1 punto menos que en 2025 (25,7 %); entre 4 menos y 2 más (9 de cada 10) | Cada punto de crecimiento va con 0,66 puntos menos de pobreza, de 2005 a 2025 sin la pandemia. Supone 3,0 % de crecimiento | El IPE espera de 1 a 1,5 más. Desde 2012 la cuenta se quedó corta 0,6 puntos en promedio; en 2022, con 2,9 % de crecimiento, la pobreza subió 1,6 | Mayo de 2027, INEI | |
| **Gente que vive donde la comida no da las calorías que necesita, 2027.** Sin firma | Unos 4 puntos más que en 2026, si la comida sube más de 9 % en promedio. Si sube menos, no dice nada | Las dos veces que la comida empezó a subir así, 2008 y 2022, aumentó 3,7 y 4,1 puntos | Son dos casos. Sin ellos casi no hay relación | Mayo de 2028, INEI, cifra del año. Sus trimestres no se comparan con ella | |

## Los de la validación, el mismo día

Los hizo con sus propios programas, después de ver los de arriba (`dc6c6dde3`). **Estos son los firmados, y cada uno dice cómo se lee.** Donde los dos rangos difieren, los dos se abren y se ve cuál acertó.

| Qué | Cuánto | Cómo se lee | Qué pasó |
|---|---|---|---|
| **Cosecha de aceituna de 2027** | 57 mil toneladas; entre 29 y 113 mil (8 de cada 10) | La suma de **enero a setiembre de 2027** de la serie mensual del Banco Central, en su primera publicación, a fines de noviembre. **No en setiembre, como dice arriba:** entonces solo habrá datos hasta julio, y ahí faltó de 0 a 21 % de la cosecha en los últimos nueve años | |
| **Anchoveta para harina, de abril a setiembre de 2027** | 0,9 millones de toneladas; entre 0,33 y 2,4 millones (8 de cada 10) | PN01848AM, la suma de los seis meses, el 20 de noviembre de 2027. Vale si tres o más de esos meses tienen un ICEN de más de 0,5. Si no, «no se dio el caso» | |
| **Pobreza de 2026** | 0,5 puntos menos; entre 2,2 menos y 1,3 más | INEI, mayo de 2027: la de 2026 menos 25,7 | |
| **Gente que vive donde la comida no da las calorías que necesita, 2027** | 4 puntos más; entre 2 y 6 (8 de cada 10) | INEI, cifra del año, mayo de 2028: la de 2027 menos la de 2026. Vale si la serie PN01383PM sube en 2027 más de 9 % en promedio. Si no, «no se dio el caso» | |

Por qué cambian los rangos:

* **Anchoveta.** El de arriba es el mínimo y el máximo de cinco temporadas: un caso nuevo cae dentro 2 de cada 3 veces. Con esas cinco, 8 de cada 10 pide de 0,33 a 2,4. Solo dos son de abril a setiembre.
* **Pobreza.** Desde 2012 cada punto de crecimiento la baja menos: con 3,0 % la cuenta da 0,5, no 1.
* **Calorías.** El de arriba no tenía rango. El ancho sale de cuánto se mueve esa cifra en los otros 16 años: 1,3 puntos.

## Uno más, el mismo día, firmado por la validación

**La pota para congelar caerá en 2027 al menos 30 % contra 2026: 65 de cada 100.** Lo vio el hilo de los expertos: la pota cae el año que sigue a un El Niño fuerte, no durante.

* **A favor.** Desde 2006, la serie del Banco Central (PM05120AA) cayó más de 30 % solo dos veces: 2016 (−42 %) y 2024 (−74 %), los años que siguieron a 2015 y 2023. En los otros 18, la peor fue −27 % (2009).
* **En contra.** Son dos casos. 1998 no cuenta: la pota ya se había ido en 1996, un año frío (INEI, cuadro 3.15: de 83 a 17 mil toneladas). Después de 1991-92 subió. Y hay una cuota.
* **Lo que añadió la validación, el 1 de enero:**
  * Si se miran todos los años desde 2006 y no solo los dos peores, el calor del año anterior va con la caída (r = −0,64). Sin 2016 y 2024 casi no queda nada (−0,26). Repetido aquí y da igual, con los cambios en logaritmos; en por ciento es −0,32, porque 2025 subió 350 % y pesa más que los demás.
  * La pota también suele bajar después de un año muy alto (r = −0,64), y 2025 fue el récord: 681 mil toneladas. Si cae, no se sabrá cuál de las dos cosas fue.
  * Después de El Niño costero de 2017 no cayó: 26 % más en 2018.
* **Por qué 65.** Dos casos de dos darían cerca de 75. Se baja porque el 30 % se eligió después de ver los datos, y por la cuota.
* **Cómo se lee.** PM05120AA de 2027 contra 2026, en su primera publicación, hacia el 30 de abril de 2028. Sí o no.

La pregunta de todos es la misma: ¿pasó lo que se dijo? El que falle se queda aquí, fallado.
