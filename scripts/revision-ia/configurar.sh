#!/usr/bin/env bash
# Deja listo en GitHub lo que la revisión automática de PR necesita y que no puede ir en el código (docs/revision-ia.md):
#
#   1. Una política de Actions que permite `pull_request_target` para revision-ia.yml. GitHub lo bloquea en los
#      repositorios públicos desde el 2-12-2026.
#   2. El entorno «revision-ia», que entrega su secreto solo a corridas de `main`: un flujo editado en otra rama no
#      puede leerlo.
#   3. El secreto CLAUDE_CODE_OAUTH_TOKEN, que se pega aquí sin que se vea en pantalla.
#
# Necesita una terminal, `gh` con sesión de administrador del repositorio y Claude Code. Funciona con el bash 3.2 de
# macOS. Se puede correr de nuevo: corrige lo que haya cambiado y no duplica nada. Terminó bien solo si dice «Listo».
#
# Uso: scripts/revision-ia/configurar.sh [dueño/repositorio]
set -euo pipefail
repo=${1:-PillB/observatorio-enso-peru}
flujo=.github/workflows/revision-ia.yml
politica='Permitir revision-ia con pull_request_target'
paso='las comprobaciones'

falla() {
  echo "ERROR en $paso: $1" >&2
  echo 'No terminó. Lo ya hecho queda, y puedes correr el guion de nuevo.' >&2
  exit 1
}

# Con un error, `gh api` escribe la respuesta de GitHub donde iría el resultado: sin mirar su código de salida, un 403
# al buscar la política se leería como «ya existe».
api() {
  local respuesta
  respuesta=$(gh api "$@") || falla "GitHub respondió: $respuesta"
  printf '%s' "$respuesta"
}

[ -t 0 ] || falla 'hay que correrlo en una terminal, para pegar el token.'
command -v gh > /dev/null || falla 'falta gh (https://cli.github.com); después corre «gh auth login».'
command -v claude > /dev/null || falla 'falta Claude Code (https://code.claude.com/docs).'
[ "$(api "repos/$repo" --jq .permissions.admin)" = true ] || falla "la sesión de gh no administra $repo (gh auth status)."

paso='el paso 1/3'
echo "1/3 Política de Actions para $flujo"
politicas="repos/$repo/actions/policies"
cuerpo=$(cat <<JSON
{"name": "$politica", "enforcement": "active",
 "conditions": {"workflow_path": {"include": ["$flujo"], "exclude": []}},
 "rules": [{"type": "restrict_action_events", "parameters": {"allowed_events": ["pull_request_target", "workflow_dispatch"]}}]}
JSON
)
id=$(api "$politicas?per_page=100" --jq "[.policies[] | select(.name == \"$politica\") | .id][0] // empty")
if [ -n "$id" ]; then
  api -X PUT "$politicas/$id" --input - <<< "$cuerpo" > /dev/null
else
  api -X POST "$politicas" --input - <<< "$cuerpo" > /dev/null
fi

paso='el paso 2/3'
echo '2/3 Entorno «revision-ia», solo para main'
entorno="repos/$repo/environments/revision-ia"
api -X PUT "$entorno" --input - > /dev/null \
  <<< '{"deployment_branch_policy": {"protected_branches": false, "custom_branch_policies": true}}'
leer_reglas() { api "$entorno/deployment-branch-policies" --jq '[.branch_policies[] | "\(.type // "branch"):\(.name)"] | sort | join(" ")'; }
reglas=$(leer_reglas)
case " $reglas " in
  *' branch:main '*) ;;
  *) api -X POST "$entorno/deployment-branch-policies" -f name=main -f type=branch > /dev/null ;;
esac
reglas=$(leer_reglas)
[ "$reglas" = branch:main ] || falla "el entorno debe dejar pasar solo a la rama main y deja pasar a: ${reglas:-nadie}. Corrígelo en Settings → Environments → revision-ia."

paso='el paso 3/3'
echo '3/3 Secreto CLAUDE_CODE_OAUTH_TOKEN'
if [ "$(api "repos/$repo/branches/main" --jq .protected)" = false ]; then
  echo '    AVISO: main no está protegida. Quien pueda escribir en el repositorio puede subir a main un flujo que lea este'
  echo '    token. Ver «Lo que queda» en docs/revision-ia.md antes de seguir; Ctrl-C para salir.'
fi
guardado=$(api "$entorno/secrets" --jq '[.secrets[] | select(.name == "CLAUDE_CODE_OAUTH_TOKEN")] | length')
echo '    En otra ventana corre «claude setup-token» y entra con tu cuenta.'
echo '    Pega aquí el token (no se verá) y presiona Enter dos veces.'
[ "$guardado" = 0 ] || echo '    Ya hay uno guardado: para conservarlo, presiona Enter sin pegar nada.'
# Hasta una línea vacía: en una ventana angosta, `claude setup-token` anterior al 2.1.352 parte el token en dos.
token=
while IFS= read -r -s linea && [ -n "$linea" ]; do token=$token$linea; done
token=$(printf '%s' "$token" | tr -d '[:space:]')
if [ -n "$token" ] || [ "$guardado" = 0 ]; then
  case $token in sk-ant-oat*) ;; *) falla 'eso no es un token de «claude setup-token»: empiezan con sk-ant-oat. No se guardó.' ;; esac
  [ "${#token}" -ge 100 ] || falla "el token llegó cortado (${#token} caracteres). No se guardó."
  printf '%s' "$token" | gh secret set CLAUDE_CODE_OAUTH_TOKEN --repo "$repo" --env revision-ia || falla 'GitHub no guardó el secreto.'
fi

cat <<FIN

Listo. Cuando revision-ia.yml esté en main, prueba el token sin comentar en ningún PR:
  gh workflow run revision-ia.yml --repo $repo -f pr=219
  gh run watch --repo $repo
En verde, el token sirve. La política se comprueba con el siguiente PR tuyo: ahí revision-ia tiene que salir como
omitida (skipped), no como fallida.
FIN
