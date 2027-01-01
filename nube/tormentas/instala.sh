#!/usr/bin/env bash
# Deja el cálculo de tormentas corriendo en Google Cloud cada 15 minutos (docs/tormentas.md, «En Google Cloud»).
#
#   bash nube/tormentas/instala.sh --nuevo    la primera vez: crea el proyecto e instala
#   bash nube/tormentas/instala.sh            actualiza lo ya instalado, o sigue si algo falló a la mitad; no crea otro proyecto
#   bash nube/tormentas/instala.sh --clave    lo mismo, y pide otra vez la clave del tablero
#   bash nube/tormentas/instala.sh --estado   cómo le fue en las últimas vueltas
#   bash nube/tormentas/instala.sh --quitar   borra el proyecto entero, con su memoria (Google lo guarda 30 días)
#
# Se corre en Cloud Shell, la terminal que Google da en el navegador, con la cuenta de quien instala. Todo va en un proyecto propio: no toca
# nada más de esa cuenta. Está hecho para no pasar de lo que Google da gratis cada mes, avisa por correo si algo se cobrara y pone un tope.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
export CLOUDSDK_CORE_DISABLE_PROMPTS=1 BUILDX_NO_DEFAULT_ATTESTATIONS=1

REGION=us-east1            # gratis para guardar, y al lado de las imágenes de la NOAA
NOMBRE=tormentas
SECRETO="clave-del-tablero"
CADA='3-59/15 * * * *'     # a los minutos 3, 18, 33 y 48: poco después de que la NOAA publica
ETIQUETA=observatorio-enso
RECUERDO="$HOME/.$ETIQUETA-proyecto"  # la lista de proyectos de Google puede tardar en mostrar uno recién creado
FALTO=()

dice() { printf '\n== %s\n' "$*"; }
falla() { printf '\nNo se pudo: %s\n' "$*" >&2; exit 1; }
hay() { "$@" >/dev/null 2>&1; }
falta() { FALTO+=("$1"); echo "   $1" >&2; }

# En una cuenta nueva, Google tarda hasta unos minutos en reconocer lo que se acaba de activar o crear: se espera, y si no, se dice qué contestó.
insiste() {
  local espera dijo intento=1
  for espera in ${ESPERAS:-5 10 20 30 45 60 60} 0; do
    if dijo="$("$@" 2>&1)"; then return 0; fi
    [[ "$espera" == 0 ]] || { echo "   Google no lo hizo todavía; se prueba otra vez en $espera segundos ($intento): ${dijo##*$'\n'}" >&2; sleep "${ENSO_PAUSA:-$espera}"; }
    intento=$((intento + 1))
  done
  falla "$*"$'\n'"$dijo"
}

proyecto_vivo() { [[ "$(gcloud projects describe "$1" --format='value(lifecycleState)' 2>/dev/null)" == ACTIVE ]]; }

busca_proyecto() {
  local suyo
  suyo="$(gcloud projects list --filter="labels.uso=$ETIQUETA AND lifecycleState=ACTIVE" --format='value(projectId)' --limit=1)" ||
    falla "Google no contestó qué proyectos hay en esta cuenta. Repetir en un minuto. Si vuelve a pasar:"$'\n'"$(otra_cuenta)"
  if [[ -z "$suyo" && -f "$RECUERDO" ]] && proyecto_vivo "$(<"$RECUERDO")"; then suyo="$(<"$RECUERDO")"; fi
  printf '%s' "$suyo"
}

# Con dos cuentas de Google en el navegador, Cloud Shell puede abrirse con la otra, y sin «Autorizar» no tiene ninguna: gcloud lo dice en inglés y
# pide un comando, no que se mire con cuál se entró.
otra_cuenta() {
  cat <<'FIN'
Dos cosas que revisar:
  1. Con qué cuenta se abrió esta terminal: es el nombre antes de «@cloudshell». Si no es la que tiene la facturación, entrar con esa cuenta a
     https://console.cloud.google.com y abrir la terminal desde ahí, con el botón >_ de arriba a la derecha.
  2. Si es la correcta, falta autorizarla: correr  gcloud auth login  y entrar con ella.
Después, repetir la misma línea.
FIN
}

# Desde otra cuenta de Google el proyecto que ya existe no se ve, y parece una primera vez.
nada_instalado() {
  echo "no hay nada instalado en esta cuenta de Google, y no se creó nada. Si ya estaba instalado:"
  otra_cuenta
  echo "Si es la primera vez, repetir la línea con  --nuevo  al final."
}

elige_cuenta() {
  CUENTA="${ENSO_CUENTA:-}"
  [[ -n "$CUENTA" ]] || CUENTA="$(gcloud billing accounts list --filter=open=true --format='value(name.basename())')" ||
    falla "Google no dejó ver la facturación; arriba está lo que contestó. No se creó nada."$'\n'"$(otra_cuenta)"
  [[ -n "$CUENTA" ]] || falla "esta cuenta de Google todavía no tiene la facturación activada: https://console.cloud.google.com/billing"
  [[ "$CUENTA" != *$'\n'* ]] || falla "hay varias cuentas de facturación. Elegir una y repetir con ENSO_CUENTA=… delante:"$'\n'"$CUENTA"
}

prepara_proyecto() {
  dice "Proyecto"
  elige_cuenta
  PROYECTO="$(busca_proyecto)" || exit 1  # sin saberlo se crearía otro, y dos pasan de lo gratis
  if [[ -z "$PROYECTO" ]]; then
    [[ "${1:-}" == nuevo ]] || falla "$(nada_instalado)"
    PROYECTO="enso-tormentas-$(od -An -N4 -tx1 /dev/urandom | tr -d ' \n')"
    gcloud projects create "$PROYECTO" --name="Observatorio ENSO tormentas" --labels="uso=$ETIQUETA"
    printf '%s' "$PROYECTO" >"$RECUERDO"
  fi
  export CLOUDSDK_CORE_PROJECT="$PROYECTO"
  insiste gcloud billing projects link "$PROYECTO" --billing-account="$CUENTA"
  insiste gcloud services enable run.googleapis.com cloudscheduler.googleapis.com secretmanager.googleapis.com artifactregistry.googleapis.com \
    storage.googleapis.com iam.googleapis.com logging.googleapis.com billingbudgets.googleapis.com cloudbilling.googleapis.com
  CUBETA="$PROYECTO-memoria"
  CALCULA="calcula@$PROYECTO.iam.gserviceaccount.com"
  RELOJ="reloj-tormentas@$PROYECTO.iam.gserviceaccount.com"
  IMAGENES="$REGION-docker.pkg.dev/$PROYECTO/$NOMBRE"
}

ya_puesto() { [[ -n "$(gcloud billing budgets list --billing-account="$CUENTA" --filter="displayName='$1'" --format='value(name)')" ]]; }

# El crédito de bienvenida no se descuenta: si no, mientras dure, un gasto no avisaría. Lo gratis de cada mes sí: Cloud Run lo da como descuento.
alarma() {
  ya_puesto "Aviso $PROYECTO" || gcloud billing budgets create --billing-account="$CUENTA" --display-name="Aviso $PROYECTO" --budget-amount=1 \
    --filter-projects="projects/$PROYECTO" --credit-types-treatment=include-specified-credits --filter-credit-types=FREE_TIER,DISCOUNT \
    --threshold-rule=percent=0.01 --threshold-rule=percent=1.0
}

# Al llegar aquí Google detiene Cloud Run en este proyecto hasta el mes siguiente. Cuenta a precio de lista, sin descontar lo gratis: un mes normal son
# 4 dólares así, aunque se cobre cero, y a la mitad del tope manda un correo. gcloud todavía no lo sabe pedir, por eso va directo a su API.
tope() {
  local pase
  if ya_puesto "Tope $PROYECTO"; then return 0; fi
  pase="$(gcloud auth print-access-token)" || return 1
  curl --silent --show-error --fail-with-body --max-time 60 --header "x-goog-user-project: $PROYECTO" --header 'Content-Type: application/json' \
    --config <(printf 'header = "Authorization: Bearer %s"\n' "$pase") --data @- \
    "https://billingbudgets.googleapis.com/v1/billingAccounts/$CUENTA/budgets" <<FIN
{"displayName": "Tope $PROYECTO", "amount": {"specifiedAmount": {"units": "$1"}}, "spendCap": {"inputState": "CONFIGURED"},
 "budgetFilter": {"projects": ["projects/$PROYECTO"], "services": ["services/152E-C115-5142"], "creditTypesTreatment": "EXCLUDE_ALL_CREDITS",
                  "calendarPeriod": "MONTH"},
 "thresholdRules": [{"thresholdPercent": 0.5}, {"thresholdPercent": 0.8}, {"thresholdPercent": 1.0}],
 "notificationsRule": {"enableProjectLevelRecipients": true}}
FIN
}

# Sin ellos se instala igual, y se dice al final.
cuida_el_gasto() {
  dice "Aviso y tope de gasto"
  local cuanto
  case "$(gcloud billing accounts describe "$CUENTA" --format='value(currencyCode)')" in
    PEN) cuanto=36 ;;
    USD) cuanto=10 ;;
    *) cuanto="" ;;  # en otra moneda, diez podría no alcanzar ni para un día
  esac
  (ESPERAS="5 10" insiste alarma) || falta "El aviso de gasto no quedó puesto. Crearlo a mano: https://console.cloud.google.com/billing/budgets"
  { [[ -n "$cuanto" ]] && (ESPERAS="5 10" insiste tope "$cuanto"); } ||
    falta "El tope de gasto no quedó puesto. Crearlo a mano, de 10 dólares: https://docs.cloud.google.com/billing/docs/how-to/budgets-spend-caps"
}

cuenta() { hay gcloud iam service-accounts describe "$1@$PROYECTO.iam.gserviceaccount.com" || gcloud iam service-accounts create "$1" --display-name="$2"; }

pone_cuentas() {
  dice "Permisos: una cuenta que calcula y otra que solo puede encenderla"
  insiste cuenta calcula "Calcula las tormentas"
  insiste cuenta reloj-tormentas "Enciende el calculo"  # Google pide de 6 a 30 letras
}

# Sin la papelera de siete días que Google pone sola: la memoria se reemplaza 96 veces al día, y las borradas se cobrarían.
cubeta() {
  hay gcloud storage buckets describe "gs://$CUBETA" || gcloud storage buckets create "gs://$CUBETA" --location="$REGION" \
    --uniform-bucket-level-access --public-access-prevention --soft-delete-duration=0
}

pone_memoria() {
  dice "Memoria"
  insiste cubeta
  insiste gcloud storage buckets add-iam-policy-binding "gs://$CUBETA" --member="serviceAccount:$CALCULA" --role=roles/storage.objectUser
}

secreto() { hay gcloud secrets describe "$SECRETO" || gcloud secrets create "$SECRETO" --replication-policy=automatic; }

nueva_clave() { printf '%s' "$CLAVE" | gcloud secrets versions add "$SECRETO" --data-file=-; }

pone_clave() {
  dice "Clave del tablero"
  insiste secreto
  if [[ "${1:-}" == otra ]] || ! hay gcloud secrets versions access latest --secret="$SECRETO"; then
    read -rsp "   Pegar la clave y apretar Enter (no se va a ver): " CLAVE
    echo
    [[ "$CLAVE" =~ ^[0-9a-f]{64}$ ]] || falla "eso no es la clave: son 64 letras y números. En la Mac, tormentas_equipo.py --clave la copia"
    insiste nueva_clave
  fi
  insiste gcloud secrets add-iam-policy-binding "$SECRETO" --member="serviceAccount:$CALCULA" --role=roles/secretmanager.secretAccessor
}

estante() {
  hay gcloud artifacts repositories describe "$NOMBRE" --location="$REGION" ||
    gcloud artifacts repositories create "$NOMBRE" --location="$REGION" --repository-format=docker
}

# Se arma aquí mismo, con las versiones fijas del repositorio. Quedan las dos últimas: una sola ocupa menos de la mitad de lo gratis.
sube_programa() {
  dice "Programa (unos 3 minutos la primera vez)"
  local version
  version="$(git describe --always --dirty 2>/dev/null || date -u +%Y%m%d%H%M)"
  IMAGEN="$IMAGENES/$NOMBRE:$version"
  insiste estante
  insiste gcloud artifacts repositories set-cleanup-policies "$NOMBRE" --location="$REGION" --policy=nube/tormentas/limpieza.json --no-dry-run
  gcloud auth configure-docker "$REGION-docker.pkg.dev" --quiet
  docker build --platform linux/amd64 --file nube/tormentas/Dockerfile --tag "$IMAGEN" .
  insiste docker push "$IMAGEN"
}

# Sin reintentos y con 10 minutos como mucho: la vuelta siguiente es a los 15, y así nunca hay dos a la vez.
pone_calculo() {
  dice "Cálculo"
  insiste gcloud run jobs deploy "$NOMBRE" --image="$IMAGEN" --region="$REGION" --service-account="$CALCULA" --cpu=1 --memory=2Gi --max-retries=0 \
    --task-timeout=10m --set-env-vars="ENSO_CUBETA=$CUBETA" --set-secrets="TABLERO_TORMENTAS_TOKEN=$SECRETO:latest"
  insiste gcloud run jobs add-iam-policy-binding "$NOMBRE" --region="$REGION" --member="serviceAccount:$RELOJ" --role=roles/run.invoker
}

registro() {
  gcloud logging read "resource.type=cloud_run_job AND resource.labels.job_name=$NOMBRE AND ($1)" --limit="$2" --freshness=1d \
    --format='value(timestamp.date(tz=America/Lima,format="%d/%m %H:%M"),severity,jsonPayload.message,textPayload,protoPayload.status.message)'
}

# Lo que dijo el programa, y aparte lo que dijo Google si lo cortó: por tiempo o por memoria.
ultimas() {
  { registro 'jsonPayload.message:*' "$1" && echo "-- Lo que dijo Google, si algo falló:" &&
    registro 'severity>=WARNING AND NOT jsonPayload.message:* OR textPayload:"Timeout ("' "$1"; } ||
    echo "   El registro no contestó. Está en https://console.cloud.google.com/run/jobs?project=$PROYECTO"
}

prueba() {
  dice "Primera vuelta (un minuto)"
  SALIO=no
  if gcloud run jobs execute "$NOMBRE" --region="$REGION" --wait; then SALIO=si; fi
  sleep "${ENSO_PAUSA:-10}"  # el registro llega unos segundos después
  ultimas 1
}

reloj() {
  local hace=create
  if hay gcloud scheduler jobs describe "$NOMBRE" --location="$REGION"; then hace=update; fi
  gcloud scheduler jobs "$hace" http "$NOMBRE" --location="$REGION" --schedule="$CADA" --time-zone=Etc/UTC --http-method=POST \
    --uri="https://run.googleapis.com/v2/projects/$PROYECTO/locations/$REGION/jobs/$NOMBRE:run" --oauth-service-account-email="$RELOJ"
}

instala() {
  prepara_proyecto "$@"
  pone_cuentas
  pone_memoria
  pone_clave "$@"
  sube_programa
  cuida_el_gasto
  pone_calculo
  prueba
  dice "Reloj"
  insiste reloj
  dice "Listo: calcula cada 15 minutos, proyecto $PROYECTO"
  [[ "$SALIO" == si ]] || falta "La primera vuelta no terminó bien; arriba dice por qué. Si es el tablero, sigue sola en cuanto reciba."
  [[ ${#FALTO[@]} -eq 0 ]] || { dice "Falta"; printf '   %s\n' "${FALTO[@]}"; }
}

usa_instalado() {
  PROYECTO="$(busca_proyecto)" || exit 1
  [[ -n "$PROYECTO" ]] || falla "$(nada_instalado)"
  export CLOUDSDK_CORE_PROJECT="$PROYECTO"
}

quita() {
  local seguro
  usa_instalado
  read -rp "Se borra el proyecto $PROYECTO con la cuenta de los aciertos. Escribir BORRAR para seguir: " seguro
  [[ "$seguro" == BORRAR ]] || falla "no se borró nada"
  gcloud projects delete "$PROYECTO"
}

case "${1:-}" in
  '') instala ;;
  --nuevo) instala nuevo ;;
  --clave) instala otra ;;
  --estado) usa_instalado; ultimas 8 ;;
  --quitar) quita ;;
  *) falla "opción desconocida: $1" ;;
esac
