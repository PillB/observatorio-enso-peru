#!/usr/bin/env bash
# La rama data-tormentas (docs/tormentas.md): un solo commit con los pronósticos de los últimos 21 días y la cuenta de los
# días ya comprobados. Un solo commit porque 140 al día harían crecer el repositorio sin fin.
#
#   tormentas-rama.sh abrir COPIA [AAAA/MM/DD...]   La rama en la carpeta COPIA. Con días, baja solo esos: entera pesa unos
#                                                   70 MB y el cálculo la abre cada 10 minutos.
#   tormentas-rama.sh nuevo COPIA NUEVO             Lo que el cálculo agregó en COPIA, a la carpeta NUEVO.
#   tormentas-rama.sh revisar QUÉ NUEVO             ¿NUEVO trae solo lo que QUÉ puede traer? Si no, sale con 2.
#   tormentas-rama.sh guardar QUÉ NUEVO             Lo revisa, lo agrega a la rama, borra lo de más de 21 días y sube.
#
# NUEVO llega del trabajo que lee archivos de internet, que no tiene permiso de escribir. `guardar` sí lo tiene y por eso no
# le cree. QUÉ dice cuál de los dos trabajos lo manda, y cada uno puede traer una sola cosa:
#   pronostico   Uno, de una imagen de las últimas 3 horas: uno con fecha vieja se habría hecho sabiendo qué pasó.
#   cuenta       comprobacion.jsonl con un día más y los anteriores intactos.
# Tampoco se reemplaza un pronóstico ya guardado.
#
# Dos trabajos guardan aquí, el cálculo y la cuenta diaria. Cada subida exige que la rama siga como se leyó; si otro la
# cambió, se vuelve a empezar sobre lo nuevo.
set -euo pipefail
export LC_ALL=C

RAMA=data-tormentas
DIAS=21
PAUSA=${PAUSA:-5}
MAX_BYTES=2000000      # un pronóstico pesa unos 40 000
MAX_LINEA=100000       # un día de la cuenta pesa unos 13 000; el archivo entero crece sin límite, unos 5 MB al año
HORAS=3
REMOTO=${REMOTO:-https://github.com/${GITHUB_REPOSITORY:-}.git}
PRONOSTICO='^pronosticos/([0-9]{4}/[0-9]{2}/[0-9]{2}/[0-9]{4})\.npz$'
CUENTA=comprobacion.jsonl

falla() { echo "::error::$1" >&2; exit 1; }
# Lo que llegó no es lo que tenía que llegar. Con otro código, para que nadie lo confunda con una falla de la red.
rechaza() { echo "::error::$1" >&2; exit 2; }

abrir() {
  local copia=$1 hay; shift
  # Un error de red no es una rama que no existe: se pregunta antes, para no empezar de cero por una falla.
  hay=$(git ls-remote "$REMOTO" "refs/heads/$RAMA") || return 1
  if [ -z "$hay" ]; then
    git init -q -b "$RAMA" "$copia" && git -C "$copia" remote add origin "$REMOTO"
  elif [ $# -eq 0 ]; then
    git clone -q --depth=1 --single-branch -b "$RAMA" "$REMOTO" "$copia"
  else
    git clone -q --depth=1 --single-branch -b "$RAMA" --filter=blob:none --no-checkout "$REMOTO" "$copia" \
      && git -C "$copia" sparse-checkout set --cone "${@/#/pronosticos/}" && git -C "$copia" checkout -q "$RAMA"
  fi
}

nuevo() {
  local copia=$1 destino=$2 f
  mkdir -p "$destino"
  destino=$(cd "$destino" && pwd)
  cd "$copia"
  git ls-files --others --modified -- pronosticos "$CUENTA" | while read -r f; do cp --parents -- "$f" "$destino"; done
}

# ¿AAAA/MM/DD/HHMM es una hora que existe, de las últimas HORAS? Se compara como hora y no como texto: cerca de la medianoche
# las 24:30 de ayer, o un 30 de febrero, quedarían en medio, y con un nombre así fallan todos los cálculos que siguen.
reciente() {
  local m=$1 t ahora
  t=$(date -u -d "${m:0:4}-${m:5:2}-${m:8:2} ${m:11:2}:${m:13:2}" +%s 2>/dev/null) || return 1
  ahora=$(date -u +%s)
  [ "$t" -le "$ahora" ] && [ "$t" -ge $((ahora - HORAS * 3600)) ]
}

# El nombre de lo que trae NUEVO, o nada si está vacío. Se revisa todo antes de tocar la rama.
revisar() {
  local que=$1 nuevo=$2 f
  # Con «|| falla»: dentro de $(…) bash no se detiene solo, y una carpeta que no existe pasaría por una vacía.
  f=$(cd "$nuevo" && find . ! -type d -printf '%P\n') || falla "No se pudo leer la carpeta $nuevo"
  [ -n "$f" ] || return 0
  [ "$(wc -l <<<"$f")" -eq 1 ] || rechaza "Se esperaba un archivo y llegaron: ${f//$'\n'/, }"
  [ -f "$nuevo/$f" ] && [ ! -L "$nuevo/$f" ] || rechaza "No es un archivo común: $f"
  case $que in
    pronostico)
      [[ $f =~ $PRONOSTICO ]] || rechaza "Archivo inesperado: $f"
      reciente "${BASH_REMATCH[1]}" || rechaza "El pronóstico no es de las últimas $HORAS horas: $f"
      [ "$(stat -c %s "$nuevo/$f")" -le "$MAX_BYTES" ] || rechaza "Archivo demasiado grande: $f" ;;
    cuenta) [ "$f" = "$CUENTA" ] || rechaza "Archivo inesperado: $f" ;;
    *) falla "QUÉ es pronostico o cuenta, no «$que»" ;;
  esac
  echo "$f"
}

guardado() { git -C "$1" ls-files --error-unmatch -- "$2" >/dev/null 2>&1; }

# Un día más al final y nada cambiado antes. Una línea a medias, o que no es la cuenta de un día, detendría el cálculo y la
# cuenta hasta que alguien la quite a mano: los dos leen este archivo entero.
un_dia_mas() {
  local antes=$1 ahora=$2 bytes=0 dia
  [ ! -f "$antes" ] || bytes=$(stat -c %s "$antes")
  [ "$bytes" -eq 0 ] || cmp -s -n "$bytes" "$antes" "$ahora" || rechaza "$CUENTA cambia un día ya contado"
  [ "$(tail -c "+$((bytes + 1))" "$ahora" | wc -l)" -eq 1 ] && [ -z "$(tail -c 1 "$ahora")" ] || rechaza "$CUENTA tenía que traer un día más"
  [ $(($(stat -c %s "$ahora") - bytes)) -le "$MAX_LINEA" ] || rechaza "El día nuevo de $CUENTA es demasiado grande"
  dia=$(tail -n 1 "$ahora" | jq -er 'select(.v | type == "number") | .dia | select(test("^[0-9]{4}-[0-9]{2}-[0-9]{2}$"))' 2>/dev/null) \
    && [ "$(date -u -d "$dia" +%F 2>/dev/null)" = "$dia" ] && [[ $dia < $(date -u +%F) ]] || rechaza "El día nuevo de $CUENTA no es la cuenta de un día que ya terminó"
  [ ! -f "$antes" ] || ! grep -qF "\"dia\":\"$dia\"" "$antes" || rechaza "$CUENTA ya tenía el $dia"
}

agrega() {
  local nuevo=$1 copia=$2 f=$3
  # Lo mismo que ya está: una subida que llegó y cuya respuesta se perdió, o un trabajo que se volvió a correr.
  if cmp -s "$copia/$f" "$nuevo/$f"; then return 0; fi
  if [ "$f" = "$CUENTA" ]; then un_dia_mas "$copia/$f" "$nuevo/$f"; elif guardado "$copia" "$f"; then return 0; fi
  mkdir -p "$(dirname "$copia/$f")"
  cp -- "$nuevo/$f" "$copia/$f"
  git -C "$copia" add --sparse -- "$f" || return 1
}

poda() {
  local copia=$1 limite dia
  limite=$(date -u -d "-$DIAS days" +%Y/%m/%d)
  git -C "$copia" ls-files pronosticos | cut -d/ -f2-4 | sort -u | while read -r dia; do
    if [[ $dia < $limite ]]; then git -C "$copia" rm -rq --cached --sparse -- "pronosticos/$dia"; fi
  done
}

sube() {
  local copia=$1 antes arbol commit
  antes=$(git -C "$copia" rev-parse -q --verify HEAD || true)
  arbol=$(git -C "$copia" write-tree) || return 1
  [ "$arbol" != "$(git -C "$copia" rev-parse -q --verify 'HEAD^{tree}' || true)" ] || { echo "Nada nuevo que guardar."; return 0; }
  commit=$(git -C "$copia" -c user.name=observatorio-bot -c user.email='github-actions[bot]@users.noreply.github.com' \
    commit-tree "$arbol" -m 'data(tormentas): pronósticos de los últimos 21 días y su comprobación') || return 1
  git -C "$copia" push -q --force-with-lease="$RAMA:$antes" origin "$commit:refs/heads/$RAMA"
}

guardar() {
  local nuevo=$2 f copia intento
  f=$(revisar "$1" "$nuevo")
  [ -n "$f" ] || { echo "Nada nuevo que guardar."; return 0; }
  for intento in 1 2 3 4; do
    copia=$(mktemp -d)/rama
    if abrir "$copia" "$(date -u +%Y/%m/%d)"; then
      agrega "$nuevo" "$copia" "$f"
      poda "$copia"
      if sube "$copia"; then return 0; fi
    fi
    echo "Intento $intento: la rama no se pudo leer o cambió mientras se guardaba." >&2
    sleep $((intento * PAUSA))
  done
  falla "No se pudo guardar en $RAMA tras $intento intentos."
}

case "${1:-}" in
  abrir | nuevo | revisar | guardar) "$@" ;;
  *) falla "Uso: tormentas-rama.sh abrir|nuevo|revisar|guardar …" ;;
esac
