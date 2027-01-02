# ¿La raya de la lluvia y la papa sembrada se sostiene sin 2022-23 ni 2023-24?

Efectos, 1 de enero de 2027, 21:22 de Lima. Lo pidió Métodos (en la carpeta del proyecto, `revision/quiebres-metodos.md`): estimarla sin esas dos campañas, escribir antes qué sería fallar y decir qué da para ellas.
**Esto se escribió y se subió antes de abrir las hectáreas de las dos.** Lo que salga va en otro archivo, y aquí no se toca nada.

**Pasar no prueba nada. Fallar sí quita.**

## Lo que ya sé, y por eso no cuenta a favor

* 2022-23 fue la campaña más seca y la de menos papa. Lo sabía desde antes de la primera medición.
* **Sin las dos, la raya es la misma:** −4,4 % con 30 % menos lluvia (−7,0 a −1,8; con 99 %, de −7,8 a −0,9). Con las 25 campañas es −4,4 (−7,0 a −1,7). Las cinco preguntas de la siembra conservan su palabra.
  El calor en la papa pasa de −1,4 a −2,6 (−4,7 a −0,3): con la regla de 99 % sigue siendo «no se ve».
* **Entre departamentos de una misma campaña:** sin las dos sale −3,7 (−7,3 a 0,0); con las 25 ya estaba medido, −2,8. Las dos pesan 16 de cada 100 en esa cuenta. Por esa resta **espero que la pregunta 1 falle.** Las rayas de abajo
  las puse antes de caer en la cuenta de la resta, y no las moví.

O sea que esta prueba no está a ciegas. En una raya recta, esconder una campaña y mirar cuánto cambia la raya es casi lo mismo que mirar si la acierta.

## Qué dice la raya, aprendida sin las dos

Solo con el clima de esas campañas, sin sus hectáreas. «Lo suyo» es el nivel y la tendencia de cada departamento.

| | Lluvia antes de sembrar | Lluvia al sembrar | La raya dice, los 13 juntos | Nueve de cada diez campañas caerían |
|---|---|---|---|---|
| 2022-23 | 5 % más | 42 % menos | 2,3 % menos | De 6,7 % menos a 2,1 % más |
| 2023-24 | 1 % menos | 7 % más | 0,2 % más | De 4,2 % menos a 4,6 % más |

Por lugar, 2022-23: Puno −5,2; Apurímac −4,6; Ayacucho y Cusco −4,3; Huancavelica −3,5; La Libertad −0,8; Junín −0,3; Huánuco 0,1; Cajamarca 1,3; Pasco 2,0; Lambayeque 2,3; Amazonas 2,7; Piura 5,0.

Una campaña cualquiera se aparta sola 2,7 %. Por eso el total del país casi no puede decidir, y la pregunta que decide es la primera.

## Las preguntas

**1. ¿Donde llovió menos se informó menos papa que en los otros departamentos?** Las dos campañas juntas. Se compara cada departamento con los demás de la misma campaña: así no cuenta lo que le pasó a todo el país a la vez, como el fertilizante
caro de 2022. La pendiente es cuánto se apartó cada uno por cada punto que decía la raya: 1 es como decía, 0 es nada. Pesa cada uno por sus hectáreas usuales.

| | | Si la raya es cierta | Si la lluvia no hace nada |
|---|---|---|---|
| **Pasa** | Más de 0,5 | 80 de 100 | 24 de 100 |
| **No alcanza** | De 0 a 0,5 | 14 de 100 | 31 de 100 |
| **Falla** | 0 o menos | 5 de 100 | 46 de 100 |

Los porcentajes salen de poner el clima de esas dos campañas encima de pares de las otras 23 (506 pares).
Se repite aprendiendo solo hasta 2021-22, como se habría podido en 2022. Si con una pasa y con la otra falla, «no alcanza».

**2. ¿El total del país cae dentro del rango de la tabla?** Las dos campañas por separado. Falla la que caiga fuera. Por azar cae fuera una de cada diez.

**Los rivales:** «como lo suyo» y «como la campaña anterior». Se informa el error de los tres en cada campaña, departamento por departamento. **No decide nada,** porque ya se sabe lo que sale en las otras 23: 6,13 puntos de error con la lluvia, 6,25 con
«lo suyo» y 6,27 con la anterior. Mejora 2 %, no el 10 % que se le pide a una predicción. **La raya dice qué suele pasar; no sirve para pronosticar una campaña,** pase lo que pase aquí.

## Qué se quita si falla

| Si falla | Qué se hace |
|---|---|
| **1** | «Cuando llueve 30 % menos antes y durante la siembra, la cifra oficial de papa sembrada suele ser 4 % menor» **sale de la página** hasta que Validación firme otra. Como las tres frases van juntas, sale la pieza entera («Qué se sembró en otros años») |
| **2** | La frase queda. Junto a la cifra se escribe cuánto se apartó esa campaña y que la lluvia no lo explica |
| **Ninguna** | Todo queda igual, y nadie puede decir «acertó 2023»: 2022-23 ya se conocía y 2023-24 casi no tuvo sequía |
| **«No alcanza» en la 1** | La frase queda como asociación, y en la documentación se escribe que estas dos campañas no la confirman |

**Otros sospechosos.** En 2022-23 el fertilizante estuvo caro y la cifra es la que informó cada oficina, no lo que midió nadie en el campo.

---

# Lo que salió

Abierto una vez, el 1 de enero de 2027, a las 21:22 de Lima, después de subir lo de arriba (`acb20358a`). Repetido por otro camino, una sola regresión donde cada departamento escondido lleva su propia casilla: las mismas cifras.

| Pregunta | Qué salió | Con la regla |
|---|---|---|
| **1. ¿Donde llovió menos se informó menos que en los otros?** | Pendiente **0,14** (2022-23, 0,04; 2023-24, 0,26). Aprendiendo solo hasta 2021-22, 0,96 | **No alcanza.** Ni falla, como yo esperaba, ni confirma |
| **2. ¿El total cae en su rango? 2022-23** | La raya decía 2,3 % menos, de 6,7 % menos a 2,1 % más. Fue **7,2 % menos** | **Falla** |
| **2. ¿El total cae en su rango? 2023-24** | Decía 0,2 % más, de 4,2 % menos a 4,6 % más. Fue 3,9 % menos | Pasa, cerca del borde |

Error por departamento, en puntos: 2022-23, 5,7 con la lluvia, 7,8 con «lo suyo» y 7,5 con la campaña anterior; 2023-24, 4,5, 4,2 y 4,9. No decide nada.

## Qué quiere decir

* **La raya no depende de esas dos campañas:** sin ellas da lo mismo, −4,4 %. La frase queda como asociación.
* **En la sequía más fuerte de las 25 campañas, la cifra cayó tres veces lo que la raya decía.** De los 7 puntos, con esa lluvia se esperaban unos 2. El resto no siguió a la lluvia: en Huánuco y Pasco la raya no decía ninguna caída, y se informó 11 % menos.
  El fertilizante caro de 2022 es sospechoso; aquí no se midió.
* **Nadie debe leer el 4 % como lo que cae en una sequía.** Es lo que suele acompañar a la lluvia, no el total de un año malo.
* **Por departamento no se puede decir nada.** La frase habla de los 13 juntos.

En hectáreas de los 13 departamentos, sin ninguna cuenta: 315 539 en 2021-22, 293 244 en 2022-23 (7 % menos) y 315 742 en 2024-25. De 2023-24 falta Apurímac; en los otros 12 fueron 283 833, contra 272 341 un año antes y 292 651 dos años antes.

## Qué cambia en la página

Lo que mandaba la regla: junto a la cifra, cuánto se apartó esa campaña y que la lluvia no lo explica. Validación repitió la cuenta con su propio programa (−7,1 % en hectáreas, −2,2 % esperado, −4,5 % la raya sin las dos) y el 2 de enero de 2027 firmó
estas palabras, no las que yo propuse:

> En 2022-23 llovió casi como siempre antes de sembrar y 42 % menos al sembrar. Con una lluvia así la cifra oficial suele bajar 2 %, y ese año bajó 7 %: la lluvia sola no lo explica.

* **Por qué hay que decir cuánto llovió antes.** Arriba dice «30 % menos, 4 %». «42 % menos, 2 %» a secas parece un error. No lo es: 30 % menos es antes y durante la siembra, y en 2022-23 antes de sembrar llovió 5 % más.
* **Por qué no se nombra el fertilizante.** Es un buen sospechoso, pero nadie ha medido cuánto pesa en esos 7 puntos.
