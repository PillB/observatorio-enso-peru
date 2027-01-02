#!/usr/bin/env bash
# Deja las lecturas del Tablero corriendo en Google Cloud cada 15 minutos (docs/tablero/nube.md).
#
#   bash nube/tablero/instala.sh --nuevo    la primera vez: crea el proyecto e instala
#   bash nube/tablero/instala.sh            actualiza lo ya instalado, o sigue si algo falló a la mitad; no crea otro proyecto
#   (para aprobar otro código sin instalar, la línea que este programa muestra al final)
#   bash nube/tablero/instala.sh --clave    lo mismo, y hace una clave nueva para Cloudflare
#   bash nube/tablero/instala.sh --estado   cómo le fue en las últimas vueltas
#   bash nube/tablero/instala.sh --quitar   borra el proyecto entero, con su memoria (Google lo guarda 30 días)
#
# Se corre en Cloud Shell, la terminal que Google da en el navegador, con la cuenta de quien instala. Va en un proyecto propio, aparte del de las
# tormentas: así ninguno gasta ni detiene al otro. Antes de encender el reloj hace un ensayo y dice qué instituciones no atienden a Google.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."

NOMBRE=tablero
CADA='13-59/15 * * * *'    # a los minutos 13, 28, 43 y 58: lejos de los de las tormentas
ETIQUETA=observatorio-enso-tablero
QUIEN=lector-tablero
PIERDE="lo que recuerda de las lecturas"
NUEVA=""
. nube/comun.sh

# Aquí el gasto depende de cuánto tarden las fuentes: sin el aviso y el tope no se enciende nada.
exige_tope() {
  [[ ${#FALTO[@]} -eq 0 ]] || falla "falta el aviso o el tope de gasto, y sin ellos no se enciende. Crearlos con los nombres «Aviso $PROYECTO» y «Tope $PROYECTO» (este, del tipo que detiene Cloud Run), y repetir."
}

hay_reloj() { hay gcloud scheduler jobs describe "$NOMBRE" --location="$REGION"; }

pone_cuentas() {
  dice "Permisos: una cuenta que lee y otra que solo puede encenderla"
  insiste cuenta "$QUIEN" "Lee las fuentes del Tablero"
  insiste cuenta "reloj-$NOMBRE" "Enciende la lectura"
}

# La clave la hace este programa: nadie la escribe ni la elige. Se muestra una vez, al final, para llevarla a Cloudflare: mientras no se
# llegue al final, que es cuando hay reloj, cada intento hace otra.
pone_clave() {
  dice "Clave del Tablero"
  insiste secreto
  if [[ "${1:-}" == otra ]] || ! hay_reloj; then
    CLAVE="$(od -An -N32 -tx1 /dev/urandom | tr -d ' \n')"
    insiste nueva_clave
    NUEVA="$CLAVE"
  fi
  insiste gcloud secrets add-iam-policy-binding "$SECRETO" --member="serviceAccount:$CORRE" --role=roles/secretmanager.secretAccessor
}

# Un cuarto de procesador, que es lo que alcanza gratis: casi todo el tiempo se espera a las fuentes. Con menos de un procesador, Google pide atender
# de a un pedido y la primera generación. Una sola máquina y 10 minutos como mucho: la vuelta siguiente es a los 15, y así nunca hay dos a la vez.
# Corre el código que se instala y ningún otro, hasta que quien tiene esta cuenta apruebe uno (ENSO_APROBADO).
pone_lectura() {
  dice "Lectura"
  insiste gcloud run deploy "$NOMBRE" --image="$IMAGEN" --region="$REGION" --service-account="$CORRE" --cpu=0.25 --memory=512Mi --concurrency=1 \
    --min-instances=0 --max-instances=1 --timeout=600 --execution-environment=gen1 --cpu-throttling --no-allow-unauthenticated \
    --set-env-vars="ENSO_CUBETA=$CUBETA,ENSO_INSTALADO=$COMMIT,ENSO_APROBADO=$COMMIT" --set-secrets="TABLERO_NUBE_TOKEN=$SECRETO:latest"
  insiste gcloud run services add-iam-policy-binding "$NOMBRE" --region="$REGION" --member="serviceAccount:$RELOJ" --role=roles/run.invoker
  DIRECCION="$(gcloud run services describe "$NOMBRE" --region="$REGION" --format='value(status.url)')" && [[ "$DIRECCION" == https://* ]] ||
    falla "Google no dijo en qué dirección quedó la lectura. Repetir en un minuto."
}

ensayo() {
  dice "Ensayo: lee todo y no envía nada (hasta 8 minutos)"
  local pase
  pase="$(gcloud auth print-identity-token)" || falla "Google no dio el pase para el ensayo."$'\n'"$(otra_cuenta)"
  ENSAYO="$(curl --silent --show-error --max-time 595 --request POST --data '' \
    --config <(printf 'header = "Authorization: Bearer %s"\n' "$pase") "$DIRECCION/ensayo")" || true
  python3 -I - "$ENSAYO" <<'FIN' || falla "el ensayo no contestó lo que se esperaba; el reloj no se encendió. Contestó: ${ENSAYO:0:300}"
import json
import sys
x = json.loads(sys.argv[1])
print("  ", x["message"])
for que in x.get("faltan", []) + x.get("alimentos", []):
    print("    no respondió:", que)
FIN
  [[ "$ENSAYO" == *'"sirve": true'* ]] ||
    falla "desde Google no se pudo leer ni el Tablero ni Alimentos. El reloj no se encendió, y las lecturas siguen en GitHub como hasta ahora."
}

reloj() {
  local hace=create
  if hay_reloj; then hace=update; fi
  gcloud scheduler jobs "$hace" http "$NOMBRE" --location="$REGION" --schedule="$CADA" --time-zone=Etc/UTC --http-method=POST --uri="$DIRECCION/vuelta" \
    --attempt-deadline=600s --max-retry-attempts=0 --oidc-service-account-email="$RELOJ" --oidc-token-audience="$DIRECCION"
}

muestra_clave() {
  dice "Un paso más, en Cloudflare"
  cat <<FIN
   En https://dash.cloudflare.com: Workers & Pages, el proyecto del sitio, Settings, Variables and Secrets, Production, Add.
     Tipo:    Secret
     Nombre:  TABLERO_NUBE_TOKEN
     Valor:   $CLAVE
   Vale desde la publicación siguiente del sitio. Hasta entonces el Tablero no recibe lo de Google, y lo sigue leyendo GitHub.
   No se vuelve a mostrar. Si se pierde, --clave hace otra. No pegarla en un chat ni en un correo.
FIN
}

# Sin nada del repositorio en medio: la línea que aprueba es de Google y la corre quien tiene la cuenta.
como_se_aprueba() {
  cat <<FIN
   Corre el código $COMMIT, y ningún otro hasta que se apruebe.
   Para aprobar uno más nuevo, en esta terminal, con el número entero del commit en lugar de COMMIT:
     gcloud run services update $NOMBRE --project=$PROYECTO --region=$REGION --update-env-vars=ENSO_APROBADO=COMMIT
   Qué cambia, antes de aprobarlo: https://github.com/PillB/observatorio-enso-peru/compare/$COMMIT...COMMIT
FIN
}

registro() {
  gcloud logging read "resource.type=cloud_run_revision AND resource.labels.service_name=$NOMBRE AND ($1)" --limit="$2" --freshness=1d \
    --format='value(timestamp.date(tz=America/Lima,format="%d/%m %H:%M"),severity,jsonPayload.message,jsonPayload.segundos,textPayload,protoPayload.status.message)'
}

ultimas() {
  { registro 'jsonPayload.message:*' 8 && echo "-- Lo que dijo Google, si algo falló:" &&
    registro 'severity>=WARNING AND NOT jsonPayload.message:*' 8; } ||
    echo "   El registro no contestó. Está en https://console.cloud.google.com/run?project=$PROYECTO"
}

instala() {
  COMMIT="$(git rev-parse --verify HEAD)" && [[ "$COMMIT" =~ ^[0-9a-f]{40}$ ]] || falla "no se sabe qué código es este. Bajarlo con la línea de la guía, docs/tablero/nube.md."
  prepara_proyecto "$@"
  pone_cuentas
  pone_memoria
  pone_clave "$@"
  sube_programa
  cuida_el_gasto
  exige_tope
  pone_lectura
  ensayo
  dice "Reloj"
  insiste reloj
  dice "Listo: lee cada 15 minutos, proyecto $PROYECTO"
  como_se_aprueba
  [[ -z "$NUEVA" ]] || muestra_clave
}

case "${1:-}" in
  '') instala ;;
  --nuevo) instala nuevo ;;
  --clave) instala otra ;;
  --estado) usa_instalado; ultimas ;;
  --quitar) quita ;;
  *) falla "opción desconocida: $1" ;;
esac
