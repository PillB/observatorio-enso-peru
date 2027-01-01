// Lo último que dejó un robot en una rama de datos, sin esperar a que se publique el sitio entero, que tarda más de una hora.
//
// La página solo puede pedir a su propio sitio: esta función trae el archivo de la rama. Si la rama no responde, no existe todavía o trae
// otra cosa, sirve la copia que se publicó con el sitio y lo dice en X-Origen. estado.json no tiene copia: sin él no se sabe cuándo se
// revisó, y se responde 503 en vez de una hora vieja. La usan «Alimentos» (alimentos-datos.js) y «Ruta de los alimentos» (cadenas-datos.js).

const RAMAS = 'https://raw.githubusercontent.com/PillB/observatorio-enso-peru/';
const LIMITE_MS = 6_000;
/** Lo que Cloudflare y el navegador pueden guardar la respuesta: más, y se vería tarde lo que el robot ya trajo. */
const GUARDA_S = 60;
const TOPE = 2_000_000;

const responde = (cuerpo, origen) => new Response(cuerpo, { headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': `public, max-age=${GUARDA_S}`, 'X-Origen': origen, 'X-Robots-Tag': 'noindex', 'X-Content-Type-Options': 'nosniff' } });

/** El texto si es lo que se espera; si no, el porqué. */
async function deLaRama({ rama, archivos }, nombre, fetch) {
  const r = await fetch(`${RAMAS}${rama}/${nombre}`, { signal: AbortSignal.timeout(LIMITE_MS), cf: { cacheTtl: GUARDA_S, cacheEverything: true } });
  if (!r.ok) throw new Error(`la rama respondió HTTP ${r.status}`);
  const texto = await r.text();
  if (texto.length > TOPE) throw new Error(`pesa ${texto.length}`);
  const { schema } = JSON.parse(texto) ?? {};
  if (schema !== archivos[nombre]) throw new Error(`vino con otro formato (${String(schema).slice(0, 60)})`);
  return texto;
}

const noSeSabe = (porque) => new Response(porque, { status: 503, headers: { 'Cache-Control': 'no-store' } });
/** La que se publicó con el sitio. */
async function laCopia({ copia }, nombre, request, assets) {
  if (nombre === 'estado.json') return noSeSabe('No se sabe cuándo se revisó');
  const r = await assets.fetch(new Request(new URL(copia + nombre, request.url)));
  return r.ok ? responde(await r.text(), 'sitio') : noSeSabe('No se pudo leer');
}

/** ``rama``: de dónde salen; ``copia``: la carpeta del sitio; ``archivos``: archivo → el formato que tiene que traer. Nada que no esté ahí se pide. */
export function deRama(datos) {
  return async function sirve(request, env, nombre, fetch = globalThis.fetch) {
    if (!Object.hasOwn(datos.archivos, nombre)) return new Response('No existe', { status: 404 });
    if (request.method !== 'GET' && request.method !== 'HEAD') return new Response('Método no permitido', { status: 405, headers: { Allow: 'GET, HEAD' } });
    try {
      return responde(await deLaRama(datos, nombre, fetch), 'rama');
    } catch (e) {
      console.warn(JSON.stringify({ rama: datos.rama, archivo: nombre, porque: String(e?.message).slice(0, 200) }));
      return laCopia(datos, nombre, request, env.ASSETS);
    }
  };
}
