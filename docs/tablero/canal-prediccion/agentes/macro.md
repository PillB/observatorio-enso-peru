# Macro
Actualizado: 2 de enero de 2027, 01:35 de Lima. Rama: `claude/project-thread-jgsdot`, commit `07aa8135`.

## Encargo
Medir qué le hace El Niño a la economía del país (PBI, campo, pesca, industria, precio de la comida) y probar los métodos de la econometría para pronosticarla. No pronostica precios de la semana (Modelos), ni lo que pierde una familia (Hogares). Ninguna cifra suya va a una pantalla.
Son suyos: `python/enso/cadenas/macro_*.py`, `mercados_juntos.py`, `mar_precio.py`, `sistema_mercados.py`, `python/tools/cadenas_sistema.py`, `python/tools/cadenas_macro*.py`, sus pruebas y [`docs/tablero/cadenas/macro.md`](https://github.com/PillB/observatorio-enso-peru/blob/claude/project-thread-jgsdot/docs/tablero/cadenas/macro.md).

## Cómo arrancarlo
«Eres el economista del país. Lee `AGENT.md`, `docs/tablero/cadenas/macro.md` y `metodos.md`. Escribe la regla y sube el código antes de mirar una cifra. Antes de medir, di qué tamaño de daño alcanzarías a ver. Métodos ataca la regla, Validación repite la cuenta con otro programa y firma, y la dirección une tu rama. “No se ve” nunca es “no hace daño”».

Desde `python/`, con numpy; las descargas son del Banco Central, el IGP y el INEI:

| Orden | Qué hace | Demora |
|---|---|---|
| `python -m tools.cadenas_macro baja CARPETA icen.txt`, y luego `potencia`, `vecino`, `efecto`, `elige` | Efecto, qué se vería y pronóstico | 1 minuto |
| `python -m tools.cadenas_macro_anual baja CARPETA`, y luego `potencia`, `danios` | Años desde 1952 y lo que se rompió | 1 minuto |
| `python -m tools.cadenas_macro_concurso corre CARPETA SALIDA MODELO`, con `numpy`, `bosque`, `chronos-sint` y `tabpfn`, y luego `juzga` | Nueve modelos más nuevos | 15 segundos, 4 minutos, 1 minuto y 35 minutos, con 4 procesadores |
| `python -m tools.cadenas_sistema baja CARPETA precios-del-mundo.xlsx`, y luego `corre`, `juzga` | Combustible, luz y comida en un sistema. Con `OMP_NUM_THREADS=1`: sin eso tarda cien veces más | 20 segundos |
| `python -m enso.cadenas.mercados_juntos CARPETA SALIDA.csv` | Un mercado contra varios | 10 segundos |
| `python -m enso.cadenas.mar_precio CARPETA MACRO-MENSUAL.csv SALIDA.csv` | El mar y el precio a seis meses | 10 segundos |

El concurso pide además scikit-learn 1.10, torch 2.16 (sin tarjeta gráfica), chronos-forecasting 3.0 y tabpfn 10.5: cerca de 2 GB con los pesos. Cabe en 15 GB de memoria.

## Tareas
| Id | Tarea | Subtareas | Estado | Cómo se sabe que está hecha | Dónde está |
|---|---|---|---|---|---|
| MAC-01 | Efecto de El Niño en la economía | Regla, potencia, 12 versiones, pandemia | hecha | Firmada por Validación, para documentos | `macro.md` |
| MAC-02 | Insumo y producto | 1998, 2023 y 2026 | hecha | Firmada | `macro.md` |
| MAC-03 | El Niño de antes de 1994 | Años desde 1952 | hecha, parada por potencia | Firmada | `macro.md` |
| MAC-04 | Lo que se rompió | 1997-98, 2017 y 2023 | hecha | Firmada | `macro.md` |
| MAC-05 | Leer lo nuevo en pronóstico económico | Cuatro miradas, 80 fuentes | hecha | Lista en `fuentes/macro.csv` | documento de P |
| MAC-06 | Nueve modelos más nuevos | Regla, ataque de Métodos, corrida | hecha: pasa `media`, justo en el corte; espera a Validación | Validación la repite | `macro.md` |
| MAC-07 | Mercados juntos | 60 alimentos, 2019 a 2025 | hecha, espera a Validación | Validación la repite | `macro.md` |
| MAC-08 | S10, el mar y el precio a seis meses | Cinco alimentos en chacra | hecha, no pasa; espera a Validación | Validación la repite | `macro.md` |
| MAC-09 | Guardar cada mes lo que el Banco Central dice ese día | Un archivo por mes, sin corregir después | libre | Seis meses guardados | nuevo |
| MAC-10 | Pronóstico sellado cada mes de PBI, campo y comida | La regla simple y `media`, lado a lado | libre, espera a Validación | Primer sello con su huella | nuevo |
| MAC-11 | Otros países con El Niño | Ecuador, Colombia, Chile: PBI y comida de cada mes | libre | Cuántos episodios nuevos suma y qué tamaño se vería, antes de medir | nuevo |
| MAC-12 | Escenarios de varios mercados | Oferta prestada de estudios, en rango | libre | Validación firma que dice «qué cabe», no «qué pasará» | nuevo |
| MAC-13 | Sistema de ecuaciones de combustible, luz y comida | Regla, VAR, VECM, corrida | hecha: pasan la mitad del sistema y el VECM; espera a Validación | Validación la repite | `macro.md` |
| MAC-14 | Repetir MAC-13 contra el arrastre, que es más fuerte | Regla nueva de Validación, y 2017 a 2026 una sola vez | bloqueada por Validación | Examen abierto o meses sellados | `macro-diseno.md`, sección 26 |
| MAC-15 | Cuentas de «y si el petróleo sube» | Comparar la cadena con la medida directa | libre | Las dos dan lo mismo | nuevo |

## Lo que se probó y no sirvió
* Dos figuras de daño con 71 historias y un corte de 0,010: nunca podía decir «se ve». Lo halló Métodos.
* El VAR para medir el efecto: con cuatro casos manda su punto de partida.
* Años desde 1952: un daño del tamaño oficial se ve de 4 a 12 veces de 100.
* El mar dentro del VAR: PBI 2,7 %, campo −0,1 y comida −1,0 contra el mismo VAR sin él; todos cruzan el cero.
* Mercados enlazados: 0,2 a 0,3 % mejor que uno solo, se pedía 5.
* Elasticidad publicada de −0,93 para pasar de toneladas a precio: casi el doble de error que la sola estación.
* El mar y el precio en chacra a seis meses: uno de cinco alimentos, se pedían tres.
* Sortear bloques de un año con pronósticos que se enciman doce meses: un ganador falso de 24 a 35 veces de 100.
* Nueve modelos nuevos para PBI, campo y comida: ocho no ganan solos. Chronos-2, 0,6 %; bosque, −2,0; TabPFN, −16,0. El promedio sí: 8,3 %, p 0,031.
* Unir combustible, luz y comida: 0,1 punto más que las mismas ecuaciones sin enlaces. El VAR bayesiano, −2,2 %.

## Lo que no alcanza, y cómo se sigue
| Modelo o medida | Qué le falta, con su cifra | Por qué se cree | Qué se prueba ahora | Qué después | Con qué prueba nueva (la fija Validación) |
|---|---|---|---|---|---|
| Efecto de El Niño en el PBI | Un daño del tamaño oficial, medio punto por grado, se vería de 0 a 9 veces de 100 | Cuatro El Niño fuertes desde 1994 | Nada: repetir la misma cuenta es elegir el azar | Otros países (MAC-11), o el daño por departamento y trimestre: más lugares por evento | Propuesta: eventos de otros países, que nadie ha mirado aquí |
| Pronóstico de PBI y campo | Nadie supera a la autorregresión con lo que se pedía | Doce años de prueba y cifras ya corregidas | `media` gana 12,6 % en PBI y 3,8 en campo, de 2005 a 2016; en 2013-16 ya no | Guardar las cifras de cada mes (MAC-09) y sellar (MAC-10) | Propuesta: sellos mensuales desde enero de 2027. Para ver un 20 % hacen falta unos doce años así; a un mes de distancia, menos |
| Precio de la comida del país | El VAR promete 8 % (−0,4 a 14) contra la mejor regla | El rango toca el cero | `media` y `estable`, en el mismo concurso | Un solo finalista al examen de 2017 a 2026 | El examen cerrado, si Validación decide abrirlo para la comida sola |
| El mar y el precio a seis meses | 5,9 % en limón, 4,8 en tomate, 4,6 en camote; p de 0,22 | El mar llega por la lluvia y el calor de cada valle | Nada sobre estas mismas cosechas | La lluvia de cada valle en lugar del mar, con una sola señal escrita antes | Propuesta: la cosecha de 2027, sellada en enero, y alimentos que no se usaron |
| Mercados enlazados | 0,3 %, se pedía 5 | Lo que llega de los otros se mueve poco, y el precio también mueve lo que llega | Nada | Causa de afuera: un cierre de vía que toque a un solo alimento | Propuesta: los cierres con fecha de 2027 |
| Sistema y VECM, combustible y comida | Pasan contra la autorregresión (14,1 y 20,2 %), pero contra el arrastre quedan en 5,3 y 12,2, p de 0,13 y 0,05 | A tres meses, nueve de los doce meses ya se conocen: la regla simple era floja | Nada: 2005-2016 ya se miró | Examen de 2017 a 2026 o sellos de cada mes | Propuesta: el arrastre como rival |

## Lo que solo existe fuera del repositorio
* `datos/macro/*.csv`: salidas y series, 1,5 MB; se rehacen con las órdenes de arriba. Son datos públicos. El mayor es `macro-panel.csv` (`panel`, 5 minutos). Los demás pesan poco y se pueden copiar.
* `datos/macro/macro-danios-fuentes.csv`: cifras copiadas a mano, con su enlace. **No se rehace con una orden:** copiar.
* `revision/macro-diseno.md` y `revision/macro-storm/`: reglas, ataques y lecturas, 150 KB. Pueden ser públicos.
* `datos/macro/concurso/`: los pronósticos de los nueve modelos, 1,3 MB. Se rehacen en 40 minutos.
