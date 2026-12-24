// Revisión automática de PR, paso 3: convierte la salida de `claude -p --output-format json` en el resultado que se
// publica. Una corrida que no terminó bien es un error con su motivo, nunca «sin hallazgos» (AGENT.md, sección 7).
'use strict';

const fs = require('node:fs');
const { acotar, MAX_OMITIDOS } = require('./preparar.cjs');

const MAX_HALLAZGOS = 10;
const GRAVEDADES = ['critica', 'importante', 'menor'];
const SECRETO = /\b(sk-ant-[\w-]{8,}|gh[a-z]_\w{16,}|github_pat_\w{16,})/g;

const texto = (valor, max) => {
  const t = String(valor ?? '').replace(SECRETO, '[secreto oculto]').trim();
  return t.length > max ? `${t.slice(0, max - 1)}…` : t;
};

const error = (motivo) => ({ estado: 'error', motivo: texto(motivo, 400) });

function hallazgo(h) {
  const linea = Number(h?.linea);
  return {
    archivo: texto(h?.archivo, 300).replace(/^\.?\//, ''),
    linea: Number.isInteger(linea) && linea > 0 ? linea : null,
    gravedad: GRAVEDADES.includes(h?.gravedad) ? h.gravedad : 'importante',
    titulo: texto(h?.titulo, 200),
    explicacion: texto(h?.explicacion, 1800),
  };
}

function leerJson(crudo) {
  try { return JSON.parse(crudo); } catch { return null; }
}

// `crudo`: lo que escribió Claude Code; `codigo`: con qué salió; `errores`: su stderr.
function interpretar(crudo, codigo, errores = '') {
  const salida = leerJson(crudo);
  if (!salida) return error(`Claude Code salió con ${codigo} y sin un resultado legible. ${errores.trim().slice(-250)}`);
  if (salida.is_error || !salida.structured_output) {
    return error(`Claude Code terminó en «${salida.subtype || 'sin tipo'}» sin una revisión. ${salida.result || ''}`);
  }
  const { resumen, hallazgos = [], sin_revisar: sinRevisar = [] } = salida.structured_output;
  const orden = (h) => GRAVEDADES.indexOf(h.gravedad);
  const todos = hallazgos.map(hallazgo).filter((h) => h.titulo).sort((a, b) => orden(a) - orden(b));
  return {
    estado: 'ok',
    resumen: texto(resumen, 1200),
    hallazgos: todos.slice(0, MAX_HALLAZGOS),
    descartados: Math.max(0, todos.length - MAX_HALLAZGOS),
    sin_revisar: acotar(sinRevisar.map((s) => ({ archivo: texto(s?.archivo, 200), motivo: texto(s?.motivo, 200) })), MAX_OMITIDOS),
  };
}

function run({ core, env = process.env }) {
  const leer = (ruta) => { try { return fs.readFileSync(ruta, 'utf8'); } catch { return ''; } };
  const r = env.HAY_TOKEN === 'true'
    ? interpretar(leer(env.SALIDA), env.CODIGO, leer(env.ERRORES))
    : error('Falta el secreto CLAUDE_CODE_OAUTH_TOKEN en el entorno «revision-ia» (docs/revision-ia.md).');
  core.setOutput('resultado', JSON.stringify(r));
  // En rojo, para que «Re-run failed jobs» vuelva a preguntarle a Claude y no publique otra vez el mismo error.
  if (r.estado === 'ok') core.info(`${r.hallazgos.length} hallazgos`);
  else core.setFailed(`Sin revisión: ${r.motivo}`);
}

module.exports = { run, interpretar, MAX_HALLAZGOS };
