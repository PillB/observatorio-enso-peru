#!/usr/bin/env bash
# Guarda en una rama de datos lo que cambió en su carpeta: scripts/ci/sube-rama.sh RAMA CARPETA "mensaje"
#
# TOKEN lleva la llave de escritura, y solo existe en este paso. Cada commit tiene su padre: nunca se fuerza. Si otra corrida subió
# antes, la nuestra se descarta y se avisa: en 15 minutos hay otra, y pisar la ajena podría devolver un dato más viejo.
set -euo pipefail
rama=$1 carpeta=$2 mensaje=$3
cd "$carpeta"
git add -A
git diff --cached --quiet && { echo "Sin cambios en $rama."; exit 0; }
git -c user.name=observatorio-bot -c user.email='github-actions[bot]@users.noreply.github.com' commit -qm "$mensaje"
for i in 1 2 3; do
  # shellcheck disable=SC2016  # $TOKEN lo lee la función de git, no este guion
  if timeout -k 5 50 git -c credential.helper='!f() { echo username=x-access-token; echo "password=$TOKEN"; }; f' push origin "HEAD:refs/heads/$rama"; then exit 0; fi
  sleep $((i * ${SUBE_RAMA_PAUSA:-5}))
done
echo "::error::No se pudo subir a $rama tras tres intentos."
exit 1
