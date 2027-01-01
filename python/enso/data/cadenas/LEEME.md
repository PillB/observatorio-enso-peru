# Lo que la ronda de «Cómo se conecta» necesita y no cambia cada día

| Archivo | Qué es | De dónde sale | Cuándo se rehace |
|---|---|---|---|
| `siea-fijo.json.gz` | Los mercados habituales de cada alimento, el peso de cada variedad y los nombres que usa la fuente, con la historia hasta el 30 de diciembre de 2026 | SIEA, MIDAGRI, con `tools/cadenas_datos.py` | Si se decide cambiar los pesos o aceptar un nombre nuevo |
| `rutas-a-lima.csv`, `rutas-a-lima.json.gz` | La ruta más rápida y la segunda desde cada provincia hasta el mercado mayorista, y su trazo | © colaboradores de OpenStreetMap, con licencia ODbL: quien la use debe nombrarlos. Con `tools/cadenas_rutas.py` | Si cambia el mapa |
| `vias-mimp.csv` | Cuántas vías nacionales estaban cortadas en cada conteo de 2025 y 2026 | Centro de emergencias del MTC, copiado por el MIMP en sus boletines | No cambia |
| `feriados.csv` | Feriados y días no laborables de 2019 a 2027: para quién es cada uno, dónde y con qué norma | Leyes y decretos supremos, con su dirección en cada fila | Cada diciembre, o si cambia la ley. Un proyecto de 2026 pasaría siete a los lunes: no es ley |
| `alzas.json` | Qué pasó una semana después de 142 alzas de golpe en 31 verduras, y en una semana cualquiera, con su frase y su firma | SIEA, con `python -m enso.cadenas.alzas CARPETA` | Cada enero. Al volver a contar se borran la frase y la firma: las pone quien valida. Con más de 400 días no sale ningún aviso |
| `limon-lluvia.json` | La lluvia de cada semana en los campos de limón de Sullana desde noviembre de 2006, la cosecha de limón del país por mes desde 2007, la frase y su firma | NASA IMERG (CC BY 4.0) y Banco Central, serie PN01788AM | Si un año pasa los 400 mm y la frase no lo nombra, la ronda se detiene ahí y lo dice |
| `menos-llega.json` | Cuánto más arriba suele estar el precio una semana después de que llega menos, en 25 verduras que no son las cinco, con sus dos frases y su firma | SIEA, con `python -m enso.cadenas.menos_llega_semana CARPETA` | Cada enero, con la pregunta escrita otra vez: 2026 ya se abrió |
| `canasta-kilos.csv` | Los alimentos básicos de cada departamento y cuántos kilos come al año una persona | Enaho 2025 del INEI, los mismos kilos de la pantalla Alimentos (`public/assets/tablero/alimentos/precios.json`) | Cuando la pantalla cambie de Enaho |
| `cultivos-casos-calor.csv.gz`, `cultivos-casos.json` | La temperatura de cada semana de 1998 y de 1983 en los campos de cada cultivo, con lo usual de esos días; y quién firmó los tres casos, y de qué alimentos | SENAMHI, PISCOt, con `python -m enso.cadenas.cultivos_casos` | Cuando se sume otro año caliente. Si cambia, se borra la firma |
| `midagri-papa.csv.gz` | Hectáreas y toneladas de papa cosechadas cada mes en Lima, Ica y Arequipa, de 2017 a octubre de 2026: la primera cifra y la de un año después | MIDAGRI, boletín «El Agro en Cifras» y anuarios, con `python -m enso.cadenas.cultivos siembras` | No hace falta: la ronda suma los meses nuevos en la rama |
| `cultivos-frescas.csv` | Las provincias que mandan a Lima y no están en la tabla de límites: cuánto mandan y cuánto más caliente que su promedio llega a estar su parte baja | SIEA, censo de 2012 y temperatura estimada, con `python -m enso.cadenas.cultivos aprende` | Cada año, con la receta |
| `cultivos-valles.csv` | Los distritos de costa de las provincias que siembran papa abajo y arriba, con la altura de su capital | Compendios del INEI: Provincias de Lima 2007 y Arequipa 2010 | Si se suma otro lugar así a la tabla de límites |

Por qué así: `docs/tablero/cadenas/datos.md`.
