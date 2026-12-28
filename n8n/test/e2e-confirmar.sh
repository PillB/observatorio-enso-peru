#!/usr/bin/env bash
# Prueba de punta a punta del flujo «correo de confirmación» con n8n de verdad (Docker): importa el flujo con un
# secreto de prueba y una credencial de Gmail falsa, lo publica, arranca n8n y le manda lo mismo que manda el sitio
# (functions/_lib/boletin-subs.js). Comprueba que el secreto se exige, que «Armar correo» escribe el correo con su propio
# texto (no con el del pedido) y llega a «Enviar por Gmail» (que falla con la credencial falsa: no se manda nada). Un
# pedido sin tipo ni clave debe quedar en «Armar correo».
#
#   n8n/test/e2e-confirmar.sh <imagen de n8n> <carpeta de trabajo>
set -euo pipefail

IMG=$1
WORK=$(mkdir -p "$2" && cd "$2" && pwd)
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
# 5679 es el puerto del «task broker» de n8n 2.x: se usa otro.
NPORT=${N8N_TEST_PORT:-5688}
chmod 777 "$WORK"
NAME="enso-confirmar-$$"
trap 'docker logs "$NAME" > "$WORK/n8n.log" 2>&1 || true; docker rm -f "$NAME" >/dev/null 2>&1 || true; [ -f "$WORK/ok" ] || tail -60 "$WORK/n8n.log" 2>/dev/null || true' EXIT

cp "$ROOT/n8n/dist/enso-n8n-boletin-confirmar.json" "$WORK/confirmar.json"
cat > "$WORK/credenciales.json" <<'JSON'
[{"id":"EnsoGmailCred001","name":"Gmail boletín ENSO","type":"gmailOAuth2","data":{"clientId":"x","clientSecret":"y","oauthTokenData":{"access_token":"falso","refresh_token":"falso","token_type":"Bearer","expiry_date":1}}},
 {"id":"EnsoBolHook0001","name":"Boletín: secreto del sitio","type":"httpHeaderAuth","data":{"name":"X-Enso-Secret","value":"secreto-de-prueba"}}]
JSON
ID=$(jq -r '.id' "$WORK/confirmar.json")

run() { docker run --rm --network host -u root -v "$WORK:/w" -e N8N_USER_FOLDER=/w/n8n-home --entrypoint sh "$IMG" -c "$1"; }
run "n8n import:credentials --input=/w/credenciales.json && n8n import:workflow --input=/w/confirmar.json && \
  (n8n publish:workflow --id=$ID 2>/dev/null || n8n update:workflow --id=$ID --active=true)"
docker run -d --name "$NAME" --network host -u root -v "$WORK:/w" -e N8N_USER_FOLDER=/w/n8n-home \
  -e N8N_PORT="$NPORT" -e N8N_LISTEN_ADDRESS=0.0.0.0 -e NO_PROXY=127.0.0.1,localhost --entrypoint sh "$IMG" -c "n8n start" >/dev/null
URL="http://127.0.0.1:$NPORT/webhook/enso-boletin-confirmar"
ready=
for _ in $(seq 1 90); do
  code=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$URL" || true)
  # Solo cuenta el rechazo del propio webhook (sin el secreto): mientras arranca, n8n 1.x contesta a todo
  # «200 n8n is starting up. Please wait», y después 404 hasta que registra el webhook.
  case "$code" in 401|403) ready=1; break ;; esac
  sleep 2
done
[ -n "$ready" ] || { echo "el webhook no llegó a exigir el secreto (último código: $code)"; exit 1; }

# El mismo cuerpo que manda el sitio (functions/_lib/boletin-subs.js): el flujo solo usa la dirección, el tipo y la clave.
CLAVE=0123456789abcdef0123456789abcdefAb_-Ab_-Ab_-Ab_-Ab_-Ab_-Ab_-Ab_-Ab_-Ab_-xyz
b64() { printf %s "$1" | base64 -w0; }
echo "{\"to\":\"prueba@example.com\",\"tipo\":\"confirmar\",\"clave\":\"$CLAVE\",\"enc\":\"base64\",\"subject_b64\":\"$(b64 'Otro asunto')\",\"html_b64\":\"$(b64 '<p>otro texto</p>')\"}" > "$WORK/pedido.json"
post() { curl -s -o "$WORK/$1.out" -w '%{http_code}' -X POST "$URL" -H 'content-type: application/json' ${2:+-H "X-Enso-Secret: $2"} --data-binary "@$WORK/$3"; }
# Con el secreto bueno pero sin tipo ni clave, un asunto y un HTML propios no se mandan.
echo "{\"to\":\"prueba@example.com\",\"enc\":\"base64\",\"subject_b64\":\"$(b64 'Otro asunto')\",\"html_b64\":\"$(b64 '<p>otro texto</p>')\"}" > "$WORK/malo.json"

c=$(post sin-secreto "" pedido.json); echo "sin secreto: $c"; [ "$c" = 403 ] || [ "$c" = 401 ]
c=$(post falso "otro" pedido.json); echo "secreto falso: $c"; [ "$c" = 403 ] || [ "$c" = 401 ]
c=$(post bueno "secreto-de-prueba" pedido.json); echo "pedido del sitio: $c $(head -c 200 "$WORK/bueno.out")"
c=$(post malo "secreto-de-prueba" malo.json); echo "pedido mal formado: $c"
sleep 3
# Parar n8n (sin borrarlo) para leer la base de datos ya escrita; los registros quedan para la trampa de salida.
docker stop -t 20 "$NAME" >/dev/null 2>&1 || true
# Las ejecuciones guardadas (n8n guarda las fallidas): la buena pasó «Armar correo»; la mala no.
sudo python3 - "$WORK/n8n-home/.n8n/database.sqlite" <<'PY'
import json, sqlite3, sys
db = sqlite3.connect(sys.argv[1])

def unflat(text):
    """n8n guarda la ejecución con «flatted»: cada cadena va aparte y se la nombra por su índice."""
    arr = json.loads(text)
    seen = {}
    def rev(v):
        if isinstance(v, str) and v.isdigit() and int(v) < len(arr):
            i = int(v)
            if i in seen:
                return seen[i]
            x = arr[i]
            if isinstance(x, (dict, list)):
                out = {} if isinstance(x, dict) else []
                seen[i] = out
                for k, w in (x.items() if isinstance(x, dict) else enumerate(x)):
                    r = rev(w)
                    if isinstance(out, dict): out[k] = r
                    else: out.append(r)
                return out
            return x
        if isinstance(v, dict):
            return {k: rev(w) for k, w in v.items()}
        if isinstance(v, list):
            return [rev(w) for w in v]
        return v
    return rev("0")

runs = []
for (data,) in db.execute("SELECT d.data FROM execution_data d JOIN execution_entity e ON e.id = d.executionId ORDER BY e.id"):
    rd = unflat(data)["resultData"]
    err = (rd.get("error") or {}).get("message")
    nodes = list(rd.get("runData", {}).keys())
    subj = None
    for r in rd.get("runData", {}).get("Armar correo", []):
        for br in (r.get("data") or {}).get("main") or []:
            for it in br or []:
                subj = it.get("json", {}).get("subject")
    runs.append({"nodos": nodes, "ultimo": rd.get("lastNodeExecuted"), "error": err, "asunto": subj})
    print(runs[-1])
assert len(runs) == 2, f"se esperaban 2 ejecuciones guardadas (hay {len(runs)})"
bueno, malo = runs
assert bueno["asunto"] == "Confirme su suscripción al Boletín El Niño · Perú", "«Armar correo» no usó su propio asunto"
assert "Enviar por Gmail" in bueno["nodos"], "el pedido del sitio debe llegar a «Enviar por Gmail»"
assert malo["error"] and "inválido" in malo["error"] and malo["ultimo"] == "Armar correo", "el pedido mal formado debe quedar en «Armar correo»"
print("✓ «Armar correo» escribe su propio correo y llega a Gmail; el pedido sin tipo se rechaza")
PY
touch "$WORK/ok"
