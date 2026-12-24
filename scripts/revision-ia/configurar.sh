#!/usr/bin/env bash
# Deja listo en GitHub lo que la revisión automática de PR necesita y que no puede ir en el código (docs/revision-ia.md):
#
#   1. La política de Actions que permite `pull_request_target` solo a revision-ia.yml. GitHub lo bloquea en los
#      repositorios públicos desde el 2-12-2026.
#   2. El entorno «revision-ia», que entrega su secreto solo a corridas de `main`: un flujo editado en otra rama no
#      puede leerlo.
#   3. El secreto CLAUDE_CODE_OAUTH_TOKEN, que se pega aquí sin que se vea en pantalla.
#
# Necesita `gh` con sesión de administrador del repositorio y `claude`. Se puede correr de nuevo sin duplicar nada.
#
# Uso: scripts/revision-ia/configurar.sh [dueño/repositorio]
set -euo pipefail
repo=${1:-PillB/observatorio-enso-peru}
flujo=.github/workflows/revision-ia.yml
politica='Permitir revision-ia con pull_request_target'

falla() { echo "ERROR: $1" >&2; exit 1; }
command -v gh > /dev/null || falla 'falta gh (https://cli.github.com); después corre «gh auth login».'
[ "$(gh api "repos/$repo" --jq .permissions.admin)" = true ] || falla "la sesión de gh no administra $repo (gh auth status)."

echo "1/3 Política de Actions para $flujo"
if [ -z "$(gh api "repos/$repo/actions/policies?per_page=100" --jq ".policies[] | select(.name == \"$politica\") | .id")" ]; then
  gh api -X POST "repos/$repo/actions/policies" --input - > /dev/null <<JSON
{"name": "$politica", "enforcement": "active",
 "conditions": {"workflow_path": {"include": ["$flujo"], "exclude": []}},
 "rules": [{"type": "restrict_action_events", "parameters": {"allowed_events": ["pull_request_target", "workflow_dispatch"]}}]}
JSON
fi

echo '2/3 Entorno «revision-ia», solo para main'
gh api -X PUT "repos/$repo/environments/revision-ia" --input - > /dev/null \
  <<< '{"deployment_branch_policy": {"protected_branches": false, "custom_branch_policies": true}}'
ramas="repos/$repo/environments/revision-ia/deployment-branch-policies"
if [ -z "$(gh api "$ramas" --jq '.branch_policies[] | select(.name == "main") | .id')" ]; then
  gh api -X POST "$ramas" -f name=main -f type=branch > /dev/null
fi
otras=$(gh api "$ramas" --jq '[.branch_policies[].name | select(. != "main")] | join(", ")')
[ -z "$otras" ] || falla "el entorno también deja pasar a: $otras. Quítalas en Settings → Environments → revision-ia."

echo '3/3 Secreto CLAUDE_CODE_OAUTH_TOKEN'
echo 'En otra ventana corre «claude setup-token», entra con tu cuenta y pega aquí el token que muestra.'
gh secret set CLAUDE_CODE_OAUTH_TOKEN --repo "$repo" --env revision-ia

echo 'Listo. Para probar sin comentar en ningún PR:'
echo "  gh workflow run revision-ia.yml --repo $repo -f pr=219"
