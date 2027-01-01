// /data/alimentos/*.json: lo último que leyó el trabajo `alimentos` de tablero.yml, sin esperar a que se publique el sitio entero.
//
// El robot deja los archivos en la rama data-alimentos cada 15 minutos y publicar el sitio tarda más de una hora. La página solo puede
// pedir a su propio sitio, así que esta función trae el archivo de la rama. Si la rama no responde, no existe todavía o trae otra cosa,
// sirve la copia que se publicó con el sitio y lo dice en X-Origen. estado.json no tiene copia: sin él no se sabe cuándo se revisó, y se
// responde 503 en vez de una hora vieja. Guía: docs/tablero/alimentos-periodos.md.

const RAMA = 'https://raw.githubusercontent.com/PillB/observatorio-enso-peru/data-alimentos/';
const COPIA = '/assets/tablero/alimentos/';
/** Archivo → el formato que tiene que traer. Nada que no esté aquí se pide. */
export const ARCHIVOS = { 'precios.json': 'tablero-alimentos/3', 'periodos.json': 'tablero-alimentos-periodos/1', 'generales.json': 'tablero-alimentos-generales/1', 'estado.json': 'tablero-alimentos-estado/1' };
const LIMITE_MS = 6_000;
/** Lo que Cloudflare y el navegador pueden guardar la respuesta. Más, y la página pasaría de los 15 minutos. */
const GUARDA_S = 60;
const TOPE = 2_000_000;

const responde = (cuerpo, origen) => new Response(cuerpo, { headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': `public, max-age=${GUARDA_S}`, 'X-Origen': origen, 'X-Robots-Tag': 'noindex', 'X-Content-Type-Options': 'nosniff' } });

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

/** precios.json llega a la rama cuando su lector exista: que falte no es una falla. */
async function laCopia(nombre, request, assets) {
  if (nombre === 'estado.json') return new Response('No se sabe cuándo se revisó', { status: 503, headers: { 'Cache-Control': 'no-store' } });
  const r = await assets.fetch(new Request(new URL(COPIA + nombre, request.url)));
  return r.ok ? responde(await r.text(), 'sitio') : new Response('No se pudo leer', { status: 503, headers: { 'Cache-Control': 'no-store' } });
}

export async function sirve(request, env, nombre, fetch = globalThis.fetch) {
  if (!Object.hasOwn(ARCHIVOS, nombre)) return new Response('No existe', { status: 404 });
  if (request.method !== 'GET' && request.method !== 'HEAD') return new Response('Método no permitido', { status: 405, headers: { Allow: 'GET, HEAD' } });
  try {
    return responde(await deLaRama(nombre, fetch), 'rama');
  } catch (e) {
    console.warn(JSON.stringify({ alimentos: nombre, porque: String(e?.message).slice(0, 200) }));
    return laCopia(nombre, request, env.ASSETS);
  }
}
