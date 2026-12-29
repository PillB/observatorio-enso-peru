#!/usr/bin/env bash
# Prueba de punta a punta de la propuesta n8n/vias-mtc con n8n de verdad (Docker). El MTC, el modelo y GitHub son falsos:
# no sale ningún pedido ni se publica nada.
#
#   n8n/test/e2e-vias-mtc.sh <imagen de n8n> <carpeta de trabajo>
set -euo pipefail

IMG=$1
WORK=$(mkdir -p "$2" && cd "$2" && pwd)
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
chmod 777 "$WORK"
# La carpeta se monta con la misma ruta, para que los archivos se llamen igual dentro y fuera del contenedor.
node "$ROOT/n8n/test/e2e-vias-mtc.mjs" "$WORK" docker run --rm --network host -u root -v "$WORK:$WORK" \
  -e N8N_USER_FOLDER -e N8N_DIAGNOSTICS_ENABLED -e NO_PROXY -e no_proxy --entrypoint n8n "$IMG"
