# ¿Cambia la siembra de la campaña siguiente con el calor, la lluvia y el precio?

Hectáreas que informaron las oficinas de agricultura, por departamento, de la campaña 2000-01 a la 2024-25. Lo sembrado, **no lo cosechado**: cuánto se pierde en el campo está en [cultivos.md](cultivos.md).
Programa: `efectos_siembra_panel.py` (la tabla) y `efectos_siembra.py` (la cuenta y las frases). Medido una vez, el 1 de enero de 2027, con la pregunta y la regla escritas antes. Validación llegó a las mismas cinco respuestas con su propio programa; la mayor
diferencia fue de 0,3 puntos.

## Qué salió

| Cuando… | La cifra oficial de lo sembrado cambia | 95 de cada 100 | Campañas y departamentos | Qué se dice |
|---|---|---|---|---|
| Llueve 30 % menos antes y durante la siembra, papa | **−4,4 %** | −7,0 a −1,7 | 25 y 13 | **Asociación** |
| Hace medio grado más de calor, papa | −1,4 % | −3,7 a 1,1 | 25 y 19 | No se ve |
| Hace medio grado más de calor; cebolla, tomate y zanahoria | 2,8 % | −0,2 a 5,8 | 25 y 15 | No se ve |
| La papa valía 50 % más antes de la siembra | 1,7 % | −1,3 a 4,7 | 22 y 19 | No se ve; más o menos lo mismo |
| La cebolla, el tomate y la zanahoria valían 50 % más | 2,4 % | −0,9 a 5,8 | 22 y 15 | No se ve |

La lluvia aguanta todo lo que se le pidió: sin ninguna campaña baja de −4,0 %, sin la más seca (2022-23) da −4,2 %, en las dos mitades va igual (−5,4 y −2,4) y con el año cortado en marzo da −4,0 %.
Comparando solo unos departamentos con otros en la misma campaña queda en −2,8 %.

**Sin 2022-23 ni 2023-24 da lo mismo, −4,4 % (−7,0 a −1,8),** y las cinco respuestas no cambian. Aprendida sin ellas, la raya decía 2,3 % menos papa para 2022-23 y fue 7,2 % menos, tres veces más. Tampoco confirma que se informe menos
justo donde llovió menos. Por eso la página lleva, junto al 4 %, lo que pasó en 2022-23: casi como siempre antes de sembrar, 42 % menos al sembrar, 7 % menos papa que un año antes y 2 % que suele bajar con una lluvia así (`la_mas_seca`). La regla, escrita antes de mirar, y lo que salió: [efectos-siembra-sin-2023.md](efectos-siembra-sin-2023.md).

## Lo que no se puede decir con esto

* **No es lo que sembraron los agricultores, es lo que se informó.** Donde los agricultores dijeron en mayo que sembrarían 10 % más, las oficinas informaron 0,9 % más (−1,1 a 3,0; 89 casos, de 2013 y de 2021 a 2024).
  Puede que no cumplan lo que dicen, o que la oficina repita el número del año anterior. Por eso las frases dicen «la cifra oficial» y nunca «los agricultores sembraron», y un «no se ve» pesa menos de lo que parece.
* **No vale para los valles de Lima o Ica.** La papa es de la sierra. Ninguna de esas campañas tuvo un calor como el de 2026: el índice de la costa (ICEN) llegó a 5,08 en octubre de 2026, y a 2,92 en 2023.
  Por el año corrido de enero a julio, en cambio, 2023 fue más caluroso que 2026 (1,70 contra 1,53).
* **Lo del precio es «casi la misma», por poco.** El signo cambia de la primera mitad a la segunda, y sin las dos campañas que más pesan queda en cero.
* **La lluvia no pasa a «efecto».** Entre departamentos de una misma campaña, su rango deja fuera el cero con 25 campañas y no con 24. Vale lo más débil.
* **El −4,4 % no es lo que cae en una sequía, ni sirve para pronosticar una campaña.** En la más seca cayó 7 %. Escondiendo cada campaña por turno, el error por departamento es de 6,13 puntos con la lluvia y de 6,25 sin ella.
* **El −4,4 % no es un pronóstico de 2026-27 ni de 2027-28.** La pieza va bajo un título en pasado, «Qué se sembró en otros años». En agosto y setiembre de 2026 se informó 15 % menos papa que en las cinco campañas anteriores, y hasta octubre 11 % menos. De las once campañas que se pueden comparar desde 2009,
  ninguna empezó tan bajo; no hay con qué saber si se recupera. En esos dos meses se siembra la quinta parte de la papa del año. Son cifras de la primera publicación, que después suelen subir: las de 2025 subieron 3,6 %.
* **No hay que decir que en El Niño de 1998 se sembró menos.** El libro del INEI da 246 489 hectáreas de papa en 1997-98, 5 % menos que el año anterior, pero esa columna solo cubre de agosto a abril. Hasta abril se siembra
  de 83 a 86 % de la papa: la campaña entera estuvo cerca de 290 000 hectáreas, más que la anterior.

## Cómo se mide

1. **La siembra.** Hectáreas de la campaña, de agosto a julio, contra la mediana del departamento en su fuente, en logaritmos. Entran los departamentos con 500 hectáreas de papa, 100 de cebolla o 50 de tomate o de zanahoria.
   Un salto a más del triple o a menos de la tercera parte se deja en ese tope.
2. **El calor y la lluvia,** en dos ventanas que se suman: de enero a julio, antes de la campaña, y el mes de siembra con el anterior, según cuánto siembra cada departamento en cada mes. El calor, en grados sobre lo usual de 1991
   a 2020. La lluvia, en veces lo usual, y solo donde suele haber 30 mm al mes o más.
3. **El precio en chacra,** la mediana de febrero a julio en soles de 2010, con el calor y lo sembrado un año antes al lado.
4. **La cuenta.** Mínimos cuadrados; cada departamento con su nivel y su tendencia en cada fuente, y con el peso de sus hectáreas usuales.
5. **El rango.** El más ancho de dos: barajar campañas enteras 4 000 veces, sin que salgan de su fuente, y agrupar los errores por campaña. Agrupar solo da de 5 a 8 falsas alarmas de cada 100 donde debería dar una.
6. **La regla.** «Asociación» si el rango de 99 % deja fuera el cero (son cinco preguntas) y el signo no cambia en las dos mitades, sin cada campaña, sin las dos que más pesan, con el año cortado en marzo y en la sierra sola
   (en las verduras, en dos de las tres). A la lluvia se le pide además que sin 2022-23 quede la mitad: ya se sabía que fue la campaña más seca y la de menos papa. El programa nunca dice «efecto»: eso lo firma quien valida.

Los rangos de la tabla son de 95 %. El de la lluvia con 99 % va de −7,8 a −0,9.

## De dónde sale cada archivo

Las series van en la carpeta `datos/` del proyecto, no en el repositorio.

| Archivo | Qué es |
|---|---|
| `siembra-2001-2015.csv.gz`, `precio-chacra-2001-2015.csv.gz` | Boletín mensual del ministerio por departamento, reunido por Crofils, Gallic y Vermandel para [su estudio de 2024](https://3wen.github.io/weather-peru/). Se cotejó con los libros del ministerio: los totales de papa de 2003 a 2012 difieren en 0,3 de 261 mil hectáreas como mucho, y los 20 departamentos de 2010 y 2011 son iguales |
| `siembra-2015-16.csv` | Anuario del ministerio de 2016, campaña entera y sin meses |
| `cultivos-siembras.csv.gz`, `precio-chacra.csv.gz` | Anuarios y publicaciones desde agosto de 2016. Solo se usan las cifras de cierre |
| `clima-*-pisco-alimento.csv.gz`, `clima-umbral-dano.csv` | Lluvia y temperatura del SENAMHI, y las hectáreas de cada provincia en el censo de 2012. Ver [cultivos.md](cultivos.md) |
| `ipc-anual.csv` | Precios al consumidor por año, del Banco Mundial; 2010 = 100 |

La campaña 2015-16 apareció después de medir las otras 24. Antes de abrirla se escribió que la regla no cambiaba, que se publicaría la cifra con 25 y que, si diferían, valía lo más débil. Las cinco respuestas son las mismas con 24 y con 25.
Apurímac 2023-24 no entra: le falta diciembre, uno de sus meses de siembra.

**Mayo y junio de 2015 están mal repartidos en el boletín.** El acumulado de mayo vino incompleto: mayo sale de menos, a veces negativo, y junio de más; la papa no sale negativa y también está mal (11 411 y 23 653 hectáreas; el INEI,
corregidas, 14 565 y 19 678). Aquí la campaña es el acumulado de julio, que está bien. Esos dos meses solo entran al calendario de siembra, que dice cuánto pesa el clima de cada mes. Repartidos como en otros años, las cinco
respuestas son las mismas y ninguna cifra se mueve más de 0,1 puntos. Quien use meses sueltos tiene que juntarlos.

## Qué midieron otros

| Estudio | Qué encontró | Por qué no se contradice |
|---|---|---|
| [Aragón, Oteiza y Rud (2021)](https://doi.org/10.1257/pol.20190316), Perú | Con más calor dañino, los hogares siembran más: 5,5 % por grado | Encuesta a hogares, con más cultivos; aquí un cambio de ese tamaño cabe en el rango de las verduras y no en el de la papa |
| Haile, Kalkuhl y von Braun (2016), el mundo | Con el precio 50 % más alto se siembra de 2 a 18 % más | Son trigo, maíz, arroz y soya; el rango de la papa, hasta 4,7 % más, alcanza el borde bajo |

## Volver a medir

Una vez al año, cuando el ministerio cierra una campaña y hay lluvia y temperatura de esos meses. Desde `python/`:

```
python -m enso.cadenas.efectos_siembra_panel DATOS CARPETA
python -m enso.cadenas.efectos_siembra CARPETA enso/data/cadenas/partes/siembra.json
```

Después hay que alargar `AGOSTO` y `MARZO` en `efectos_siembra_panel.py`, y firmar otra vez las frases si cambió una cifra: la página (K26) rechaza una frase que no dice las de al lado. Si nadie lo hace, la pieza sale sola de la
página al pasar `vence`, el 31 de diciembre de 2027.
