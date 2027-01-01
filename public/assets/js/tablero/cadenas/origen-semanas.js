// Semana por semana: las columnas de un lugar y, debajo, el precio con lo usual detrás, lo que costó después y el rango de lo que viene. Va en una sola
// tira para que lo que pasó y lo que puede pasar se lean de izquierda a derecha.
import { html } from '../../lib/dom.js';
import { fechaCorta, MES, rangoDeDias, sumaDias } from '../tiempo.js';
import { comparado, loQueViene, SD, t } from './origen-dice.js';
import { cabe, racha, usualDe } from './origen-modelo.js';
import { conArticulo, nombreDe } from './origen-nombres.js';

const ALTO = 44, ALTO_PRECIO = 64;
/** Las semanas que vienen caben en la misma tira: el pronóstico sigue a la línea y no es otra figura. */
export const FUTURO = 4;
const SEMANA = 6048e5;
const enX = (k) => k * 10 + 5;
export const semanaDe = (fechas, i, cuantas) => rangoDeDias({ desde: sumaDias(fechas[i], -7 * cuantas + 1), hasta: fechas[i] });

// --- Las toneladas --------------------------------------------------------------------------------------------------------

const clase = (k, i, n) => (k > i ? 'cad-col cad-luego' : k > i - n ? 'cad-col cad-col-si' : 'cad-col');
/** La caja es lo usual y lo lleno, lo que llegó. Una semana sin dato queda vacía y sin caja. Lo de después de la semana que se mira va tenue. */
function columnas(x, fechas, i, n) {
  const tope = Math.max(1, ...fechas.map((_, k) => cabe({ hay: x.serie[k], usual: x.usual[k] }))), y = (v) => ALTO * (1 - (v ?? 0) / tope);
  const barra = (que, k, v) => html`<rect class="${que}" x="${k * 10 + 1.5}" width="7" y="${y(v)}" height="${ALTO - y(v)}"/>`;
  return fechas.map((f, k) => html`<g class="${clase(k, i, n)}">${barra('cad-col-u', k, x.usual[k])}${barra('cad-col-h', k, x.serie[k])}</g>`);
}

// --- El precio ------------------------------------------------------------------------------------------------------------

/** Una línea entre dos semanas: se corta donde falta el dato, no lo salta. */
const raya = (v, y, desde, hasta) => v.map((q, k) => (q === null || k < desde || k > hasta ? '' : `${k > desde && v[k - 1] !== null ? 'L' : 'M'}${enX(k)} ${y(q).toFixed(1)}`)).join('');
const trazo = (que, d) => (d ? html`<path class="${que}" d="${d}"/>` : '');
/** De los rangos que el documento deja dibujar, los dos que se distinguen a este tamaño: 8 de cada 10 y, dentro, la mitad. */
const FRANJAS = { 80: ['p10', 'p90'], 50: ['p25', 'p75'] };
const franjas = (p) => [80, 50].filter((n) => (p.rangos ?? [80]).includes(n));
function franja(l, x0, desde, y, [abajo, arriba]) {
  const van = l.map((s, j) => [enX(x0 + 1 + j), s]), ida = van.map(([x, s]) => `${x} ${y(s[arriba]).toFixed(1)}`), vuelta = [...van].reverse().map(([x, s]) => `${x} ${y(s[abajo]).toFixed(1)}`);
  return `M${enX(x0)} ${y(desde).toFixed(1)}L${[...ida, ...vuelta].join('L')}Z`;
}
/** El rango se abre desde el último precio. */
function abanico(p, x0, y) {
  const l = p.semanas, cerca = l[0].base, centro = `M${enX(x0)} ${y(cerca).toFixed(1)}${l.map((s, j) => `L${enX(x0 + 1 + j)} ${y(s.p50).toFixed(1)}`).join('')}`;
  return html`${franjas(p).map((n) => trazo(`cad-abanico cad-abanico-${n}`, franja(l, x0, cerca, y, FRANJAS[n])))}${trazo('cad-linea cad-linea-p', centro)}`;
}
/** El último día suelto ya pasó: va siempre, haya o no pronóstico. Sin él, un salto de tres días no se vería. */
const ultimoDia = ({ reciente: r }, fechas, y) => (r && r.fecha > fechas.at(-1) ? trazo('cad-punto cad-punto-ya', `M${enX(fechas.length - 1) + (10 * (Date.parse(r.fecha) - Date.parse(fechas.at(-1)))) / SEMANA} ${y(r.indice).toFixed(1)}h0`) : '');
/** Hasta dónde sube el precio: lo que hubo, lo usual, lo de después y lo que viene, todo en la misma escala desde cero. */
const techo = (v, usual, nodo, p) => 1.08 * Math.max(...[...v, ...usual, nodo.reciente?.indice ?? null, ...(p?.semanas ?? []).map((s) => s.p90)].filter((x) => x !== null));
function linea(nodo, fechas, i, p) {
  const en = new Map(nodo.serie), v = fechas.map((f) => en.get(f) ?? null), usual = fechas.map((f) => usualDe(nodo, f)), tope = techo(v, usual, nodo, p), y = (q) => ALTO_PRECIO * (1 - q / tope), fin = fechas.length - 1;
  const despues = html`${trazo('cad-linea', raya(v, y, i, fin))}${p ? abanico(p, fin, y) : ''}${ultimoDia(nodo, fechas, y)}`;
  return html`${trazo('cad-usual', raya(usual, y, 0, fin))}<g class="${i < fin ? 'cad-luego' : ''}">${despues}</g>${trazo('cad-linea', raya(v, y, 0, i))}${v[i] === null ? '' : trazo('cad-punto', `M${enX(i)} ${y(v[i]).toFixed(1)}h0`)}`;
}

// --- La tira --------------------------------------------------------------------------------------------------------------

const dibujo = (cuerpo, ancho, alto, dice) => html`<svg class="${alto === ALTO ? '' : 'cad-alta'}" viewBox="0 0 ${ancho} ${alto}" preserveAspectRatio="none" role="img" aria-label="${dice} La tabla de abajo dice lo mismo.">${cuerpo}</svg>`;
/** El mes va bajo su primera semana. Todas las columnas miden lo mismo, y así cada nombre cae en la suya. */
const meses = (fechas) => html`<div class="cad-meses" aria-hidden="true">${fechas.map((f, k) => html`<span>${k === 0 || f.slice(5, 7) !== fechas[k - 1].slice(5, 7) ? MES[Number(f.slice(5, 7)) - 1] : ''}</span>`)}</div>`;
const conLoQueViene = (fechas) => [...fechas, ...Array.from({ length: FUTURO }, (_, k) => sumaDias(fechas.at(-1), 7 * (k + 1)))];
const suRacha = (x, i) => (racha(x, i) > 1 ? `. Van ${racha(x, i)} semanas con menos de la mitad de lo usual` : '');
const rotuloDelPrecio = ({ reciente: r }, dice, ultima) => html`<p class="cad-rotulo"><b>Precio al por mayor en Lima</b><small><strong>${dice || SD}</strong>, todas las variedades. En gris, lo usual de otros años${r && r.fecha > ultima ? `; el cuadro, el ${fechaCorta(r.fecha)}` : ''}</small></p>`;
function viene({ pronostico: p, motivo, nombre }) {
  const [hizo, ojo, paso] = loQueViene(p, motivo, conArticulo(nombre));
  return html`<p class="cad-viene">${p && !p.publicable ? html`<span class="tb-ejemplo">En prueba</span> ` : ''}<b>Lo que viene.</b> ${hizo}<b>${ojo}</b>${paso}</p>`;
}
/** ``x``: el lugar elegido o el total de Lima. ``a``: el alimento, con su precio y su pronóstico. ``botones``: los que mueven las semanas. */
export function tiempo(x, a, { i, n, desde, botones }) {
  const fechas = a.origen.semanas, todas = conLoQueViene(fechas), ancho = todas.length * 10;
  return html`<div class="cad-tiempo"><p class="cad-rotulo"><b>${nombreDe(x)}</b><small>${t(x.serie[i])} en la semana al ${fechaCorta(fechas[i])}; suele ser ${t(x.usual[i])}${suRacha(x, i)}</small></p>${dibujo(columnas(x, fechas, i, n), ancho, ALTO, `${nombreDe(x)}, ${fechas.length} semanas: lo que mandó y lo que suele mandar.`)}
    ${rotuloDelPrecio(a.precio, comparado(a.precio, fechas[i]), fechas.at(-1))}${dibujo(linea(a.precio, fechas, i, a.pronostico), ancho, ALTO_PRECIO, 'Precio al por mayor en las mismas semanas, y el usual.')}
    <div class="cad-botones">${botones}</div><div class="cad-regla">${meses(todas)}<input type="range" name="semana" aria-label="Semana" min="${desde}" max="${fechas.length - 1}" value="${i}" aria-valuetext="${semanaDe(fechas, i, n)}"></div>
    ${viene(a)}</div>`;
}
