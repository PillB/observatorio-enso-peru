// Cloudflare Access delante de la consola del tablero (opcional): comprueba la firma del pase, no solo que exista.
//
// Con TABLERO_ACCESS_EQUIPO (el subdominio de <equipo>.cloudflareaccess.com) y TABLERO_ACCESS_AUD (la etiqueta de la
// aplicación), toda ruta con sesión exige un pase válido en Cf-Access-Jwt-Assertion antes de tocar la base. Con una
// sola de las dos, se cierra: una configuración a medias no debe parecer protección.
// https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/authorization-cookie/validating-json/

import { fail } from './sesion.js';

const LLAVES_MS = 3600e3;
const REINTENTO_MS = 60e3; // un kid inventado no hace pedir las llaves en cada solicitud
let llaves = { en: 0, equipo: null, porKid: new Map() };
export const olvidarLlaves = () => { llaves = { en: 0, equipo: null, porKid: new Map() }; };

const bytes = (s) => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/')), (c) => c.charCodeAt(0));
const objeto = (s) => JSON.parse(new TextDecoder().decode(bytes(s)));

async function pedirLlaves(equipo) {
  const r = await fetch(`https://${equipo}.cloudflareaccess.com/cdn-cgi/access/certs`);
  if (!r.ok) throw new Error('certs');
  const { keys } = await r.json();
  llaves = { en: Date.now(), equipo, porKid: new Map(keys.map((k) => [k.kid, k])) };
}

async function llave(equipo, kid) {
  const edad = llaves.equipo === equipo ? Date.now() - llaves.en : Infinity;
  if (edad > LLAVES_MS || (!llaves.porKid.has(kid) && edad > REINTENTO_MS)) await pedirLlaves(equipo);
  return llaves.porKid.get(kid) || null;
}

const alg = { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' };

async function firmaBien(partes, jwk) {
  const k = await crypto.subtle.importKey('jwk', { kty: jwk.kty, n: jwk.n, e: jwk.e }, alg, false, ['verify']);
  return crypto.subtle.verify(alg, k, bytes(partes[2]), new TextEncoder().encode(`${partes[0]}.${partes[1]}`));
}

function vigente(p, equipo, aud) {
  const ahora = Date.now() / 1000;
  return p.iss === `https://${equipo}.cloudflareaccess.com` && [p.aud].flat().includes(aud) && p.exp > ahora && !(p.nbf > ahora + 60);
}

async function paseBien(pase, equipo, aud) {
  const partes = String(pase || '').split('.');
  if (partes.length !== 3) return false;
  const cabeza = objeto(partes[0]);
  if (cabeza.alg !== 'RS256') return false;
  const jwk = await llave(equipo, cabeza.kid);
  return Boolean(jwk) && await firmaBien(partes, jwk) && vigente(objeto(partes[1]), equipo, aud);
}

/** null si puede pasar; si no, la respuesta 403 (o 503 si Access está configurado a medias). */
export async function exigirAccess(request, env) {
  const equipo = env.TABLERO_ACCESS_EQUIPO || '';
  const aud = env.TABLERO_ACCESS_AUD || '';
  if (!equipo && !aud) return null;
  if (!/^[a-z0-9-]+$/.test(equipo) || !aud) return fail(503, 'Cloudflare Access está configurado a medias: faltan TABLERO_ACCESS_EQUIPO o TABLERO_ACCESS_AUD.');
  try {
    if (await paseBien(request.headers.get('Cf-Access-Jwt-Assertion'), equipo, aud)) return null;
  } catch { /* un pase ilegible o unas llaves que no se pueden leer no abren la puerta */ }
  return fail(403, 'Entre primero por Cloudflare Access.');
}
