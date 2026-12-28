// ¿Publicó el SENAMHI un pronóstico de 24 horas que el sitio todavía no tiene?
//
// Los de lluvia y quebradas terminan a las 12:00 de Lima y los nuevos salen cuando el SENAMHI puede: el 28 de diciembre de 2026,
// a las 2:40. La publicación programada que sigue llega tarde (GitHub empezó la de las 12:17 entre las 3:52 y las 4:57 del 25 al
// 27), y ese día el sitio mostró 4 departamentos en rojo cuando el SENAMHI daba 14. Cada corrida de tablero.yml compara la fecha
// de las dos capas con la de /data/feed.json y pide una publicación si la del SENAMHI es más nueva. No abre incidencias: si algo
// no responde, avisa en la corrida y mira de nuevo en la siguiente.
//
// Las pruebas (python/tests/js/pronostico-turno.test.mjs) le pasan un `fetch` y un `github` de mentira.
'use strict';

const WFS = 'https://idesep.senamhi.gob.pe/geoserver/ows?service=WFS&version=1.0.0&request=GetFeature'
  + '&outputFormat=application/json&propertyName=fecha&maxFeatures=5&typeName=';
/** Fuente en feed.json → capa del GeoServer. Las mismas que lee enso/news.py. */
const CAPAS = { 'news-senamhi-lluvias': 'g_prono_pp_24h:view_aviso24h', 'news-senamhi-quebradas': 'g_acti_quebrada:view_av_activ_qdra' };
const FLUJO = 'observatory.yml';
/** Si el sitio sigue sin el pronóstico después de estos pedidos en un día, repetir no lo arregla. */
const MAX_PEDIDOS = 3;
const DIA = /^\d{4}-\d{2}-\d{2}/;

async function json(fetch, url) {
  const r = await fetch(url, { headers: { 'Cache-Control': 'no-cache' }, signal: AbortSignal.timeout(30000) });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
}

/** El día más nuevo de una lista de fechas; '' si ninguna se lee, que nunca es más nuevo que otro. */
const ultimo = (fechas) => fechas.map((f) => DIA.exec(f)?.[0] || '').sort().pop() || '';

async function delSenamhi(fetch, core) {
  const dias = {};
  for (const [fuente, capa] of Object.entries(CAPAS)) {
    try {
      const { features } = await json(fetch, WFS + capa);
      dias[fuente] = ultimo(features.map((f) => f.properties.fecha));
    } catch (e) { core.warning(`${capa}: no se pudo leer (${e.message})`); }
  }
  return dias;
}

async function delSitio(fetch, base) {
  const { groups } = await json(fetch, `${base.replace(/\/?$/, '/')}data/feed.json?t=${Date.now()}`);
  const avisos = groups.find((g) => g.id === 'alertas').items;
  return (fuente) => ultimo(avisos.filter((a) => a.source === fuente).map((a) => a.valid?.from));
}

/** Por qué no se pide otra publicación, o null si toca. ``desde``: el día del pronóstico que falta. */
async function freno(github, context, desde) {
  const { data } = await github.rest.actions.listWorkflowRuns({ ...context.repo, workflow_id: FLUJO, branch: 'main', per_page: 50 });
  if (data.workflow_runs.some((r) => r.status !== 'completed')) return 'ya hay una publicación en curso o en espera';
  const pedidos = data.workflow_runs.filter((r) => r.event === 'workflow_dispatch' && r.actor?.login === 'github-actions[bot]' && r.created_at >= desde);
  return pedidos.length >= MAX_PEDIDOS ? `ya se pidió ${pedidos.length} veces y el sitio sigue sin él: revisar la lectura de la capa` : null;
}

async function run({ github, context, core, fetch = globalThis.fetch, env = process.env }) {
  const suyo = await delSenamhi(fetch, core);
  let sitio;
  try { sitio = await delSitio(fetch, env.SITE_URL); } catch (e) {
    core.warning(`feed.json: no se pudo leer (${e.message})`);
    return;
  }
  const faltan = Object.keys(suyo).filter((fuente) => suyo[fuente] > sitio(fuente));
  core.info(`SENAMHI ${JSON.stringify(suyo)}; faltan en el sitio: ${faltan.join(', ') || 'ninguno'}`);
  if (!faltan.length) return;
  const motivo = await freno(github, context, ultimo(faltan.map((f) => suyo[f])));
  if (motivo) {
    core.warning(`Falta ${faltan.join(', ')}, y no se pide otra publicación: ${motivo}.`);
    return;
  }
  await github.rest.actions.createWorkflowDispatch({ ...context.repo, workflow_id: FLUJO, ref: 'main' });
  core.notice(`Se pidió una publicación: el SENAMHI ya tiene ${faltan.join(', ')}.`);
}

module.exports = { run, CAPAS, MAX_PEDIDOS };
