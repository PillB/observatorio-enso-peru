// Lo que comparten las pruebas del tablero: un entorno con base falsa, cuentas inventadas y solicitudes ya armadas.
import { readFileSync } from 'node:fs';

import { hashPassword, sha256 } from '../../../functions/_lib/sesion.js';
import { olvidarDistritos } from '../../../functions/_lib/tablero-registros.js';
import { COOKIE, handle } from '../../../functions/_lib/tablero.js';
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

const enTexto = (body) => (typeof body === 'string' || body === undefined ? body : JSON.stringify(body));

export function pedir(env, ruta, { method = 'GET', body, cookie, origen = ORIGEN, headers = {}, sitio = ORIGEN, cf } = {}) {
  const h = { 'CF-Connecting-IP': '203.0.113.9', Origin: origen, ...headers };
  if (cookie) h.Cookie = `${COOKIE}=${cookie}`;
  if (body !== undefined) h['Content-Type'] ??= 'application/json';
  const r = new Request(`${sitio}/api/tablero/${ruta}`, { method, headers: h, body: enTexto(body) });
  return handle(cf ? Object.assign(r, { cf }) : r, env); // `cf`: lo que Cloudflare agrega a cada solicitud
}

export async function entrar(env, usuario, clave = 'clave-1') {
  const r = await pedir(env, 'login', { method: 'POST', body: { username: usuario, password: clave } });
  return ((r.headers.get('Set-Cookie') || '').match(new RegExp(`${COOKIE}=([^;]+)`)) || [])[1] || null;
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
