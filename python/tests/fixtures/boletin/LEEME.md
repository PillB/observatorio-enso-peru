# Boletín: publicación real del 10 de noviembre de 2026

Copias de lo que publicó el sitio el 2026-11-10 a las 15:31 UTC (publicación `20261110T1531Z-a8057f2a`), para las
pruebas del boletín (`test_boletin.py` y los recorridos `test_boletin_*` de `test_browser.py`):

- `feed-alertas-2026-11-10.json`: el grupo «alertas» de `data/feed.json`, sin `detail` ni `text` (no se usan).
- `oficial-2026-11-10.json`: `official` y el estado de `freshness.items` de `data/dashboard.json`.
- `feed-alertas-2026-12-24.json`: las 60 entradas de «alertas» de `data/feed.json` del 24 de diciembre de 2026 (20:26,
  Lima), sin el texto; de `detail` queda solo `zones`, que dice si los mapas del SENAMHI respaldan un aviso. Es para las
  pruebas de «leído solo en…» (`enso/corroboracion.py`). Las zonas de ese día no traen `fen`, el fenómeno de los mapas: la
  prueba lo agrega.
- `cambios-ediciones-73-86.csv`: los cambios rojos o naranjas de esas ediciones y si, al salir, el aviso estaba en un solo
  canal. Se obtuvo aplicando la regla a las entradas que el sitio ya había leído en cada edición: cada una cuenta desde la
  edición en que salió como «aviso nuevo», no desde su propia fecha (el COEN N° 258 es del 23, y se leyó en la 81, la
  siguiente a la que publicó los huaicos). «Sin revisar»: el aviso ya no está en ninguna copia guardada.
- `escenario-distritos-2026-11-10.json`: `data/escenario-distritos.json` (escenario N° 102 del CENEPRED).
