# El reloj del Tablero en Cloudflare

**Estado: encendido en Cloudflare desde el 28 de diciembre de 2026.** Su permiso de GitHub vence el 28 de marzo de 2027: hay que
renovarlo antes, con los pasos 1 y 2, o el reloj deja de pedir lecturas.

El Tablero tiene dos relojes en paralelo, para que uno cubra al otro: el de n8n ([n8n](../n8n.md#reloj-del-tablero)) y este. Cada 15 minutos
este mira [api/tablero/salud](https://enso-peru.pages.dev/api/tablero/salud) y pide una lectura de todo, salvo que
acabe de llegar una o haya otra en camino. La de n8n, una vez por hora, termina sin leer si hay un documento de hace menos de 12 minutos.

**Falta un paso a mano:** el cambio de una hora y cuarto a 15 minutos, del 31 de diciembre de 2026, vale desde que alguien corra `npx wrangler deploy` (abajo, sin repetir el
secreto). Hasta entonces el reloj pide cada hora y cuarto a hora y media.

| Situación | Qué hace |
|---|---|
| La lectura de afuera (`tablero.yml`) tiene 3 minutos o menos | Nada |
| Lo que viene (`tablero-prospectiva.yml`) llegó después de su último turno: 09:40, 11:25, 21:40 y 23:25 UTC | Nada |
| Falta uno y hay una corrida en cola o en curso | Espera, hasta 3 horas |
| Falta uno y la última corrida empezó hace menos de 6 minutos (la de lo que viene, una hora) | Espera: no repite sin pausa una corrida que falla |
| Falta uno y no hay nada en camino | Pide una corrida. A lo que viene le da a n8n 20 minutos de ventaja |
| El token venció, o GitHub o el sitio no responden | La ejecución falla y queda en el registro de Cloudflare |

No arregla una fuente caída ni un error de la corrida: solo reemplaza al reloj. Los dos relojes usan GitHub Actions; si se detiene, ninguno sirve.

Además atiende el botón [«Pedir datos»](pedir-datos.md) del tablero, por un vínculo interno de Cloudflare: no tiene dirección en internet.

## Permiso y costo

- **GitHub:** un token de acceso detallado (*fine-grained*), solo para este repositorio, con **Actions: Read and write**. No puede leer
  secretos ni cambiar el código, pero sí pedir, cancelar o repetir corridas y desactivar flujos. El de n8n es otro y no cambia.
- **Costo:** ninguno en el plan gratuito de Cloudflare: son 96 ejecuciones al día y el plan da 100 000 pedidos diarios y 5 horarios por cuenta
  ([límites](https://developers.cloudflare.com/workers/platform/limits/)). Las corridas usan las máquinas de GitHub, como las de n8n.

## Instalarlo

1. Crear el token en [GitHub](https://github.com/settings/personal-access-tokens/new): *Only select repositories* → este repositorio;
   *Repository permissions* → **Actions: Read and write**. Poner un vencimiento y anotarlo.
2. En una copia del repositorio, con la cuenta de Cloudflare del sitio:

   ```sh
   cd cloudflare/reloj-tablero
   npx wrangler deploy
   npx wrangler secret put GITHUB_TOKEN   # pide el token; no se escribe en ningún archivo
   ```

3. Con `ACTIVO = "si"` en `wrangler.toml` queda encendido. Con `"no"` mira y anota, sin pedir nada.
4. Comprobarlo en Cloudflare, *Workers & Pages* → `enso-reloj-tablero` → *Logs*: cada 15 minutos sale una línea con lo que hizo y por qué.

**Apagarlo:** `ACTIVO = "no"` y `npx wrangler deploy`. **Quitarlo:** `npx wrangler delete` y borrar el token en GitHub.
