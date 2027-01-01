# Lo que la ronda de «Cómo se conecta» necesita y no cambia cada día

| Archivo | Qué es | De dónde sale | Cuándo se rehace |
|---|---|---|---|
| `siea-fijo.json.gz` | Los mercados habituales de cada alimento, el peso de cada variedad y los nombres que usa la fuente, con la historia hasta el 30 de diciembre de 2026 | SIEA, MIDAGRI, con `tools/cadenas_datos.py` | Si se decide cambiar los pesos o aceptar un nombre nuevo |
| `rutas-a-lima.csv`, `rutas-a-lima.json.gz` | La ruta más rápida y la segunda desde cada provincia hasta el mercado mayorista, y su trazo | © colaboradores de OpenStreetMap, con licencia ODbL: quien la use debe nombrarlos. Con `tools/cadenas_rutas.py` | Si cambia el mapa |
| `vias-mimp.csv` | Cuántas vías nacionales estaban cortadas en cada conteo de 2025 y 2026 | Centro de emergencias del MTC, copiado por el MIMP en sus boletines | No cambia |
| `feriados.csv` | Feriados y días no laborables de 2019 a 2027: para quién es cada uno, dónde y con qué norma | Leyes y decretos supremos, con su dirección en cada fila | Cada diciembre, o si cambia la ley. Un proyecto de 2026 pasaría siete a los lunes: no es ley |
| `canasta-kilos.csv` | Los alimentos básicos de cada departamento y cuántos kilos come al año una persona | Enaho 2025 del INEI, los mismos kilos de la pantalla Alimentos (`public/assets/tablero/alimentos/precios.json`) | Cuando la pantalla cambie de Enaho |

Por qué así: `docs/tablero/cadenas/datos.md`.
