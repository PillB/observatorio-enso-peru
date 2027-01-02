// Lo que el mapa de tormentas lleva de cerca: los distritos de un departamento y, en uno, sus ríos, su capital y los sitios de su ciudad.
// La lluvia se pinta igual que de lejos: una celda del satélite mide unos kilómetros, y acercarse no la hace más fina.
import { html } from '../../lib/dom.js';
import { dibujaCauces } from '../cauces.js';
import { sitiosEn } from '../zoom-dibujo.js';
import { distritoDe, enTrazo, marcoDe } from '../zoom-niveles.js';

const r2 = (v) => Math.round(v * 100) / 100;
const listo = (e, geo) => Boolean(geo.pais && geo.distritos[e.depto] && (!e.distrito || geo.capitales));
/** El recuadro [x, y, ancho, alto] de un lugar, o ``null`` si sus límites no llegaron. */
export function recuadroDe(e, geo) {
  if (!e.depto || !listo(e, geo)) return null;
  const m = marcoDe(e, geo), lado = Math.max(m.ancho, m.alto);
  return [m.x + (m.ancho - lado) / 2, m.y + (m.alto - lado) / 2, lado, lado];
}
/** En qué departamento o distrito cae un punto del mapa; vacío si en ninguno. */
export const deptoEn = (base, xy) => base.departments.find((d) => enTrazo(xy, d.d))?.code || '';
export const distritoEn = (geo, depto, xy) => Object.entries(geo.distritos[depto] || {}).find(([, d]) => enTrazo(xy, d))?.[0] || '';

const sitio = (r) => ({ xy: [x, y], nombre, tipo, letra }) => html`<g class="tb-sitio"><title>${nombre} (${tipo})</title><circle cx="${r2(x)}" cy="${r2(y)}" r="${r2(r)}"/><text x="${r2(x)}" y="${r2(y)}" font-size="${r2(r * 1.4)}">${letra}</text></g>`;
/** ``px``: unidades del mapa por píxel: los nombres y las marcas miden lo mismo a cualquier distancia. */
export function dibujaCerca(e, geo, px) {
  if (!e.depto || !listo(e, geo)) return '';
  const bordes = (e.distrito && geo.finos[e.depto]) || geo.distritos[e.depto], d = distritoDe(geo.capitales, e.distrito), nombre = (c) => distritoDe(geo.capitales, c)?.nombre || '';
  const m = d && marcoDe(e, geo), sitios = e.ciudad ? sitiosEn(geo.sitios[e.depto], m, geo.pais).van : [];
  return html`<g class="to-cerca">${Object.entries(bordes).map(([c, t]) => html`<path class="to-distrito${c === e.distrito ? ' to-este' : ''}" d="${t}"><title>${nombre(c)}</title></path>`)}
    ${d ? html`${dibujaCauces(geo.rios[e.depto])}${sitios.map(sitio(px * 8))}<rect class="to-capital" x="${r2(d.xy[0] - px * 4)}" y="${r2(d.xy[1] - px * 4)}" width="${r2(px * 8)}" height="${r2(px * 8)}"/><text x="${r2(d.xy[0])}" y="${r2(d.xy[1] - px * 12)}" font-size="${r2(px * 13)}">${d.capital || d.nombre}</text>` : ''}</g>`;
}
