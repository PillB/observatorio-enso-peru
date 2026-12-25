// GET /api/tablero/tormentas: el último documento `tablero-tormentas/1`, sin cuenta. Solo lee ese tipo, escrito aquí en la
// consulta: ni la dirección ni las cabeceras pueden pedir otro.
//
// La respuesta se guarda un minuto en la caché de Cloudflare de cada centro de datos, para que mil personas mirando la
// misma tormenta no gasten mil lecturas de la base. Si esa caché falla, se responde desde la base. La página compara la hora
// del documento con la suya: aunque esta respuesta llegara vieja, no mostraría como vigente algo vencido.

import { demoDe } from './tablero-base.js';
import { json } from './sesion.js';

const ULTIMA = "SELECT cuerpo, sha256 FROM publicaciones WHERE demo = ? AND tipo = 'tormentas' ORDER BY generado_en DESC LIMIT 1";
const SEGUNDOS = 60;

/** La caché del centro de datos, o null donde no existe (pruebas, copia local). */
const cache = () => globalThis.caches?.default ?? null;

/** Una sola clave para todos: sin los parámetros que alguien agregue para saltarse la caché. */
const clave = (request) => new Request(new URL('/api/tablero/tormentas', request.url).href);

async function deLaBase(env) {
  const fila = env.TABLERO_DB ? await env.TABLERO_DB.prepare(ULTIMA).bind(demoDe(env, 'tormentas')).first() : null;
  // `set` y no un objeto combinado: las demás rutas dicen «no-store», y con los dos valores juntos nada se guardaría.
  const cabeceras = new Headers(json({}).headers);
  cabeceras.set('Cache-Control', `public, max-age=${SEGUNDOS}`);
  if (fila) cabeceras.set('ETag', `"${fila.sha256}"`);
  return new Response(fila ? fila.cuerpo : 'null', { headers: cabeceras });
}

/** La caché ahorra trabajo y nada más: sin ella, o si falla, se sigue como si no hubiera nada guardado. */
async function enCache(hace) {
  try {
    return await hace(cache());
  } catch (e) {
    console.warn(`tormentas: la caché falló (${e?.message ?? e}); se responde desde la base`);
    return null;
  }
}

/** 304 si quien pide ya tiene este mismo documento (Cloudflare le antepone W/ a la etiqueta cuando comprime): son 56 KB menos. */
function siCambio(request, r) {
  const etiqueta = r.headers.get('ETag'), tiene = (request.headers.get('If-None-Match') ?? '').replace(/^W\//, '');
  return etiqueta && etiqueta.replace(/^W\//, '') === tiene ? new Response(null, { status: 304, headers: r.headers }) : r;
}

export async function tormentas(env, request) {
  const guardada = await enCache((c) => c?.match(clave(request)));
  if (guardada) return siCambio(request, guardada);
  const r = await deLaBase(env);
  await enCache((c) => c?.put(clave(request), r.clone()));
  return siCambio(request, r);
}
