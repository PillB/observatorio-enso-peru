// El canal, del lado del navegador: se saluda al ingresar, y desde ahí cada pedido al Tablero va y vuelve cifrado. Qué es: canal-base.js.
//
// La llave se guarda en IndexedDB y no en localStorage: ahí queda como una llave que sirve para usarla y no para leerla. Las demás pestañas usan la misma.
// Nunca se ingresa sin cifrar por una falla: solo si el servidor dice que no tiene canal.
import { abre, aB64, aClave, acuerda, atadura, CABECERA, CURVA, deB64, FallaDeCanal, LARGOS, sella, SELLADO } from './canal-base.js';

const BASE = 'tablero-canal', TIENDA = 'canal', CUAL = 'actual', LENTA = 2000;
const API = /\/api\/tablero\//, SALUDAN = /\/api\/tablero\/(login|invitacion)$/, SALIR = /\/api\/tablero\/logout$/;
const PARTES = ['interno', 'indicadores'];

// --- Dónde se guarda -------------------------------------------------------------------------------------------------

const deIdb = (r) => new Promise((listo, mal) => { r.onsuccess = () => listo(r.result); r.onerror = () => mal(r.error); });
async function enTienda(modo, que) {
  const pide = indexedDB.open(BASE, 1);
  pide.onupgradeneeded = () => pide.result.createObjectStore(TIENDA);
  const db = await deIdb(pide);
  try { return await deIdb(que(db.transaction(TIENDA, modo).objectStore(TIENDA))); } finally { db.close(); }
}
/** IndexedDB a veces no contesta: no se espera más de dos segundos. */
const conTope = (p) => new Promise((listo, mal) => { setTimeout(mal, LENTA, new Error('IndexedDB no contesta')); p.then(listo, mal); });
const tienda = (modo, que) => conTope(enTienda(modo, que));

let aqui = null; // si el navegador no deja guardar, sirve mientras viva esta página
/** Con null, lo olvida. */
async function guarda(canal) {
  aqui = null;
  try {
    await tienda('readwrite', (t) => (canal ? t.put(canal, CUAL) : t.delete(CUAL)));
  } catch (x) {
    console.warn('Tablero, canal: el navegador no dejó guardar la llave. Otra pestaña pedirá ingresar.', x);
    aqui = canal;
  }
}
const actual = async () => aqui ?? await tienda('readonly', (t) => t.get(CUAL)).catch(() => null) ?? null;

// --- El saludo -------------------------------------------------------------------------------------------------------

const SIN_CANAL = 'No se pudo preparar la conexión cifrada. Vuelva a intentar; si sigue igual, actualice su navegador.';
const falla = (clase, x) => { console.error('Tablero, canal:', clase, x ?? ''); return new FallaDeCanal(SIN_CANAL, clase); };

async function llavesNuevas() {
  const [{ ml_kem768 }, par] = await Promise.all([import('../terceros/ml-kem-768.js'), crypto.subtle.generateKey(CURVA, false, ['deriveBits'])]);
  const kem = ml_kem768.keygen();
  return { ml_kem768, kem, par, punto: new Uint8Array(await crypto.subtle.exportKey('raw', par.publicKey)) };
}

async function termina({ ml_kem768, kem, par, punto }, r) {
  const cifrado = deB64(r.kem), ajena = deB64(r.punto);
  if (cifrado?.length !== LARGOS.cifradoKem || ajena?.length !== LARGOS.punto || !r.boleto) throw new Error('respuesta incompleta');
  const llave = await acuerda({ kem: ml_kem768.decapsulate(cifrado, kem.secretKey), suya: par.privateKey, ajena, dicho: [kem.publicKey, punto, cifrado, ajena] });
  return { clave: await aClave(llave), boleto: r.boleto };
}

/** `canal`: el nuevo, o null si el servidor dice que no tiene. `no`: la respuesta, si no quiso. Sin red, lanza lo mismo que fetch. */
async function saluda(url, signal) {
  const mias = await llavesNuevas().catch((x) => { throw falla('sin-llaves', x); });
  const r = await fetch(new URL('canal', url), { method: 'POST', signal, credentials: 'same-origin', cache: 'no-store', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ kem: aB64(mias.kem.publicKey), punto: aB64(mias.punto) }) });
  if (!r.ok) return { no: r };
  const data = await r.json().catch(() => ({}));
  if (data.canal === null) return { canal: null };
  return { canal: await termina(mias, data).catch((x) => { throw falla('no-cierra', x); }) };
}

// --- Los pedidos -----------------------------------------------------------------------------------------------------

async function alIr(canal, url, init) {
  const metodo = init.method ?? 'GET', headers = { ...init.headers, [CABECERA]: canal.boleto };
  if (init.body === undefined) return { ...init, headers };
  return { ...init, headers: { ...headers, 'Content-Type': SELLADO }, body: await sella(canal.clave, atadura('ida', metodo, url), init.body) };
}

/** La respuesta con su cuerpo a la vista. Lo que el servidor manda sin cifrar (un 304, un error antes de la sesión) pasa igual. */
async function alVolver(canal, url, metodo, r) {
  if (!canal || !r.headers.get(CABECERA)) return r;
  const texto = await abre(canal.clave, atadura('vuelta', metodo, url), new Uint8Array(await r.arrayBuffer()));
  return new Response(texto, { status: r.status, headers: r.headers });
}

async function alIngresar(canal, r) {
  if (!r.ok) return r;
  const { canal: boleto } = await r.clone().json().catch(() => ({}));
  await guarda(canal && boleto ? { clave: canal.clave, boleto } : null);
  return r;
}

/** Salir no lleva nada que cifrar, y tiene que poderse aunque el canal ya no sirva. */
async function sale(url, init) {
  const r = await fetch(url, init);
  if (r.ok) await guarda(null);
  return r;
}

/** Como `fetch`, para las rutas del Tablero: cifra lo que va y abre lo que vuelve. `init.body`, si hay, es un texto JSON. Otra dirección pasa tal cual. */
export async function pide(donde, init = {}) {
  const url = new URL(donde, location.href);
  if (!API.test(url.pathname)) return fetch(url, init);
  if (SALIR.test(url.pathname)) return sale(url, init);
  const { canal, no } = SALUDAN.test(url.pathname) ? await saluda(url, init.signal) : { canal: await actual() };
  if (no) return no; // un 503, por ejemplo: se dice ese, y la contraseña no salió
  const r = await alVolver(canal, url, init.method ?? 'GET', await fetch(url, canal ? await alIr(canal, url, init) : init));
  return url.pathname.endsWith('/login') ? alIngresar(canal, r) : Object.assign(r, { canal });
}

/** El JSON de `estado`, con las partes cifradas ya abiertas. `r`: lo que devolvió `pide`. */
export async function abrePartes(donde, r) {
  const url = new URL(donde, location.href), doc = await r.json();
  await Promise.all(PARTES.filter((p) => doc?.[p]?.canal).map(async (p) => { doc[p] = JSON.parse(await abre(r.canal?.clave, atadura('vuelta', 'GET', url, p), deB64(doc[p].c))); }));
  return doc;
}
