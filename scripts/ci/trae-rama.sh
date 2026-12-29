#!/usr/bin/env bash
# Baja una rama de datos a una carpeta aparte: scripts/ci/trae-rama.sh RAMA CARPETA
#
# Termina con 0 si quedó en la carpeta, con 2 si la rama no existe y con 1 si no se pudo consultar o bajar.
#
# Cada intento tiene un plazo: el 28 de diciembre de 2026 una bajada de data-peru, que toma 8 segundos, se quedó
# esperando a GitHub más de 28 minutos y tuvo parada la publicación (docs/rondas/2026-12-28-bajadas-con-plazo.md).
set -uo pipefail
rama=$1 carpeta=$2 plazo=${TRAE_RAMA_PLAZO:-50} pausa=${TRAE_RAMA_PAUSA:-5}
for i in 1 2 3; do
  rc=0
  timeout -k 5 "$plazo" git ls-remote --exit-code --heads origin "$rama" > /dev/null || rc=$?
  [ "$rc" = 2 ] && exit 2
  if [ "$rc" = 0 ] && timeout -k 5 "$plazo" git fetch --no-tags --depth 1 origin "$rama"; then
    git worktree add --detach "$carpeta" FETCH_HEAD && exit 0
    exit 1
  fi
  echo "Intento $i de 3: no se pudo bajar $rama." >&2
  [ "$i" = 3 ] || sleep $((i * pausa))
done
exit 1
