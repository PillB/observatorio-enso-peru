// Vigilancia de la lista de dengue por distrito. La corren tablero-dengue.yml, en un trabajo aparte que sale aunque lo demás
// falle, y watchdog.yml cada 6 horas (ve que tablero-dengue.yml dejó de correr).
//
// Lee el resumen que está de verdad en la rama data-dengue, no el que la corrida acaba de armar: si no se pudo subir, no cuenta.
// Abre el issue enso-fp:tablero-dengue si la corrida falló por algo que no es la fuente (``fallo``), si no hay resumen, si su
// corte tiene más de MAX_DIAS días (la sala del CDC no se actualiza los fines de semana ni los feriados), si trae un aviso que
// pide que alguien haga algo o si el sitio sigue mostrando una lista más vieja. Lo cierra tablero-dengue.yml, que es quien sabe
// que todo salió bien; el vigilante de cada 6 horas solo abre.
//
// Las pruebas (python/tests/js/dengue-vigila.test.mjs) le pasan un `github` y un `fetch` de mentira.
'use strict';

const LABEL = 'incidente-datos';
const MARCA = '<!-- enso-fp:tablero-dengue -->';
const RAMA = 'data-dengue';
const MAX_DIAS = 7;
const MAX_HORAS_SITIO = 36;
/** Avisos que no se arreglan solos con la corrida siguiente. */
const PIDEN = ['den-salto', 'den-cambio-grande', 'den-anio-sin-cerrar', 'den-peor-que-el-mapa', 'den-fuera-de-rango', 'den-modelo-viejo', 'den-sin-codigo'];

/** El resumen de la rama; null si no existe o está dañado. Otro error no es eso: se deja pasar y la corrida falla. */
async function publicado(github, context) {
  try {
    const { data } = await github.rest.repos.getContent({ ...context.repo, path: 'publico/resumen.json', ref: RAMA, mediaType: { format: 'raw' } });
    return JSON.parse(data);
  } catch (e) {
    if (e.status === 404 || e instanceof SyntaxError) return null;
    throw e;
  }
}

/** De cuándo es la lista que muestra el sitio, o null si ahí no está. Si el sitio no responde, undefined: eso lo ve otro vigilante. */
async function delSitio(fetch, sitio) {
  try {
    const r = await fetch(`${sitio.replace(/\/?$/, '/')}tablero/dengue/resumen.json`, { headers: { 'Cache-Control': 'no-cache' } });
    if (r.status === 404) return null;
    return r.ok ? (await r.json()).generadoEn : undefined;
  } catch { return undefined; }
}

/** El sitio recoge la lista dos veces al día. Si la suya tiene más de MAX_HORAS_SITIO y la rama ya tenía otra, dejó de recogerla. */
async function copia({ github, context, fetch, sitio, resumen, ahora }) {
  const visto = sitio ? await delSitio(fetch, sitio) : undefined;
  if (visto === undefined || visto >= resumen.generadoEn) return [];
  const limite = ahora - MAX_HORAS_SITIO * 36e5;
  // Sin copia no se sabe desde cuándo falta: cuenta desde la primera lista de la rama.
  const viejo = visto === null
    ? (await github.rest.repos.listCommits({ ...context.repo, sha: RAMA, until: new Date(limite).toISOString(), per_page: 1 })).data.length > 0
    : Date.parse(visto) < limite;
  return viejo ? [`El sitio ${visto === null ? 'no tiene la lista' : `muestra la lista del ${visto}`}, aunque la rama ${RAMA} tiene la del corte del ${resumen.corte}: mire el paso «Fetch the dengue lists» de observatory.yml.`] : [];
}

function atraso(resumen, ahora) {
  const dias = Math.floor((ahora - Date.parse(`${resumen.corte}T00:00:00-05:00`)) / 864e5);
  // Con una fecha ilegible, `dias` no es un número: también se avisa.
  return dias <= MAX_DIAS ? [] : [`La lista de dengue por distrito es del corte del ${resumen.corte}, hace ${dias} días (el límite es ${MAX_DIAS}).`];
}

/** Por qué hay que avisar, sin mirar el sitio; [] si todo está bien. */
function motivos(resumen, fallo, ahora) {
  const roto = fallo ? [`La última corrida de \`tablero-dengue.yml\` falló en «${fallo}», y no por la fuente.`] : [];
  if (!resumen) return [...roto, 'No hay ninguna lista guardada: `tablero-dengue.yml` todavía no terminó bien ninguna vez.'];
  const piden = (resumen.avisos || []).filter((a) => PIDEN.includes(a.codigo)).map((a) => `\`${a.codigo}\`: ${a.texto}`);
  return [...roto, ...atraso(resumen, ahora), ...piden];
}

async function abierto(github, context) {
  const { data } = await github.rest.issues.listForRepo({ ...context.repo, state: 'open', labels: LABEL, per_page: 100 });
  return data.find((i) => (i.body || '').includes(MARCA));
}

async function cierra(github, context, issue) {
  const cual = { ...context.repo, issue_number: issue.number };
  await github.rest.issues.createComment({ ...cual, body: 'La lista volvió a estar al día. Se cierra automáticamente.' });
  await github.rest.issues.update({ ...cual, state: 'closed', state_reason: 'completed' });
}

async function abre(github, context, porque) {
  const body = `${porque}\n\nQué hacer: «Dengue por distrito» en docs/operaciones.md. Mientras tanto la página muestra la última lista buena, con su fecha.\n\n${MARCA}`;
  await github.rest.issues.create({ ...context.repo, title: '[datos] La lista de dengue por distrito necesita revisión', body, labels: [LABEL] });
}

/** Lo que se encontró, en un texto; '' si todo está bien. */
async function revisa(o, resumen) {
  const delSitioViejo = resumen ? await copia({ ...o, resumen }) : [];
  return [...motivos(resumen, o.fallo, o.ahora), ...delSitioViejo].join('\n\n');
}

const DE_SIEMPRE = { fallo: '', soloAbre: false, sitio: '', fetch: globalThis.fetch };

/** ``soloAbre``: el vigilante de cada 6 horas no sabe si la corrida falló, así que no cierra; y antes de la primera lista calla. */
async function run(opciones) {
  const o = { ...DE_SIEMPRE, ahora: Date.now(), ...opciones }, { github, context, core } = o;
  const resumen = await publicado(github, context);
  if (o.soloAbre && !resumen) { core.info('dengue: todavía no hay ninguna lista.'); return; }
  const porque = await revisa(o, resumen);
  core.info(porque || 'La lista de dengue está al día.');
  const previo = await abierto(github, context);
  if (porque && !previo) await abre(github, context, porque);
  if (!porque && previo && !o.soloAbre) await cierra(github, context, previo);
}

module.exports = { run };
