// Los ríos y quebradas encima del mapa. No son avisos: un cauce no dice que hoy haya peligro, y por eso no usan los
// colores de los niveles. Los archivos los arma python/tools/build_rios_tablero.py y se piden solo si la persona los enciende.
import { html } from '../lib/dom.js';
import { pideJson } from './cortes-geo.js';

const DEL_PAIS = ['anchos', 'rios'], DE_UNO = [...DEL_PAIS, 'chicos', 'quebradas'];
const sonTrazos = (l) => Array.isArray(l) && l.every((x) => Array.isArray(x) && typeof x[1] === 'string');
/** El archivo tal como lo dibuja el mapa, o una falla: con otra forma detenía el mapa entero, y sin ningún trazo diría que ahí no hay ríos. */
function revisa(doc, clave) {
  const listas = (clave === 'pais' ? DEL_PAIS : DE_UNO).map((k) => doc?.[k]);
  if (!listas.every(sonTrazos) || !listas.some((l) => l.length)) throw new Error(`el archivo de ríos «${clave}» llegó con otra forma`);
  return doc;
}

/** ``datos``: {pais, '01': …}. Lo que falla, o llega con otra forma, se vuelve a pedir la próxima vez. */
export function cauces({ avisa, pide = pideJson }) {
  const datos = {}, pedidos = new Set(), fallaron = new Set();
  return {
    datos,
    falla: (clave) => fallaron.has(clave),
    async trae(clave) {
      if (pedidos.has(clave)) return;
      pedidos.add(clave);
      try { datos[clave] = revisa(await pide(`assets/capas/rios/${clave}.json`), clave); fallaron.delete(clave); } catch { pedidos.delete(clave); fallaron.add(clave); }
      avisa();
    },
  };
}

const linea = (clase, nombre) => ([n, d]) => html`<path class="${clase}" d="${d}"><title>${n || nombre}</title></path>`;
/** Muchos trazos en uno. Las orillas son el borde claro que va debajo: sin él, el azul se pierde sobre los tonos oscuros y sobre el rojo de un aviso. */
const juntos = (clase, ...listas) => { const d = listas.flat().map(([, t]) => t).join(''); return d && html`<path class="${clase}" d="${d}"></path>`; };
/** El dibujo que va sobre el color y debajo de los nombres. */
export function dibujaCauces(doc) {
  if (!doc) return '';
  const { rios, anchos = [], chicos = [], quebradas = [] } = doc;
  return html`<g class="tb-cauces">${juntos('tb-orilla tb-orilla-f', quebradas, chicos, anchos)}${juntos('tb-orilla tb-orilla-g', rios)}${juntos('tb-qda', quebradas, chicos)}${[...quebradas, ...chicos].map(linea('tb-toca', 'Cauce sin nombre en la Carta'))}${anchos.map(linea('tb-rio-a', 'Río'))}${rios.map(linea('tb-rio', 'Río'))}</g>`;
}

const FUENTE_RED = 'Trazo: cartografía del IGN, sin fecha de edición publicada. No indican que hoy haya un aviso.';
/** Lo que va debajo del mapa con los cauces encendidos: la leyenda y qué falta. ``cauces``: {sinMapa, depto, doc, falla}. */
export function pieCauces({ cauces: c }) {
  if (!c || c.sinMapa) return '';
  if (!c.doc) return html`<p class="tb-nota tb-clave tb-pie-cauces" role="status">${c.falla ? 'Los ríos no cargaron; se vuelven a pedir cada minuto.' : 'Cargando los ríos…'}</p>`;
  if (!c.depto) return html`<p class="tb-nota tb-clave tb-pie-cauces"><i class="tb-m-rio"></i>Ríos principales. ${FUENTE_RED} Toque un departamento para ver sus ríos y quebradas más largos.</p>`;
  const marcas = [['rio', 'Río'], c.doc.quebradas.length + c.doc.chicos.length > 0 && ['qda', 'Río corto o quebrada']].filter(Boolean);
  return html`<p class="tb-nota tb-clave tb-pie-cauces">${marcas.map(([k, que]) => html`<span class="tb-junto"><i class="tb-m-${k}"></i>${que}</span> `)}<br>Solo cauces con nombre y de ${c.doc.desde} km o más: faltan quebradas conocidas. ${FUENTE_RED}</p>`;
}
/** El botón que los enciende. */
export const botonCauces = (m) => html`<button type="button" class="tb-btn" data-cauces aria-pressed="${String(Boolean(m.cauces))}">Ríos y quebradas</button>`;
