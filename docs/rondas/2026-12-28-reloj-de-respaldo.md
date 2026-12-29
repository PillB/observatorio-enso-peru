# 2026-12-28 · Reloj del Tablero en Cloudflare

Encargo del propietario: «ensure they are up to date and extra focus in making the update robust and frequent» y, después, Cloudflare y n8n en paralelo, para que uno cubra al otro.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Del 25 al 28 de diciembre los turnos de GitHub llegaron cada 6 horas. El reloj de n8n es uno solo: si se detiene, se vuelve a eso | Sin prueba: es una medición |
| R1 | Meta: una lectura por hora, más o menos, aunque uno de los dos relojes se detenga, y ninguna doble. Roles: SRE, SEC, COST | `con n8n al día no le pregunta nada a GitHub: no hay lecturas dobles` |
| R2 | Permisos de GitHub: pedir una corrida por `workflow_dispatch` usa Actions; por `repository_dispatch`, Contents, que permite cambiar el código | Sin prueba: es la documentación de GitHub |
| R3 | Rutas, abajo | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `cloudflare/reloj-tablero/`: un Worker con su horario, sin instalar y con `ACTIVO = "no"` | `se guarda apagado…` |
| R6 | 16 mutaciones escritas a mano: con todas falla una prueba | `tablero-respaldo.test.mjs` |
| R7 | Se corrió una vez contra el sitio real, apagado: encontró al día la lectura de afuera y atrasado lo que viene. El pedido a GitHub no se probó en vivo: necesita el token | Sin prueba: falta el permiso |
| R8 | Informe en el PR y guía en `docs/tablero/reloj-respaldo.md` | Sin prueba: es un informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Más turnos en `tablero.yml` | Ya hay cuatro por hora y GitHub los omite |
| Otro flujo en n8n | Se detiene junto con el principal |
| Leer las fuentes en Cloudflare | Habría que reescribir los lectores |
| **Un horario en Cloudflare que pide la misma corrida** | Elegida. No comparte servidor con n8n y el sitio ya está ahí |

1. Dos relojes pedirían el doble. Fixed: solo pide con más de 1 hora y cuarto sin lectura y sin otra corrida en camino. n8n pide a los 7 minutos de cada hora: con él al día no se llega.
2. Una corrida que falla siempre se repetiría sin fin. Fixed: como máximo una por hora. `tablero-vigila.cjs` ya abre la incidencia.
3. El token podría cancelar corridas o desactivar flujos. Trade-off T266: es el permiso más chico que GitHub ofrece para pedir una corrida.
4. Un token vencido pasaría callado. Gap: la ejecución falla en Cloudflare, pero nadie recibe un aviso; se nota si además n8n se detiene. `watchdog.yml` avisa entonces por las 3 horas sin documentos.
5. Si GitHub Actions no corre, no sirve. Gap: los dos relojes piden la misma corrida.
6. El primer diseño solo cubría `tablero.yml`. Fixed: pide también `tablero-prospectiva.yml`, por turno y no por horas, porque sale dos veces al día.

## Después: encendido

El propietario creó el permiso y el reloj quedó encendido el 28 de diciembre a las 21:34 de Lima. `wrangler.toml` pasa a `ACTIVO = "si"`:
con `"no"`, volver a instalarlo desde el repositorio lo apagaría sin que nadie lo note. La prueba de la fila R5 comprueba ahora eso.
