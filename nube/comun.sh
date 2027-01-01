# shellcheck shell=bash
# Lo que comparten los instaladores de Google Cloud: `nube/tormentas/instala.sh` y `nube/tablero/instala.sh`, que lo leen al empezar.
# Quien lo lee pone antes NOMBRE, ETIQUETA, QUIEN (la cuenta con la que corre el programa) y PIERDE (qué se borra al quitarlo).
export CLOUDSDK_CORE_DISABLE_PROMPTS=1 BUILDX_NO_DEFAULT_ATTESTATIONS=1

REGION=us-east1            # gratis para guardar, y al lado de las imágenes de la NOAA
SECRETO="clave-del-tablero"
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
    PROYECTO="enso-$NOMBRE-$(od -An -N4 -tx1 /dev/urandom | tr -d ' \n')"
    gcloud projects create "$PROYECTO" --name="Observatorio ENSO $NOMBRE" --labels="uso=$ETIQUETA"
    printf '%s' "$PROYECTO" >"$RECUERDO"
  fi
  export CLOUDSDK_CORE_PROJECT="$PROYECTO"
  insiste gcloud billing projects link "$PROYECTO" --billing-account="$CUENTA"
  insiste gcloud services enable run.googleapis.com cloudscheduler.googleapis.com secretmanager.googleapis.com artifactregistry.googleapis.com \
    storage.googleapis.com iam.googleapis.com logging.googleapis.com billingbudgets.googleapis.com cloudbilling.googleapis.com
  CUBETA="$PROYECTO-memoria"
  CORRE="$QUIEN@$PROYECTO.iam.gserviceaccount.com"
  RELOJ="reloj-$NOMBRE@$PROYECTO.iam.gserviceaccount.com"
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
# unos 4 dólares así, aunque se cobre cero, y a la mitad del tope manda un correo. gcloud todavía no lo sabe pedir, por eso va directo a su API.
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

# Sin la papelera de siete días que Google pone sola: la memoria se reemplaza 96 veces al día, y las borradas se cobrarían.
cubeta() {
  hay gcloud storage buckets describe "gs://$CUBETA" || gcloud storage buckets create "gs://$CUBETA" --location="$REGION" \
    --uniform-bucket-level-access --public-access-prevention --soft-delete-duration=0
}

pone_memoria() {
  dice "Memoria"
  insiste cubeta
  insiste gcloud storage buckets add-iam-policy-binding "gs://$CUBETA" --member="serviceAccount:$CORRE" --role=roles/storage.objectUser
}

secreto() { hay gcloud secrets describe "$SECRETO" || gcloud secrets create "$SECRETO" --replication-policy=automatic; }

nueva_clave() { printf '%s' "$CLAVE" | gcloud secrets versions add "$SECRETO" --data-file=-; }

estante() {
  hay gcloud artifacts repositories describe "$NOMBRE" --location="$REGION" ||
    gcloud artifacts repositories create "$NOMBRE" --location="$REGION" --repository-format=docker
}

# Se arma aquí mismo, con las versiones fijas del repositorio. Cuántas quedan lo dice `limpieza.json`.
sube_programa() {
  dice "Programa (unos 3 minutos la primera vez)"
  local version
  version="$(git describe --always --dirty 2>/dev/null || date -u +%Y%m%d%H%M)"
  IMAGEN="$IMAGENES/$NOMBRE:$version"
  insiste estante
  insiste gcloud artifacts repositories set-cleanup-policies "$NOMBRE" --location="$REGION" --policy="nube/$NOMBRE/limpieza.json" --no-dry-run
  gcloud auth configure-docker "$REGION-docker.pkg.dev" --quiet
  docker build --platform linux/amd64 --file "nube/$NOMBRE/Dockerfile" --tag "$IMAGEN" .
  insiste docker push "$IMAGEN"
}

usa_instalado() {
  PROYECTO="$(busca_proyecto)" || exit 1
  [[ -n "$PROYECTO" ]] || falla "$(nada_instalado)"
  export CLOUDSDK_CORE_PROJECT="$PROYECTO"
}

quita() {
  local seguro
  usa_instalado
  read -rp "Se borra el proyecto $PROYECTO con $PIERDE. Escribir BORRAR para seguir: " seguro
  [[ "$seguro" == BORRAR ]] || falla "no se borró nada"
  gcloud projects delete "$PROYECTO"
}
