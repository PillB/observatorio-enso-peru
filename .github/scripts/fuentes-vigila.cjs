// Vigilancia de las fuentes que una rama de datos renueva sola. La usan «Alimentos» (alimentos-vigila.cjs) y «Ruta de los alimentos»
// (cadenas-vigila.cjs); las corre watchdog.yml cada 6 horas.
//
// Una fuente que falla no pone la corrida en rojo: las otras siguieron y la página lo dice. Aquí se avisa al equipo cuando deja de ser
// pasajero: si nadie revisó las fuentes en `maxHoras`, o si una falla desde hace más de FALLA_HORAS. Un solo issue por rama, con la marca
// enso-fp:<id>, que dice por cada fuente la causa, desde cuándo y quién actúa; se cierra solo cuando todo volvió. Antes de que exista la
// rama, calla.
'use strict';

const LABEL = 'incidente-datos';
const ARCHIVO = 'estado.json';
const FALLA_HORAS = 24;

/** El archivo de la rama; undefined si todavía no existe y null si no se puede leer. Otro error se deja pasar: no es silencio. */
async function deLaRama(rama, github, context) {
  try {
    const { data } = await github.rest.repos.getContent({ ...context.repo, path: ARCHIVO, ref: rama, mediaType: { format: 'raw' } });
    return JSON.parse(Buffer.from(data).toString('utf8'));
  } catch (e) {
    if (e.status === 404) return undefined;
    if (e instanceof SyntaxError) return null;
    throw e;
  }
}

/** El detalle puede traer texto de la fuente: va como código, sin nada que GitHub interprete ni la marca de otro issue. */
const cita = (t) => `\`${String(t).replace(/[`\r\n]/g, ' ').replace(/##\[/g, '# #[').replace(/enso-fp:/gi, 'enso-fp ').slice(0, 300)}\``;
const deFuente = (f) => `- **${f.nombre}.** ${f.falla.que}, desde el ${f.falla.desde}. Sigue lo del ${f.hasta || 's/d'}. Detalle: ${cita(`${f.falla.causa}: ${f.falla.detalle}`)}. ${f.falla.quien}.`;

function porque(doc, ahora, { rama, maxHoras, mirar }) {
  const horas = (ahora - Date.parse(doc?.revisado)) / 36e5;
  if (!Array.isArray(doc?.fuentes) || Number.isNaN(horas)) return `\`${ARCHIVO}\` de la rama ${rama} no se puede leer.`;
  if (horas > maxHoras) return `Nadie revisa las fuentes desde el ${doc.revisado} (el límite es ${maxHoras} horas). Mirar ${mirar}.`;
  const viejas = doc.fuentes.filter((f) => f.falla && ahora - Date.parse(f.falla.desde) > FALLA_HORAS * 36e5);
  return viejas.map(deFuente).join('\n');
}

async function abierto(marca, github, context) {
  const { data } = await github.rest.issues.listForRepo({ ...context.repo, state: 'open', labels: LABEL, per_page: 100 });
  return data.find((i) => (i.body || '').includes(marca));
}

async function avisa({ marca, nombre, guia }, github, context, previo, texto) {
  const body = `${texto}\n\nQué hacer: ${guia}.\n\n${marca}`;
  if (!previo) await github.rest.issues.create({ ...context.repo, title: `[datos] Una fuente de «${nombre}» no se renueva`, body, labels: [LABEL] });
  else if (previo.body !== body) await github.rest.issues.update({ ...context.repo, issue_number: previo.number, body });
}

async function cierra({ nombre }, github, context, previo) {
  const cual = { ...context.repo, issue_number: previo.number };
  await github.rest.issues.createComment({ ...cual, body: `Las fuentes de «${nombre}» volvieron a renovarse. Se cierra automáticamente.` });
  await github.rest.issues.update({ ...cual, state: 'closed', state_reason: 'completed' });
}

/** ``cual``: id (de la marca), nombre (como lo ve quien mira), rama, maxHoras, guia (qué hacer) y mirar (qué corrida se detuvo). */
function vigilante(cual) {
  const suyo = { ...cual, marca: `<!-- enso-fp:${cual.id} -->` };
  return async function run({ github, context, core, ahora = Date.now() }) {
    const doc = await deLaRama(suyo.rama, github, context);
    if (doc === undefined) { core.info(`${suyo.id}: todavía no hay ningún archivo.`); return; }
    const texto = porque(doc, ahora, suyo), previo = await abierto(suyo.marca, github, context);
    core.info(`${suyo.id}: ${texto || 'sin novedad'}`);
    if (texto) await avisa(suyo, github, context, previo, texto);
    else if (previo) await cierra(suyo, github, context, previo);
  };
}

module.exports = { vigilante };
