# 2026-12-28 · Unir main a una rama lanzaba seis sondeos que nadie pidió

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | A las 14:30 UTC había 31 corridas en cola y una en marcha, un sondeo de una rama; las pruebas del PR 317, que destraba la publicación, esperaban desde las 14:06. Desde las 14:09, cuatro ramas que unieron main habían lanzado los seis sondeos cada una, sin cambiar ninguna herramienta de sondeo | La lista de corridas de Actions |
| R1 | Meta: un sondeo corre en una rama solo si alguien lo pide. No cambian el horario, las corridas a mano ni lo que mide cada uno. Puertas ARC y QRE | La de R5 |
| R2 | El filtro `paths` mira los archivos del push, y una unión los trae todos: el PR 282 cambió los seis flujos | `git log` de los flujos |
| R3 | Saltar los commits que empiezan con «Merge»: se escapa una unión seguida de otro commit. Quitar el `push`: obliga a lanzarlos a mano, y no toda sesión puede. Elegida: una marca en el mensaje | T145 |
| R4 | ¿Y si la marca se olvida? La corrida sale saltada, sin gastar máquina, y dice por qué en el flujo. ¿Y si la unión trae un mensaje con la marca? Solo cuenta el último commit del push | T145 |
| R5 | La condición en el trabajo de los seis flujos | `test_a_probe_runs_on_a_push_only_when_asked` |
| Causa | El tope de 20 trabajos a la vez es de la cuenta, no del repositorio. Los equipos llevan un número seguido: de 13:56 a 15:52 UTC subió 341 y solo 45 fueron nuestros. Que cada número sea un trabajo es una deducción: el 23-12, con este repositorio casi solo, 89 trabajos ocuparon 106 números | Los trabajos de esas corridas (`runner_name`) |
| Lo demás que se podía recortar | Accesibilidad va con los recorridos (`ci` pasa de 5 trabajos a 4), y dos flujos del Tablero cancelan la corrida vieja de su PR. No se tocó el kit del recolector (5 trabajos): sus rutas cubren cada archivo que lleva, y una prueba lo exige | T146; `test_the_browser_job_runs_every_browser_test_on_one_machine`, `test_a_new_commit_cancels_the_older_run_of_its_pull_request` |
| Entradas de rondas | Seis de los nueve PR abiertos chocaban con este solo en `docs/ROUNDS.md`, y las filas nuevas de `docs/TRADEOFFS.md` chocan en GitHub, que no usa `merge=union`, y cada unión repetía unos 17 minutos de pruebas. Desde ahora, un archivo por ronda, con sus compensaciones (lo previsto en T11) | `git merge-tree` de cada PR contra este |
| R6 a R8 | La siguiente unión de main en una rama debe mostrar los seis saltados | Sin prueba: se mira en Actions |

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T145 | 2026-12-28 | Los seis sondeos (`probe-sources`, `probe-feeds`, `scrape-ladder`, `capture-fixtures`, `device-screens` y `memoria-cosecha`) solo miden en un push a `claude/**` si el mensaje del último commit lleva «[medir]» | Quien cambie una herramienta de sondeo y olvide la marca ve la corrida saltada y tiene que subir otro commit o lanzarla a mano | Unir main a una rama trae esos archivos y lanzaba los seis: el 28-12-2026, tres ramas pusieron 18 sondeos que nadie pidió en la cola de GitHub, delante de la prueba que destrababa la publicación | Si GitHub deja de limitar cuántas máquinas da a la vez |
| T146 | 2026-12-28 | Las pruebas de accesibilidad (axe) corren en el mismo equipo que los recorridos, no en otro en paralelo. Son las mismas pruebas | Con equipos libres, el trabajo de navegador tarda unos tres minutos más (17 en el PR 326, contra 14 en el 327 el mismo día), y ya no se ve de un vistazo cuál de las dos falló: lo dice el nombre de la prueba | La cuenta tiene un tope de 20 trabajos a la vez para todos sus repositorios. El 28-12-2026 cada equipo se esperó 25 minutos (mediana), y el de accesibilidad trabajaba 2, casi todo en prepararse | Si la cuenta pasa a un plan con más equipos a la vez |
