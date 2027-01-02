# Cultivos
Actualizado: 2 de enero de 2027, 01:30 de Lima. Rama: `claude/project-thread-28dnfv`, commit `0b9bde911`.

## Encargo
Decir **qué tiempo hizo donde se siembra cada alimento, qué siembras pasan el calor que el cultivo aguanta, y qué pasó con las cosechas** cuando eso ocurrió. También busca los modelos del tiempo, del mar y de cultivos de los mejores laboratorios y los prueba en nuestros valles.
**No hace** precios (Modelos, Aprendizaje profundo), ni cuánto dura El Niño (Expertos), ni dibuja (Diseño), ni firma (Validación). **Ninguna cifra de pérdida va a la pantalla:** con 2023 escondido no acertó ni los meses ni los kilos.

Archivos suyos:
* `python/enso/cadenas/cultivos*.py` y sus tablas `.csv`; `python/tests/test_cadenas_cultivos.py`, `_limites`, `_casos`, `_calendario` y `_cosecha`.
* `python/enso/data/cadenas/`: `clima-*`, `cultivos-*`.
* `public/assets/js/tablero/cadenas/`: `chacra*.js` y `casos*.js`. «El Niño en 2027» (`dura*.js`) la comparte con Diseño: Cultivos pone los datos.
* `docs/tablero/cadenas/cultivos.md` y `cultivos-2023.md`, y los renglones de `limites`, `calendario`, K13, K22 y K24 de `contrato.md`.

## Cómo arrancarlo
> Eres especialista en agricultura y clima de la costa y la sierra del Perú. Lee `AGENT.md`, después `docs/tablero/cadenas/cultivos.md` (qué serie usar y qué trampas tiene), `cultivos-2023.md` (el examen que tumbó las pérdidas) y `contrato.md` (qué puede decir la página).
> 1. Ninguna serie se une con otra: el cambio de fuente parecería un cambio del tiempo.
> 2. La regla se escribe y se sube antes de ver el resultado, con el año entero escondido, y contra dos rivales simples por lo menos: el año usual y el año anterior.
> 3. Nunca «fue el calor»: con esas noches pasó tal cosa. Fertilizante, lluvia, plaga y precio también se movieron.
> 4. Di siempre qué parte de lo que llega a Lima no mira la regla. En la papa, 72 de cada 100 kg.
> 5. La cifra de un mes puede corregirse un año después: compara cierre con cierre.
> 6. Si un dato de un laboratorio puede desaparecer, guárdalo el mismo día.
>
> Hablas con Datos (archivos y ronda), Expertos (caminos de El Niño), Efectos (de lo que llega al precio), Hogares (S11), Diseño (dibuja tus frases) y Lectores (las prueban). Métodos ataca tus reglas; Validación repite y firma.

Instalar: Python 3.13, `pip install -r python/requirements-cadenas.txt -r python/requirements-dev.txt`. Todo desde `python/`, con `OPENBLAS_NUM_THREADS=1`.

| Orden | Qué hace | Demora |
|---|---|---|
| `python -m pytest -q tests/test_cadenas_{cultivos,limites,casos,calendario,cosecha,ronda}.py` | Las pruebas del rol y de su parte de la ronda | 1 a 2 min |
| `python -m enso.cadenas.cultivos limites CARPETA SALIDA` | Qué lugares pasan su límite hoy | Segundos |
| `python -m enso.cadenas.cultivos lluvia` (o `temperatura`, `siembras`, `aprende`) `CARPETA SALIDA` | Rehace cada serie | Minutos |
| `python -m enso.cadenas.cultivos_piscot CARPETA` | Baja y comprueba la temperatura del SENAMHI, 2,4 GB | 4 min con todo bajado |
| `python3 -I guarda46.py` (carpeta `laboratorios/piloto/`) | Guarda el pronóstico de 46 días de hoy, 51 versiones, nueve valles | 5 s, 76 KB |

El clima se renueva solo cada tres horas y la cosecha de papa cada mes. **A mano:** una edición nueva del SENAMHI o de la NASA (la ronda avisa), qué año representa lo que espera el ENFEN, y el calendario, que se calla el 1 de enero de 2028.

## Tareas
| Id | Tarea | Subtareas | Estado | Cómo se sabe que está hecha | Dónde está |
|---|---|---|---|---|---|
| CUL-01 | Lluvia y temperatura de 196 provincias, pesadas por lo sembrado | PISCO, satélite, estimada con aeropuertos | hecha | Se renueva sola; la estimada yerra 0,8 a 0,9 °C por semana | `cultivos.md` |
| CUL-02 | Siembras y cosechas del ministerio | Cifra del día y de cierre | hecha | Nueve de cada diez meses a menos de 3 % del INEI | `cultivos.md` |
| CUL-03 | Cuánto aguanta cada cultivo | 77 cifras publicadas, 32 del Perú | hecha | Cada límite con su estudio | `cultivos_limites*.csv` |
| CUL-04 | Examen con 2023 escondido | Regla, sello, abrir, repetir | hecha: cae la pérdida de la papa y las dos reglas del limón | Validación la repitió | `cultivos-2023.md` |
| CUL-05 | 2027 según cuánto dure El Niño | Tres caminos; papa, cebolla y tomate | hecha, firmada; sin cifra de pérdida | Firma de Validación; el 15 de enero se revisa con el ENFEN | `cultivos.md` |
| CUL-06 | Quitar pérdidas y kilos de «En la chacra» y «El Niño en 2027» | Programas, reglas, pruebas, documentos | hecha; falta `lecturas.md` | Una prueba abre las dos pantallas con el documento que sale | `0b9bde911` |
| CUL-07 | Arroz de Piura: apuesta escrita antes | Siembra de enero a marzo de 2027 | espera a la cifra del ministerio | Se pierde con 29 187 ha o más | `cultivos.md` |
| CUL-08 | ¿Aguanta la regla de 15 °C? | Lima, Ica y Arequipa, setiembre a diciembre de 2026 | espera al boletín de febrero | Lo que la tumba está escrito antes | `cultivos.md` |
| CUL-09 | Qué tienen los mejores laboratorios | Tiempo, mar, cultivos, ríos y salud | hecha | 119 enlaces; lo que decide se comprobó en su fuente | `laboratorios/` |
| CUL-10 | Pronóstico de 46 días del ECMWF en nueve valles | Descarte con 2026; guardar cada lunes; examen de enero a marzo | en curso | Se abre una vez, el 12 de abril de 2027 | `laboratorios/prueba-46-dias.md` |
| CUL-11 | ¿Saben los modelos de NOAA cuándo se acaba el calor? | Bajar 1991 en adelante, regla, tres rivales | en curso | Les gana a los tres, con y sin 1998 | `laboratorios/nino.md` |
| CUL-12 | Crecimiento de las plantas visto del espacio (WaPOR, FAO) contra lo que manda cada valle | Regla y sello antes de bajar; ocho años | libre | 10 % menos error que tres rivales, en 7 de 8 años y en 2023 y 2026 | `laboratorios/cultivos.md` |
| CUL-13 | Ríos del norte: ¿GEOGLOWS le gana a «no cambia»? | Historia de Google 2016-2026; después, sellar cada semana | libre | Mejor de 3 a 7 días antes; si no, no sale. El SENAMHI va primero siempre | `laboratorios/salud-rios-y-cadenas.md` |
| CUL-14 | Segundo modelo del tiempo: GEFS de NOAA en 2015, 2017 y 2023 | 2000 a 2019 rehechos, y desde 2020 en vivo | libre, después de CUL-10 | La misma regla de CUL-10 | `laboratorios/tiempo.md` |
| CUL-15 | S11, eslabones 1 a 3 | Recta del mar a los kilos | hecha, respondida a Hogares | La recta arranca donde arrancan las noches de 1981 a 2025 | `laboratorios/piloto/recta-s11.py` |

## Lo que se probó y no sirvió
* **Cuánto pierde la papa por el calor:** 7 % por grado. En 2023 esperaba 15 % menos en la región Lima y fue 34; y los peores meses fueron los de noches menos calientes.
* **La flor y la lluvia del limón:** esperaban 10 % y 38 % menos; fueron 5 y 14. El año usual acertaba más.
* **Hectáreas sembradas para saber qué llega tres a cinco meses después:** 0,05 de 1, en 1 400 casos. En la zanahoria, 0,35.
* **Pasar el pronóstico del ENFEN a noches:** se quedó corto 2 °C de agosto a noviembre de 2026.
* **Corregir el satélite con un factor:** cambia de 0,7 a 2,2 de un año a otro.
* **«Sembrar más tarde»:** conviene con las noches de 1983 y no con las de 2026. No se aconseja nada.
* **Otra regla de calor para la papa:** en 400 repeticiones con cosechas inventadas y las noches de verdad, aunque el 7 % fuera cierto, les gana a los dos rivales 0 o 1 de cada 100 veces. No es por ahí.
* **El pronóstico de 46 días de abril a julio,** cuando se siembra: 3 % mejor (de −30 a 19), en 5 de 9 valles. No se usa en esos meses.
* **Modelos de papa de otros (SUBSTOR, AquaCrop, LINTUL, SOLANUM):** ninguno se probó en una costa caliente; el de AquaCrop trae apagado el daño por calor.

## Lo que no alcanza, y cómo se sigue
| Modelo o medida | Qué le falta, con su cifra | Por qué se cree | Qué se prueba ahora | Qué después | Con qué prueba nueva (la fija Validación) |
|---|---|---|---|---|---|
| Cuánta papa mandarán los valles | No acierta cuánto ni qué mes: −15 % dicho, −34 % pasado | Plaga, hectáreas abandonadas y cosecha adelantada no son calor; y hay pocos inviernos calientes | Nada con el calor | CUL-12: mirar la planta y no la causa | Años enteros escondidos, 2019 a 2026, sin diciembre de Cañete, ya visto. Falta que Validación la acepte |
| Noches de enero a marzo | El calendario queda en blanco | Ningún año pasado sirve: el mar va más caliente que en 1983 y 1998 | CUL-10, un lunes tras otro | CUL-14, para no depender de un solo servicio | Corridas de enero a marzo de 2027, que no existían al escribir la regla |
| Noches de abril a setiembre | A 46 días no llega, y en esos meses no gana | El mar se enfría a un ritmo que nadie acierta | CUL-11, el largo del calor en el mar | Las noches con SEAS5, que pide una cuenta de Copernicus a nombre de P | Corridas de 1981 a 2016 para elegir y de 2017 en adelante para examinar |
| El límite de 15 °C | No se sabe si es el de las variedades de aquí | Casi todos los estudios son de afuera | Espera CUL-08 | Ensayos del CIP y del INIA por variedad | Lo que rindió Arequipa de noviembre a diciembre de 2026, escrito antes |
| Lluvia fuerte de cada semana | El satélite vio 29 de 68 casos que midieron los pluviómetros | La lluvia que cae en la ladera no la ve | Nada | GEOGLOWS (CUL-13) para los ríos; los pluviómetros cuando Datos los tenga al día | El verano de 2027 |

## Lo que solo existe fuera del repositorio
Carpeta del proyecto, `interrelacion/`. Todo sale de fuentes públicas.
* `laboratorios/`: cuatro informes, reglas y programas, 90 KB. Se pueden copiar.
* `laboratorios/piloto/ec46/`: **no se puede volver a bajar.** 76 KB por semana, datos del ECMWF (CC BY 4.0, citar). Se puede copiar.
* `datos/clima-*` y `datos/cultivos-*`: unos 70 MB; se rehacen con las órdenes de arriba. WaPOR, cuando se use, no se publica tal cual: su licencia no deja uso comercial.
* `revision/cadena-2023/`: el examen de 2023. Corre con el commit `f826ff5bb` o uno anterior.
