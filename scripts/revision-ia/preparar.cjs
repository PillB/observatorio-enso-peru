// Revisión automática de PR, paso 1 (.github/workflows/revision-ia.yml): deja en `.revision/` lo que Claude va a leer.
//
// El código del PR nunca se descarga como archivos ni se ejecuta: se baja su historia de git, se calcula el diff y se
// escribe como texto numerado. Lo que no se incluye (copias de fuentes, archivos generados, binarios, diffs enormes)
// queda en `omitidos` con su motivo, y el comentario del PR lo dice: un archivo sin revisar no pasa por revisado.
'use strict';

const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');

const MARCA = '<!-- revision-ia -->';
const MAX_LINEAS = 3000;
const CONTEXTO = 12;
const OMITIR = [
  [/^python\/tests\/fixtures\//, 'copia capturada de una fuente'],
  [/^public\/data\//, 'publicación generada por el pipeline'],
  [/^n8n\/dist\//, 'generado por n8n/build.mjs'],
  [/^docs\/arquitectura[^/]*\.(svg|json|md)$/, 'generado por tools.architecture'],
  [/^config\/complexity-baseline\.json$/, 'generado por tools.complexity'],
  [/\.svg$/, 'imagen'],
];

const gitEn = (dir) => (...args) => execFileSync('git', args, { cwd: dir, encoding: 'utf8', maxBuffer: 256 * 1024 * 1024 });

// `git diff --name-status -z` → [{ estado, ruta, antes }]. Con -z las rutas llegan sin comillas ni escapes.
function archivos(salida) {
  const partes = salida.split('\0').filter(Boolean);
  const lista = [];
  while (partes.length) {
    const estado = partes.shift()[0];
    const antes = 'RC'.includes(estado) ? partes.shift() : null;
    lista.push({ estado, ruta: partes.shift(), antes });
  }
  return lista;
}

// Antepone a cada línea su número en la versión nueva: el modelo copia el número en vez de contarlo.
function numerar(diff) {
  let n = null;
  return diff.replace(/\n$/, '').split('\n').map((linea) => {
    const trozo = /^@@ -\S+ \+(\d+)/.exec(linea);
    if (trozo) { n = Number(trozo[1]); return linea; }
    if (n === null || linea.startsWith('\\')) return linea;
    if (linea.startsWith('-')) return `      ${linea}`;
    return `${String(n++).padStart(5)} ${linea}`;
  });
}

const motivoDeOmitir = (ruta) => (OMITIR.find(([patron]) => patron.test(ruta)) || [])[1];

// Diff numerado de un archivo, o el motivo por el que no se incluye.
function leerDiff(git, desde, hasta, { ruta, antes }) {
  const motivo = motivoDeOmitir(ruta);
  if (motivo) return { motivo };
  const rutas = antes ? [antes, ruta] : [ruta];
  const diff = git('diff', '--no-ext-diff', '--no-textconv', '--no-color', '-M', `-U${CONTEXTO}`, desde, hasta, '--',
    ...rutas.map((r) => `:(literal)${r}`));
  if (/^Binary files /m.test(diff)) return { motivo: 'binario' };
  const lineas = numerar(diff);
  if (lineas.length <= MAX_LINEAS) return { lineas };
  return { lineas: lineas.slice(0, MAX_LINEAS), motivo: `solo las primeras ${MAX_LINEAS} de ${lineas.length} líneas del diff` };
}

// Hilos de revisión que ya tiene el PR, de esta revisión o de una persona, con sus respuestas: para no repetirlos.
function previos(comentarios) {
  return comentarios.filter((c) => !c.in_reply_to_id).map((c) => ({
    archivo: c.path,
    linea: c.line ?? c.original_line,
    autor: c.user?.login,
    comentario: c.body.replace(MARCA, '').trim(),
    respuestas: comentarios.filter((r) => r.in_reply_to_id === c.id).map((r) => ({ autor: r.user?.login, texto: r.body })),
  }));
}

function escribirDiffs(git, desde, hasta, destino) {
  const lista = archivos(git('diff', '--name-status', '-z', '-M', desde, hasta));
  return lista.map((archivo, i) => {
    const { lineas, motivo } = leerDiff(git, desde, hasta, archivo);
    const nombre = `${String(i + 1).padStart(3, '0')}-${path.basename(archivo.ruta).replace(/[^\w.-]/g, '_').slice(0, 80)}.diff`;
    if (lineas) fs.writeFileSync(path.join(destino, 'diffs', nombre), `${lineas.join('\n')}\n`);
    return { archivo: archivo.ruta, estado: archivo.estado, diff: lineas ? `.revision/diffs/${nombre}` : null, motivo: motivo || null };
  });
}

async function run({ github, context, core, dir = process.cwd(), git = gitEn(dir) }) {
  const numero = Number(process.env.PR);
  const { data: pr } = await github.rest.pulls.get({ ...context.repo, pull_number: numero });
  const comentarios = await github.paginate(github.rest.pulls.listReviewComments, { ...context.repo, pull_number: numero, per_page: 100 });
  // refs/pull/N/head existe en este repositorio también cuando el PR viene de un fork.
  git('fetch', '--quiet', '--no-tags', 'origin', `refs/pull/${numero}/head`, pr.base.sha);
  const hasta = git('rev-parse', 'FETCH_HEAD').trim();
  const desde = git('merge-base', pr.base.sha, hasta).trim();
  const destino = path.join(dir, '.revision');
  fs.rmSync(destino, { recursive: true, force: true });
  fs.mkdirSync(path.join(destino, 'diffs'), { recursive: true });
  const lista = escribirDiffs(git, desde, hasta, destino);
  const guardar = (nombre, dato) => fs.writeFileSync(path.join(destino, nombre), `${JSON.stringify(dato, null, 1)}\n`);
  guardar('indice.json', { numero, titulo: pr.title, descripcion: pr.body || '', autor: pr.user.login, archivos: lista });
  guardar('previos.json', previos(comentarios));
  core.setOutput('cabeza', hasta);
  core.setOutput('omitidos', JSON.stringify(lista.filter((a) => a.motivo).map((a) => ({ archivo: a.archivo, motivo: a.motivo })).slice(0, 100)));
  core.info(`PR ${numero}: ${lista.length} archivos, ${lista.filter((a) => a.diff).length} con diff, ${desde.slice(0, 7)}..${hasta.slice(0, 7)}`);
}

module.exports = { run, archivos, numerar, previos, MARCA, MAX_LINEAS };
