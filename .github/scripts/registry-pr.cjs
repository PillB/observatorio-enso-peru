// Lo medido que GitHub no dejó escribir en la rama principal (.github/workflows/probe-sources.yml).
//
// Con PR_BRANCH (la rama donde quedó) abre o actualiza el issue enso-fp:registry-pr, con el enlace que abre el PR y, si
// la medición restringe algo por robots.txt, la lista: n8n y la corrida diaria lo siguen pidiendo hasta que se fusione.
// Con GATE=failure la rama lleva solo esas restricciones, porque el registro entero no pasa las pruebas. El PR lleva
// «Closes #n», así que fusionarlo cierra el issue. Sin PR_BRANCH, la corrida escribió en la principal (o no había nada
// nuevo): cierra el que hubiera quedado abierto.
//
// Las pruebas (python/tests/js/registry-pr.test.mjs) le pasan un `github` de mentira.
'use strict';

const fs = require('fs');

const LABEL = 'incidente-datos';
const MARCA = '<!-- enso-fp:registry-pr -->';
const TITULO = '[datos] El registro medido espera un pull request';

/** Lo que cambia de una corrida a otra: dónde está, qué lleva la rama y qué restringe. */
function medicion(context, env) {
  const informe = `${env.RUNNER_TEMP}/registry-restricted.md`;
  const lista = fs.existsSync(informe) ? fs.readFileSync(informe, 'utf8').trim() : '';
  return {
    rama: env.PR_BRANCH,
    corrida: `${context.serverUrl}/${context.repo.owner}/${context.repo.repo}/actions/runs/${context.runId}`,
    lleva: env.GATE === 'failure'
      ? 'Con el registro nuevo fallan las pruebas, así que la rama lleva solo lo que la medición restringe por robots.txt'
      : 'La rama lleva el registro nuevo entero, que pasa las pruebas',
    urgente: lista ? `\n\n**No conviene dejarlo para después.** n8n y la corrida diaria del sitio piden sin volver a leer robots.txt lo que el registro de la principal da por permitido.\n\n${lista}` : '',
  };
}

/** El enlace de GitHub que abre el PR ya escrito. Lleva «Closes #n»: por eso no existe antes que el issue. */
function abrir(context, rama, issue) {
  const q = new URLSearchParams({ quick_pull: '1', title: 'Registro de fuentes: medición semanal', body: `Closes #${issue}` });
  const principal = context.ref.replace('refs/heads/', '');
  return `[Abrir el pull request](${context.serverUrl}/${context.repo.owner}/${context.repo.repo}/compare/${principal}...${rama}?${q}) y fusionarlo cuando pasen sus pruebas; este issue se cierra con él.`;
}

function cuerpo(m, pasos) {
  return `La sonda semanal ${m.corrida} midió las fuentes, pero GitHub no aceptó escribir el resultado en la rama principal, que es lo normal si está protegida. Quedó en \`${m.rama}\`. ${m.lleva}.\n\n${pasos} Mientras tanto, el sitio, el recolector del Perú y n8n siguen con el registro anterior. Si la semana que viene sigue abierto, lo nuevo puede reemplazar a esto en la misma rama; un comentario lo dirá.${m.urgente}\n\n${MARCA}`;
}

async function abierto(github, context) {
  const { data } = await github.rest.issues.listForRepo({ ...context.repo, state: 'open', labels: LABEL, per_page: 100 });
  return data.find((i) => (i.body || '').includes(MARCA));
}

async function pedir({ github, context, core, env }, previo) {
  const m = medicion(context, env);
  // El correo de un issue nuevo sale con este primer cuerpo, todavía sin enlace: manda a leer el issue.
  const { number } = previo || (await github.rest.issues.create({ ...context.repo, title: TITULO, body: cuerpo(m, 'El enlace que abre el pull request está en este issue, en GitHub.'), labels: [LABEL] })).data;
  const cual = { ...context.repo, issue_number: number };
  const pasos = abrir(context, m.rama, number);
  await github.rest.issues.update({ ...cual, body: cuerpo(m, pasos) });
  // Editar el cuerpo no avisa a nadie: lo nuevo de otra semana va también en un comentario.
  if (previo) await github.rest.issues.createComment({ ...cual, body: `Hay una medición más nueva: ${m.corrida}. ${m.lleva}. ${pasos} Si el PR ya está abierto, ya la trae, y sus pruebas esperan un clic en «Approve workflows to run» (si no aparece, cerrarlo y volver a abrirlo).${m.urgente}` });
  core.warning(`El registro medido espera un PR: issue #${number}`);
}

async function run({ github, context, core, env = process.env }) {
  const previo = await abierto(github, context);
  if (env.PR_BRANCH) return pedir({ github, context, core, env }, previo);
  if (!previo) return undefined;
  const cual = { ...context.repo, issue_number: previo.number };
  await github.rest.issues.createComment({ ...cual, body: 'El registro de la rama principal ya está al día. Se cierra automáticamente.' });
  return github.rest.issues.update({ ...cual, state: 'closed', state_reason: 'completed' });
}

module.exports = { run };
