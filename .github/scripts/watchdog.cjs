// Vigilante independiente (.github/workflows/watchdog.yml, con actions/github-script cada 6 horas).
//
// * Sitio: si la publicación en vivo tiene más de MAX_AGE_HOURS horas, reactiva y relanza el flujo diario una
//   vez y abre (o comenta) el issue enso-fp:site-stale; lo cierra cuando el sitio vuelve a estar al día.
// * Recolectores: lee heartbeat.json de las ramas data-peru y data-n8n. Si el último latido tiene más de
//   HEARTBEAT_MAX_HOURS (las RELAY_STALE_HOURS del pipeline), abre el issue enso-fp:collector-silent-<rama>, con el
//   recolector y su último resultado (nunca el nombre del equipo: el issue es público), y lo recuerda una vez al
//   día; lo cierra cuando vuelve a latir. Una rama que no existe o no tiene latido (404) no se revisa: ese
//   recolector puede no estar instalado todavía.
//   Así un recolector callado se ve aunque el flujo diario esté fallando y no llegue a sincronizar sus incidencias.
// * Registro: si la sonda semanal (probe-sources.yml) no terminó bien en la rama principal en PROBE_MAX_DAYS días
//   (GitHub puede retrasar horas o saltarse una corrida programada; la del 26 de octubre de 2026 empezó 7 h tarde),
//   la relanza, como mucho una vez al día. Sin ella, las URL nuevas del registro quedan sin medir (robots «unknown»)
//   y los canales no siguen a los servidores que dejan de responder.
// * Otros flujos programados (SCHEDULED): si la última corrida falló o no hay ninguna en su plazo, abre el issue
//   enso-fp:scheduled-<flujo>, y lo cierra cuando vuelve a salir bien. GitHub solo avisa de una corrida programada que falla
//   a quien escribió su horario. Lo que la auditoría de deriva encuentra abre su propio issue: si está, no se abre otro.
//
// Las pruebas (python/tests/js/watchdog.test.mjs) le pasan un `github` de mentira.
'use strict';

const LABEL = 'incidente-datos';
const WORKFLOW = 'observatory.yml';
const HEARTBEAT_MAX_HOURS = 36;
const REMIND_HOURS = 24;
const PROBE = 'probe-sources.yml';
const PROBE_MAX_DAYS = 8;
// ``days``: el plazo (GitHub puede retrasar horas o saltarse una corrida); ``own``: el issue que el propio flujo abre al hallar algo
// y ``ownJob``, el único trabajo cuya falla cuenta ese issue (y el que tiene que haber corrido para dar el flujo por bueno).
const SCHEDULED = {
  'n8n.yml': { name: 'La prueba semanal de los flujos de n8n', days: 8, doc: 'docs/n8n.md' },
  'drift-audit.yml': { name: 'La auditoría semanal de deriva', days: 8, doc: 'docs/auditoria-deriva-fuentes.md', own: 'enso-fp:drift-audit' },
  'memoria-cosecha.yml': { name: 'La cosecha de Memoria de desastres', days: 2, doc: 'docs/memoria-desastres.md' },
  'tablero-lento.yml': { name: 'La lectura diaria de las fuentes lentas del tablero', days: 3, doc: 'docs/tablero/externo.md' },
  'despues-de-publicar.yml': { name: 'La revisión de después de publicar', days: 2, doc: 'docs/operaciones.md', own: 'enso-fp:pruebas-tras-publicar', ownJob: 'pruebas' },
  'glp-senal.yml': { name: 'La lectura diaria de la señal de GLP vehicular', days: 3, doc: 'docs/tablero/glp-senal.md' },
  'tablero-prospectiva.yml': { name: 'La prospectiva diaria del tablero', days: 3, doc: 'docs/tablero/prospectiva.md' },
  'vigilancia-fuentes.yml': { name: 'La vigilancia de fuentes nuevas', days: 1, doc: 'docs/vigilancia-fuentes.md' },
};
const BUSY = ['queued', 'in_progress', 'waiting', 'pending', 'requested'];
const COLLECTORS = {
  'data-peru': { title: 'El recolector del Perú', name: 'el recolector del Perú', doc: 'docs/servidor-peru.md' },
  'data-n8n': { title: 'El flujo de n8n', name: 'el flujo de n8n', doc: 'docs/n8n.md' },
};

const hours = (now, iso) => (now - Date.parse(iso)) / 36e5;

async function openIssues(github, context) {
  const { data } = await github.rest.issues.listForRepo({ ...context.repo, state: 'open', labels: LABEL, per_page: 100 });
  return data;
}

async function closeIssue(github, context, issue, body) {
  await github.rest.issues.createComment({ ...context.repo, issue_number: issue.number, body });
  await github.rest.issues.update({ ...context.repo, issue_number: issue.number, state: 'closed', state_reason: 'completed' });
}

async function checkSite({ github, context, core, fetch, env, now }) {
  if (!env.SITE_URL) {
    core.setFailed('Con DEPLOY_TARGET=cloudflare hay que guardar la dirección del sitio en la variable SITE_URL (ver docs/despliegue-cloudflare.md).');
    return;
  }
  // Reactivar por API reinicia el plazo de 60 días sin actividad; el vigilante
  // también se reactiva a sí mismo y el flujo diario lo reactiva a él (keepalive).
  for (const id of [WORKFLOW, 'watchdog.yml', 'probe-sources.yml']) {
    try { await github.rest.actions.enableWorkflow({ ...context.repo, workflow_id: id }); } catch (e) { core.warning(`${id}: ${e.message}`); }
  }
  let gen = null, pub = null, worst = null, err = null;
  try {
    const r = await fetch(`${env.SITE_URL.replace(/\/?$/, '/')}data/dashboard.json?t=${now}`, { headers: { 'Cache-Control': 'no-cache' } });
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    const d = await r.json();
    gen = d.generatedAt; pub = d.publicationId; worst = d.health?.worst;
  } catch (e) { err = e.message; }
  const age = gen ? hours(now, gen) : Infinity;
  core.info(`publication ${pub} generated ${gen} (${age.toFixed(1)} h), worst=${worst}, error=${err}`);
  const stale = !(age <= Number(env.MAX_AGE_HOURS || 30));
  const prev = (await openIssues(github, context)).find((i) => (i.body || '').includes('enso-fp:site-stale'));
  if (!stale) {
    if (prev) await closeIssue(github, context, prev, `El sitio vuelve a estar al día (publicación \`${pub}\`). Se cierra automáticamente.`);
    return;
  }
  // Solo las corridas de la rama que publica: una de prueba en otra rama no despliega.
  const branch = context.payload.repository?.default_branch || 'main';
  const { data } = await github.rest.actions.listWorkflowRuns({ ...context.repo, workflow_id: WORKFLOW, branch, per_page: 5 });
  const runs = data.workflow_runs.filter((r) => r.head_branch === branch);
  const busy = runs.some((r) => BUSY.includes(r.status));
  const recent = runs.find((r) => r.event === 'workflow_dispatch' && now - Date.parse(r.created_at) < 6 * 36e5);
  let action = 'ya hay una corrida en curso';
  if (!busy && !recent) {
    await github.rest.actions.createWorkflowDispatch({ ...context.repo, workflow_id: WORKFLOW, ref: branch });
    action = 'se relanzó la actualización';
  } else if (recent && !busy) action = 'ya se relanzó en las últimas 6 horas; se requiere revisión';
  const body = `El sitio en vivo no está al día: ${err ? `no se pudo leer (${err})` : `la publicación \`${pub}\` tiene ${age.toFixed(0)} horas`}. Acción: ${action}.\n\n<!-- enso-fp:site-stale -->`;
  if (prev) await github.rest.issues.createComment({ ...context.repo, issue_number: prev.number, body });
  else await github.rest.issues.create({ ...context.repo, title: '[datos] El sitio publicado está desactualizado', body, labels: [LABEL] });
}

// Latido de la rama, `null` si no existe (404) y `{}` si no se puede leer.
async function heartbeat(github, context, ref) {
  let data;
  try {
    ({ data } = await github.rest.repos.getContent({ ...context.repo, ref, path: 'heartbeat.json' }));
  } catch (e) {
    if (e.status === 404) return null;
    throw e;
  }
  try {
    const hb = JSON.parse(Buffer.from(data.content || '', data.encoding || 'base64').toString('utf8'));
    return hb && typeof hb === 'object' ? hb : {};
  } catch { return {}; }
}

function silentBody(ref, hb, age) {
  const c = COLLECTORS[ref];
  const who = hb.collector || {};
  const kit = who.kit || who.runner || who.workflow || who.kind || 'sin dato';
  const last = hb.at
    ? `El último latido de ${c.name} (rama \`${ref}\`) es del ${hb.at}: hace ${age.toFixed(0)} horas (el límite es ${HEARTBEAT_MAX_HOURS}).`
    : `El latido de ${c.name} (rama \`${ref}\`) no tiene fecha legible.`;
  return `${last}\n\n- Recolector: \`${kit}\`\n`
    + `- Último resultado: \`${hb.result || 'sin dato'}\`${hb.reachable ? ` (${hb.reachable} fuentes)` : ''}\n\n`
    + `Sin latidos, el sitio no recibe copias nuevas de ese canal. Revisar el equipo o el flujo (${c.doc}).\n\n`
    + `<!-- enso-fp:collector-silent-${ref} -->`;
}

async function checkCollectors({ github, context, core, now }) {
  let open = null;
  for (const ref of Object.keys(COLLECTORS)) {
    let hb;
    try { hb = await heartbeat(github, context, ref); } catch (e) {
      core.warning(`${ref}: no se pudo leer heartbeat.json (${e.status || ''} ${e.message})`);
      continue;
    }
    if (hb === null) { core.info(`${ref}: sin rama o sin latido; no se revisa`); continue; }
    const age = hb.at ? hours(now, hb.at) : NaN;
    core.info(`${ref}: latido ${hb.at} (${age.toFixed(1)} h), resultado ${hb.result}`);
    open = open || await openIssues(github, context);
    const fp = `<!-- enso-fp:collector-silent-${ref} -->`;
    const prev = open.find((i) => (i.body || '').includes(fp));
    if (age <= HEARTBEAT_MAX_HOURS) {
      if (prev) await closeIssue(github, context, prev, `${COLLECTORS[ref].title} volvió a latir (${hb.at}, resultado \`${hb.result}\`). Se cierra automáticamente.`);
      continue;
    }
    const body = silentBody(ref, hb, age);
    if (!prev) {
      await github.rest.issues.create({ ...context.repo, title: `[datos] ${COLLECTORS[ref].title} no da señales (${ref})`, body, labels: [LABEL] });
    } else if (!(hours(now, prev.updated_at) < REMIND_HOURS)) {
      await github.rest.issues.createComment({ ...context.repo, issue_number: prev.number, body }); // un recordatorio al día
    }
  }
}

// La sonda semanal en la rama principal: si no terminó bien en PROBE_MAX_DAYS días, se relanza (una vez al día).
async function checkProbe({ github, context, core, now }) {
  const branch = context.payload.repository?.default_branch || 'main';
  const { data } = await github.rest.actions.listWorkflowRuns({ ...context.repo, workflow_id: PROBE, branch, per_page: 20 });
  const runs = data.workflow_runs.filter((r) => r.head_branch === branch);
  const ok = runs.find((r) => r.conclusion === 'success');
  core.info(`${PROBE}: última sonda buena en ${branch}: ${ok ? ok.created_at : 'ninguna'}`);
  if (ok && hours(now, ok.created_at) <= PROBE_MAX_DAYS * 24) return;
  if (runs.some((r) => BUSY.includes(r.status))) return;
  const recent = runs.find((r) => r.event === 'workflow_dispatch' && hours(now, r.created_at) < 24);
  if (recent) {
    core.warning(`${PROBE}: sin sonda buena en ${PROBE_MAX_DAYS} días; la relanzada el ${recent.created_at} terminó «${recent.conclusion}»: revisar ${recent.html_url || 'su corrida'}`);
    return;
  }
  await github.rest.actions.createWorkflowDispatch({ ...context.repo, workflow_id: PROBE, ref: branch });
  core.warning(`${PROBE}: sin sonda buena en ${branch} en ${PROBE_MAX_DAYS} días; se relanzó`);
}

// Qué le pasa a un flujo programado: '' si está bien, o la frase para el issue. ``told``: su propio issue ya cuenta esa falla.
function scheduledTrouble(check, last, told, now) {
  if (!last) return 'no tiene ninguna corrida terminada';
  if (hours(now, last.created_at) > check.days * 24) return `no corre desde el ${last.created_at}`;
  if (last.conclusion === 'success' || told) return '';
  return `falló el ${last.created_at} (${last.html_url || 'ver la pestaña Actions'})`;
}

// ¿El propio flujo abrió o comentó su issue desde que empezó esa corrida?
function toldBy(open, check, last) {
  return Boolean(check.own && last)
    && open.some((i) => (i.body || '').includes(`<!-- ${check.own} -->`) && Date.parse(i.updated_at) >= Date.parse(last.created_at));
}

// Uno que se canceló antes de su primer paso esperaba en la cola y otra corrida lo reemplazó. Uno que se canceló después pasó su
// límite de tiempo: es una falla.
const ran = (job) => job.conclusion !== 'skipped' && !(job.conclusion === 'cancelled' && !job.steps?.length);

/** Cada trabajo del flujo, en la última corrida en la que de veras corrió: ``Map(nombre → { run, conclusion })``. Una publicación
 * que otra reemplazó termina «bien» sin haber probado nada, y no debe tapar la suite que falló antes. */
async function lastByJob(github, context, runs) {
  const seen = new Map();
  for (const run of runs) {
    const { data } = await github.rest.actions.listJobsForWorkflowRun({ ...context.repo, run_id: run.id, filter: 'latest', per_page: 100 });
    // Un flujo mal escrito falla sin llegar a tener trabajos: cuenta si es lo último que pasó.
    if (!data.jobs.length && !seen.size) return seen.set('el flujo', { run, conclusion: run.conclusion });
    for (const j of data.jobs) if (ran(j) && !seen.has(j.name)) seen.set(j.name, { run, conclusion: j.conclusion });
    if (data.jobs.length && data.jobs.every((j) => seen.has(j.name))) break;
  }
  return seen;
}

// La corrida que dice cómo está un flujo con ``ownJob``: la última en que ese trabajo corrió o, si otro falló y no se ha
// repuesto, la de esa falla. ``told``: la falla es solo la de ``ownJob`` y su issue ya la cuenta.
async function lastOfJobs(github, context, open, check, runs) {
  const seen = await lastByJob(github, context, runs), own = seen.get(check.ownJob);
  const other = [...seen].find(([name, x]) => name !== check.ownJob && x.conclusion !== 'success');
  if (other) return { last: { ...other[1].run, conclusion: other[1].conclusion }, told: false };
  const last = own && { ...own.run, conclusion: own.conclusion };
  return { last, told: toldBy(open, check, last) };
}

// La de los demás flujos: la última que terminó. Una corrida a mano que sale bien también cuenta; una cancelada no dice nada.
function lastOf(open, check, done) {
  const last = done.find((r) => !['cancelled', 'skipped'].includes(r.conclusion));
  return { last, told: toldBy(open, check, last) };
}

async function doneRuns(github, context, file) {
  const branch = context.payload.repository?.default_branch || 'main';
  const { data } = await github.rest.actions.listWorkflowRuns({ ...context.repo, workflow_id: file, branch, per_page: 20 });
  return data.workflow_runs.filter((r) => r.head_branch === branch && r.event !== 'pull_request' && r.status === 'completed');
}

async function checkScheduled({ github, context, core, now }) {
  const open = await openIssues(github, context);
  for (const [file, check] of Object.entries(SCHEDULED)) {
    const done = await doneRuns(github, context, file);
    const { last, told } = check.ownJob ? await lastOfJobs(github, context, open, check, done) : lastOf(open, check, done);
    const trouble = scheduledTrouble(check, last, told, now);
    core.info(`${file}: ${trouble || 'bien'}`);
    const fp = `<!-- enso-fp:scheduled-${file} -->`;
    const prev = open.find((i) => (i.body || '').includes(fp));
    if (!trouble && prev) await closeIssue(github, context, prev, `${check.name} volvió a ${last.conclusion === 'success' ? 'salir bien' : 'correr'} (${last.created_at}). Se cierra automáticamente.`);
    if (trouble && !prev) {
      await github.rest.issues.create({ ...context.repo, title: `[datos] ${check.name} necesita revisión`, labels: [LABEL],
        body: `${check.name} (\`${file}\`) ${trouble}. El sitio sigue publicando. Ver ${check.doc}.\n\n${fp}` });
    }
  }
}

// Revisa el sitio, los recolectores, la sonda y los demás flujos programados; un error en uno no impide revisar los demás.
async function run({ github, context, core, fetch = globalThis.fetch, env = process.env, now = Date.now() }) {
  let error = null;
  for (const check of [checkSite, checkCollectors, checkProbe, checkScheduled]) {
    try { await check({ github, context, core, fetch, env, now }); } catch (e) { error = error || e; }
  }
  if (error) throw error;
}

module.exports = { run, checkSite, checkCollectors, checkProbe, checkScheduled, HEARTBEAT_MAX_HOURS, PROBE_MAX_DAYS, SCHEDULED };
