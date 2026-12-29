# 2026-12-28 · Probar tres fuentes desde el n8n del proyecto

**Pedido.** Los flujos de cortes de agua, vías y cortes de luz esperan lo mismo: saber si la Sunass, el MTC y Osinergmin le responden a
un servidor de AWS. El administrador del n8n lo prueba en la misma sesión en que instala el reloj.

**Qué se hizo.** `n8n/probar-fuentes/enso-n8n-probar-fuentes.json`: disparo a mano, un pedido por dirección y cuatro líneas para copiar en
el PR 234. No usa credenciales, no escribe y no tiene horario. Es el paso 10 de [docs/n8n.md](../n8n.md#puesta-al-día-en-una-sola-sesión).

| Ronda | Qué se miró | Prueba |
|---|---|---|
| R1 | Un 200 puede ser una página de verificación: cada fuente tiene una seña que solo trae la respuesta buena | `n8n/test/probar-fuentes.test.mjs`, «un bloqueo, una página de verificación…» |
| R2 | Si la página del MTC falla, no hay enlace al Excel: no se pide nada y la línea lo dice | La misma, «el Excel se elige de la página» |
| R3 | n8n 2.44.4 de verdad, contra las cuatro direcciones, desde un servidor fuera del Perú que no es el de AWS | Corrida a mano: las cuatro SIRVE, HTTP 200 |

**Qué falta saber.** Si responden desde AWS: eso es lo que mide el flujo. Un bloqueo no se evade; ese flujo correría en el equipo del Perú.
