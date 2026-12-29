// Lo que pasó en una corrida de observatory.yml y la incidencia «La actualización diaria falló». Lo corre
// despues-de-publicar.yml, aparte de la corrida: dentro de ella, mientras este trabajo esperaba una máquina de GitHub, la
// publicación siguiente esperaba con él (más de 20 minutos el 25-12-2026, con un aviso rojo en la cola).
//
// Las pruebas (python/tests/js/corrida.test.mjs) le pasan un `github` de mentira.
'use strict';

const LABEL = 'incidente-datos';
const FP = '<!-- enso-fp:run-failed -->';
const JOBS = ['build', 'deploy', 'archive'];
// «cancelled» también: un job que pasa su límite de tiempo termina así, y el sitio queda igual de atrasado.
const MAL = ['failure', 'cancelled', 'timed_out'];

/** Cómo terminó cada job. `null` si la corrida no llegó a empezar: otra más nueva la reemplazó en la cola, y no hay nada
 * que avisar ni que dar por arreglado. Un build que falla antes de su primer paso (sin máquina, un flujo mal escrito) sí
 * cuenta: el sitio queda igual de atrasado. */
function resultados(jobs) {
  const build = jobs.find((j) => j.name === 'build');
  if (!build || (build.conclusion === 'cancelled' && !build.steps?.length)) return null;
  return Object.fromEntries(JOBS.map((n) => [n, jobs.find((j) => j.name === n)?.conclusion || 'skipped']));
}

const fallo = (r) => JOBS.some((n) => MAL.includes(r[n]));
const todoBien = (r) => JOBS.every((n) => r[n] === 'success');

const cuerpo = (r, url) => `La corrida ${url} terminó con error (build: ${r.build}, despliegue: ${r.deploy}, archivo: ${r.archive}). `
  + 'Si falló el build o el despliegue, el sitio sigue mostrando la publicación anterior; si falló el archivo, el sitio se actualizó '
  + `pero data-archive (y su copia del histórico de noticias) no.\n\n${FP}`;

async function incidencia({ github, context, r, url }) {
  const { data } = await github.rest.issues.listForRepo({ ...context.repo, state: 'open', labels: LABEL, per_page: 100 });
  const abiertos = data.filter((i) => (i.body || '').includes(FP));
  if (fallo(r)) {
    if (abiertos.length) await github.rest.issues.createComment({ ...context.repo, issue_number: abiertos[0].number, body: `Volvió a fallar: ${url}` });
    else await github.rest.issues.create({ ...context.repo, title: '[datos] La actualización diaria falló', body: cuerpo(r, url), labels: [LABEL] });
    return;
  }
  if (!todoBien(r)) return;
  for (const i of abiertos) {
    await github.rest.issues.createComment({ ...context.repo, issue_number: i.number, body: 'La actualización volvió a funcionar. Se cierra automáticamente.' });
    await github.rest.issues.update({ ...context.repo, issue_number: i.number, state: 'closed', state_reason: 'completed' });
  }
}

/** Lee los jobs de la corrida que terminó y deja sus resultados como salidas del paso (`empezo`: «si» o «no»). */
async function leer({ github, context, core }) {
  const run = context.payload.workflow_run;
  const { data } = await github.rest.actions.listJobsForWorkflowRun({ ...context.repo, run_id: run.id, filter: 'latest', per_page: 100 });
  const r = resultados(data.jobs);
  core.setOutput('empezo', r ? 'si' : 'no');
  for (const [n, v] of Object.entries(r || {})) core.setOutput(n, v);
  core.info(r ? JSON.stringify(r) : `La corrida ${run.html_url} no llegó a empezar: no hay nada que revisar.`);
  return r;
}

/** `vale`: «no» si otra corrida de main más nueva ya terminó. Esta llegó tarde (esperaba una máquina de GitHub) y contaría un
 * estado viejo: dejaría abierta una falla que la otra ya arregló. Una cancelada no se cuenta: puede que nunca empezara. */
async function turno({ github, context, core }) {
  const run = context.payload.workflow_run;
  const { data } = await github.rest.actions.listWorkflowRuns({
    ...context.repo, workflow_id: run.workflow_id, branch: 'main', status: 'completed', per_page: 20 });
  const otra = data.workflow_runs.find((r) => r.run_number > run.run_number && ['success', 'failure', 'timed_out'].includes(r.conclusion));
  core.setOutput('vale', otra ? 'no' : 'si');
  if (otra) core.info(`Otra corrida más nueva ya terminó (${otra.html_url}): ella cuenta cómo está el sitio ahora.`);
}

module.exports = { leer, incidencia, resultados, turno };
