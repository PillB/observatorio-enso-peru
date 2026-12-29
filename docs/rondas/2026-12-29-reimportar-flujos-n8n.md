# 2026-12-29 · Volver a importar un flujo de n8n sin duplicarlo

**Pedido.** El recolector y el boletín cambiaron el 28 de diciembre y hay que volver a importarlos. La guía decía que el recolector no se tocaba,
que el boletín era «solo mirar», y que importar sobre un flujo lo reemplaza.

**Qué se hizo.** El paso 9 de [docs/n8n.md](../n8n.md#puesta-al-día-en-una-sola-sesión) actualiza los dos, y «Cambios y actualizaciones» dice lo que n8n hace de verdad.

| Ronda | Qué se miró | Prueba |
|---|---|---|
| R1 | Importar sobre el flujo del boletín sin borrar nada, en el editor de n8n 2.44.4 | Pasó de 12 a 23 nodos: los viejos siguen y los nuevos llevan un «1» |
| R2 | Borrar los nodos y después importar | 12 nodos; siguen `staticData` (qué se envió) y el «Error workflow»; **Configuración** vuelve a los valores de fábrica, con `send` en `false` |
| R3 | La versión que queda anotada | `meta.ensoVersion` del flujo conserva la vieja; la de los nodos es la nueva |
| R4 | ¿Hace falta importar también el correo de confirmación? | No: su versión cambió, pero ninguna de las funciones que usa |

**Qué falta saber.** No se probó en el editor de n8n 1.x ni en el n8n del proyecto. Por eso el paso pide mirar que ningún nodo termine en «1» antes de publicar.
