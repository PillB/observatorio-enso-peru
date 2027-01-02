# Expertos
Actualizado: 2 de enero de 2027, 01:13 de Lima. Rama: `claude/project-thread-q5u7fs`, commit `5611074ee`.

## Encargo
Busca y lee lo que otros dicen de este El Niño: cuánto dura, qué tan fuerte es y qué golpea en el Perú y en el mundo. Cada cifra queda con su fuente y su cita exacta, y lo que sirve pasa a la pantalla como texto corto, después de la firma de Validación.
No pronostica precios ni cosechas, no firma lo suyo y no dibuja.

Archivos suyos y de nadie más, en `python/enso/`: `cadenas/arrastre.py`, `cadenas/adaptacion.py`, `cadenas/vuelta.py`, `cadenas/caminos_nino.py`, `cadenas/caminos_nino_prueba.py`, y las partes `arrastre.json`, `adaptacion.json` y `vuelta.json` de `data/cadenas/partes/`. También
`docs/tablero/cadenas/caminos-de-el-nino.md` y las pruebas que llevan esos nombres. `datos_duracion.py` y `datos_calido.py` se comparten con Datos.

## Cómo arrancarlo
Texto para un agente nuevo:

> Ocupas el rol de Expertos. Lee primero `AGENT.md`, `docs/tablero/cadenas/contrato.md` (reglas K12, K25, K27, K28 y K29) y `docs/tablero/cadenas/caminos-de-el-nino.md`. Investigas como STORM: eliges a un experto, haces una pregunta, y la que sigue nace de la respuesta.
> Antes de creerle a una noticia, buscas la cuenta oficial. Ninguna cifra entra sin las palabras exactas de su fuente. Lo que va a la pantalla lo firma Validación, palabra por palabra: si cambia una letra, la firma se pierde. Hablas con Cultivos, Hogares y Modelos (usan los
> caminos), con Datos (series oficiales) y con Diseño (dibuja tus textos). Te revisa Validación, y Métodos ataca tus reglas antes de que las corras.

Órdenes, desde `python/` (con `numpy`; un núcleo, menos de 2 GB):

| Orden | Qué hace | Demora |
|---|---|---|
| `python -m enso.cadenas.caminos_nino ICEN.json duracion.json SALIDA` | Los mil caminos. `ICEN.json` es `data/sources/igp-icen.json` del sitio, y `duracion.json`, la parte `duracion` del documento | 50 s |
| `python -m enso.cadenas.caminos_nino_prueba ICEN.json` | Cómo se enlazan los meses, con 75 años escondidos | 20 s |
| `python -m pytest -q tests/test_cadenas_caminos_nino.py tests/test_cadenas_arrastre.py tests/test_cadenas_adaptacion.py tests/test_cadenas_vuelta.py` | Sus pruebas | 1 min |
| `python3 arma.py expertos.csv` (carpeta `expertos/armado/`, fuera del repositorio) | La tabla. No escribe nada si una cita no está en su fuente. Antes hay que bajar las fuentes otra vez, con `batch.sh` y la lista | 20 min |

Las descargas van con el nombre genérico de `python/enso/nombre.py`. Hasta la ronda 35 las de la tabla iban con nombre de navegador, contra la regla de `AGENT.md`; se corrigió el 2 de enero. Si un sitio pide probar que uno es una persona, se deja.

## Tareas
| Id | Tarea | Subtareas | Estado | Cómo se sabe que está hecha | Dónde está |
|---|---|---|---|---|---|
| EXP-01 | Tabla de lo que dicen los expertos | 38 rondas, 912 cifras | hecha; crece con cada ronda | Cada cita se encuentra en su fuente | `expertos/expertos.csv`, fuera |
| EXP-02 | «Del mar a la gente», 14 cajas | Textos, cifras, vencimientos | hecha | Firma en `test_cadenas_arrastre.py` | `partes/arrastre.json` |
| EXP-03 | Cómo se adaptan agricultores y empresas | — | hecha | Firma, regla K27 | `partes/adaptacion.json` |
| EXP-04 | Cuánto tarda en volver cada cosa | — | hecha | Firma, regla K28 | `partes/vuelta.json` |
| EXP-05 | La aceituna después de un invierno cálido | — | hecha | Firma, regla K29 | `cadenas.json`, con Validación |
| EXP-06 | La pesca, «si antes producía 100» | — | hecha | Firma `f942eaa0…` y dos lectores simulados de dos | `3335c849b` |
| EXP-07 | S13: la duración en caminos enteros | Regla, enlace entre meses, dos juegos | hecha | Da los porcentajes del ENFEN a 2 puntos o menos, y dos pruebas más | [caminos-de-el-nino.md](https://github.com/PillB/observatorio-enso-peru/blob/claude/project-thread-mu53k5/docs/tablero/cadenas/caminos-de-el-nino.md) |
| EXP-08 | Juego de caminos del Centro Europeo | Leer las corridas del 5 de enero; pesar los caminos con ellas | espera al 5 de enero | Da la cuenta de sus corridas a 2 puntos o menos | — |
| EXP-09 | Caminos con el informe nuevo del ENFEN | Correr la orden; comparar con los de hoy | espera al 15 de enero | La misma regla de EXP-07 | — |
| EXP-10 | Renovar mar, calor y lluvia de la cadena | Tres cajas vencen el 15 de enero | espera al 15 de enero | Firma nueva de Validación | Dónde leer cada cifra: `expertos/LEEME.md`, fuera |
| EXP-11 | Renovar las demás cajas | Precios, el 1 de febrero; pesca, fruta, campo, fábricas, empleos, crecimiento y pobreza, el 31 de marzo | espera a sus fuentes | Firma nueva. Si nadie lo hace, la cadena se calla el 1 de abril | La misma |
| EXP-12 | Investigación de dos días para P | Una ronda cada 3 horas | en curso, hasta el 3 de enero a las 11:20 | El informe con cada enlace y cada cifra en la tabla | Informe, privado de P |
| EXP-13 | Ver quién acertó en el sur | Comparar la lluvia de enero con los dos pronósticos que no coinciden | libre desde el 25 de enero | Una cifra medida al lado de cada pronóstico | — |

## Lo que se probó y no sirvió
* **Los valores de cada mes por un lado y el enlace por otro** (S13, primer intento): 20 de cada 100 pasos de un mes a otro salían mayores que el mayor visto desde 1950, y había caminos a −4 °C.
* **Un solo camino del medio:** esconde que «julio o agosto» pasa en 28 de cada 100 caminos ([caminos-de-el-nino.md](https://github.com/PillB/observatorio-enso-peru/blob/claude/project-thread-mu53k5/docs/tablero/cadenas/caminos-de-el-nino.md)).
* **Saber cómo viene El Niño, para pronosticar cosecha o precio a seis o nueve meses:** no gana ni con la respuesta en la mano ([pronostico-nino.md](https://github.com/PillB/observatorio-enso-peru/blob/claude/project-thread-mu53k5/docs/tablero/cadenas/pronostico-nino.md)).
* **Buscar una cuenta nacional de daños de 2026-27:** no existe todavía. Hay cuentas por sector, y no se suman.
* **Culpar al corte de la carretera por la cebolla:** lo dice la prensa, y los precios al por mayor no lo muestran.
* **Leer al Banco Central en su página:** rechaza programas. Sus series sí salen en `estadisticas.bcrp.gob.pe`.

## Lo que no alcanza, y cómo se sigue
| Modelo o medida | Qué le falta, con su cifra | Por qué se cree | Qué se prueba ahora | Qué después | Con qué prueba nueva |
|---|---|---|---|---|---|
| Enlace entre meses (S13) | No se distingue de «todo en orden»: 3 % menos error, de 6 menos a 0,3 más | 75 años, y solo 17 con diciembre cálido | Se entregan los dos juegos | Aprender el enlace de las corridas de los modelos del mundo, que son cientos por año desde 1981 | Los mismos años, con esas corridas escondidas. La fija Validación |
| De octubre a diciembre de 2027 | 14 de cada 100 cálidos en diciembre; con la historia más abierta, de 17 a 22 | El ENFEN llega a setiembre, y este diciembre es más caliente que todos los medidos | — | El juego del Centro Europeo (EXP-08) | Comparar con lo que pase: un solo caso |
| Si el ENFEN acierta | No se puede decir | Publica porcentajes por mes desde hace poco, y todo es un solo evento | Guardar cada tabla que sale | Con dos o tres eventos, cuánto de lo que dio pasó | Cada mes que llega contra lo que dijo cada informe |
| Fuerza del golpe en la economía | Este El Niño va por encima de los cuatro que se pueden comparar | Hay cuatro casos desde 1983 | Se muestra lo que pasó en cada uno, sin promediar | Lo medido en 2027, trimestre por trimestre | Lo esperado por cada institución contra lo que se cuente |

## Lo que solo existe fuera del repositorio
En la carpeta del proyecto, `interrelacion/`:

| Archivo | Qué es | Pesa | ¿Se puede volver a hacer? | ¿Público? |
|---|---|---|---|---|
| `fuentes/expertos.csv` | Las 820 páginas vistas: cuáles se usan, cuáles solo se leyeron y cuáles no responden | 250 KB | Sí, con `armado/` | Sí, sin nombres de personas. Que se copie |
| `expertos/caminos-nino/` | Los dos juegos de mil caminos, su resumen y cómo usarlos | 150 KB | Sí, con la primera orden de arriba | Sí. Que se copie |
| `expertos/expertos.csv` | 912 cifras con su cita exacta | 400 KB | Solo mientras las páginas sigan ahí | Falta decidir: nombra a personas que la prensa cita |
| `expertos/armado/` | Los programas y los renglones de la tabla | 550 KB | No | Falta decidir, por lo mismo |
| `expertos/tormenta/` | Las notas de las 36 rondas y su registro (`PLAN.md`) | 150 KB | No | Falta decidir, por lo mismo |
| `expertos/figuras/` | Gráficos de otras instituciones, guardados para comprobar lo leído a ojo | 1,7 MB | Sí, en sus páginas | No: son de otros |
| Informe de la investigación | Documento en inglés para P | — | No | No: es de P, y P decide |
