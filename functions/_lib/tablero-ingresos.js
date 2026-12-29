// Desde dónde se entra: país, ciudad aproximada, red y tipo de navegador de cada ingreso, para que se note si alguien usa una
// cuenta ajena. Los tres primeros los pone Cloudflare en `request.cf` a partir de la IP: no se consulta a nadie más.
// https://developers.cloudflare.com/workers/runtime-apis/request/#incomingrequestcfproperties
//
// Son datos personales («de localización, identificadores en línea», Reglamento de la Ley 29733, título preliminar): el ingreso
// lo avisa, no se guardan coordenadas ni el texto completo del navegador, y se borran a los 30 días con la IP. Queda que entró
// y a qué hora, porque el artículo 46.3 pide conservar ese registro dos años o más.

import { fail, IP_KEEP_DAYS, json } from './sesion.js';
import { horaZ } from './tablero-base.js';

const MAX_FILAS = 200;
const HACE = () => horaZ(Date.now() - IP_KEEP_DAYS * 864e5);
const DE_INGRESO = "event IN ('login', 'login-fallido', 'login-bloqueado', 'login-cuenta-cerrada')";

const primero = (tabla, ua) => tabla.find(([re]) => re.test(ua))?.[1] ?? null;
// El orden importa: Edge, Opera y Samsung también dicen «Chrome», y Chrome dice «Safari».
const NAVEGADORES = [[/Edg(e|A|iOS)?\//, 'Edge'], [/OPR\/|Opera/, 'Opera'], [/SamsungBrowser\//, 'Samsung Internet'], [/Firefox\/|FxiOS\//, 'Firefox'],
  [/Chrome\/|CriOS\//, 'Chrome'], [/Version\/.*Safari\//, 'Safari']];
const SISTEMAS = [[/iPhone|iPad|iPod/, 'iOS'], [/Android/, 'Android'], [/Windows/, 'Windows'], [/Mac OS X/, 'Mac'], [/CrOS/, 'ChromeOS'], [/Linux/, 'Linux']];

/** «Chrome en Windows», u «Otro programa»: así se ve casi todo robot. */
export function equipoDe(ua) {
  const navegador = primero(NAVEGADORES, ua), sistema = primero(SISTEMAS, ua);
  return navegador && sistema ? `${navegador} en ${sistema}` : 'Otro programa';
}

const texto = (v) => (typeof v === 'string' && v.trim() ? v.trim().slice(0, 80) : null);

/** Lo que se anota de un ingreso, además de la hora y la IP. Lo que Cloudflare no sabe queda en null. */
export function desdeDonde(request) {
  const cf = request.cf || {};
  const pais = /^[A-Z][A-Z0-9]$/.test(cf.country) && cf.country !== 'XX' ? cf.country : null;
  return { pais, region: texto(cf.region), ciudad: texto(cf.city), red: texto(cf.asOrganization), equipo: equipoDe(request.headers.get('User-Agent') || '') };
}

/** El lugar y el navegador se borran con la IP. */
export const limpiezaDeIngresos = (db) => db.prepare(`UPDATE auditoria SET detail = NULL WHERE detail IS NOT NULL AND (${DE_INGRESO} OR event = 'clave-creada') AND at < ?`).bind(HACE());

const lee = (detalle) => { try { return JSON.parse(detalle) || {}; } catch { return {}; } };

/** Qué tiene de nuevo cada ingreso frente a los anteriores del mes. El primero no se compara con nada. */
export function novedades(entradas) {
  const vistos = { pais: new Set(), equipo: new Set() };
  return entradas.map((e) => ['pais', 'equipo'].filter((x) => {
    if (e.evento !== 'login' || !e[x]) return false;
    const nuevo = vistos[x].size > 0 && !vistos[x].has(e[x]);
    vistos[x].add(e[x]);
    return nuevo;
  }));
}

/** GET cuentas/ingresos?usuario= : los ingresos e intentos del último mes de una cuenta, del más nuevo al más viejo. */
export async function verIngresos({ db, url }) {
  const usuario = url.searchParams.get('usuario');
  if (!usuario) return fail(400, 'Indique de qué cuenta.');
  const { results } = await db.prepare(`SELECT at, event, detail, ip FROM auditoria WHERE username = ? AND ${DE_INGRESO} AND at >= ? ORDER BY id DESC LIMIT ${MAX_FILAS + 1}`).bind(usuario, HACE()).all();
  const entradas = results.slice(0, MAX_FILAS).reverse().map((f) => ({ en: f.at, evento: f.event, ip: f.ip, ...lee(f.detail) }));
  const nuevo = novedades(entradas);
  return json({ ingresos: entradas.map((e, i) => ({ ...e, nuevo: nuevo[i] })).reverse(), hayMas: results.length > MAX_FILAS, dias: IP_KEEP_DAYS });
}

/** Por cuenta: cuántas veces entró y cuántas falló en el mes, y si entró desde un país donde no lo había hecho. */
export async function resumenDeIngresos(db) {
  const [cuentas, paises] = await Promise.all([
    db.prepare(`SELECT username, SUM(event = 'login') AS ingresos, SUM(event <> 'login') AS fallidos FROM auditoria WHERE ${DE_INGRESO} AND username IS NOT NULL AND at >= ? GROUP BY username`).bind(HACE()).all(),
    db.prepare(`SELECT username, json_extract(detail, '$.pais') AS pais, MIN(id) AS primero, MIN(at) AS en FROM auditoria
      WHERE event = 'login' AND at >= ? AND json_extract(detail, '$.pais') IS NOT NULL GROUP BY 1, 2 ORDER BY primero`).bind(HACE()).all(),
  ]);
  const de = new Map(cuentas.results.map((f) => [f.username, { ingresosMes: f.ingresos, fallidosMes: f.fallidos, paisNuevo: null }]));
  const conPais = new Set();
  for (const f of paises.results) {
    if (conPais.has(f.username)) de.get(f.username).paisNuevo = { pais: f.pais, en: f.en };
    conPais.add(f.username);
  }
  return (usuario) => de.get(usuario) || { ingresosMes: 0, fallidosMes: 0, paisNuevo: null };
}

/** El ingreso de antes de éste, para que cada persona note si no fue suyo; y cuántas veces fallaron desde entonces. */
export async function ingresoAnterior(db, { username, createdAt }) {
  const f = await db.prepare("SELECT at, detail FROM auditoria WHERE event = 'login' AND username = ? AND at < ? ORDER BY id DESC LIMIT 1").bind(username, createdAt).first();
  if (!f) return null;
  const { n } = await db.prepare("SELECT COUNT(*) AS n FROM auditoria WHERE event IN ('login-fallido', 'login-bloqueado') AND username = ? AND at >= ?").bind(username, f.at).first();
  const { pais = null, ciudad = null, equipo = null } = lee(f.detail);
  return { en: f.at, pais, ciudad, equipo, fallidos: n };
}
