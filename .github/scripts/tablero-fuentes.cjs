// Fuentes del tablero que debían traer algo nuevo y no lo trajeron, y filas que se perdieron en las que sí (ext_censo.py). tablero.yml lo corre después de cada lectura con lo que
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

// Lo que encontró ext_censo.py en una fuente que sí respondió, y qué hacer.
const FILAS = {
  'ya no viene': 'Abrir el enlace y buscar esas filas. Si están, cambió su código o su nombre y el lector las pierde. Si no, la fuente las retiró: a los 7 días salen solas de esta lista.',
  'volvió a una fecha anterior': 'La fuente dio una copia vieja. Si dura un día, avisar a la institución.',
  'no suma': 'Comparar con la fuente. Si ahí cuadra, el lector pierde o repite un departamento.',
};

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

/** Lo que ve quien abre el tablero. Va primero: un número en «s/d» con su fuente al día es una falla que ninguna otra lista muestra. */
const deNumero = (x) => `- **${limpio(x.tema)}**: ${limpio(x.que)} (\`${limpio(x.id)}\`). ${limpio(x.motivo)}`;
const seccion = (numeros) => (numeros.length ? [`### Números grandes que salen «s/d»\n\nSi su fuente no está en las listas de abajo, llegó y la página no la entiende: revisar temas.js contra el documento.\n\n${numeros.map(deNumero).join('\n')}`] : []);

const claveDe = (f) => `fila:${limpio(f.fuente)}:${limpio(f.que).replace(/ /g, '-')}`;
const deFila = (f) => `- **${limpio(f.institucion)}**, ${limpio(f.producto)} (\`${limpio(f.fuente)}\`): ${limpio(f.que)}. ${limpio((f.cuales ?? []).join('; '))}`
  + `${f.cuantas > (f.cuales ?? []).length ? ` y ${f.cuantas - f.cuales.length} más` : ''}. Desde el ${lima(f.desde)}. ${FILAS[f.que] ?? ''} ${f.url}`;
const deFilas = (filas) => (filas.length ? [`### Filas que faltan o no cuadran\n\nSu fuente respondió y se leyó. Cada fila que falta sale «s/d» en el tablero.\n\n${filas.map(deFila).join('\n')}`] : []);

function cuerpo(atrasos, numeros = [], filas = []) {
  const partes = CAUSAS.map(([causa, titulo, hacer]) => [titulo, hacer, grupos(atrasos.filter((a) => a.causa === causa))])
    .filter(([, , g]) => g.length).map(([titulo, hacer, g]) => `### ${titulo}\n\n${hacer}\n\n${g.map(linea).join('\n')}`);
  const ids = [...atrasos.map((a) => a.fuente), ...numeros.map((x) => `numero:${limpio(x.id)}`), ...filas.map(claveDe)].sort().join(',');
  return `${[...seccion(numeros), ...deFilas(filas), ...partes].join('\n\n')}\n\nHoras de Lima. Esta lista se reescribe sola y la incidencia se cierra cuando no falta ninguna.\n\n<!-- fuentes:${ids} -->\n${MARCA}`;
}

const anotadas = (texto) => new Set((/<!-- fuentes:(\S*) -->/.exec(texto ?? '')?.[1] ?? '').split(',').filter(Boolean));

async function actualiza(github, cual, previo, { atrasos, numeros, filas }) {
  const body = cuerpo(atrasos, numeros, filas), antes = anotadas(previo.body), nuevas = atrasos.filter((a) => !antes.has(a.fuente));
  const lineas = [...numeros.filter((x) => !antes.has(`numero:${limpio(x.id)}`)).map(deNumero),
    ...filas.filter((f) => !antes.has(claveDe(f))).map(deFila), ...grupos(nuevas).map(linea)];
  if (body !== previo.body) await github.rest.issues.update({ ...cual, body });
  if (lineas.length) await github.rest.issues.createComment({ ...cual, body: `Se suman:\n\n${lineas.join('\n')}` });
}

async function cierra(github, cual) {
  await github.rest.issues.createComment({ ...cual, body: 'Todas las fuentes volvieron a traer su dato. Se cierra automáticamente.' });
  await github.rest.issues.update({ ...cual, state: 'closed', state_reason: 'completed' });
}

/** Los números sin dato que dejó tablero-numeros.mjs. Si esa revisión no corrió, se dice, y siguen los que ya estaban
 * anotados: con una lista vacía la incidencia se cerraría diciendo que volvieron, sin que nadie los mirara. */
const sinRevisar = (previo) => [...anotadas(previo?.body)].filter((x) => x.startsWith('numero:')).map((x) => x.slice('numero:'.length))
  .map((id) => ({ id, tema: 'Sin revisar', que: 'faltaba en la última revisión', motivo: 'Esta corrida no lo pudo comprobar' }));
function numerosDe({ numeros }, previo, core) {
  if (!Array.isArray(numeros)) {
    core.warning('tablero-numeros.mjs no dejó su lista: no se sabe si algún número grande sale «s/d»');
    return sinRevisar(previo);
  }
  if (numeros.length) core.warning(`números grandes sin dato: ${numeros.map((x) => `${limpio(x.id)} (${limpio(x.motivo)})`).join('; ')}`);
  return numeros;
}

/** Igual con las filas: sin revisarlas no se sabe si volvieron. */
function filasDe({ filas }, previo, core) {
  if (Array.isArray(filas)) return filas;
  core.warning('ext_censo.py no dejó su lista: no se sabe si falta alguna fila');
  return [...anotadas(previo?.body)].filter((x) => x.startsWith('fila:')).map((x) => x.split(':'))
    .map(([, fuente, que]) => ({ fuente, que: que.replace(/-/g, ' '), institucion: 'Sin revisar', producto: 'esta corrida no lo pudo comprobar', url: '', desde: new Date().toISOString(), cuales: [] }));
}

const abre = (github, context, { atrasos, numeros, filas }) => github.rest.issues.create({ ...context.repo, title: TITULO, body: cuerpo(atrasos, numeros, filas), labels: [LABEL] });

async function run({ github, context, core, env = process.env, lee = (ruta) => readFileSync(ruta, 'utf8') }) {
  // Sin reporte no se sabe nada: no se abre ni se cierra, y el paso falla a la vista.
  const reporte = JSON.parse(lee(`${env.RUNNER_TEMP}/tablero-reporte.json`)), { atrasos } = reporte;
  if (!Array.isArray(atrasos)) throw new Error('el reporte del lector no trae la lista de atrasos');
  core.info(`fuentes atrasadas: ${atrasos.map((a) => a.fuente).join(', ') || 'ninguna'}`);
  const { data } = await github.rest.issues.listForRepo({ ...context.repo, state: 'open', labels: LABEL, per_page: 100 });
  const previo = data.find((i) => (i.body || '').includes(MARCA)), cual = { ...context.repo, issue_number: previo?.number };
  const todo = { atrasos, numeros: numerosDe(reporte, previo, core), filas: filasDe(reporte, previo, core) };
  const hay = Object.values(todo).some((lista) => lista.length);
  if (!previo) return hay && abre(github, context, todo);
  return hay ? actualiza(github, cual, previo, todo) : cierra(github, cual);
}

module.exports = { run, cuerpo, MARCA };
