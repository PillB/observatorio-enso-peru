// El mapa de un radar: la lluvia que vio (azul) o la que habría a una hora (magenta), con los límites, unas ciudades y hacia dónde va cada mancha.
import { html, raw } from '../../lib/dom.js';
import { reloj } from '../tiempo.js';
import { capa, muestra, proyecta } from './mapa.js';
import { LLUVIA, TRAMA } from './malla.js';
import { conFlecha, describe } from './radar.js';

/** Los mismos escalones que la lluvia medida, en magenta: lo proyectado nunca lleva el color de lo que se vio. */
export const FUTURA = [[1, '#f1d3e4'], [2, '#df9cc4'], [3, '#c2559a'], [4, '#94106a'], [5, '#6b0a4d'], [6, '#3d0029']];
/** Para ubicarse: nombre, latitud y longitud de la capital. */
const REFERENCIAS = {
  PIU: [['Piura', -5.195, -80.633], ['Sullana', -4.891, -80.688], ['Talara', -4.579, -81.269], ['Paita', -5.093, -81.099], ['Chulucanas', -5.097, -80.16], ['Huancabamba', -5.239, -79.45], ['Tumbes', -3.571, -80.459], ['Chiclayo', -6.767, -79.851]],
  LIM: [['Lima', -12.046, -77.043], ['Callao', -12.063, -77.147], ['Chosica', -11.936, -76.697], ['Lurín', -12.275, -76.87], ['Carabayllo', -11.89, -77.027], ['Matucana', -11.845, -76.386]],
};
const r2 = (v) => Math.round(v * 100) / 100;

function flecha(base, r, m, u) {
  const [a, b] = [m.centro, m.futuro.at(-1) ?? m.centro].map(([lat, lon]) => proyecta(base, lat, lon).map(r2));
  return html`<g class="to-tormenta"><title>A las ${reloj(r.imagen)}, ${describe(r, m)}</title>${m.futuro.length ? html`<line class="to-futuro" x1="${a[0]}" y1="${a[1]}" x2="${b[0]}" y2="${b[1]}"/><circle class="ra-punta" cx="${b[0]}" cy="${b[1]}" r="${r2(u * 0.6)}"/>` : ''}<circle class="to-centro" cx="${a[0]}" cy="${a[1]}" r="${r2(u)}"/></g>`;
}

function ciudad(base, [nombre, lat, lon], u) {
  const [x, y] = proyecta(base, lat, lon).map(r2);
  return html`<g class="ra-ciudad"><circle cx="${x}" cy="${y}" r="${r2(u * 0.55)}"/><text x="${r2(x + u)}" y="${r2(y - u * 0.7)}" font-size="${r2(u * 2.5)}">${nombre}</text></g>`;
}

/** `paso`: null es la imagen; si no, uno de `r.pasos`. `ancho`: el de la caja en pantalla, para que los rótulos midan siempre lo mismo. */
export function mapaDeRadar(doc, base, r, paso, celdas, ancho) {
  // Se recorta justo en la malla: más allá quedaría en blanco, que en este mapa quiere decir «sin lluvia».
  const { norte, oeste, paso: lado, filas, columnas } = r.malla, [x, y] = proyecta(base, norte, oeste), [x1, y1] = proyecta(base, norte - filas * lado, oeste + columnas * lado);
  const u = ((x1 - x) / ancho) * 4.6;
  const hora = reloj(new Date(Date.parse(r.imagen) + (paso?.minutos ?? 0) * 60e3).toISOString());
  const que = paso ? `Lluvia que habría a las ${hora} si sigue moviéndose igual` : `Lluvia que vio el radar de ${r.nombre} a las ${hora}`;
  return html`<svg class="to-svg ra-svg" viewBox="${[x, y, x1 - x, y1 - y].map(r2).join(' ')}" role="img" aria-label="${`${que}. El texto de al lado dice lo mismo.`}">
    <rect class="to-mar" x="-60" y="-60" width="${base.width + 120}" height="${base.height + 120}"/>
    ${base.departments.map((d) => html`<path class="to-tierra" d="${raw(d.d)}"/>`)}${capa(doc, base, r.malla, celdas, paso ? FUTURA : LLUVIA)}
    ${base.departments.map((d) => html`<path class="to-limite" d="${raw(d.d)}"/>`)}
    ${paso ? '' : conFlecha(r).van.map((m) => flecha(base, r, m, u))}${REFERENCIAS[r.clave].map((c) => ciudad(base, c, u))}</svg>`;
}

/** De mm/h a dBZ, al revés de como se calcularon (Z = 200 R^1,6): en Lima la leyenda habla de lo que el radar midió. */
const dbz = (mmh) => Math.round(10 * Math.log10(200 * mmh ** 1.6));

export function leyendaDeRadar(r, paso) {
  const { deEco } = r.radar, c = deEco ? r.malla.clases.map(dbz) : r.malla.clases;
  return html`<ul class="to-leyenda" aria-label="${deEco ? 'Fuerza del eco en dBZ' : 'Lluvia en milímetros por hora'}">${(paso ? FUTURA : LLUVIA).map(([, color], i) => muestra(color, i === c.length - 1 ? `${c[i]} o más` : `${c[i]} a ${c[i + 1]}`))}<li>${deEco ? 'dBZ, la fuerza del eco: a más eco, más lluvia' : 'mm por hora'}</li>${muestra(TRAMA, 'El radar no alcanza a ver')}</ul>`;
}
