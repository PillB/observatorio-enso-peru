// La pestaña «Detalle»: una subpestaña por dimensión de afuera, por bloque de adentro y para decidir
// (peligros y medidas). Muestra lo mismo que la ventana de
// detalle, en una página con dirección propia (#/detalle/rios) que se puede abrir directo o dejar a la vista.
import { html } from '../lib/dom.js';
import { DIMENSIONES } from './modelo1.js';
import { ejemplo } from './piezas.js';

export const BLOQUES = [['continuidad', 'Agencias'], ['infraestructura', 'Infraestructura'], ['salud_personal', 'Personal'], ['equipo_seguridad', 'Equipo'], ['entorno', 'Entorno'], ['inspeccion', 'Inspecciones']];
export const DECIDIR = [['peligros', 'Peligros'], ['medida', 'Medidas'], ['verificar', 'Por verificar']];
export const IDS = new Set([...DIMENSIONES, ...BLOQUES, ...DECIDIR].map(([id]) => id));

/** La subpestaña que nombra la dirección: «#/detalle/rios» da «rios»; una que no existe, la primera. */
export function subpestana(hash) {
  const m = /^#\/detalle(?:\/([a-z_]+))?$/.exec(hash);
  if (!m) return null;
  return IDS.has(m[1]) ? m[1] : DIMENSIONES[0][0];
}

const enlace = (actual) => ([id, nombre]) => html`<a href="#/detalle/${id}" ${id === actual ? html`aria-current="page"` : ''}>${nombre}</a>`;
const grupo = (titulo, lista, actual) => html`<div class="tb-subgrupo"><span id="sub-${titulo}">${titulo}</span><div role="group" aria-labelledby="sub-${titulo}">${lista.map(enlace(actual))}</div></div>`;

/** ``interno``: si la cuenta incluye lo de adentro. */
export const pantalla3 = (actual, { titulo, cuerpo, demo }, interno = true) => html`<div class="tb-p3">
  <nav class="tb-sub" aria-label="Detalle por tema">${grupo('Frente externo', DIMENSIONES, actual)}${interno ? [grupo('Frente interno', BLOQUES, actual), grupo('Decidir', DECIDIR, actual)] : ''}</nav>
  <section class="tb-panel" aria-labelledby="t-detalle" data-tema="${actual}"><header><h2 id="t-detalle">${titulo}</h2>${ejemplo(demo)}</header><div class="tb-detalle" role="region" aria-labelledby="t-detalle" tabindex="0">${cuerpo}</div></section></div>`;
