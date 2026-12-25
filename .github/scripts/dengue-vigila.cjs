// Vigilancia de la lista de dengue por distrito (.github/workflows/tablero-dengue.yml, con actions/github-script).
//
// Lee el resumen que dejó la última corrida buena. Abre el issue enso-fp:tablero-dengue si no hay resumen, si su corte tiene
// más de MAX_DIAS días (la sala del CDC no se actualiza los fines de semana ni los feriados) o si trae un aviso que pide que
// alguien haga algo. Lo cierra cuando ya no pasa. El motivo es siempre el mismo texto que ve quien abre la página.
//
// Las pruebas (python/tests/js/dengue-vigila.test.mjs) le pasan un `github` de mentira.
'use strict';

const fs = require('node:fs');

const LABEL = 'incidente-datos';
const MARCA = '<!-- enso-fp:tablero-dengue -->';
const MAX_DIAS = 7;
/** Avisos que no se arreglan solos con la corrida siguiente. */
const PIDEN = ['den-peor-que-el-mapa', 'den-fuera-de-rango', 'den-modelo-viejo', 'den-sin-codigo'];

function lee(ruta) {
  try { return JSON.parse(fs.readFileSync(ruta, 'utf8')); } catch { return null; }
}

/** Por qué hay que avisar, o '' si todo está bien. */
function motivo(resumen, ahora) {
  if (!resumen) return 'No hay ninguna lista guardada: `tablero-dengue.yml` todavía no terminó bien ninguna vez.';
  const dias = Math.floor((ahora - Date.parse(`${resumen.corte}T00:00:00-05:00`)) / 864e5);
  // Con una fecha ilegible, `dias` no es un número: también se avisa.
  const viejo = !(dias <= MAX_DIAS) ? [`La lista de dengue por distrito es del corte del ${resumen.corte}, hace ${dias} días (el límite es ${MAX_DIAS}).`] : [];
  return [...viejo, ...(resumen.avisos || []).filter((a) => PIDEN.includes(a.codigo)).map((a) => `\`${a.codigo}\`: ${a.texto}`)].join('\n\n');
}

async function abierto(github, context) {
  const { data } = await github.rest.issues.listForRepo({ ...context.repo, state: 'open', labels: LABEL, per_page: 100 });
  return data.find((i) => (i.body || '').includes(MARCA));
}

async function run({ github, context, core, ruta, ahora = Date.now() }) {
  const porque = motivo(lee(ruta), ahora);
  core.info(porque || 'La lista de dengue está al día.');
  const previo = await abierto(github, context);
  if (porque && !previo) {
    const body = `${porque}\n\nQué hacer: «Dengue por distrito» en docs/operaciones.md. Mientras tanto la página muestra la última lista buena, con su fecha.\n\n${MARCA}`;
    await github.rest.issues.create({ ...context.repo, title: '[datos] La lista de dengue por distrito necesita revisión', body, labels: [LABEL] });
  }
  if (!porque && previo) {
    const cual = { ...context.repo, issue_number: previo.number };
    await github.rest.issues.createComment({ ...cual, body: 'La lista volvió a estar al día. Se cierra automáticamente.' });
    await github.rest.issues.update({ ...cual, state: 'closed', state_reason: 'completed' });
  }
}

module.exports = { run, motivo, MAX_DIAS };
