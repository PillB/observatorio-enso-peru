# 2026-12-28 · Una prueba del recolector se colgaba a veces en Windows

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | «unit (windows-latest)» agotó sus 15 minutos en `main` y en el PR 325 el mismo día; otras once corridas del día pasaron en un minuto | Los dos registros acaban en la misma prueba y dejan vivo un `pdftotext` |
| R1 | Meta: la prueba no abre ningún conversor. Puerta QRE | La de R5 |
| R2 | `git log -p` pasa cada archivo por el conversor de texto que tenga Git, y Git para Windows trae uno de PDF. La rama de esa prueba tiene un PDF. Por qué no termina a veces no se halló: no hay un Windows a mano | Con un conversor de PDF puesto en Linux, la prueba también lo llama |
| R3 | Más plazo o repetir la corrida: esconden la causa. Elegida: `--no-textconv`, que además busca el nombre del equipo en los bytes que se publican, y no en su traducción | R5 |
| R4 | ¿Y si alguien quita la opción? Todo equipo corre ahora la prueba con un conversor que falla | R5 |
| R5 | Una opción en `git log` y el conversor de prueba | `test_the_branch_never_gets_the_name_of_the_computer`, que falla sin la opción |
| R6 a R8 | Las corridas siguientes de Windows no deben pasar de dos minutos | Sin prueba: se mira en Actions |
