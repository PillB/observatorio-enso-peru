// El canal, del lado del servidor: saludar, leer el boleto y sellar las respuestas. Qué es y cómo se acuerda la llave: public/assets/js/tablero/canal-base.js.
//
// El servidor no guarda nada: la llave del canal vuelve en cada pedido dentro del «boleto», cifrado con otra que sale de TABLERO_CIFRADO. Al ingresar, el boleto queda
// atado a esa sesión. Por eso una cookie copiada no alcanza para ver las cifras: falta la llave, que no salió del navegador de quien ingresó.
//
// Sin TABLERO_CIFRADO no hay canal, y todo sigue como antes de tenerlo. Con TABLERO_CANAL=no tampoco: es la salida si la red de alguien no deja pasar lo cifrado.
import { ml_kem768 } from '../../public/assets/js/terceros/ml-kem-768.js';
import { abre, aB64, aClave, acuerda, atadura, CABECERA, CURVA, deB64, FallaDeCanal, LARGOS, sella, SELLADO } from '../../public/assets/js/tablero/canal-base.js';
import { checkWrite, fail, json, otherOrigin, readJson } from './sesion.js';
import { FallaDeCifrado, llavero } from './tablero-cifrado.js';
import { puede, tiposEnPantallas } from './tablero-permisos.js';

const SALUDO_MS = 10 * 60e3; // entre el saludo y el ingreso: alcanza para una red lenta
const DEL_BOLETO = 'boleto';

const NINGUNA = { activa: null, canales: new Map() };
/** Con el secreto mal escrito no hay canal, pero se puede ingresar: la consola es donde se ve qué le pasa. Las cifras igual no salen: tampoco se pueden leer. */
const conLlaves = (env) => llavero(env).catch((e) => { if (e instanceof FallaDeCifrado) return NINGUNA; throw e; });
const llaves = async (env) => (String(env.TABLERO_CANAL || '').trim().toLowerCase() === 'no' ? NINGUNA : conLlaves(env));

// --- El boleto -------------------------------------------------------------------------------------------------------

/** {llave, sesion, vence} → «huella.base64». La huella dice con cuál de las llaves de TABLERO_CIFRADO se hizo. */
async function hazBoleto(env, datos) {
  const { activa } = await llaves(env);
  return `${activa.huella}.${aB64(await sella(activa.canal, DEL_BOLETO, JSON.stringify(datos)))}`;
}

async function leeBoleto(env, texto) {
  const [huella, cifrado] = String(texto || '').split('.'), { canales } = await llaves(env), clave = canales.get(huella);
  if (!clave || !cifrado) return null;
  return JSON.parse(await abre(clave, DEL_BOLETO, deB64(cifrado)).catch((e) => { if (e instanceof FallaDeCanal) return 'null'; throw e; }));
}

/** El canal de este pedido, o null. Con `sesion` (la huella de su token) tiene que ser el de esa sesión; sin ella, uno recién saludado. */
export async function canalDe(request, env, sesion = null) {
  const b = await leeBoleto(env, request.headers.get(CABECERA));
  if (!b || b.sesion !== sesion || (b.vence && b.vence < Date.now())) return null;
  return { llave: b.llave, clave: await aClave(deB64(b.llave)), metodo: request.method, url: new URL(request.url) };
}

/** Lo que el ingreso agrega a su respuesta: el mismo canal, ya atado a la sesión que se abrió. */
export const ataSesion = (env, canal) => async (sesion) => (canal ? { canal: await hazBoleto(env, { llave: canal.llave, sesion }) } : {});

// --- El saludo -------------------------------------------------------------------------------------------------------

const del = (texto, largo) => { const b = deB64(texto); return b?.length === largo ? b : null; };

async function responde(kemSuya, puntoSuyo) {
  const { cipherText, sharedSecret } = ml_kem768.encapsulate(kemSuya), par = await crypto.subtle.generateKey(CURVA, false, ['deriveBits']);
  const punto = new Uint8Array(await crypto.subtle.exportKey('raw', par.publicKey));
  return { kem: cipherText, punto, llave: await acuerda({ kem: sharedSecret, suya: par.privateKey, ajena: puntoSuyo, dicho: [kemSuya, puntoSuyo, cipherText, punto] }) };
}

/** POST canal {kem, punto} → {kem, punto, boleto}; {canal: null} si este sitio no tiene canal. Sin sesión: se saluda antes de ingresar. */
export async function saludo(request, env, url) {
  if (request.method !== 'POST') return fail(405, 'Método no permitido.', { Allow: 'POST' });
  const no = checkWrite(request, url);
  if (no) return no;
  const body = await readJson(request, 8 * 1024);
  if (!(await llaves(env)).activa) return json({ canal: null });
  const kem = del(body.kem, LARGOS.llaveKem), punto = del(body.punto, LARGOS.punto);
  const r = kem && punto && await responde(kem, punto).catch(() => null); // una llave que no es válida
  if (!r) return fail(400, 'El saludo del canal está mal armado.');
  return json({ kem: aB64(r.kem), punto: aB64(r.punto), boleto: await hazBoleto(env, { llave: aB64(r.llave), sesion: null, vence: Date.now() + SALUDO_MS }) });
}

// --- Quién lo necesita -----------------------------------------------------------------------------------------------

const DEL_CANAL = 'indicador', AHORA = 'las cifras internas ahora viajan con un cifrado propio.';
const veCifras = ({ roles, ...u }) => puede(roles, 'leer', DEL_CANAL) || puede(roles, 'escribir', DEL_CANAL) || tiposEnPantallas({ roles, ...u }).includes(DEL_CANAL);
const venCifrado = (request) => request.headers.get('Content-Type') === SELLADO; // con un canal de otra sesión: no se puede abrir
/** Null si puede seguir. Quien ve o carga los indicadores entra siempre por el canal: así no hay un camino sin cifrar que se use sin notarlo. */
export async function faltaCanal(request, env, session, canal) {
  if (canal || !(venCifrado(request) || (veCifras(session) && (await llaves(env)).activa))) return null;
  return json({ error: `Vuelva a entrar: ${AHORA}`, sinCanal: true }, 401);
}

/** Lo mismo antes de la sesión. Una página abierta desde antes de publicarse el canal mandaría la contraseña a la vista, y la sesión no le serviría. */
export async function faltaSaludo(env, canal) {
  if (canal || !(await llaves(env)).activa) return null;
  return json({ error: `Recargue la página y vuelva a entrar: ${AHORA}`, sinCanal: true }, 401);
}

// --- Los mensajes ----------------------------------------------------------------------------------------------------

const grande = () => Object.assign(new Error('grande'), { status: 413 });
async function leeSellado(request, canal, maximo) {
  if (Number(request.headers.get('Content-Length') || 0) > maximo) throw grande();
  const b = new Uint8Array(await request.arrayBuffer());
  if (b.length > maximo) throw grande();
  const body = JSON.parse(await abre(canal.clave, atadura('ida', canal.metodo, canal.url), b));
  return body && typeof body === 'object' && !Array.isArray(body) ? body : {};
}

/** {body} o {no}. Con canal, solo se acepta cifrado: uno a la vista sería una página que dejó de cifrar sin decirlo. */
export async function leeCuerpo(request, url, canal, maximo) {
  const no = canal ? otherOrigin(request, url) : checkWrite(request, url);
  if (no) return { no };
  if (!canal) return { no, body: await readJson(request, maximo) };
  if (request.headers.get('Content-Type') !== SELLADO) return { no: fail(400, 'Ese pedido llegó sin cifrar. Recargue la página: no se guardó nada.') };
  try {
    return { no: null, body: await leeSellado(request, canal, maximo) };
  } catch (e) {
    if (!(e instanceof FallaDeCanal)) throw e;
    console.error('tablero', 'canal', e.clase);
    return { no: fail(400, `${e.message} No se guardó nada. Recargue la página.`) };
  }
}

/** La misma respuesta con su cuerpo cifrado. Sin canal o sin cuerpo, tal cual. */
export async function envuelve(r, canal) {
  if (!canal || !r.body) return r;
  const headers = new Headers(r.headers);
  headers.set('Content-Type', SELLADO);
  headers.set(CABECERA, '1');
  return new Response(await sella(canal.clave, atadura('vuelta', canal.metodo, canal.url), await r.text()), { status: r.status, headers });
}

/** Una parte de una respuesta grande, en JSON: cifrar también los documentos públicos les quitaría la compresión, que los deja en la octava parte. */
export async function parteSellada(canal, nombre, valor) {
  const texto = JSON.stringify(valor);
  return canal && valor ? JSON.stringify({ canal: 1, c: aB64(await sella(canal.clave, atadura('vuelta', canal.metodo, canal.url, nombre), texto)) }) : texto;
}
