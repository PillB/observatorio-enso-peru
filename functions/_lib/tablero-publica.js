// Cómo se responde sin cuenta un documento guardado: una lectura de la base por minuto en cada centro de datos, para que mil
// personas mirando lo mismo no gasten mil. Si la caché de Cloudflare falla, se responde desde la base. La página compara la
// hora del documento con la suya: aunque esta respuesta llegara vieja, no mostraría como vigente algo vencido.
import { json } from './sesion.js';

const SEGUNDOS = 60;

/** La caché del centro de datos, o null donde no existe (pruebas, copia local). */
const cache = () => globalThis.caches?.default ?? null;

function respuesta(leido) {
  // `set` y no un objeto combinado: las demás rutas dicen «no-store», y con los dos valores juntos nada se guardaría.
  const cabeceras = new Headers(json({}).headers);
  cabeceras.set('Cache-Control', `public, max-age=${SEGUNDOS}`);
  if (leido) cabeceras.set('ETag', `"${leido.etiqueta}"`);
  return new Response(leido ? leido.cuerpo : 'null', { headers: cabeceras });
}

/** La caché ahorra trabajo y nada más: sin ella, o si falla, se sigue como si no hubiera nada guardado. */
async function enCache(ruta, hace) {
  try {
    return await hace(cache());
  } catch (e) {
    console.warn(`${ruta}: la caché falló (${e?.message ?? e}); se responde desde la base`);
    return null;
  }
}

/** 304 si quien pide ya tiene este mismo documento (Cloudflare le antepone W/ a la etiqueta cuando comprime). */
function siCambio(request, r) {
  const etiqueta = r.headers.get('ETag'), tiene = (request.headers.get('If-None-Match') ?? '').replace(/^W\//, '');
  return etiqueta && etiqueta.replace(/^W\//, '') === tiene ? new Response(null, { status: 304, headers: r.headers }) : r;
}

/** La ruta pública ``ruta``. ``lee(env)`` da {cuerpo, etiqueta} o null. Una sola clave de caché para todos: sin los
 *  parámetros que alguien agregue para saltársela. */
export const publica = (ruta, lee) => async (env, request) => {
  const clave = () => new Request(new URL(`/api/tablero/${ruta}`, request.url).href);
  const guardada = await enCache(ruta, (c) => c?.match(clave()));
  if (guardada) return siCambio(request, guardada);
  const r = respuesta(env.TABLERO_DB ? await lee(env) : null);
  await enCache(ruta, (c) => c?.put(clave(), r.clone()));
  return siCambio(request, r);
};
