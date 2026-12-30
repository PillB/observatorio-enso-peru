// ¿Publicó el SENAMHI algo que el sitio todavía no tiene: un pronóstico de 24 horas o un aviso?
//
// Los pronósticos de lluvia y quebradas terminan a las 12:00 de Lima y los nuevos salen cuando el SENAMHI puede: el 28 de
// diciembre de 2026, a las 2:40, y ese día el sitio mostró 4 departamentos en rojo cuando el SENAMHI daba 14. Los avisos salen a
// cualquier hora, y el sitio se publica dos veces al día: un aviso rojo podía esperar 25 horas. Cada corrida de tablero.yml compara
// lo del SENAMHI con /data/feed.json y pide una publicación si falta algo.
//
// El motivo va en el título de la corrida que se pide («Falta en el sitio: H2067 M2026-548»). Así se sabe cuántas veces ya se
// publicó por cada uno: si el sitio sigue sin él después de MAX_PEDIDOS, no es la espera, es un lector que lo pierde, y se abre una incidencia.
//
// Las pruebas (python/tests/js/pronostico-turno.test.mjs) le pasan un `fetch` y un `github` de mentira.
'use strict';

const { compara } = require('./avisos-faltan.cjs');

const WFS = 'https://idesep.senamhi.gob.pe/geoserver/ows?service=WFS&version=1.0.0&request=GetFeature'
  + '&outputFormat=application/json&propertyName=fecha&maxFeatures=5&typeName=';
/** Fuente en feed.json → capa del GeoServer. Las mismas que lee enso/news.py. */
const CAPAS = { 'news-senamhi-lluvias': 'g_prono_pp_24h:view_aviso24h', 'news-senamhi-quebradas': 'g_acti_quebrada:view_av_activ_qdra' };
const PRONOSTICOS = { 'news-senamhi-lluvias': ['L', 'lluvia'], 'news-senamhi-quebradas': ['Q', 'quebradas'] };
const FLUJO = 'observatory.yml';
/** Si el sitio sigue sin uno después de publicar tantas veces por él, repetir no lo arregla. */
const MAX_PEDIDOS = 3;
/** En 24 horas. Con los 101 avisos del 14 al 30 de diciembre de 2026, el peor día pide 10; con un tope de 8, un aviso rojo esperaba 3,4 horas en vez de 1,4. */
const TOPE_DIARIO = 12;
/** Si lo que falta es solo amarillo, se junta con lo que salga en este plazo. */
const PAUSA_SUAVE_H = 3;
const HORA_MS = 3_600_000;
const DIA = /^\d{4}-\d{2}-\d{2}/;
const LABEL = 'incidente-datos';
const MARCA = '<!-- enso-fp:avisos-sin-entrar -->';

async function json(fetch, url) {
  const r = await fetch(url, { headers: { 'Cache-Control': 'no-cache' }, signal: AbortSignal.timeout(30000) });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
}

/** El día más nuevo de una lista de fechas; '' si ninguna se lee, que nunca es más nuevo que otro. */
const ultimo = (fechas) => fechas.map((f) => DIA.exec(f)?.[0] || '').sort().pop() || '';

/** Los pronósticos de 24 horas más nuevos que los del sitio, y si se pudieron leer las dos capas. */
async function pronosticos({ fetch, core, alertas }) {
  const out = { faltan: [], entero: true };
  for (const [fuente, capa] of Object.entries(CAPAS)) {
    try {
      const { features } = await json(fetch, WFS + capa);
      const suyo = ultimo(features.map((f) => f.properties.fecha)), [letra, que] = PRONOSTICOS[fuente];
      const nuestro = ultimo(alertas.filter((a) => a.source === fuente).map((a) => a.valid?.from));
      core.info(`${capa}: SENAMHI ${suyo || 'sin fecha'}, sitio ${nuestro || 'sin fecha'}`);
      if (suyo > nuestro) out.faltan.push({ clave: `${letra}${suyo}`, nombre: `pronóstico de ${que} de 24 horas del ${suyo}`, fuerte: true });
    } catch (e) {
      out.entero = false;
      core.warning(`${capa}: no se pudo leer (${e.message})`);
    }
  }
  return out;
}

async function delSitio(fetch, base) {
  const { groups } = await json(fetch, `${base.replace(/\/?$/, '/')}data/feed.json?t=${Date.now()}`);
  return groups.find((g) => g.id === 'alertas').items;
}

const nombres = (lista) => lista.map((x) => x.nombre).join(', ');
const nuestra = (r) => r.event === 'workflow_dispatch' && r.actor?.login === 'github-actions[bot]';
/** Cuántas veces ya se publicó por esta clave. Una corrida que falló no cuenta: el sitio no llegó a leerlo. */
const veces = (corridas, clave) => corridas.filter((r) => r.conclusion === 'success' && nuestra(r) && (r.display_title || '').split(/\s+/).includes(clave)).length;
const haceMenos = (cuando, horas, ahora) => ahora - Date.parse(cuando) < horas * HORA_MS;

/** Por qué no se pide otra publicación ahora, o null si toca. */
function freno(corridas, piden, ahora) {
  if (corridas.some((r) => r.status !== 'completed')) return 'ya hay una publicación en curso o en espera';
  const hoy = corridas.filter((r) => nuestra(r) && haceMenos(r.created_at, 24, ahora)).length;
  if (hoy >= TOPE_DIARIO) return `ya se pidieron ${hoy} en 24 horas`;
  const recien = corridas.some((r) => r.conclusion === 'success' && haceMenos(r.created_at, PAUSA_SUAVE_H, ahora));
  return recien && !piden.some((x) => x.fuerte) ? `solo faltan amarillos y el sitio se publicó hace menos de ${PAUSA_SUAVE_H} horas` : null;
}

async function pide({ github, context, core, corridas, piden, ahora }) {
  if (!piden.length) return;
  const motivo = freno(corridas, piden, ahora);
  if (motivo) {
    core.warning(`Falta ${nombres(piden)}, y no se pide otra publicación: ${motivo}.`);
    return;
  }
  await github.rest.actions.createWorkflowDispatch({ ...context.repo, workflow_id: FLUJO, ref: 'main', inputs: { motivo: piden.map((x) => x.clave).join(' ') } });
  core.notice(`Se pidió una publicación: al sitio le falta ${nombres(piden)}.`);
}

const cuerpo = (perdidos) => `El SENAMHI los tiene vigentes, el sitio se publicó ${MAX_PEDIDOS} veces por ellos y sigue sin mostrarlos:\n\n`
  + `${perdidos.map((x) => `- ${x.nombre} (\`${x.clave}\`)`).join('\n')}\n\nNo es una espera: el lector los pierde. Revisar la última corrida de \`${FLUJO}\` y `
  + '`enso/avisos_mapas.py` o `enso/hazardparse.py`. Mientras tanto, el aviso está en la página del SENAMHI. La incidencia se cierra sola cuando el sitio los tenga.'
  + `\n\n${MARCA}`;

/** La incidencia de los que no entran. Con una capa sin leer no se cierra: no se sabe si volvieron. */
async function avisa({ github, context, perdidos, entero }) {
  const { data } = await github.rest.issues.listForRepo({ ...context.repo, state: 'open', labels: LABEL, per_page: 100 });
  const previa = data.find((i) => (i.body || '').includes(MARCA)), cual = { ...context.repo, issue_number: previa?.number };
  if (!previa) {
    if (perdidos.length) await github.rest.issues.create({ ...context.repo, title: '[datos] Un aviso del SENAMHI no entra al sitio', body: cuerpo(perdidos), labels: [LABEL] });
    return;
  }
  const nuevos = perdidos.filter((x) => !previa.body.includes(`\`${x.clave}\``));
  if (perdidos.length && cuerpo(perdidos) !== previa.body) await github.rest.issues.update({ ...cual, body: cuerpo(perdidos) });
  if (nuevos.length) await github.rest.issues.createComment({ ...cual, body: `Se suma: ${nombres(nuevos)}.` });
  if (!perdidos.length && entero) {
    await github.rest.issues.createComment({ ...cual, body: 'El sitio ya los muestra, o el SENAMHI los retiró. Se cierra automáticamente.' });
    await github.rest.issues.update({ ...cual, state: 'closed', state_reason: 'completed' });
  }
}

async function run({ github, context, core, fetch = globalThis.fetch, env = process.env, ahora = Date.now() }) {
  let alertas;
  try { alertas = await delSitio(fetch, env.SITE_URL); } catch (e) {
    core.warning(`feed.json: no se pudo leer (${e.message})`);
    return;
  }
  const partes = [await pronosticos({ fetch, core, alertas }), await compara({ fetch, core, alertas, ahora })];
  const faltan = partes.flatMap((p) => p.faltan), entero = partes.every((p) => p.entero);
  core.info(`faltan en el sitio: ${nombres(faltan) || 'ninguno'}`);
  const { data } = await github.rest.actions.listWorkflowRuns({ ...context.repo, workflow_id: FLUJO, branch: 'main', per_page: 100 });
  const corridas = data.workflow_runs, perdidos = faltan.filter((x) => veces(corridas, x.clave) >= MAX_PEDIDOS);
  await pide({ github, context, core, corridas, piden: faltan.filter((x) => !perdidos.includes(x)), ahora });
  await avisa({ github, context, perdidos, entero });
}

module.exports = { run, CAPAS, MAX_PEDIDOS, TOPE_DIARIO };
