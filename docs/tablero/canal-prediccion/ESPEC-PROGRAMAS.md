# Especificación de los programas

## Dónde está cada cosa

| Parte | Archivos | Quién la cambia |
|---|---|---|
| Leer fuentes | `python/enso/cadenas/datos_*.py`, `cultivos_*.py` | Datos, Cultivos |
| Juntar y correr la ronda | `refresco.py`, `ronda.py`, `series.py`, `python/tools/cadenas_refresca.py` | Dirección |
| Pronosticar | `pronostico*.py` | Modelos |
| Firmar | `firma_*.py`, `python/tools/cadenas_valida.py` | Validación |
| Medir efectos | `efectos*.py`, `flete.py`, `escasez.py`, `menos_llega*.py` | Efectos, Métodos |
| Economía y hogares | `macro_*.py`, `hogares*.py` | Macro, Hogares |
| Armar el documento | `documento.py`, y las partes firmadas de `python/enso/data/cadenas/partes/*.json` | Dirección |
| Revisar el documento | `public/assets/js/tablero/cadenas/documento.js`, `reglas-*.js` | Quien trae la parte, con la firma de Validación |
| Dibujar | `public/assets/js/tablero/cadenas/*-modelo.js` (cuentas), `*-dice.js` (frases), `*-vistas.js` (dibujo); `public/assets/css/tablero/cadenas.css` | Diseño |
| Pruebas | `python/tests/test_cadenas*.py`, `python/tests/js/tablero-cadenas*.test.mjs` | Quien hace la parte |

## Cómo se escribe

* [`AGENT.md`](../../../AGENT.md) completo. Ninguna función pasa de 10 de complejidad: `cd python; python -m tools.complexity`.
* Cada cifra de la pantalla sale del documento. Ninguna se escribe en el JavaScript.
* Las cuentas, las frases y el dibujo van en archivos distintos.
* Una prueba vale si falla cuando se rompe lo que cuida. Se rompe a propósito y se mira (prueba de mutación).
* `numpy` y `pandas` no están en el grupo «non-browser» de GitHub: una prueba que los usa empieza con `pytest.importorskip`.
* No van al repositorio las descargas crudas ni los pesos de una red. Va el programa que los vuelve a hacer.

## Cómo se corre

```bash
# una vez
python3 -m venv /tmp/venv && /tmp/venv/bin/pip install -r python/requirements-dev.txt -r python/requirements-cadenas.txt -c python/requirements-dev.txt

# siempre
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1

# pruebas de la página: 1 minuto
node --test python/tests/js/*.test.mjs
# pruebas de los programas: unos 10 minutos en cuatro procesos
cd python && ls tests/test_cadenas*.py | split -n r/4 - /tmp/g. && for g in aa ab ac ad; do /tmp/venv/bin/python -m pytest -q $(cat /tmp/g.$g) > /tmp/g.$g.log 2>&1 & done; wait
# páginas públicas en un navegador: 1 a 2 minutos
/tmp/venv/bin/python -m pytest -q -m browser --site-dir=../public tests/test_tablero_publico.py

# la ronda de verdad, en una carpeta vacía: 7 minutos la primera vez, menos de 1 después
python -m tools.cadenas_refresca --rama /tmp/rama
# el calendario adelantado, sobre una rama ya llena y hacia una carpeta nueva
python -m tools.cadenas_futuro --rama /tmp/rama --sale /tmp/futuro --fechas 2027-03-01,2027-08-16,2028-02-01
```

Después de cambiar una regla o una parte, se corre la ronda y su `cadenas.json` se copia a `public/assets/tablero/cadenas/`. Si no, la revisión rechaza la copia vieja y las pruebas de la página fallan por eso.

## Cómo entra un cambio

1. Cada agente trabaja en su rama, con `[skip ci]` en el título de sus commits.
2. La dirección une las ramas, corre todo en su máquina y empuja una sola vez, sin `[skip ci]`, para una sola corrida completa en GitHub.
3. Con todo en verde y el sí de la persona a cargo, se une a `main`. De ahí se publica solo.
4. Después de publicar se abre la página en computadora y teléfono, y se escribe qué se vio.
5. Cada ronda deja su página en `docs/rondas/`, con una prueba por paso, el ataque a las decisiones y lo que se paga.
