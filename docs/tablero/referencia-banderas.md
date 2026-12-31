# Referencia: banderas de variación junto a cada número

**No es para unir.** Es el diseño que preguntó pillb2 en el canal #234, puesto sobre `main` en `cc105ae95` para que se pueda leer, correr y copiar. No siguió las rondas R0 a R8 y no actualizó las pruebas de la tarjeta que cambia.

![Dengue con sus dos banderas](referencia-banderas/enfermedades-oscuro.png)
![Cortes de agua y de luz](referencia-banderas/servicios-claro.png)

Las capturas usan cifras nacionales públicas del CDC, la SUNASS y Osinergmin, leídas el 31 de diciembre. Los demás números salen «s/d» porque a la captura no se le dieron datos.

## La regla

| Caso | Bandera |
|---|---|
| Subió (en todos estos números, subir es peor) | Roja, `▲ 7 %` |
| Bajó | Verde, `▼ 14 %` |
| No se movió nada | Gris, `= 0 %` |
| Se movió menos de 1 % | Con color y un decimal: `▲ 0,2 %`. Nunca gris |
| Se movió y redondea a cero | Con color: «menos de 0,1 %» |
| Antes había cero | `▲ de 0 a 5`: desde cero no hay porcentaje |
| No hay una lectura comparable | Sin caja; dice «Sin bandera» y por qué |

- **Siempre porcentaje, frente a hace una semana**, también si el número grande es de otro periodo. La leyenda lo dice una vez, al pie.
- **Los fallecidos llevan la suya**, aparte de la de los casos.
- Al pasar el puntero, la caja dice las dos cifras y las dos fechas que compara.

## Qué compara cada número

| Número | Compara |
|---|---|
| Dengue, casos y fallecidos | Lo que se sumó en la última semana completa contra la anterior. El total solo puede subir |
| Agua | «Hoy»: cortes en curso contra hace 7 días. En un periodo: los que empezaron en 7 días contra los 7 de antes |
| Luz | Registros de 7 días contra los 7 de antes, sin los que una sola falla repitió |
| Lluvia y ríos | Lugares en rojo contra la lectura de hace una semana. **El documento no la trae**: `conPeriodo` la acepta en `hace7`, y hoy nadie se la pasa |
| Camas | Solo el porcentaje de **ocupación**, también con `hace7`. La caja da el cambio en proporción y la nota, los puntos. No usarla con camas libres: ahí subir es mejor |

Una semana que ya terminó pero todavía se completa solo cuenta si ya superó a la anterior: entonces subió al menos eso, y se dice que puede subir más.

## Dónde está

- `public/assets/js/tablero/semana-antes.js`: la regla entera, sin tocar la página.
- `periodo-temas.js`: una llamada a `conBandera` en `conPeriodo`.
- `temas-vista.js`: la caja (`banderaDe`), su motivo (`sinBandera`) y su explicación. Con bandera no se dibuja la flecha suelta.
- `tablero.css`: las clases `tb-bandera*`, al final. `pantalla1.js`: la leyenda.
- `python/tests/js/tablero-banderas-referencia.test.mjs`: la regla, con números inventados.

## En qué se diferencia de #588 y de los colores de los mapas

| | #588 (`04b6f6691`) | Esta referencia |
|---|---|---|
| Dónde sale la cifra | En la tarjeta, solo en los números que eligió la persona | En los números de siempre de la tabla de arriba |
| Contra qué | Varía: ayer, semana anterior, mismo día de la semana anterior; la dice en cada número | Siempre una semana; la leyenda lo dice una vez |
| Color | Por tamaño del cambio: gris, ámbar o rojo si empeora (`umbrales.js`) | Por dirección: rojo si empeora, aunque sea poco |
| Camas | En puntos | En porcentaje de cambio |
| Forma | Texto junto a la flecha | Caja de color al lado del nombre |
| Pronóstico | Sí | No |

Los colores de los mapas de `claude/project-thread-f71hii` son otra cosa: pintan niveles por departamento. Esto no toca los mapas.

**Lo que habría que resolver antes de usarlo**

1. **El rojo de la bandera y el de `umbrales.js` no dicen lo mismo.** Un alza de 1 % sale roja aquí y gris allá. Las dos reglas juntas confunden: hay que elegir una.
2. **Dos porcentajes distintos para el dengue.** `main` dice +12 %, de la semana al 12 de diciembre; la bandera, +7 %, de la que terminó el 19. Aquí se quitó el primero de la tarjeta.
3. **Lluvia y ríos** necesitan que el robot guarde la lectura de hace siete días, y el documento externo está casi en su límite de tamaño.
4. No se revisó en la sala, en teléfono ni con la letra ampliada. A 1366 × 768 no desborda.
