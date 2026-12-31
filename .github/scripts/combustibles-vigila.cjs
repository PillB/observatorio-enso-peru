// Vigilancia de los precios de combustible (docs/tablero/combustibles.md). La corre watchdog.yml cada 6 horas.
//
// El archivo sale de una computadora que puede estar apagada, y observatory.yml no lo publica si no cumple su contrato: en los
// dos casos la corrida sale en verde. Abre el issue enso-fp:combustibles si la más vieja de las dos fechas de la rama pasa de
// MAX_HORAS, que es cuando la pantalla dice «Atrasado», o si el sitio lleva más de MAX_HORAS_SITIO sin recoger lo que hay en
// la rama. Lo segundo cubre también un archivo rechazado. Lo cierra cuando las dos cosas están bien y el sitio ya muestra una
// lectura reciente; si el sitio no responde no lo sabe, y no cierra. Antes de que exista la rama, calla.
//
// Las pruebas (python/tests/js/combustibles-vigila.test.mjs) le pasan un `github` y un `fetch` de mentira.
'use strict';

const LABEL = 'incidente-datos';
const MARCA = '<!-- enso-fp:combustibles -->';
const RAMA = 'data-combustibles';
const ARCHIVO = 'precios.json';
const MAX_HORAS = 48;
/** El sitio se publica dos veces al día, y GitHub a veces atrasa una corrida. */
const MAX_HORAS_SITIO = 30;
/** El archivo sube minutos después de leerse: sin este margen, el que ya tiene el sitio contaría como otro. */
const MARGEN = 36e5;

/** El archivo de la rama; undefined si todavía no existe y null si no se puede leer. Otro error se deja pasar: no es silencio. */
async function deLaRama(github, context) {
  try {
    const { data } = await github.rest.repos.getContent({ ...context.repo, path: ARCHIVO, ref: RAMA, mediaType: { format: 'raw' } });
    return JSON.parse(Buffer.from(data).toString('utf8'));
  } catch (e) {
    if (e.status === 404) return undefined;
    if (e instanceof SyntaxError) return null;
    throw e;
  }
}

/** Cuándo se leyó el archivo que muestra el sitio: 0 si ahí no está, undefined si el sitio no responde (eso lo ve otro vigilante). */
async function delSitio(fetch, sitio) {
  try {
    const r = await fetch(`${sitio.replace(/\/?$/, '/')}tablero/combustibles/${ARCHIVO}`, { headers: { 'Cache-Control': 'no-cache' } });
    if (r.status === 404) return 0;
    return r.ok ? Date.parse((await r.json()).leidoEn) : undefined;
  } catch { return undefined; }
}

function atraso(doc, ahora) {
  const vieja = Math.min(Date.parse(doc?.leidoEn), Date.parse(doc?.registrosHasta));
  if (Number.isNaN(vieja)) return `\`${ARCHIVO}\` de la rama ${RAMA} no se puede leer o no trae sus dos fechas.`;
  if ((ahora - vieja) / 36e5 <= MAX_HORAS) return '';
  return `Los precios de la rama ${RAMA} son del ${new Date(vieja).toISOString()} (el límite es ${MAX_HORAS} horas): la computadora está apagada, OSINERGMIN rechazó la lectura o su archivo no cambia.`;
}

/** No basta con que la copia del sitio sea vieja: tras días sin lectura, la rama se acaba de poner al día. */
async function sinRecoger(github, context, visto, ahora) {
  const desde = visto ? { since: new Date(visto + MARGEN).toISOString() } : {};
  const until = new Date(ahora - MAX_HORAS_SITIO * 36e5).toISOString();
  const { data } = await github.rest.repos.listCommits({ ...context.repo, sha: RAMA, path: ARCHIVO, ...desde, until, per_page: 1 });
  if (!data.length) return '';
  // Si el sitio no los tiene, no se sabe desde cuándo: pudo fallar solo la última publicación.
  const que = visto ? `El sitio lleva más de ${MAX_HORAS_SITIO} horas sin recoger los precios de la rama ${RAMA}.` : `La última publicación del sitio no trae los precios, aunque la rama ${RAMA} los tiene.`;
  return `${que} No se pudieron bajar o no cumplen su contrato: el paso «Fetch the fuel prices» de observatory.yml dice cuál de las dos y qué regla falló.`;
}

async function abierto(github, context) {
  const { data } = await github.rest.issues.listForRepo({ ...context.repo, state: 'open', labels: LABEL, per_page: 100 });
  return data.find((i) => (i.body || '').includes(MARCA));
}

async function avisa(github, context, previo, porque) {
  const body = `${porque}\n\nQué hacer: docs/tablero/combustibles.md, «Si algo falla».\n\n${MARCA}`;
  if (!previo) await github.rest.issues.create({ ...context.repo, title: '[datos] Los precios de combustible no se renuevan', body, labels: [LABEL] });
  else if (previo.body !== body) await github.rest.issues.update({ ...context.repo, issue_number: previo.number, body });
}

async function cierra(github, context, previo) {
  const cual = { ...context.repo, issue_number: previo.number };
  await github.rest.issues.createComment({ ...cual, body: 'Los precios volvieron a renovarse y el sitio los recoge. Se cierra automáticamente.' });
  await github.rest.issues.update({ ...cual, state: 'closed', state_reason: 'completed' });
}

async function run({ github, context, core, sitio, fetch = globalThis.fetch, ahora = Date.now() }) {
  const doc = await deLaRama(github, context);
  if (doc === undefined) { core.info('combustibles: todavía no hay ningún archivo.'); return; }
  const visto = await delSitio(fetch, sitio);
  const porque = [atraso(doc, ahora), visto === undefined ? '' : await sinRecoger(github, context, visto, ahora)].filter(Boolean).join('\n\n');
  core.info(`combustibles: ${porque || 'sin novedad'}`);
  const previo = await abierto(github, context);
  if (porque) await avisa(github, context, previo, porque);
  else if (previo && ahora - visto <= MAX_HORAS_SITIO * 36e5) await cierra(github, context, previo);
}

module.exports = { run };
