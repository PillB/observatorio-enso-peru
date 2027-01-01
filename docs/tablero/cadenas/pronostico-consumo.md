# Cuánto costará en el puesto del mercado en las próximas cuatro semanas

**Estado, 1 de enero de 2027: escrito antes de poner una sola nota.** De 2022 en adelante no se miró nada; el diseño sale de las semanas de 2019 a 2021. Lo que salga va al final.

## La pregunta

Cada lunes: el precio al consumidor en Lima de la papa yungay, la cebolla roja, el limón sutil en bolsa, el tomate y la zanahoria, en cada una de las cuatro semanas que siguen, con su rango. Y dos
cifras, siempre las dos:

1. **¿Le gana al mejor pronóstico simple?**
2. **¿Sirve la conexión?** El mismo modelo, con y sin el precio mayorista. La primera puede ser sí y la segunda no: eso diría que el modelo es bueno y que el mayorista sobra.

**Por qué aquí debería servir.** De cada sol que se mueve el mayorista, el puesto cambia 0,80 esa misma semana y cerca de 1,06 a las tres ([efectos.md](efectos.md), E7). Si el mayorista salta un jueves, una
parte todavía no llegó al puesto, y esa parte se puede calcular.

**Por qué podría no servir.** Casi todo pasa la misma semana, y lo que pasa la misma semana no se puede anticipar: para saber el mayorista de la semana que viene habría que pronosticarlo, y eso no lo ha
logrado ninguna regla. De 2019 a 2021, la brecha entre los dos explicaba de 2 a 8 % de lo que cambió el puesto la semana siguiente.

## Qué se sabe un lunes

* El SIEA visita los mercados de consumo lunes, miércoles y viernes. El precio de la semana es la media de esas visitas, y se acierta o no ese.
* El puesto se conoce hasta el viernes y el mayorista hasta el jueves. Son los atrasos supuestos en los archivos, y no son parejos: el mayorista va un día atrás. Va en contra de la conexión, así que no la favorece.
* Las dos series son de **la misma variedad y en soles de ese día** (`PAREJAS` en `efectos_enlaces.py`), no índices.

## Los candidatos

La lista se cierra aquí. Cada uno va dos veces, con y sin el mayorista, y todos con el rango que se corrige cada lunes (`+corrige`, el mismo paso de siempre).

| Modelo | Qué hace | Por qué |
|---|---|---|
| `brecha` | El puesto cierra cada semana una parte de la distancia entre lo que cuesta y lo que costaría con su margen de siempre (26 semanas) sobre el mayorista de hoy. Una sola velocidad para los cinco, en soles, porque el margen es un monto | Es la forma clásica de dos precios que no se separan (corrección de error) |
| `brecha` sin mayorista | Lo mismo, con su propio nivel de 26 semanas y su último cambio | Es el «sin otros» de la primera: se le quitan dos números y nada más |
| `lineal` | Regresión con penalidad que aprende de todos los alimentos con los dos precios | Ve si otra mezcla sirve más que la brecha |
| `var` | Vector autorregresivo bayesiano con los cinco puestos y los cinco mayoristas | El clásico cuando unas series empujan a otras |
| `arboles` | Árboles con gradiente, los mismos ajustes de [pronostico.md](pronostico.md) | Ve quiebres: que un alza grande pase distinto que una chica |
| `junta` | La media de los cuatro, con el mismo peso | Suele ganarle a cualquiera suelto |

**Rivales simples:** `ultimo`, `ultimo-dia`, `reciente`, `estacional`, `epoca`, `suaviza`, `ets`, `arima` y `promedio-4`, con su rango corregido igual.

## Qué cuenta como ganar

* **Pérdida:** la de siete cuantiles, sobre el último precio conocido. Media de los cinco alimentos y las cuatro semanas.
* **Se elige** con los 104 lunes de 2022 y 2023. El examen, del 22 de enero de 2024 en adelante, lo corre la validación una vez.
* **Va al examen** el que tenga 5 % menos pérdida que el mejor simple, con un intervalo de 95 % que deja fuera el cero, y rangos que cumplen: 75 a 85 el de 80 %, 43 a 57 el de 50, 85 a 95 el de 90, y de 70 a 90 por alimento.
  Tres como máximo, los de menos pérdida. **Si ninguno llega, no va ninguno** y en el puesto también queda la regla simple.
* **La conexión sirve** si `brecha` tiene menos pérdida que `brecha` sin mayorista, con un intervalo de 95 % que deja fuera el cero. Ese par se fijó antes. Los otros cuatro se informan y no deciden: con cinco pares,
  alguno gana por azar.

## Qué espero, escrito antes

* `brecha` contra el mejor simple: de 2 a 6 % menos pérdida, más en la primera semana.
* `brecha` contra sí misma sin mayorista: de 3 a 8 %.
* `lineal` cerca de `brecha`. `arboles` y `var`, peor: hay pocas semanas.
* Más ventaja donde el mayorista se mueve más: limón, tomate y zanahoria.

Si sale mucho mejor, lo primero es buscar una fuga de datos del futuro.

## Lo que rechazo, y por qué

* **Pronosticar primero el mayorista y pasar eso al puesto.** Dos pasos suman dos errores, y el mayorista de la semana que viene no le gana a repetir el de hoy.
* **Logaritmos en `brecha`.** Con ellos, 10 % en el mayorista sería siempre el mismo porcentaje en el puesto. Pero si el margen es S/ 1,50 fijo, pesa distinto con el limón a S/ 2 que a S/ 6.
* **Una velocidad por alimento.** Con tres años al empezar, cada una saldría de pocas semanas movidas. Lo que se paga: si el limón va más rápido que la papa, `brecha` no lo ve.
* **Subidas y bajadas aparte.** Efectos buscó la diferencia y no la encontró. Serían dos números más que aprender de lo mismo.
