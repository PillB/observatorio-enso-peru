// Vigilancia de las cuentas de GLP de cada noche (docs/tablero/combustibles.md). La corre watchdog.yml cada 6 horas.
//
// Las sube la misma computadora que lee los precios, y si fallan los precios siguen: sin esto, nadie lo notaría. Abre el issue
// enso-fp:glp-noche si la última noche guardada terminó hace más de MAX_HORAS, si el archivo está dañado o con fecha futura, o si estaba
// y ya no está. Lo cierra cuando vuelve, o cuando alguien apaga las cuentas en config/glp-noche.json. Antes de la primera noche, calla.
//
// Las pruebas (python/tests/js/noche-vigila.test.mjs) le pasan un `github` de mentira.
'use strict';

const LABEL = 'incidente-datos';
const MARCA = '<!-- enso-fp:glp-noche -->';
const RAMA = 'data-combustibles';
const ARCHIVO = 'glp-noche.json';
const INTERRUPTOR = 'config/glp-noche.json';
/** Dos noches seguidas sin copia. Una sola se rehace con la siguiente. */
const MAX_HORAS = 72;

/** undefined si no está y null si no se entiende. Otro error se deja pasar: no es silencio. */
async function lee(github, context, path, ref) {
  try {
    const { data } = await github.rest.repos.getContent({ ...context.repo, path, ...(ref && { ref }), mediaType: { format: 'raw' } });
    return JSON.parse(Buffer.from(data).toString('utf8'));
  } catch (e) {
    if (e.status === 404) return undefined;
    if (e instanceof SyntaxError) return null;
    throw e;
  }
}

/** La noche del 5 termina a las 0:00 del 6 en Lima, que son las 5:00 UTC. */
const finDe = (noche) => Date.parse(`${noche}T05:00:00Z`) + 24 * 36e5;

async function falta(github, context) {
  try {
    const { data } = await github.rest.repos.listCommits({ ...context.repo, sha: RAMA, path: ARCHIVO, per_page: 1 });
    return data.length ? `\`${ARCHIVO}\` estaba en la rama ${RAMA} y ya no está. Hay que traerlo del último commit que lo tenía.` : undefined;
  } catch (e) {
    if (e.status === 404) return undefined;
    throw e;
  }
}

/** Por qué hay que avisar, '' si todo va bien y undefined si todavía no empezó. */
async function motivo(github, context, ahora) {
  const doc = await lee(github, context, ARCHIVO, RAMA);
  if (doc === undefined) return falta(github, context);
  const ultima = Object.keys(doc?.noches ?? {}).sort().at(-1);
  const horas = (ahora - finDe(ultima)) / 36e5;
  if (Number.isNaN(horas)) return `\`${ARCHIVO}\` de la rama ${RAMA} está dañado.`;
  if (horas < -24) return `La última noche guardada es la del ${ultima}, que todavía no llega.`;
  return horas > MAX_HORAS ? `La última noche guardada es la del ${ultima}: pasaron más de ${MAX_HORAS} horas desde que terminó. La computadora está apagada, OSINERGMIN rechazó la lectura o el archivo cambió.` : '';
}

async function abierto(github, context) {
  const { data } = await github.rest.issues.listForRepo({ ...context.repo, state: 'open', labels: LABEL, per_page: 100 });
  return data.find((i) => (i.body || '').includes(MARCA));
}

async function avisa(github, context, previo, porque) {
  const body = `${porque}\n\nQué hacer: docs/tablero/combustibles.md, «Si las cuentas de la noche fallan».\n\n${MARCA}`;
  if (!previo) await github.rest.issues.create({ ...context.repo, title: '[datos] Las cuentas de GLP de cada noche no se guardan', body, labels: [LABEL] });
  else if (previo.body !== body) await github.rest.issues.update({ ...context.repo, issue_number: previo.number, body });
}

async function cierra(github, context, previo, body) {
  const cual = { ...context.repo, issue_number: previo.number };
  await github.rest.issues.createComment({ ...cual, body: `${body} Se cierra automáticamente.` });
  await github.rest.issues.update({ ...cual, state: 'closed', state_reason: 'completed' });
}

async function run({ github, context, core, ahora = Date.now() }) {
  const apagado = (await lee(github, context, INTERRUPTOR))?.activo === false;
  const porque = apagado ? '' : await motivo(github, context, ahora);
  const dice = porque ?? 'todavía no hay ninguna noche.';
  core.info(`glp-noche: ${apagado ? 'apagadas' : dice || 'sin novedad'}`);
  const previo = await abierto(github, context);
  if (porque) await avisa(github, context, previo, porque);
  else if (previo) await cierra(github, context, previo, apagado ? 'Las cuentas de cada noche se apagaron en config/glp-noche.json.' : 'Las cuentas de cada noche volvieron a guardarse.');
}

module.exports = { run };
