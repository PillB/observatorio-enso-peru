# «Pedir datos»: arreglos antes de encenderlo

30 de diciembre de 2026. Una revisión del [PR 486](https://github.com/PillB/observatorio-enso-peru/pull/486#issuecomment-8226684425), hecha después de unirlo,
encontró diez fallas. El botón seguía apagado: nadie las vio. Las diez eran ciertas.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se leyó la revisión y se comprobó cada punto en el código | Sin prueba: es una lectura |
| R1 | Qué cambia y qué no: ninguna cifra ni color del tablero | Sin prueba: es el alcance |
| R2 | Qué hace la limpieza de cada hora y cómo redondea la API las horas de un documento | Sin prueba: son lecturas del código |
| R3 | La reserva gasta el turno desde que entra, en vez de agregar un estado más a la base | `tablero_actualizacion.test.mjs` |
| R4 | Equipo rojo, en la tabla de abajo | `tablero_actualizacion.test.mjs` |
| R5 | El reloj, la API y la página | `tablero-pedido.test.mjs` y `tablero_actualizacion.test.mjs` |
| R6 | En el navegador, y 25 mutaciones a mano: cada una hace fallar una prueba | `test_quien_pierde_por_un_instante_se_entera_si_el_otro_pedido_fallo` |
| R7 | Una base de antes, sin la tabla: ver, pedir y limpiar funcionan | `tablero_actualizacion.test.mjs` |
| R8 | Informe en el PR. Sigue sin probarse contra Cloudflare y GitHub de verdad | Sin prueba: es un informe |

## Los diez puntos

| N.º | Qué pasaba | Qué se hizo |
|---|---|---|
| 1 | En la base en uso no existía la tabla `actualizaciones`, y pedir respondía 503. Las pruebas partían siempre de una base nueva | Fixed: las dos rutas crean la tabla si falta, y la prueba la quita antes |
| 2 | Decía «Llegaron los datos nuevos» aunque fallaran todas las fuentes | Fixed: dice cuántas están al día |
| 3 | «La lectura que se ve» llevaba la hora del servidor | Fixed: lleva la de la pantalla, y avisa si hay una más nueva |
| 4 | De dos pedidos a la vez, si el primero fallaba, al segundo le quedaba «en curso» | Fixed: la ventana vuelve a mirar hasta saberlo |
| 5 | Con la respuesta de GitHub perdida, la corrida no contaba para los topes | Fixed: el reloj la busca; si no la ve, cuenta igual |
| 6 | Una corrida creada justo antes de los 45 minutos podía leer, y se pedía otra | Fixed: cuenta toda la que no terminó desde el minuto 44 |
| 7 | Una corrida en cola 17 minutos salía «en camino» en la ventana y «no llegó» arriba | Fixed: la hora prometida nunca es una que ya pasó |
| 8 | Se prometía un turno que el reloj se saltaba, porque la API redondea a centésimas de hora | Fixed: el cálculo cuenta el redondeo |
| 9 | El usuario y la hora de un pedido quedaban más de un día si nadie volvía a pedir | Fixed: los borra la limpieza de cada hora |
| 10 | La prueba fallaba con Node 24 | Fixed: pide el formato `tap` |

## Segunda lectura, ya publicado

La [lectura del PR 503](https://github.com/PillB/observatorio-enso-peru/pull/503) pidió comprobar cuatro puntos más.

| Qué se dijo | Qué se encontró | Qué se hizo |
|---|---|---|
| El botón puede quedarse en «Pidiendo…» sin haber pedido nada | Cierto: la consulta programada seguía viva al reabrir la ventana. También pasaba si la respuesta traía el mismo texto | Fixed: abrir o pedir cancela la consulta, y el botón cambia solo si el pedido sale |
| Mensajes que se contradicen cuando una corrida se demora | Cierto: pasada la hora prometida, la ventana ofrecía pedir y la cabecera seguía en «en camino» | Fixed: al ofrecer el botón se quita el aviso, y la ventana dice cuál no llegó. «No llegó» pasa a «todavía no llegó» |
| Corridas duplicadas | Cierto en un caso: una de siempre en cola, todavía sin 45 minutos, podía arrancar después y leer. Nunca a la vez: lo impide `concurrency` | Fixed: una en cola cuenta como lectura desde los 30 minutos (T732) |
| Anunciar datos cuando ninguno se puede usar | No aplica: con 0 fuentes al día ya dice «ninguna de las N fuentes está al día» | Nada. Lo comprueba «llegar no es traer datos», en `tablero-pedido.test.mjs` |

Pruebas: `tablero-pedido.test.mjs` y `tablero_actualizacion.test.mjs`. Ocho mutaciones a mano: cada una hace fallar una.

## Equipo rojo

| Cómo podría fallar | Qué pasa |
|---|---|
| Se cierra la página justo después de pedir, para no gastar el turno | Fixed: la reserva ya lo gastó. Antes daba un pedido cada media hora |
| La limpieza borra de una tabla que no existe, y con eso deja de borrar las direcciones IP | Fixed: la limpieza crea la tabla antes |
| La limpieza vacía la tabla entre la lectura y la reserva | Fixed: la reserva no entra, y la persona ve otra vez el botón |
| Volver a mirar cada 3 segundos no termina nunca | Fixed: la reserva deja de decir «en curso» al minuto |

## Lo que se cede

| N.º | Fecha | Decisión | Qué se pierde | Por qué | Cuándo revisarla |
|---|---|---|---|---|---|
| T730 | 2026-12-30 | Si no se sabe si el pedido salió, cuenta como hecho | A quien le pase puede esperar 12 horas sin haber recibido nada | Devolverlo daría pedidos sin tope a quien corte la conexión a tiempo | Si pasa más de una vez al mes |
| T731 | 2026-12-30 | Una corrida sin terminar cuenta como lectura desde un minuto antes de los 45 | Durante unos segundos puede decir «en curso» de una que termina sin leer | A los dos minutos se vuelve a preguntar; pedir otra gastaría una corrida de más | Si cambia `tablero-turno.cjs` |
| T732 | 2026-12-30 | Una corrida en cola cuenta como lectura 15 minutos antes de poder serlo | Con un documento de 30 a 45 minutos y una de GitHub en cola, puede decir «en curso» de una que termina sin leer. A los 5 minutos se puede volver a pedir | Sin eso podían correr dos lecturas seguidas | Si pasa seguido |
