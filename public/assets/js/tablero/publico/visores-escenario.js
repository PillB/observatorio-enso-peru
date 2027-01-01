// El escenario: pone un visor en su caja, lo mueve y atiende el dedo o el ratón. No sabe nada de los datos ni de los textos.
import { monta } from '../visores/base.js';

/** Las dos medidas en que está dibujado cada visor: a lo ancho, y alto y angosto para el teléfono. */
export const MEDIDA = { ancho: { W: 850, H: 490 }, tel: { W: 366, H: 470 } };
const LEJOS = 6; // desde cuántos puntos un toque ya es un arrastre
const AFUERA = -99;

/** Dónde va el globo para no salirse de la pantalla: encima del dedo, o debajo si arriba no hay lugar. */
export const lugarGlobo = ({ x, y, w, h, ancho }) => ({ left: Math.max(8, Math.min(ancho - w - 8, x - w / 2)), top: y - h - 18 < 8 ? y + 22 : y - h - 18 });

function globo(nodo) {
  return (t, x, y) => {
    nodo.hidden = !t;
    if (!t) return;
    nodo.textContent = t;
    const { left, top } = lugarGlobo({ x, y, w: nodo.offsetWidth, h: nodo.offsetHeight, ancho: nodo.ownerDocument.defaultView.innerWidth });
    nodo.style.left = `${left}px`;
    nodo.style.top = `${top}px`;
  };
}

const clase = (h) => ['vis-lienzo', !h.lienzo && 'vis-claro', h.mueve ? 'vis-gira' : h.toca && 'vis-toca'].filter(Boolean).join(' ');

/** Arrastrar gira lo que se puede girar; tocar elige; con ratón, pasar por encima ya dice qué es. */
function atiende(api, { dice, corre, alTocar }) {
  const { nodo, hace: h, W, H } = api;
  let ini = null;
  const aqui = (ev) => { const r = nodo.getBoundingClientRect(); return [((ev.clientX - r.left) / r.width) * W, ((ev.clientY - r.top) / r.height) * H]; };
  const sucio = () => { api.ensucia(); corre(); };
  function arrastra(ev) {
    if (!ini.lejos && Math.hypot(ev.clientX - ini.x, ev.clientY - ini.y) > LEJOS) {
      ini.lejos = true;
      try { nodo.setPointerCapture(ev.pointerId); } catch { /* ya se soltó */ }
    }
    if (ini.lejos && h.mueve) { h.mueve(ev.clientX - ini.ux, ev.clientY - ini.uy); dice(null); corre(); }
    Object.assign(ini, { ux: ev.clientX, uy: ev.clientY });
  }
  const suelta = (ev) => {
    const i = ini;
    ini = null;
    if (!i || i.lejos || !h.toca) return;
    dice(h.toca(...aqui(ev), true), ev.clientX, ev.clientY);
    sucio();
    alTocar();
  };
  nodo.addEventListener('pointerdown', (ev) => { ini = { x: ev.clientX, y: ev.clientY, ux: ev.clientX, uy: ev.clientY, lejos: false }; });
  nodo.addEventListener('pointermove', (ev) => {
    if (ini && ev.buttons) arrastra(ev);
    else if (ev.pointerType === 'mouse' && h.toca) { dice(h.toca(...aqui(ev), false), ev.clientX, ev.clientY); sucio(); }
  });
  nodo.addEventListener('pointerup', suelta);
  nodo.addEventListener('pointercancel', () => { ini = null; });
  nodo.addEventListener('pointerleave', (ev) => {
    if (ev.pointerType !== 'mouse' || ini || !h.toca) return;
    h.toca(AFUERA, AFUERA, false);
    dice(null);
    sucio();
  });
}

/**
 * ``caja``: dónde va el dibujo. ``pasa(dt)``: lo que también avanza con el tiempo (la historia); dice si sigue.
 * Devuelve ``pone``, ``va``, ``corre``, ``calla`` y el dibujo puesto en ``api``.
 */
export function escenario(caja, { nodoGlobo, pasa = () => false, alTocar = () => {} }) {
  const ventana = caja.ownerDocument.defaultView, dice = globo(nodoGlobo);
  let api = null, cuadro = 0, antes = 0;
  const pide = () => { cuadro = ventana.requestAnimationFrame(da); };
  function corre() {
    if (cuadro) return;
    antes = 0;
    pide();
  }
  function da(t) {
    cuadro = 0;
    if (!caja.isConnected) return; // la persona ya se fue: no queda nada andando
    const dt = antes ? Math.min(60, t - antes) : 16;
    antes = t;
    const dibuja = Boolean(api && caja.offsetParent !== null && api.tic(dt));
    if (pasa(dt) || dibuja) pide();
  }
  return {
    get api() { return api; }, corre, dice,
    pone(visor, { tel, escena, quieto }) {
      const m = tel ? MEDIDA.tel : MEDIDA.ancho, densidad = Math.min(2, Math.max(1, ((caja.clientWidth || m.W) / m.W) * (ventana.devicePixelRatio || 1)));
      dice(null);
      api = monta(visor, { ...m, tel, densidad, escena, quieto });
      api.nodo.setAttribute('role', 'img');
      caja.className = clase(api.hace);
      caja.replaceChildren(api.nodo);
      atiende(api, { dice, corre, alTocar });
      corre();
    },
    quita() { api = null; dice(null); caja.replaceChildren(); },
    va(k, pronto) { dice(null); api.va(k, pronto); corre(); },
    calla(quieto) { api?.calla(quieto); corre(); },
  };
}
