// Lo que comparten las pruebas del tablero: un entorno con base falsa, cuentas inventadas y solicitudes ya armadas.
import { readFileSync } from 'node:fs';

import { hashPassword, sha256 } from '../../../functions/_lib/sesion.js';
import { olvidarDistritos } from '../../../functions/_lib/tablero-registros.js';
import { COOKIE, handle } from '../../../functions/_lib/tablero.js';
import { abre, aB64, aClave, acuerda, atadura, CABECERA, CURVA, deB64, sella, SELLADO } from '../../../public/assets/js/tablero/canal-base.js';
import { ml_kem768 } from '../../../public/assets/js/terceros/ml-kem-768.js';
import { FakeD1 } from './fake-d1.mjs';

export const ORIGEN = 'https://enso-peru.pages.dev';
export const TOKEN = 'token-de-prueba-para-el-robot-0123456789';
export const TOKEN_TORMENTAS = 'token-de-prueba-para-tormentas-0123456789';
export const ROLES = ['lectura', 'canales', 'mantenimiento', 'personas', 'seguridad', 'gestion_riesgo', 'seguimiento', 'externo', 'pedir_datos', 'admin'];
const CONTRATO = new URL('../../../docs/tablero/contrato/ejemplos/', import.meta.url);
export const ejemplo = (nombre) => JSON.parse(readFileSync(new URL(`${nombre}.json`, CONTRATO), 'utf8'));
const DISTRITOS = { districts: { 200101: 'Piura', 200601: 'Sullana', 140101: 'Chiclayo' } };

let hash = null;
/** Una cuenta por rol (usuario = rol) con la misma contraseña, más las de `otras`. */
export async function entorno(otras = {}, extra = {}) {
  hash ||= await hashPassword('clave-1');
  olvidarDistritos();
  const cuentas = { ...Object.fromEntries(ROLES.map((r) => [r, { hash, roles: [r] }])), ...Object.fromEntries(Object.entries(otras).map(([n, roles]) => [n, { hash, roles }])) };
  return {
    TABLERO_DB: new FakeD1(), TABLERO_USERS: JSON.stringify(cuentas), TABLERO_INGESTA_TOKEN: TOKEN, TABLERO_TORMENTAS_TOKEN: TOKEN_TORMENTAS,
    ASSETS: { fetch: async () => new Response(JSON.stringify(DISTRITOS)) }, ...extra,
  };
}

const enTexto = (body) => (typeof body === 'string' || body === undefined || body instanceof Uint8Array ? body : JSON.stringify(body));

// --- El canal, como lo haría el navegador. Las pruebas de `tablero_canal.test.mjs` usan el de verdad (canal.js); aquí solo hace falta pasar. ---

const CANALES = new Map(); // cookie → {canal, usuario, clave, sigue}
async function saluda(env) {
  const kem = ml_kem768.keygen(), par = await crypto.subtle.generateKey(CURVA, false, ['deriveBits']), punto = new Uint8Array(await crypto.subtle.exportKey('raw', par.publicKey));
  const r = await (await directo(env, 'canal', { method: 'POST', body: { kem: aB64(kem.publicKey), punto: aB64(punto) } })).json();
  if (!r.boleto) return null;
  const [cifrado, ajena] = [r.kem, r.punto].map(deB64);
  return { boleto: r.boleto, clave: await aClave(await acuerda({ kem: ml_kem768.decapsulate(cifrado, kem.secretKey), suya: par.privateKey, ajena, dicho: [kem.publicKey, punto, cifrado, ajena] })) };
}

/** `estado` no viene envuelto: se abren sus partes cifradas. */
async function conPartes(canal, url, r) {
  const doc = await r.json();
  for (const p of ['interno', 'indicadores']) if (doc[p]?.canal) doc[p] = JSON.parse(await abre(canal.clave, atadura('vuelta', 'GET', url, p), deB64(doc[p].c)));
  return new Response(JSON.stringify(doc), { headers: r.headers });
}

async function porCanal(env, canal, ruta, opciones) {
  const { method = 'GET', body, headers = {} } = opciones, url = new URL(`${ORIGEN}/api/tablero/${ruta}`);
  const sellado = body === undefined ? {} : { body: await sella(canal.clave, atadura('ida', method, url), enTexto(body)) };
  const r = await directo(env, ruta, { ...opciones, ...sellado, headers: { ...headers, [CABECERA]: canal.boleto, ...(body === undefined ? {} : { 'Content-Type': SELLADO }) } });
  if (r.headers.get(CABECERA)) return new Response(await abre(canal.clave, atadura('vuelta', method, url), new Uint8Array(await r.arrayBuffer())), { status: r.status, headers: { ...Object.fromEntries(r.headers), 'Content-Type': 'application/json; charset=utf-8' } });
  return ruta === 'estado' && r.status === 200 ? conPartes(canal, url, r) : r;
}

/** Un pedido con la sesión de `cookie`. Si ingresó por el canal, va por el canal; si su llave ya no sirve, vuelve a ingresar, como la persona. */
export async function pedir(env, ruta, opciones = {}) {
  const suyo = CANALES.get(opciones.cookie);
  if (!suyo) return directo(env, ruta, opciones);
  if (suyo.sigue) return pedir(env, ruta, { ...opciones, cookie: suyo.sigue });
  if (ruta === 'logout') return directo(env, ruta, opciones);
  const r = await (suyo.canal ? porCanal(env, suyo.canal, ruta, opciones) : directo(env, ruta, opciones));
  if (r.status !== 401 || !(await r.clone().json()).sinCanal) return r;
  suyo.sigue = await entrar(env, suyo.usuario, suyo.contra);
  return pedir(env, ruta, opciones);
}

/** Sin canal: lo que se manda y lo que llega, tal cual. */
export function directo(env, ruta, { method = 'GET', body, cookie, origen = ORIGEN, headers = {}, sitio = ORIGEN, cf } = {}) {
  const h = { 'CF-Connecting-IP': '203.0.113.9', Origin: origen, ...headers };
  if (cookie) h.Cookie = `${COOKIE}=${cookie}`;
  if (body !== undefined) h['Content-Type'] ??= 'application/json';
  const r = new Request(`${sitio}/api/tablero/${ruta}`, { method, headers: h, body: enTexto(body) });
  return handle(cf ? Object.assign(r, { cf }) : r, env); // `cf`: lo que Cloudflare agrega a cada solicitud
}

/** El ingreso, como lo hace la página: saluda y manda la contraseña por el canal, si hay. `mas`: otras opciones de `directo`. */
export async function ingresar(env, usuario, clave = 'clave-1', mas = {}) {
  const canal = env.TABLERO_CIFRADO ? await saluda(env) : null, opciones = { ...mas, method: 'POST', body: { username: usuario, password: clave } };
  return { canal, r: canal ? await porCanal(env, canal, 'login', opciones) : await directo(env, 'login', opciones) };
}

export async function entrar(env, usuario, clave = 'clave-1') {
  const { canal, r } = await ingresar(env, usuario, clave);
  const cookie = ((r.headers.get('Set-Cookie') || '').match(new RegExp(`${COOKIE}=([^;]+)`)) || [])[1] || null;
  if (cookie) CANALES.set(cookie, { canal: canal && { ...canal, boleto: (await r.clone().json()).canal }, usuario, contra: clave });
  return cookie;
}

const DEL_SERVIDOR = ['tipo', 'id', 'rev', 'autor'];
/** Lo que la consola enviaría de un registro del contrato: sin lo que pone el servidor, con la hora de ahora. */
export function editable(r, corte = hace(0)) {
  return { ...Object.fromEntries(Object.entries(r).filter(([k]) => !DEL_SERVIDOR.includes(k))), corte };
}
export const hace = (horas) => new Date(Date.now() - horas * 3600e3).toISOString().replace(/\.\d{3}Z$/, 'Z');

export const guardar = (env, cookie, tipo, registro, expectedRev = 0, extra = {}) => pedir(env, 'registros', { method: 'POST', cookie, body: { tipo, demo: true, expectedRev, registro, ...extra } });
export const lote = (env, cookie, tipo, filas, extra = {}) => pedir(env, 'registros/lote', { method: 'POST', cookie, body: { tipo, demo: true, filas, ...extra } });

export const deTipo = (tipo) => ejemplo('interno').registros.filter((r) => r.tipo === tipo);

/** Carga las tres sedes del ejemplo. Devuelve la cookie de gestion_riesgo. */
export async function conSedes(env) {
  const cookie = await entrar(env, 'gestion_riesgo');
  const r = await lote(env, cookie, 'sede', deTipo('sede').map((s) => ({ expectedRev: 0, registro: editable(s) })));
  if (r.status !== 201) throw new Error(`sedes: ${r.status} ${await r.text()}`);
  return cookie;
}

export async function ingestar(env, tipo, doc, { token = ['tormentas', 'radar'].includes(tipo) ? TOKEN_TORMENTAS : TOKEN, hash: h, texto, sitio } = {}) {
  const cuerpo = texto ?? JSON.stringify(doc);
  return pedir(env, `ingesta/${tipo}`, { method: 'POST', body: cuerpo, origen: '', sitio, headers: { Authorization: `Bearer ${token}`, 'X-Tablero-Sha256': h ?? await sha256(cuerpo) } });
}

export const filas = (env, sql, ...args) => env.TABLERO_DB.sqlite.prepare(sql).all(...args).map((f) => ({ ...f }));
