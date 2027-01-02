// El mapa de tormentas: una malla pintada, los departamentos encima y las marcas. Recibe todo ya calculado.
//
// La proyección es la de assets/peru-map.json (la usan los demás mapas del sitio): plana, así que cada malla es un
// rectángulo. Se dibuja sin suavizar: una celda es una celda, y se nota hasta dónde llega el detalle.
import { html, raw } from '../../lib/dom.js';
import { reloj } from '../tiempo.js';
import { BANDAS, contorno, LLUVIA, pinta, TRAMA } from './malla.js';

export const proyecta = ({ lonLat: q }, lat, lon) => [(lon - q.lon0) * q.k * q.cos, (q.lat1 - lat) * q.k];
export const deshace = ({ lonLat: q }, x, y) => [q.lat1 - y / q.k, q.lon0 + x / (q.k * q.cos)];
const r1 = (v) => Math.round(v * 10) / 10;

/** El recuadro de un departamento, con aire alrededor y nunca más angosto que `minimo`. */
export function recuadro(base, codigo, minimo = 90) {
  const dep = base.departments.find((d) => d.code === codigo);
  if (!dep) return [0, 0, base.width, base.height];
  const n = dep.d.match(/-?\d+(?:\.\d+)?/g).map(Number), xs = n.filter((_, i) => i % 2 === 0), ys = n.filter((_, i) => i % 2);
  const x0 = Math.min(...xs), y0 = Math.min(...ys), ancho = Math.max(...xs) - x0, alto = Math.max(...ys) - y0;
  const lado = Math.max(minimo, ancho * 1.25, alto * 1.25);
  return [x0 + ancho / 2 - lado / 2, y0 + alto / 2 - lado / 2, lado, lado];
}

/** Acerca (`veces` < 1) o aleja un recuadro sin salirse del mapa. Los botones no acercan más de 40 unidades; a un distrito se llega tocándolo. */
export function acerca([x, y, w, h], veces, base) {
  const nw = Math.min(base.width, Math.max(Math.min(40, w), w * veces)), nh = nw * (h / w);
  return [Math.max(0, Math.min(base.width - nw, x + (w - nw) / 2)), Math.max(0, Math.min(Math.max(0, base.height - nh), y + (h - nh) / 2)), nw, nh];
}

/** Corre un recuadro un tercio de su tamaño, sin salirse del mapa. */
export function mueve([x, y, w, h], [alEste, alSur], base) {
  const dentro = (v, tope) => Math.max(0, Math.min(Math.max(0, tope), v));
  return [dentro(x + (alEste * w) / 3, base.width - w), dentro(y + (alSur * h) / 3, base.height - h), w, h];
}

/** Dónde empieza y dónde termina una malla en el mapa. */
const esquinas = (base, m) => [proyecta(base, m.norte, m.oeste), proyecta(base, m.norte - m.filas * m.paso, m.oeste + m.columnas * m.paso)];

/** La malla como imagen, puesta en su lugar del mapa. */
export function capa(doc, base, malla, celdas, bandas) {
  const lienzo = Object.assign(doc.createElement('canvas'), { width: malla.columnas, height: malla.filas });
  lienzo.getContext('2d').putImageData(new ImageData(pinta(celdas, bandas), malla.columnas, malla.filas), 0, 0);
  const [[x0, y0], [x1, y1]] = esquinas(base, malla);
  return html`<image href="${lienzo.toDataURL('image/png')}" x="${r1(x0)}" y="${r1(y0)}" width="${r1(x1 - x0)}" height="${r1(y1 - y0)}" preserveAspectRatio="none" image-rendering="pixelated"/>`;
}

/** La línea del porcentaje elegido. */
function borde(base, malla, celdas, umbral) {
  const [[x0, y0], [x1, y1]] = esquinas(base, malla), r4 = (v) => Math.round(v * 1e4) / 1e4;
  return html`<path class="to-borde" transform="translate(${r4(x0)} ${r4(y0)}) scale(${r4((x1 - x0) / malla.columnas)} ${r4((y1 - y0) / malla.filas)})" d="${contorno(celdas, malla, umbral)}"/>`;
}

const punto = (base, [lat, lon]) => proyecta(base, lat, lon).map(r1);
const linea = (base, puntos, clase) => html`<polyline class="${clase}" points="${puntos.map((p) => punto(base, p).join(',')).join(' ')}"/>`;

const TENDENCIA = { crece: 'crece', 'se debilita': 'se debilita', estable: 'sigue igual' };

/** Una tormenta en palabras, para quien no ve el mapa o pasa el ratón. */
export function describe(t) {
  const hacia = t.rumbo ? `va al ${t.rumbo} a ${t.velocidadKmH} km/h` : 'casi no se mueve';
  return `Tormenta ${t.id}: ${hacia}, ${TENDENCIA[t.tendencia] ?? 'recién aparece'}; hasta ${t.maximoMmH} mm/h en ${t.areaKm2} km²`;
}

/** Una tormenta: por dónde vino (azul), por dónde seguiría una hora (magenta) y el círculo donde quedó 9 de cada 10 veces. */
function tormenta(base, t, u) {
  const [x, y] = punto(base, t.centro), fin = t.futuro.at(-1), [fx, fy] = punto(base, fin.centro);
  const radio = (fin.radioKm[1] / 111.2) * base.lonLat.k;
  return html`<g class="to-tormenta"><title>${describe(t)}</title>${t.pasado.length ? linea(base, [t.centro, ...t.pasado.map((p) => p.centro)], 'to-pasado') : ''}
    ${t.rumbo ? html`${linea(base, [t.centro, ...t.futuro.map((p) => p.centro)], 'to-futuro')}<circle class="to-error" cx="${fx}" cy="${fy}" r="${r1(radio)}"/><text x="${fx}" y="${fy}" font-size="${r1(u * 2)}">${reloj(fin.hora)}</text>` : ''}
    <circle class="to-centro" cx="${x}" cy="${y}" r="${r1(u * 0.9)}"/></g>`;
}

const marca = (base, l, u, clase, rotulo) => {
  const [x, y] = proyecta(base, l.lat, l.lon).map(r1);
  return html`<g class="${clase}"><title>${l.nombre}</title><path d="M${x} ${y}l${r1(-u)} ${r1(-u * 2.1)}a${r1(u * 1.12)} ${r1(u * 1.12)} 0 1 1 ${r1(u * 2)} 0z"/>${rotulo ? html`<text x="${r1(x + u * 1.5)}" y="${r1(y - u * 1.2)}" font-size="${r1(u * 2.4)}">${l.nombre}</text>` : ''}</g>`;
};

/** Cuántas tormentas se dibujan con su recorrido: todas juntas a escala del país se taparían. */
export const CON_RECORRIDO = 25;
const ROTULOS = 12;

/**
 * El SVG completo. `vista`: {caja, k, px}: el recuadro, qué se muestra y cuántas unidades del mapa mide un píxel de
 * pantalla (las marcas y los rótulos miden lo mismo con cualquier acercamiento). k = -1 es la lluvia de la última imagen y 0 a 3, la
 * ventana. `marcas`: {lugares, elegido, umbral, cerca}, con lo de cerca.js ya dibujado.
 * El texto del mapa no reemplaza a la lista: las dos dicen lo mismo y la lista se puede leer sin ver el mapa.
 */
export function mapa(doc, base, { hora, lluvia, celdas, ventanas, tormentas }, vista, { lugares, elegido, umbral, cerca = '' }) {
  const ahora = vista.k < 0, v = ventanas[vista.k], u = vista.px * 6.5;
  const fondo = ahora ? capa(doc, base, lluvia, celdas, LLUVIA) : capa(doc, base, v.malla, v.celdas, BANDAS);
  const que = ahora ? `Lluvia que vio el satélite a las ${reloj(hora)}` : `Probabilidad de lluvia fuerte de ${reloj(v.desde)} a ${reloj(v.hasta)}`;
  return html`<svg class="to-svg" viewBox="${vista.caja.map(r1).join(' ')}" role="img" aria-label="${`${que}. La lista de al lado dice lo mismo en texto.`}">
    <rect class="to-mar" x="-60" y="-60" width="${base.width + 120}" height="${base.height + 120}"/>
    ${base.departments.map((d) => html`<path class="to-tierra" d="${raw(d.d)}"/>`)}
    ${fondo}${ahora ? '' : borde(base, v.malla, v.celdas, umbral)}
    ${base.departments.map((d) => html`<path class="to-limite" d="${raw(d.d)}"/>`)}${cerca}
    ${ahora ? tormentas.slice(0, CON_RECORRIDO).map((t) => tormenta(base, t, u)) : ''}
    ${lugares.map((l) => marca(base, l, u, 'to-lugar', lugares.length <= ROTULOS))}
    ${elegido ? marca(base, elegido, u, 'to-elegido', false) : ''}</svg>`;
}

const SIN = 'Sin dato: ahí no se sabe';
export const muestra = (color, texto) => html`<li><svg viewBox="0 0 14 14" aria-hidden="true"><rect width="14" height="14" rx="2" fill="${color}"/></svg>${texto}</li>`;

/** `hueco`: si lo que se muestra trae celdas sin dato, que no son celdas sin lluvia. */
export function leyenda(k, clases, hueco, umbral) {
  if (k < 0) return html`<ul class="to-leyenda" aria-label="Lluvia en milímetros por hora">${LLUVIA.map(([c, color], i) => muestra(color, i === LLUVIA.length - 1 ? `${clases[i]} o más` : `${clases[i]} a ${clases[i + 1]}`))}<li>mm por hora</li>${hueco ? muestra(TRAMA, SIN) : ''}</ul>`;
  return html`<ul class="to-leyenda" aria-label="Probabilidad de lluvia fuerte">${BANDAS.map(([desde, color], i) => muestra(color, i === BANDAS.length - 1 ? `${desde} % o más` : `${desde} a ${BANDAS[i + 1][0] - 1} %`))}<li><svg viewBox="0 0 14 14" aria-hidden="true"><path class="to-borde" d="M0 7h14"/></svg>Borde de ${umbral} %</li>${hueco ? muestra(TRAMA, SIN) : ''}</ul>`;
}
