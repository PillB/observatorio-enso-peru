// Vigilancia de la lista de dengue por distrito. La corren tablero-dengue.yml, en un trabajo aparte que sale aunque lo demás
// falle, y watchdog.yml cada 6 horas (ve que tablero-dengue.yml dejó de correr).
//
// Lee el resumen que está de verdad en la rama data-dengue, no el que la corrida acaba de armar: si no se pudo subir, no cuenta.
// Abre el issue enso-fp:tablero-dengue si la corrida falló por algo que no es la fuente (``fallo``), si no hay resumen, si su
// corte tiene más de MAX_DIAS días (la sala del CDC no se actualiza los fines de semana ni los feriados), si trae un aviso que
// pide que alguien haga algo o si el sitio sigue mostrando una lista más vieja. Si ya está abierto y aparece otro motivo, lo
// comenta. Lo cierra solo una corrida de tablero-dengue.yml que terminó bien (``bien``): con la fuente caída no se sabe si lo que
// se avisó ya está arreglado, y el vigilante de cada 6 horas tampoco lo sabe.
//
// Las pruebas (python/tests/js/dengue-vigila.test.mjs) le pasan un `github` y un `fetch` de mentira.
'use strict';

const LABEL = 'incidente-datos';
const MARCA = '<!-- enso-fp:tablero-dengue -->';
const RAMA = 'data-dengue';
const RESUMEN = 'publico/resumen.json';
const MAX_DIAS = 7;
const MAX_HORAS_SITIO = 36;
/** La lista se guarda en la rama minutos después de armarse: con este margen, la que ya tiene el sitio no cuenta como otra. */
const MARGEN = 36e5;
/** Avisos que no se arreglan solos con la corrida siguiente. */
const PIDEN = ['den-pais-salta', 'den-salto', 'den-borrado', 'den-doble', 'den-cambio-grande', 'den-anio-sin-cerrar', 'den-peor-que-el-mapa', 'den-fuera-de-rango',
  'den-modelo-viejo', 'den-proyeccion-fuera', 'den-proyeccion-vieja', 'den-sin-codigo'];

/** El resumen de la rama; null si no existe o está dañado. Otro error no es eso: se deja pasar y la corrida falla. */
async function publicado(github, context) {
  try {
    const { data } = await github.rest.repos.getContent({ ...context.repo, path: RESUMEN, ref: RAMA, mediaType: { format: 'raw' } });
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

/** El sitio recoge la lista dos veces al día. Si en la rama hay otra más nueva desde hace más de MAX_HORAS_SITIO, dejó de
 * recogerla. No basta con que la del sitio sea vieja: tras tres días con la fuente caída, la rama se acaba de poner al día. */
async function copia({ github, context, fetch, sitio, resumen, ahora }) {
  const visto = sitio ? await delSitio(fetch, sitio) : undefined;
  if (visto === undefined || visto >= resumen.generadoEn) return [];
  const desde = visto === null ? {} : { since: new Date(Date.parse(visto) + MARGEN).toISOString() };
  const hasta = new Date(ahora - MAX_HORAS_SITIO * 36e5).toISOString();
  const { data } = await github.rest.repos.listCommits({ ...context.repo, sha: RAMA, path: RESUMEN, ...desde, until: hasta, per_page: 1 });
  return data.length ? [`El sitio ${visto === null ? 'no tiene la lista' : `muestra la lista del ${visto}`}, aunque la rama ${RAMA} tiene la del corte del ${resumen.corte}: mire el paso «Fetch the dengue lists» de observatory.yml.`] : [];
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

/** El mismo motivo cambia de días o de porcentaje de una corrida a otra: se compara sin las cifras. La fecha de un corte (31/12/2026)
 * sí cuenta: el mismo distrito que cambia otra vez es otro motivo. */
const sinCifras = (texto) => texto.replace(/\d\d\/\d\d\/\d{4}|\d+/g, (n) => (n.includes('/') ? n : '#'));

/** Los motivos que el issue abierto todavía no dice: se comentan, para que le lleguen a quien lo sigue, y quedan en su texto. */
async function agrega(github, context, issue, porque) {
  const nuevos = porque.filter((m) => !sinCifras(issue.body).includes(sinCifras(m))).join('\n\n');
  if (!nuevos) return;
  const cual = { ...context.repo, issue_number: issue.number };
  await github.rest.issues.createComment({ ...cual, body: `Apareció otro motivo:\n\n${nuevos}` });
  await github.rest.issues.update({ ...cual, body: `${nuevos}\n\n${issue.body}` });
}

/** Todo lo que se encontró; [] si todo está bien. */
async function revisa(o, resumen) {
  const delSitioViejo = resumen ? await copia({ ...o, resumen }) : [];
  return [...motivos(resumen, o.fallo, o.ahora), ...delSitioViejo];
}

async function anota({ github, context, bien }, porque) {
  const previo = await abierto(github, context);
  if (porque.length) await (previo ? agrega(github, context, previo, porque) : abre(github, context, porque.join('\n\n')));
  else if (previo && bien) await cierra(github, context, previo);
}

const DE_SIEMPRE = { fallo: '', bien: false, esperaLaPrimera: false, sitio: '', fetch: globalThis.fetch };

/** ``bien``: la corrida terminó y guardó su lista. ``esperaLaPrimera``: el vigilante de cada 6 horas calla hasta que haya una. */
async function run(opciones) {
  const o = { ...DE_SIEMPRE, ahora: Date.now(), ...opciones };
  const resumen = await publicado(o.github, o.context);
  if (o.esperaLaPrimera && !resumen) { o.core.info('dengue: todavía no hay ninguna lista.'); return; }
  const porque = await revisa(o, resumen);
  o.core.info(porque.join('\n\n') || 'La lista de dengue está al día.');
  await anota(o, porque);
}

module.exports = { run };
