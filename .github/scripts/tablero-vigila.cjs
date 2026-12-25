// Vigilancia del tablero estratégico: ¿hace cuánto que no recibe un documento externo nuevo?
//
// Pregunta a GET /api/tablero/salud, que cuenta las horas desde el último documento guardado, no desde el inicio de una
// corrida. Con más de MAX_HORAS abre el issue enso-fp:tablero-callado; lo cierra cuando vuelve a llegar uno. Lo corren
// tablero.yml al final de cada envío (ve un envío que falla) y watchdog.yml cada 6 horas (ve que tablero.yml no corre).
// Un tablero sin configurar no se vigila.
//
// Las pruebas (python/tests/js/tablero-vigila.test.mjs) le pasan un `github` y un `fetch` de mentira.
'use strict';

const LABEL = 'incidente-datos';
const MARCA = '<!-- enso-fp:tablero-callado -->';
const MAX_HORAS = 3;

/** Un sitio que acepta la conexión y no responde cuenta como error, no como espera sin fin. */
const LIMITE_MS = 20_000;

/** {configurado, horas} o {error}. */
async function salud(fetch, sitio, limite = LIMITE_MS) {
  try {
    const r = await fetch(`${sitio.replace(/\/?$/, '/')}api/tablero/salud`, {
      headers: { 'Cache-Control': 'no-cache' }, signal: AbortSignal.timeout(limite),
    });
    if (!r.ok) return { error: `HTTP ${r.status}` };
    const d = await r.json();
    if (typeof d?.configurado !== 'boolean') return { error: 'la respuesta no es la del tablero' };
    return { configurado: d.configurado, horas: d.horasDesdeExterno };
  } catch (e) { return { error: e.message }; }
}

/** Por qué hay que avisar, o '' si todo está bien. */
function motivo(s) {
  if (s.error) return `No se pudo leer el estado del tablero (${s.error}).`;
  if (!s.configurado) return '';
  if (typeof s.horas !== 'number') return 'El tablero está configurado y todavía no recibió ningún documento externo.';
  return s.horas > MAX_HORAS ? `El tablero no recibe un documento externo nuevo hace ${s.horas.toFixed(1)} horas (el límite es ${MAX_HORAS}).` : '';
}

async function abierto(github, context) {
  const { data } = await github.rest.issues.listForRepo({ ...context.repo, state: 'open', labels: LABEL, per_page: 100 });
  return data.find((i) => (i.body || '').includes(MARCA));
}

async function cerrar(github, context, issue) {
  const cual = { ...context.repo, issue_number: issue.number };
  await github.rest.issues.createComment({ ...cual, body: 'El tablero volvió a recibir documentos. Se cierra automáticamente.' });
  await github.rest.issues.update({ ...cual, state: 'closed', state_reason: 'completed' });
}

async function run({ github, context, core, fetch = globalThis.fetch, env = process.env }) {
  if (!env.SITE_URL) return;
  const s = await salud(fetch, env.SITE_URL);
  const porque = motivo(s);
  core.info(`tablero: ${JSON.stringify(s)}`);
  const previo = await abierto(github, context);
  if (porque && !previo) {
    const body = `${porque}\n\nRevisar las corridas de \`tablero.yml\` (docs/tablero/externo.md). Mientras tanto la pantalla muestra la hora de cada dato.\n\n${MARCA}`;
    await github.rest.issues.create({ ...context.repo, title: '[datos] El tablero no recibe datos externos', body, labels: [LABEL] });
  }
  if (!porque && previo) await cerrar(github, context, previo);
}

module.exports = { run, salud, MAX_HORAS };
