// /data/alimentos/*.json: lo último que se leyó de las fuentes, sin esperar a que se publique el sitio entero.
//
// Hay dos lectores. Google Cloud envía cada 15 minutos un solo documento a la base del Tablero (docs/tablero/nube.md); GitHub lo cubre
// cuando calla y deja los archivos en la rama data-alimentos (tablero.yml). Con lo de Google al día no se pregunta nada más; si no, se
// sirve de quien haya revisado último, y los cuatro archivos salen del mismo: mezclarlos daría una hora de revisión que no es la suya.
// Si ninguno responde, sirve la copia que se publicó con el sitio y lo dice en X-Origen. estado.json no tiene copia: sin él no se sabe
// cuándo se revisó, y se responde 503 en vez de una hora vieja. Guía: docs/tablero/alimentos-periodos.md.

import { ARCHIVOS } from './alimentos-archivos.js';
import { ultimoDocumento } from './tablero-base.js';

export { ARCHIVOS };
const RAMA = 'https://raw.githubusercontent.com/PillB/observatorio-enso-peru/data-alimentos/';
const COPIA = '/assets/tablero/alimentos/';
const LIMITE_MS = 6_000;
/** Lo que Cloudflare y el navegador pueden guardar la respuesta. Más, y la página pasaría de los 15 minutos. */
const GUARDA_S = 60;
const TOPE = 2_000_000;
/** Tres turnos de Google: con lo suyo más viejo se mira también la rama. El mismo plazo con que GitHub empieza a cubrirlo (tablero-turno.cjs). */
export const AL_DIA_MS = 45 * 60e3;

const responde = (cuerpo, origen) => new Response(cuerpo, { headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': `public, max-age=${GUARDA_S}`, 'X-Origen': origen, 'X-Robots-Tag': 'noindex', 'X-Content-Type-Options': 'nosniff' } });
const anota = (nombre, de, e) => console.warn(JSON.stringify({ alimentos: nombre, de, porque: String(e?.message).slice(0, 200) }));

/** El texto si es lo que se espera; si no, el porqué. */
async function deLaRama(nombre, fetch) {
  const r = await fetch(RAMA + nombre, { signal: AbortSignal.timeout(LIMITE_MS), cf: { cacheTtl: GUARDA_S, cacheEverything: true } });
  if (!r.ok) throw new Error(`la rama respondió HTTP ${r.status}`);
  const texto = await r.text();
  if (texto.length > TOPE) throw new Error(`pesa ${texto.length}`);
  const { schema } = JSON.parse(texto) ?? {};
  if (schema !== ARCHIVOS[nombre]) throw new Error(`vino con otro formato (${String(schema).slice(0, 60)})`);
  return texto;
}

/** La copia que se publicó con el sitio, para que la página abra aunque no haya otra. */
async function laCopia(nombre, request, assets) {
  if (nombre === 'estado.json') return new Response('No se sabe cuándo se revisó', { status: 503, headers: { 'Cache-Control': 'no-store' } });
  const r = await assets.fetch(new Request(new URL(COPIA + nombre, request.url)));
  return r.ok ? responde(await r.text(), 'sitio') : new Response('No se pudo leer', { status: 503, headers: { 'Cache-Control': 'no-store' } });
}

/** Lo que envió Google: {hora, archivos}, o null si no hay base, todavía no envió nada o la base no responde. */
async function deLaNube(env, nombre) {
  if (!env.TABLERO_DB) return null;
  try {
    const fila = await ultimoDocumento(env.TABLERO_DB, env, 'alimentos');
    return fila && { hora: Date.parse(fila.generado_en), archivos: JSON.parse(fila.cuerpo).archivos };
  } catch (e) {
    if (!/no such table/i.test(String(e?.message))) anota(nombre, 'nube', e); // una base nueva todavía no tiene tablas
    return null;
  }
}

/** ¿Revisó la rama después que Google? Sin poder leer su estado, no se sabe, y vale lo de Google. */
async function laRamaEsMasNueva(nube, fetch) {
  try {
    return Date.parse(JSON.parse(await deLaRama('estado.json', fetch)).revisado) > nube.hora;
  } catch { return false; }
}

async function sirveLaNube(env, nombre, fetch) {
  const nube = await deLaNube(env, nombre);
  if (!nube?.archivos[nombre]) return null;
  if (Date.now() - nube.hora > AL_DIA_MS && await laRamaEsMasNueva(nube, fetch)) return null;
  return responde(JSON.stringify(nube.archivos[nombre]), 'nube');
}

export async function sirve(request, env, nombre, fetch = globalThis.fetch) {
  if (!Object.hasOwn(ARCHIVOS, nombre)) return new Response('No existe', { status: 404 });
  if (request.method !== 'GET' && request.method !== 'HEAD') return new Response('Método no permitido', { status: 405, headers: { Allow: 'GET, HEAD' } });
  const nube = await sirveLaNube(env, nombre, fetch);
  if (nube) return nube;
  try {
    return responde(await deLaRama(nombre, fetch), 'rama');
  } catch (e) {
    anota(nombre, 'rama', e);
    return laCopia(nombre, request, env.ASSETS);
  }
}
