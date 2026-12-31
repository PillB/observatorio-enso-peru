// La línea de un precio en el tiempo: un solo eje, huecos donde falta el dato y una regla para leer cada fecha con el puntero o el teclado.
import { html } from '../../lib/dom.js';
import { fechaCorta } from '../tiempo.js';
import { lista, soles } from './alimentos-modelo.js';

const W = 340, H = 210, M = { izq: 34, der: 8, alto: 10, bajo: 24 }, PASOS = [0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20];
const conAno = (f) => `${fechaCorta(f)} ${f.slice(0, 4)}`;
/** En el eje el año solo va si la línea pasa de uno a otro: «8 ago» y «29 oct» solos parecerían el mismo año. */
const enEje = (puntos) => (puntos[0][0].slice(0, 4) === puntos.at(-1)[0].slice(0, 4) ? fechaCorta : conAno);

/** El eje: de cuánto en cuánto y entre qué valores, con seis marcas o menos. */
export function eje(valores) {
  const min = Math.min(...valores), max = Math.max(...valores), paso = PASOS.find((p) => (max - min) / p <= 4) ?? 50, abajo = Math.floor(min / paso + 1e-9) * paso;
  const arriba = Math.max(abajo + paso, Math.ceil(max / paso - 1e-9) * paso);
  return { paso, abajo, arriba, marcas: Array.from({ length: Math.round((arriba - abajo) / paso) + 1 }, (_, k) => abajo + k * paso) };
}
function escala(series) {
  const dias = series[0].puntos.map(([f]) => Date.parse(f)), e = eje(series.flatMap((s) => s.puntos.map(([, v]) => v)).filter((v) => v !== null));
  const x = (k) => M.izq + (W - M.izq - M.der) * (dias[k] - dias[0]) / (dias.at(-1) - dias[0]), y = (v) => M.alto + (H - M.alto - M.bajo) * (1 - (v - e.abajo) / (e.arriba - e.abajo));
  return { ...e, x, y };
}
/** Un hueco corta la línea: unirla diría que hubo precio. */
export function trazo(puntos, x, y) {
  return puntos.map(([, v], k) => (v === null ? '' : `${k && puntos[k - 1][1] !== null ? 'L' : 'M'}${x(k).toFixed(1)} ${y(v).toFixed(1)}`)).join('');
}
const ultimo = (puntos) => puntos.reduce((u, [, v], k) => (v === null ? u : k), -1);

/** «23 dic: Arequipa S/ 9,19; Perú S/ 8,79». */
export const lectura = (series, k) => `${conAno(series[0].puntos[k][0])}: ${series.map((s) => `${s.nombre} ${s.puntos[k][1] === null ? 'sin dato' : soles(s.puntos[k][1])}`).join('; ')}`;

/** ``series``: [{nombre, puntos: [[día, precio]…]}], todas con las mismas fechas. ``que``: su nombre para quien no la ve. */
export function linea(id, series, que) {
  const { x, y, marcas, paso } = escala(series), fin = series[0].puntos.length - 1, medio = Math.round(fin / 2), fecha = enEje(series[0].puntos), pie = [[0, 'start'], [medio, 'middle'], [fin, 'end']];
  const dibuja = (s, i) => { const u = ultimo(s.puntos); return html`<path class="com-l com-l${i}" d="${trazo(s.puntos, x, y)}"/>${u < 0 ? '' : html`<circle class="com-p com-p${i}" cx="${x(u)}" cy="${y(s.puntos[u][1])}" r="4"/>`}`; };
  return html`<figure class="com-linea" data-linea="${id}"><ul class="com-claves">${series.map((s, i) => html`<li><i class="com-c${i}"></i>${s.nombre}</li>`)}</ul>
    <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${que}, ${lista(series.map((s) => s.nombre))}. La tabla dice lo mismo.">${marcas.map((v) => html`<line class="com-eje" x1="${M.izq}" x2="${W - M.der}" y1="${y(v)}" y2="${y(v)}"/><text x="${M.izq - 5}" y="${y(v) + 4}" text-anchor="end">${v.toFixed(paso < 0.1 ? 2 : paso < 1 ? 1 : 0).replace('.', ',')}</text>`)}
      ${pie.map(([k, ancla]) => html`<text x="${x(k)}" y="${H - 6}" text-anchor="${ancla}">${fecha(series[0].puntos[k][0])}</text>`)}<line class="com-cruz" x1="${x(fin)}" x2="${x(fin)}" y1="${M.alto}" y2="${H - M.bajo}"/>${series.map(dibuja)}</svg>
    <label class="com-regla"><span class="visually-hidden">Leer una fecha</span><input type="range" name="dia" min="0" max="${fin}" value="${fin}" aria-valuetext="${lectura(series, fin)}"></label><figcaption>${lectura(series, fin)}</figcaption></figure>`;
}

/** La fecha más cercana a un punto del dibujo; ``parte``: de 0 a 1, a lo ancho. */
export function cercana(series, parte) {
  const { x } = escala(series), van = series[0].puntos.map((_, k) => Math.abs(x(k) - parte * W));
  return van.indexOf(Math.min(...van));
}
/** Pone la regla en la fecha ``k``: mueve la raya y escribe lo que valía cada línea. */
export function marca(figura, series, k) {
  const { x } = escala(series), raya = figura.querySelector('.com-cruz'), regla = figura.querySelector('input'), dice = lectura(series, k);
  raya.setAttribute('x1', x(k));
  raya.setAttribute('x2', x(k));
  regla.value = k;
  regla.setAttribute('aria-valuetext', dice);
  figura.querySelector('figcaption').textContent = dice;
}
