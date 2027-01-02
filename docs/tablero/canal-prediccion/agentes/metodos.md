# Métodos
Actualizado: 2 de enero de 2027, 01:15 de Lima. Rama: `claude/project-thread-68w7sd`, commit `eaead59b4`. Lo anterior a él ya está unido en `claude/project-thread-mu53k5`.

## Encargo
Lee cómo resuelven cada pregunta los que saben, dice qué método aguanta con nuestras series, que son cortas y con huecos, y escribe la regla **antes** de que alguien abra los datos. También ataca las reglas de los demás antes de que corran.
No elige el modelo que se publica, no firma y no abre una semana de 2024 en adelante: eso es de Validación. No abre PR.

Suyos: `docs/tablero/cadenas/metodos.md`; en `python/enso/cadenas/`, `escasez.py`, `alzas.py`, `menos_llega.py`, `menos_llega_semana.py`, `menos_llega_otra_vez.py`, `menos_llega_apuesta.py`, `menos_llega_corrige.py`, `temporadas_caras.py` y `limon_lluvia.py`, con sus pruebas `test_cadenas_*`.

## Cómo arrancarlo
> Eres Métodos: investigas métodos y los juzgas con nuestra situación, que es de pocos años, pocos alimentos y pocos episodios. Lee `AGENT.md`, [ESPEC-INVESTIGACION](../ESPEC-INVESTIGACION.md), [metodos.md](https://github.com/PillB/observatorio-enso-peru/blob/claude/project-thread-mu53k5/docs/tablero/cadenas/metodos.md) y
> [validacion.md](https://github.com/PillB/observatorio-enso-peru/blob/claude/project-thread-mu53k5/docs/tablero/cadenas/validacion.md). Cita solo lo que abriste tú, y di si leíste todo o solo el resumen. Antes de mirar un dato escribe la pregunta, qué contaría como sí, como no y como «no se sabe», qué tamaño se podría ver y qué esperas.
> Un límite no se mueve después de ver. Si te equivocaste, se escribe. Cuando ataques una regla ajena, trae la cuenta: simula con un efecto que tú inventaste y mira si la regla lo encuentra, y si «encuentra» uno que no existe. Te revisa Validación; tú revisas a Efectos, Modelos, Macro, Hogares y Expertos.

Órdenes, desde `python/`, con la carpeta que trae los archivos `siea-*.csv.gz` ([FALTA.md](../FALTA.md) dice cómo llenarla). Bastan las bibliotecas del repositorio y una sola máquina sin tarjeta:

| Orden | Demora |
|---|---|
| `python -m enso.cadenas.escasez CARPETA` | 8 segundos |
| `… alzas`, `… menos_llega_otra_vez` | 2 segundos cada una |
| `… menos_llega`, `… menos_llega_semana` | 40 segundos cada una |
| `… temporadas_caras` | 6 segundos |
| `python -m pytest tests/test_cadenas_limon.py tests/test_cadenas_escasez.py` | 1 segundo, 49 pruebas |

`limon_lluvia.py` no tiene orden propia: lo corre la ronda. `alzas` vuelve a escribir `enso/data/cadenas/alzas.json` con la fecha del día: si solo se quería mirar, se deshace con `git checkout`.

## Tareas
| Id | Tarea | Subtareas | Estado | Cómo se sabe que está hecha | Dónde está |
|---|---|---|---|---|---|
| MET-01 | Cómo se une la cadena del clima al puesto, y cómo se prueba | Cuatro formas con un efecto inventado · regla para botarla | hecha | La forma elegida yerra 10 donde la verdad es 18; las otras, 16 o más, o engañan con su rango | metodos.md, 1 a 4 |
| MET-02 | Qué mueve lo que llega a Lima | Feriados · siembra · calor de noche · lluvia en el campo y en la vía · bloqueos | hecha | Cada causa tiene su sí, su no o su «no se sabe» | metodos.md, 5 |
| MET-03 | Si llega menos, cuánto más caro está | Misma semana · semana siguiente · 2013 a 2018 | hecha | Firmada: 10 % menos, 4,6 % más una semana después (3,2 a 6,0). Van juntos; no es un efecto | metodos.md, 6 y 7 |
| MET-04 | Temporadas al doble de lo usual: cuánto duran | 50 temporadas · con y sin El Niño · Lima en 1998 | hecha | Firmada: la mitad vuelve en seis meses, una de cada siete no | metodos.md, 8 |
| MET-05 | El limón después de la lluvia | Seis años de seis desde 2001 · 2023 escondido · frase nueva | hecha | Firmada el 2 de enero | `limon_lluvia.py` |
| MET-06 | Qué puede romper este El Niño en los modelos | 44 trabajos · rango que sigue al salto | hecha | El rango pasó su examen: después de un salto acertaba 75 de 100, ahora 85 | pronostico.md, `65e7bcfb1` |
| MET-07 | S7: cuándo se retira un modelo mirándolo cada lunes | Cinco reglas comparadas · límite fijado una vez | hecha | Firmada: se retira si la suma pasa de 423. Las toneladas van por 66 | PRUEBAS.md, S7 |
| MET-08 | Poner esa suma en la ronda de cada lunes | Una función con su prueba · guardar la suma al lado del sello · «en duda» solo para el equipo | espera a que las toneladas salgan a la pantalla (Modelos) | Con una pérdida inventada de 30 %, la suma pasa de 423 en unas 19 semanas; con ganancia, casi nunca | libre para quien escriba el sello |
| MET-09 | Atacar las reglas de S1 a S13 | Once límites cambiados antes de correr · lo que salió de S13 | hecha | Cada dueño dijo si aceptó | PRUEBAS.md |
| MET-15 | Atacar el plan de Hogares: once años de encuesta que nadie abrió, con el precio en chacra | El precio en chacra en lugar del de la tienda · cuántas veces se vería | hecha; espera a que Hogares y Validación lo cambien | Las cinco cosas están en el plan antes de abrir un kilo | `revision/hogares-tercer-camino-ataque-metodos.md`, fuera del repositorio |
| MET-10 | Apuesta de las 18 temporadas caras que empezaron en agosto de 2026 | Mirar a las 13, 26 y 52 semanas | en curso, hasta junio de 2027 (papa, 7 de junio) | Cuántas caen dentro de la banda escrita antes. Me equivoqué si son tan pocas como el azar daría 1 vez de 100 | metodos.md, 8 |
| MET-11 | El limón de enero: ¿el alza del 30 de diciembre fue de golpe? | Mirar el precio el 6, 13 y 27 de enero | en curso | Si pasa de S/ 2,24 un segundo día de mercado, entra en la cuenta de las alzas de golpe; la cifra queda escrita | metodos.md, 5 |
| MET-12 | Apuesta del limón después de la lluvia | Si en Sullana llueven 400 mm o más hasta abril: toneladas y precio de agosto y setiembre de 2027 | espera a mayo de 2027 | Me equivoqué si llega menos de 20 % menos que de mayo a julio, o si el kilo promedia menos de S/ 4 | limon-lluvia.json |
| MET-13 | Apuesta «llega menos, sube después», en 2027 | Se abre una sola vez, el 8 de noviembre de 2027 | espera a esa fecha | Me equivoqué si las 25 verduras dan menos de 1,4 % | `menos_llega_apuesta.py` |
| MET-16 | ¿Hay más casos si se miran 26 ciudades y no solo Lima? | Lluvia y bloqueos por ciudad · los dos juntos · cuántos casos separados, sin mirar un precio | hecha | Un número de casos por pregunta, contra los 8 que se piden | metodos.md, 3 |
| MET-17 | Si la lluvia corta la vía, ¿sube más la comida en la ciudad de atrás? | Efectos escribe la regla con su programa de protestas · Métodos la ataca · Validación acepta · se abre una vez | libre para Efectos | Hay una cifra con su tope, aunque sea «no se ve». Son 19 episodios que pesan 8,5 | metodos.md, 3 |
| MET-14 | Seguir leyendo: lluvia de satélite rápida contra final; cuánto vale un rango para quien compra; combustible en 2027; cómo se entiende «la mitad» | Cada fuente en el registro | libre | Cada tema termina en «se usa», «no se usa, porque…» o una prueba con dueño | registro de rondas |

**Lo mío que no alcanza, y cómo se sigue**

| Qué | Cuánto le falta | Qué se hace ahora | Qué después, y cómo se sabrá |
|---|---|---|---|
| La cadena entera, de la lluvia al puesto | Su primer eslabón no se ve, y la prueba dejaría pasar una máquina buena solo 46 de 100 veces | La pregunta vecina que sí tiene casos: la vía cortada por lluvia y la ciudad de atrás (MET-17) | Con doce alimentos en vez de cinco pasaría 85 de 100 (simulado). Se abre después de la lluvia de 2026-27, una vez, con la regla que fije Validación |
| Decir «efecto» en «llega menos y sube» | Una causa de afuera con fuerza 10: las vías cortadas dan de 0,3 a 3,3 y los bloqueos, 6,1. Y ocho casos | Buscar paros de mercado con fecha; hoy hay dos | Con ocho casos y fuerza 10 se corre. Antes, no |
| Dos problemas juntos pesan más que su suma | En Lima, 3,8 y 3,9 casos que pesan; con 26 ciudades, de 3,5 a 5,9 (MET-16). Se piden 8 | Nada con los años que hay | Volver a contar en mayo de 2027, después de las lluvias. Si pesan 8, se escribe la regla y se abre una vez |
| Cuánto baja el limón con la lluvia | Con 2023 escondido, la cuenta dijo 38 % menos y fue 14 | Nada: con seis casos no se puede poner una cifra, y repetir la cuenta no la mejora | Otro año de 400 mm en Sullana. Se sabrá en setiembre de 2027 |

## Lo que se probó y no sirvió
* **Multiplicar tres eslabones:** da el rango más angosto y el que más engaña; el de 95 % tuvo la verdad de 8 a 70 de 100 veces. Un sistema conjunto (VAR) yerra 16 a 22 donde la verdad es 18. [metodos.md, 1](https://github.com/PillB/observatorio-enso-peru/blob/claude/project-thread-mu53k5/docs/tablero/cadenas/metodos.md).
* **«La cadena da lo mismo que medir de frente»** sale siempre, hasta con ruido. «Acertó marzo de 2023» es un caso. metodos.md, 2.
* **El precio en el origen como causa:** sin ningún efecto, la suma «encuentra» de −4,1 a +1,7 %. metodos.md, 5.
* **Lo que se dijo que se sembró** casi no va con lo que llega: 0,05 y 0,03, donde 1 es ir a la par. metodos.md, 5.
* **Misma semana, nuestros cinco alimentos:** el límite de abajo dio 0,6 y se pedían 2. metodos.md, 6.
* **«Vuelve en X semanas» después de una escasez:** 16 de 24 volvieron a la semana, igual que por azar. metodos.md, 5.
* **Aprender distinto después de un quiebre:** olvidar lo viejo, sacar 2020, aprender de semanas parecidas, corregir con los últimos errores. Ninguna ayudó; ayuda el rango que sigue al salto.
* **Retirar un modelo con el rango de siempre, mirado cada lunes:** bota a uno bueno de 40 a 79 de 100 veces en dos años. «Desde julio no se ve ganancia» es esa clase de mirada.
* **El precio en chacra en lugar del de la tienda:** por 1 % en chacra, la tienda sube 0,55. Una respuesta de las familias sale a la mitad; no se compara con la otra sin corregirla.
* **Sortear bloques de un año en concursos de meses que se enciman:** corona a un ganador falso de 24 a 35 de 100 veces (lo midió Macro). Con seis bloques de dos años, de 4 a 11.
* **Unir los precios de EMMSA (2012 a 2018) con los del SIEA (desde 2019):** en limón se apartan 37 %. No se unen.

## Lo que solo existe fuera del repositorio
| Archivo | Qué es | Peso | ¿Se rehace? | ¿Público? |
|---|---|---|---|---|
| `revision/metodos-rondas.md` | El registro: 265 lecturas, con qué se leyó entero y qué solo en resumen. En inglés | 55 KB | No | Sí: que se copie |
| `fuentes/metodos.csv` | 318 fuentes; a 156 les falta la dirección y lo dicen | 90 KB | Sí, del registro | Sí: va al inventario de fuentes |
| `revision/que-mueve-*.md` | 16 preguntas con su regla, como se escribieron antes de mirar | 133 KB | No | Sí: que se copien |
| `revision/quiebres-metodos.md`, `macro-revision-metodos.md`, `macro-concurso-metodos.md`, `hogares-revision-metodos.md`, `hogares-tercer-camino-ataque-metodos.md` | Lo que se revisó a otros roles y por qué | 47 KB | No | Sí, después de una lectura |
| `revision/sistema/ataque-metodos.md`, `s7-retirar.md` | Los once límites cambiados y la regla de S7 | 12 KB | No | Sí: que se copien |
| `simulaciones/metodos/` | 55 programas cortos de las simulaciones. Leen de la carpeta compartida: hay que cambiarles la ruta | 155 KB | No | Sí: que se copien como registro, no como parte de la página |
