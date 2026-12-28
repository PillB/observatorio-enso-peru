# 2026-12-28 · El `robots.txt` de un servidor del Estado no puede volver a detener un pedido sin que falle una prueba

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | La regla es del 26 de octubre y el propietario la repitió el 25 de diciembre: un comando enviado para pegar en una terminal traía su propia revisión del `robots.txt`. `test_public_peru.py` solo miraba el lector común, no a quien lo rodea | `test_nadie_mas_trata_con_robots` |
| R1 | Que falle una prueba si un programa deja de pedirle algo al Estado por su `robots.txt`, o si aparece otra revisión. Sin tocar servidores ajenos, ni la pausa (`Crawl-delay`), ni el «no» de una verificación antirobots. Papeles: QRE y ADV | Las dos caras de cada puerta, en `test_robots_gobierno.py` |
| R2 | No aplica: no hay una fuente nueva ni se hizo un pedido a un servidor del Estado | Sin prueba: servidores de mentira |
| R3 | 1: prohibir la palabra «robots» en el código (rompe a quien lo lee bien). 2: probar solo `Robots.allowed` (es lo que había). Elegida 3: correr los programas enteros contra un servidor que lo prohíbe, y contar por función quién trata con `robots.txt` | `test_un_programa_entero_le_pide_lo_mismo_al_estado` |
| R4 | Dos revisores intentaron volver a poner la revisión sin que se notara: 20 hallazgos, abajo y en el PR | Las pruebas que se nombran |
| R5 | `scrape_ladder.browser_step`, `reach._robots_challenge` y `n8n/lib/robots.js` todavía se detenían en casos del Estado; tres descargas no guardaban la pausa | `test_el_navegador_de_la_escalera_tampoco_se_detiene`, `test_las_descargas_del_estado_no_se_detienen_por_robots` |
| R6 | 1641 pruebas de Python y 49 de n8n. Se deshizo la regla de 110 formas: cada una que vuelve a detener un pedido al Estado hace fallar una prueba. Ninguna función creció en complejidad | La lista, en el PR |
| R7 | T180. Quien agregue un programa que use `robots.txt` tiene que anotarlo a mano. Una lista fija de servidores que no nombre `robots.txt` en el código solo se nota si la fuente está en el registro | `test_el_recolector_pide_una_fuente_del_estado_que_no_estaba_en_el_registro` |
| Aparte | La prueba del recolector en Windows se colgó 15 minutos en `main` y el kit con las muertes (PR 257) no se publicó: el git de Windows pasa cada PDF por `pdftotext` al mostrar un cambio. Se le pide que no convierta nada. En Linux, con esa misma configuración, la prueba convertía un PDF y ahora ninguno | `test_the_branch_never_gets_the_name_of_the_computer` |
| R8 | La regla queda en `AGENT.md`, sección 8. Volver atrás: revertir el commit | `test_agent_md.py` |

## Decision red team

1. Un programa suelto, fuera de `enso/`, trae su propia revisión. Fixed: se mira todo el repositorio, también `n8n`, los flujos y los guiones (`test_nadie_mas_trata_con_robots_fuera_de_python`).
2. Un 401, un 403, un 429, un certificado malo o una pausa larga en `/robots.txt` se toman por un «no». Fixed: once formas de negarse, contra cada programa (`test_al_estado_se_le_pide_aunque_su_robots_diga_que_no`).
3. Por no detenerse nunca, se evade una verificación antirobots. Fixed: sigue siendo un «no» (`test_una_verificacion_y_un_servidor_ajeno_si_detienen`, `test_the_header_alone_is_a_challenge`).
4. La regla se extiende a servidores que no son del Estado. Fixed: la misma prueba pide que un servidor ajeno que lo prohíbe no reciba el pedido.
5. n8n y el recolector del Perú siguen solo los enlaces del mismo servidor, también entre dos del Estado. Gap: es el alcance que ya tenían, no un `robots.txt`, y cambiarlo aumenta los pedidos.
6. Un comando escrito en una conversación no pasa por estas pruebas. Gap: queda en `AGENT.md`, que todo asistente lee primero.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T180 | 2026-12-28 | Una prueba lleva la lista de todo el código que trata con `robots.txt`, función por función y con cuántas veces | Quien agregue o quite una mención, aunque respete la regla, tiene que corregir la lista a mano | La regla ya se perdió una vez por una revisión nueva que nadie notó | Si la lista se corrige más de dos veces en un mes sin que hubiera un error |
