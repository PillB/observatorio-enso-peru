// Vigilancia del control de estaciones (docs/estaciones-y-rios.md): ¿sigue corriendo, y dice algo que alguien deba mirar?
//
// Importa porque el SENAMHI borra cada día de lluvia a los 15 días: una corrida que falla callada dos semanas pierde datos
// que no se recuperan. Mira tres cosas: si la corrida de hoy falló, hace cuántas horas no se renueva pluviometros.json en
// la rama data-estaciones, y si ese documento trae avisos. Lo corren estaciones.yml al terminar (ve una corrida que falla)
// y watchdog.yml cada 6 horas (ve que estaciones.yml no corre).
//
// Un solo issue, enso-fp:estaciones: si ya está abierto se actualiza su texto, sin comentar cada día. Lo cierra solo una
// corrida que terminó bien: el vigilante no sabe si la última falló.
//
// Las pruebas (python/tests/js/estaciones-vigila.test.mjs) le pasan un `github` de mentira.
'use strict';

const LABEL = 'incidente-datos';
const MARCA = '<!-- enso-fp:estaciones -->';
const RAMA = 'data-estaciones';
const MAX_HORAS = 36;
/**
 * Avisos que se arreglan solos: mañana se vuelve a pedir lo mismo. Si uno sale tres de cinco noches, la corrida agrega
 * `se_repite`, que sí avisa. Uno nuevo que nadie clasificó también.
 */
const PASAJEROS = ['satelite_incompleto', 'satelite_ilegible', 'capa_sin_respuesta', 'capas_a_medias', 'sumas_no_cuadran',
  'faltan_codigos', 'sin_dueno', 'filas_vacias'];

/** El documento publicado; `null` si la rama o el archivo todavía no existen. */
async function publicado(github, context) {
  try {
    const { data } = await github.rest.repos.getContent({
      ...context.repo, ref: RAMA, path: 'pluviometros.json', mediaType: { format: 'raw' },
    });
    return JSON.parse(Buffer.from(data).toString('utf8'));   // texto o bytes, según el tipo que declare GitHub
  } catch (e) {
    if (e.status === 404) return null;
    throw e;
  }
}

function atraso(doc, ahora) {
  if (!doc) return '';
  const horas = (ahora - Date.parse(doc.generadoEn)) / 36e5;
  if (horas <= MAX_HORAS) return '';
  return `La revisión publicada es del ${doc.generadoEn} (el límite es ${MAX_HORAS} horas). El SENAMHI borra cada día de lluvia a los 15 días.`;
}

function porMirar(doc) {
  const avisos = (doc?.avisos || []).filter((a) => !PASAJEROS.includes(a.split(':')[0]));
  if (!avisos.length) return '';
  const resto = avisos.length > 10 ? `\n- y ${avisos.length - 10} más, en \`pluviometros.json\`` : '';
  return `La revisión del ${doc.hasta} salió con avisos:\n\n${avisos.slice(0, 10).map(cita).join('\n')}${resto}`;
}

/**
 * Un aviso puede traer nombres de la fuente: va como código, sin nada que Markdown o GitHub interpreten. En la bitácora,
 * Actions todavía obedece `##[orden]` en medio de una línea. Tampoco puede traer la marca con que `watchdog.cjs` reconoce
 * sus issues: con ella, cerraría este.
 */
function cita(aviso) {
  return `- \`${aviso.replace(/[`\r\n]/g, ' ').replace(/##\[/g, '# #[').replace(/enso-fp:/gi, 'enso-fp ').slice(0, 300)}\``;
}

/** Los trabajos de la corrida que no terminaron bien. Vacío si quien llama es el vigilante. */
function caidos(env) {
  const malos = [['las pruebas', env.PRUEBAS], ['la revisión', env.REVISAR]].filter(([, r]) => r && r !== 'success');
  return malos.length ? `Falló la corrida ${env.CORRIDA}: ${malos.map(([q, r]) => `${q} (${r})`).join(' y ')}.` : '';
}

async function abierto(github, context) {
  const { data } = await github.rest.issues.listForRepo({ ...context.repo, state: 'open', labels: LABEL, per_page: 100 });
  return data.find((i) => (i.body || '').includes(MARCA));
}

async function avisa(github, context, porque) {
  const body = `${porque}\n\nQué hacer con cada aviso: docs/operaciones.md, «Control de estaciones». Las capas tal como llegaron están en los artefactos de la corrida.\n\n${MARCA}`;
  const previo = await abierto(github, context);
  if (!previo) {
    await github.rest.issues.create({ ...context.repo, title: '[datos] El control de estaciones necesita revisión', body, labels: [LABEL] });
  } else if (previo.body !== body) {
    await github.rest.issues.update({ ...context.repo, issue_number: previo.number, body });
  }
}

async function cierra(github, context) {
  const previo = await abierto(github, context);
  if (!previo) return;
  const cual = { ...context.repo, issue_number: previo.number };
  await github.rest.issues.createComment({ ...cual, body: 'La revisión volvió a salir completa y sin avisos. Se cierra automáticamente.' });
  await github.rest.issues.update({ ...cual, state: 'closed', state_reason: 'completed' });
}

async function run({ github, context, core, env = process.env, ahora = Date.now() }) {
  const doc = await publicado(github, context);
  const porque = [caidos(env), atraso(doc, ahora), porMirar(doc)].filter(Boolean).join('\n\n');
  core.info(`estaciones: ${porque || 'sin novedad'}`);
  if (porque) await avisa(github, context, porque);
  else if (env.REVISAR) await cierra(github, context);
}

module.exports = { run, MAX_HORAS, PASAJEROS };
