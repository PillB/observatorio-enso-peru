// API del tablero estratégico, bajo /api/tablero/. Corre como Pages Function, con una base D1 propia (TABLERO_DB) y
// cuentas propias (TABLERO_USERS y la tabla `cuentas`): nada de esto se comparte con la consola de lugares.
//
//   POST canal                                sin sesión: la segunda capa cifrada entre el navegador y el servidor (tablero-canal.js)
//   POST login, POST logout, GET me           sesión de 12 horas (sesion.js)
//   GET  estado                               {externo, interno, indicadores, hechos, prospectiva, acceso} con ETag; solo quien tiene pantallas, y solo lo que ellas usan
//   GET  externo                              el documento externo solo, para comparar un hecho antes de anotarlo: quien escribe hechos externos
//   GET  ayer                                 el documento interno de hace 24 horas, para decir «ayer operaban 93»
//   GET  actualizacion     POST actualizacion  pedir una lectura de las fuentes, o por qué no se puede (tablero-actualizacion.js)
//   GET  registros?tipo=   POST registros     lo vigente de un tipo; una revisión nueva con expectedRev
//   POST registros/lote                       hasta 500 filas, todo o nada
//   GET  historial?id=     GET exportar?tipo= para el área que escribe ese tipo
//   GET  config            POST config        administrador
//   GET  cifrado           POST cifrado       administrador: cómo van los indicadores cifrados, y cifrar lo que ya estaba (tablero-cifrado-admin.js)
//   cuentas, cuentas/ingresos, cuentas/registro, cuentas/exportar   administrador (tablero-cuentas-admin.js)
//   POST invitacion                           sin sesión: la persona invitada recibe su contraseña (tablero-invitaciones.js)
//   POST ingesta/externo, /publico, /prospectiva   robot con TABLERO_INGESTA_TOKEN
//   POST ingesta/externo, /publico, /alimentos     Google Cloud con TABLERO_NUBE_TOKEN (docs/tablero/nube.md)
//   POST ingesta/tormentas, ingesta/radar     la computadora que los calcula, con TABLERO_TORMENTAS_TOKEN; tormentas, también TABLERO_TORMENTAS_RESPALDO_TOKEN
//   GET  salud                                pública: si está configurado y hace cuántas horas llegó cada documento
//   GET  tormentas, GET radar                públicas: el último documento de tormentas o del radar, o null (tablero-tormentas.js)
//   GET  publico                              pública: agua, vías y otros cuatro temas, la parte pública que manda el robot (tablero-publico.js)
//
// Ninguna respuesta sin sesión lleva un dato interno, y ningún error repite lo que se envió. Lo que se escribe en los
// registros de Cloudflare es la ruta y la clase del error, nunca su texto.

import { pedirActualizacion, seOfrece, verActualizacion } from './tablero-actualizacion.js';
import { exigirAccess } from './tablero-access.js';
import { crearTablas, esDemo, hechosDeVerdad, horaZ, leerAlCorte, leerVigentes, aRegistro, modo, ultimoDocumento } from './tablero-base.js';
import { ataSesion, canalDe, envuelve, faltaCanal, faltaSaludo, leeCuerpo, parteSellada, saludo } from './tablero-canal.js';
import { diceFalla, FallaDeCifrado } from './tablero-cifrado.js';
import { cifrarGuardados, cuentaConexion, seLeen, verCifrado } from './tablero-cifrado-admin.js';
import { guardarConfig, leerConfig, verConfig } from './tablero-config.js';
import { documentoInterno } from './tablero-documento.js';
import { hechos } from './tablero-hechos.js';
import { indicadoresInternos } from './tablero-indicadores.js';
import { guardarDocumento, recibir, tokenListo } from './tablero-ingesta.js';
import { anotaUnaVez, cuentaDe, DEL_PANEL, delSecreto, hayCuentas, limpiezaDeCuentas, rolDeSesion, sinPermisoDeAdmin, usuariosDe } from './tablero-cuentas.js';
import { RUTAS_CUENTAS } from './tablero-cuentas-admin.js';
import { desdeDonde, ingresoAnterior } from './tablero-ingresos.js';
import { invitacion } from './tablero-invitaciones.js';
import { puede, tiposEnPantallas, tiposQuePuede, veProyeccion } from './tablero-permisos.js';
import { exportar, guardarLote, guardarRegistro, listarRegistros, verHistorial } from './tablero-registros.js';
import { publico } from './tablero-publico.js';
import { alaHora } from './qa-avisos.js';
import { radar, tormentas } from './tablero-tormentas.js';
import {
  clientIp, createConsole, fail, json, noTable, sha256,
} from './sesion.js';

export const COOKIE = '__Host-tablero_session';
const MAX_CUERPO = 32 * 1024;
const MAX_LOTE = 768 * 1024;

/** `pideDatos` va solo si la cuenta puede pedirlos y el sitio está conectado al reloj: si no, la página no muestra el botón. */
const accesoDe = (u, env) => ({ pantallas: u.pantallas, interno: u.interno, ...(seOfrece(u, env) ? { pideDatos: true } : {}) });

const perfil = (usuario, u, env) => ({
  usuario, nombre: u.nombre ?? null, roles: u.roles, modo: modo(env), veTablero: u.pantallas.length > 0, ...accesoDe(u, env),
  leer: tiposQuePuede(u.roles, 'leer'), escribir: tiposQuePuede(u.roles, 'escribir'), hechos: hechosDeVerdad(env) ? 'real' : 'demo',
});

// Un token de una cuenta de la consola tiene otra huella que uno del secreto. En un despliegue anterior, que comparte la base, no se
// reconoce: ahí esa cuenta podría tener todavía los permisos que ya se le quitaron.
const marca = (u) => (u.origen === 'panel' ? DEL_PANEL : '');

const consola = createConsole({
  db: (env) => env.TABLERO_DB, cookie: COOKIE, users: delSecreto, account: cuentaDe, names: usuariosDe, extraPurge: limpiezaDeCuentas,
  mark: marca, marks: ['', DEL_PANEL],
  tables: { sessions: 'sesiones', attempts: 'intentos', audit: 'auditoria' },
  sessionRole: rolDeSesion, profile: perfil,
});

// --- Rutas propias ----------------------------------------------------------------------------------------------------

/** Responde `cuerpo`, o 304 si quien pregunta ya lo tiene. */
function conEtiqueta(request, cuerpo, etag) {
  const base = Object.fromEntries(json({}).headers);
  if (request.headers.get('If-None-Match') === etag) return new Response(null, { status: 304, headers: { ...base, ETag: etag } });
  return new Response(cuerpo, { headers: { ...base, ETag: etag } });
}

const conPantallas = (f) => (c) => (c.session.pantallas.length ? f(c) : fail(403, 'Su cuenta no tiene ninguna pantalla del tablero. Pídala a quien lo administra.'));
const conInterno = (f) => conPantallas((c) => (c.session.interno ? f(c) : fail(403, 'Su cuenta no incluye el frente interno. Pídalo a quien administra el tablero.')));

/** Del documento interno, solo lo que usan las pantallas de esa cuenta: ni registros ni faltantes de otro tipo. */
function recorta(doc, session) {
  const tipos = new Set(tiposEnPantallas(session));
  const suyos = (l) => l.filter((x) => tipos.has(x.tipo));
  return { ...doc, registros: suyos(doc.registros), faltantes: suyos(doc.faltantes) };
}

const UN_DIA = 24 * 3600e3;

/**
 * El mismo documento interno, como era hace 24 horas: a la misma hora del día, para que la diferencia no sea la hora.
 * El catálogo y la configuración son los de hoy; si no, una sede agregada hoy cambiaría el total de ayer. La hora de una
 * sede editada después se recorta a la del documento, que por contrato no lleva nada posterior a su propia hora.
 */
async function ayer({ db, env, request, session }) {
  const demo = esDemo(env);
  const ahora = Date.now() - UN_DIA;
  const hora = horaZ(ahora);
  const [pasadas, sedes, { config }] = await Promise.all([leerAlCorte(db, demo, hora), leerVigentes(db, demo, 'sede'), leerConfig(db, demo)]);
  const catalogo = sedes.map((s) => ({ ...s, corte: s.corte > hora ? hora : s.corte }));
  const registros = [...catalogo, ...pasadas.filter((f) => !['sede', 'indicador'].includes(f.tipo))].map(aRegistro);
  const doc = recorta(documentoInterno({ registros, config, demo, ahora }), session);
  return conEtiqueta(request, JSON.stringify(doc), `"${await sha256(JSON.stringify([accesoDe(session, env), registros.map((r) => [r.id, r.rev]), doc.registros.length, config, doc.faltantes]))}"`);
}

async function internoDe(db, demo, session, ahora) {
  if (!session.interno) return null;
  const [filas, { config }] = await Promise.all([leerVigentes(db, demo), leerConfig(db, demo)]);
  // Los hechos de verdad y los indicadores van en su propia pieza: aquí solo quedan los hechos de ejemplo.
  const internas = demo ? filas : filas.filter((f) => !['registro_externo', 'indicador'].includes(f.tipo));
  return recorta(documentoInterno({ registros: internas.map(aRegistro), config, demo, ahora }), session);
}

/** Una parte del documento sin su hora: cambia en cada lectura, y con ella ninguna respuesta sería «nada cambió». */
const sinHora = (parte) => JSON.stringify(parte && { ...parte, generadoEn: null });

async function estado(c) {
  const { db, env, request, session } = c;
  const acceso = accesoDe(session, env), ahora = Date.now();
  const [externo, prospectiva, interno, indicadores, anotados] = await Promise.all([
    ultimoDocumento(db, env, 'externo'), veProyeccion(session) ? ultimoDocumento(db, env, 'prospectiva') : null, internoDe(db, esDemo(env), session, ahora),
    indicadoresInternos(c, ahora),
    hechos(db, env, ahora, session), anotaUnaVez(c, 'vio', session.interno ? 'tablero-interno' : 'tablero-externo'),
  ]);
  // Los documentos de los robots se pegan tal cual: volver a leerlos gastaría la CPU del plan gratuito.
  const [suyo, cifras] = await Promise.all([parteSellada(c.canal, 'interno', interno), parteSellada(c.canal, 'indicadores', indicadores)]);
  const cuerpo = `{"externo":${externo?.cuerpo ?? 'null'},"interno":${suyo},"indicadores":${cifras},"hechos":${JSON.stringify(anotados)},"prospectiva":${prospectiva?.cuerpo ?? 'null'},"acceso":${JSON.stringify(acceso)}}`;
  // generadoEn cambia en cada lectura: fuera de la etiqueta, para que «nada cambió» se pueda responder con 304. El acceso va
  // adentro: a quien se le quitó algo no se le puede responder «nada cambió». La llave del canal también: la etiqueta va a la vista, y sin ella
  // se podría adivinar una cifra probando valores.
  const etag = `"${await sha256([c.canal?.llave, externo?.sha256, prospectiva?.sha256, sinHora(interno), sinHora(indicadores), sinHora(anotados), JSON.stringify(acceso)].join('|'))}"`;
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
  const nada = { configurado: false, horasDesdeExterno: null, horasDesdeProspectiva: null, horasDesdePublico: null, horasDesdeTormentas: null, horasDesdeRadar: null, horasDesdeAlimentos: null, indicadoresLegibles: null };
  if (!env.TABLERO_DB || !Object.keys(delSecreto(env)).length || !tokenListo(env)) return json(nada); // sin el secreto no hay cuenta de rescate
  const [legibles, e, p, u, t, r, a] = await Promise.all([seLeen(env.TABLERO_DB, env), ...['externo', 'prospectiva', 'publico', 'tormentas', 'radar', 'alimentos'].map((tipo) => ultimoDocumento(env.TABLERO_DB, env, tipo, 'generado_en'))]);
  return json({ configurado: true, horasDesdeExterno: horasDesde(e), horasDesdeProspectiva: horasDesde(p), horasDesdePublico: horasDesde(u), horasDesdeTormentas: horasDesde(t), horasDesdeRadar: horasDesde(r), horasDesdeAlimentos: horasDesde(a), indicadoresLegibles: legibles });
}

const soloAdmin = (f) => (c) => (c.session.roles.includes('admin') ? f(c) : sinPermisoDeAdmin());
const anotado = (que, f) => async (c) => {
  const r = await f(c);
  if (r.ok) await anotaUnaVez(c, 'vio', `${que}:${(c.url.searchParams.get('tipo') || c.url.searchParams.get('id') || '').slice(0, 80)}`);
  return r;
};

/** Rutas con sesión: método → función. */
const CON_SESION = {
  logout: { POST: (c) => consola.logout(c.env, c.session, c.ip) },
  me: { GET: async (c) => json({ ...perfil(c.session.username, c.session, c.env), expiresAt: c.session.expiresAt, ingresoAnterior: await ingresoAnterior(c.db, c.session) }) },
  estado: { GET: conPantallas(estado) },
  ayer: { GET: conInterno(ayer) },
  externo: { GET: oficial },
  // Su tabla es más nueva que la base en uso, y la sesión no la toca: sin esto nadie la crearía.
  actualizacion: { GET: (c) => conTablas(c.db, () => verActualizacion(c)), POST: (c) => conTablas(c.db, () => pedirActualizacion(c)) },
  registros: { GET: anotado('registros', listarRegistros), POST: guardarRegistro },
  'registros/lote': { POST: guardarLote },
  historial: { GET: anotado('historial', verHistorial) },
  exportar: { GET: exportar },
  cifrado: { GET: soloAdmin(verCifrado), POST: soloAdmin(cifrarGuardados) },
  config: { GET: soloAdmin(verConfig), POST: soloAdmin(guardarConfig) },
  ...RUTAS_CUENTAS,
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
  await alaHora(env); // y el de los reportes de problemas: sus plazos y los correos que no salieron
  return r;
}

const sinBase = () => fail(503, 'El tablero no está configurado todavía: falta la base de datos (TABLERO_DB).');

/** El canal y el cuerpo de un pedido que llega antes de la sesión, o por qué no se sigue. */
async function alSaludar(request, env, url) {
  const canal = await canalDe(request, env), falta = await faltaSaludo(env, canal);
  return falta ? { no: falta } : { canal, ...await leeCuerpo(request, url, canal, MAX_CUERPO) };
}

async function ingreso(request, env, url) {
  if (request.method !== 'POST') return fail(405, 'Método no permitido.', { Allow: 'POST' });
  const { canal, no, body } = await alSaludar(request, env, url);
  if (no) return no;
  const r = await conTablas(env.TABLERO_DB, async () => {
    if (!await hayCuentas(env)) return fail(503, 'No hay cuentas configuradas (TABLERO_USERS).');
    const si = await consola.login(env, url, body, clientIp(request), { previous: await consola.tokenHashes(request), seen: desdeDonde(request), extra: ataSesion(env, canal) });
    if (si.ok) await cuentaConexion(env.TABLERO_DB, request);
    return si;
  });
  return envuelve(r, canal);
}

async function invitado(request, env, url) {
  if (request.method !== 'POST') return fail(405, 'Método no permitido.', { Allow: 'POST' });
  const { canal, no, body } = await alSaludar(request, env, url);
  if (no) return no;
  return envuelve(await conTablas(env.TABLERO_DB, () => invitacion({ request, env, body, consola })), canal);
}

const SIN_SESION = { login: ingreso, invitacion: invitado, canal: saludo };
/** `estado` cifra por partes, y `externo` es público. */
const SIN_ENVOLVER = new Set(['estado', 'externo']);

/**
 * La página dice qué cuenta muestra. En una computadora compartida, otra pestaña puede haber cambiado la sesión: sin esto,
 * lo que escribió una persona quedaría firmado por otra.
 */
export function otraCuenta(request, session) {
  const muestra = request.headers.get('X-Tablero-Usuario');
  return muestra === null || muestra === session.username ? null
    : json({ error: 'En este navegador entró otra cuenta. Entre otra vez con la suya: no se guardó nada.', otraCuenta: true }, 409);
}

/** La sesión del tablero, para lo que la comparte sin ser del tablero (los reportes, qa.js). null si no entró nadie o falta la base. */
export const sesionDelTablero = async (request, env) => (env.TABLERO_DB ? conTablas(env.TABLERO_DB, () => consola.currentSession(request, env)) : null);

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
  const c = { request, env, url, db, session, consola, canal: ruta === 'logout' ? null : await canalDe(request, env, session.tokenHash), ip: clientIp(request), body: null };
  const no = await recibe(c, ruta);
  if (no) return no;
  const r = await metodos[request.method](c);
  if (r.status === 403) await anotaUnaVez(c, 'sin-permiso', ruta); // quien prueba puertas que no son suyas deja rastro
  return SIN_ENVOLVER.has(ruta) ? r : envuelve(r, c.canal);
}

/** Deja el cuerpo en `c.body`. Devuelve por qué no se sigue, o null. */
async function recibe(c, ruta) {
  const falta = ruta === 'logout' ? null : await faltaCanal(c.request, c.env, c.session, c.canal);
  if (falta || c.request.method !== 'POST') return falta;
  const { no, body } = await leeCuerpo(c.request, c.url, c.canal, ruta === 'registros/lote' ? MAX_LOTE : MAX_CUERPO);
  c.body = body;
  return no;
}

/** Lo que se lee sin cuenta. Ninguna de estas rutas recibe parámetros: qué documento devuelven está escrito aquí. */
const PUBLICAS = { salud, publico, tormentas, radar };

/** Cloudflare deja abierto cada despliegue anterior en su propia dirección, y un secreto que cambia vale desde el siguiente: en los de antes, una
 *  clave ya anulada seguiría entrando y guardando en la misma base. Ahí solo responde lo público. */
export const esDeOtroDespliegue = (url) => /^[^.]+\.[^.]+\.pages\.dev$/.test(url.hostname);

async function atender(request, env, url, ruta) {
  if (request.method === 'GET' && Object.hasOwn(PUBLICAS, ruta)) {
    const responde = () => PUBLICAS[ruta](env, request);
    return env.TABLERO_DB ? conTablas(env.TABLERO_DB, responde) : responde();
  }
  if (esDeOtroDespliegue(url)) return fail(403, `Esta es la dirección de un despliegue. Para entrar o enviar datos use la del sitio: ${url.hostname.replace(/^[^.]+\./, '')}`);
  const robot = ruta.match(/^ingesta\/(externo|publico|alimentos|prospectiva|tormentas|radar)$/);
  if (robot) return ingesta(request, env, robot[1]);
  const no = await exigirAccess(request, env);
  if (no) return no;
  if (!env.TABLERO_DB) return sinBase();
  return Object.hasOwn(SIN_SESION, ruta) ? SIN_SESION[ruta](request, env, url) : conSesion(request, env, url, ruta);
}

const CUPO = /exceeded D1's free tier/i;

function deCifrado(e, ruta) {
  console.error('tablero', ruta, 'cifrado', e.clase, e.cual); // qué llave o qué fila, nunca un valor
  return fail(503, diceFalla(e));
}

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
    return (e instanceof FallaDeCifrado ? deCifrado : deError)(e, Object.hasOwn(CON_SESION, ruta) ? ruta : 'otra');
  }
}
