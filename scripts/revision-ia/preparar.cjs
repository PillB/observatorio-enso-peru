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
const MAX_LARGO = 20000;
const MAX_OMITIDOS = 100;
const CONTEXTO = 12;
const OMITIR = [
  [/^python\/tests\/fixtures\//, 'copia capturada de una fuente'],
  [/^public\/data\//, 'publicación generada por el pipeline'],
  [/^n8n\/dist\//, 'generado por n8n/build.mjs'],
  [/^public\/arquitectura\.html$/, 'generado por tools.architecture'],
  [/^public\/assets\/historico\//, 'generado por tools.build_historico'],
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

// Recorta lo que Claude no podría leer entero: un diff de miles de líneas, o un JSON de megabytes en una sola línea.
function recortar(lineas) {
  const motivos = [];
  if (lineas.length > MAX_LINEAS) motivos.push(`solo las primeras ${MAX_LINEAS} de ${lineas.length} líneas del diff`);
  if (lineas.some((l) => l.length > MAX_LARGO)) motivos.push(`tiene líneas de más de ${MAX_LARGO} caracteres, recortadas`);
  return { lineas: lineas.slice(0, MAX_LINEAS).map((l) => l.slice(0, MAX_LARGO)), motivo: motivos.join('; ') || null };
}

// Diff numerado de un archivo, o el motivo por el que no se incluye. Un archivo movido desde fuera de las carpetas
// omitidas sí se incluye: si no, mover código a python/tests/fixtures/ escondería que se borró.
function leerDiff(git, desde, hasta, { ruta, antes }) {
  const rutas = antes ? [antes, ruta] : [ruta];
  if (rutas.every(motivoDeOmitir)) return { motivo: motivoDeOmitir(ruta), porCarpeta: true };
  const diff = git('diff', '--no-ext-diff', '--no-textconv', '--no-color', '-M', `-U${CONTEXTO}`, desde, hasta, '--',
    ...rutas.map((r) => `:(literal)${r}`));
  // Pasa con un nombre que no es UTF-8 válido: git no encuentra la ruta que se le devuelve.
  if (!diff) return { motivo: 'git no devolvió su diff; revisa el nombre del archivo' };
  const lineas = numerar(diff);
  // Una línea del archivo nunca empieza así: lleva antes su número o su signo.
  return lineas.some((l) => l.startsWith('Binary files ')) ? { motivo: 'binario' } : recortar(lineas);
}

// Hilos de revisión que ya tiene el PR, de esta revisión o de una persona, con sus respuestas: para no repetirlos.
function previos(comentarios) {
  return comentarios.filter((c) => !c.in_reply_to_id).map((c) => ({
    archivo: c.path,
    linea: c.line ?? c.original_line,
    autor: c.user?.login,
    permiso: c.author_association,
    comentario: c.body.replace(MARCA, '').trim(),
    respuestas: comentarios.filter((r) => r.in_reply_to_id === c.id).map((r) => ({ autor: r.user?.login, permiso: r.author_association, texto: r.body })),
  }));
}

// Lo que el comentario del PR dirá que no se revisó. Los de una carpeta omitida van en una sola fila con su cantidad (hay
// PR con cientos de copias de fuentes); los demás, uno por uno, y si no caben se dice cuántos faltan.
function resumirOmitidos(lista) {
  const grupos = new Map();
  const sueltos = [];
  for (const { archivo, motivo, porCarpeta } of lista.filter((a) => a.motivo)) {
    if (porCarpeta) grupos.set(motivo, [...(grupos.get(motivo) || []), archivo]);
    else sueltos.push({ archivo: archivo.slice(0, 200), motivo });
  }
  const filas = [...grupos].map(([motivo, rutas]) => ({
    archivo: rutas[0].slice(0, 200), motivo: rutas.length > 1 ? `${motivo} (y ${rutas.length - 1} más)` : motivo,
  }));
  return acotar([...sueltos, ...filas], MAX_OMITIDOS);
}

const acotar = (filas, max) => (filas.length <= max ? filas
  : [...filas.slice(0, max), { archivo: `${filas.length - max} archivos más`, motivo: 'no caben en este comentario' }]);

// El comentario fijo de la revisión anterior: trae los hallazgos que no tienen hilo propio.
const comentarioAnterior = (comentarios) => comentarios.find((c) => c.user?.type === 'Bot' && c.body.startsWith(MARCA));

function escribirDiffs(git, desde, hasta, destino) {
  const lista = archivos(git('diff', '--name-status', '-z', '-M', desde, hasta));
  return lista.map((archivo, i) => {
    const { lineas, motivo, porCarpeta } = leerDiff(git, desde, hasta, archivo);
    const nombre = `${String(i + 1).padStart(3, '0')}-${path.basename(archivo.ruta).replace(/[^\w.-]/g, '_').slice(0, 80)}.diff`;
    if (lineas) fs.writeFileSync(path.join(destino, 'diffs', nombre), `${lineas.join('\n')}\n`);
    return {
      archivo: archivo.ruta, antes: archivo.antes, estado: archivo.estado, diff: lineas ? `.revision/diffs/${nombre}` : null, motivo: motivo || null, porCarpeta,
    };
  });
}

async function run({ github, context, core, dir = process.cwd(), git = gitEn(dir) }) {
  const numero = Number(process.env.PR);
  const { data: pr } = await github.rest.pulls.get({ ...context.repo, pull_number: numero });
  const hilos = await github.paginate(github.rest.pulls.listReviewComments, { ...context.repo, pull_number: numero, per_page: 100 });
  const generales = await github.paginate(github.rest.issues.listComments, { ...context.repo, issue_number: numero, per_page: 100 });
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
  guardar('previos.json', { hilos: previos(hilos), comentario_fijo: comentarioAnterior(generales)?.body || null });
  core.setOutput('cabeza', hasta);
  core.setOutput('base', pr.base.ref);
  core.setOutput('omitidos', JSON.stringify(resumirOmitidos(lista)));
  core.info(`PR ${numero}: ${lista.length} archivos, ${lista.filter((a) => a.diff).length} con diff, ${desde.slice(0, 7)}..${hasta.slice(0, 7)}`);
}

module.exports = { run, archivos, numerar, previos, acotar, comentarioAnterior, MARCA, MAX_LINEAS, MAX_LARGO, MAX_OMITIDOS };
