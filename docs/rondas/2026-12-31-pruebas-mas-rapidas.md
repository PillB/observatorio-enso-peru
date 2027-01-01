# 2026-12-31 · Las pruebas de cada PR tardaban una hora

**Pedido.** Que las pruebas y la publicación pasen menos tiempo en la cola y corriendo, sin perder ninguna comprobación. Medir antes y después.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se leyeron las últimas 1000 corridas, del 30 de diciembre 11:07 al 31 de diciembre 15:00 de Lima. Usaron 253 horas de máquina: 119 el navegador de cada PR, 47 las pruebas sin navegador y 26 las dos Mac de tormentas. El 28 de diciembre se había dejado el navegador en un solo equipo por la cola: abajo, por qué cambia | `test_the_browser_job_runs_every_browser_test_between_its_machines` |
| R1 | Meta: corren las mismas pruebas, una vez cada una, y el PR sabe su resultado en la mitad del tiempo | `test_the_parts_together_are_the_whole_suite_and_none_runs_twice` |
| R2 | GitHub da 20 equipos a la vez en una cuenta gratuita, 5 de ellos macOS, y 40 en la cuenta Pro ([límites](https://docs.github.com/en/actions/reference/limits)). Con una ruta puesta, Playwright apaga la caché del navegador ([red](https://playwright.dev/python/docs/network)). Partir la suite entre equipos es lo que Playwright recomienda ([partes](https://playwright.dev/docs/test-sharding)) | Sin prueba: es lectura |
| R3 | Las rutas, abajo. Se repitió la cola de esos dos días con cada una | Sin prueba: es una simulación |
| R4 | Equipo rojo, abajo | `test_cada_contexto_recibe_lo_suyo_y_al_cerrarse_vuelve_el_sitio`, `test_si_quien_lo_tomo_murio_se_hace_de_nuevo` |
| R5 | Cinco cambios, abajo | `test_sitio_local.py`, `test_entre_todos.py`, `format.test.mjs` |
| R6 | Las 2500 pruebas de navegador que se pueden comparar suman 124 minutos en la máquina de desarrollo; las mismas sumaron 211 y 230 en dos corridas de GitHub del 30 de diciembre. No es la misma máquina: la carga suelta, medida antes y después en la misma, bajó de 3,2 a 1,7 segundos. Ocho cambios a propósito, y los ocho hacen fallar una prueba | Las de R1, R4 y R5 |
| R7 | Si alguien cambia el número de partes en un solo lugar, o pide una parte que no existe, la prueba falla | `test_the_browser_job_runs_every_browser_test_between_its_machines` |
| R8 | Medido en GitHub el 1 de enero: las tres partes tardaron 16, 16 y 19 minutos a la vez; antes, 66 de mediana en un equipo. Sumadas, las pruebas bajaron de 256 a 176 minutos. Son las mismas 2944, con las mismas 33 omitidas. El límite de 45 minutos por parte reemplaza el de 150 que la PR 590 puso al equipo único | Sin prueba: es un informe |

## Los cinco cambios

1. **El programa del Tablero.** Escribía miles de números por carga y armaba el formato en cada uno, que cuesta unas veinte veces más que usarlo. También
   revisaba el mismo día una vez por indicador y juntaba la misma lista cientos de veces. Ahora guarda los tres. La carga con cuatro
   pruebas a la vez bajó de 3,2 a 2,5 segundos, y a las personas también les abre antes.
2. **El servidor de las pruebas** (`sitio_local.py`). Las respuestas de mentira salen del servidor y no de `page.route`, así que el navegador guarda el
   programa entre una carga y otra. De 2,5 a 1,7 segundos.
3. **Las cuentas largas** (`entre_todos.py`). El simulador de formatos del tablero tarda 95 segundos y lo repetía cada uno de los cuatro procesos. Ahora se lo reparten: sus pruebas bajaron de 111 a 35 segundos en la misma máquina.
4. **Tres equipos para el navegador** (`partes.py`). Cada prueba cae en uno según su nombre.
5. **Las Mac de tormentas**, en su propio flujo, que no se enciende con un cambio en los contratos del tablero. 29 de 61 corridas eran por eso.

## Rutas

Se volvió a pasar por la cola lo que se pidió esos dos días, con 20 equipos y 5 Mac. La cola de verdad fue más larga que la simulada.

| Ruta | Horas de máquina | El PR sabe su resultado: la mitad / 9 de cada 10 |
|---|---|---|
| Como estaba | 245 | 51 / 76 min |
| Solo partir en tres equipos | 251 | 24 / 30 min |
| Solo pruebas más baratas, en un equipo | 174 | 31 / 45 min |
| **Las dos cosas** | 181 | 16 / 20 min |
| Solo pasar a la cuenta Pro, con 40 equipos | 245 | 49 / 74 min |

- Juntar varios PR en una corrida: la [cola de fusión](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/merging-a-pull-request-with-a-merge-queue) de GitHub
  no se probó: hay que ver primero si una cuenta personal la tiene. Hecha a mano, cuando falla no dice de quién es la falla.
- Correr solo las pruebas de lo que cambió: 12 de 217 corridas no tocaban nada que vea el navegador. Se gana poco y se puede dejar pasar una falla.
- Correr en la computadora del propietario: el repositorio es público, y un PR ajeno correría código ahí.

## Equipo rojo

| Cómo podría fallar | Qué pasa |
|---|---|
| 1. Una prueba no cae en ninguna parte, o falta una parte | Fixed: `test_the_parts_together_are_the_whole_suite_and_none_runs_twice` y `test_the_browser_job_runs_every_browser_test_between_its_machines` |
| 2. La respuesta de una prueba le llega a otra | Fixed: `test_cada_contexto_recibe_lo_suyo_y_al_cerrarse_vuelve_el_sitio` |
| 3. La caché esconde que la página no volvió a pedir un dato | Fixed: solo se guarda `/assets/`, `test_solo_el_programa_queda_guardado_en_el_navegador` |
| 4. Muere el proceso que hacía un pedazo de una cuenta larga | Fixed: otro lo hace, `test_si_quien_lo_tomo_murio_se_hace_de_nuevo` |
| 5. Guardar los formatos cambia cómo se escribe un número | Fixed: `format.test.mjs`, y 60 combinaciones comparadas con el de antes |
| 6. De una respuesta con error que la página no lee, Chromium nunca avisa que terminó, y la prueba espera sin fin | Fixed: `asentada` cuenta el error como contestado; falló en 4 pruebas y ya pasan |

## Lo que se cede

| N.º | Fecha | Decisión | Qué se pierde | Por qué | Cuándo revisarla |
|---|---|---|---|---|---|
| T1120 | 2026-12-31 | El navegador de cada PR usa tres equipos y no uno | Unos 2 minutos y medio más de máquina por corrida, y tres turnos en la cola | El resultado llega en un tercio del tiempo aun con la cola de esos días | Si las corridas esperan más de 20 minutos por equipo |
| T1121 | 2026-12-31 | Un cambio que solo toca los contratos del tablero, el contenedor de Google o el respaldo de n8n ya no se prueba en una Mac | Una falla que solo salga en una Mac y venga de esos archivos se vería en el PR siguiente que cambie el programa | Son datos y programas de Linux, y se siguen probando ahí | Si un contrato pasa a depender del equipo |
| T1122 | 2026-12-31 | Las respuestas de mentira no pasan por Playwright, salvo las que cortan o cuelgan la conexión | `page.route` sobre la API en una prueba nueva sigue sirviendo, pero apaga la caché de esa página y la vuelve lenta | Era la mitad del tiempo del tablero | Si Playwright deja de apagar la caché |
