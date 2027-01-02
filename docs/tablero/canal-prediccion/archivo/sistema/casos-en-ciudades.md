# ¿Hay ocho casos si se miran 26 ciudades y no solo Lima?

Métodos, 2 de enero de 2027, 01:20 de Lima. **Solo fechas de cortes y bloqueos, de 2019 a 2025. No se leyó ningún precio.** Programa: [`casos_en_ciudades.py`](../../simulaciones/metodos/sistema/casos_en_ciudades.py).

Lo que Lima sola no contesta, por falta de casos: si dos problemas juntos pesan más que su suma, y cuánto encarece un corte largo. Se cuentan las semanas en que el problema está en la ruta usual de cada ciudad.
**Casos que pesan:** un paro nacional golpea a muchas ciudades y es un solo caso. Se mide con lo que pone cada episodio, después de quitar lo de cada ciudad y lo de cada semana. Se piden 8.

| Problema en la ruta de la ciudad | Semanas de ciudad | Episodios | **Casos que pesan** | El mayor pone |
|---|---|---|---|---|
| Corte por protesta | 337 | 23 | **8,8** | 25 de 100 |
| Corte por lluvia o derrumbe | 259 | 19 | 5,2 | 34 |
| **Lo mismo, limpio:** en otro departamento y tras seis semanas sin ninguno | 49 | 19 | **8,5** | 26 |
| Bloqueo de dos días o más, y corte por lluvia, en dos semanas | 28 | 9 | 5,9 | 31 |
| Corte por protesta y corte por lluvia, en dos semanas | 24 | 8 | 3,5 | 49 |
| Bloqueo en dos provincias de la ruta | 34 | 8 | 4,3 | 40 |
| **Largo:** bloqueo en tres de cuatro semanas | 40 | 3 | 2,2 | 61 |
| **Largo:** corte por lluvia en tres de cuatro semanas | 82 | 7 | 2,2 | 64 |

## Qué se saca

1. **Dos problemas juntos: las ciudades ayudan y no alcanzan.** De 3 episodios se pasa a 8 o 9, pero pesan de 3,5 a 5,9. Efectos ya probó una forma: sin otra ruta, 1,5 puntos más (0,0 a 3,0), no se ve. No se dibuja un acelerador.
2. **Cortes largos, que son los que duelen: 3 episodios en siete años, y uno pone 61 de 100.** No se contesta con ningún método. Se cuenta caso por caso, como ya se hace con el sur de 2022-23.
3. **Una pregunta que nadie ha hecho y que ahora tiene casos:** si la lluvia o un derrumbe corta la vía en otro departamento, ¿sube más la comida fresca en la ciudad que queda detrás? Con la regla que Efectos ya usó para las protestas hay 19 episodios que pesan 8,5.
   * Se vería desde cerca de 1,9 % (es cuenta: lo que se veía con protestas, 1,4 %, por la raíz de 15,3 entre 8,5). En Colombia, con 1 200 derrumbes, fue de 0,5 a 0,9 %. **Lo más probable es «no se ve»,** y lo que sirve es el tope: «si sube, es menos de tanto».
   * Lo que la puede engañar: la misma lluvia daña el campo y baja la cosecha de toda la región. Por eso manda la comparación con las vecinas que tienen la vía abierta, y no el promedio del país.
   * No contradice lo que Efectos escribió («por lluvia no se intenta»): eso es de los orígenes que mandan a Lima, con 1 a 4 episodios.

**Lo que no se sabe.** Provías no trae las vías en concesión antes de 2023, y eso esconde casos de la costa. Arranca un caso cuando empieza un corte; no dice cuántos días duró.
