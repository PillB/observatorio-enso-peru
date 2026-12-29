// Los ríos y quebradas encima del mapa, y los puntos críticos de la ANA. No son avisos: un cauce no dice que hoy haya peligro, y por eso no usan los
// colores de los niveles. Los archivos los arma python/tools/build_rios_tablero.py y se piden solo si la persona los enciende.
import { DEP_NAMES } from '../lib/departamentos.js';
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { pideJson } from './cortes-geo.js';

export const PERIODO = 2026;
/** Los dos niveles de peligro que la ANA les da. */
export const PUNTO = { 2: 'alto', 3: 'muy alto' };

/** ``datos``: {pais, '01': …}. Lo que falla se vuelve a pedir la próxima vez. */
export function cauces({ avisa, pide = pideJson }) {
  const datos = {}, pedidos = new Set(), fallaron = new Set();
  return {
    datos,
    falla: (clave) => fallaron.has(clave),
    async trae(clave) {
      if (pedidos.has(clave)) return;
      pedidos.add(clave);
      try { datos[clave] = await pide(`assets/capas/rios/${clave}.json`); fallaron.delete(clave); } catch { pedidos.delete(clave); fallaron.add(clave); }
      avisa();
    },
  };
}

const linea = (clase, nombre) => ([n, d]) => html`<path class="${clase}" d="${d}"><title>${n || nombre}</title></path>`;
const queEs = ([, , nivel, tipo, cauce, distrito, peligros]) => `${tipo} ${cauce}, ${distrito}: punto crítico, peligro ${PUNTO[nivel]}${peligros ? `. ${peligros}` : ''}`;
/** Los de peligro muy alto van al final: si dos se tapan, se ve el peor. */
const porNivel = (puntos) => [...puntos].sort((a, b) => a[2] - b[2]);

/** El dibujo que va sobre el color y debajo de los nombres. ``ancho``: lo que mide lo que se ve, para que los puntos no crezcan al acercarse. */
export function dibujaCauces(doc, ancho) {
  if (!doc) return '';
  const { rios, anchos = [], chicos = [], quebradas = [], conPunto = [], puntos = [] } = doc, r = ancho * 0.009;
  return html`<g class="tb-cauces">${quebradas.map(linea('tb-qda', 'Quebrada sin nombre en la Carta'))}${chicos.map(linea('tb-qda', 'Río'))}${anchos.map(linea('tb-rio-a', 'Río'))}${rios.map(linea('tb-rio', 'Río'))}${conPunto.map(linea('tb-qda-p', 'Quebrada sin nombre en la Carta'))}${porNivel(puntos).map((p) => html`<circle class="tb-pc-${p[2]}" cx="${p[0]}" cy="${p[1]}" r="${r}"><title>${queEs(p)}</title></circle>`)}</g>`;
}

const cuantos = (puntos, nivel) => fmtNumber(puntos.filter((p) => p[2] === nivel).length);
const FUENTE_RED = 'Trazo: Carta Nacional del IGN, sin fecha de edición publicada.';
function dichoDepto(puntos, depto) {
  if (!puntos) return '';
  if (!puntos.length) return `La ANA no lista puntos críticos en ${DEP_NAMES[depto]} (periodo ${PERIODO}).`;
  return `Puntos críticos de la ANA, periodo ${PERIODO}: ${cuantos(puntos, 3)} de peligro muy alto y ${cuantos(puntos, 2)} de peligro alto.`;
}

/** Lo que va debajo del mapa con los cauces encendidos: la leyenda y qué falta. ``m``: {cauces: {doc, falla}, depto}. */
export function pieCauces({ cauces: c, depto }) {
  if (!c) return '';
  if (!c.doc) return html`<p class="tb-nota tb-pie-cauces" role="status">${c.falla ? 'Los ríos no cargaron; se vuelven a pedir cada minuto.' : 'Cargando los ríos…'}</p>`;
  if (!depto) return html`<p class="tb-nota tb-pie-cauces"><i class="tb-m-rio"></i>Ríos principales (IGN). Toque un departamento para ver sus quebradas.</p>`;
  return html`<p class="tb-nota tb-pie-cauces"><i class="tb-m-rio"></i>Río <i class="tb-m-qda"></i>Quebrada${c.doc.puntos?.length ? html` <i class="tb-m-pc3"></i>Punto crítico muy alto <i class="tb-m-pc2"></i>Alto` : ''}. ${dichoDepto(c.doc.puntos, depto)} ${FUENTE_RED} No indican que hoy haya un aviso.</p>`;
}
/** El botón que los enciende. */
export const botonCauces = (m) => html`<button type="button" class="tb-btn" data-cauces aria-pressed="${String(Boolean(m.cauces))}">Ríos y quebradas</button>`;
