// Las vías cerradas en la ficha de un departamento de «Alimentos»: cuáles, qué las cerró, lo cerrado entre Lima y él, y por dónde ir. Solo dibuja.
// Los cierres son del reporte del MTC (capa-vias.js); las rutas que los rodean, de ese reporte y de la lista revisada a mano (docs/tablero/desvios.md).
import { DEP_NAMES } from '../../lib/departamentos.js';
import { html } from '../../lib/dom.js';
import { fmtNumber } from '../../lib/format.js';
import { comoEsta } from '../desvios.js';
import { rutasDelCierre } from '../desvios-cortes.js';
import { enlace } from '../piezas.js';
import { enElCamino } from '../vias.js';
import { desde, mayuscula } from '../vias-vista.js';

const SUTRAN = 'https://alertasviales.sutran.gob.pe/';
/** Más que estas van plegadas: Arequipa llegó a tener once. */
const A_LA_VISTA = 3;

const una = (ahora) => (c) => (c.texto ? html`<li><b>${c.lugar}</b>: ${c.texto}</li>`
  : html`<li><b>${c.via}, ${c.km}</b>, ${c.lugar}. ${mayuscula(c.que)}, ${desde(c, ahora)}.${c.alterna ? ` Ruta alterna: ${c.alterna}.` : ''}</li>`);
function lista(cerradas, ahora) {
  const van = [...cerradas].sort((a, b) => (b.desde ?? 0) - (a.desde ?? 0)), resto = van.slice(A_LA_VISTA);
  return html`<ul class="ali-cierres">${van.slice(0, A_LA_VISTA).map(una(ahora))}</ul>${resto.length ? html`<details><summary>Ver ${resto.length === 1 ? 'la otra' : `las otras ${fmtNumber(resto.length)}`}</summary><ul class="ali-cierres">${resto.map(una(ahora))}</ul></details>` : ''}`;
}

const lugares = (son) => [...new Set(son.map((c) => c.lugar))].join(', ');
const camino = (depto) => ({ via, son }) => html`<p><b>Entre Lima y ${DEP_NAMES[depto]}:</b> ${via} cerrada en ${lugares(son)}.</p>`;

/** Las rutas que rodean esos cierres y que se pueden usar: un plan que no empezó, o una de otro cierre, no dicen por dónde ir hoy. */
const SIRVEN = ['indicada', 'limitada'];
export const rutasDe = (cerradas, doc) => [...new Set(cerradas.flatMap((c) => rutasDelCierre(c, doc?.rutas || [])))].filter((r) => SIRVEN.includes(r.estado));
const ruta = (ahora) => (r) => html`<li>${r.sentidos[0].hacia}: ${r.sentidos[0].por.join(' → ')}. <small>${r.emisor}. ${comoEsta(r, ahora).palabra}.${r.aviso ? ` ${r.aviso}.` : ''}</small></li>`;

/** ``via``: la señal de alimentos-senales.js. ``rutas``: la lista de desvíos, o null si no llegó. */
export function viasDelDepto({ via, rutas, depto, ahora }) {
  if (!via?.cerradas) return '';
  const suyas = via.cerradas.filter((c) => c.depto === depto), antes = enElCamino(via.cerradas, depto), van = rutasDe([...suyas, ...antes.flatMap((x) => x.son)], rutas);
  return html`${suyas.length ? lista(suyas, ahora) : ''}${antes.map(camino(depto))}${van.length ? html`<p><b>Por dónde ir:</b></p><ul class="ali-cierres">${van.map(ruta(ahora))}</ul>` : ''}${enlace(SUTRAN, 'Mapa de alertas de la SUTRAN')}`;
}
