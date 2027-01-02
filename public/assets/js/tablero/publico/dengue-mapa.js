// El mapa de la página de dengue: círculos sobre los límites, en las unidades de peru-map.json. Solo cálculo y texto SVG.
// ``unidad`` es cuánto mide un píxel en esas unidades: con ella el círculo y la letra salen del mismo tamaño en el mapa
// del país que en el de un departamento.
import { html } from '../../lib/dom.js';

const MAYOR = 17, MENOR = 3.5, LETRA = 11.5;

/** Radio en píxeles: el área del círculo es proporcional al valor. */
export const radio = (valor, max) => Math.max(MENOR, MAYOR * Math.sqrt(Math.max(0, valor) / max));

/** La caja {x, y, w, h} que encierra ``puntos`` con margen y con la proporción ancho/alto pedida. */
export function encuadre(puntos, proporcion) {
  const xs = puntos.map((p) => p[0]), ys = puntos.map((p) => p[1]);
  const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const w = Math.max(x1 - x0, (y1 - y0) * proporcion, 6) * 1.2;
  return { x: (x0 + x1 - w) / 2, y: (y0 + y1 - w / proporcion) / 2, w, h: w / proporcion };
}

/** Un círculo por fila que tenga punto, el mayor primero para que el menor quede encima y se pueda tocar. */
export function circulos(filas, puntos, { valor, max, unidad }) {
  return filas.filter((f) => puntos[f.codigo])
    .map((f) => ({ codigo: f.codigo, nombre: f.nombre, x: puntos[f.codigo][0], y: puntos[f.codigo][1], r: radio(valor(f), max) * unidad }))
    .sort((a, b) => b.r - a.r);
}

/** El círculo más cercano al punto, si está a menos de ``alcance``. */
export function cercano(lista, x, y, alcance) {
  const d = (c) => Math.max(0, Math.hypot(c.x - x, c.y - y) - c.r);
  const mejor = lista.reduce((a, c) => (!a || d(c) < d(a) || (d(c) === d(a) && c.r < a.r) ? c : a), null);
  return mejor && d(mejor) <= alcance ? mejor : null;
}

const chocan = (a, b) => a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;

/** Los cuatro sitios donde puede ir un nombre: a la derecha, a la izquierda, debajo y encima de su círculo. */
function sitios(c, unidad) {
  const largo = c.nombre.length * LETRA * 0.55 * unidad, alto = LETRA * unidad, aire = c.r + 3 * unidad;
  const caja = (x0, y0, ancla) => ({ x0, x1: x0 + largo, y0, y1: y0 + alto, ancla, x: { start: x0, middle: c.x, end: x0 + largo }[ancla] });
  return [caja(c.x + aire, c.y - alto / 2, 'start'), caja(c.x - aire - largo, c.y - alto / 2, 'end'), caja(c.x - largo / 2, c.y + aire, 'middle'), caja(c.x - largo / 2, c.y - aire - alto, 'middle')];
}

const cabe = (n, caja) => n.x0 >= caja.x && n.x1 <= caja.x + caja.w && n.y0 >= caja.y && n.y1 <= caja.y + caja.h;

/** Qué círculos llevan su nombre al lado: del mayor al menor, mientras no pise a otro. Los demás lo dicen al tocarlos. */
export function nombres(lista, caja, unidad, tope = 14) {
  const ocupado = lista.map((c) => ({ x0: c.x - c.r, x1: c.x + c.r, y0: c.y - c.r, y1: c.y + c.r })), puestos = [];
  for (const c of lista) {
    if (puestos.length >= tope) break;
    const n = sitios(c, unidad).find((x) => cabe(x, caja) && !ocupado.some((o) => chocan(x, o)));
    if (!n) continue;
    ocupado.push(n);
    puestos.push({ nombre: c.nombre, x: n.x, y: n.y0 + LETRA * 0.85 * unidad, ancla: n.ancla });
  }
  return puestos;
}

const f2 = (n) => Number(n.toFixed(2));

/** El dibujo. ``formas``: [{ d, clase, depto, distrito }]; ``otros``: los distritos con casos que no están en las listas. */
export function dibujo({ id, titulo, caja, unidad, formas, otros = [], lista, rotulos = [] }) {
  return html`<svg class="den-svg" data-mapa="${id}" viewBox="${[caja.x, caja.y, caja.w, caja.h].map(f2).join(' ')}" role="img" aria-label="${titulo}">
    ${formas.map((f) => html`<path class="${f.clase}" ${f.depto ? html`data-depto="${f.depto}"` : ''} ${f.distrito ? html`data-distrito="${f.distrito}"` : ''} d="${f.d}"/>`)}
    ${otros.map((c) => html`<circle class="den-otro" data-cod="${c.codigo}" cx="${c.x}" cy="${c.y}" r="${f2(1.7 * unidad)}"/>`)}
    ${lista.map((c) => html`<circle class="den-circulo" data-cod="${c.codigo}" cx="${c.x}" cy="${c.y}" r="${f2(c.r)}"/>`)}
    ${rotulos.map((n) => html`<text class="den-rotulo" x="${f2(n.x)}" y="${f2(n.y)}" text-anchor="${n.ancla}" font-size="${f2(LETRA * unidad)}">${n.nombre}</text>`)}
  </svg>`;
}
