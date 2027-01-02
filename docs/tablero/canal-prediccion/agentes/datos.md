# Datos
Actualizado: 2 de enero de 2027, 01:35 de Lima. Rama: `claude/project-thread-4274w8`, commit `bea24c128`, ya unido en la de Dirección.

## Encargo
Encontrar, leer y revisar los datos públicos del Perú, y decir de cada cifra qué se sabía, desde cuándo y en qué se equivoca su fuente. Cuida que una fuente que se cae o cambia no deje una cifra
falsa en la pantalla. **No hace** pronósticos ni mide efectos, no entra donde un sitio rechaza a los programas, y no publica sin la firma de Validación.

Archivos suyos, y de nadie más (en `python/` si no se dice):
* `enso/cadenas/datos_*.py`, `reemplazo.py`; `tools/cadenas_datos.py`, `cadenas_hoy.py`, `cadenas_rutas.py`, `cadenas_respaldo.py`, `cadenas_emergencias.py`, `cadenas_chacra.py`, `cadenas_agua.py`, `cadenas_emmsa.py`, `cadenas_emmsa_diario.py`, `cadenas_enfen.py`, y sus fuentes dentro de `cadenas_refresca.py`.
* Sus pruebas, `tests/test_cadenas_datos*.py`; `public/assets/js/tablero/cadenas/reglas-duracion.js`.
* `docs/tablero/cadenas/datos.md` y `pronosticos-2027.md`.

## Cómo arrancarlo
> Eres experto en datos del Estado peruano y en revisarlos. Lee primero `AGENT.md` (la sección 5, de fuentes que cambian), después `docs/tablero/cadenas/datos.md`, sobre todo «Trampas de las
> fuentes», y `operacion.md`.
> 1. Un hueco no es un cero. Si la fuente no informó, la fila no existe; `publicado` es el primer día en que alguien pudo leerla.
> 2. Antes de creer una cifra, compárala con otra publicación oficial. Si no hay otra, dilo.
> 3. Pide con el nombre genérico del programa (`enso.nombre.UA`), despacio. Si un sitio contesta 403, 418, una comprobación o pide usuario, no se rodea: se anota y se busca otra fuente oficial.
> 4. Lo bajado es de otros: no se ejecuta, no va entero al repositorio, y se le quitan los nombres de personas antes de guardarlo como muestra.
> 5. Cada regla de alarma se pasa por los ocho años de historia, y se escribe cuántas veces habría saltado sin motivo.
> 6. Un lector nuevo lleva una respuesta de verdad como muestra, la prueba que falla sin él, y la ronda entera corrida una vez contra la fuente.
>
> Hablas con Modelos, Efectos, Cultivos y Hogares, que te piden historias; con Validación, que firma tus frases; con Dirección, que une. Tu código lo lee otro.

Instalar: Python 3.13, `pip install -r python/requirements-cadenas.txt`, y Node 22 para la revisión del documento. Desde `python/`:

| Orden | Qué hace | Demora |
|---|---|---|
| `python -m tools.cadenas_refresca --rama CARPETA` | Una ronda entera, con las 16 fuentes | 7 min la primera vez, 4 núcleos; después, menos de 1 min |
| `python -m tools.cadenas_datos --crudo CARPETA --sale CARPETA` | Precios y toneladas de Lima y 25 departamentos desde 2018 | 10 min la primera vez; después, 3 |
| `python -m tools.cadenas_respaldo --datos CARPETA` | Compara las dos segundas fuentes con la historia | 30 s |
| `python -m tools.cadenas_chacra --boletines … --anuarios … --sale …` | Precio en chacra, fertilizantes y jornal, del boletín bajado a mano | 3 min |
| `python -m tools.cadenas_emergencias`, `--perdidas` | Hectáreas dañadas y perdidas | 1 min |
| `python -m tools.cadenas_agua`, `cadenas_emmsa`, `cadenas_rutas` | Represas y ríos; mercado de Lima 2012-2018; por dónde viene la comida | 5 min; 3 horas la primera vez; 10 min |
| `python -m tools.cadenas_emmsa_diario --archivo emmsa-leido.csv` | El precio que dijo hoy el operador del mercado. **Una vez al día, a las 11:30** | 10 s |
| `python -m tools.cadenas_futuro --rama … --sale … --fechas 2027-08-16` | La ronda con el calendario adelantado | 1 min por fecha |
| `python -m pytest -q -n 4 tests/test_cadenas_*.py` | Las pruebas de todo cadenas (2 899) | 12 min, 4 núcleos |

## Tareas
| Id | Tarea | Estado | Cómo se sabe que está hecha | Dónde está |
|---|---|---|---|---|
| DAT-01 | Ocho años de precios, toneladas y origen, con el día en que se supo cada cifra | hecha | 7,9 millones de cifras, y una relectura las repite una por una | datos.md; `siea.md` |
| DAT-02 | Vías: bloqueos, cortes, peajes y rutas a Lima | hecha; los bloqueos con fecha acaban en agosto de 2026 | Episodios contados por departamento | `via.md`, `rutas-a-lima.md` |
| DAT-03 | La lectura de cada tres horas, que se detiene y dice por qué | hecha | 84 030 de 84 030 cifras iguales a las de la corrida larga | datos.md, «La lectura de todos los días» |
| DAT-04 | Segundas fuentes, y ensayo de 32 días sin la primera | hecha; el precio en el puesto no tiene ninguna | La página se recupera sola | datos.md, «Cuando la primera fuente calla» |
| DAT-05 | Historias largas: chacra desde 2001, campo desde 1970, daños desde 2003, agua desde 1986 | hecha | Cada una cuadra con otro cuadro oficial | `precio-chacra.md`, `campo-viejo.md`, `perdidas.md`, `agua.md` |
| DAT-06 | Cuánto dura El Niño, y la última producción, precios, trabajo y calorías, que se renuevan solos | hecha, firmada | Corre contra la red, y calla si vence | `datos_duracion.py`, `datos_inei.py`, `datos_hogares.py` |
| DAT-07 | Pronósticos propios de 2027, sellados | hecha; se leen de abril a noviembre de 2027 | Cada uno dice con qué cifra se equivocó | pronosticos-2027.md |
| DAT-08 | **S8: diez fallas puestas a propósito en las entradas** | en curso: cuatro pasaron sin verse | 10 de 10 se detienen, cada arreglo con su prueba | `sistema/S8-fallas.md` |
| DAT-09 | Inventario de fuentes | en curso, antes de las 10:00 | Todas las de datos.md y las notas, con su estado | `fuentes/datos.csv` |
| DAT-10 | Precio diario del operador del mercado | en curso, todos los días a las 11:30 | Una fila por día y variedad, sin huecos desde el 30 de diciembre | `emmsa-leido.csv` |
| DAT-11 | Boletín de MIDAGRI con noviembre de 2026 | espera a fines de enero; se baja a mano | `precio-chacra` llega a noviembre | datos.md |
| DAT-12 | Que la nota diaria de DAT-10 la haga el sitio y no una sesión | libre | Un flujo en GitHub que la escriba en la rama de datos | — |
| DAT-13 | Ver si volvieron los informes del canal de Piura del 31 de diciembre y el 1 de enero | libre | La pantalla dice el último día medido | `datos_riego.py` |

## Lo que se probó y no sirvió
* **Unir los precios de EMMSA (2012-2018) con los del SIEA (desde 2019):** el limón se aparta 37 %; son dos encuestas. Las toneladas sí se unen.
* **Trabajo por departamento, o solo de la pesca:** el error de la encuesta va de 16 a 25 %.
* **¿Se presta menos en el norte después de un El Niño?** La diferencia sale en 28 a 34 de cada 100 meses cualesquiera (`credito.md`).
* **El sueldo de Lima y el precio de la comida:** no hay una relación estable (`gente-ninos.md`).
* **Contar emergencias para medir el daño:** cada año se registran más; van las hectáreas.
* **Sitios que no dejan entrar a programas, y no se forzó:** SBS (morosidad por sector), repositorio del SENAMHI, los PDF del BCRP, el buscador de El Peruano, el portal del ENFEN en bloque, un cuadro de MIDAGRI que pide usuario.

## Lo que no alcanza, y cómo se sigue
| Medida | Qué le falta | Por qué se cree | Qué se hace ahora | Qué después | Cómo se sabrá |
|---|---|---|---|---|---|
| Alarmas de entrada (S8) | 4 de las primeras 6 fallas entran calladas | Se comparan los días que ya se tenían, y estas empiezan un día nuevo | Un tope para cada día nuevo, sacado de ocho años | Las demás fuentes, una por una | La misma prueba, otra vez, y cuántas alarmas falsas da de 2019 a 2026 |
| Cierres de vía con fecha y alimento | Las vías en concesión, que traen casi toda la papa y el limón, faltan antes de febrero de 2023 | Provías no las atendía | Nada: no hay registro abierto | Juntar cortes nuevos del MTC, que sí las trae desde el 20 de diciembre de 2026 | Ocho cierres separados en Panamericana o Central |
| Precio mayorista de Lima con diez años | Hay siete y medio con la misma encuesta | El SIEA publica desde 2018 | El de chacra, 2001-2015 y 2017-2026 | Pedir al MIDAGRI lo de 2012 a 2018 por transparencia: lo decide P | Una serie que repita 2019 cifra por cifra |
| Hambre y trabajo | Salen cada tres meses, dos o tres después, con 2,6 puntos y 5,2 % de error | Son encuestas | La frase compara dos informes recién publicados | El de octubre a diciembre sale en marzo | Un cambio mayor que el error |
| Lo perdido en estas lluvias | El INDECI abre su base dos veces al año; llega a junio de 2026 | — | El catálogo llega al 27 de octubre | La base que sale a mediados de 2027 | Hectáreas de diciembre a abril |

## Lo que solo existe fuera del repositorio
Todo está en `interrelacion/datos/`; cada archivo tiene su nota `.md`.

| Archivo | Qué es | Peso | ¿Se rehace? | ¿Público? |
|---|---|---|---|---|
| `provias-emergencias.csv.gz` | 12 843 emergencias en vías nacionales, 2018-2026 | 247 KB | **No desde aquí:** su sitio solo contesta desde el Perú | Sí, sin nombres de personas: que se copie. Provías no declara licencia |
| `emmsa-leido.csv` | Lo que dijo el operador del mercado cada día | 5 KB | **No:** pisa lo anterior | Sí: que se copie |
| `via-bloqueos.csv.gz`, `via-estado.csv.gz`, `via-peajes.csv.gz` | Bloqueos, vías cerradas y camiones por peaje | 433 KB | Sí, pero bajando a mano unos 500 PDF | Sí: que se copien |
| `cultivo-perdido.csv.gz`, `emergencias.csv.gz`, `seguro-agricola.csv.gz` | Hectáreas perdidas y dañadas | 2,2 MB | Con una orden | Sí; por el peso, mejor la orden |
| `precio-chacra*.csv.gz`, `insumo-campo.csv.gz`, `siembra-*.csv*`, `campo-*.csv`, `cosecha-mes-1996-1999.csv` | Chacra, insumos, siembras y campo desde 1970 | 2,1 MB | En parte: lo de 2001 a 2015 y los libros viejos se bajaron a mano | Sí: que se copien los de menos de 1 MB |
| `siea-*.csv.gz` | Precios, toneladas y origen | 46 MB | Con una orden, 10 min | Sí, pero no se copia |
| `emmsa.csv.gz`, `agua.csv.gz` | Mercado 2012-2018; represas y ríos | 3,3 MB | Con una orden, horas | Sí, pero no se copia |
| `gente-ninos.csv`, `anchoveta.csv`, `industria-*.csv`, `comida-casa.csv`, `economia-bcrp.csv`, `credito-departamento.csv` | Trabajo, pobreza, pesca, industria, precios y crédito en años de El Niño | 1,2 MB | De las series abiertas del BCRP y del INEI | Sí: que se copien |
| `/home/user/datos/sim/`, banco de S8 | Una ronda con las respuestas de la red guardadas, para romperla | 115 MB | Con una ronda en vivo | No hace falta: el programa va al repositorio |
