# 2026-12-30 · Umbrales de nivel y de cambio para cada indicador

Pedido del equipo: umbrales de bajo, medio y alto para cada indicador, y de cuánto cambio es medio o alto, para pintar la
flecha en gris, ámbar o rojo; con la misma investigación del Chira (historia, fuentes expertas y estadística si no hay más), en el Tablero y como
sugerencia en gris en la página de los expertos, con el sustento al pie. El método, en [umbrales](../tablero/umbrales/README.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Lo que toca: 134 fichas y 83 medidas del Tablero; los cortes del semáforo ya mezclan cantidad y crecimiento; la página guarda decisiones que no se pueden perder; otros hilos la editan | `test_la_sugerencia_va_en_gris_y_se_escribe_encima_sin_tocar_los_cortes_guardados` |
| R1 | Meta: ningún indicador sin umbral ni sustento, y cada corte dice para qué plazo vale | `tablero-umbrales-propuestos.test.mjs` |
| R2 | Quince fuentes leídas. Las que no abrieron no se citan; el README las nombra | Sin prueba: es lectura |
| R3 | Rutas, abajo | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | La cuenta en `docs/tablero/umbrales/`; `umbrales.js` y `umbrales-vista.js` en el Tablero; un bloque que se inserta en la página | `test_tablero_umbrales_propuestos.py` |
| R6 | 20 mutaciones escritas a mano. Una sobrevivía: contar el año en curso entre los años con que se compara; se arregló la prueba y ahora falla con todas | `tablero-umbrales-propuestos.test.mjs` |
| R7 | Si el sustento no llega, la ventana lo dice y los números quedan. Si la base de la página no responde, lo escrito queda en el navegador y se puede exportar | `tablero-umbrales-propuestos.test.mjs` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Un mismo porcentaje para todos (10 % y 25 %) | Las camas casi no cambian 2 % en una semana y las lluvias se duplican: uno no saldría nunca y la otra, siempre |
| Desviaciones estándar, como el método ALPS | Pide series largas y sin sesgo. Aquí hay epidemias y ceros: una sola semana mueve la desviación |
| **Fuente oficial o publicada y, si no hay, percentiles de la propia historia** | Elegida. Se explica en una frase y se puede comprobar |

1. Una epidemia larga vuelve «normal» lo grave: en un año, el dengue subió más de 279 % 1 de cada 4 veces. Fixed: tope, duplicarse siempre es alto
   (`tablero-umbrales-propuestos.test.mjs`).
2. Un corte de una semana aplicado a un total del año daría alto siempre. Fixed: cada umbral dice su periodo y, si mira otra cosa que el número en pantalla, la ventana no dice en qué nivel está.
3. Dos colores se contradirían en una tarjeta: semáforo verde y flecha roja. Trade-off T817.
4. Con pocos casos, de 1 a 2 sería rojo. Fixed: se compara contra un mínimo.
5. El texto podría quedarse con números viejos. Fixed: se escribe con los de la cuenta, y una prueba compara lo escrito con lo que sale.
6. El COEN del Tablero trae menos reportes que el catálogo con que se calcularon los daños. Trade-off T813.
7. En ríos, quebradas y lluvia la flecha comparaba los lugares de más contra otra cosa: la lectura de una estación o el total de avisos. Lo vio la revisión de otro
   agente. Fixed: se comparan con los lugares que ya estaban en naranja o rojo (`tablero-umbrales-propuestos.test.mjs`).
8. Nadie del equipo los revisó. Gap: para eso va la página a los expertos.

| N.º | Decisión | Lo que se paga |
|---|---|---|
| T817 | El color de la flecha y el del semáforo son dos preguntas distintas y pueden no coincidir | Hay que leer que la flecha dice cuánto cambió y el semáforo, qué tan grave está |
| T818 | Se propuso gris también para mejoras; el 31 de diciembre el propietario pidió conservar verde para mejoras | El color de mejora no significa ausencia de riesgo: el semáforo mantiene su nivel y la flecha describe el cambio |
| T812 | Los percentiles miran toda la historia, sin quitar la estación | En plena temporada, un nivel de lluvia o de dengue sale alto más seguido |
| T813 | Los daños por semana se calculan con el catálogo, que reúne más reportes que el COEN | El nivel de esos daños puede quedar uno por debajo |
| T814 | Las casillas de la página guardan solas al escribir, sin botón | Un número a medio escribir queda guardado hasta que se corrige; si es imposible, se avisa y no se comparte |
| T815 | El sustento se baja al abrir un indicador y no con la página | Sin conexión, la ventana muestra los números sin su explicación |
| T816 | La página entera no va en `main`: pesa casi 9 MB con sus capturas. Van sus series y una muestra para las pruebas | Hay que volver a poner el bloque cada vez que la página cambia |

## La revisión separada

No reviewed by EPI, HYD ni UXA: quien escribió el código no puede revisarlo.
