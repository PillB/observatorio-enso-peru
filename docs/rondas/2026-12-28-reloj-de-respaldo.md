# 2026-12-28 · Reloj de respaldo del Tablero

Encargo del propietario: «ensure they are up to date and extra focus in making the update robust and frequent».

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Del 25 al 28 de diciembre los turnos de GitHub llegaron cada 6 horas. El reloj de n8n es uno solo: si se detiene, se vuelve a eso | Sin prueba: es una medición |
| R1 | Meta: no pasar de unas 3 horas sin pedir una lectura aunque n8n se detenga, sin pedir de más. Roles: SRE, SEC, COST | `con más de dos horas sin lectura pide una, y solo una, sobre main` |
| R2 | Permisos de GitHub: pedir una corrida por `workflow_dispatch` usa Actions; por `repository_dispatch`, Contents, que permite cambiar el código | Sin prueba: es la documentación de GitHub |
| R3 | Rutas, abajo | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `cloudflare/reloj-tablero/`: un Worker con su horario, sin instalar y con `ACTIVO = "no"` | `se guarda apagado…` |
| R6 | 11 mutaciones escritas a mano: con todas falla una prueba | `tablero-respaldo.test.mjs` |
| R7 | Se corrió una vez contra el sitio real, apagado: respondió «hay una lectura reciente». El pedido a GitHub no se probó en vivo: necesita el token | Sin prueba: falta el permiso |
| R8 | Informe en el PR y guía en `docs/tablero/reloj-respaldo.md` | Sin prueba: es un informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Más turnos en `tablero.yml` | Ya hay cuatro por hora y GitHub los omite |
| Otro flujo en n8n | Se detiene junto con el principal |
| Leer las fuentes en Cloudflare | Habría que reescribir los lectores |
| **Un horario en Cloudflare que pide la misma corrida** | Elegida. No comparte servidor con n8n y el sitio ya está ahí |

1. Dos relojes pedirían el doble. Fixed: solo pide con más de 2 horas sin lectura y sin otra corrida en camino.
2. Una corrida que falla siempre se repetiría sin fin. Fixed: como máximo una por hora. `tablero-vigila.cjs` ya abre la incidencia.
3. El token podría cancelar corridas o desactivar flujos. Trade-off T266: es el permiso más chico que GitHub ofrece para pedir una corrida.
4. Un token vencido pasaría callado. Gap: la ejecución falla en Cloudflare, pero nadie recibe un aviso; se nota si además n8n se detiene.
5. Si GitHub Actions no corre, no sirve. Gap: los dos relojes piden la misma corrida.
