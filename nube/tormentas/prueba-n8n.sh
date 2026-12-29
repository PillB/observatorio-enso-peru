#!/usr/bin/env bash
# El respaldo al lado de n8n, entero: el contenedor de `compose.yml` y el flujo tal como se importa, en un n8n de verdad, con la NOAA de verdad y
# un tablero de mentira. Hace falta docker. Usa los mismos nombres que el respaldo instalado: donde ya hay uno, no corre.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
N8N="${1:-n8nio/n8n:2.44.4}"
CARPETA="$(mktemp -d)"
chmod 777 "$CARPETA"
export RED_N8N=n8n-de-prueba ENSO_SITIO=http://127.0.0.1:8099 TABLERO_TORMENTAS_TOKEN=0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
bien() { echo "bien: $1"; }
mal() { printf 'MAL: %s\n' "$1" >&2; exit 1; }
espera() { [[ "$1" == *"$2"* ]] || mal "esperaba «$2» y dijo: ${1:0:1500}"; bien "$3"; }
for hay in 'container inspect tormentas' 'volume inspect tormentas_datos'; do
  # shellcheck disable=SC2086 # son varias palabras
  ! docker $hay >/dev/null 2>&1 || mal 'aquí ya está instalado el respaldo, y esta prueba lo borraría: corre en otra computadora'
done
compose() { docker compose --file nube/tormentas/compose.yml "$@"; }
termina() {
  docker logs tormentas 2>&1 | tail -20 || true
  docker rm --force tablero-de-mentira n8n-de-prueba >/dev/null 2>&1 || true
  compose down --volumes >/dev/null 2>&1 || true
  docker network rm "$RED_N8N" >/dev/null 2>&1 || true
}
trap termina EXIT

for falta in RED_N8N TABLERO_TORMENTAS_TOKEN; do
  ! env "$falta=" docker compose --file nube/tormentas/compose.yml config >/dev/null 2>&1 || mal "sin $falta arranca igual"
done
bien 'sin la red o sin la clave no arranca, y dice cuál falta'
docker network create "$RED_N8N" >/dev/null
compose up --detach --build --quiet-pull 2>&1 | tail -3
# El tablero de mentira comparte la dirección del contenedor: el programa no manda su clave sin cifrar a otra máquina.
docker run --detach --name tablero-de-mentira --network container:tormentas --env ESCUCHA=0.0.0.0 --volume "$PWD/nube/tormentas/de_mentira.py:/de_mentira.py:ro" \
  tormentas python /de_mentira.py >/dev/null
[[ -z "$(docker port tormentas)" ]] || mal 'abre un puerto del servidor'
bien 'no abre ningún puerto del servidor'

sed 's|https://enso-peru.pages.dev/|http://tormentas:8099/|' n8n/tormentas-respaldo/enso-n8n-tormentas-respaldo.json > "$CARPETA/flujo.json"
sed 's|http://tormentas:8080/vuelta||; s|EnsoRespTorment1|EnsoRespTorment2|' "$CARPETA/flujo.json" > "$CARPETA/solo-mira.json"
sed 's|15 \* 60e3|8e3|; s|EnsoRespTorment2|EnsoRespTorment3|' "$CARPETA/solo-mira.json" > "$CARPETA/apurado.json"  # vueltas de 8 segundos
# Con la protección que trae n8n contra pedidos a la red interna, y el permiso que dice la guía.
docker run --detach --name n8n-de-prueba --network "$RED_N8N" --user root --volume "$CARPETA:/w" --env N8N_DIAGNOSTICS_ENABLED=false \
  --env N8N_SSRF_PROTECTION_ENABLED=true --env N8N_SSRF_ALLOWED_HOSTNAMES=tormentas --entrypoint sleep "$N8N" 3000 >/dev/null
en_n8n() { docker exec n8n-de-prueba sh -c "$1"; }
for f in flujo solo-mira apurado; do en_n8n "n8n import:workflow --input=/w/$f.json" >/dev/null; done
flujo() { en_n8n "n8n execute --id=${1:-EnsoRespTorment1} --rawOutput > /w/dijo.json 2>&1" || true; cat "$CARPETA/dijo.json"; }
en_tormentas() { docker exec tormentas python -c "$1"; }
de_cero() {  # sin nada guardado, y con un envío propio de hace una hora si se pide
  en_tormentas "import json, pathlib, shutil, time; r = pathlib.Path('/datos'); [shutil.rmtree(x) if x.is_dir() else x.unlink() for x in r.iterdir()]
if '${1:-}': (r / 'estado.json').write_text(json.dumps({'enviado': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(time.time() - 3600))}))"
}
la_otra() { en_tormentas "import urllib.request as u; u.build_opener(u.ProxyHandler({})).open(u.Request('http://127.0.0.1:8099/la-otra', method='POST'))"; }

espera "$(flujo EnsoRespTorment2)" 'con problemas: avisa si sigue en la vuelta siguiente' 'sin contenedor mira el sitio, y a la primera dice que no hay nada y no avisa'
# De lo que n8n recuerda de una vuelta a otra depende que avise: si no lo guardara, cada una parecería la primera.
espera "$(flujo EnsoRespTorment3)" 'con problemas: avisa' 'la primera vuelta no avisa'
for _ in 1 2 3 4 5 6; do
  aviso="$(flujo EnsoRespTorment3)"
  [[ "$aviso" != *'"finished": true'* ]] && break
  sleep 1
done
espera "$aviso" 'Error: El sitio no tiene ningún pronóstico' 'n8n recuerda el problema de una vuelta a la otra, y entonces avisa'
espera "$(flujo)" '"respaldo": "envio"' 'con el tablero vacío, el respaldo calcula y envía'
la_otra
de_cero
espera "$(flujo)" '"respaldo": "ensayo"' 'recién instalado, con la otra al día, envía uno para probar que puede'
la_otra
de_cero con-envio
espera "$(flujo)" '"respaldo": "callo"' 'con la otra al día, calcula y calla'
espera "$(flujo EnsoRespTorment2)" '"respaldo": "sin respaldo"' 'sin contenedor, el flujo solo mira el sitio'
echo 'bien: todo'
