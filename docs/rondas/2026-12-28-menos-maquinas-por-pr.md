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
| Entradas de rondas | Seis de los nueve PR abiertos chocaban con este solo en `docs/ROUNDS.md`, y cada unión repetía unos 17 minutos de pruebas. Desde ahora, un archivo por entrada (lo previsto en T11) | `git merge-tree` de cada PR contra este |
| R6 a R8 | La siguiente unión de main en una rama debe mostrar los seis saltados | Sin prueba: se mira en Actions |
