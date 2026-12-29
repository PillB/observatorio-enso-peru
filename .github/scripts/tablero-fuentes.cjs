// Fuentes del tablero que debían traer algo nuevo y no lo trajeron. tablero.yml lo corre después de cada lectura con lo que
// dejó `externo --reporte` (python/enso/tablero/ext_ritmo.py decide qué está atrasado y por qué).
//
// Una sola incidencia para todas: se abre con la primera, se reescribe cuando cambia la lista, se comenta solo si se suma una
// fuente (el comentario es lo que avisa) y se cierra cuando no queda ninguna.
//
// Las pruebas (python/tests/js/tablero-fuentes.test.mjs) le pasan un `github` de mentira.
'use strict';

const { readFileSync } = require('node:fs');

const LABEL = 'incidente-datos';
const MARCA = '<!-- enso-fp:tablero-fuentes -->';
const TITULO = '[datos] Hay fuentes del tablero sin su dato nuevo';
// En el orden en que hay que atenderlas: primero lo que podemos arreglar.
const CAUSAS = [
  ['nuestro', 'Falta un paso nuestro', 'Revisar esa corrida o ese equipo.'],
  ['lectura', 'No se pudo leer', 'Abrir el enlace: si la página abre y tiene el dato, cambió la dirección o el formato (docs/tablero/externo.md, «Cambios de formato»). Un bloqueo no se evade.'],
  ['institucion', 'La institución no publica algo nuevo', 'Abrir el enlace. Si ahí hay algo más nuevo, el lector mira donde no es. Si no, solo queda esperar: el tablero ya lo dice.'],
];

/** Texto de afuera en una línea, sin menciones, enlaces ni HTML que GitHub interprete. */
const limpio = (s) => String(s ?? '').replace(/[\r\n|]+/g, ' ').replace(/[<>`[\]]/g, '').replace(/@/g, '@\u200b').slice(0, 300);
const lima = (iso) => new Date(iso).toLocaleString('es-PE', { timeZone: 'America/Lima', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false });

/** Las que fallan por lo mismo y desde la misma hora son una falla, no cinco. */
function grupos(atrasos) {
  const out = new Map();
  for (const a of atrasos) {
    const clave = JSON.stringify([a.institucion, a.dice, a.desde]);
    out.set(clave, [...(out.get(clave) ?? []), a]);
  }
  return [...out.values()];
}

const linea = (g) => `- **${limpio(g[0].institucion)}**: ${g.map((a) => `${limpio(a.producto)} (\`${limpio(a.fuente)}\`)`).join('; ')}. ${limpio(g[0].dice)}. `
  + `Falta desde el ${lima(g[0].desde)}; último dato: ${g[0].ultimo ? lima(g[0].ultimo) : 'ninguno'}. ${g[0].url}`;

function cuerpo(atrasos) {
  const partes = CAUSAS.map(([causa, titulo, hacer]) => [titulo, hacer, grupos(atrasos.filter((a) => a.causa === causa))])
    .filter(([, , g]) => g.length).map(([titulo, hacer, g]) => `### ${titulo}\n\n${hacer}\n\n${g.map(linea).join('\n')}`);
  const ids = atrasos.map((a) => a.fuente).sort().join(',');
  return `${partes.join('\n\n')}\n\nHoras de Lima. Esta lista se reescribe sola y la incidencia se cierra cuando no falta ninguna.\n\n<!-- fuentes:${ids} -->\n${MARCA}`;
}

const anotadas = (texto) => new Set((/<!-- fuentes:(\S*) -->/.exec(texto ?? '')?.[1] ?? '').split(',').filter(Boolean));

async function actualiza(github, cual, previo, atrasos) {
  const body = cuerpo(atrasos), antes = anotadas(previo.body), nuevas = atrasos.filter((a) => !antes.has(a.fuente));
  if (body !== previo.body) await github.rest.issues.update({ ...cual, body });
  if (nuevas.length) await github.rest.issues.createComment({ ...cual, body: `Se suman:\n\n${grupos(nuevas).map(linea).join('\n')}` });
}

async function cierra(github, cual) {
  await github.rest.issues.createComment({ ...cual, body: 'Todas las fuentes volvieron a traer su dato. Se cierra automáticamente.' });
  await github.rest.issues.update({ ...cual, state: 'closed', state_reason: 'completed' });
}

async function run({ github, context, core, env = process.env, lee = (ruta) => readFileSync(ruta, 'utf8') }) {
  // Sin reporte no se sabe nada: no se abre ni se cierra, y el paso falla a la vista.
  const { atrasos } = JSON.parse(lee(`${env.RUNNER_TEMP}/tablero-reporte.json`));
  if (!Array.isArray(atrasos)) throw new Error('el reporte del lector no trae la lista de atrasos');
  core.info(`fuentes atrasadas: ${atrasos.map((a) => a.fuente).join(', ') || 'ninguna'}`);
  const { data } = await github.rest.issues.listForRepo({ ...context.repo, state: 'open', labels: LABEL, per_page: 100 });
  const previo = data.find((i) => (i.body || '').includes(MARCA)), cual = { ...context.repo, issue_number: previo?.number };
  if (atrasos.length && !previo) await github.rest.issues.create({ ...context.repo, title: TITULO, body: cuerpo(atrasos), labels: [LABEL] });
  else if (atrasos.length) await actualiza(github, cual, previo, atrasos);
  else if (previo) await cierra(github, cual);
}

module.exports = { run, cuerpo, MARCA };
