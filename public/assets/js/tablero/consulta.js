// Pide el estado del tablero cada 60 s, en pausa mientras nadie mira, y conserva lo último válido de cada documento.
//
// Los documentos viven solo en la memoria de la página: nada interno se guarda en el navegador. Si la sesión vence, lo
// interno y lo que anotó el equipo se borran también de la memoria; lo externo y la proyección, que salen de fuentes públicas, siguen a la vista
// con su hora.
import { suyos, TODO } from './acceso.js';
import { completo } from './completo.js';
import { conPlazo, ESPERA, Tarda } from './espera.js';

export const CADA = 60e3;
/** Lo que dura una sesión. Sin respuesta del servidor por más tiempo, nadie puede decir que siga abierta. */
export const SESION = 12 * 3600e3;
const ESQUEMAS = { externo: ['tablero-externo/1', 'tablero-externo/2'], interno: ['tablero-interno/1'], prospectiva: ['tablero-prospectiva/1'], hechos: ['tablero-hechos/1'], indicadores: ['tablero-indicadores/1'] };
export const vacio = () => ({ externo: null, interno: null, prospectiva: null, hechos: null, indicadores: null });

/** Une lo que llegó con lo que había. Un documento de otra versión no se interpreta: queda el anterior y un aviso. */
export function aceptar(antes, llego) {
  const docs = { ...antes }, raros = [];
  for (const [nombre, esquemas] of Object.entries(ESQUEMAS)) {
    const doc = llego?.[nombre];
    if (!doc) continue; // null: nunca llegó, o el servidor no lo tiene ahora
    if (esquemas.includes(doc.schema)) docs[nombre] = completo(doc);
    else raros.push(nombre);
  }
  return { docs, raros };
}

/** Lo que termina la sesión, y por qué. El 409: en otra pestaña entró otra cuenta. Lo de la anterior se borra, y quien vuelve a preguntar quién hay
 * (regreso.js) sigue con la de ahora. */
const SIN_SESION = { 401: 'vencida', 403: 'permiso', 409: 'vencida' };

/**
 * Un consultor con todo lo del navegador inyectado, para probarlo con reloj simulado.
 *   pide(etag, signal) → Response; lee(Response) → su JSON, con lo cifrado ya abierto; visible() → bool; expira() → hora en que vence la sesión, o null
 *   avisa(estado) recibe {docs, acceso, raros, fallo, sesion, porque, desfase, ultima, vista}; ``porque``: «vencida» o «permiso»
 *   También corre cada minuto aunque no haya llegado nada: la edad de lo que se ve cambia sola.
 * ``vista``: hora del servidor de lo último que llegó bien. ``ultima``, la del equipo, solo mide cuánto pasó.
 * ``desfase``: cuánto se adelanta el reloj del servidor al del equipo; el televisor de una sala puede tener mal la hora.
 */
export function consultor({ pide, lee = (r) => r.json(), visible, avisa, expira = () => null, ahora = Date.now, cada = CADA, espera = ESPERA, reloj = globalThis }) {
  let e = { docs: vacio(), acceso: TODO, raros: [], fallo: null, sesion: false, porque: null, desfase: 0, ultima: null, vista: null };
  let quien = 0; // cambia al salir y al vencer el plazo: una respuesta que llega después ya no vale
  let etag = null, turno = null, enCurso = false, activo = false, ultimoPedido = -Infinity;

  const cambia = (x) => { e = { ...e, ...x }; avisa(e); };

  function sinSesion(porque) {
    activo = false; // sin sesión no se pregunta más: vuelve a empezar quien ingresa
    etag = null;
    cambia({ docs: { ...e.docs, interno: null, hechos: null, indicadores: null }, sesion: false, porque, fallo: null });
  }

  /** Lo interno se oculta a su hora aunque no haya red o el servidor falle: un televisor puede quedar así toda la noche. */
  function caduca() {
    const vencio = ahora() + e.desfase >= (expira() ?? Infinity) || ahora() - (e.ultima ?? Infinity) >= SESION;
    if ((e.docs.interno || e.docs.hechos || e.docs.indicadores) && vencio) sinSesion('vencida');
  }

  /** El plazo, medido también con la hora: un equipo que se durmió con un pedido en camino recibe al despertar la respuesta de ayer, y a veces
   * antes de que corra el temporizador que la iba a cortar. */
  const tarde = () => ahora() - ultimoPedido > espera;
  const aTiempo = () => { if (tarde()) throw new Tarda('El servidor no responde'); };

  async function conDatos(r, mia) {
    const llego = await lee(r);
    if (mia !== quien) return;
    aTiempo();
    const { docs, raros } = aceptar(e.docs, llego), acceso = llego.acceso || TODO;
    etag = r.headers.get('ETag');
    cambia({ docs: suyos(docs, acceso), acceso, raros, fallo: null, sesion: true, ultima: ahora(), vista: ahora() + e.desfase });
  }

  async function atiende(r, mia) {
    if (mia !== quien) return undefined;
    const hora = Date.parse(r.headers.get('Date') || '');
    if (Number.isFinite(hora) && !tarde()) e.desfase = Math.abs(hora - ahora()) > 5000 ? hora - ahora() : 0;
    if (SIN_SESION[r.status]) return sinSesion(SIN_SESION[r.status]);
    aTiempo(); // que la sesión se cerró vale aunque llegue tarde; los datos y la hora, no
    if (r.status === 304) return cambia({ fallo: null, sesion: true, ultima: ahora(), vista: ahora() + e.desfase });
    if (!r.ok) return cambia({ fallo: `El servidor respondió ${r.status}` });
    return conDatos(r, mia);
  }

  /** Se cayó o se colgó: lo anterior queda a la vista. Si el servidor contesta después, esa respuesta ya no cuenta. */
  function falla(x) {
    quien += 1;
    cambia({ fallo: x instanceof Tarda || x.name === 'FallaDeCanal' ? x.message : 'Sin conexión con el servidor' });
  }

  async function consulta() {
    if (enCurso) return;
    const mia = quien;
    enCurso = activo = true;
    ultimoPedido = ahora();
    if (turno) arma(); // el minuto se cuenta desde este pedido: si no, tras ingresar o volver a la pestaña pasarían hasta dos
    const mal = await conPlazo(async (signal) => { await atiende(await pide(etag, signal), mia); }, { espera, reloj }).catch((x) => x);
    if (mia !== quien) return;
    enCurso = false;
    if (mal) falla(mal);
    caduca();
  }

  const toca = () => activo && visible() && ahora() - ultimoPedido >= cada - 50;
  const repasa = () => { if (visible()) avisa(e); };
  function arma() {
    reloj.clearInterval(turno);
    turno = reloj.setInterval(() => { caduca(); if (toca()) consulta(); repasa(); }, cada);
  }
  return {
    consulta,
    /** Al volver a mirar la pestaña: la hora al día y una consulta, si ya pasó su minuto. */
    vuelve() { repasa(); return toca() ? consulta() : undefined; },
    empieza() { if (!turno) arma(); },
    para() { reloj.clearInterval(turno); turno = null; },
    olvida() { quien += 1; enCurso = false; activo = false; etag = null; e = { ...e, docs: vacio(), acceso: TODO, sesion: false, porque: null, fallo: null, ultima: null, vista: null }; },
    estado: () => e,
  };
}
