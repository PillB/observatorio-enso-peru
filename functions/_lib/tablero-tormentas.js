// GET /api/tablero/tormentas y /api/tablero/radar: el último documento `tablero-tormentas/1` o `tablero-radar/1`, sin cuenta. Cada ruta lee
// solo su tipo, escrito aquí: ni la dirección ni las cabeceras pueden pedir otro.
//
// La respuesta se guarda un minuto en la caché de Cloudflare de cada centro de datos, para que mil personas mirando la
// misma tormenta no gasten mil lecturas de la base. Si esa caché falla, se responde desde la base. La página compara la hora
// del documento con la suya: aunque esta respuesta llegara vieja, no mostraría como vigente algo vencido.

import { ultimoDocumento } from './tablero-base.js';
import { json } from './sesion.js';

const SEGUNDOS = 60;

/** La caché del centro de datos, o null donde no existe (pruebas, copia local). */
const cache = () => globalThis.caches?.default ?? null;

/** Una sola clave para todos: sin los parámetros que alguien agregue para saltarse la caché. */
const clave = (request, tipo) => new Request(new URL(`/api/tablero/${tipo}`, request.url).href);

async function deLaBase(env, tipo) {
  const fila = env.TABLERO_DB ? await ultimoDocumento(env.TABLERO_DB, env, tipo) : null;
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

const publica = (tipo) => async (env, request) => {
  const guardada = await enCache((c) => c?.match(clave(request, tipo)));
  if (guardada) return siCambio(request, guardada);
  const r = await deLaBase(env, tipo);
  await enCache((c) => c?.put(clave(request, tipo), r.clone()));
  return siCambio(request, r);
};

export const tormentas = publica('tormentas');
export const radar = publica('radar');
