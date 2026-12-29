# Boletín: publicación real del 10 de noviembre de 2026

Copias de lo que publicó el sitio el 2026-11-10 a las 15:31 UTC (publicación `20261110T1531Z-a8057f2a`), para las
pruebas del boletín (`test_boletin.py` y los recorridos `test_boletin_*` de `test_browser.py`):

- `feed-alertas-2026-11-10.json`: el grupo «alertas» de `data/feed.json`, sin `detail` ni `text` (no se usan).
- `cambios-ediciones-73-86.csv`: los 44 cambios inmediatos a naranja o rojo de las ediciones 73 a 86 (20 al 24 de diciembre
  de 2026). `instituciones` dice cuántas daban ese aviso cuando salió («una» o «dos o más»). Cuenta instituciones, no
  canales: la lista, los mapas y el Telegram del SENAMHI son una; el INDECI es otra, aunque repita un aviso del SENAMHI. Una
  copia que no dice el nivel no cuenta (como la del INDECI del aviso N° 533, en la edición 82). Se revisó a mano el 25 de
  diciembre con las entradas que el sitio había leído hasta cada edición. Vacío: el aviso ya no estaba en ninguna copia
  guardada. Es la cuenta de [T18](../../../../docs/rondas/2026-12-28-por-que-canal-se-supo.md).
- `oficial-2026-11-10.json`: `official` y el estado de `freshness.items` de `data/dashboard.json`.
- `escenario-distritos-2026-11-10.json`: `data/escenario-distritos.json` (escenario N° 102 del CENEPRED).
