# Pedir datos nuevos desde el tablero

30 de diciembre de 2026. La persona a cargo pidió un permiso para pedir una lectura a mano, una vez cada 12 horas por cuenta. Con otra en curso se
avisa y no se pide; entre todos, una cada media hora; y si la de siempre está por empezar, se da su hora y no se hace nada. El diseño está en
[pedir datos](../tablero/pedir-datos.md).

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se leyeron las rondas del reloj y de las cuentas, y los pedidos abiertos: nadie más lo tenía. Las corridas de tres días mostraron que las lecturas de siempre las pide el reloj de Cloudflare cada hora y media, no n8n: no había ningún `repository_dispatch` | Sin prueba: es una lectura |
| R1 | Quién puede, cada cuánto y qué se contesta en cada caso | `tablero_actualizacion.test.mjs` |
| R2 | [Vínculos de servicio en Pages](https://developers.cloudflare.com/pages/functions/bindings/), [direcciones de versiones de un Worker](https://developers.cloudflare.com/changelog/post/2025-10-23-preview-url-default-behavior/) y la duración de las corridas | Sin prueba: son fuentes |
| R3 | Tres caminos para llegar a GitHub: token en el sitio, cola que el reloj mira cada 15 minutos o llamar al reloj. Se eligió el tercero. Para que entre uno solo, comparar y cambiar en D1 en vez de repetir las reglas en SQL | `tablero_actualizacion.test.mjs`, con veinte pedidos a la vez |
| R4 | Equipo rojo, en la tabla de abajo | `tablero_actualizacion.test.mjs` |
| R5 | `tablero-actualizacion.js`, el pedido en el reloj, `pedido.js` y el permiso en la consola | `tablero-pedido.test.mjs` y `tablero_cuentas.test.mjs` |
| R6 | En el navegador, con la API y el reloj de verdad y un GitHub de mentira; el peor día a 1280, 1366 y 1440 con letra ancha. Mutaciones a mano, cada una con una prueba que falla | `test_de_punta_a_punta_dos_personas_y_una_sola_corrida` y `test_con_el_boton_la_pantalla_entra_en_el_peor_dia` |
| R7 | Si GitHub cambia o el token vence, dice que no salió y no gasta el turno. Si los relojes se detienen, el pedido sale igual | `tablero_actualizacion.test.mjs` |
| R8 | Informe en el PR. Falta probarlo contra Cloudflare y GitHub de verdad: hace falta encenderlo | Sin prueba: es un informe |

## Equipo rojo

| Cómo podría fallar | Qué pasa |
|---|---|
| Dos personas aprietan a la vez | Fixed: entra una reserva; la otra lee «en curso» |
| Se corta el servidor entre la reserva y la respuesta | Fixed: la reserva vence en un minuto para «en curso», cuenta para la media hora porque pudo haber salido. Desde los [arreglos](2026-12-30-pedir-datos-arreglos.md) también gasta el turno de la persona (T730) |
| Se promete la lectura de siempre y el reloj está detenido: el pedido quedaría en cola para siempre | Fixed: un turno que pasó sin traer nada no se vuelve a prometer |
| Una corrida que va a terminar sin leer nada se toma por una lectura en curso | Fixed: el reloj aplica la misma regla de 45 minutos que `tablero-turno.cjs` |
| Insistir con «en cola» para gastar los pedidos a GitHub | Fixed: esa respuesta se guarda hasta su hora y no se vuelve a preguntar |
| Se publica el Worker con una dirección abierta | Fixed: `preview_urls = false`, además de `workers_dev = false` |
| En otra pestaña entró otra cuenta y se gasta su turno | Fixed: el pedido lleva la cuenta que se muestra, y el servidor lo rechaza si no es esa |
| Se anota el pedido con la IP y nadie lo dice | Fixed: lo encontró `geo_console.test.mjs` en GitHub. Las dos páginas de ingreso del Tablero nombran ahora el «pedido de datos» |

## Lo que se cede

| N.º | Fecha | Decisión | Qué se pierde | Por qué | Cuándo revisarla |
|---|---|---|---|---|---|
| T670 | 2026-12-30 | El turno de 12 horas se gasta cuando la corrida sale, aunque después falle o no traiga nada nuevo | Quien tuvo mala suerte espera 12 horas, o le pide a otra persona | Devolverlo dejaría repetir sin límite una corrida que falla | Si pasa más de una vez al mes |
| T671 | 2026-12-30 | «Por empezar» son 15 minutos | Quien pide 14 minutos antes de la de siempre recibe los datos unos 14 minutos más tarde que con una corrida propia | Es un paso del reloj. Con más, casi nadie podría pedir: la de siempre sale cada hora y media | Si cambia el paso del reloj |
| T672 | 2026-12-30 | La hora prometida es el pedido más 5 minutos | Con la cola de GitHub cargada tarda más: una de cada diez pasó de 15 minutos | Una hora concreta ayuda más que «pronto», y la página dice si no se cumplió | Si las corridas cambian de duración |
| T673 | 2026-12-30 | La lectura de siempre se corre después de un pedido | Tras un pedido, la siguiente sale entre 1 hora y cuarto y hora y media después | Es la regla que ya tenía el reloj: evita dos lecturas seguidas | Si alguien necesita una hora fija |
| T674 | 2026-12-30 | El botón ocupa lugar en la cabecera | A 1100 px con letra ancha, la cabecera pasa a dos renglones (27 px). Ahí el peor día ya no entraba sin él | Quien tiene el permiso tiene que encontrarlo; quien no lo tiene no lo ve | Si se agregan más botones |
