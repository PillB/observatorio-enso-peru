# ¿Cuánto puede durar este El Niño? En mil caminos enteros

**Para qué.** El ENFEN dice, mes por mes y hasta setiembre, cuánto le da a cada intensidad. No dice qué mes sigue a cuál. Lo que se sembró en marzo se encuentra con el mar de junio, y por eso un modelo de cosechas o de precios necesita el camino
entero. Aquí están, en °C sobre lo usual (índice ICEN), de enero a diciembre de 2027. **No van a la pantalla.**

**Los tres caminos de la pantalla (1998, 1983 y «largo») son ejemplos y no el rango.** No llevan una probabilidad.

El programa es `python/enso/cadenas/caminos_nino.py` y la prueba, `caminos_nino_prueba.py`. Salen dos archivos, `caminos-nino-2027-enlazados.csv` y `caminos-nino-2027-en-orden.csv`: un renglón por camino, con su número, y doce columnas. Los primeros 200
también cumplen solos.

## Qué dicen

De cada 100 caminos, los que siguen cálidos (más de 0,5 °C) ese mes:

| | May | Jun | Jul | Ago | Set | Oct* | Nov* | Dic* |
|---|---|---|---|---|---|---|---|---|
| Cálido | 96 | 81 | 66 | 49 | 38 | 31 | 27 | 14 |
| Sin haberse enfriado antes | 96 | 81 | 66 | 49 | 38 | 31 | 26 | 14 |

\* De octubre a diciembre **no habla el ENFEN**: es cuenta nuestra, con lo que hizo el índice otros años después de un setiembre como ese.

* **«Entre julio y agosto» es el centro, no lo que va a pasar casi seguro.** Con los porcentajes del mismo ENFEN, el último mes cálido es julio o agosto en 28 de cada 100 caminos; antes, en 34; después, en 38.
* **Casi nunca vuelve.** El calor que llega a setiembre es el que no se fue: solo 3 de cada 1 000 caminos se enfrían y se calientan otra vez antes de octubre. Con los meses sueltos serían casi la mitad.
* **Todo 2027 cálido: 14 de cada 100.** Fuerte todavía en diciembre: 1 de cada 100. Con la historia más abierta (de 1,25 a 2,5 veces), lo cálido en diciembre sube a entre 17 y 22.
* **Otros dan más.** El IGP resume cuatro modelos que llegan a la primavera, y dos siguen cálidos. En el pronóstico de un año del Centro Europeo (1 de noviembre), 9 de 15 corridas siguen cálidas en noviembre. Estos caminos creen en la tabla del ENFEN y no
  en esos modelos. El Centro Europeo publica el 5 de enero: con ese se hace otro juego.

## La regla, escrita antes de correr

1. **Los porcentajes:** cada intensidad, de enero a setiembre, a 2 puntos o menos de los del ENFEN, con los 1 000 y con los primeros 200. *Sale por construcción: revisa el programa y no la idea.*
2. **El enlace entre meses:** con cada año de 1951 a 2025 escondido, el error de «cuántos meses de enero a setiembre fueron cálidos» (CRPS) tiene que ser menor con los meses enlazados que con los meses sueltos, y el rango de la diferencia no puede tocar el cero.
   También se compara con «todo en orden», donde el camino más caliente lo es todos los meses.
3. **Los pasos:** de cada 100 cambios de un mes al siguiente, a lo más 1 puede ser mayor que el mayor visto en el índice desde 1950 (1,06 °C).

Se detiene si la 2 falla contra los meses sueltos.

## Cómo salió

1. **Pasa.** A 0,1 puntos con 1 000 y a 0,5 con 200.
2. **Pasa, y queda un empate.**

   | Años | Enlazados contra sueltos | En orden contra sueltos | Enlazados contra en orden |
   |---|---|---|---|
   | Los 75 | 22 % menos error (de 16 a 28) | 20 % menos (de 11 a 28) | 3 % menos (de 6 menos a 0,3 más) |
   | Los 17 con diciembre cálido | 27 % menos (de 20 a 35) | 28 % menos (de 17 a 39) | 2 % más (de 4 menos a 7 más) |

   Los enlazados y los que van en orden no se distinguen, y por eso van los dos. Si un resultado cambia entre uno y otro, ese resultado no se sabe.
3. **Pasa, raspando:** 0,99 de cada 100. **La tabla del ENFEN obliga a 0,75, con cualquier camino** (programación lineal sobre todos los caminos posibles): pone a 9 de cada 100 en frío en junio, y un mes antes solo 4 estaban por debajo de lo cálido. Cinco caminos de cada
   100 tienen que caer en un mes más de lo que se ha visto caer.

## Lo que no dice

* **Si los porcentajes del ENFEN son buenos.** Con un solo evento no se puede saber.
* **Cuánto más de 3,5 °C.** El ENFEN no lo da. Aquí lo pone la historia, con un tope de 6,5.
* **Que la historia alcance.** En octubre el índice iba en 5,08, más que en todos los diciembres desde 1950: el más caliente, el de 1997, marcó 4,06. Cómo se enfría un mar así no se ha visto.

## Para usarlo

* **Camino por camino.** Se corre el modelo una vez con cada uno y se mira el conjunto al final. Con el valor del medio se pierde lo que se vino a buscar.
* **El número de un camino es el mismo todo el año**, y el mismo para la cosecha, las toneladas y el precio.
* **Con los dos juegos.**
* **No dice que El Niño ayude a pronosticar.** Seis o nueve meses antes, ni sabiendo cómo venía se pudo decir la cosecha o el precio mejor que con lo usual ([pronostico-nino.md](pronostico-nino.md)). Los caminos sirven para un «si pasa esto», no para mejorar un pronóstico.
* **Con cada informe del ENFEN se vuelve a correr.** El que sigue sale el 15 de enero.
