// Quien trae y arma las líneas de tarjetas.js. Cada módulo recibe su documento público y las sedes ya cargadas, y cuenta
// en el navegador: ninguna coordenada sale de la página. Si uno falla, su línea lo dice y las demás siguen.
import { sedesActivas } from './contraste.js';
import { conPlazo, ESPERA } from './espera.js';

const REINTENTO = 5 * 60e3;

/** Qué le falta a lo que devolvió un módulo: null si está bien. */
export function reparo(x) {
  if (typeof x?.texto !== 'string' || !x.texto.trim()) return 'su módulo no devolvió «texto»';
  if (typeof x.hay !== 'boolean') return 'su módulo no dijo si hay algo («hay»)';
  if (x.enlace && !/^#\/[\w/-]*$/.test(x.enlace)) return 'su enlace no es una dirección del tablero';
  return null;
}

/** ``pide(documento, signal)`` → Response; ``avisa()`` corre cuando llega algo nuevo. ``sigue(sesion)`` se llama en cada dibujo. */
export function avances({ lista, pide, avisa, ahora = Date.now, registra = console.error, espera = ESPERA }) {
  const estado = new Map(lista.map((t) => [t.id, { doc: null, modulo: null, falla: null, listo: false, proxima: -Infinity }]));

  async function traeDoc(t, signal) {
    const r = await pide(t.documento, signal);
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json();
  }

  async function trae(t) {
    const e = estado.get(t.id);
    e.proxima = ahora() + REINTENTO;
    try {
      e.modulo ||= await conPlazo(() => t.carga(), { espera });
      e.falla = null;
    } catch (x) {
      e.falla = 'no cargó su módulo';
      registra(`Tablero, tarjeta «${t.id}»:`, x);
    }
    try {
      e.doc = await conPlazo((signal) => traeDoc(t, signal), { espera });
      if (!e.falla) e.proxima = ahora() + t.minutos * 60e3;
    } catch (x) { // queda el documento anterior: el módulo juzga su edad y, sin ninguno, recibe null
      registra(`Tablero, tarjeta «${t.id}», ${t.documento}:`, x);
    }
    e.listo = true;
    avisa();
  }

  function linea(t, sedes, cuando) {
    const e = estado.get(t.id), mal = (por) => ({ id: t.id, titulo: t.titulo, texto: `No se pudo leer: ${por}`, hay: false });
    if (!e.listo) return { id: t.id, titulo: t.titulo, texto: 'Cargando…', hay: false };
    if (e.falla) return mal(e.falla);
    try {
      const x = e.modulo.tarjeta(e.doc, sedes, cuando), por = reparo(x);
      return por ? mal(por) : { id: t.id, titulo: t.titulo, texto: x.texto, hay: x.hay, enlace: x.enlace };
    } catch (x) {
      registra(`Tablero, tarjeta «${t.id}»:`, x);
      return mal('falló al calcularse');
    }
  }

  return {
    sigue(sesion) {
      return sesion ? Promise.all(lista.filter((t) => ahora() >= estado.get(t.id).proxima).map(trae)) : undefined;
    },
    /** El documento tal como llegó: undefined si no se pidió todavía o esa tarjeta no existe; null si nunca llegó. */
    doc: (id) => (estado.get(id)?.listo ? estado.get(id).doc : undefined),
    lineas: (interno, cuando) => lista.map((t) => linea(t, interno ? sedesActivas(interno) : [], cuando)),
  };
}
