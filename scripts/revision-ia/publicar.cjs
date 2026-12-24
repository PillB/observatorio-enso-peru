// Revisión automática de PR, paso 4: publica el resultado en el PR.
//
// * Un comentario fijo por PR (se reconoce por MARCA y se actualiza en cada corrida) con el estado, el resumen, los
//   hallazgos que no caben en una línea del diff y los archivos que no se revisaron.
// * Una revisión con un comentario por hallazgo, en su línea. Siempre «COMMENT»: nunca aprueba ni pide cambios, así
//   que no cuenta para fusionar.
//
// GitHub rechaza la revisión entera (422) si un comentario apunta a una línea fuera del diff; por eso cada línea se
// comprueba contra el `patch` del archivo antes de enviarla.
'use strict';

const { MARCA } = require('./preparar.cjs');

const ROTULO = { critica: '🔴 Crítico', importante: '🟠 Importante', menor: '🟡 Menor' };

// Líneas de la versión nueva que GitHub deja comentar: las agregadas y las de contexto.
function lineasComentables(patch) {
  const lineas = new Set();
  let n = 0;
  for (const linea of (patch || '').split('\n')) {
    const trozo = /^@@ -\S+ \+(\d+)/.exec(linea);
    if (trozo) n = Number(trozo[1]);
    else if (/^[+ ]/.test(linea)) lineas.add(n++);
  }
  return lineas;
}

// El texto lo escribe un modelo que leyó un PR ajeno: sin avisar a nadie con @, sin imágenes, HTML ni «suggestion»
// (un clic en ella agrega código al PR). Dentro del código en Markdown nada de eso actúa y se deja tal cual.
const CODIGO = /(`{3,}[\s\S]*?`{3,}|`[^`\n]+`)/;
const neutro = (t) => t.replace(/@(?=\w)/g, '@\u200b').replace(/!\[/g, '[').replace(/<(?=[a-z!/])/gi, '&lt;');

function limpiar(t) {
  const sinSugerencias = t.replace(/(`{3,}|~{3,})[ \t]*suggestion/gi, '$1');
  return sinSugerencias.split(CODIGO).map((parte, i) => (i % 2 ? parte : neutro(parte))).join('');
}

const enCodigo = (ruta) => `\`${ruta.replace(/[`\n]/g, '')}\``;

const cuerpo = (h) => `${MARCA}\n**${ROTULO[h.gravedad]}: ${limpiar(h.titulo)}**\n\n${limpiar(h.explicacion)}`;

function repartir(hallazgos, archivos) {
  const comentables = new Map(archivos.map((a) => [a.filename, lineasComentables(a.patch)]));
  const enLinea = hallazgos.filter((h) => comentables.get(h.archivo)?.has(h.linea));
  return { enLinea, sueltos: hallazgos.filter((h) => !enLinea.includes(h)) };
}

const lista = (titulo, filas) => (filas.length ? `\n\n<details><summary>${titulo} (${filas.length})</summary>\n\n${filas.join('\n')}\n\n</details>` : '');

function conteo(hallazgos) {
  if (!hallazgos.length) return 'Sin hallazgos nuevos.';
  const partes = Object.keys(ROTULO).map((g) => [ROTULO[g], hallazgos.filter((h) => h.gravedad === g).length]).filter(([, n]) => n);
  return partes.map(([rotulo, n]) => `${rotulo}: ${n}`).join(' · ');
}

function comentarioFijo({ resultado, sueltos, omitidos, cabeza, corrida }) {
  const pie = `\n\n_Revisión automática con Claude del commit ${cabeza.slice(0, 7)} · [corrida](${corrida}). Puede equivocarse: `
    + 'si un hallazgo no aplica, responde por qué en su hilo. No aprueba ni bloquea el PR._';
  if (resultado.estado !== 'ok') {
    return `${MARCA}\n### Revisión automática\n\n**No se pudo revisar este PR.** ${limpiar(resultado.motivo)}${pie}`;
  }
  const detalle = sueltos.map((h) => `\n\n**${ROTULO[h.gravedad]}: ${limpiar(h.titulo)}** (${enCodigo(h.linea ? `${h.archivo}:${h.linea}` : h.archivo)})\n\n${limpiar(h.explicacion)}`).join('');
  const sinRevisar = [...omitidos, ...resultado.sin_revisar].map((s) => `- ${enCodigo(s.archivo)}: ${limpiar(s.motivo)}`);
  const recorte = resultado.descartados ? `\n\nHubo ${resultado.descartados} hallazgos más que no se muestran.` : '';
  return `${MARCA}\n### Revisión automática\n\n${limpiar(resultado.resumen)}\n\n**${conteo(resultado.hallazgos)}**`
    + `${detalle}${recorte}${lista('Archivos sin revisar por completo', sinRevisar)}${pie}`;
}

async function fijar({ github, context, numero, body }) {
  const comentarios = await github.paginate(github.rest.issues.listComments, { ...context.repo, issue_number: numero, per_page: 100 });
  const previo = comentarios.find((c) => c.user?.type === 'Bot' && c.body.startsWith(MARCA));
  if (previo) return github.rest.issues.updateComment({ ...context.repo, comment_id: previo.id, body });
  return github.rest.issues.createComment({ ...context.repo, issue_number: numero, body });
}

// Publica los comentarios en su línea. Devuelve false si GitHub los rechaza (422: el diff cambió mientras se revisaba):
// entonces van todos al comentario fijo, para que ningún hallazgo se pierda.
async function comentarEnLinea({ github, context, core, numero, cabeza, enLinea }) {
  if (!enLinea.length) return true;
  const comments = enLinea.map((h) => ({ path: h.archivo, line: h.linea, side: 'RIGHT', body: cuerpo(h) }));
  try {
    await github.rest.pulls.createReview({ ...context.repo, pull_number: numero, commit_id: cabeza, event: 'COMMENT', comments });
    return true;
  } catch (e) {
    if (e.status !== 422) throw e;
    core.warning(`GitHub rechazó los comentarios en línea (${e.message}); van en el comentario fijo.`);
    return false;
  }
}

const SIN_RESULTADO = '{"estado":"error","motivo":"El trabajo que revisa falló antes de dar un resultado; mira la corrida."}';

function leerEntorno(env) {
  return {
    numero: Number(env.PR),
    cabeza: env.CABEZA || 'desconocido',
    resultado: JSON.parse(env.RESULTADO || SIN_RESULTADO),
    omitidos: JSON.parse(env.OMITIDOS || '[]'),
    publicar: env.PUBLICAR === 'true',
  };
}

async function run({ github, context, core, env = process.env }) {
  const { numero, cabeza, resultado, omitidos, publicar } = leerEntorno(env);
  const hallazgos = resultado.hallazgos || [];
  const archivos = await github.paginate(github.rest.pulls.listFiles, { ...context.repo, pull_number: numero, per_page: 100 });
  const { enLinea, sueltos } = repartir(hallazgos, archivos);
  const corrida = `${context.serverUrl}/${context.repo.owner}/${context.repo.repo}/actions/runs/${context.runId}`;
  const fijo = (aparte) => comentarioFijo({ resultado, sueltos: aparte, omitidos, cabeza, corrida });
  const enTexto = enLinea.map((h) => `\n\n---\n${enCodigo(`${h.archivo}:${h.linea}`)}\n\n${cuerpo(h)}`).join('');
  await core.summary.addRaw(fijo(sueltos) + enTexto).write();
  if (publicar) {
    const enviados = await comentarEnLinea({ github, context, core, numero, cabeza, enLinea });
    await fijar({ github, context, numero, body: fijo(enviados ? sueltos : hallazgos) });
  }
  core.info(`${enLinea.length} en su línea, ${sueltos.length} en el comentario fijo, publicado: ${publicar}`);
  if (resultado.estado !== 'ok') core.setFailed(`No se pudo revisar el PR ${numero}: ${resultado.motivo}`);
}

module.exports = { run, lineasComentables, limpiar, repartir, comentarioFijo };
