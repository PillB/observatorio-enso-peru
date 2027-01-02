#!/usr/bin/env bash
# El contenedor entero como lo corre Google (un cuarto de procesador, 512 MB y nada que quede escrito), con las fuentes de verdad, un depósito de
# mentira hecho por otros (fsouza/fake-gcs-server) y un Tablero de mentira. Hace falta docker. Que una fuente no conteste no es culpa del
# programa: se exige que lo diga, que lo demás llegue y que quede guardado.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
IMAGEN="${1:-tablero:prueba}"
[[ $# -gt 0 ]] || docker build --quiet --file nube/tablero/Dockerfile --tag "$IMAGEN" . >/dev/null

# Como si después de instalar se hubiera aprobado este mismo commit: así se prueba que el contenedor lo baja de GitHub. Tiene que estar subido.
APROBADO="$(git rev-parse HEAD)"
DEPOSITO=http://127.0.0.1:4443 LECTURA=http://127.0.0.1:8080 TABLERO=http://127.0.0.1:8099
pide() { curl --noproxy '*' --silent "$@"; }
python3 nube/tormentas/de_mentira.py &
MENTIRA=$!
docker run --detach --rm --name deposito-de-mentira --network host \
  fsouza/fake-gcs-server@sha256:797ce226d62f947c009dc40246b30cfb456b8473d8241407f9d6f2c04e4d69ef -scheme http -host 127.0.0.1 -port 4443 -public-host 127.0.0.1:4443 >/dev/null
docker run --detach --name lectura --network host --cpus 0.25 --memory 512m --read-only --tmpfs /tmp --env HTTPS_PROXY --env NO_PROXY=127.0.0.1 --env ENSO_CUBETA=memoria \
  --env TABLERO_NUBE_TOKEN=0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef --env ENSO_SITIO="$TABLERO" --env GCE_METADATA_HOST=127.0.0.1:8099 \
  --env ENSO_INSTALADO=0000000000000000000000000000000000000000 --env ENSO_APROBADO="$APROBADO" \
  --env STORAGE_EMULATOR_HOST="$DEPOSITO" "$IMAGEN" >/dev/null
trap 'docker logs lectura | tail -40; kill "$MENTIRA"; docker rm --force lectura >/dev/null; docker stop deposito-de-mentira >/dev/null' EXIT
pide --fail --retry 10 --retry-connrefused --retry-delay 1 --header 'Content-Type: application/json' --data '{"name": "memoria"}' "$DEPOSITO/storage/v1/b?project=x" >/dev/null
espera() { [[ "$1" == *"$2"* ]] || { printf 'MAL: esperaba «%s» y dijo:\n%s\n' "$2" "$1" >&2; exit 1; }; echo "bien: $3"; }

espera "$(pide --retry 20 --retry-connrefused --retry-delay 1 --request POST "$LECTURA/otra")" 'solo hay POST /vuelta' 'no hace nada más que lo suyo'
pide --max-time 600 --request POST "$LECTURA/vuelta" >/tmp/primera.json &
PRIMERA=$!
sleep 10
espera "$(pide --request POST "$LECTURA/vuelta")" 'ya hay una vuelta en marcha' 'nunca hay dos a la vez'
wait "$PRIMERA"
dijo="$(</tmp/primera.json)"
echo "$dijo"
espera "$dijo" "programa ${APROBADO:0:9}, aprobado" 'corrió el código aprobado, bajado de GitHub'
espera "$dijo" '"segundos":' 'la vuelta terminó y dice cómo le fue'
espera "$(pide "$DEPOSITO/storage/v1/b/memoria/o")" 'tablero.tar' 'quedó guardado lo que recuerda'
externo="$(pide "$TABLERO/api/tablero/externo")" alimentos="$(pide "$TABLERO/api/tablero/alimentos")"
espera "${externo:0:300}${alimentos:0:300}" '"schema":' 'al Tablero le llegó al menos una de las dos lecturas'

# La segunda es la de todos los días: con lo que recuerda, no baja todo otra vez. Sus segundos son los que se pagan.
dijo="$(pide --max-time 600 --request POST "$LECTURA/vuelta")"
echo "$dijo"
espera "$dijo" '"segundos":' 'la segunda también terminó'
[[ "$dijo" != *'no recuerda las anteriores'* ]] || { echo 'MAL: la segunda no encontró lo de la primera' >&2; exit 1; }
