// Los archivos del sitio que no son de la publicación del día (assets/…: límites, cuencas, el catálogo de desastres).
//
// Cada módulo los pedía con su propio ``fetch(…).catch(() => null)``: si no llegaban, la página callaba o afirmaba algo
// falso («Ninguno de los 1 200 registros tiene un punto más fino»), el fallo quedaba guardado hasta recargar, y un
// servidor que aceptaba la conexión y no contestaba dejaba el mapa cargando para siempre. Aquí van las tres reglas que
// ``load`` (app.js) ya cumple con los de la publicación: un plazo, un segundo intento y, si aun así no llega, se dice en
// la franja con un botón para reintentar y la próxima vista vuelve a pedirlo.

/** Un servidor que acepta la conexión y no contesta deja la petición abierta para siempre: pasado este plazo sin
 * respuesta cuenta como fallo. Si ya empezó a contestar, un archivo grande con mala red puede tardar lo que haga falta. */
export const ANSWER_MS = 20000;
export const RETRY_MS = 600;

/** El JSON de una dirección, o un error si el servidor no contesta a tiempo o contesta mal. */
export async function pide(url, name = url) {
  const ctl = new AbortController();
  const t = setTimeout(() => ctl.abort(new Error(`${name}: sin respuesta en ${ANSWER_MS / 1000} s`)), ANSWER_MS);
  const r = await fetch(url, { cache: 'no-cache', signal: ctl.signal }).finally(() => clearTimeout(t));
  if (!r.ok) throw new Error(`${name}: HTTP ${r.status}`);
  return r.json();
}

/** Un corte de un segundo se resuelve solo: se intenta otra vez antes de darlo por fallado. */
export async function insiste(pedir) {
  try { return await pedir(); } catch (e) {
    console.warn(e);
    await new Promise((ok) => setTimeout(ok, RETRY_MS));
    return pedir();
  }
}

let avisa = () => () => {};
/** ``fn(path)`` se llama al pedir un archivo y devuelve qué hacer si no llega: así quien avisa sabe qué vista lo pidió,
 * y no le dice a otra que le falta. */
export function alFaltar(fn) { avisa = fn; }

const GUARDADOS = new Map();   // ruta → su JSON
const PREPARADOS = new Map();  // función que lo prepara → el resultado (dos módulos preparan mapa.json, cada uno a su modo)
/** Lo de ``map`` con esa clave, o lo que dé ``hacer``. Si falla se olvida, y la próxima vez se hace de nuevo. */
function guarda(map, key, hacer) {
  if (!map.has(key)) {
    const p = hacer();
    p.catch(() => map.delete(key));
    map.set(key, p);
  }
  return map.get(key);
}

/** Baja ``path`` una vez por visita y lo prepara con ``prep`` (siempre la misma función para la misma ruta). Uno que llega
 * pero no trae lo que ``prep`` necesita también cuenta como que no llegó. */
function trae(path, prep) {
  const baja = () => guarda(GUARDADOS, path, () => insiste(() => pide(path)));
  return prep ? guarda(PREPARADOS, prep, () => baja().then(prep).catch((e) => { GUARDADOS.delete(path); throw e; })) : baja();
}
const oNada = (p) => p.catch((e) => { console.warn(e); return null; });

/** Un archivo del sitio. Si no llega, lo dice la franja de arriba, con «Reintentar». */
export function archivo(path, prep) {
  const falta = avisa(path);
  const p = trae(path, prep);
  p.catch(() => falta());
  return p;
}

/** Lo mismo, para lo que una página puede mostrar incompleto: null si no llegó. Quien lo usa tiene que decir qué falta. */
export const opcional = (path, prep) => oNada(archivo(path, prep));

/** Como ``opcional``, para quien ya lo dice en su lugar con su propio «Reintentar» (lib/reintento.js): dos avisos de lo mismo,
 * uno arriba y otro en el mapa, no dicen cuál pulsar. */
export const callado = (path, prep) => oNada(trae(path, prep));

/** Si ya se pidió (y no falló): pedirlo otra vez no cuesta una descarga. */
export const pedido = (path) => GUARDADOS.has(path);

/** Espera a ``p`` lo que normalmente tarda una buena red, y no más: la página se muestra con lo que haya, y quien llama la
 * completa cuando llegue lo demás. Devuelve si llegó a tiempo. */
export const espera = (p, ms = 4000) => Promise.race([p.then(() => true), new Promise((ok) => setTimeout(() => ok(false), ms))]);
