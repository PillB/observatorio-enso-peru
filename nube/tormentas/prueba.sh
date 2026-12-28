#!/usr/bin/env bash
# El contenedor entero como lo corre Google (un procesador, 2 GB y nada que quede escrito), con la NOAA de verdad, un depósito de mentira
# hecho por otros (fsouza/fake-gcs-server) y un tablero de mentira. Hace falta docker. La imagen ya armada va como argumento, o se arma aquí.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
IMAGEN="${1:-tormentas:prueba}"
[[ $# -gt 0 ]] || docker build --quiet --file nube/tormentas/Dockerfile --tag "$IMAGEN" . >/dev/null

DEPOSITO=http://127.0.0.1:4443
python3 nube/tormentas/de_mentira.py &
TABLERO=$!
docker run --detach --rm --name deposito-de-mentira --network host \
  fsouza/fake-gcs-server@sha256:797ce226d62f947c009dc40246b30cfb456b8473d8241407f9d6f2c04e4d69ef -scheme http -host 127.0.0.1 -port 4443 -public-host 127.0.0.1:4443 >/dev/null
trap 'kill "$TABLERO"; docker stop deposito-de-mentira >/dev/null' EXIT
curl --noproxy '*' --fail --silent --retry 10 --retry-connrefused --retry-delay 1 --header 'Content-Type: application/json' --data '{"name": "memoria"}' "$DEPOSITO/storage/v1/b?project=x" >/dev/null

vuelta() {
  docker run --rm --network host --cpus 1 --memory 2g --read-only --tmpfs /tmp --env HTTPS_PROXY --env NO_PROXY=127.0.0.1 --env ENSO_CUBETA="$1" \
    --env TABLERO_TORMENTAS_TOKEN="$2" --env ENSO_SITIO=http://127.0.0.1:8099 --env GCE_METADATA_HOST=127.0.0.1:8099 --env STORAGE_EMULATOR_HOST="$DEPOSITO" "$IMAGEN"
}
falla() { ! vuelta "$@" || { echo 'MAL: algo falló y terminó como si no' >&2; exit 1; }; }  # exige que el programa termine mal
espera() { [[ "$1" == *"$2"* ]] || { printf 'MAL: esperaba «%s» y dijo:\n%s\n' "$2" "$1" >&2; exit 1; }; echo "bien: $3"; }
CLAVE=0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef

dijo="$(falla memoria "${CLAVE//0/1}")"
espera "$dijo" 'HTTP 401' 'con otra clave el tablero no recibe, y se dice'
dijo="$(vuelta memoria "$CLAVE")"
espera "$dijo" '"severity": "INFO"' 'recuerda el pronóstico que no se pudo enviar, y lo envía'
espera "$(curl --noproxy '*' --silent http://127.0.0.1:8099/api/tablero/tormentas)" '"schema":"tablero-tormentas/1"' 'el tablero lo tiene'
dijo="$(vuelta memoria "$CLAVE")"
espera "$dijo" '"severity": "INFO"' 'la siguiente sigue desde ahí'
espera "$(curl --noproxy '*' --silent "$DEPOSITO/storage/v1/b/memoria/o")" 'copia-' 'quedó la copia del día'
dijo="$(falla otra "$CLAVE")"
espera "$dijo" 'ni deja nada guardado' 'sin depósito se calcula igual, y se dice'
curl --noproxy '*' --fail --silent --request DELETE "$DEPOSITO/storage/v1/b/memoria/o/tormentas.tar"
dijo="$(falla memoria "$CLAVE")"
espera "$dijo" 'se siguió con copia-' 'si alguien borra la memoria, sigue con la copia'
dijo="$(vuelta memoria "$CLAVE")"
espera "$dijo" '"severity": "INFO"' 'y la siguiente ya no la echa de menos'
