#!/usr/bin/env bash
# Revisión automática de PR, paso 2: Claude lee `.revision/` y el código de la rama base y responde con el JSON de
# esquema.json. Es un modelo que lee texto ajeno, así que solo tiene tres herramientas y las tres leen: sin consola,
# sin escritura, sin red, sin MCP, y «dontAsk» niega leer fuera de esta carpeta. El token de GitHub no llega aquí.
#
# Uso: CLAUDE_CODE_OAUTH_TOKEN=… revisar.sh <salida.json> <errores.txt>   (desde la raíz del repositorio)
set -uo pipefail
aqui=$(cd "$(dirname "$0")" && pwd)
claude=${CLAUDE_BIN:-$aqui/node_modules/.bin/claude}
modelo=()
[ -n "${MODELO:-}" ] && modelo=(--model "$MODELO")

DISABLE_AUTOUPDATER=1 timeout "${LIMITE:-20m}" "$claude" -p "$(cat "$aqui/instrucciones.md")" \
  --tools Read,Grep,Glob --disallowedTools 'mcp__*' --strict-mcp-config --permission-mode dontAsk \
  --setting-sources '' --disable-slash-commands --no-session-persistence \
  --effort "${ESFUERZO:-high}" --max-turns 150 --max-budget-usd 10 ${modelo[@]+"${modelo[@]}"} \
  --output-format json --json-schema "$(cat "$aqui/esquema.json")" \
  < /dev/null > "$1" 2> "$2"
