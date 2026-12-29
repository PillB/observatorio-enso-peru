# 2026-12-28 · Una copia que no baja ya no detiene la publicación

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | La corrida de la edición de las 16:44 (hora de Lima) se quedó 29 minutos en «Fetch the Peru relay copies», esperando a `git` sin ninguna salida, hasta que se canceló a mano. Ninguna de las cinco bajadas de copias tenía plazo propio | `test_ningun_paso_que_baja_una_copia_puede_quedarse_con_la_publicacion` |
| R1 | Meta: que ninguna copia opcional pueda impedir que salga una edición. Puerta G6. Roles: REL, QRE | La misma |
| R2 | El registro de la corrida: entre el inicio del paso y la cancelación no hay una línea. El paso siguiente nunca empezó | El registro de la corrida 52391957757 |
| R3 | Un plazo por paso (elegido), un `timeout` dentro de cada orden (se olvida en la siguiente) o bajar el plazo del trabajo (cancela la publicación entera) | Abajo |
| R4 | Abajo | Abajo |
| R5 | `observatory.yml`: `timeout-minutes: 3` en las cinco bajadas, que ya tenían `continue-on-error` | La misma |
| R6 | Quitar el plazo de un paso hace fallar la prueba con su nombre | La misma |
| R7 | Las cinco colgadas a la vez suman 15 minutos y dejan los 20 que sobran para armar y revisar la edición | La misma |
| R8 | Informe en el PR. Para volver atrás: revertir el PR | Sin prueba: es un informe |

## Decision red team

1. El plazo corta una bajada lenta que iba a terminar. Trade-off T275.
2. La edición sale sin la copia del Perú y nadie se entera. Does not apply: sin la carpeta, la corrida anota `relay-missing` o `relay-sources-down` como hasta ahora.
3. Se suma un paso nuevo sin plazo. Fixed: la prueba busca en cada paso las órdenes que salen a la red.
4. Se cuelga otra cosa: la corrida entera contra las fuentes. Gap: ese paso tiene sus propios plazos por pedido, no uno total.
5. Un plazo cumplido marca la corrida como fallida. Does not apply: `continue-on-error` deja que siga y la publicación sale.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T275 | 2026-12-28 | Cada bajada de una copia opcional tiene 3 minutos | Con una red muy lenta, la edición sale sin una copia que habría llegado en 4 | Las cinco bajan en menos de 10 segundos en las corridas normales, y una edición a tiempo vale más que una copia | Si una incidencia muestra que el plazo corta bajadas buenas |
