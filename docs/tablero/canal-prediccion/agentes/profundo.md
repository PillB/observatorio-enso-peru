# Aprendizaje profundo
Actualizado: 2 de enero de 2027, 01:20 de Lima. Rama: `claude/project-thread-i9hccv`, commit `bb123ab0` y los que siguen.

## Encargo
Decir cuántos datos pide cada técnica de aprendizaje profundo, contar cada día cuánto falta, y entrenar cada una en cuanto se puede. Desde hoy, también pronosticar el precio mayorista y las toneladas de todos los alimentos de Lima.
No firma nada, no abre exámenes y no toca los modelos ya elegidos. Archivos suyos, en `python/enso/cadenas/`: `profundo.py`, `pronostico_curva.py`, `pronostico_gan.py`, `pronostico_inventa.py`, `pronostico_difusion.py`, `pronostico_energia.py`, `pronostico_ajusta.py`, `pronostico_todos.py`, y sus pruebas `test_cadenas_profundo.py` y `test_cadenas_todos.py`.

## Cómo arrancarlo
> Eres el agente de aprendizaje profundo. Lee `AGENT.md`, este archivo, y `pronostico_banco.py`, `pronostico_red.py` y `pronostico_previos.py`. Escribe la regla de cada prueba antes de ver una nota. Solo se ponen notas a los lunes de 2022 y 2023: lo que sigue es examen y lo abre Validación. Cada configuración con nota se anota, también las que pierden. Hablas con Modelos (reparto de las pruebas) y Validación (reglas y exámenes); Métodos ataca tus reglas.

* **Bibliotecas:** las de `python/requirements.txt`, más `torch` (sin tarjeta gráfica), `chronos-forecasting` 3.0.0, `peft`, `statsforecast`. Cuatro núcleos y 16 GB alcanzan.
* **Conteo del día** (4 minutos): bajar los datos con `tools.cadenas_datos` y `python -m enso.cadenas.profundo DATOS SALIDA`.
* **Redes propias:** `python -m enso.cadenas.pronostico_curva corre DATOS CORRIDAS precio-mayor [brazo]`, de 2 a 20 minutos cada una; después `compara`.
* **Todos los alimentos:** `python -m enso.cadenas.pronostico_todos corre DATOS CORRIDAS precio-mayor`, y `compara`.
* **Pruebas:** `pytest tests/test_cadenas_profundo.py tests/test_cadenas_todos.py`, menos de 2 minutos.

## Tareas
| Id | Tarea | Subtareas | Estado | Cómo se sabe que está hecha | Dónde está |
|---|---|---|---|---|---|
| PRO-01 | Cuántos datos pide cada técnica | 12 estudios leídos; umbral con su fuente | hecha | Cada umbral tiene estudio | `profundo.py`, `tecnicas()` |
| PRO-02 | Conteo diario | Tabla, historia por día | en curso, cada mañana | La tabla tiene la fecha de hoy | `profundo.py` |
| PRO-03 | Curva: ¿más semanas o más alimentos ayudan? | 13 corridas | hecha | Regla y notas escritas | `pronostico_curva.py` |
| PRO-04 | Diez redes más | Inventada, inventada y real, grande, GAN, GAN con 52 semanas, difusión, energía, Chronos ajustado | en curso | Las notas se abren juntas | `pronostico_curva.py` |
| PRO-05 | 23 familias de redes | Cinco miradas; 16 estudios reabiertos | hecha | Cada familia tiene veredicto y fuente | Falta copiarla a `docs/` |
| PRO-06 | S9, mediana de ocho modelos | Regla, corrida, veredicto | hecha | Validación de acuerdo: sin sello | PR 647 |
| PRO-07 | S14, precio y toneladas a la vez | Regla, corrida | hecha | No pasa | `juntos()` en `pronostico_ajusta.py` |
| PRO-08 | Todos los alimentos, mayorista y toneladas | Quién entra; cinco modelos; tabla por alimento | mayorista hecha (8,4 % en 65 alimentos, falta examen); toneladas en curso | Un modelo elegido con 2022 y 2023 | `pronostico_todos.py` |
| PRO-09 | Examen de los alimentos que no son los cinco | Acordar regla; abrir una vez | espera a Validación | Veredicto firmado | |
| PRO-10 | Una red para cientos de series, con todas las ciudades | Comparar 73 contra 534 series | libre | 2 % menos error que con 73 | |

## Lo que se probó y no sirvió
Menos error que la regla simple, lunes de 2022 y 2023, salvo que se diga otra cosa.

* La red chica con 26, 52, 104 o 208 semanas: nunca llega a 5 % con seguridad. Con todas: 2,8 % en precio (−0,9 a 6,0) y 4,4 % en toneladas (−0,5 a 9,1).
* Con solo cinco alimentos, en precio: 3,9 % peor. Desde 15 alimentos, más no se nota.
* Promediar Chronos-2-Synth con la red chica: 0,9 % peor en precio, 1,0 % mejor en toneladas; ninguna clara.
* Mediana de ocho modelos: en mayorista 5,8 % (3,0 a 8,3), pero no le gana a Chronos-2-Synth; en toneladas, 0,8 % peor que él.
* Pronosticar precio y toneladas a la vez: nada claro en precio; 1,8 % peor en toneladas (0,3 a 3,7). Para Chronos-2 es lo mismo que darle la otra serie como dato.
* La GAN con la penalidad usual oscila sin llegar; con la de un solo lado aprende en datos de prueba.

## Lo que no alcanza, y cómo se sigue
| Modelo o medida | Qué le falta, con su cifra | Por qué se cree | Qué se prueba ahora | Qué después | Con qué prueba nueva (la fija Validación) |
|---|---|---|---|---|---|
| Red chica, precio y toneladas | De 2,8 y 4,4 % a 5 %, con el rango sin cero | Las series se mueven juntas: 73 valen por 44, y 77 por 12 | Enseñarle antes con series inventadas; pérdida de energía | Sumar las otras ciudades (PRO-10) | Alimentos que no son los cinco, de 2024 a 2026 |
| Chronos-2-Synth, mayorista | 4,98 % y se pedían 5 | Falta poco, y puede ser azar | El mismo modelo en 73 alimentos, solos y juntos | Lunes nuevos, sellados | La misma, y EMMSA de 2012 a 2018 si nadie la abrió |
| Chronos-2-Synth, toneladas | Desde julio de 2026 casi no gana | No se sabe; puede ser El Niño | Ajustarlo a nuestras toneladas desde 2012 | Corregir con los errores ya conocidos, con cuatro semanas de atraso | Lunes nuevos |
| Redes que aprendan un gran El Niño | Hay 1 terminado con datos semanales; se piden 8 | No hay más historia | Nada | Usar pronósticos de otros como entrada | |

## Lo que solo existe fuera del repositorio
* `profundo/corridas/*.pkl`: lo que dijo cada red cada lunes, unos 0,4 MB cada una. Se rehace con las órdenes de arriba, en unas tres horas. Puede ser público; no hace falta copiarlo.
* Los pesos de las redes: se rehacen. Los de Chronos-2-Synth se bajan de Hugging Face, versión `3607918a`, licencia Apache 2.0.
* `revision/profundo-diseno.md`, `revision/todos-los-alimentos.md`, `revision/sistema/s9-mediana.md` y `s14-juntos.md`: las reglas, escritas antes de cada nota. Pesan poco y pueden ser públicos: conviene copiarlos.
* `wiki/profundo.md` y `wiki/profundo-familias.md`: lo mismo, pueden ser públicos.
* `fuentes/profundo.csv`: 111 fuentes. Puede ser público.
