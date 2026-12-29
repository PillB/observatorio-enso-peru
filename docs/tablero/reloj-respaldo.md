# Reloj de respaldo del Tablero

**Estado: escrito y probado, sin instalar.** Falta que el propietario lo apruebe y cree el permiso.

El reloj principal es el de n8n, que pide una lectura cada hora ([n8n](../n8n.md#reloj-del-tablero)). Este es un segundo reloj, en
Cloudflare. Cada 30 minutos mira [api/tablero/salud](https://enso-peru.pages.dev/api/tablero/salud) y pide una corrida de
`tablero.yml` solo si pasaron más de 2 horas sin una lectura. Con n8n al día no pide nada.

| Situación | Qué hace |
|---|---|
| Hay una lectura de hace 2 horas o menos | Nada |
| Falta una lectura y hay una corrida en cola o en curso | Espera, hasta 3 horas |
| Falta una lectura y la última corrida empezó hace menos de una hora | Espera: no repite sin pausa una corrida que falla |
| Falta una lectura y no hay nada en camino | Pide una |
| El token venció, o GitHub o el sitio no responden | La ejecución falla y queda en el registro de Cloudflare |

No pide `tablero-prospectiva` (lo que viene): si n8n se detiene, esa parte queda con los turnos de GitHub.
No arregla una fuente caída ni un error de `tablero.yml`: solo reemplaza al reloj. Si las corridas de GitHub Actions están detenidas, tampoco sirve.

## Permiso y costo

- **GitHub:** un token de acceso detallado (*fine-grained*), solo para este repositorio, con **Actions: Read and write**. No puede leer
  secretos ni cambiar el código, pero sí pedir, cancelar o repetir corridas y desactivar flujos. El de n8n es otro y no cambia.
- **Costo:** ninguno en el plan gratuito de Cloudflare: son 48 ejecuciones al día y el plan da 100 000 pedidos diarios y 5 horarios por cuenta
  ([límites](https://developers.cloudflare.com/workers/platform/limits/)). Las corridas usan las máquinas de GitHub, como las de n8n.
- **Sin él:** si n8n se detiene quedan los turnos de GitHub, que llegaron cada 6 horas del 25 al 28 de diciembre de 2026.

## Instalarlo

1. Crear el token en [GitHub](https://github.com/settings/personal-access-tokens/new): *Only select repositories* → este repositorio;
   *Repository permissions* → **Actions: Read and write**. Poner un vencimiento y anotarlo.
2. En una copia del repositorio, con la cuenta de Cloudflare del sitio:

   ```sh
   cd cloudflare/reloj-tablero
   npx wrangler deploy
   npx wrangler secret put GITHUB_TOKEN   # pide el token; no se escribe en ningún archivo
   ```

3. Queda apagado: mira y anota, sin pedir nada. Para encenderlo, cambiar `ACTIVO` a `"si"` en `wrangler.toml` y repetir `npx wrangler deploy`.
4. Comprobarlo en Cloudflare, *Workers & Pages* → `enso-reloj-respaldo` → *Logs*: cada 30 minutos sale una línea con lo que hizo y por qué.

**Apagarlo:** `ACTIVO = "no"` y `npx wrangler deploy`. **Quitarlo:** `npx wrangler delete` y borrar el token en GitHub.
