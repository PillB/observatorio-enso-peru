# Hogares
Actualizado: 2 de enero de 2027, 01:30 de Lima. Rama: `claude/project-thread-nchogz`, commit `b6ba80d38`.

## Encargo
Decir quién paga cuando la comida sube: cuánto pierde cada hogar, qué deja de comprar y quién gana en el campo. Toma el alza como dada.
**Qué no hace:** no pronostica precios, no mide la economía del país (Macro) y no pone nada en la pantalla.
**Archivos suyos en el repositorio:** `python/enso/cadenas/hogares.py`, `hogares_regiones.py`, `hogares_campo.py`, `python/tools/cadenas_hogares.py`, sus tres pruebas `test_cadenas_hogares*.py` y `docs/tablero/cadenas/hogares.md`.
`datos_hogares.py` es de Datos.

## Cómo arrancarlo
Texto para un agente nuevo:

> Eres el rol de los hogares. Lees primero `AGENT.md`, después `docs/tablero/cadenas/hogares.md` y este archivo; y de la carpeta del proyecto, `interrelacion/revision/hogares-diseno.md` y `hogares-tercer-camino.md`.
> Reglas que costaron caro:
> 1. Antes de estimar, comprueba que el precio sea el que pagan las familias. El primer modelo se botó por no hacerlo.
> 2. El rango sale de la misma prueba que el p (los mapas de otros años). Los bloques de tres meses lo dejan 2,27 veces más angosto.
> 3. Si simulas qué tan bueno es un examen, el ruido tiene que ser tan duro como el verdadero. Con uno blando, el nuestro «aprobaba» 90 de 100; con el verdadero, de 10 a 16.
> 4. Escribe la regla y súbela antes de mirar los kilos.
> 5. Las filas de la Enaho no salen de tu máquina: solo totales.
> 6. **La Enaho 2025 y los trimestres de 2026 están cerrados.** Solo Validación los abre. El programa se niega sin `--validacion`: no lo pongas.

**Con quién habla:** Métodos ataca cada diseño antes de correrlo, Validación repite y firma, Dirección une la rama. Con Cultivos comparte S11, y con Macro, el total del país.

**Órdenes**, desde `python/` (Python 3.13, numpy 2.5.3, pandas 3.0.5, scipy 1.18.1; unos 3 GB de disco y 4 de memoria). La primera vez baja la Enaho del INEI.

* `python -m tools.cadenas_hogares numero --crudo /tmp/enaho --ano 2024`: la pérdida por quinto. 20 segundos.
* `… campo --crudo /tmp/enaho --ano 2024`: quién gana en el campo. 30 segundos.
* `… chacra --crudo /tmp/enaho --precios siea-precio-ciudad.csv.gz --chacra precio-chacra.csv.gz`: cuánto sube la chacra. Un minuto.
* `… pasos` y `… regiones`, con `--crudo` y `--precios`: el segundo modelo. Un minuto y medio cada una.
* `python -m pytest -q tests/test_cadenas_hogares.py tests/test_cadenas_hogares_regiones.py tests/test_cadenas_hogares_campo.py`: 66 pruebas, medio minuto.

## Tareas
| Id | Tarea | Subtareas | Estado | Cómo se sabe que está hecha | Dónde está |
|---|---|---|---|---|---|
| HOG-01 | Cuánto quita un alza de 10 %, por quinto | — | hecha, firmada | Validación: 5,7 y 3,9 de cada 100 soles | `docs/tablero/cadenas/hogares.md` |
| HOG-02 | Primer modelo: kilos contra el precio de cada ciudad | — | hecha: descartado | El precio no es el que pagan | lo mismo |
| HOG-03 | ¿Falla el SIEA o lo que dicen las familias? | Mitades, cotizaciones, índice del INEI | hecha, repetida por Validación | Los dos, de manera distinta | lo mismo |
| HOG-04 | Segundo modelo: un alimento contra los otros, por región | Rango por mapas; fuerza del examen | hecha: en el borde, fuera de la pantalla | p = 0,022; rango de 0,4 a 3,5 | lo mismo |
| HOG-05 | Quién gana y quién pierde en el campo | — | hecha, firmada como cuenta | Cerca de 1 de cada 5 vende más de lo que compra | lo mismo |
| HOG-06 | S11: del calor de noche a lo que paga una casa | Eslabones 1 a 3 con Cultivos | espera a Cultivos | Una tabla de anchos revisada | `interrelacion/revision/sistema/s11-calor-a-bolsillo.md` |
| HOG-07 | Tercer camino: once años que nadie abrió, 2005 a 2015 | Códigos; paso; simulación; un número | espera a Métodos y a Validación | La regla fijada antes de abrir un kilo | `interrelacion/revision/hogares-tercer-camino.md` |
| HOG-08 | Sección del informe de cierre | — | hecha; espera al informe | Solo cifras firmadas, o marcadas | `interrelacion/revision/hogares-cierre.md` |
| HOG-09 | Jornales del campo cuando sube la comida | — | libre | Se sabe si ablandan la pérdida | — |

## Lo que se probó y no sirvió
* Kilos contra el precio de cada ciudad y mes: cero en los ocho alimentos, porque ese precio casi no sigue a lo pagado (de 0,04 a 0,29 por cada 1).
* Lo pagado entre los kilos como precio: mezcla la calidad, y los kilos mal dichos inventan una respuesta.
* Dividir ciudades entre muchas y pocas cotizaciones: no arregla el precio.
* Examinar con 2025 solo: pasaría de 10 a 16 de cada 100 veces aunque la respuesta sea cierta. Con nueve meses de 2026, 22.
* «Ningún cultivo llega a 1,9 veces»: retirado. La papa puede.
* Un total del país en soles: 11 mil millones con la encuesta y 27 con las cuentas nacionales. No sabemos por qué la base es el doble.

## Lo que no alcanza, y cómo se sigue
| Modelo o medida | Qué le falta, con su cifra | Por qué se cree | Qué se prueba ahora | Qué después | Con qué prueba nueva (la fija Validación) |
|---|---|---|---|---|---|
| Cuánto menos se compra de un alimento que sube | El rango va de 0,4 a 3,5 %. Solo vería con seguridad 2 % o más | Tres años son pocos, y la región se mueve junta | HOG-07: 2005 a 2015 con el precio en chacra, sin abrir kilos todavía | 2019, 2021 y 2025 juntos, si la simulación dice que alcanza | Por fijar. Propuesta: un solo número, una vez |
| Qué se compra en su lugar | No hay respuesta | Los pares de alimentos piden más datos que la respuesta propia | Nada hasta HOG-07 | Un sistema de demanda con los alimentos que pasen | Por fijar |
| Quién pierde en el campo | No ve jornales; la chacra sube entre 1,1 y 1,6 veces lo de la tienda | Solo cinco años de las dos series | HOG-09 | Precio en chacra de 2001 a 2015 | Por fijar |
| S11, del calor al bolsillo | La cadena no explica el precio de la papa: +89 % en 2022 con 2 % menos toneladas | Lo que llega a Lima no es lo que más mueve ese precio | Nada: la cifra no se usa | Qué movió la papa en 2022 y 2026 (con Efectos) | Por fijar |

## Lo que solo existe fuera del repositorio
Todo en `interrelacion/`, de la carpeta del proyecto. Son solo totales y programas, sin filas de la encuesta: **pueden ser públicos**, y suman menos de 1 MB. Que se copien.

* `simulaciones/hogares/`, 15 programas pequeños. Leen archivos intermedios que se hacen de nuevo con la Enaho; los del 0 al 10 tienen rutas de `/tmp`.
* `revision/hogares-diseno.md`, `hogares-revision-metodos.md` (de Métodos), `hogares-cierre.md`, `hogares-tercer-camino.md`, `sistema/s11-calor-a-bolsillo.md`, `wiki/hogares.md` y `fuentes/hogares.csv`.
* **No se copia:** la Enaho. Se baja otra vez del INEI con las órdenes de arriba.
