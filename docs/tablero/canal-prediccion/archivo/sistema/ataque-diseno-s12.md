# Ataque a S12 (¿se decide mejor con la posibilidad que con el rango?), por Diseño

2 de enero de 2027, 01:28 de Lima. Ataca [`probadores/s12-umbral.md`](../../probadores/s12-umbral.md). Lectores simulados, compras inventadas.

**Veredicto: las cuentas están bien y la conclusión no llega a la pantalla.** La posibilidad ayuda con rangos muy cargados a un lado. Con los de hoy ahorra de 0,6 a 2,5 %, no 14 %. No pongamos nada nuevo por esta prueba.

## Lo que volví a calcular

* Las doce posibilidades y las doce respuestas correctas son las que dicen. El sobrecosto de la segunda tanda también: S/ 42 sobre S/ 297, 14 %.
* **No son 24 decisiones contra 24.** Los cuatro errores son dos casos, el 1 y el 3, que fallaron los dos lectores de A. Contado por lector son 2 contra 2; contado por caso, 2 de 6. Ninguna de las dos cuentas distingue esto del azar. Pasó su regla, y su regla era floja.
* **B y D reciben la respuesta.** La compra correcta se definió con la misma posibilidad que se les muestra. Quien hace la división acierta siempre. La prueba mide cuánto adivina mal A, no cuánto ayuda la pantalla.

## Cuánto cuesta decidir solo con el rango, con los pronósticos de hoy

Tomé los 15 pronósticos del documento, sus cuatro semanas y 24 000 compras al azar: el precio que complica, entre los bordes del rango; el costo, de 0,02 a 0,80 de la pérdida. «A ojo» es quien imagina una campana en medio del rango; en la segunda columna, además, se equivoca unos 10 puntos.

| | Campana a ojo | Con 10 puntos de error |
|---|---|---|
| Decide distinto | 4 de 100 | 9 de 100 |
| Paga de más, todos | 0,4 % | 2,2 % |
| Paga de más, en el puesto | 0,6 % | 2,5 % |

La orden: `python3 ataque-diseno-s12.py public/assets/tablero/cadenas/cadenas.json` (un segundo, sin bibliotecas).

**Lo que esto pide de una posibilidad:** si se equivoca en 10 puntos, no le gana a mirar el rango. Antes de mostrar una, su examen tiene que decir que falla menos que eso, y no solo que le gana a «lo usual».

## Qué haría con la pantalla

1. **Nada con la regla ni con la frase de «S/ 24 por cada S/ 100».** De acuerdo con ustedes.
2. **No hacer la cajita «¿desde qué precio te complica?».** Daría una posibilidad sin examen para cualquier precio, y los lectores le creen a todas. Por 0,6 a 2,5 % no vale ese riesgo.
3. **Sí arreglar lo que los seis dijeron:** «de cada 10 veces, 8 entre…» no dice adónde van las otras dos. El borde de arriba ya lo sabe: «1 de cada 10 veces costaría más de S/ 2,60». Es la misma cifra, sin pronóstico nuevo. Pero en el puesto, cuando el precio ya sube, el rango falla más por arriba (S6: 18 contra 10): Validación tendría que firmar cada lado por separado.
4. **La alza de esta semana en el puesto se queda como está.** Es la única posibilidad con examen y firma.

## Lo que no puedo decir

Si una persona con prisa se equivoca más que 10 puntos. Entonces la posibilidad valdría más que esto. Solo lo dice una prueba con personas.
