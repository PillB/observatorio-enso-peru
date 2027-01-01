# Pedir datos nuevos

Una cuenta con el permiso «Pedir datos nuevos» tiene en el tablero el botón **Pedir datos**. Pide que se lean ahora las fuentes de afuera, sin
esperar la lectura de siempre. **No sale hasta hacer los [dos pasos](#encenderlo) de abajo.**

## Qué contesta

| Situación | Qué se hace | ¿Gasta el turno? |
|---|---|---|
| Ya hay una lectura en camino, pedida por alguien o de las de siempre | Nada. Dice que ya está en curso y a qué hora deberían llegar los datos | No |
| La de siempre empieza en 15 minutos o menos | Nada. Dice que el pedido quedó en cola y a qué hora deberían llegar | No |
| Esa cuenta ya pidió una en las últimas 12 horas | Nada. Dice desde qué hora puede otra vez | — |
| Cualquier cuenta pidió una hace menos de 30 minutos | Nada. Dice desde qué hora se puede | No |
| GitHub dijo que no, o no respondió antes de pedirle nada | Dice que no salió. Nadie puede insistir por 2 minutos | No |
| Se pidió y se perdió la respuesta | El reloj busca la corrida en GitHub. Si no la ve, dice que no se sabe | Sí, y cuenta para la media hora |
| Otra persona pidió en ese instante | Vuelve a mirar cada 3 segundos hasta saber si ese pedido salió | No |
| Nada de lo anterior | Pide una corrida de `tablero.yml` y dice a qué hora deberían llegar | Sí |

Los plazos son corridos: «12 horas» cuenta desde el pedido, no desde la medianoche. A nadie se le dice quién pidió; el registro de uso, que lee
quien administra, sí lo guarda («Pidió datos nuevos»).

**La hora es una estimación:** el pedido más 5 minutos. De 42 corridas del 28 al 30 de diciembre de 2026, la mitad terminó antes de 4 minutos, y 8 de cada 10, en unos 10. Si a los 10 minutos de esa hora
no llegó nada, la página lo dice.

**Que llegue no es que traiga datos.** Cuando llega la lectura, el aviso dice cuántas fuentes están al día, con la misma cuenta de «Fuentes al día». La hora de
«la lectura que se ve» es la del documento en pantalla; si el servidor ya tiene uno más nuevo, lo dice aparte.

**Qué se lee.** Lo mismo que en cada lectura de `tablero.yml`: avisos, ríos, agua, vías, salud, precios. No vuelve a calcular la lluvia prevista,
las tormentas ni los boletines que se bajan una vez al día. Si una institución no publicó nada nuevo, su dato queda igual.

## Cómo se evita que haya dos

1. La API lee los pedidos del último día (tabla `actualizaciones`) y decide con una sola función, `situacion`, en `functions/_lib/tablero-actualizacion.js`.
2. Antes de actuar agrega una reserva, en una sola sentencia que entra solo si nadie agregó otra desde que se leyó. D1 escribe de a una: de veinte
   pedidos a la vez entra uno. Los demás vuelven a leer y encuentran la reserva. La reserva ya gasta el turno, y se devuelve solo si se sabe que el pedido no salió.
3. Con la reserva, llama al reloj de Cloudflare. Este pregunta a GitHub si hay una corrida en camino, calcula cuándo toca la de siempre y solo
   entonces pide una.
4. `tablero.yml` tiene su propia cola (`concurrency`): dos corridas nunca leen a la vez, aunque una venga de otro lado.

**Cuándo toca la de siempre.** El reloj usa su propia regla: el primer despertar, cada 15 minutos, en que el documento ya pasó de 1 hora y cuarto y la última
corrida tiene una hora. Cuenta también con el minuto 7 de n8n, solo si n8n pidió algo en las últimas dos horas. Un turno que ya pasó y no trajo nada
no se vuelve a prometer: si los relojes se detienen, el pedido sale. Con los turnos propios de GitHub no se cuenta, porque llegan horas tarde.

**Cuánto se guarda.** Quién pidió y a qué hora, en `actualizaciones`, se borra al cumplir un día, con la limpieza que mueven el envío de cada hora y cada ingreso.
El registro de uso conserva lo suyo, como con todo lo demás.

## Por qué el permiso de GitHub no está en el sitio

| Camino | Por qué sí o por qué no |
|---|---|
| Un token de GitHub en Cloudflare Pages | No. Otro secreto que vence, en el código que atiende a internet. Con él se pueden cancelar corridas y desactivar flujos |
| Una cola que el reloj mira cada 15 minutos | No. Hasta 15 minutos de espera: casi lo mismo que la lectura de siempre |
| **Llamar al reloj por un vínculo de servicio** | Sí. El token sigue en un solo lugar, el Worker no tiene dirección en internet y lo único que se le puede pedir es esta corrida |

## Encenderlo

Lo hace quien administra Cloudflare, después de publicar esta versión del sitio. No hace falta ningún secreto nuevo.

1. **Publicar el reloj**, en una copia de `main` al día. Conserva su `GITHUB_TOKEN`:

   ```sh
   cd cloudflare/reloj-tablero
   npx wrangler deploy
   ```

2. **Vincularlo al sitio:** *Workers & Pages → enso-peru → Settings → Bindings → Add → Service binding*, nombre `RELOJ`, servicio
   `enso-reloj-tablero` ([Cloudflare](https://developers.cloudflare.com/pages/functions/bindings/)). Vale desde la publicación siguiente del sitio.

Después, en la consola, pestaña «Cuentas», se marca «Pedir datos nuevos» a quien corresponda. Una cuenta de `TABLERO_USERS`, también la de rescate, lo recibe
con el rol `pedir_datos` en ese secreto, y necesita una pantalla: por ejemplo, el rol `lectura`.

**Apagarlo:** quitar el vínculo y volver a publicar el sitio; el botón desaparece. Con `ACTIVO = "no"` en el reloj también se apaga la lectura de siempre.

**Volver a la versión anterior del sitio** no pide nada más: la tabla `actualizaciones` queda sin uso, y el permiso guardado en una cuenta no hace nada.
