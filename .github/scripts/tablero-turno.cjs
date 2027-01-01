// ¿Le toca enviar a esta corrida de tablero.yml?
//
// GitHub atrasa u omite muchas corridas programadas: del 25 al 28 de diciembre de 2026, con cuatro turnos pedidos por hora,
// llegó una cada 6 horas. El reloj de n8n pide otra cada hora. La que llega cuando el tablero recibió un documento hace menos de
// MIN_HORAS termina aquí, sin leer ninguna fuente. Ante la duda (la API no responde, nunca llegó un documento), toca.
//
// Las pruebas (python/tests/js/tablero-turno.test.mjs) le pasan un `fetch` de mentira.
'use strict';

const { salud } = require('./tablero-vigila.cjs');

/** Doce minutos: el turno siguiente, a los 15, ya envía; uno que se cruza con el del otro reloj, no. */
const MIN_HORAS = 0.2;

function toca(evento, s) {
  return evento === 'workflow_dispatch' || typeof s.horas !== 'number' || s.horas >= MIN_HORAS;
}

async function run({ context, core, fetch = globalThis.fetch, env = process.env }) {
  const s = await salud(fetch, env.SITE_URL);
  const si = toca(context.eventName, s);
  core.info(`turno: ${si ? 'toca enviar' : 'ya hay un envío reciente'} ${JSON.stringify(s)}`);
  core.setOutput('toca', String(si));
}

module.exports = { run };
