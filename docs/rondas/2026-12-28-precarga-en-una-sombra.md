# 2026-12-28 · El navegador de la escalera ya no precarga una ruta prohibida que viene en una sombra

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | `test_browser_step_finds_the_hidden_api_and_honors_robots` fallaba de vez en cuando, solo con la máquina cargada: el servidor recibía `/private/sombra`, que su `robots.txt` prohíbe. Es de antes del PR 284: con el código de `main` pasa igual, 3 de 3 veces, si el HTML se corta justo antes de la sombra | La misma prueba |
| R1 | Que en un servidor ajeno nunca se precargue lo que su `robots.txt` prohíbe, y que la prueba no dependa de la suerte. Papeles: QRE y ADV | `test_a_preload_rule_in_a_shadow_never_reaches_the_server` |
| R2 | No aplica: no hay una fuente nueva | Sin prueba: servidores de esta misma máquina |
| R3 | 1: apagar la precarga con una opción de Chromium (se probaron seis y ninguna lo hace). 2: que el guion de la página vea la sombra (el lector de HTML no avisa cuando la crea). Elegida 3: cambiar el HTML al llegar, solo si trae una sombra declarativa | `test_only_a_page_with_a_shadow_is_rewritten` |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | El código decía que cambiar el HTML «deja colgados los iframes de otro sitio». La causa es otra: Chromium protege la red local, y a una página cambiada no le deja abrir un marco de esta misma máquina. Sin esa protección el marco se abre. Entre sitios de internet no se aplica | La prueba nueva pone el marco en una página que no se cambia |
| R6 | Sin el cambio, la prueba nueva ve salir los dos pedidos, el de la sombra abierta y el de la cerrada. Si se cambian todas las páginas, fallan dos pruebas. Una página que nunca termina de llegar se corta en el mismo plazo que antes | `test_scrape_ladder.py` |
| R7 | T211 | Compensaciones |
| R8 | Volver atrás: revertir el commit. La herramienta corre a pedido, no en la publicación | `scrape-ladder.yml` |

## Decision red team

1. Una sombra declarativa cerrada, que el guion no puede ver nunca. Fixed: la prueba nueva trae una.
2. La página viene comprimida y con su largo en la cabecera. Fixed: el servidor de la prueba comprime y dice el largo.
3. La palabra viene en mayúsculas o escrita dentro de otro guion. Fixed: no se distingue, y se cambia en toda la página.
4. Una página escribe la palabra con entidades de HTML, o en UTF-16, y además usa una sombra. Gap: lo que salga aparece en `unchecked`, como antes.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T211 | 2026-12-28 | Leer entero el HTML de cada página antes de dárselo al navegador, y cambiarlo si trae una sombra declarativa | En esas páginas, la copia guardada dice `speculation-rules` donde decía `speculationrules` | Son pocas, y esa palabra no trae ningún dato | Si Chromium ofrece una opción para apagar la precarga |
