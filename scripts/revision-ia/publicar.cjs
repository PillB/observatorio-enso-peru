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

const { MARCA, MAX_OMITIDOS, acotar, comentarioAnterior } = require('./preparar.cjs');

// GitHub rechaza un comentario de más de 65 536 caracteres.
const MAX_COMENTARIO = 60000;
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

// El texto lo escribe un modelo que leyó un PR ajeno: sin avisar a nadie con @, sin imágenes, HTML, tablas ni bloques de
// código (un «suggestion» agrega código al PR con un clic). Lo único que conserva su formato de código es lo que va
// `entre comillas invertidas simples` en una línea; las demás comillas invertidas se escriben como entidad, para que
// GitHub no pueda leer como código algo distinto de lo que aquí se dejó sin limpiar, ni al revés. Dentro de una
// dirección web tampoco cuenta: GitHub se lleva la comilla como parte del enlace.
const CODIGO = /(?<![\\`]|(?:\/\/|www\.)\S*)(`[^`\n]+`)(?!`)/;
const REGLAS = [
  [/<(https?:\/\/[^>\s]+)>/g, '$1'],
  [/&(?=#|\w+;)/g, '&amp;'],
  [/\\?`/g, '&#96;'],
  [/\|/g, '&#124;'],
  [/~(?=~~)/g, '&#126;'],
  [/@(?=\w)/g, '@\u200b'],
  [/!(?=\[)/g, '!\u200b'],
  [/<(?=[a-z!/?])/gi, '&lt;'],
];
const neutro = (t) => REGLAS.reduce((texto, [patron, cambio]) => texto.replace(patron, cambio), t);
const limpiar = (t) => t.replace(/\r\n?|[\u2028\u2029]/g, '\n').split(CODIGO).map((parte, i) => (i % 2 ? parte : neutro(parte))).join('');

const enCodigo = (ruta) => `\`${ruta.replace(/[`\p{Cc}\u2028\u2029]/gu, '')}\``;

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

// Los archivos sin revisar que contó el programa y los que dijo el modelo, sin repetir.
function sinRevisar(omitidos, delModelo) {
  const vistos = new Set(omitidos.map((o) => o.archivo));
  return acotar([...omitidos, ...delModelo.filter((s) => !vistos.has(s.archivo))], MAX_OMITIDOS)
    .map((s) => `- ${enCodigo(s.archivo)}: ${limpiar(s.motivo)}`);
}

const revisado = (cabeza, base) => (cabeza ? ` del commit ${cabeza.slice(0, 7)}${base ? ` contra ${enCodigo(base)}` : ''}` : '');

const cortar = (t) => (t.length > MAX_COMENTARIO ? `${t.slice(0, MAX_COMENTARIO)}\n\n…El comentario no cabía entero; el resto está en la corrida.` : t);

function comentarioFijo({ resultado, sueltos, omitidos, cabeza, base, anteriores, corrida }) {
  const pie = `\n\n_Revisión automática con Claude${revisado(cabeza, base)} · [corrida](${corrida}). Puede equivocarse: `
    + 'si un hallazgo no aplica, responde por qué en su hilo. No aprueba ni bloquea el PR._';
  if (resultado.estado !== 'ok') {
    return `${MARCA}\n### Revisión automática\n\n**No se pudo revisar este PR.** ${limpiar(resultado.motivo)}${pie}`;
  }
  const detalle = sueltos.map((h) => `\n\n**${ROTULO[h.gravedad]}: ${limpiar(h.titulo)}** (${enCodigo(h.linea ? `${h.archivo}:${h.linea}` : h.archivo)})\n\n${limpiar(h.explicacion)}`).join('');
  const recorte = resultado.descartados ? `\n\nHubo ${resultado.descartados} hallazgos más que no se muestran.` : '';
  const previos = anteriores ? `\n\nAdemás, revisiones anteriores dejaron ${anteriores} comentarios en su línea; los que nadie resolvió siguen abiertos.` : '';
  return cortar(`${MARCA}\n### Revisión automática\n\n${limpiar(resultado.resumen)}\n\n**${conteo(resultado.hallazgos)}**${previos}`
    + `${detalle}${recorte}${lista('Archivos sin revisar por completo', sinRevisar(omitidos, resultado.sin_revisar))}`) + pie;
}

async function fijar({ github, context, numero, body }) {
  const comentarios = await github.paginate(github.rest.issues.listComments, { ...context.repo, issue_number: numero, per_page: 100 });
  const previo = comentarioAnterior(comentarios);
  if (previo) return github.rest.issues.updateComment({ ...context.repo, comment_id: previo.id, body });
  return github.rest.issues.createComment({ ...context.repo, issue_number: numero, body });
}

// Publica los comentarios en su línea y devuelve el error, si lo hubo. Entonces los hallazgos van todos al comentario
// fijo, para que ninguno se pierda. Un 422 no es una falla: el diff cambió mientras se revisaba.
async function comentarEnLinea({ github, context, core, numero, cabeza, enLinea }) {
  if (!enLinea.length) return null;
  const comments = enLinea.map((h) => ({ path: h.archivo, line: h.linea, side: 'RIGHT', body: cuerpo(h) }));
  try {
    await github.rest.pulls.createReview({ ...context.repo, pull_number: numero, commit_id: cabeza, event: 'COMMENT', comments });
    return null;
  } catch (e) {
    const avisar = e.status === 422 ? core.warning : core.setFailed;
    avisar(`GitHub rechazó los comentarios en línea (${e.message}); van en el comentario fijo.`);
    return e;
  }
}

const contarAnteriores = (hilos) => hilos.filter((c) => !c.in_reply_to_id && c.user?.type === 'Bot' && c.body.startsWith(MARCA)).length;

const SIN_RESULTADO = '{"estado":"error","motivo":"El trabajo que revisa falló antes de dar un resultado; mira la corrida."}';

function leerEntorno(env) {
  return {
    numero: Number(env.PR),
    cabeza: env.CABEZA,
    base: env.BASE,
    resultado: JSON.parse(env.RESULTADO || SIN_RESULTADO),
    omitidos: JSON.parse(env.OMITIDOS || '[]'),
    publicar: env.PUBLICAR === 'true',
  };
}

async function run({ github, context, core, env = process.env }) {
  const { numero, cabeza, base, resultado, omitidos, publicar } = leerEntorno(env);
  const hallazgos = resultado.hallazgos || [];
  const delPr = { ...context.repo, pull_number: numero, per_page: 100 };
  const { enLinea, sueltos } = repartir(hallazgos, await github.paginate(github.rest.pulls.listFiles, delPr));
  const anteriores = contarAnteriores(await github.paginate(github.rest.pulls.listReviewComments, delPr));
  const corrida = `${context.serverUrl}/${context.repo.owner}/${context.repo.repo}/actions/runs/${context.runId}`;
  const fijo = (aparte) => comentarioFijo({ resultado, sueltos: aparte, omitidos, cabeza, base, anteriores, corrida });
  const enTexto = enLinea.map((h) => `\n\n---\n${enCodigo(`${h.archivo}:${h.linea}`)}\n\n${cuerpo(h)}`).join('');
  await core.summary.addRaw(fijo(sueltos) + enTexto).write();
  if (publicar) {
    const error = await comentarEnLinea({ github, context, core, numero, cabeza, enLinea });
    await fijar({ github, context, numero, body: fijo(error ? hallazgos : sueltos) });
  }
  core.info(`${enLinea.length} en su línea, ${sueltos.length} en el comentario fijo, publicado: ${publicar}`);
  if (resultado.estado !== 'ok') core.setFailed(`No se pudo revisar el PR ${numero}: ${resultado.motivo}`);
}

module.exports = { run, lineasComentables, limpiar, MAX_COMENTARIO };
