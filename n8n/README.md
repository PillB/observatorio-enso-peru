# Flujos de n8n

Canal alternativo al servidor del Perú para las fuentes **no** geobloqueadas:
el n8n del colega (AWS, EE. UU.) descarga las fuentes del registro
(`registry/sources.json`) y publica las copias en la rama `data-n8n`, con el
mismo formato que el recolector del Perú. La actualización diaria las usa
cuando una fuente no responde a GitHub Actions (canal «relay-n8n»).

Instalación, configuración y operación: [docs/n8n.md](../docs/n8n.md).

También manda por Gmail el boletín de eventos El Niño que publica el sitio
(`dist/enso-n8n-boletin.json`; [docs/boletin.md](../docs/boletin.md)).

| Carpeta | Qué hay |
|---|---|
| `lib/` | Código que corre dentro de los nodos Code: clasificador de respuestas y bloqueos, SHA-256/SHA-1, PDF del ENFEN, armado de la copia |
| `nodes/` | Cuerpo de cada nodo Code |
| `build.mjs` | Arma `dist/*.json` (los flujos a importar) desde `lib/`, `nodes/` y el registro |
| `dist/` | Flujos listos para importar. **No editar**: se regeneran con `node n8n/build.mjs` |
| `cortes-agua/` | Propuesta en revisión: cortes de agua de la Sunass. Sale de `build.mjs`, pero no está en `dist/` hasta que se active ([nota](cortes-agua/README.md)) |
| `cortes-luz/` | Propuesta en revisión: cortes de luz de Osinergmin. Sale de `build.mjs`, pero no está en `dist/` hasta que se active ([nota](cortes-luz/README.md)) |
| `vias-mtc/` | Propuesta en revisión: vías interrumpidas del MTC. No sale de `build.mjs` ni está en `dist/` hasta que se active ([nota](vias-mtc/README.md)) |
| `datos-sanitarios/` | Propuesta en revisión: dengue y leptospirosis del CDC hasta distrito, e incidentes en establecimientos. Sale de `build.mjs`, pero no está en `dist/` hasta que se active ([nota](datos-sanitarios/README.md)) |
| `probar-fuentes/` | Flujo de una sola vez: mira si las fuentes de agua, vías y luz le responden a ese n8n. No se activa ([paso 10](../docs/n8n.md#puesta-al-día-en-una-sola-sesión)) |
| `tormentas-respaldo/` | Respaldo del pronóstico de tormentas: enciende el cálculo que corre en un contenedor al lado de n8n, y avisa. No está en `dist/` porque necesita ese contenedor ([cómo se instala](../docs/tormentas.md#el-respaldo-al-lado-de-n8n)) |
| `test/` | Pruebas (`node --test n8n/test/*.test.mjs`), API de GitHub falsa y prueba de punta a punta con n8n real (`test/e2e.sh`) |
| `tools/probe.mjs` | El mismo sondeo, sin n8n, desde cualquier máquina con Node |

Regla: los nodos Code no se editan en la interfaz de n8n. Se cambia el
código aquí, se prueba, se vuelve a construir y se vuelve a importar.
