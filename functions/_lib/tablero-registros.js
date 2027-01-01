// Registros del tablero: leer lo vigente, guardar una revisión, un lote, el historial y el CSV.
//
// Guardar uno o quinientos es el mismo camino. Cada fila dice sobre qué revisión se escribió (`expectedRev`); si otra
// persona guardó entre medio, se responde 409 con lo vigente y no se guarda nada. Repetir un envío que ya entró
// responde lo guardado, sin otra fila. Todo va en una transacción: entra el lote completo o no entra nada.
//
// Lo vigente es lo más nuevo por la hora del dato, no lo último que se escribió: un reporte de la mañana pasado en limpio
// después del de la tarde queda en el historial y no lo tapa.

import {
  alDia, camposEditables, fallasDeCampos, idDe, LIBRE_RE, reglasDeRegistro, sinLoVisto, TIPOS,
} from '../../public/admin/tablero-campos.js';
import { aRegistro, esDemo, hechosDeVerdad, horaValida, leerUltimas, leerVigentes, modo, parteDe, SIEMPRE_DE_VERDAD, tablaDe } from './tablero-base.js';
import { abrir, abrirLasQueSe, diceFalla, exigeLlaves, sellar } from './tablero-cifrado.js';
import { leerConfig } from './tablero-config.js';
import { calcularFaltantes } from './tablero-documento.js';
import { loQueVe, loVe, sinReservado } from './tablero-hechos.js';
import { puede } from './tablero-permisos.js';
import { epoch, fail, json, nowIso } from './sesion.js';

export const LOTE_MAX = 500;
/** Confirmaciones seguidas sin cambiar nada; a la siguiente hay que revisar campo por campo. */
export const CONFIRMACIONES_MAX = 3;
const FILAS_POR_HORA = 5000;
const RELOJ_MS = 5 * 60e3; // un reloj corrido unos minutos, adelantado o atrasado, no pierde el registro
const SEDE_DEMO = /^DEMO-/;

const falla = (campo, mensaje) => ({ campo, mensaje });
const sinPermiso = () => fail(403, 'Su cuenta no tiene permiso para esto. Pídalo a quien administra el tablero.');
const tipoValido = (t) => typeof t === 'string' && Object.hasOwn(TIPOS, t);

// --- Preparar y validar una fila -------------------------------------------------------------------------------------

/** El valor con sus claves y opciones en el orden de la tabla: dos envíos iguales dan el mismo texto. */
function canonico(c, v) {
  if (v === null) return null;
  if (c.tipo === 'objeto') return Object.fromEntries(c.campos.map((x) => [x.id, canonico(x, v[x.id])]));
  return c.tipo === 'varias' ? c.opciones.map((o) => o.id).filter((o) => v.includes(o)) : v;
}

const cuerpoDe = (tipo, r) => JSON.stringify(Object.fromEntries(
  camposEditables(tipo).filter((c) => c.id !== 'corte').map((c) => [c.id, canonico(c, r[c.id])])));

function fallasDeReferencia(tipo, r, sedes) {
  const desconocida = (x) => x !== null && x !== undefined && !sedes.has(x);
  const nombradas = [...(tipo === 'sede' ? [] : [['sede', r.sede]]), ['respaldo', r.respaldo], ['atiendeEn', r.atiendeEn],
    ...(r.sedes || []).map((s) => ['sedes', s])];
  return nombradas.filter(([, s]) => desconocida(s)).map(([campo]) => falla(campo, 'Esa sede no está en el catálogo. Elija otra o pida que la agreguen.'));
}

const CON_UBIGEO = new Set(['departamento', 'provincia', 'distrito']);
/** Los tipos que nombran un lugar que hay que comprobar. */
const CON_LUGAR = new Set(['sede', 'registro_externo']);

/** ¿Se sabe que ese código no está en la lista del INEI? Sin la lista no se sabe. */
const noExiste = (codigo, { lugares }) => Boolean(codigo && lugares) && !lugares.has(codigo);
const conUbigeo = (ambito) => (ambito && CON_UBIGEO.has(ambito.nivel) ? ambito.codigo : null);

function fallasDeLugar(tipo, r, ctx) {
  const fallas = [];
  if (ctx.demo && tipo === 'sede' && !SEDE_DEMO.test(r.sede)) fallas.push(falla('sede', 'En modo demostración los códigos empiezan con DEMO-. Todavía no se puede cargar ninguna sede real.'));
  if (noExiste(r.ubigeo, ctx)) fallas.push(falla('ubigeo', 'Ese distrito no existe en la lista del INEI.'));
  if (noExiste(conUbigeo(r.ambito), ctx)) fallas.push(falla('ambito.codigo', 'Ese código no existe en la lista del INEI. Busque el lugar por su nombre.'));
  if (r.departamento && !/^(0[1-9]|1\d|2[0-5])$/.test(r.departamento)) fallas.push(falla('departamento', 'Elija un departamento.'));
  return fallas;
}

/** Como se lee: sin caracteres invisibles, con un solo tipo de guion y sin el «º» de «N.º». */
const comoSeLee = (s) => String(s ?? '').normalize('NFC').replace(/[º°ª]/g, ' ').normalize('NFKC').replace(/\p{Cf}/gu, '').replace(/[\u2010-\u2015\u2212]/g, '-');
/** Donde acaba una oración. El punto de «N. 0120» o «Nro. 0120» no la acaba. */
const FIN_DE_ORACION = /(?<!(?<!\p{L})(?:n|no|nro|n[uú]m|c[oó]d)\s*)[.!?]\s+|\n/iu;
const palabras = (s) => s.match(/[\p{L}\p{N}]+(?:-[\p{L}\p{N}]+)*/gu) || [];
const NOMBRA_SEDE = /^(agencias?|sedes?|cajeros?|almac[eé]n(es)?|oficinas?)$/i;
const ANTES_DEL_CODIGO = /^(n|no|nro|n[uú]m(ero)?s?|c[oó]d(igos?)?)$/i;
const CIFRA = /\p{N}/u, NO_CIFRA = /[^\p{N}]/u;

/**
 * ¿La oración nombra una sede por su código? Para quien no ve lo interno decide solo la forma: una palabra con cifras justo después de «agencia»
 * o algo así, exista o no. Consultarle el catálogo le diría qué códigos existen. `catalogo` es null para esa cuenta.
 */
function nombraSede(oracion, catalogo) {
  const todas = palabras(oracion).filter((p) => !ANTES_DEL_CODIGO.test(p));
  const esCodigo = (p, i) => {
    const tras = NOMBRA_SEDE.test(todas[i - 1] ?? ''), cifra = CIFRA.test(p);
    return (tras && cifra) || (Boolean(catalogo?.has(p.toUpperCase())) && (tras || (cifra && NO_CIFRA.test(p))));
  };
  return todas.some(esCodigo);
}

/** Un hecho externo lo lee quien no ve lo interno. No se dice cuál es el código: quien lo escribe quizá tampoco lo ve. */
function fallasDeInterno(tipo, r, { sedes, session }) {
  if (tipo !== 'registro_externo') return [];
  const catalogo = session.interno === true ? sedes : null;
  const textos = [['hecho', r.hecho], ['detalle', r.detalle], ['fuente', r.fuente], ['unidad', r.unidad], ['ambito.nombre', r.ambito.nombre]];
  return textos.filter(([, s]) => comoSeLee(s).split(FIN_DE_ORACION).some((o) => nombraSede(o, catalogo))).map(([campo]) => falla(campo, 'Parece nombrar una agencia por su código. Quítelo: aquí no van datos internos.'));
}

/** Un ejemplo sí puede decir que lo vio el equipo: es inventado. */
const fallasDeLoVisto = (tipo, r, { demo, sitio }) => (tipo === 'registro_externo' && r.fuenteClase === 'campo' && !demo && sinLoVisto(sitio)
  ? [falla('fuenteClase', 'Lo que vio el equipo puede ser interno, y lo interno sigue en demostración: todavía no se guarda. Anote solo lo que ya publicó una fuente.')] : []);

/** Un corte unos minutos adelantado se guarda con la hora del servidor; más adelantado es un error. */
function ajustarCorte(r) {
  const ahora = nowIso();
  if (!horaValida(r?.corte) || r.corte <= ahora) return r;
  return Date.parse(r.corte) - Date.now() <= RELOJ_MS ? { ...r, corte: ahora } : r;
}

/** El valor de una serie se busca por su hora, y el formulario la muestra sin segundos: con ellos, corregir un valor agregaría otro al lado. */
const alMinuto = (tipo, r) => (TIPOS[tipo].serie && horaValida(r?.corte) ? { ...r, corte: r.corte.replace(/\d\dZ$/, '00Z') } : r);

function fallasDeFila(tipo, r, ctx) {
  if (!r || typeof r !== 'object' || Array.isArray(r)) return [falla('', 'Falta el registro.')];
  const estructura = fallasDeCampos(camposEditables(tipo), r);
  if (estructura.length) return estructura;
  const fallas = [...reglasDeRegistro(tipo, r), ...fallasDeReferencia(tipo, r, ctx.sedes), ...fallasDeLugar(tipo, r, ctx), ...fallasDeInterno(tipo, r, ctx), ...fallasDeLoVisto(tipo, r, ctx)];
  return r.corte > nowIso() ? [...fallas, falla('corte', 'La hora del dato no puede ser futura.')] : fallas;
}

/** ¿Lo manda una página de antes de los campos nuevos? */
const sinCamposNuevos = (tipo, r) => tipo === 'registro_externo' && r.situacion === undefined;

/** Deja la fila lista para comparar y guardar, o con sus fallas. */
function preparar(tipo, fila, ctx) {
  // Una pestaña abierta desde antes, o un guion viejo, no manda los campos nuevos: se lee como lo ya guardado.
  const registro = alMinuto(tipo, ajustarCorte(alDia(tipo, fila?.registro)));
  const fallas = fallasDeFila(tipo, registro, ctx);
  const libre = Boolean(TIPOS[tipo].libre);
  if (libre && !LIBRE_RE.test(String(fila?.clave ?? ''))) fallas.push(falla('', 'Falta la clave del registro. Recargue la página.'));
  if (fallas.length) return { fallas };
  return {
    fallas, id: idDe(tipo, registro, fila.clave), corte: registro.corte, cuerpo: cuerpoDe(tipo, registro),
    expectedRev: fila.expectedRev, revisado: fila.revisado === true, autor: ctx.autor, anterior: sinCamposNuevos(tipo, fila.registro),
  };
}

// --- Comparar con lo vigente -----------------------------------------------------------------------------------------

const mismo = (f, v) => v.cuerpo === f.cuerpo && v.corte === f.corte && v.autor === f.autor;
const vence = (tipo, ctx) => Object.hasOwn(ctx.maxHoras, tipo);

/** Lo que impide escribir encima, sea cual sea la revisión: «oculta», esa cuenta no ve lo guardado; «anterior», borraría los campos que su página no conoce. */
function encima(f, v, { session }) {
  if (!v) return null;
  if (!loVe(aRegistro(v), session)) return 'oculta';
  return f.anterior && Object.hasOwn(JSON.parse(v.cuerpo), 'situacion') ? 'anterior' : null;
}

/** ¿Lo que se envía es de antes que lo vigente? */
const esVieja = (f, v) => Date.parse(v.corte) - Date.parse(f.corte) > RELOJ_MS;
/** ¿Ese envío ya entró? La respuesta se perdió y se mandó de nuevo. */
const yaEntro = (f, x) => Boolean(x) && f.expectedRev < x.rev && mismo(f, x);

/** Qué pasa con una fila: «repetida» (ya se guardó), «archivada» (ya se guardó, solo en el historial), «conflicto», «igual» (nada que
 * renovar), «vieja» (va solo al historial), «revisar» o «nueva». `v` es lo vigente y `u`, lo último que se escribió: no siempre son lo mismo. */
function clasificar(tipo, f, { v, u }, ctx) {
  if (yaEntro(f, v)) return 'repetida';
  if (yaEntro(f, u)) return 'archivada';
  if (f.expectedRev !== (v ? v.rev : 0)) return 'conflicto';
  return v ? sobreLoVigente(tipo, f, v, ctx) : 'nueva';
}

/** En una serie, lo mismo a otra hora es otro valor: ni «igual» ni algo que revisar. */
const enSerie = (f, v) => (esVieja(f, v) ? 'vieja' : v.cuerpo === f.cuerpo && v.corte === f.corte ? 'igual' : 'nueva');

function sobreLoVigente(tipo, f, v, ctx) {
  if (TIPOS[tipo].serie) return enSerie(f, v);
  const cambia = v.cuerpo !== f.cuerpo;
  if (!cambia && !vence(tipo, ctx)) return 'igual'; // sin vencimiento no hay nada que renovar: no se agrega una fila vacía
  if (esVieja(f, v)) return 'vieja';
  if (cambia) return 'nueva';
  return v.confirmaciones >= CONFIRMACIONES_MAX && !f.revisado ? 'revisar' : 'nueva';
}

/** Cuántas veces seguidas se confirmó lo mismo sin revisarlo campo por campo. */
const confirmaciones = (f, v) => (v && v.cuerpo === f.cuerpo && !f.revisado ? v.confirmaciones + 1 : 0);

const YA_ENTRO = new Set(['repetida', 'archivada']);

async function comparar(db, tipo, filas, ctx) {
  const porId = (l) => new Map(l.map((x) => [x.id, x]));
  const ids = filas.map((f) => f.id), abiertas = (l) => abrir(ctx.env, ctx.demo, tipo, l.filter((x) => ids.includes(x.id)));
  const [todas, suyas] = await Promise.all([leerVigentes(db, ctx.demo, tipo), leerUltimas(db, ctx.demo, tipo, ids)]);
  await exigeLlaves(ctx.env, todas);
  const [vigentes, ultimas] = (await Promise.all([abiertas(todas), abiertas(suyas)])).map(porId);
  return filas.map((f, i) => {
    const v = vigentes.get(f.id), u = ultimas.get(f.id);
    const que = clasificar(tipo, f, { v, u }, ctx);
    return { ...f, i, v, que: (!YA_ENTRO.has(que) && encima(f, v, ctx)) || que, rev: Math.max(v?.rev ?? 0, u?.rev ?? 0) + (que === 'archivada' ? 0 : 1), confirmaciones: confirmaciones(f, v) };
  });
}

// --- Guardar ---------------------------------------------------------------------------------------------------------

const COLUMNAS = 'demo, tipo, id, rev, corte, autor, confirmaciones, cuerpo, guardado_en';
const DE_JSON = `SELECT ?1, ?2, value ->> 'id', value ->> 'rev', value ->> 'corte', value ->> 'autor',
  value ->> 'confirmaciones', value ->> 'cuerpo', ?3 FROM json_each(?4)`;

function sentencias(db, tipo, nuevas, ctx) {
  const enJson = (l) => JSON.stringify(l.map(({ id, rev, corte, autor, confirmaciones: n, cuerpo }) => ({ id, rev, corte, autor, confirmaciones: n, cuerpo })));
  const viejas = veredicto(nuevas, 'vieja').length, en = nowIso();
  const detalle = { tipo, filas: nuevas.length, ...(viejas ? { soloHistorial: viejas } : {}), ...(nuevas.length > 1 ? { ids: nuevas.slice(0, 50).map((f) => f.id) } : { rev: nuevas[0].rev }) };
  return [
    db.prepare(`INSERT INTO ${tablaDe(tipo)} (${COLUMNAS}) ${DE_JSON}`).bind(ctx.demo, tipo, en, enJson(nuevas)),
    db.prepare(`INSERT INTO vigentes (${COLUMNAS}) ${DE_JSON} WHERE true
      ON CONFLICT (demo, tipo, id) DO UPDATE SET rev = excluded.rev, corte = excluded.corte, autor = excluded.autor,
        confirmaciones = excluded.confirmaciones, cuerpo = excluded.cuerpo, guardado_en = excluded.guardado_en`)
      .bind(ctx.demo, tipo, en, enJson(veredicto(nuevas, 'nueva'))),
    ctx.consola.bumpStmt(db, `write:${ctx.autor}`, 3600, epoch(), nuevas.length),
    // La auditoría dice quién, cuándo y qué registro; nunca los valores.
    ctx.consola.auditStmt(db, ctx.autor, 'registro', ctx.ip, nuevas.length === 1 ? nuevas[0].id : null, detalle),
  ];
}

const veredicto = (filas, ...que) => filas.filter((f) => que.includes(f.que));
const vigenteDe = (f, session) => (f.v ? sinReservado(aRegistro(f.v), session) : null);

/** Lo que impide guardar, o null si se puede seguir. */
function impedimento(filas, session) {
  if (veredicto(filas, 'oculta').length) return fail(409, 'Este hecho cambió y ahora solo lo ve quien tiene acceso a lo interno. No se guardó nada: vuelva sin guardar.');
  if (veredicto(filas, 'anterior').length) return fail(409, 'Su página es de antes de un cambio del formulario y borraría datos que no muestra. No se guardó nada: copie lo que escribió, recargue la página y edítelo de nuevo.');
  const conflictos = veredicto(filas, 'conflicto');
  if (conflictos.length) {
    return json({ error: 'Otra persona guardó este dato mientras usted lo editaba. Compare las dos versiones y elija.',
      conflictos: conflictos.map((f) => ({ fila: f.i, id: f.id, vigente: vigenteDe(f, session) })), vigente: vigenteDe(conflictos[0], session) }, 409);
  }
  const revisar = veredicto(filas, 'revisar');
  if (!revisar.length) return null;
  return json({ error: `Este dato se confirmó ${CONFIRMACIONES_MAX} veces seguidas sin cambios. Ábralo y revise campo por campo antes de guardarlo.`,
    revisar: revisar.map((f) => f.id) }, 422);
}

async function escribir(db, tipo, preparadas, ctx) {
  let filas = await comparar(db, tipo, preparadas, ctx);
  for (let intento = 0; ; intento += 1) {
    const no = impedimento(filas, ctx.session);
    const nuevas = veredicto(filas, 'nueva', 'vieja');
    if (no || !nuevas.length) return { no, filas, nuevas };
    try {
      await db.batch(sentencias(db, tipo, await sellar(ctx.env, ctx.demo, tipo, nuevas), ctx));
      return { no: null, filas, nuevas };
    } catch (e) {
      // UNIQUE (demo, id, rev): otra escritura ganó la carrera y esta no dejó nada. Se compara de nuevo, una vez.
      if (intento || !/UNIQUE|constraint/i.test(String(e?.message))) throw e;
      filas = await comparar(db, tipo, preparadas, ctx);
    }
  }
}

/** De estas se devuelve lo que mandó la persona, y no lo vigente: puede ser de otra, y con algo que esta cuenta no ve. */
const PROPIAS = new Set(['nueva', 'vieja', 'archivada']);
/** Cuántas filas quedaron solo en el historial. Se dice: quien guarda espera verlo en el tablero. */
const soloHistorial = (filas) => { const n = veredicto(filas, 'vieja', 'archivada').length; return n ? { soloHistorial: n } : {}; };
const guardado = (tipo, f, session) => (PROPIAS.has(f.que) ? { tipo, id: f.id, rev: f.rev, corte: f.corte, autor: f.autor, ...JSON.parse(f.cuerpo) } : vigenteDe(f, session));

async function contexto({ db, env, url, session, ip, consola, body }, tipo, filas) {
  const demo = esDemo(env);
  const [sedes, conf, cuenta, lugares] = await Promise.all([
    leerVigentes(db, demo, 'sede'), leerConfig(db, demo),
    db.prepare('SELECT count FROM intentos WHERE key = ? AND window_start > ?').bind(`write:${session.username}`, epoch() - 3600).first(),
    CON_LUGAR.has(tipo) ? listaLugares(env, url) : null,
  ]);
  const codigos = new Set(sedes.map((s) => s.id.slice('sede:'.length)));
  // Dos sedes nuevas pueden respaldarse entre sí: valen también las del mismo envío.
  if (tipo === 'sede') filas.forEach((f) => codigos.add(f?.registro?.sede));
  return { env, demo: parteDe(env, tipo, body.demo === true), sitio: { modo: modo(env), hechos: hechosDeVerdad(env) ? 'real' : 'demo' }, consola, ip, session, autor: session.username, sedes: codigos, maxHoras: conf.config.maxHoras, lugares, usadas: cuenta ? cuenta.count : 0 };
}

let lugaresCache = null;
/** Los códigos del INEI publicados con el sitio: 2 cifras, departamento; 4, provincia; 6, distrito. Null si no se pudieron leer (entonces solo se mira la forma). */
async function listaLugares(env, url) {
  if (lugaresCache && Date.now() - lugaresCache.en < 3600e3) return lugaresCache.codigos;
  try {
    const r = await env.ASSETS.fetch(new URL('/data/geo/ubigeo.json', url));
    const { departments = {}, provinces = {}, districts } = await r.json();
    const codigos = new Set([departments, provinces, districts].flatMap(Object.keys));
    lugaresCache = { en: Date.now(), codigos };
    return codigos;
  } catch {
    return null;
  }
}
export const olvidarDistritos = () => { lugaresCache = null; };

const soloDeVerdad = (body) => (body.demo === false ? null : fail(409, 'Estos indicadores son siempre de verdad: envíe «demo: false». No se guardó nada.'));

/** En demostración solo entra lo marcado como inventado; con datos reales, solo lo que no lo está. */
function modoEquivocado(env, body) {
  if (SIEMPRE_DE_VERDAD.has(body.tipo)) return soloDeVerdad(body);
  if (body.tipo === 'registro_externo' && hechosDeVerdad(env)) {
    if (body.demo === false) return null; // de una fuente pública: vale en los dos modos
    if (body.demo !== true) return fail(409, 'Falta decir si el hecho es de verdad o un ejemplo: envíe «demo: false» o «demo: true». No se guardó nada.');
  }
  const enDemo = Boolean(esDemo(env));
  if (enDemo && body.demo !== true) return fail(409, 'El tablero está en modo demostración: solo guarda datos inventados, marcados con «demo: true». Los datos reales esperan la aprobación de Seguridad de la Información.');
  if (!enDemo && body.demo) return fail(409, 'El tablero ya trabaja con datos reales: no acepta registros de demostración.');
  return null;
}

/** Lo que se comprueba antes de mirar las filas. */
function antesDeEscribir({ env, session, body }, filas) {
  if (!tipoValido(body.tipo)) return fail(400, 'Tipo de registro desconocido.');
  if (!puede(session.roles, 'escribir', body.tipo)) return sinPermiso();
  const no = modoEquivocado(env, body);
  if (no) return no;
  if (!Array.isArray(filas) || !filas.length || filas.length > LOTE_MAX) return fail(400, `Envíe entre 1 y ${LOTE_MAX} filas.`);
  if (!filas.every((f) => Number.isInteger(f?.expectedRev) && f.expectedRev >= 0)) return fail(428, 'Falta la revisión sobre la que se hizo el cambio (expectedRev). Recargue la página.');
  return null;
}

function repetidas(preparadas) {
  const ids = preparadas.map((f) => f.id);
  return preparadas.map((f, i) => (f.id && ids.indexOf(f.id) !== i ? { fila: i, ...falla('', 'Esta fila repite otra del mismo envío.') } : null)).filter(Boolean);
}

/** El camino común: {res} si hay que responder ya, o {filas, nuevas} con lo guardado. */
async function guardar(c, filas) {
  const no = antesDeEscribir(c, filas);
  if (no) return { res: no };
  const { tipo } = c.body;
  const ctx = await contexto(c, tipo, filas);
  if (ctx.usadas + filas.length > FILAS_POR_HORA) return { res: fail(429, 'Demasiados cambios en una hora. Espere un momento.') };
  const preparadas = filas.map((f) => preparar(tipo, f, ctx));
  const fallas = [...preparadas.flatMap((p, i) => p.fallas.map((x) => ({ fila: i, ...x }))), ...repetidas(preparadas)];
  if (fallas.length) return { res: json({ error: 'Hay datos por corregir. No se guardó nada.', fallas }, 400) };
  const r = await escribir(c.db, tipo, preparadas, ctx);
  return r.no ? { res: r.no } : r;
}

export async function guardarRegistro(c) {
  const { expectedRev, registro, clave, revisado } = c.body;
  const { res, filas, nuevas } = await guardar(c, [{ expectedRev, registro, clave, revisado }]);
  if (res) return res;
  const [f] = filas;
  return json({ registro: guardado(c.body.tipo, f, c.session), confirmaciones: f.que === 'nueva' ? f.confirmaciones : f.v.confirmaciones, ...soloHistorial(filas),
    ...(nuevas.length ? {} : { repetido: true }) }, nuevas.length ? 201 : 200);
}

export async function guardarLote(c) {
  const { res, filas, nuevas } = await guardar(c, c.body.filas);
  if (res) return res;
  return json({ guardadas: nuevas.length, sinCambios: filas.length - nuevas.length, registros: filas.map((f) => guardado(c.body.tipo, f, c.session)), ...soloHistorial(filas) }, nuevas.length ? 201 : 200);
}

// --- Leer --------------------------------------------------------------------------------------------------------------

export async function listarRegistros({ db, env, url, session }) {
  const tipo = url.searchParams.get('tipo');
  if (!tipoValido(tipo)) return fail(400, 'Indique el tipo de registro.');
  if (!puede(session.roles, 'leer', tipo)) return sinPermiso();
  const demo = esDemo(env), parte = parteDe(env, tipo, url.searchParams.get('demo') === '1');
  const [filas, sedes, { config }] = await Promise.all([leerVigentes(db, parte, tipo), leerVigentes(db, demo, 'sede'), leerConfig(db, demo)]);
  const maxHoras = config.maxHoras[tipo] ?? null;
  const { filas: legibles, cerradas } = await abrirLasQueSe(env, parte, tipo, filas);
  const registros = loQueVe(legibles.map(aRegistro), session), ids = new Set(registros.map((r) => r.id));
  const base = tipo === 'sede' ? registros : [...registros, ...sedes.map(aRegistro)];
  return json({
    tipo, demo: Boolean(parte), generadoEn: nowIso(), maxHoras, puedeEscribir: puede(session.roles, 'escribir', tipo), registros, ...(cerradas.length ? { ilegibles: cerradas.map(({ id, ...x }) => ({ id, dice: diceFalla(x) })) } : {}),
    confirmaciones: Object.fromEntries(filas.filter((f) => ids.has(f.id)).map((f) => [f.id, f.confirmaciones])),
    faltantes: maxHoras === null ? [] : calcularFaltantes(base, { [tipo]: maxHoras }, Date.now()),
  });
}

const POR_PARTE = 200;

/** Las revisiones, de la más nueva a la más vieja, de a 200. `sigue` es el `antes=` de la parte siguiente, o nulo si no hay más:
 * sale de lo guardado y no de lo que ve la cuenta, porque una parte puede traer menos de 200, o ninguna, y no ser la última.
 * `anterior` es la que viene después de la última, para decir qué cambió en ella. */
export async function verHistorial({ db, env, url, session }) {
  const id = url.searchParams.get('id') || '';
  const tipo = id.split(':')[0];
  if (!tipoValido(tipo)) return fail(400, 'Indique el identificador del registro.');
  const antes = Number(url.searchParams.get('antes') || 0);
  if (!Number.isSafeInteger(antes) || antes < 0) return fail(400, '«antes» es el número de una revisión.');
  // El historial muestra quién dijo qué: es para el área que lo escribe, no para quien solo mira el tablero.
  if (!puede(session.roles, 'escribir', tipo)) return sinPermiso();
  const { results } = await db.prepare(`SELECT tipo, id, rev, corte, autor, confirmaciones, cuerpo, guardado_en FROM ${tablaDe(tipo)}
    WHERE demo = ?1 AND id = ?2 AND (?3 = 0 OR rev < ?3) ORDER BY rev DESC LIMIT ${POR_PARTE + 1}`).bind(parteDe(env, tipo), id, antes).all();
  const abiertas = await abrir(env, parteDe(env, tipo), tipo, results);
  const aRevision = (f) => ({ ...aRegistro(f), confirmaciones: f.confirmaciones, guardadoEn: f.guardado_en });
  const [revisiones, [anterior = null]] = [abiertas.slice(0, POR_PARTE), abiertas.slice(POR_PARTE)].map((x) => loQueVe(x.map(aRevision), session));
  return json({ id, revisiones, anterior, sigue: results.length > POR_PARTE ? results[POR_PARTE - 1].rev : null });
}

// --- CSV ---------------------------------------------------------------------------------------------------------------

/** Un texto que una hoja de cálculo tomaría por fórmula lleva un apóstrofo delante; al pegarlo de vuelta se quita. */
const sinFormula = (s) => (/^'*[=+\-@\t\r]/.test(s) ? `'${s}` : s);

/** Con tres decimales justos se agrega un cero: «1.125» también se leería 1125 y la consola lo preguntaría al volver. */
const numeroCsv = (n) => (/\.\d{3}$/.test(String(n)) ? `${n}0` : String(n));

export function celda(v) {
  if (v === null || v === undefined) return '';
  if (typeof v === 'boolean') return v ? 'si' : 'no';
  if (typeof v === 'number') return numeroCsv(v);
  const s = sinFormula(Array.isArray(v) ? v.join(', ') : String(v));
  return /[",;\n\r\t]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

/** Los campos de un tipo en columnas; los de un objeto, uno por columna («umbralRio.estacion»). */
export const columnas = (tipo) => camposEditables(tipo).flatMap((c) => (c.tipo === 'objeto' ? c.campos.map((x) => `${c.id}.${x.id}`) : [c.id]));

/** Las horas del CSV van en UTC, para que otro programa las lea sin dudar: el título de la columna lo dice. */
const titulos = (tipo) => {
  const utc = new Set(camposEditables(tipo).filter((c) => c.tipo === 'utc').map((c) => c.id));
  return columnas(tipo).map((c) => (utc.has(c) ? `${c} (UTC)` : c));
};

const valorEn = (r, ruta) => ruta.split('.').reduce((x, k) => (x === null || x === undefined ? null : x[k]), r);

export const aCsv = (tipo, registros) => {
  const cols = columnas(tipo);
  return `\ufeff${[titulos(tipo).join(','), ...registros.map((r) => cols.map((c) => celda(valorEn(r, c))).join(','))].join('\r\n')}\r\n`;
};

export async function exportar({ db, env, url, session, ip, consola }) {
  const tipo = url.searchParams.get('tipo');
  if (!tipoValido(tipo)) return fail(400, 'Indique el tipo de registro.');
  if (!puede(session.roles, 'escribir', tipo)) return sinPermiso();
  const registros = loQueVe((await abrir(env, parteDe(env, tipo), tipo, await leerVigentes(db, parteDe(env, tipo), tipo))).map(aRegistro), session);
  await consola.auditStmt(db, session.username, 'exportar', ip, null, { tipo, filas: registros.length }).run();
  const vacio = json({});
  return new Response(aCsv(tipo, registros), {
    headers: { ...Object.fromEntries(vacio.headers), 'Content-Type': 'text/csv; charset=utf-8', 'Content-Disposition': `attachment; filename="tablero-${tipo}.csv"` },
  });
}
