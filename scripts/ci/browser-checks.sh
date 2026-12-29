#!/usr/bin/env bash
# Pruebas de navegador en la imagen oficial de Playwright: el mismo entorno para el PR (ci.yml) y para la
# corrida que publica (observatory.yml). Uso, desde la raíz del repositorio, con pip ya instalado:
#
#   scripts/ci/browser-checks.sh -m browser --site-dir=../public [-k "…"]
#
# Por qué un solo guion (RCA de la corrida 47033467026, docs/rca-build-47033467026.md): el PR probaba en esta
# imagen y la corrida diaria en el runner de Ubuntu con «playwright install --with-deps». Las letras del sistema
# no eran las mismas (DejaVu Sans, más ancha, en el runner): tres pruebas de diseño pasaron en el PR #153 y
# fallaron en cada publicación durante tres días, con el sitio detenido en la del 30 de noviembre.
#
# La etiqueta sale de la versión de Playwright que pip acaba de instalar, así que Dependabot no tiene que subirla
# aparte. PyPI publica una versión nueva antes que su imagen (1.65.0, 10 de noviembre): si la imagen de esa versión
# todavía no existe, se usa la versión anterior más nueva que sí la tiene, y el contenedor instala esa misma versión.
# Las pruebas de letras anchas (tests/test_letras_anchas.py) necesitan DejaVu Sans: si la imagen no la trae, se
# instala (un paquete de 1 MB) y, si no se puede, la prueba falla diciendo por qué; nunca se omite.
#
# En paralelo (pytest-xdist): un proceso por núcleo, cada uno con su navegador y su servidor en un puerto libre. Las
# mismas pruebas, sin omitir ninguna. En serie, la publicación tardaba 34 de los 40 minutos que tiene este paso y los
# recorridos del PR 35 (24-12-2026). «worksteal» reparte lo que falta cuando un proceso termina.
set -euo pipefail

pw=$(python -c 'import importlib.metadata as m; print(m.version("playwright"))')
if ! docker manifest inspect "mcr.microsoft.com/playwright/python:v$pw-noble" > /dev/null 2>&1; then
  for v in $(pip index versions playwright 2>/dev/null | sed -n 's/^Available versions: //p' | tr -d ',' | tr ' ' '\n' | grep -E '^[0-9]+\.[0-9]+\.[0-9]+$'); do
    if [ "$(printf '%s\n%s\n' "$v" "$pw" | sort -V | head -1)" = "$v" ] && [ "$v" != "$pw" ] \
      && docker manifest inspect "mcr.microsoft.com/playwright/python:v$v-noble" > /dev/null 2>&1; then
      echo "::warning::No Playwright image for $pw yet; using $v"
      pw=$v
      break
    fi
  done
fi
echo "Imagen: mcr.microsoft.com/playwright/python:v$pw-noble"

# Los argumentos de pytest van al contenedor citados uno por uno («-k "not webkit and not firefox"» es uno solo).
args=$(printf '%q ' "$@")
node_dir=$(dirname "$(dirname "$(readlink -f "$(command -v node)")")")
docker run --rm --ipc=host -e CI \
  -v "$node_dir:/opt/node:ro" -e PATH="/opt/node/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" \
  -v "$GITHUB_WORKSPACE:/w" -w /w/python "mcr.microsoft.com/playwright/python:v$pw-noble" \
  bash -c "set -e
    fc-list : family | grep -qx 'DejaVu Sans' || { apt-get update -qq && apt-get install -y -qq --no-install-recommends fonts-dejavu-core > /dev/null; } || echo '::warning::No se pudo instalar DejaVu Sans: las pruebas de letras anchas van a fallar.'
    echo \"Letra del sistema: \$(fc-match -f '%{family}' system-ui 2>/dev/null || echo '?') · sans-serif: \$(fc-match -f '%{family}' sans-serif 2>/dev/null || echo '?')\"
    pip install -q --root-user-action=ignore -r requirements-dev.txt
    pip install -q --root-user-action=ignore 'playwright==$pw'  # la de la imagen, si no es la de requirements-dev.txt
    python -m pytest -q -n auto --dist worksteal $args"
