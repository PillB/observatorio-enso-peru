#!/bin/bash
# Baja el Excel público de OSINERGMIN, arma precios.json y lo deja en la rama data-combustibles.
# Si OSINERGMIN responde 403, se detiene: no reintenta ni busca otra ruta.
#
#   bash scripts/combustibles-precios.sh          # baja, valida y publica (commit con padre, sin --force)
#   bash scripts/combustibles-precios.sh --mira   # baja y valida; no toca git
#
# Hace falta Python 3.11, curl y git, desde la raíz del repositorio o desde cualquier directorio.
set -euo pipefail

UA='proyecto-datos-abiertos/1.0 (programa automatico)'
PAGINA='https://www.osinergmin.gob.pe/empresas/hidrocarburos/scop/documentos-scop'
MIRA=0
if [ "${1:-}" = "--mira" ]; then MIRA=1; fi

RAIZ=$(cd "$(dirname "$0")/.." && pwd)
cd "$RAIZ"

if command -v python3.11 >/dev/null 2>&1; then PY=python3.11
else PY=python3
fi
"$PY" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' || {
  echo "hace falta Python 3.11 o más nuevo (hay $($PY -V 2>&1))" >&2
  exit 1
}

baja() {
  local url="$1" dest="$2" code
  # --retry 1 solo reintenta si se corta la conexión. Un 403 no es un corte: curl no lo reintenta, y abajo se sale igual.
  if ! code=$(curl -sS -L --retry 1 --max-time 180 -A "$UA" -o "$dest" -w '%{http_code}' "$url"); then
    echo "se cortó la conexión y el reintento no alcanzó: $url" >&2
    exit 1
  fi
  if [ "$code" = "403" ]; then
    echo "OSINERGMIN respondió 403. El flujo se detiene. No se reintenta ni se busca otra ruta." >&2
    exit 2
  fi
  if [ "$code" != "200" ]; then
    echo "OSINERGMIN respondió HTTP $code. No se publica." >&2
    exit 1
  fi
}

TMP=$(mktemp -d)
limpiar() {
  git worktree remove --force "$TMP/rama" >/dev/null 2>&1 || true
  rm -rf "$TMP"
}
trap limpiar EXIT

baja "$PAGINA" "$TMP/pagina.html"
ENLACE=$("$PY" - "$TMP/pagina.html" <<'PY'
import re, sys
html = open(sys.argv[1], encoding="utf-8", errors="replace").read()
m = re.search(r'href="([^"]*Ultimos-Precios-Registrados-EVPC\.xlsx)"', html, re.I)
if not m:
    raise SystemExit("la página de OSINERGMIN ya no enlaza Ultimos-Precios-Registrados-EVPC.xlsx")
href = m.group(1).replace("&", "&")
print(href if href.startswith("http") else "https://www.osinergmin.gob.pe" + (href if href.startswith("/") else "/" + href))
PY
)
baja "$ENLACE" "$TMP/evpc.xlsx"

# Las cuentas de GLP por provincia salen del mismo archivo, sin otro pedido. Si fallan, lo dicen y los precios siguen igual.
NOCHE=''
if [ "$MIRA" = "1" ]; then NOCHE=--mira; fi
( cd "$RAIZ/python" && "$PY" -m tools.combustibles_noche "$TMP/evpc.xlsx" ${NOCHE:+"$NOCHE"} ) ||
  echo "AVISO: las cuentas de GLP de esta noche no se guardaron o no subieron. Los precios siguen." >&2

( cd "$RAIZ/python" && "$PY" -m tools.combustibles_precios "$TMP/evpc.xlsx" -o "$TMP/precios.json" )
"$PY" "$RAIZ/docs/tablero/contrato/validar.py" combustibles-precios "$TMP/precios.json"
echo "Excel: $ENLACE"

if [ "$MIRA" = "1" ]; then
  cp "$TMP/precios.json" "$RAIZ/precios.json"
  echo "escrito en $RAIZ/precios.json; no se tocó la rama"
  exit 0
fi

git fetch origin data-combustibles
git worktree add --detach "$TMP/rama" origin/data-combustibles
cp "$TMP/precios.json" "$TMP/rama/precios.json"
git -C "$TMP/rama" add precios.json
if git -C "$TMP/rama" diff --cached --quiet; then
  echo "la rama ya tenía esta misma tabla; no se publicó un commit vacío"
  exit 0
fi
git -C "$TMP/rama" commit -m "datos(combustibles): lectura nueva, mediana par al céntimo

Promedio de los dos precios del medio cuando el número de grifos es par, al céntimo, con el 5 hacia arriba. Commit con padre, sin forzar la rama."
git -C "$TMP/rama" push origin HEAD:data-combustibles
echo "publicado en data-combustibles, sin --force"
