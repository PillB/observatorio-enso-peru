// Reloj de respaldo del Tablero: pide una lectura solo si el tablero lleva más de MAX_HORAS sin recibir ninguna.
//
// El reloj principal es n8n (docs/n8n.md, «Reloj del Tablero»). Este corre en Cloudflare, así que sigue si n8n o los turnos de
// GitHub se detienen. Está escrito y probado, NO instalado: los pasos y el permiso están en docs/tablero/reloj-respaldo.md.
// Con ACTIVO distinto de «si» mira y anota lo que haría, sin pedir nada.
//
// Las pruebas (python/tests/js/tablero-respaldo.test.mjs) le pasan un `fetch` de mentira.

const REPO = 'PillB/observatorio-enso-peru';
const CORRIDAS = `https://api.github.com/repos/${REPO}/actions/workflows/tablero.yml`;
const SALUD = 'https://enso-peru.pages.dev/api/tablero/salud';

/** n8n pide cada hora: con más de dos sin lectura ya faltaron dos pedidos seguidos. */
const MAX_HORAS = 2;
/** Después de una corrida que no envió, se espera: repetir cada media hora gastaría las máquinas de GitHub sin arreglar nada. */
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
  'User-Agent': 'enso-reloj-respaldo', Authorization: `Bearer ${env.GITHUB_TOKEN}` });

/** Por qué no hace falta mirar GitHub, o '' si falta una lectura. */
function alDia(salud) {
  if (salud?.configurado !== true) return 'el tablero no está configurado';
  // Sin número nunca llegó un documento: falta una lectura.
  return typeof salud.horasDesdeExterno === 'number' && salud.horasDesdeExterno <= MAX_HORAS ? 'hay una lectura reciente' : '';
}

/** Por qué hay que esperar a la última corrida, o '' si se puede pedir otra. */
function enCamino(corridas, ahora) {
  const ultima = corridas[0];
  if (!ultima) return '';
  const horas = (ahora - Date.parse(ultima.created_at)) / 3_600_000;
  if (ultima.status !== 'completed' && horas < ATASCO_HORAS) return 'ya hay una corrida en camino';
  return horas < PAUSA_HORAS ? 'la última corrida es de hace menos de una hora' : '';
}

/** Lo que hizo, en una palabra y con su motivo. Un error se lanza: así Cloudflare marca la ejecución como fallida. */
export async function revisa(env, fetch = globalThis.fetch, ahora = Date.now()) {
  const salud = await (await pide(fetch, SALUD, { headers: { 'Cache-Control': 'no-cache' } })).json();
  const sobra = alDia(salud);
  if (sobra) return { hizo: 'nada', porque: sobra };
  if (env.ACTIVO !== 'si') return { hizo: 'nada', porque: 'faltaba una lectura, pero el respaldo está apagado' };
  const { workflow_runs: corridas } = await (await pide(fetch, `${CORRIDAS}/runs?branch=main&per_page=1`, { headers: github(env) })).json();
  const espera = enCamino(corridas, ahora);
  if (espera) return { hizo: 'nada', porque: espera };
  await pide(fetch, `${CORRIDAS}/dispatches`, { method: 'POST', headers: github(env), body: JSON.stringify({ ref: 'main' }) });
  return { hizo: 'pidió una lectura', porque: `horas sin lectura: ${salud.horasDesdeExterno ?? 'nunca llegó una'}` };
}

export default {
  async scheduled(_evento, env) {
    console.log(JSON.stringify(await revisa(env)));
  },
};
