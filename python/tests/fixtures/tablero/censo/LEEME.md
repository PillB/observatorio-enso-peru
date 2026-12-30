`repaso.json`: qué filas tenía cada una de las 41 lecturas del tablero del 29 y el 30 de diciembre de 2026, sacadas de la memoria que el
robot guarda en la caché de Actions. Solo están las 1.922 filas que alguna vez entraron o salieron; otras 1.871 estuvieron siempre.
Lleva códigos y nombres de fila, no valores.

`entran` y `salen` son respecto de la lectura anterior. Lo esperado en `test_tablero_censo.py` se buscó a mano en ese repaso: qué salió, si
volvió y si la fuente lo seguía dando.
