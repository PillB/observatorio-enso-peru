// Lo que comparten los diez: números, colores de noche, y el montaje que lleva cada visor de una escena a la otra.
export const miles = (x) => String(Math.round(x)).replace(/\B(?=(\d{3})+(?!\d))/g, ' ').replace('-', '−'); // espacio fino que no se corta
export const signo = (x) => (Math.round(x) > 0 ? '+' : Math.round(x) < 0 ? '−' : '') + miles(Math.abs(Math.round(x)));
export const coma = (x, d = 2) => (!Number.isFinite(x) ? 'sin dato' : x.toFixed(d)).replace('.', ',').replace('-', '−');
export const entre = (x, a, b) => Math.min(b, Math.max(a, x));
export const mezcla = (a, b, t) => a + (b - a) * t;
export const suave = (t) => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2);
export const LETRA = "system-ui, -apple-system, 'Segoe UI', Roboto, Inter, sans-serif";
/** Colores del escenario de noche. Cada uno tiene su marca o su palabra al lado: nunca va el color solo. */
export const N = { fondo: '#07131f', alto: '#10263a', texto: '#f3f7fb', suave: '#b9c8d6', tenue: '#8ea2b5', linea: '#2b4359', oro: '#ffc44d', agua: '#5fe0d0', rojo: '#ff6b5e', rosa: '#ff8ae6', azul: '#7cc4ff', verde: '#8fdc8a' };
export const azar = (k, s = 1) => { const x = Math.sin(k * 127.1 + s * 311.7) * 43758.5453; return x - Math.floor(x); };

/** Texto sobre el lienzo, con borde oscuro para que se lea encima de los cerros. */
export function escribe(g, t, x, y, { tam = 13, peso = 600, color = N.texto, ancla = 'left', borde = 3.5, base = 'alphabetic', tinta = 'rgba(5,14,24,0.88)' } = {}) {
  g.font = `${peso} ${tam}px ${LETRA}`; g.textAlign = ancla; g.textBaseline = base; g.lineJoin = 'round';
  if (borde) { g.strokeStyle = tinta; g.lineWidth = borde; g.strokeText(t, x, y); } g.fillStyle = color; g.fillText(t, x, y);
}
/** Rótulos que no se pisan: cada uno se corre hacia arriba o abajo hasta encontrar lugar. */
export function acomoda(cajas, W, H) {
  const puestas = [];
  for (const c of cajas) {
    c.x = entre(c.x, 4, W - c.w - 4); let mejor = null;
    for (const dy of [0, -14, 14, -28, 28, -42, 42, -56, 56, -70, 70, 84, -84]) { const y = entre(c.y + dy, 2, H - c.h - 2); if (!puestas.some((p) => c.x < p.x + p.w + 4 && p.x < c.x + c.w + 4 && y < p.y + p.h + 2 && p.y < y + c.h + 2)) { mejor = y; break; } }
    if (mejor === null) { c.fuera = true; continue; } c.y = mejor; puestas.push(c);
  }
  return cajas.filter((c) => !c.fuera);
}
export function fondoNoche(g, W, H) { const d = g.createLinearGradient(0, 0, 0, H); d.addColorStop(0, '#050d16'); d.addColorStop(0.62, '#0a1b2b'); d.addColorStop(1, '#0d2438'); g.fillStyle = d; g.fillRect(0, 0, W, H); }

/** El nodo donde se dibuja: un lienzo o un SVG, según el visor. */
function hazNodo(lienzo, W, H, densidad) {
  if (!lienzo) {
    const nodo = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); nodo.setAttribute('viewBox', `0 0 ${W} ${H}`);
    return { nodo, g: null };
  }
  const nodo = document.createElement('canvas'); nodo.width = Math.round(W * densidad); nodo.height = Math.round(H * densidad);
  return { nodo, g: nodo.getContext('2d') };
}
const entreMedidas = (de, a, s) => (typeof a === 'number' && typeof de === 'number' ? mezcla(de, a, s) : a);

/** Monta un visor en W × H. `quieto`: sin nada que se mueva solo. Devuelve cómo llevarlo de una escena a otra. */
const DE_SIEMPRE = { tel: false, mini: false, densidad: 1, escena: 0, quieto: false };
export function monta(visor, pedido) {
  const { W, H, tel, mini, densidad, escena, quieto: callado } = { ...DE_SIEMPRE, ...pedido }; let quieto = callado;
  const h = visor.hace({ W, H, tel, mini, densidad }); const meta = (k) => ({ ...visor.escenas[0].m, ...visor.escenas[k].m });
  let i = Math.min(escena, visor.escenas.length - 1); let de = meta(i); let a = de; let t = 1; let reloj = 0; let ahora = { ...de }; let sucio = true;
  const { nodo, g } = hazNodo(h.lienzo, W, H, densidad); const solo = () => !!h.corre && !quieto;
  const pinta = (dt) => {
    const e = { i, r: visor.escenas[i].r ?? 0, reloj, dt, quieto, mudando: t < 1 };
    if (g) { g.setTransform(densidad, 0, 0, densidad, 0, 0); h.dibuja(g, ahora, e); return; }
    const x = h.dibuja(ahora, e); if (x !== null) nodo.innerHTML = x;
  };
  const avanza = (dt) => {
    t = Math.min(1, t + dt / (visor.dura ?? 1100)); const s = suave(t);
    for (const k in a) ahora[k] = entreMedidas(de[k], a[k], s);
    sucio = true;
  };
  const api = {
    nodo, W, H, hace: h, get escena() { return i; }, get ahora() { return ahora; }, get meta() { return a; },
    va(j, pronto = false) { i = j; h.escena?.(j, visor.escenas[j]); api.hacia(meta(j), pronto); },
    hacia(m, pronto = false) { de = { ...ahora }; a = { ...a, ...m }; t = pronto ? 1 : 0; if (pronto) ahora = { ...a }; sucio = true; },
    /** Avanza el tiempo; dice si todavía hay algo que mover. */
    tic(dt) {
      if (!quieto) reloj += dt;
      if (t < 1) avanza(dt);
      if (sucio || solo()) { sucio = false; pinta(dt); if (t === 1) ahora = { ...a }; }
      return t < 1 || solo();
    },
    ensucia() { sucio = true; }, calla(x) { quieto = x; sucio = true; },
  };
  const entra = () => { ahora = { ...ahora, ...visor.entra }; de = { ...ahora }; a = meta(i); t = 0; };
  h.api = api; h.escena?.(i, visor.escenas[i]); if (visor.entra && !quieto && !mini && !i) entra();
  pinta(0); sucio = false; return api;
}
/** Un texto puede ser fijo o salir de lo que el visor muestra en ese momento. */
export const texto = (x, h) => { const t = typeof x === 'function' ? x(h ?? {}) : x; return typeof t === 'string' ? t.replace(/\.{2,}/g, (p) => (p.length === 2 ? '.' : p)) : t; };
