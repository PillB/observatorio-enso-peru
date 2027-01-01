// ¿Qué le toca a esta corrida de tablero.yml?
//
// Las lecturas de cada 15 minutos las hace Google Cloud (nube/tablero). GitHub las cubre cuando faltan, y por eso cada corrida empieza
// preguntando hace cuánto llegó el último documento. Con uno de menos de MIN_HORAS termina aquí, sin leer ninguna fuente, salvo cada
// REVISA_HORAS: ahí lee y no envía. Con eso las incidencias de las fuentes se abren y se cierran, la memoria de GitHub no envejece, se guarda
// la copia de data-tablero y se sabe que el respaldo sirve antes de necesitarlo. Ante la duda (la API no responde, nunca llegó un
// documento), toca.
//
// Las pruebas (python/tests/js/tablero-turno.test.mjs) le pasan un `fetch` y un `github` de mentira.
'use strict';

const { salud } = require('./tablero-vigila.cjs');

/** Tres cuartos de hora: dos turnos seguidos de Google que no llegaron. El reloj de Cloudflare cuenta con este número (TURNO_HORAS). */
const MIN_HORAS = 0.75;
/** Menos que las seis horas de la copia de la memoria (ext_respaldo.py): si no, saldría cada doce. */
const REVISA_HORAS = 5.5;
const MEMORIA = 'enso-tablero-estado-';

const falta = (evento, horas) => evento === 'workflow_dispatch' || typeof horas !== 'number' || horas >= MIN_HORAS;

/** Horas desde que una corrida de GitHub leyó las fuentes: cada una deja su memoria en la caché. Sin ninguna, infinito. */
async function desdeLaUltima(github, context, ahora) {
  const { data } = await github.rest.actions.getActionsCacheList({ ...context.repo, key: MEMORIA, ref: 'refs/heads/main', sort: 'created_at', direction: 'desc', per_page: 1 });
  const ultima = data.actions_caches[0];
  return ultima ? (ahora - Date.parse(ultima.created_at)) / 36e5 : Infinity;
}

/** Sin saber cuándo fue la última no se lee: así una API caída no hace leer las 46 fuentes en cada corrida. Y se dice. */
async function revisa({ github, context, core, ahora }) {
  try {
    return await desdeLaUltima(github, context, ahora) >= REVISA_HORAS;
  } catch (e) {
    core.warning(`No se sabe cuándo leyó GitHub por última vez (${e.message}): esta corrida no revisa las fuentes.`);
    return false;
  }
}

/** `toca`: «true», leer y enviar; «revisa», leer sin enviar; «false», nada. */
async function run({ github, context, core, fetch = globalThis.fetch, env = process.env, ahora = Date.now() }) {
  const s = await salud(fetch, env.SITE_URL);
  const toca = falta(context.eventName, s.horas) ? 'true' : await revisa({ github, context, core, ahora }) ? 'revisa' : 'false';
  core.info(`turno: ${{ true: 'toca enviar', revisa: 'toca revisar sin enviar', false: 'ya hay un envío reciente' }[toca]} ${JSON.stringify(s)}`);
  core.setOutput('toca', toca);
}

/** Lo mismo para «Alimentos», que se lee aparte. Fuera de main lee siempre: es una prueba, y no guarda. */
async function alimentos({ context, core, fetch = globalThis.fetch, env = process.env }) {
  const s = await salud(fetch, env.SITE_URL);
  const toca = context.ref !== 'refs/heads/main' || falta(context.eventName, s.alimentos);
  core.info(`alimentos: ${toca ? 'toca leer' : 'Google ya los revisó'} ${JSON.stringify(s)}`);
  core.setOutput('toca', String(toca));
}

module.exports = { run, alimentos };
