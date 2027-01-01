// Dónde están las tomas: un círculo por lugar, del tamaño de lo que suele mandar, lleno hasta lo que mandó. El mismo código que los tubos.
import { html } from '../../lib/dom.js';
import { cabe } from './origen-modelo.js';

const LIMA = { lat: -12.05, lon: -76.98 };
/** Lo que mide el círculo más grande, en unidades del mapa. */
const MAYOR = 46;
export const enPlano = ({ lon0, lat1, k, cos }, { lat, lon }) => [(lon - lon0) * cos * k, (lat1 - lat) * k];

/** ``data-sitio`` y no ``data-toma``: al redibujar, el foco vuelve a la fila y no al mapa. ``tope``: lo más que mandó o suele mandar una toma en cualquier semana: con él, un círculo se compara entre semanas. */
export function mapa(pais, tomas, tope, puesta, cortes = []) {
  const radio = (v) => MAYOR * Math.sqrt((v ?? 0) / tope), [lx, ly] = enPlano(pais.lonLat, LIMA);
  const van = tomas.filter((x) => x.lugar !== 'otros').sort((a, b) => cabe(b) - cabe(a));
  return html`<svg class="cad-pais" viewBox="0 0 ${pais.width} ${pais.height}" role="img" aria-label="Mapa de los lugares que mandan. La lista de al lado dice lo mismo."><g class="cad-deptos">${pais.departments.map((d) => html`<path d="${d.d}"/>`)}</g>
    ${van.map((x) => { const [cx, cy] = enPlano(pais.lonLat, x); return html`<g class="cad-sitio${x.lugar === puesta ? ' cad-puesto' : ''}" data-sitio="${x.lugar}"><title>${x.nombre}</title><circle class="cad-suele" cx="${cx}" cy="${cy}" r="${radio(x.usual)}"/><circle class="cad-manda" cx="${cx}" cy="${cy}" r="${radio(x.hay)}"/></g>`; })}
    ${cortes.map((lugar) => pais.points?.[lugar]).filter(Boolean).map(([x, y]) => html`<path class="cad-triangulo" d="M${x} ${y - 19}L${x + 20} ${y + 15}H${x - 20}Z"/>`)}
    <g class="cad-destino"><path d="M${lx - 11} ${ly - 11}h22v22h-22z"/><text x="${lx - 18}" y="${ly + 9}">Lima</text></g></svg>`;
}
