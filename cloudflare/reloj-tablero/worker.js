// Reloj del Tablero en Cloudflare, en paralelo con el de n8n: si uno se detiene, el otro sigue pidiendo las lecturas.
//
// Cada 15 minutos mira hace cuánto llegó cada documento y pide una corrida solo si falta: con n8n al día no pide nada, y dos relojes
// no hacen dos lecturas. Los pasos y el permiso están en docs/tablero/reloj-respaldo.md. Con ACTIVO distinto de «si» mira y anota lo
// que haría, sin pedir nada.
//
// Las pruebas (python/tests/js/tablero-respaldo.test.mjs) le pasan un `fetch` de mentira.

const REPO = 'PillB/observatorio-enso-peru';
const FLUJOS = `https://api.github.com/repos/${REPO}/actions/workflows`;
const SALUD = 'https://enso-peru.pages.dev/api/tablero/salud';

/** n8n pide a los 7 minutos de cada hora y la lectura tarda unos 5: con él al día, la última nunca pasa de una hora y pocos minutos. */
const MAX_HORAS = 1.25;
/** Cuándo pide n8n lo que viene, en minutos del día UTC: dos intentos por cada corrida del ECMWF. Se le da ventaja antes de cubrirlo. */
const TURNOS = [9 * 60 + 40, 11 * 60 + 25, 21 * 60 + 40, 23 * 60 + 25];
const VENTAJA_MIN = 20;
/** Después de una corrida que no envió, se espera: repetir sin pausa gastaría las máquinas de GitHub sin arreglar nada. */
const PAUSA_HORAS = 1;
/** Una corrida sin terminar cuenta como en camino hasta aquí; con más, quedó atascada. */
const ATASCO_HORAS = 3;
const LIMITE_MS = 20_000;

async function pide(fetch, url, opciones = {}) {
  const r = await fetch(url, { ...opciones, signal: AbortSignal.timeout(LIMITE_MS) });
  if (!r.ok) throw new Error(`${new URL(url).hostname} respondió HTTP ${r.status}`);
  return r;
}

const github = (env) => ({ Accept: 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28',
  'User-Agent': 'enso-reloj-tablero', Authorization: `Bearer ${env.GITHUB_TOKEN}` });

/** Horas desde el último turno de lo que viene al que ya se le dio su ventaja. */
function desdeElTurno(ahora) {
  const minuto = Math.floor(ahora / 60_000) % 1440;
  const pasados = TURNOS.map((t) => (minuto - t - VENTAJA_MIN + 1440) % 1440);
  return (Math.min(...pasados) + VENTAJA_MIN) / 60;
}

/** Lo que se pide: el flujo, el campo de la API con las horas de su último documento y desde cuántas falta uno. */
const PEDIDOS = [
  { flujo: 'tablero.yml', campo: 'horasDesdeExterno', falta: () => MAX_HORAS },
  { flujo: 'tablero-prospectiva.yml', campo: 'horasDesdeProspectiva', falta: desdeElTurno },
];

/** Por qué hay que esperar a la última corrida, o '' si se puede pedir otra. */
function enCamino(corridas, ahora) {
  const ultima = corridas[0];
  if (!ultima) return '';
  const horas = (ahora - Date.parse(ultima.created_at)) / 3_600_000;
  if (ultima.status !== 'completed' && horas < ATASCO_HORAS) return 'ya hay una corrida en camino';
  return horas < PAUSA_HORAS ? 'la última corrida es de hace menos de una hora' : '';
}

async function cubre({ flujo, campo, falta }, salud, env, fetch, ahora) {
  const horas = salud[campo];
  // Sin número nunca llegó un documento: falta uno.
  if (typeof horas === 'number' && horas <= falta(ahora)) return 'nada: hay una lectura reciente';
  if (env.ACTIVO !== 'si') return 'nada: falta una lectura, pero este reloj está apagado';
  const { workflow_runs: corridas } = await (await pide(fetch, `${FLUJOS}/${flujo}/runs?branch=main&per_page=1`, { headers: github(env) })).json();
  const espera = enCamino(corridas, ahora);
  if (espera) return `nada: ${espera}`;
  await pide(fetch, `${FLUJOS}/${flujo}/dispatches`, { method: 'POST', headers: github(env), body: JSON.stringify({ ref: 'main' }) });
  return 'pidió una lectura';
}

/** Flujo → lo que hizo. Si uno falla, el otro se pide igual y después se lanza el error: así Cloudflare marca la ejecución como fallida. */
export async function revisa(env, fetch = globalThis.fetch, ahora = Date.now()) {
  const salud = await (await pide(fetch, SALUD, { headers: { 'Cache-Control': 'no-cache' } })).json();
  if (salud?.configurado !== true) return { tablero: 'nada: no está configurado' };
  const hechos = await Promise.allSettled(PEDIDOS.map((p) => cubre(p, salud, env, fetch, ahora)));
  const fallas = hechos.filter((h) => h.status === 'rejected').map((h) => h.reason.message);
  if (fallas.length) throw new Error(fallas.join('; '));
  return Object.fromEntries(PEDIDOS.map((p, i) => [p.flujo, hechos[i].value]));
}

export default {
  async scheduled(_evento, env) {
    console.log(JSON.stringify(await revisa(env)));
  },
};
