// El registro medido que GitHub no dejó escribir en la rama principal (.github/workflows/probe-sources.yml).
//
// Con PR_BRANCH (la rama donde quedó) abre o actualiza el issue enso-fp:registry-pr, con el enlace que abre el PR y, si
// la medición restringe algo por robots.txt, la lista: n8n lo sigue pidiendo hasta que se fusione. El PR lleva
// «Closes #n», así que fusionarlo cierra el issue. Sin PR_BRANCH, la corrida sí escribió en la principal (o no había
// nada nuevo): cierra el que hubiera quedado abierto.
//
// Las pruebas (python/tests/js/registry-pr.test.mjs) le pasan un `github` de mentira.
'use strict';

const fs = require('fs');

const LABEL = 'incidente-datos';
const MARCA = '<!-- enso-fp:registry-pr -->';
const TITULO = '[datos] El registro medido espera un pull request';

/** La dirección de GitHub que abre el PR ya escrito; con el número del issue, el PR lo cierra. */
function enlace(context, rama, issue) {
  const principal = context.ref.replace('refs/heads/', '');
  const q = new URLSearchParams({ quick_pull: '1', title: 'Actualizar el registro de fuentes con la medición semanal', ...(issue && { body: `Closes #${issue}` }) });
  return `${context.serverUrl}/${context.repo.owner}/${context.repo.repo}/compare/${principal}...${rama}?${q}`;
}

function cuerpo({ corrida, pr, rama, lista }) {
  const urgente = lista ? `\n\n**No conviene dejarlo para después.** n8n pide sin leer robots.txt lo que el registro de la principal da por permitido.\n\n${lista}` : '';
  return `La sonda semanal ${corrida} midió las fuentes y el registro nuevo pasa las pruebas, pero GitHub no aceptó escribirlo en la rama principal, que es lo normal si está protegida. Quedó en \`${rama}\`.\n\n[Abrir el pull request](${pr}) y fusionarlo cuando pasen sus pruebas; este issue se cierra con él. Mientras tanto, el recolector del Perú y n8n siguen con el registro anterior. Si la semana que viene sigue abierto, la medición nueva reemplaza a esta en la misma rama.${urgente}\n\n${MARCA}`;
}

function restricciones(env) {
  const f = `${env.RUNNER_TEMP}/registry-restricted.md`;
  return fs.existsSync(f) ? fs.readFileSync(f, 'utf8').trim() : '';
}

async function abierto(github, context) {
  const { data } = await github.rest.issues.listForRepo({ ...context.repo, state: 'open', labels: LABEL, per_page: 100 });
  return data.find((i) => (i.body || '').includes(MARCA));
}

async function pedir({ github, context, core, env }, previo) {
  const rama = env.PR_BRANCH;
  const corrida = `${context.serverUrl}/${context.repo.owner}/${context.repo.repo}/actions/runs/${context.runId}`;
  const texto = (issue) => cuerpo({ corrida, pr: enlace(context, rama, issue), rama, lista: restricciones(env) });
  // GitHub manda el correo con el cuerpo de la creación: sale entero, y después se le suma el número al enlace.
  const { number } = previo || (await github.rest.issues.create({ ...context.repo, title: TITULO, body: texto(), labels: [LABEL] })).data;
  const cual = { ...context.repo, issue_number: number };
  await github.rest.issues.update({ ...cual, body: texto(number) });
  if (previo) await github.rest.issues.createComment({ ...cual, body: `Hay una medición más nueva en \`${rama}\`: ${corrida}. Si el PR ya está abierto, la trae, pero sus pruebas no arrancan solas con un cambio hecho por Actions: hay que cerrarlo y volver a abrirlo.` });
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
