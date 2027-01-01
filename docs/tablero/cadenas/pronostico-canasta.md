# En qué departamentos subiría más lo básico en las próximas cuatro semanas

**Estado, 1 de enero de 2027: receta escrita antes de poner una sola nota.** Se miraron las semanas de 2019 a 2021 y ninguna de 2022 en adelante.

## La pregunta

Cada lunes, por departamento: cuánto costarán los alimentos básicos en las cuatro semanas que siguen contra las cuatro que terminaron, con su rango, y qué tan probable es que pase de 5 y de 10 %. Son los
cortes de [Alimentos](../alimentos.md): en vigilancia desde 5 %, crítico desde 10 %.

* **Lo básico y sus kilos** son los de esa pantalla: lo que come al menos la mitad de los hogares del departamento, con los kilos de la Enaho 2025 (`canasta-kilos.csv`). Los kilos no cambian.
* **El precio** es el del puesto (SIEA), por semana. Con varias ciudades, la del medio. Entra un alimento si tuvo precio en dos de las cuatro semanas de cada lado, y el departamento si entran 4 de cada 5 básicos.
* **Dieciocho departamentos y el Callao.** Amazonas, Áncash, Cusco, Puno, San Martín y Tumbes no están: la pantalla no tiene su precio de diciembre de 2026 y su archivo no trae sus kilos.

**No es el cambio de un mes del calendario,** que es lo que dice Alimentos. Es de cuatro semanas contra cuatro, para poder decirlo cualquier lunes.

## Lo que se vio de 2019 a 2021

2506 casos. El costo pasó de 5 % en 5,8 de cada 100, y **de 10 % en 4 casos en tres años**. Por eso la probabilidad de 10 % no se puede comprobar: sale, pero se dice con qué se cuenta. Lo que sí se puede
comprobar es el cambio, su rango y la probabilidad de 5 %.

## Los candidatos

| Nombre | Qué dice |
|---|---|
| `nada` | Las cuatro semanas que siguen costarán lo mismo que las cuatro que terminaron |
| `ultimo` | Cada precio se queda donde está hoy. Si la papa subió en la última semana, eso ya es un alza contra el mes |
| `lineal` | Regresión con penalidad, una para todos los departamentos |
| `arboles` | Árboles con gradiente, con los ajustes de [pronostico.md](pronostico.md) |
| `junta` | La media de `ultimo`, `lineal` y `arboles` |

`lineal` y `arboles` miran, de cada departamento: cuánto está hoy sobre su mes, cuánto cambió ese mes contra el anterior y a qué distancia está de su año; lo que suele pasar en esas semanas; y lo mismo
de hoy en la media de los demás departamentos. Van dos veces, **con y sin el precio mayorista de Lima** de cada básico (`-sin-mayorista`).

* Todo se divide entre lo que ese departamento suele moverse. El rango sale de los errores anteriores de todos juntos y se corrige cada lunes, como en los demás (`+corrige`).
* Lunes de 2022 y 2023 para elegir; del 22 de enero de 2024 en adelante, el examen, que corre la validación.

## Qué cuenta como ganar

Lo mismo que en el [precio del puesto](pronostico-consumo.md): 5 % menos pérdida que el mejor simple, con un intervalo de 95 % que deja fuera el cero; el rango de 80 % contiene de 75 a 85 con todos juntos y de 70 a
90 en cada departamento, y los de 50 y 90 cumplen. Si nadie gana, va la regla simple. Además, **la probabilidad de pasar de 5 %** tiene que fallar menos (Brier) que decir siempre la frecuencia de antes.

## Qué espero, escrito antes

* `ultimo` le gana a `nada` por 5 a 15 %: el impulso de la última semana ya dice algo (en 2019 a 2021, de cada punto quedó 0,6).
* `lineal` y `junta`, de 2 a 8 % mejor que `ultimo`, porque aprenden cuánto de ese impulso se queda. `arboles`, igual o peor.
* El mayorista de Lima ayuda poco: la mayor parte pasa la misma semana.
* En la crisis de 2022 y 2023 (bloqueos, lluvias) el rango quedará corto en algunas semanas.
