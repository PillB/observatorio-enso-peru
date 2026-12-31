# Cuánto costará y cuánto llegará en las próximas cuatro semanas

**Estado, 31 de diciembre de 2026: diseño escrito antes de poner una sola nota con datos reales.** Lo que cambie después va al final, con su motivo y con
lo que ya se había visto.

## La pregunta

Cada lunes: el precio mayorista y las toneladas que entran a Lima de papa, limón, cebolla, zanahoria y tomate, en cada una de las cuatro semanas que
siguen, con su rango. Se contestan siempre dos cosas:

1. ¿Le gana al mejor pronóstico simple?
2. ¿Sirven de algo los otros indicadores (toneladas, lluvia, caminos, diésel), o basta la historia del precio?

Es un problema de **predicción**. Que un dato ayude a pronosticar no dice que sea la causa: eso va en `efectos.md`.

## Qué se sabe un lunes

* Precio de la semana: media de lunes a sábado de la serie con variedades y pesos fijos. Toneladas: la suma de la semana. Las dos definiciones están
  solo en `python/enso/cadenas/series.py`.
* Se usa lo **publicado antes** de ese lunes. Con los atrasos que hoy se suponen, el precio llega hasta el jueves y las toneladas hasta el miércoles. Las
  semanas de la historia se recortan igual, para que un modelo aprenda con lo mismo que después recibe.
* Se elige con los 104 lunes de 2022 y 2023. Lo que sigue es el examen: el programa no lo lee ni deja pronosticar ahí. Lo abre solo la validación, una vez.

## A quién hay que ganarle

| Regla | Qué dice |
|---|---|
| `ultimo` | Seguirá como la última semana |
| `ultimo-dia` | Seguirá como el último día con precio |
| `estacional` | Lo último, más lo que cambió el año pasado en esas semanas |
| `epoca` | Igual, con el cambio medio de todos los años anteriores |
| `suaviza` | Nivel y tendencia que se van apagando |
| `ets`, `arima` | Elegidos y ajustados de nuevo cada lunes |
| `promedio-4` | La media de `ultimo`, `estacional`, `ets` y `arima` |

`ultimo-dia` está porque una media semanal llega tarde. Con el tipo de cambio, repetir el último día le gana a repetir la última media
([Banco de la Reserva de Australia, 2025](https://www.rba.gov.au/publications/rdp/2025/2025-09/introduction.html)). Sin esa regla, cualquier modelo que lea precios
diarios parecería bueno sin haber aprendido nada.

## Qué se va a probar

La lista queda cerrada aquí. Cada uno se prueba con tres juegos de datos: **P** solo precios; **PI** precios y toneladas; **PIC** además lluvia, caminos y
diésel. Así se sabe qué agrega cada grupo.

| Modelo | Por qué | Cómo se ajusta |
|---|---|---|
| `lineal` | Regresión con penalidad, una por horizonte, con todos los alimentos juntos. Es la vara honesta de lo «multivariado» | La penalidad se elige dentro del pasado de cada lunes |
| `var` | Vector autorregresivo bayesiano: precio y toneladas de los cinco, juntos. El clásico cuando unas series empujan a otras | Los encogimientos usuales de Minnesota; el general, dentro del pasado |
| `arboles` | Árboles con gradiente (LightGBM), un ajuste por cuantil. Ve quiebres y combinaciones, como lluvia **y** camino cerrado | Ajustes fijos desde ahora, prudentes |
| `tabpfn` | Red ya entrenada **solo con datos inventados** (TabPFN 2): no pudo haber visto estos precios | Ninguno |
| `red` | Red pequeña propia, una para todos los alimentos, con tres semillas promediadas | Tamaño fijo; se detiene con el último tramo del pasado |
| `chronos-2`, `tirex-2`, `toto-2`, `timesfm-2.5` | Modelos grandes de series ya entrenados | Ninguno |
| `junta` | Media simple de lo que quede. Es difícil de superar | Ninguno |

**Aprenden de unos noventa alimentos y se les pone nota en cinco.** El mercado mayorista tiene noventa alimentos con precio casi todos los días. Un modelo
común puede ser más complejo que uno por serie sin aprenderse el ruido ([Montero-Manso y Hyndman, 2021](https://arxiv.org/pdf/2008.00444)). Advertencia de los mismos autores: si las series se mueven
juntas, la ventaja teórica se debilita, y aquí se mueven juntas.

**La lluvia, con trampa a favor.** La versión final del satélite (IMERG) sale unos tres meses y medio después, y la rápida de aquellas semanas no está guardada.
Se prueba primero como si la final se hubiera conocido a los dos días. Es una prueba de un solo lado: si ni así ayuda, la lluvia queda descartada para
pronosticar; si ayuda, falta demostrarlo con la versión rápida, y hasta entonces no se publica.

**Los modelos grandes no se pueden elegir con 2022 y 2023**: se entrenaron con datos de esos años. Su nota se escribe con la palabra «contaminado» y no
decide nada. Si uno va al examen, va elegido por estudios ajenos y solo cuenta en los lunes posteriores a su publicación.

**Descartados antes de empezar.** TabPFN 3: su [licencia](https://huggingface.co/Prior-Labs/tabpfn_3) prohíbe el uso en producción. Entrenar una red grande: hay unas 150 semanas al empezar.

## Los rangos

Cada modelo da sus cuantiles. Si el rango de 80 % no contiene entre 75 y 85 % de lo que pasó, se estira o se encoge con sus propios errores anteriores, por
horizonte, sin mirar adelante. Las dos versiones, cruda y ajustada, quedan en el registro.

## Qué espero, escrito antes

* A una semana, 5 a 15 % menos error que `ultimo`, casi todo por usar el último día.
* De dos a cuatro semanas, poco: 0 a 5 %. En precios agrícolas diarios de la India, los modelos entrenados con ellos tuvieron más error absoluto que repetir
  el último precio ([Charan y otros, 2026](https://arxiv.org/pdf/2612.05503)).
* Las toneladas se pronostican mejor que el precio, porque vuelven a su nivel de siempre.
* La lluvia y los caminos agregan poco en el promedio. Si ayudan, será en pocas semanas.

Si sale mucho mejor que esto, lo primero es buscar una fuga de datos del futuro.

## Cuándo entra un modelo

Las reglas son de la validación: 5 % menos pérdida que el mejor simple, un intervalo que no incluye el cero contando todos los que se probaron, y rangos que
aciertan lo que prometen. Van tres finalistas como máximo. **Si ninguno gana, se publica el pronóstico simple con su margen real.**

Además tiene que correr sin tarjeta gráfica, en pocos minutos, una vez por semana. Entre dos que empatan, gana el más simple.

## Lo que se paga con cada decisión

| Decisión | Lo que se paga |
|---|---|
| Cuatro semanas, y no más | No sirve para planear una campaña |
| Pesos de las variedades fijos en 2019–2021 | Si cambia para siempre lo que llega, el índice no lo sigue |
| Completar las toneladas de una semana a medias | Trae casi tanto ruido como el cambio normal de una semana. La alternativa es partir de una semana más vieja |
| Cinco alimentos con nota | Lo que se concluya vale para esos cinco |
| Elegir con dos años | Una crisis cayó ahí: los bloqueos de diciembre de 2022 a marzo de 2023 y el ciclón Yaku. La próxima será distinta |
| Lista cerrada de modelos | Quizá quede fuera uno mejor. A cambio, el ganador no es el más suertudo de cien |

## Cómo se rompería esto, y qué lo evita

* **Un dato del futuro se cuela.** El banco corta por fecha de publicación; una prueba reemplaza por ruido todo lo publicado desde ese lunes y el
  pronóstico tiene que salir idéntico.
* **Se elige por suerte.** Todo lo que recibió nota queda en el registro, también lo que perdió.
* **El modelo calla cuando es difícil.** Se compara solo donde todos respondieron, y cada falla queda escrita con su motivo.
* **La fuente cambia o se atrasa.** Otras columnas, un valor vacío, una fecha imposible o una fila repetida detienen la lectura con un mensaje que dice
  dónde. Una semana atrasada alarga el salto y ensancha el rango.
