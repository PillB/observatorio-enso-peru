// Vigilancia del tablero estratégico: ¿hace cuánto que no recibe un documento externo nuevo, o un cálculo de tormentas?
//
// Pregunta a GET /api/tablero/salud, que cuenta las horas desde el último documento guardado, no desde el inicio de una
// corrida. Con más de MAX_HORAS (o MAX_HORAS_TORMENTAS) abre un issue por cada documento que falta y lo cierra cuando vuelve. Lo corren
// tablero.yml al final de cada envío (ve un envío que falla) y watchdog.yml cada 6 horas (ve que tablero.yml no corre).
// Un tablero sin configurar no se vigila, ni las tormentas si alguien las detuvo a propósito (variable TORMENTAS=no).
//
// Las pruebas (python/tests/js/tablero-vigila.test.mjs) le pasan un `github` y un `fetch` de mentira.
'use strict';

const LABEL = 'incidente-datos';
const MAX_HORAS = 3;
// Las tormentas se calculan en la computadora de una persona, que de noche duerme: unas horas sin cálculo no son una falla.
const MAX_HORAS_TORMENTAS = 24;
const MAX_DIAS_SIN_CONTAR = 3;

const EXTERNO = { marca: '<!-- enso-fp:tablero-callado -->', titulo: '[datos] El tablero no recibe datos externos',
  revisar: 'Revisar las corridas de `tablero.yml` (docs/tablero/externo.md). Mientras tanto la pantalla muestra la hora de cada dato.',
  volvio: 'El tablero volvió a recibir documentos.' };
const PUBLICO = { marca: '<!-- enso-fp:publico-callado -->', titulo: '[datos] Las páginas públicas del tablero no reciben datos',
  revisar: 'El tablero sí los recibe: lo que falla es el envío de la parte pública. La corrida de `tablero.yml` dice por qué (docs/tablero/externo.md). Mientras tanto cada página muestra la hora de su dato.',
  volvio: 'Las páginas públicas volvieron a recibir datos.' };
const TORMENTAS = { marca: '<!-- enso-fp:tormentas-calladas -->', titulo: '[datos] No se calculan las tormentas',
  revisar: 'En la computadora que las calcula, `tormentas_equipo.py --estado` dice qué pasa (docs/tormentas.md, «Si se detiene»). Mientras tanto la página dice que no hay dato y no muestra ninguna proyección. Si se detuvo a propósito, la variable `TORMENTAS=no` cierra este aviso.',
  volvio: 'Volvieron a llegar cálculos de tormentas.' };

const MODELOS = { marca: '<!-- enso-fp:tormentas-sin-modelo -->', titulo: '[datos] A las tormentas les falta un modelo del tiempo',
  revisar: 'En la computadora que las calcula, los avisos de `tormentas_equipo.py --estado` dicen por qué (docs/tormentas.md, «Si se detiene»). Se sigue calculando sin él, con más error a 3 horas o más.',
  volvio: 'El último cálculo ya usó todos los modelos del tiempo.' };

const CUENTA = { marca: '<!-- enso-fp:tormentas-sin-contar -->', titulo: '[datos] No se comprueban los pronósticos de tormentas',
  revisar: 'En la computadora que las calcula, `tormentas_equipo.py --estado` dice qué pasa (docs/tormentas.md, «Si se detiene»). Los pronósticos sin contar no se borran: se cuentan cuando se arregle.',
  volvio: 'Se volvió a contar un día reciente.' };

const PEOR = { marca: '<!-- enso-fp:tormentas-peor -->', titulo: '[datos] Las tormentas aciertan menos que lo habitual',
  revisar: 'La página lo dice. Revisar si cambió una fuente o el modelo (docs/tormentas.md, «Qué se guarda y cómo se corrige»); si no mejora, detener el cálculo con `tormentas_equipo.py --quitar`.',
  volvio: 'Los pronósticos de tormentas ya no aciertan menos que lo habitual.' };

const BASE = { marca: '<!-- enso-fp:tablero-base -->', titulo: '[datos] La base del tablero se está llenando',
  revisar: 'Llena, no guarda ni los documentos ni lo que cargan las áreas. Qué ocupa y qué se puede quitar está en docs/tablero/interno.md, «Cuánto ocupa».',
  volvio: 'La base del tablero volvió a tener espacio.' };
// El plan gratuito de D1 admite 500 MB por base. A lo que crece hoy (unos 2,5 MB al día), desde 350 quedan cerca de dos meses.
const BASE_MAXIMA_MB = 500;
const BASE_AVISA_MB = 350;

// El reloj de Cloudflare no puede avisar de su propio permiso: vencido, solo deja de pedir. Con n8n al día no se notaría hasta que fallara n8n.
const PERMISO_VENCE = '2027-03-28';
const PERMISO_DIAS = 14;
const PERMISO = { marca: '<!-- enso-fp:reloj-permiso -->', titulo: '[datos] Vence el permiso del reloj de respaldo del tablero',
  revisar: 'Crear otro y guardarlo como dice docs/tablero/reloj-respaldo.md. Después, poner su fecha en `PERMISO_VENCE` (.github/scripts/tablero-vigila.cjs) y en ese documento: con eso se cierra este aviso.',
  volvio: 'El reloj de respaldo tiene un permiso vigente.' };

// Por qué nadie espera datos. No es lo mismo que haber vuelto, y el issue tiene que decirlo.
const SIN_TABLERO = 'El tablero ya no está configurado en este sitio.';
const DETENIDAS = 'Alguien detuvo el cálculo de tormentas a propósito (variable `TORMENTAS=no`).';

/** Un sitio que acepta la conexión y no responde cuenta como error, no como espera sin fin. */
const LIMITE_MS = 20_000;
const pide = (fetch, sitio, ruta, limite = LIMITE_MS) => fetch(`${sitio.replace(/\/?$/, '/')}api/tablero/${ruta}`, {
  headers: { 'Cache-Control': 'no-cache' }, signal: AbortSignal.timeout(limite),
});

/** {configurado, horas, publico, tormentas} o {error}. */
async function salud(fetch, sitio, limite = LIMITE_MS) {
  try {
    const r = await pide(fetch, sitio, 'salud', limite);
    if (!r.ok) return { error: `HTTP ${r.status}` };
    const d = await r.json();
    if (typeof d?.configurado !== 'boolean') return { error: 'la respuesta no es la del tablero' };
    return { configurado: d.configurado, horas: d.horasDesdeExterno, publico: d.horasDesdePublico, tormentas: d.horasDesdeTormentas };
  } catch (e) { return { error: e.message }; }
}

/** Por qué hay que avisar, o '' si todo está bien. */
function motivo(s) {
  if (s.error) return `No se pudo leer el estado del tablero (${s.error}).`;
  if (!s.configurado) return '';
  if (typeof s.horas !== 'number') return 'El tablero está configurado y todavía no recibió ningún documento externo.';
  return s.horas > MAX_HORAS ? `El tablero no recibe un documento externo nuevo hace ${s.horas.toFixed(1)} horas (el límite es ${MAX_HORAS}).` : '';
}

function motivoPermiso(ahora) {
  const dias = Math.floor((Date.parse(`${PERMISO_VENCE}T00:00:00Z`) - ahora) / 864e5);
  if (dias >= PERMISO_DIAS) return '';
  return dias < 0 ? `El permiso de GitHub del reloj de Cloudflare venció el ${PERMISO_VENCE}: si n8n se detiene, nadie lo cubre.` : `El permiso de GitHub del reloj de Cloudflare vence el ${PERMISO_VENCE}.`;
}

/** `mb` es lo que respondió el tablero al guardar en esta corrida. Sin ese dato (watchdog.yml, un envío que falló) null: ni abre ni cierra. */
function motivoBase(mb) {
  const n = Number.parseFloat(mb);
  if (!Number.isFinite(n)) return null;
  return n > BASE_AVISA_MB ? `La base del tablero ocupa ${Math.round(n)} MB de ${BASE_MAXIMA_MB} (avisa desde ${BASE_AVISA_MB}).` : '';
}

/** Lo mismo para la parte pública, que se envía aparte. null si no se puede saber o si tampoco llega el documento entero, que ya tiene su aviso: ni
    abre ni cierra. Sin ninguna todavía ('' y no un aviso): un sitio recién publicado no la tiene hasta el primer envío, y uno anterior no la cuenta. */
function motivoPublico(s) {
  if (s.configurado === false) return '';
  if (motivo(s)) return null;
  if (typeof s.publico !== 'number') return '';
  return s.publico > MAX_HORAS ? `Las páginas públicas no reciben datos nuevos hace ${s.publico.toFixed(1)} horas (el límite es ${MAX_HORAS}).` : '';
}

/** Lo mismo para las tormentas; null si no se puede saber: ni abre ni cierra. */
function motivoTormentas(s, detenidas) {
  if (s.error) return null;
  if (detenidas) return '';
  if (typeof s.tormentas !== 'number' || s.tormentas <= MAX_HORAS_TORMENTAS) return ''; // sin ninguno, nadie lo instaló todavía
  return `No llega un cálculo de tormentas hace ${s.tormentas.toFixed(1)} horas (con la computadora encendida sale uno cada 15 minutos; el límite es ${MAX_HORAS_TORMENTAS} horas).`;
}

/** Los modelos del tiempo que faltaron en el último cálculo. Uno falta cuando ninguna corrida suya de las últimas 13 horas o
    más se pudo leer (enso/tormentas/ambiente.py): no es una falla de un momento. */
function motivoModelos(doc) {
  const faltan = doc.ambiente.filter((a) => a.corrida === null).map((a) => a.fuente);
  return faltan.length ? `El último cálculo de tormentas se hizo sin ${faltan.join(' ni ')}.` : '';
}

/** Si la cuenta de aciertos se quedó atrás. Un día se cuenta al siguiente; `hasta` es el último contado. */
function motivoCuenta(doc, ahora) {
  if (doc.comprobacion === null) return 'Todavía no se contó cuánto aciertan los pronósticos de tormentas en ningún día. Si se acaba de encender, el primero se cuenta mañana y este aviso se cierra solo.';
  const dias = (ahora - Date.parse(doc.comprobacion.hasta)) / 864e5 - 1;
  return dias > MAX_DIAS_SIN_CONTAR ? `El último día contado es el ${doc.comprobacion.hasta} (el límite es ${MAX_DIAS_SIN_CONTAR} días de atraso).` : '';
}

/** Si decir lo habitual a esa hora acierta más. Todo el intervalo del 90 % bajo cero: un par de días malos no alcanza. */
function motivoAcierto(doc) {
  const c = doc.comprobacion;
  return c?.mejoraRango && c.mejoraRango[1] < 0
    ? `Del ${c.desde} al ${c.hasta}, los pronósticos de tormentas acertaron ${-c.mejoraPct} % menos que decir lo habitual a esa hora (entre ${-c.mejoraRango[1]} y ${-c.mejoraRango[0]} %).` : '';
}

/** Lo que dice cada función del último cálculo; null si no se pudo leer o es viejo: ni abre ni cierra. En uno viejo la cuenta
    parece atrasada aunque siga al día, y de la falta de cálculos ya avisa TORMENTAS. */
async function motivosDelCalculo(fetch, sitio, s, apagado, ahora) {
  if (apagado) return ['', '', ''];
  if (!(typeof s.tormentas === 'number' && s.tormentas <= MAX_HORAS)) return [null, null, null];
  try {
    const doc = await (await pide(fetch, sitio, 'tormentas')).json();
    return [motivoModelos(doc), motivoCuenta(doc, ahora), motivoAcierto(doc)];
  } catch { return [null, null, null]; }
}

async function abiertos(github, context) {
  const { data } = await github.rest.issues.listForRepo({ ...context.repo, state: 'open', labels: LABEL, per_page: 100 });
  return (marca) => data.find((i) => (i.body || '').includes(marca));
}

async function cerrar(github, context, issue, porque) {
  const cual = { ...context.repo, issue_number: issue.number };
  await github.rest.issues.createComment({ ...cual, body: `${porque} Se cierra automáticamente.` });
  await github.rest.issues.update({ ...cual, state: 'closed', state_reason: 'completed' });
}

/** `apagado`: por qué nadie espera datos, o ''. Con él se cierra lo que hubiera, sin decir que los datos volvieron. */
async function atiende(github, context, { marca, titulo, revisar, volvio }, porque, previo, apagado) {
  if (porque && !previo) {
    await github.rest.issues.create({ ...context.repo, title: titulo, body: `${porque}\n\n${revisar}\n\n${marca}`, labels: [LABEL] });
  }
  if (porque === '' && previo) await cerrar(github, context, previo, apagado || volvio);
}

async function run({ github, context, core, fetch = globalThis.fetch, env = process.env, ahora = Date.now() }) {
  if (!env.SITE_URL) return;
  const s = await salud(fetch, env.SITE_URL);
  core.info(`tablero: ${JSON.stringify(s)}`);
  const previo = await abiertos(github, context);
  const sinTablero = s.configurado === false ? SIN_TABLERO : '';
  const detenidas = sinTablero || (env.TORMENTAS === 'no' ? DETENIDAS : '');
  const [modelos, cuenta, acierto] = await motivosDelCalculo(fetch, env.SITE_URL, s, detenidas, ahora);
  await atiende(github, context, EXTERNO, motivo(s), previo(EXTERNO.marca), sinTablero);
  await atiende(github, context, PUBLICO, motivoPublico(s), previo(PUBLICO.marca), sinTablero);
  await atiende(github, context, BASE, motivoBase(env.BASE_MB), previo(BASE.marca), '');
  await atiende(github, context, PERMISO, sinTablero ? '' : motivoPermiso(ahora), previo(PERMISO.marca), sinTablero);
  await atiende(github, context, TORMENTAS, motivoTormentas(s, detenidas), previo(TORMENTAS.marca), detenidas);
  await atiende(github, context, MODELOS, modelos, previo(MODELOS.marca), detenidas);
  await atiende(github, context, CUENTA, cuenta, previo(CUENTA.marca), detenidas);
  await atiende(github, context, PEOR, acierto, previo(PEOR.marca), detenidas);
}

module.exports = { run, salud, MAX_HORAS, PERMISO_VENCE };
