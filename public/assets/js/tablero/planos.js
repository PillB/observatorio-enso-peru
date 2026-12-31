// El plano de la ventana abierta: cuál es, qué sentido se resalta y qué tan cerca se mira. Va aparte del resto de la ventana, que no se
// rehace al tocar sus botones. Los planos los arma python/tools/build_trazos_desvios.py; cada uno se pide al abrir su ruta.
import { PASOS, planoCarretera, planoCiudad, planoTodas, sinLinea, sinPlano } from './planos-vista.js';

export const INDICE = 'trazos', TODAS = 'lima-callao';
/** En un teléfono el plano entero no se lee: abre un paso más cerca. */
const ANGOSTO = 520;
const entre = (v, a, b) => Math.max(a, Math.min(b, v));

/** Qué dibujo tiene una ruta: el plano de sus calles, su carretera o ninguno. */
export function tieneTrazo(indice, id) {
  if (indice?.ciudad?.[id]) return 'ciudad';
  return indice?.carretera?.[id] ? 'carretera' : '';
}

/** ``planos``: el almacén (cauces.js) con el índice y los planos. ``limites``: los del mapa, por el contorno del país. ``sitio``: dónde va. */
export function visor({ planos, limites, sitio }) {
  let abierta = null, estado = { lado: -1, zoom: 0 }, pedidos = new Set();
  const indice = () => planos.datos[INDICE];
  /** 'ciudad', 'carretera', '' si la ruta no tiene línea, o null mientras el índice no llega. */
  const que = () => (abierta.id === TODAS ? 'ciudad' : indice() ? tieneTrazo(indice(), abierta.id) : null);
  const DIBUJA = {
    ciudad: () => planos.datos[abierta.id] && (abierta.id === TODAS ? planoTodas : planoCiudad)(planos.datos[abierta.id], estado, indice().osm),
    carretera: () => limites.datos.pais && planoCarretera(indice().carretera[abierta.id], limites.datos.pais, estado, indice().osm, abierta),
    '': sinLinea,
  };
  const falla = () => planos.falla(INDICE) || planos.falla(abierta.id) || (que() === 'carretera' && limites.datos.falla);
  /** Un plano al que le falta una parte cuenta como que no cargó: las calles escritas siguen debajo. */
  function dibujo() {
    try { return (indice() && DIBUJA[que()]()?.toString()) || sinPlano(falla()); } catch { return sinPlano(true); }
  }
  /** Cada archivo una vez: el que falla no se vuelve a pedir solo, porque su aviso traería aquí de nuevo. */
  const una = (clave, trae) => { if (!pedidos.has(clave)) { pedidos.add(clave); trae(); } };
  function pide() {
    una(INDICE, () => planos.trae(INDICE));
    if (que() === 'ciudad') una(abierta.id, () => planos.trae(abierta.id));
    if (que() === 'carretera') una('pais', () => limites.trae([]));
  }
  const empieza = () => { pedidos = new Set(); pide(); pinta(); };
  /** Pone lo que se mira en el centro. ``donde``: 0 a 1 de ancho y de alto. */
  function centra(caja, [x, y]) {
    if (!caja) return;
    caja.scrollLeft = x * caja.scrollWidth - caja.clientWidth / 2;
    caja.scrollTop = y * caja.scrollHeight - caja.clientHeight / 2;
  }
  const centro = (caja) => [(caja.scrollLeft + caja.clientWidth / 2) / caja.scrollWidth, (caja.scrollTop + caja.clientHeight / 2) / caja.scrollHeight];
  /** Al abrir, el centro es el punto que se inunda. */
  const alAbrir = () => { const d = planos.datos[abierta.id]; return d?.inunda ? [d.inunda[0][0] / d.ancho, d.inunda[0][1] / d.alto] : [0.5, 0.5]; };
  function pinta(toca = '') {
    const lugar = sitio();
    if (!lugar || !abierta) return;
    const antes = lugar.querySelector('.tb-plano-caja'), donde = antes ? centro(antes) : alAbrir();
    lugar.innerHTML = dibujo().toString();
    centra(lugar.querySelector('.tb-plano-caja'), donde);
    if (toca) lugar.querySelector(toca)?.focus({ preventScroll: true });
  }
  const cambia = (nuevo, toca) => { estado = { ...estado, ...nuevo }; pinta(toca); };
  return {
    /** Abre el plano de una ruta en la ventana que ya se puso. ``clase``: cómo va su línea, igual que en el mapa. ``cortes``: los que caen en la misma ruta. */
    abre(id, { clase = '', cortes = [] } = {}) {
      abierta = { id, clase, cortes };
      estado = { lado: -1, zoom: (sitio()?.clientWidth || ANGOSTO) < ANGOSTO ? 1 : 0 };
      empieza();
    },
    /** Los cierres de la ruta abierta y cómo va su línea con ellos, si se supieron después de abrirla. */
    cortes(suyos, clase) { if (abierta) Object.assign(abierta, { cortes: suyos, clase }); },
    /** Llegó o falló un archivo. Al llegar el índice se sabe qué más pedir. */
    llego() {
      if (!abierta || !sitio() || sitio().querySelector('.tb-plano-caja')) return;
      pide();
      pinta();
    },
    acciones: {
      lado: (k) => cambia({ lado: Number(k) }, `[data-lado="${k}"]`),
      acerca: (paso) => cambia({ zoom: entre(estado.zoom + Number(paso), 0, PASOS - 1) }, `[data-acerca="${paso}"]`),
      otravez: empieza,
    },
  };
}
