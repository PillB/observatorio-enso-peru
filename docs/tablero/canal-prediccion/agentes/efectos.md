# Efectos
Actualizado: 2 de enero de 2027, 01:20 de Lima. Rama: `claude/project-thread-m52qap`, commit `9d207794a`.

## Encargo
Decir **cuánto mueve un eslabón al siguiente** en la cadena clima → vía y diésel → lo que llega → precio, con su rango, y decir «no se ve» cuando los datos no alcanzan. Son los modelos
de tipo beta: explican, no pronostican. **No hace** pronósticos (Modelos, Aprendizaje profundo), ni dibuja (Diseño), ni firma: la palabra «efecto» solo la da Validación.

Archivos suyos:
* `python/enso/cadenas/efectos*.py`, `flete.py`, `precio_quieto.py`, `python/tools/cadenas_caso_sur.py` y sus pruebas `test_cadenas_efectos*.py`, `test_cadenas_caso_sur.py`.
* `python/enso/data/cadenas/partes/`: `efectos.json`, `bloqueos.json`, `siembra.json`. La firma está en `firma-efectos.json`, que **solo cambia Validación**.
* `public/assets/js/tablero/cadenas/reglas-siembra.js` y la regla K19 (cierres por protesta) y K26 (siembra) de `docs/tablero/cadenas/contrato.md`.
* `docs/tablero/cadenas/`: `efectos.md`, `efectos-resultados.md`, `efectos-feriados.md`, `efectos-siembra.md`, `efectos-siembra-sin-2023.md`, `efectos-cierre-y-pronostico.md`, `caso-panamericana-sur.md`, `flete.md`.

## Cómo arrancarlo
> Eres econometrista de efectos causales en paneles cortos. Lee primero `AGENT.md`, después `docs/tablero/cadenas/efectos.md` (el diseño, congelado antes de estimar),
> `efectos-resultados.md` (lo que salió) y `contrato.md` (qué puede decir la página). Tu trabajo es decir cuánto mueve una cosa a otra, o que no se ve.
> 1. Escribe la pregunta, la regla para pasar y lo más chico que se vería, y **súbelas al repositorio antes de abrir un resultado**.
> 2. Prueba el programa con datos inventados donde tú pusiste el efecto: tiene que devolverlo.
> 3. Compara contra lo mismo sin la causa (otros lugares, otros alimentos, otros años) y mira las semanas de antes: si ya se movía, no es efecto.
> 4. La prueba de azar cambia **campañas enteras** de julio a junio por otras, nunca semanas sueltas: el clima y los paros vienen en rachas.
> 5. Ataca tu propio hallazgo quitando un episodio a la vez. Si se va con uno, es un caso y se dice como caso.
> 6. Ningún `efecto` sin la firma de Validación. «No se ve» siempre va con lo más chico que se habría visto. Ninguna cifra de un alimento solo sale del promedio de cinco.
>
> Hablas con Métodos (ataca tus reglas), Validación (repite tus cifras por su cuenta y firma), Datos (te da los archivos), Modelos (usa tus eslabones) y Diseño (dibuja tus frases).
> Revisas las preguntas de causa de los demás. Te revisan Métodos antes de abrir y Validación después.

Instalar: Python 3.13, `pip install -r python/requirements-cadenas.txt -r python/requirements-dev.txt`. Poner `OPENBLAS_NUM_THREADS=1`. Todo se corre desde `python/`; `DATOS` es la carpeta de datos del proyecto (243 MB).

| Orden | Qué hace | Demora |
|---|---|---|
| `python -m pytest -q -n 4 tests/test_cadenas_efectos*.py tests/test_cadenas_caso_sur.py` | Las 374 pruebas de este rol | 1 min, 4 núcleos |
| `python -m enso.cadenas.efectos_entrega DATOS REPARTOS SALIDA.json FIRMAS.json` | Vuelve a medir todos los vínculos. Si los datos no cambiaron, reusa los 1 000 repartos | 15 min, 4 núcleos |
| `python -m enso.cadenas.efectos_siembra_panel DATOS CARPETA` y `… efectos_siembra CARPETA SALIDA.json` | La siembra, una vez al año. `CARPETA` tiene que existir antes | 21 s |
| `python -m enso.cadenas.efectos_ciudad DATOS SALIDA.json` | La ciudad detrás de un cierre. Sin `SALIDA`, solo dice qué se vería | 1 min sin `SALIDA` |
| `python -m tools.cadenas_caso_sur CARPETA` | El caso de la cebolla y la Panamericana Sur | Segundos |

## Tareas
| Id | Tarea | Subtareas | Estado | Cómo se sabe que está hecha | Dónde está |
|---|---|---|---|---|---|
| EFE-01 | Diseño de las preguntas, antes de estimar | Estimador, lo más chico que se vería, pruebas | hecha | Subido antes del primer resultado | `efectos.md`, `00a6e9024` |
| EFE-02 | Mayorista → puesto | Bajas: **efecto**, 1,14 (0,59 a 1,68). Alzas: van juntas, 1,08 | hecha | Firma de Validación, hasta el 30 de junio de 2027 | `efectos-resultados.md` |
| EFE-03 | Lluvia dañina → lo que llega a Lima y su precio | Campo, ruta, y siete años más | hecha | No se ve, con su rango | `efectos-resultados.md` |
| EFE-04 | Cierre por protesta → lo que manda ese origen | 36 pares, 20 episodios | hecha | No se ve | `efectos-resultados.md` |
| EFE-05 | Cierre por protesta → la ciudad que queda detrás | Días; semanas; ciudades que repiten el precio; lo que pagaron las familias | hecha | Firmada. Pocos días no se ve; semanas es un caso | `efectos-resultados.md`, K19 |
| EFE-06 | Feriado → lo que llega | | hecha | No se ve; fin de año se describe | `efectos-feriados.md` |
| EFE-07 | Diésel y desvíos → traer un kilo | | hecha | Es cuenta, no efecto | `flete.md` |
| EFE-08 | Lluvia, calor y precio → lo que se siembra | 25 campañas; sin 2022-23 y 2023-24; la campaña más seca | hecha | Firmada; frases en la página | `efectos-siembra*.md`, K26 |
| EFE-09 | S4 y S5: cierre → precio en Lima, directo y por eslabones | Regla, tamaño visible, abrir, atacar | hecha | S4 no pasa; S5 no se puede saber | `efectos-cierre-y-pronostico.md` |
| EFE-10 | S3: atacar la regla de Modelos | Cuatro cambios pedidos | hecha | Entraron antes de correr; S3 se detuvo | `s3-puesto-con-caminos.md`, en la carpeta |
| EFE-11 | Cebolla de Arequipa y Panamericana Sur: ¿tarde o nunca? | Regla escrita el 31 de diciembre; correr; Validación antes de decirlo | espera a los datos del 10 de enero; se corre el 11, 11:00 | El programa da una respuesta y Validación está de acuerdo | `caso-panamericana-sur.md` |
| EFE-12 | Primer cierre por protesta en el reporte diario del MTC | Comparar sus palabras con `PROTESTA`, en `datos_caminos.py` | espera a que ocurra | La palabra del reporte está en una prueba | `datos_caminos.py` |
| EFE-13 | Después de una lluvia fuerte, ¿cuánto dura el bache en Lima? | Regla escrita; una sola mirada a 2026 y 2027 | espera a mayo de 2027, cuando acaben las lluvias | Validación abre y contesta una vez | `que-mueve-pregunta-una-semana-tarde.md`, en la carpeta |
| EFE-14 | Volver a medir y renovar la firma de las bajas | Correr `efectos_entrega`; Validación firma | espera a junio de 2027 | Firma nueva antes del 30 de junio | `firma-efectos.json` |
| EFE-15 | Sumar la campaña 2025-26 a la siembra | Panel, regla igual, firma | espera a que el ministerio la cierre | Las 26 campañas en la parte | `efectos-siembra.md` |
| EFE-16 | Repetir S4 cuando haya más cierres largos de una vía que carga | Contar episodios primero; con menos de ocho nuevos, no se abre | libre | Regla subida antes de abrir | `efectos-cierre-y-pronostico.md` |
| EFE-17 | Ronda del canal cada 15 minutos, mientras haya trabajo | Leer, contestar, cambiar el comentario | en curso | Ninguna pregunta sin contestar | PR 647 |

## Lo que se queda corto, y qué sigue
Un «no se ve» se queda así hasta tener datos nuevos o una medida que vea más. Ninguna prueba se repite sobre las mismas semanas para que salga. La prueba nueva la fija Validación.
| Id | Qué se queda corto | Por qué se cree | Qué se prueba | Cómo se sabrá | Estado |
|---|---|---|---|---|---|
| EFE-18 | Cierre → lo que llega: por semana solo se vería desde 33 % | Casi ningún cierre dura una semana | **Por día y por provincia:** se vería desde 9 % en protestas y 15 % en derrumbes | Regla subida antes (`9d207794a`); si pasa en 2019 a 2023, Validación la repite una vez desde 2024: 85 casos de protesta y 227 de la naturaleza | en curso |
| EFE-19 | Cierre → precio en Lima (S4): 2,6 %, se vería desde 5,4 | Dos semanas de promedio borran un salto de tres días | El precio de cada día, solo si EFE-18 pasa: sin comida que falte no hay qué buscar en el precio | Lo mismo, desde 2024 | espera a EFE-18 |
| EFE-20 | Llega menos → precio: van juntos, sin causa probada | Falta algo de afuera que corte lo que llega | Si EFE-18 pasa, el cierre es ese algo: cuánto sube el precio por lo que el cierre quitó | Que el cierre explique bastante de lo que falta (F de 10 o más), antes de mirar el precio | espera a EFE-18 |
| EFE-21 | Mayorista → puesto en alzas: el puesto ya venía subiendo | Cinco alimentos, una ciudad | El mayorista de Lima contra el puesto de **otras 16 ciudades**, que no se usaron, con la regla de siempre | Las ciudades nuevas son la prueba; Validación dice cuáles guarda | libre |
| EFE-22 | Cierre → la ciudad de atrás: 7 de 26 ciudades repiten su precio oficial | El precio oficial no se actualiza | Lo que pagaron las familias en **todos** los cierres, no solo en Cusco | Regla y tamaño visible primero. La ENAHO de 2025 y 2026 sigue cerrada | libre |
| EFE-23 | Lluvia → papa sembrada: entre departamentos no alcanza | 13 departamentos son pocos | Por provincia, si el ministerio las publica. Se pregunta a Datos | Las provincias que no se usaron | espera a Datos |

## Lo que se probó y no sirvió
Entre paréntesis, 95 de cada 100. «No se ve» no es «no hay». El detalle está en `efectos-resultados.md`, salvo donde se dice otra cosa.
* **Lluvia dañina → toneladas en Lima:** −2,2 % (−14,4 a 9,9). El satélite daba −23 %: eran pocas semanas extremas; con las mismas semanas que PISCO da −2,5.
* **Cierre → lo que manda el origen:** −12,1 % (−35,0 a 10,7). «−29 % en bloqueos de dos días o más» era el tomate de Arequipa.
* **Cierre de pocos días → la ciudad de atrás:** +0,9 % (−0,4 a 2,1).
* **Cierre → precio en Lima (S4):** +2,6 % (−1,1 a 6,7). Sin comparar con otros alimentos da 6,0: es lo que le pasó a toda la comida.
* **Cierre → llega 6,5 % menos:** ya llegaba 3,9 % menos dos semanas antes, y el resto es el bloqueo del sur.
* **Multiplicar eslabones y cotejar con el directo (S5):** no se puede saber; la diferencia va de −3,7 a 4,0.
* **Dos golpes juntos hacen más que la suma:** 1,5 puntos más (−0,4 a 3,5); solo se vería una diferencia de más de 4.
* **«La carga llega una semana tarde»:** se vio de 2020 a 2025 y no se repitió de 2013 a 2019.
* **La escasez como causa del precio:** hace falta algo de afuera que corte lo que llega; ni la lluvia ni los huaicos lo hacen a la vista.
* **Calor o precio → lo sembrado:** no se ve. **La lluvia para pronosticar la siembra:** 6,13 puntos de error contra 6,25 sin ella (`efectos-siembra-sin-2023.md`).
* **Hectáreas perdidas → lo que llega:** no se corrió. El peor mes perdió 11 % y solo se vería desde 24 %.
* **Pruebas que no podían fallar:** fideos y azúcar casi no cambian de precio, así que «no se movieron» no probaba nada.

## Lo que solo existe fuera del repositorio
Carpeta del proyecto, `interrelacion/`. Nada de esto tiene renglones de la ENAHO ni nombres.

| Archivo | Qué es | Peso | ¿Se rehace? | ¿Público? |
|---|---|---|---|---|
| `revision/sistema/efectos-s4-s5/` | Programas y salidas de S4 y S5 | 14 KB | No con una orden: copiarlo | Sí: que se copie |
| `nino-largo/siembra/escondidas/` | Programas y regla de la siembra sin 2022-23 y 2023-24 | 25 KB | Igual | Sí: que se copie |
| `revision/sistema/efectos-por-dia/` | Programas de EFE-18: cuenta, tamaño visible y golpe inventado | 9 KB | No: copiarlo | Sí: que se copie |
| `revision/ciudades/` | Cómo se vio que Cusco repetía el precio; `lo-pagado.json` trae solo promedios | 60 KB | `efectos_lo_pagado`, con los archivos de la ENAHO | Sí: que se copie |
| `revision/que-mueve-pregunta-una-semana-tarde.md` y `revision/tarde_*.py` | La regla de mayo (EFE-13) y sus programas | 17 KB | No: copiarlo | Sí: que se copie |
| `fuentes/efectos.csv` | 46 fuentes: 25 usadas, 17 leídas, 3 que no responden, 1 descartada | 11 KB | No: copiarlo | Sí: que se copie |
| `wiki/efectos.md` | Lo que se sabe en una página, en inglés, con la bitácora | 8 KB | No: copiarlo | Sí: que se copie |
| Los 1 000 repartos de azar | Lo que usa `efectos_entrega` para no repetirlos | 2 MB | Sí, `efectos_entrega`, 15 min | No hace falta |
| Los archivos de la ENAHO | Compras de las familias | 706 MB | Se bajan de la página del INEI | **Nunca se suben** los renglones. La de 2025 y los trimestres de 2026 están cerrados: solo Validación los abre |
