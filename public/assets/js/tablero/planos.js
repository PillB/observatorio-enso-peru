// El plano de la ventana abierta: cuál es, qué sentido se resalta y qué tan cerca se mira. Va aparte del resto de la ventana, que no se
// rehace al tocar sus botones. Los planos los arma python/tools/build_trazos_desvios.py; cada uno se pide al abrir su ruta.
import { PASOS, planoCarretera, planoCiudad, planoTodas, sinPlano } from './planos-vista.js';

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
  let abierta = null, estado = { lado: -1, zoom: 0 };
  const indice = () => planos.datos[INDICE];
  /** Lo que hace falta para dibujarla: su plano, o el índice y el contorno. */
  const suClave = () => (abierta?.que === 'carretera' ? INDICE : abierta?.id);
  const listo = () => Boolean(indice() && planos.datos[suClave()] && (abierta.que !== 'carretera' || limites.datos.pais));
  function dibujo() {
    if (!listo()) return sinPlano(planos.falla(suClave()) || planos.falla(INDICE));
    const { osm, carretera } = indice();
    if (abierta.que === 'carretera') return planoCarretera(carretera[abierta.id], limites.datos.pais, estado, osm, abierta.planeada);
    return (abierta.id === TODAS ? planoTodas : planoCiudad)(planos.datos[abierta.id], estado, osm);
  }
  function pide() { planos.trae(INDICE); planos.trae(suClave()); if (abierta.que === 'carretera') limites.trae([]); }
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
    /** Abre el plano de una ruta en la ventana que ya se puso. ``planeada``: todavía no hay un cierre. */
    abre(id, que, planeada = false) {
      abierta = { id, que, planeada };
      estado = { lado: -1, zoom: (sitio()?.clientWidth || ANGOSTO) < ANGOSTO ? 1 : 0 };
      pide();
      pinta();
    },
    /** Llegó o falló un archivo: si es del plano abierto, se dibuja. */
    llego() { if (abierta && !sitio()?.querySelector('.tb-plano-caja')) pinta(); },
    acciones: {
      lado: (k) => cambia({ lado: Number(k) }, `[data-lado="${k}"]`),
      acerca: (paso) => cambia({ zoom: entre(estado.zoom + Number(paso), 0, PASOS - 1) }, `[data-acerca="${paso}"]`),
      otravez: () => { pide(); pinta(); },
    },
  };
}
