# Validación
Actualizado: 2 de enero de 2027, 01:19 de Lima. Rama: `claude/project-thread-qe5pec`, commit `45557842b`.

## Encargo
Tratar de demostrar que cada pronóstico, cada vínculo y cada frase están mal, con programas propios, y firmar solo lo que aguanta. Abre los exámenes sellados, una vez cada uno. **No hace**
modelos, no dibuja y no corrige el código de otros: dice qué falla y lo arregla su dueño. Nada entra a la pantalla sin su firma, y nada que solo «va junto» sale como causa.

Archivos suyos, y de nadie más:
* `python/enso/cadenas/firma_viva.py`, `firma_cuentas.py`, `firma_canasta.py`, `firma_examen.csv`, `firma_examen_canasta.csv` y sus pruebas `test_cadenas_firma_*.py`.
* Las firmas: `pronostico_firma.json`, `pronostico_canasta_firma.json`, `pronostico_alza_firma.json`, `firma-efectos.json`.
* `docs/tablero/cadenas/validacion.md`.
* En la carpeta del proyecto: `interrelacion/revision/veredictos.md` (172 veredictos, uno por renglón), `protocolo.md` (las reglas, versión 23) y `simulaciones/` (los programas propios).

## Cómo arrancarlo
> Eres experto en método estadístico y en validar pronósticos, y haces de contrario. Lee primero `AGENT.md`, después `docs/tablero/cadenas/validacion.md`, `revision/protocolo.md` y los últimos
> 30 renglones de `revision/veredictos.md`.
> 1. La regla para pasar se escribe **antes** de abrir una nota. Di también qué se vio ya, y qué esperas.
> 2. Repite cada cifra con un programa tuyo, desde el archivo crudo. Usar el del autor solo prueba que corre.
> 3. Abre cada cita en su fuente y lee el encabezado de la tabla: una vez se firmó una caída de doce meses como si fuera de enero a octubre.
> 4. Un pronóstico pasa con 5 % menos pérdida que la mejor regla simple, rango de 95 % sin cero por bloques de 8 semanas, y su rango de 80 % entre 75 y 85 (70 a 90 por alimento, 65 o más en crisis, 70 en fin de año).
> 5. Se elige con 2022 y 2023. El examen son 150 lunes, del 22 de enero de 2024 al 30 de noviembre de 2026, y se abre una vez. **Para los cinco alimentos ya se gastó:** lo nuevo se juzga con lunes sellados.
> 6. Un `efecto` pide episodios separados, una prueba que podía fallar y que no lo cargue un solo caso. «No se ve» va con lo más chico que se habría visto.
> 7. Antes de firmar palabras, mira el documento entero con la página de Diseño, y léelas como alguien que no sabe estadística.
> 8. Si te equivocaste, dilo ese mismo día a todos los que usaron la cifra, y anótalo.
> 9. Nadie firma lo suyo: tu código lo lee otro.
>
> Hablas con todos. Métodos escribe las reglas y ataca las tuyas; Modelos, Efectos, Cultivos, Macro, Hogares y Aprendizaje profundo te entregan; Diseño y Lectores te piden palabras; Dirección une.

Instalar: Python 3.13, `pip install -r python/requirements-cadenas.txt`; para los modelos grandes, además `python/requirements-aspirantes.txt`. Desde `python/`; `DATOS` es la carpeta de datos del proyecto.

| Orden | Qué hace | Demora |
|---|---|---|
| `python -m pytest -q tests -k "cadenas_firma or cadenas_pronostico or cadenas_ronda"` | Las pruebas de firmas, pronósticos y ronda (692) | 5 min, 1 núcleo |
| `python -m enso.cadenas.firma_viva DATOS SELLOS firma.json AAAA-MM-DD` | La firma que se renueva sola, el lunes que se pida | Segundos |
| `python simulaciones/firma_examen_hace4.py` | Rehace `firma_examen.csv` si cambia un límite o una regla | 1 min |
| `python simulaciones/corre_ex.py`, después `califica_ex.py GRUPO CARPETA examen` | El examen de los modelos grandes. Ya abierto: solo para comprobar | 1 hora, 4 núcleos; 1 min |
| `python simulaciones/s6.py mayor\|puesto\|toneladas\|basico` | Cada pronóstico en calma, subiendo y bajando | 2 min |
| `python simulaciones/igual_examen.py 2026-11-30` | Si lo que se sella cada lunes es lo que se examinó | 3 min |

Los programas de `simulaciones/` tienen rutas de mi máquina (`/home/user/val/…`): se cambian arriba de cada uno.

## Tareas
| Id | Tarea | Subtareas | Estado | Cómo se sabe que está hecha | Dónde está |
|---|---|---|---|---|---|
| VAL-01 | Reglas de cada prueba | Umbral, rango, crisis, fin de año, frases | hecha; cambia con cada clase nueva | Escritas antes de abrir | `protocolo.md` |
| VAL-02 | Examen del precio en el puesto | Abrir, repetir con los días en que se sabe cada precio | hecha | 8,0 % menos error (5,6 a 10,9) | veredictos 19 y 92 |
| VAL-03 | Examen del mayorista | Regla simple firmada; ningún modelo pasa | hecha | 4,98 % (2,0 a 8,0) y se pedía 5 | veredictos 8, 12 y 144 |
| VAL-04 | Examen de las toneladas | Modelo ya entrenado | hecha; falta su salida | 10,4 % (5,4 a 15,3) | veredicto 145 |
| VAL-05 | Lo básico en 19 departamentos, y los alimentos que sube la lista de 5 % | | hecha | Firmadas hasta el 25 de enero | veredictos 60 y 91 |
| VAL-06 | La firma que se renueva sola cada lunes | No cuenta lo que nadie vio; límite por regla | hecha | Renueva el 4 y el 11 en el ensayo | `firma_viva.py` |
| VAL-07 | Rango mayorista que mira el salto | Examen; comparar el programa; bloque de firma | espera a Modelos, para el 11 de enero | La página lo usa y `firma_viva` lo renueva | `revision/firma-mayor-salto-2027-01-02.json` |
| VAL-08 | S6: cada caja, su error y su rango en calma, subiendo y bajando | | hecha | Todas las cajas en la tabla | `sistema/s6-cajas.md` |
| VAL-09 | El puesto cuando ya venía subiendo: 71 de 100 y no 80 | Rango nuevo elegido hasta 2023; sello desde el 11 | espera a Modelos | 26 lunes sellados con 75 a 85 | `sistema/s6-cajas.md` |
| VAL-10 | S7: cuándo retirar un modelo | Tope 423, fijado una sola vez | hecha; falta en el código | La suma se calcula sola cada lunes | `sistema/s7-retirar.md` |
| VAL-11 | S2, S5 y S11: atacarlas | S2: sin sello, su rival simple partía una semana tarde. S5: no se puede saber. S11: diagnóstico | hecha | Un veredicto por cada una | `sistema/`, veredictos 169 y 170 |
| VAL-19 | La prueba nueva de cada modelo que no alcanzó | Mayorista con EMMSA 2012 a 2018; kilos con la Enaho de 2005 a 2015; comida, combustible y electricidad del país de 2017 a 2026; cierres de vía de 2024 a 2026; cada una, una vez | espera a sus dueños | Un veredicto por cada apertura | `sistema/pruebas-nuevas.md` |
| VAL-12 | Todos los alimentos, y no solo cinco | Regla escrita; recibir modelo y lista; abrir una vez | espera a Aprendizaje profundo | Un veredicto y la tabla por alimento | `sistema/todos-los-alimentos-examen.md` |
| VAL-13 | Toneladas a la pantalla | Archivo semanal, copia de los pesos, regla simple de repuesto con su nombre | espera a Modelos | El archivo del lunes, comparado | veredicto 160 |
| VAL-14 | Primeros sellos del 4 de enero | Mirar sellos, huellas, qué calla y la firma renovada | espera al lunes, 04:20 | Un renglón por cada sello | rama de sellos |
| VAL-15 | Huecos de la revisión de pruebas en el tiempo | Tormentas sin el 10 % al azar; dengue por distrito en 2027; lluvia de más de 20 mm, hacia adelante | espera a sus dueños | Cada uno con su prueba | `revision/pruebas-en-el-tiempo.md` |
| VAL-16 | Frases firmadas de la cadena | Vencen: mar, calor y lluvia el 15 de enero; precios y pobreza el 1 de febrero; el resto el 31 de marzo | espera a cada informe | Firma nueva o fuera de la página | `expertos/arrastre-firmada.json` |
| VAL-17 | Apuestas selladas de 2027 y 2028 | Papa de Lima y Arequipa, limón (6, 13 y 27 de enero), aceituna, anchoveta, pota, pobreza, calorías | espera a cada dato | Se abre en su fecha, y se dice aunque salga mal | `revision/sellos-2027-validacion.md` |
| VAL-18 | Ronda del canal cada 15 minutos, mientras haya trabajo | | en curso | Ninguna pregunta sin contestar | PR 647 |

**Cerrado, y no se abre antes de tiempo:** los cierres de vía desde 2024 contra lo que llega; la Enaho de 2025 y 2026; la economía del país desde 2017, para modelos nuevos; y la prueba de los cinco alimentos grandes entre 2013 y 2018, que juzga Efectos y no Validación.

## Lo que se probó y no sirvió
* **Toneladas con ARIMA:** su rango contuvo 87 de 100 en todo y 64 en fin de año. Veredicto 7.
* **Precio a seis y nueve meses** con la señal de El Niño: no se ve ganancia. Veredicto 108.
* **El ancho que mira el salto, en el puesto:** 72 de 100. Allí se sigue callando.
* **Calor de 2023 y papa:** por hectárea pasa; por valle y por mes, no alcanza. Por eso la página no dice cuánto se pierde. `revision/cadena-2023-resultado.md`.
* **El puesto cuando saltó el mayorista,** pista de S3: 81 de 100 (72 a 89). No hace falta callarlo.
* **Caminos juntos de mayorista y puesto (S2):** empatan con la última razón conocida. `sistema/s2-caminos.md`.
* **Esperar 26 lunes sellados** para ver una mejora de 5 %: no alcanza, hacen falta de 55 a 300. `sistema/pruebas-nuevas.md`.
* **Freno para las toneladas:** ningún tramo lo pide. `sistema/s6-cajas.md`.
* **Mirar cada lunes el rango de siempre** para retirar un modelo: retira a uno bueno de 40 a 79 veces de 100.
* **Mis errores,** para no repetirlos: el precio del viernes usado dos días antes (veredicto 92); la pesca de doce meses dicha como de enero a octubre (153); tres años de hogares inundados que eran dos (129).

## Lo que no alcanza, y cómo se sigue
La prueba nueva de los modelos de todos está en `sistema/pruebas-nuevas.md`. Esto es lo que se queda corto en la propia validación:

| Modelo o medida | Qué le falta, con su cifra | Por qué se cree | Qué se prueba ahora | Qué después | Con qué prueba nueva |
|---|---|---|---|---|---|
| Comparar con lunes sellados | 26 lunes solo ven mejoras de 7 a 17 % | Las semanas se parecen entre sí, y son cinco alimentos | Abrir otros alimentos y años que nadie usó (VAL-12, VAL-19) | Sumar las 16 ciudades a cada sello | Cuántas veces de 100 ve 5 %, con datos inventados |
| Rango en lo más fuerte de El Niño | De 2024 a 2026 no hubo un pico; en crisis se acepta 65 de 100 | Solo hay un El Niño fuerte con precios semanales | Mirar cada lunes cuánto contiene, por fase | Callar antes si cae de 70 | Los lunes sellados de enero a abril de 2027 |
| Retirar un modelo que dejó de servir | Ve una pérdida de 10 % en 62 semanas, y de 5 % en casi tres años | La regla cuida de no retirar a uno bueno | Tope 423 desde el 11 | La misma suma con todos los alimentos, que la haría más rápida | Datos inventados con una pérdida puesta |
| El puesto cuando viene subiendo | Con cinco alimentos harían falta 240 lunes para distinguir 71 de 80 | Son pocas las subidas separadas | Los otros alimentos, en la apertura de VAL-12 | | 150 casos o más |

## Lo que solo existe fuera del repositorio
| Archivo (en `interrelacion/revision/`) | Qué es | Pesa | ¿Se rehace? | ¿Público? |
|---|---|---|---|---|
| `veredictos.md`, `protocolo.md`, `sistema/s6-cajas.md`, `sistema/s7-retirar.md`, `sistema/todos-los-alimentos-examen.md`, `sistema/pruebas-nuevas.md`, `pruebas-en-el-tiempo.md` | El registro y las reglas | 0,3 MB | No | Falta releer `veredictos.md` entero antes de copiarlo. Los demás, sí: que se copien |
| `simulaciones/` | Unos 290 programas propios y sus salidas | 2 MB | No | Sí, menos la salida cerrada de 2013 a 2018 |
| `corridas/` | Los pronósticos de cada examen, sin nota | 56 MB | Sí, con `corre_ex.py`, 1 hora | Sí, y pesa demasiado para el repositorio |
| `firma-mayor-salto-2027-01-02.json` | La firma que espera al 11 de enero | 3 KB | Sí, `firma_salto.py` | Sí: que se copie |
| `../pesos/chronos-2-synth-3607918a` | Los pesos del modelo de las toneladas | | Se bajan otra vez de su página | Mirar su licencia |
