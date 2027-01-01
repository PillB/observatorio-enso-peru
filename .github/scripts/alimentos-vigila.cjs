// Vigilancia de los datos de «Alimentos» (docs/tablero/alimentos-periodos.md). La corre watchdog.yml cada 6 horas.
//
// Una fuente que falla no pone la corrida en rojo: las otras siguieron y la página lo dice. Aquí se avisa al equipo cuando deja de ser
// pasajero: si nadie revisó las fuentes en MAX_HORAS, o si una falla desde hace más de FALLA_HORAS. Un solo issue, enso-fp:alimentos, que
// dice por cada fuente la causa, desde cuándo y quién actúa; se cierra solo cuando todo volvió. Mira lo que da el sitio, que es lo que ve
// una persona: ahí se junta lo que revisó Google Cloud y lo que revisó GitHub (functions/_lib/alimentos-datos.js).
//
// Las pruebas (python/tests/js/alimentos-vigila.test.mjs) le pasan un `github` de mentira.
'use strict';

const LABEL = 'incidente-datos';
const MARCA = '<!-- enso-fp:alimentos -->';
const ARCHIVO = 'data/alimentos/estado.json';
const LIMITE_MS = 20_000;
const MAX_HORAS = 6;
const FALLA_HORAS = 24;

/** Lo que da el sitio, o por qué no lo da. Un sitio caído también se dice: la página tampoco sabría cuándo se revisó. */
async function delSitio(fetch, sitio) {
  try {
    const r = await fetch(new URL(ARCHIVO, sitio.replace(/\/?$/, '/')), { headers: { 'Cache-Control': 'no-cache' }, signal: AbortSignal.timeout(LIMITE_MS) });
    return r.ok ? { doc: await r.json() } : { no: `HTTP ${r.status}` };
  } catch (e) { return { no: e.message }; }
}

/** El detalle puede traer texto de la fuente: va como código, sin nada que GitHub interprete ni la marca de otro issue. */
const cita = (t) => `\`${String(t).replace(/[`\r\n]/g, ' ').replace(/##\[/g, '# #[').replace(/enso-fp:/gi, 'enso-fp ').slice(0, 300)}\``;
const deFuente = (f) => `- **${f.nombre}.** ${f.falla.que}, desde el ${f.falla.desde}. Sigue lo del ${f.hasta || 's/d'}. Detalle: ${cita(`${f.falla.causa}: ${f.falla.detalle}`)}. ${f.falla.quien}.`;

function porque({ doc, no }, ahora) {
  if (no) return `El sitio no da \`${ARCHIVO}\` (${cita(no)}): la página no puede decir cuándo se revisaron las fuentes.`;
  const horas = (ahora - Date.parse(doc?.revisado)) / 36e5;
  if (!Array.isArray(doc?.fuentes) || Number.isNaN(horas)) return `\`${ARCHIVO}\` llegó con otra forma.`;
  if (horas > MAX_HORAS) return `Nadie revisa las fuentes desde el ${doc.revisado} (el límite es ${MAX_HORAS} horas). Fallan los dos lectores: el de Google Cloud (docs/tablero/nube.md) y el trabajo «alimentos» de tablero.yml.`;
  const viejas = doc.fuentes.filter((f) => f.falla && ahora - Date.parse(f.falla.desde) > FALLA_HORAS * 36e5);
  return viejas.map(deFuente).join('\n');
}

async function abierto(github, context) {
  const { data } = await github.rest.issues.listForRepo({ ...context.repo, state: 'open', labels: LABEL, per_page: 100 });
  return data.find((i) => (i.body || '').includes(MARCA));
}

async function avisa(github, context, previo, texto) {
  const body = `${texto}\n\nQué hacer: docs/tablero/alimentos-periodos.md, «Si algo falla».\n\n${MARCA}`;
  if (!previo) await github.rest.issues.create({ ...context.repo, title: '[datos] Una fuente de «Alimentos» no se renueva', body, labels: [LABEL] });
  else if (previo.body !== body) await github.rest.issues.update({ ...context.repo, issue_number: previo.number, body });
}

async function cierra(github, context, previo) {
  const cual = { ...context.repo, issue_number: previo.number };
  await github.rest.issues.createComment({ ...cual, body: 'Las fuentes de «Alimentos» volvieron a renovarse. Se cierra automáticamente.' });
  await github.rest.issues.update({ ...cual, state: 'closed', state_reason: 'completed' });
}

async function run({ github, context, core, fetch = globalThis.fetch, env = process.env, ahora = Date.now() }) {
  if (!env.SITE_URL) return;
  const texto = porque(await delSitio(fetch, env.SITE_URL), ahora), previo = await abierto(github, context);
  core.info(`alimentos: ${texto || 'sin novedad'}`);
  if (texto) await avisa(github, context, previo, texto);
  else if (previo) await cierra(github, context, previo);
}

module.exports = { run };
