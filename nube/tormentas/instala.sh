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

NOMBRE=tormentas
CADA='3-59/15 * * * *'     # a los minutos 3, 18, 33 y 48: poco después de que la NOAA publica
ETIQUETA=observatorio-enso
QUIEN=calcula
PIERDE="la cuenta de los aciertos"
. nube/comun.sh

pone_cuentas() {
  dice "Permisos: una cuenta que calcula y otra que solo puede encenderla"
  insiste cuenta calcula "Calcula las tormentas"
  insiste cuenta "reloj-$NOMBRE" "Enciende el calculo"  # Google pide de 6 a 30 letras
}

pone_clave() {
  dice "Clave del tablero"
  insiste secreto
  if [[ "${1:-}" == otra ]] || ! hay gcloud secrets versions access latest --secret="$SECRETO"; then
    read -rsp "   Pegar la clave y apretar Enter (no se va a ver): " CLAVE
    echo
    [[ "$CLAVE" =~ ^[0-9a-f]{64}$ ]] || falla "eso no es la clave: son 64 letras y números. En la Mac, tormentas_equipo.py --clave la copia"
    insiste nueva_clave
  fi
  insiste gcloud secrets add-iam-policy-binding "$SECRETO" --member="serviceAccount:$CORRE" --role=roles/secretmanager.secretAccessor
}

# Sin reintentos y con 10 minutos como mucho: la vuelta siguiente es a los 15, y así nunca hay dos a la vez.
pone_calculo() {
  dice "Cálculo"
  insiste gcloud run jobs deploy "$NOMBRE" --image="$IMAGEN" --region="$REGION" --service-account="$CORRE" --cpu=1 --memory=2Gi --max-retries=0 \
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

case "${1:-}" in
  '') instala ;;
  --nuevo) instala nuevo ;;
  --clave) instala otra ;;
  --estado) usa_instalado; ultimas 8 ;;
  --quitar) quita ;;
  *) falla "opción desconocida: $1" ;;
esac
