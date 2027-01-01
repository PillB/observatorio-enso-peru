// Reloj del Tablero en Cloudflare, en paralelo con el de n8n: si uno se detiene, el otro sigue pidiendo las lecturas.
//
// Cada 15 minutos mira hace cuánto llegó cada documento y pide una corrida solo si falta: con n8n al día no pide nada, y dos relojes
// no hacen dos lecturas. Los pasos y el permiso están en docs/tablero/reloj-respaldo.md. Con ACTIVO distinto de «si» mira y anota lo
// que haría, sin pedir nada.
//
// También atiende un pedido de la página («Pedir datos», docs/tablero/pedir-datos.md): el sitio lo llama por un vínculo de servicio,
// así el permiso de GitHub no sale de aquí. No tiene dirección en internet. Quién puede pedir y cada cuánto lo decide el sitio.
//
// Las pruebas (python/tests/js/tablero-respaldo.test.mjs) le pasan un `fetch` de mentira.

const REPO = 'PillB/observatorio-enso-peru';
const FLUJOS = `https://api.github.com/repos/${REPO}/actions/workflows`;
const SALUD = 'https://enso-peru.pages.dev/api/tablero/salud';

/** Una lectura en cada despertar, cada 15 minutos (pedido del 31 de diciembre de 2026). Solo se salta si acaba de llegar otra, a pedido
 * de una persona o de n8n: con más margen, la que tarda 10 minutos en llegar haría saltar el turno siguiente. */
const MAX_HORAS = 0.05;
/** Cuándo pide n8n lo que viene, en minutos del día UTC: dos intentos por cada corrida del ECMWF. Se le da ventaja antes de cubrirlo. */
const TURNOS = [9 * 60 + 40, 11 * 60 + 25, 21 * 60 + 40, 23 * 60 + 25];
const VENTAJA_MIN = 20;
/** Después de una corrida que no envió, se espera: repetir sin pausa gastaría las máquinas de GitHub sin arreglar nada. La del tablero cabe
 * entre dos despertares; lo que viene sale cuatro veces al día y no gana nada con más. */
const PAUSA_HORAS = 0.1;
const PAUSA_PROSPECTIVA_HORAS = 1;
/** Una corrida sin terminar cuenta como en camino hasta aquí; con más, quedó atascada. */
const ATASCO_HORAS = 3;
const LIMITE_MS = 20_000;
/** Con una persona esperando se corta antes: la página espera 20 segundos. Lo peor son 6 + 6 y, si se perdió la respuesta, 2 + 4 más. */
const LIMITE_PERSONA_MS = 6_000;
const PAUSA_COMPROBAR_MS = 2_000;
const LIMITE_COMPROBAR_MS = 4_000;

const HORA_MS = 3_600_000;
const PASO_MS = 15 * 60_000; // cada cuánto despierta este reloj (wrangler.toml)
/** Si la lectura de siempre empieza dentro de este plazo, no se pide otra. */
const PRONTO_MS = 5 * 60_000;
/** Lo que tarda una lectura en llegar al tablero. Medido en 42 corridas del 28 al 30 de diciembre de 2026: la mitad, menos de 4 minutos; 8 de cada 10, unos 10. */
const TARDA_MS = 5 * 60_000;
/** Lo que un turno puede atrasarse sin darlo por perdido: Cloudflare y n8n tardan unos segundos en pedir, y GitHub en mostrar la corrida. */
const GRACIA_MS = 90_000;
/** Con un documento más nuevo que esto, una corrida que no sea a pedido termina sin leer nada (.github/scripts/tablero-turno.cjs). */
const TURNO_HORAS = 0.2;
/** Esa pregunta la hace la corrida cuando arranca, no cuando se crea: una sin terminar todavía puede cumplir los 12 minutos. */
const ARRANQUE_MS = 60_000;
/** De una en cola no se sabe cuándo arranca. Se cuenta como lectura si puede cumplir los 12 minutos dentro de este plazo (T732). */
const COLA_MS = 15 * 60_000;
/** La API da las horas del último documento en centésimas: 0,054 llega como 0,05, y con eso este reloj todavía no pide. */
const REDONDEO_HORAS = 0.005;
/** n8n pide en el minuto 7 (n8n/build.mjs). Solo se cuenta con él si pidió algo en las últimas dos horas. */
const MINUTO_N8N = 7;
const N8N_VIVO_HORAS = 2;

async function pide(fetch, url, { limite = LIMITE_MS, ...opciones } = {}) {
  const r = await fetch(url, { ...opciones, signal: AbortSignal.timeout(limite) });
  if (!r.ok) throw Object.assign(new Error(`${new URL(url).hostname} respondió HTTP ${r.status}`), { status: r.status });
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
  { flujo: 'tablero.yml', campo: 'horasDesdeExterno', falta: () => MAX_HORAS, pausa: PAUSA_HORAS },
  { flujo: 'tablero-prospectiva.yml', campo: 'horasDesdeProspectiva', falta: desdeElTurno, pausa: PAUSA_PROSPECTIVA_HORAS },
];

/** Por qué hay que esperar a la última corrida, o '' si se puede pedir otra. */
function enCamino(corridas, pausa, ahora) {
  const ultima = corridas[0];
  if (!ultima) return '';
  const horas = (ahora - Date.parse(ultima.created_at)) / 3_600_000;
  if (ultima.status !== 'completed' && horas < ATASCO_HORAS) return 'ya hay una corrida en camino';
  return horas < pausa ? `la última corrida es de hace menos de ${Math.round(pausa * 60)} minutos` : '';
}

async function cubre({ flujo, campo, falta, pausa: entre }, salud, env, fetch, ahora) {
  const horas = salud[campo];
  // Sin número nunca llegó un documento: falta uno.
  if (typeof horas === 'number' && horas <= falta(ahora)) return 'nada: hay una lectura reciente';
  if (env.ACTIVO !== 'si') return 'nada: falta una lectura, pero este reloj está apagado';
  const { workflow_runs: corridas } = await (await pide(fetch, `${FLUJOS}/${flujo}/runs?branch=main&per_page=1`, { headers: github(env) })).json();
  const espera = enCamino(corridas, entre, ahora);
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

// --- Un pedido de la página ---------------------------------------------------------------------------------------------

const creada = (c) => Date.parse(c.created_at);
/** ¿Esa corrida va a leer las fuentes, o termina enseguida porque ya había un documento reciente? */
const lee = (c, leido, ahora) => c.event === 'workflow_dispatch' || ahora + (c.status === 'in_progress' ? ARRANQUE_MS : COLA_MS) - leido >= TURNO_HORAS * HORA_MS;
const viva = (c, leido, ahora) => c.status !== 'completed' && ahora - creada(c) < ATASCO_HORAS * HORA_MS && lee(c, leido, ahora);
/** Cuándo debería llegar lo que ya va: una en cola todavía tiene la lectura entera por delante. Nunca una hora que ya pasó. */
const llega = (c, ahora) => Math.max(creada(c) + TARDA_MS, ahora + (c.status === 'in_progress' ? 2 * 60_000 : TARDA_MS));

/** El primer despertar en que este reloj pedirá solo: con el documento vencido y la pausa desde la última corrida. */
function turnoPropio(leido, corridas) {
  const desde = Math.max(leido + (MAX_HORAS + REDONDEO_HORAS) * HORA_MS, corridas.length ? creada(corridas[0]) + PAUSA_HORAS * HORA_MS : 0) - 1;
  return (Math.floor(desde / PASO_MS) + 1) * PASO_MS;
}

function turnoN8n(leido, corridas, ahora) {
  if (!corridas.some((c) => c.event === 'repository_dispatch' && ahora - creada(c) < N8N_VIVO_HORAS * HORA_MS)) return -Infinity;
  const minuto = MINUTO_N8N * 60_000;
  return Math.ceil((leido + TURNO_HORAS * HORA_MS - minuto) / HORA_MS) * HORA_MS + minuto;
}

/** Cuándo empieza la próxima lectura de siempre, o Infinity. Un turno que ya pasó y no trajo nada no se vuelve a prometer. */
export function proximoTurno(leido, corridas, ahora) {
  return Math.min(...[turnoPropio(leido, corridas), turnoN8n(leido, corridas, ahora)].map((t) => (t > ahora - GRACIA_MS ? t : Infinity)));
}

const pausa = (ms) => new Promise((ok) => { setTimeout(ok, ms); });

/** Pide la corrida y dice si salió. Un 4xx es un no. Con la respuesta perdida o un 5xx pudo salir: se busca una que antes no estaba. */
async function salio(fetch, flujo, con, corridas, espera) {
  try {
    await pide(fetch, `${flujo}/dispatches`, { ...con, method: 'POST', body: JSON.stringify({ ref: 'main' }) });
    return true;
  } catch (e) {
    if (e.status < 500) throw e;
    console.error(JSON.stringify({ incierta: String(e.message) }));
  }
  await espera(PAUSA_COMPROBAR_MS);
  const estaban = new Set(corridas.map((c) => c.id));
  try {
    const { workflow_runs: ahora } = await (await pide(fetch, `${flujo}/runs?branch=main&per_page=20`, { ...con, limite: LIMITE_COMPROBAR_MS })).json();
    return ahora.some((c) => c.event === 'workflow_dispatch' && !estaban.has(c.id));
  } catch {
    return false;
  }
}

/**
 * Lo que se hace con un pedido: {estado, hacia}, con la hora en que deberían llegar los datos.
 *   en-curso    ya hay una lectura en camino      programada  la de siempre está por empezar: no se pide nada
 *   pedida      se pidió una corrida              apagado     ACTIVO distinto de «si»
 *   incierta    se pidió, y no se sabe si GitHub la aceptó
 * ``leido``: hora del último documento, 0 si nunca llegó uno.
 */
export async function actualiza(env, leido, fetch = globalThis.fetch, ahora = Date.now(), espera = pausa) {
  if (env.ACTIVO !== 'si') return { estado: 'apagado', hacia: null };
  const con = { headers: github(env), limite: LIMITE_PERSONA_MS }, flujo = `${FLUJOS}/tablero.yml`;
  const { workflow_runs: corridas } = await (await pide(fetch, `${flujo}/runs?branch=main&per_page=20`, con)).json();
  const ya = corridas.find((c) => viva(c, leido, ahora));
  if (ya) return { estado: 'en-curso', hacia: llega(ya, ahora) };
  const turno = proximoTurno(leido, corridas, ahora);
  if (turno - ahora <= PRONTO_MS) return { estado: 'programada', hacia: turno + TARDA_MS };
  return await salio(fetch, flujo, con, corridas, espera) ? { estado: 'pedida', hacia: ahora + TARDA_MS } : { estado: 'incierta', hacia: null };
}

/** Lo único que se le puede pedir desde el sitio. Un error dice que falló, sin el porqué: eso queda en el registro de Cloudflare. */
async function atiende(request, env) {
  if (request.method !== 'POST' || new URL(request.url).pathname !== '/actualiza') return new Response(null, { status: 404 });
  const { leido } = await request.json().catch(() => ({}));
  if (!Number.isFinite(leido)) return new Response(null, { status: 400 });
  try {
    return Response.json(await actualiza(env, leido));
  } catch (e) {
    console.error(JSON.stringify({ pedido: String(e?.message) }));
    return Response.json({ estado: 'fallo', hacia: null }, { status: 502 });
  }
}

export default {
  fetch: atiende,
  async scheduled(_evento, env) {
    console.log(JSON.stringify(await revisa(env)));
  },
};
