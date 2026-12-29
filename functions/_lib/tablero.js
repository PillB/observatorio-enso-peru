// API del tablero estratégico, bajo /api/tablero/. Corre como Pages Function, con una base D1 propia (TABLERO_DB) y
// cuentas propias (TABLERO_USERS): nada de esto se comparte con la consola de lugares.
//
//   POST login, POST logout, GET me           sesión de 12 horas (sesion.js)
//   GET  estado                               {externo, interno, hechos, prospectiva} con ETag; solo quien lee los nueve tipos
//   GET  externo                              el documento externo solo, para comparar un hecho antes de anotarlo: quien escribe hechos externos
//   GET  ayer                                 el documento interno de hace 24 horas, para decir «ayer operaban 93»
//   GET  registros?tipo=   POST registros     lo vigente de un tipo; una revisión nueva con expectedRev
//   POST registros/lote                       hasta 500 filas, todo o nada
//   GET  historial?id=     GET exportar?tipo= para el área que escribe ese tipo
//   GET  config            POST config        administrador
//   POST ingesta/externo, /publico, /prospectiva   robot con TABLERO_INGESTA_TOKEN
//   POST ingesta/tormentas, ingesta/radar     la computadora que los calcula, con TABLERO_TORMENTAS_TOKEN; tormentas, también TABLERO_TORMENTAS_RESPALDO_TOKEN
//   GET  salud                                pública: si está configurado y hace cuántas horas llegó cada documento
//   GET  tormentas, GET radar                públicas: el último documento de tormentas o del radar, o null (tablero-tormentas.js)
//   GET  publico                              pública: agua, vías y otros cuatro temas, la parte pública que manda el robot (tablero-publico.js)
//
// Ninguna respuesta sin sesión lleva un dato interno, y ningún error repite lo que se envió. Lo que se escribe en los
// registros de Cloudflare es la ruta y la clase del error, nunca su texto.

import { exigirAccess } from './tablero-access.js';
import { crearTablas, esDemo, hechosDeVerdad, horaZ, leerAlCorte, leerVigentes, aRegistro, modo, ultimoDocumento } from './tablero-base.js';
import { guardarConfig, leerConfig, verConfig } from './tablero-config.js';
import { documentoInterno } from './tablero-documento.js';
import { hechos } from './tablero-hechos.js';
import { guardarDocumento, recibir, tokenListo } from './tablero-ingesta.js';
import { puede, ROLES, tiposQuePuede, veTodo } from './tablero-permisos.js';
import { exportar, guardarLote, guardarRegistro, listarRegistros, verHistorial } from './tablero-registros.js';
import { publico } from './tablero-publico.js';
import { radar, tormentas } from './tablero-tormentas.js';
import {
  checkWrite, clientIp, createConsole, fail, json, noTable, readJson, readUsers, sha256,
} from './sesion.js';

export const COOKIE = '__Host-tablero_session';
const MAX_CUERPO = 32 * 1024;
const MAX_LOTE = 768 * 1024;

const rolesDe = (v) => ({ roles: ROLES.filter((r) => Array.isArray(v?.roles) && v.roles.includes(r)) });

/** Cuentas del secreto TABLERO_USERS: {"usuario": {"hash": "…", "roles": ["canales"]}}. Sin roles válidos, no entra. */
export const cuentas = (env) => Object.fromEntries(Object.entries(readUsers(env.TABLERO_USERS, rolesDe)).filter(([, u]) => u.roles.length));

const perfil = (usuario, u, env) => ({
  usuario, roles: u.roles, modo: modo(env), veTablero: veTodo(u.roles),
  leer: tiposQuePuede(u.roles, 'leer'), escribir: tiposQuePuede(u.roles, 'escribir'), hechos: hechosDeVerdad(env) ? 'real' : 'demo',
});

const consola = createConsole({
  db: (env) => env.TABLERO_DB, cookie: COOKIE, users: cuentas,
  tables: { sessions: 'sesiones', attempts: 'intentos', audit: 'auditoria' },
  sessionRole: (u) => u.roles.join(','), profile: perfil,
});

// --- Rutas propias ----------------------------------------------------------------------------------------------------

/** Responde `cuerpo`, o 304 si quien pregunta ya lo tiene. */
function conEtiqueta(request, cuerpo, etag) {
  const base = Object.fromEntries(json({}).headers);
  if (request.headers.get('If-None-Match') === etag) return new Response(null, { status: 304, headers: { ...base, ETag: etag } });
  return new Response(cuerpo, { headers: { ...base, ETag: etag } });
}

const soloQuienVeTodo = (f) => (c) => (veTodo(c.session.roles) ? f(c) : fail(403, 'Su cuenta no ve el tablero completo. Pida el rol de lectura.'));

const UN_DIA = 24 * 3600e3;

/**
 * El mismo documento interno, como era hace 24 horas: a la misma hora del día, para que la diferencia no sea la hora.
 * El catálogo y la configuración son los de hoy; si no, una sede agregada hoy cambiaría el total de ayer. La hora de una
 * sede editada después se recorta a la del documento, que por contrato no lleva nada posterior a su propia hora.
 */
async function ayer({ db, env, request }) {
  const demo = esDemo(env);
  const ahora = Date.now() - UN_DIA;
  const hora = horaZ(ahora);
  const [pasadas, sedes, { config }] = await Promise.all([leerAlCorte(db, demo, hora), leerVigentes(db, demo, 'sede'), leerConfig(db, demo)]);
  const catalogo = sedes.map((s) => ({ ...s, corte: s.corte > hora ? hora : s.corte }));
  const registros = [...catalogo, ...pasadas.filter((f) => f.tipo !== 'sede')].map(aRegistro);
  const doc = documentoInterno({ registros, config, demo, ahora });
  return conEtiqueta(request, JSON.stringify(doc), `"${await sha256(JSON.stringify([registros.map((r) => [r.id, r.rev]), doc.registros.length, config, doc.faltantes]))}"`);
}

async function estado({ db, env, request }) {
  const demo = esDemo(env);
  const ahora = Date.now();
  const [externo, prospectiva, filas, { config }, anotados] = await Promise.all([
    ultimoDocumento(db, env, 'externo'), ultimoDocumento(db, env, 'prospectiva'),
    leerVigentes(db, demo), leerConfig(db, demo), hechos(db, env, ahora),
  ]);
  // Los hechos de verdad van en su propia pieza: aquí solo quedan los de ejemplo.
  const internas = demo ? filas : filas.filter((f) => f.tipo !== 'registro_externo');
  const interno = documentoInterno({ registros: internas.map(aRegistro), config, demo, ahora });
  // Los documentos de los robots se pegan tal cual: volver a leerlos gastaría la CPU del plan gratuito.
  const cuerpo = `{"externo":${externo?.cuerpo ?? 'null'},"interno":${JSON.stringify(interno)},"hechos":${JSON.stringify(anotados)},"prospectiva":${prospectiva?.cuerpo ?? 'null'}}`;
  // generadoEn cambia en cada lectura: fuera de la etiqueta, para que «nada cambió» se pueda responder con 304.
  const etag = `"${await sha256([externo?.sha256, prospectiva?.sha256, JSON.stringify({ ...interno, generadoEn: null }), JSON.stringify({ ...anotados, generadoEn: null })].join('|'))}"`;
  return conEtiqueta(request, cuerpo, etag);
}

/** Lo oficial tal como llegó. La comparación con lo que se anota la hace el navegador: abrir 1 MB aquí pasaría la CPU del plan gratuito. */
async function oficial({ db, env, request, session }) {
  if (!puede(session.roles, 'escribir', 'registro_externo')) return fail(403, 'Esto es para quien anota hechos externos. Pida ese permiso a quien administra el tablero.');
  const doc = await ultimoDocumento(db, env, 'externo');
  return conEtiqueta(request, doc?.cuerpo ?? 'null', `"${doc?.sha256 ?? 'nada'}"`);
}

const horasDesde = (f) => (f ? Math.max(0, Math.round((Date.now() - Date.parse(f.generado_en)) / 36e3) / 100) : null); // centésimas: la vigilancia avisa a las 3 h 01 min

async function salud(env) {
  const nada = { configurado: false, horasDesdeExterno: null, horasDesdeProspectiva: null, horasDesdePublico: null, horasDesdeTormentas: null, horasDesdeRadar: null };
  if (!env.TABLERO_DB || !Object.keys(cuentas(env)).length || !tokenListo(env)) return json(nada);
  const [e, p, u, t, r] = await Promise.all(['externo', 'prospectiva', 'publico', 'tormentas', 'radar'].map((tipo) => ultimoDocumento(env.TABLERO_DB, env, tipo, 'generado_en')));
  return json({ configurado: true, horasDesdeExterno: horasDesde(e), horasDesdeProspectiva: horasDesde(p), horasDesdePublico: horasDesde(u), horasDesdeTormentas: horasDesde(t), horasDesdeRadar: horasDesde(r) });
}

const soloAdmin = (f) => (c) => (c.session.roles.includes('admin') ? f(c) : fail(403, 'Solo quien administra el tablero puede hacer esto.'));

/** Rutas con sesión: método → función. */
const CON_SESION = {
  logout: { POST: (c) => consola.logout(c.env, c.session, c.ip) },
  me: { GET: (c) => json({ ...perfil(c.session.username, c.session, c.env), expiresAt: c.session.expiresAt }) },
  estado: { GET: soloQuienVeTodo(estado) },
  ayer: { GET: soloQuienVeTodo(ayer) },
  externo: { GET: oficial },
  registros: { GET: listarRegistros, POST: guardarRegistro },
  'registros/lote': { POST: guardarLote },
  historial: { GET: verHistorial },
  exportar: { GET: exportar },
  config: { GET: soloAdmin(verConfig), POST: soloAdmin(guardarConfig) },
};

/** Si la base está recién creada, crea las tablas y repite. Todo se escribe en transacciones: nada queda a medias. */
async function conTablas(db, f) {
  try {
    return await f();
  } catch (e) {
    if (!noTable(e)) throw e;
    await crearTablas(db);
    return f();
  }
}

async function ingesta(request, env, tipo) {
  if (request.method !== 'POST') return fail(405, 'Método no permitido.', { Allow: 'POST' });
  const envio = await recibir(request, env, tipo);
  if (envio.no) return envio.no;
  if (!env.TABLERO_DB) return sinBase();
  const r = await conTablas(env.TABLERO_DB, () => guardarDocumento(env.TABLERO_DB, env, envio));
  await consola.purge(env); // el robot de cada hora es el reloj de la limpieza del registro
  return r;
}

const sinBase = () => fail(503, 'El tablero no está configurado todavía: falta la base de datos (TABLERO_DB).');

async function ingreso(request, env, url) {
  if (request.method !== 'POST') return fail(405, 'Método no permitido.', { Allow: 'POST' });
  const no = checkWrite(request, url);
  if (no) return no;
  if (!Object.keys(cuentas(env)).length) return fail(503, 'No hay cuentas configuradas (TABLERO_USERS).');
  const body = await readJson(request, MAX_CUERPO);
  return conTablas(env.TABLERO_DB, () => consola.login(env, url, body, clientIp(request)));
}

/**
 * La página dice qué cuenta muestra. En una computadora compartida, otra pestaña puede haber cambiado la sesión: sin esto,
 * lo que escribió una persona quedaría firmado por otra.
 */
function otraCuenta(request, session) {
  const muestra = request.headers.get('X-Tablero-Usuario');
  return muestra === null || muestra === session.username ? null
    : json({ error: 'En este navegador entró otra cuenta. Entre otra vez con la suya: no se guardó nada.', otraCuenta: true }, 409);
}

/** El orden importa: primero la sesión, así una ruta inventada tampoco dice nada a quien no entró. */
async function conSesion(request, env, url, ruta) {
  const db = env.TABLERO_DB;
  const session = await conTablas(db, () => consola.currentSession(request, env));
  if (!session) return fail(401, 'Inicie sesión.');
  const cambio = otraCuenta(request, session);
  if (cambio) return cambio;
  const metodos = Object.hasOwn(CON_SESION, ruta) ? CON_SESION[ruta] : null;
  if (!metodos) return fail(404, 'No existe.');
  if (!Object.hasOwn(metodos, request.method)) return fail(405, 'Método no permitido.', { Allow: Object.keys(metodos).join(', ') });
  const c = { request, env, url, db, session, consola, ip: clientIp(request), body: null };
  if (request.method === 'POST') {
    const no = checkWrite(request, url);
    if (no) return no;
    c.body = await readJson(request, ruta === 'registros/lote' ? MAX_LOTE : MAX_CUERPO);
  }
  return metodos[request.method](c);
}

/** Lo que se lee sin cuenta. Ninguna de estas rutas recibe parámetros: qué documento devuelven está escrito aquí. */
const PUBLICAS = { salud, publico, tormentas, radar };

/** Cloudflare deja abierto cada despliegue anterior en su propia dirección, y un secreto que cambia vale desde el siguiente: en los de antes, una
 *  clave ya anulada seguiría guardando en la misma base. */
const esDeOtroDespliegue = (url) => /^[^.]+\.[^.]+\.pages\.dev$/.test(url.hostname);

async function atender(request, env, url, ruta) {
  if (request.method === 'GET' && Object.hasOwn(PUBLICAS, ruta)) {
    const responde = () => PUBLICAS[ruta](env, request);
    return env.TABLERO_DB ? conTablas(env.TABLERO_DB, responde) : responde();
  }
  const robot = ruta.match(/^ingesta\/(externo|publico|prospectiva|tormentas|radar)$/);
  if (robot) return esDeOtroDespliegue(url) ? fail(403, 'Los documentos se envían a la dirección del sitio, no a la de un despliegue.') : ingesta(request, env, robot[1]);
  const no = await exigirAccess(request, env);
  if (no) return no;
  if (!env.TABLERO_DB) return sinBase();
  return ruta === 'login' ? ingreso(request, env, url) : conSesion(request, env, url, ruta);
}

const CUPO = /exceeded D1's free tier/i;

function deError(e, ruta) {
  if (e?.status === 400) return fail(400, 'JSON inválido.');
  if (e?.status === 413) return fail(413, 'Solicitud demasiado grande.');
  const cupo = CUPO.test(String(e?.message));
  console.error('tablero', ruta, cupo ? 'cupo-d1' : String(e?.name || 'Error'));
  return cupo ? fail(503, 'La base llegó a su límite diario gratuito. Vuelve a responder a las 19:00 de Lima.')
    : fail(503, 'La base de datos no responde. Lo que escribió sigue en su pantalla: vuelva a intentarlo en un minuto.');
}

export async function handle(request, env) {
  const url = new URL(request.url);
  const ruta = url.pathname.replace(/^\/api\/tablero\/?/, '').replace(/\/$/, '');
  try {
    return await atender(request, env, url, ruta);
  } catch (e) {
    return deError(e, Object.hasOwn(CON_SESION, ruta) ? ruta : 'otra');
  }
}
