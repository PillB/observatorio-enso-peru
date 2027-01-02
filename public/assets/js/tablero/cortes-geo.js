// El mapa de los cortes de agua: el contorno del país y, en recuadro, las provincias con más cortes, por distrito. Usa los
// mismos límites que los demás mapas del sitio y los pide solo al abrir la pestaña del mapa.
import { DEP_NAMES } from '../lib/departamentos.js';

const SITIO = new URL('../../../', import.meta.url);
const RECUADROS = 2;
/** Tamaño de cada recuadro en la página, en px: con él se calcula la letra. */
export const RECUADRO = { ancho: 260, alto: 230 };
const LETRA = 11;

/** Los números de un trazo «M x y l dx dy … z», como puntos absolutos. */
export function puntos(d) {
  const salida = [];
  let x = 0, y = 0;
  for (const [, orden, resto] of d.matchAll(/([MLl])([^MLlZz]*)/g)) {
    const n = (resto.match(/-?\d*\.?\d+/g) || []).map(Number);
    for (let k = 0; k + 1 < n.length; k += 2) {
      [x, y] = orden === 'l' ? [x + n[k], y + n[k + 1]] : [n[k], n[k + 1]];
      salida.push([x, y]);
    }
  }
  return salida;
}

/** La caja que encierra unos trazos: {x, y, ancho, alto}. */
export function caja(trazos) {
  const p = trazos.flatMap(puntos), xs = p.map(([x]) => x), ys = p.map(([, y]) => y);
  const x = Math.min(...xs), y = Math.min(...ys);
  return { x, y, ancho: Math.max(...xs) - x, alto: Math.max(...ys) - y };
}

const peorPor = (cortes, clave) => cortes.reduce((m, c) => m.set(clave(c), Math.max(m.get(clave(c)) ?? c.rango, c.rango)), new Map());
const entre = (v, min, max) => Math.max(min, Math.min(max, v));

/** Ningún nombre tapa a otro ni se sale: de arriba abajo, cada uno al menos una línea después del anterior. */
export function separa(nombres, letra, { x, ancho }) {
  let antes = -Infinity;
  return [...nombres].sort((a, b) => a.y - b.y).map((n) => {
    const medio = n.texto.length * letra * 0.29, y = Math.max(n.y, antes + letra * 1.15);
    antes = y;
    return { ...n, y, x: entre(n.x, x + medio, x + ancho - medio) };
  });
}

const centro = (texto, trazo) => { const c = caja([trazo]); return { texto, x: c.x + c.ancho / 2, y: c.y + c.alto / 2 }; };

/** ``callan``: los departamentos de los que no se sabe. Llevan la trama y su nombre: en blanco parecían sin cortes. */
function nacional({ departments, width, height }, cortes, callan) {
  const color = peorPor(cortes, (c) => c.codigo.slice(0, 2)), marco = { x: 0, y: 0, ancho: width, alto: height }, letra = 21;
  const cuenta = (code) => cortes.filter((c) => c.codigo.startsWith(code)).length;
  const calla = new Set(callan.map((x) => x.codigo).filter((c) => !color.has(c)));
  const zonas = departments.map(({ code, d }) => ({ d, toca: ['depto', code], rango: color.get(code), calla: calla.has(code) }));
  const nombres = departments.filter((x) => color.has(x.code) || calla.has(x.code)).map((x) => centro(`${DEP_NAMES[x.code]}: ${calla.has(x.code) ? 'sin dato' : cuenta(x.code)}`, x.d));
  return { marco, letra, zonas, nombres: separa(nombres, letra, marco) };
}

/** Las provincias donde hay más de un distrito con cortes, de la que tiene más a la que tiene menos. */
export function provincias(cortes) {
  const suyas = new Map();
  for (const c of cortes.filter((x) => x.codigo.length === 6)) suyas.set(c.codigo.slice(0, 4), [...(suyas.get(c.codigo.slice(0, 4)) || []), c]);
  return [...suyas].filter(([, l]) => new Set(l.map((c) => c.codigo)).size > 1).sort((a, b) => b[1].length - a[1].length).slice(0, RECUADROS);
}

function recuadro(distritos, [codigo, cortes]) {
  const color = peorPor(cortes, (c) => c.codigo), con = [...color.keys()].filter((c) => distritos[c]);
  if (!con.length) return null;
  const c = caja(con.map((k) => distritos[k])), borde = 0.15 * Math.max(c.ancho, c.alto);
  const marco = { x: c.x - borde, y: c.y - borde, ancho: c.ancho + 2 * borde, alto: c.alto + 2 * borde };
  const porPx = Math.max(marco.ancho / RECUADRO.ancho, marco.alto / RECUADRO.alto), ancho = porPx * RECUADRO.ancho, alto = porPx * RECUADRO.alto;
  const visto = { x: marco.x - (ancho - marco.ancho) / 2, y: marco.y - (alto - marco.alto) / 2, ancho, alto }, letra = LETRA * porPx;
  const nombre = (k) => cortes.find((x) => x.codigo === k).distrito;
  const provincia = codigo === '1501' ? 'Lima Metropolitana' : cortes[0].dentro;
  return { titulo: provincia, marco: visto, letra, zonas: Object.entries(distritos).map(([k, d]) => ({ d, toca: ['distrito', k], rango: color.get(k) })), nombres: separa(con.map((k) => centro(nombre(k), distritos[k])), letra, visto) };
}

/** Los mapas que se dibujan con lo que ya llegó. */
export function mapas({ pais, distritos }, cortes, callan = []) {
  if (!pais) return [];
  const cerca = provincias(cortes).map((p) => distritos[p[0].slice(0, 2)] && recuadro(distritos[p[0].slice(0, 2)], p)).filter(Boolean);
  return [nacional(pais, cortes, callan), ...cerca];
}

/** Una red que se queda muda no contesta ni falla: sin un plazo, «Cargando…» no terminaba nunca y nada se volvía a pedir. */
const PACIENCIA = 60e3;
export async function pideJson(ruta) {
  const r = await fetch(new URL(ruta, SITIO), { signal: AbortSignal.timeout?.(PACIENCIA) });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
}

/** La pestaña abierta y los límites ya pedidos. ``avisa`` corre cuando llega algo nuevo que dibujar. */
export function geografia({ avisa, pide = pideJson }) {
  const datos = { pais: null, distritos: {}, falla: false }, pedidos = new Set();
  const trae = async (ruta, guarda) => {
    if (pedidos.has(ruta)) return;
    pedidos.add(ruta);
    try { guarda(await pide(ruta)); datos.falla = false; } catch { pedidos.delete(ruta); datos.falla = true; }
    avisa();
  };
  return {
    datos,
    /** El país y los distritos de esos departamentos. */
    trae: (deptos) => Promise.all([trae('assets/peru-map.json', (x) => { datos.pais = x; }), ...deptos.map((d) => trae(`assets/distritos/${d}.json`, (x) => { datos.distritos[d] = x.districts; }))]),
    async para(cortes) {
      const deptos = new Set(provincias(cortes).map(([c]) => c.slice(0, 2)));
      await this.trae([...deptos]);
    },
  };
}
