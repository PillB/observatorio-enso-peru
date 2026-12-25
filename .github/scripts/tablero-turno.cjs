// ¿Le toca enviar a esta corrida de tablero.yml?
//
// GitHub atrasa u omite muchas corridas programadas: el 24 de diciembre de 2026, de las seis primeras de cada hora llegó
// una. Por eso el flujo pide cuatro turnos por hora, y el que llega cuando el tablero recibió un documento hace menos de
// MIN_HORAS termina aquí, sin leer ninguna fuente. Ante la duda (la API no responde, nunca llegó un documento), toca.
//
// Las pruebas (python/tests/js/tablero-turno.test.mjs) le pasan un `fetch` de mentira.
'use strict';

const { salud } = require('./tablero-vigila.cjs');

/** Tres cuartos de hora: con turnos cada 15 minutos, el siguiente que llegue a la hora ya envía. */
const MIN_HORAS = 0.75;

function toca(evento, s) {
  return evento !== 'schedule' || typeof s.horas !== 'number' || s.horas >= MIN_HORAS;
}

async function run({ context, core, fetch = globalThis.fetch, env = process.env }) {
  const s = await salud(fetch, env.SITE_URL);
  const si = toca(context.eventName, s);
  core.info(`turno: ${si ? 'toca enviar' : 'ya hay un envío reciente'} ${JSON.stringify(s)}`);
  core.setOutput('toca', String(si));
}

module.exports = { run };
