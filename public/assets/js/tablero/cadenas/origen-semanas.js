// Semana por semana: las columnas de un lugar y, debajo, el precio con lo usual detrás, lo que costó después y el rango de lo que viene. Va en una sola
// tira para que lo que pasó y lo que puede pasar se lean de izquierda a derecha.
import { html } from '../../lib/dom.js';
import { fechaCorta, MES, rangoDeDias, sumaDias } from '../tiempo.js';
import { anos } from './origen-anos.js';
import { comparado, loQueViene, loUsualQueViene, SD, t } from './origen-dice.js';
import { cabe, racha, salto, usualDe } from './origen-modelo.js';
import { nombreDe } from './origen-nombres.js';

const ALTO = 44, ALTO_PRECIO = 64;
/** Las semanas que vienen caben en la misma tira: el pronóstico sigue a la línea y no es otra figura. */
export const FUTURO = 4;
const SEMANA = 6048e5;
const enX = (k) => k * 10 + 5;
/** Un día cualquiera, en la misma tira: entre dos semanas o después de la última. */
const enDia = (fecha, fechas) => enX(fechas.length - 1) + (10 * (Date.parse(fecha) - Date.parse(fechas.at(-1)))) / SEMANA;
export const semanaDe = (fechas, i, cuantas) => rangoDeDias({ desde: sumaDias(fechas[i], -7 * cuantas + 1), hasta: fechas[i] });

// --- Las toneladas --------------------------------------------------------------------------------------------------------

const clase = (k, i, n) => (k > i ? 'cad-col cad-luego' : k > i - n ? 'cad-col cad-col-si' : 'cad-col');
/** Lo usual es el gris de atrás, como en el precio; lo que llegó va delante, y lo que pasa de lo usual, más oscuro, como en los tubos. Una semana sin dato queda
 *  vacía. Lo de después de la semana que se mira va tenue. */
function columnas(x, fechas, i, n) {
  const tope = Math.max(1, ...fechas.map((_, k) => cabe({ hay: x.serie[k], usual: x.usual[k] }))), y = (v) => ALTO * (1 - (v ?? 0) / tope);
  const barra = (que, k, hasta, desde = 0) => (hasta > desde ? html`<rect class="${que}" x="${k * 10 + 1.5}" width="7" y="${y(hasta)}" height="${y(desde) - y(hasta)}"/>` : '');
  return fechas.map((f, k) => {
    const hay = x.serie[k], usual = x.usual[k];
    return html`<g class="${clase(k, i, n)}">${barra('cad-col-u', k, usual)}${barra('cad-col-h', k, Math.min(hay, usual ?? hay))}${barra('cad-col-m', k, hay, usual ?? hay)}</g>`;
  });
}

// --- El precio ------------------------------------------------------------------------------------------------------------

/** Una línea entre dos semanas: se corta donde falta el dato, no lo salta. */
const raya = (v, y, desde, hasta) => v.map((q, k) => (q === null || k < desde || k > hasta ? '' : `${k > desde && v[k - 1] !== null ? 'L' : 'M'}${enX(k)} ${y(q).toFixed(1)}`)).join('');
/** El suelo de una línea, cortado donde ella se corta: lo usual es terreno, y lo de este año, la línea que va encima. */
function suelo(v, y) {
  const tramos = [[]];
  v.forEach((q, k) => (q === null ? tramos.push([]) : tramos.at(-1).push(k)));
  return tramos.filter((l) => l.length > 1).map((l) => `M${enX(l[0])} ${ALTO_PRECIO}${l.map((k) => `L${enX(k)} ${y(v[k]).toFixed(1)}`).join('')}L${enX(l.at(-1))} ${ALTO_PRECIO}Z`).join('');
}
const trazo = (que, d) => (d ? html`<path class="${que}" d="${d}"/>` : '');
/** De los rangos que el documento deja dibujar, los dos que se distinguen a este tamaño: 8 de cada 10 y, dentro, la mitad. */
const FRANJAS = { 80: ['p10', 'p90'], 50: ['p25', 'p75'] };
const franjas = (p) => [80, 50].filter((n) => (p.rangos ?? [80]).includes(n));
function franja(van, inicio, y, [abajo, arriba]) {
  const ida = van.map(([x, s]) => `${x} ${y(s[arriba]).toFixed(1)}`), vuelta = [...van].reverse().map(([x, s]) => `${x} ${y(s[abajo]).toFixed(1)}`);
  return `M${inicio}L${[...ida, ...vuelta].join('L')}Z`;
}
/** El rango se abre desde el último precio con que se hizo, en su fecha: si hay semanas nuevas, van encima y se ve por dónde de la franja iba el precio.
 *  El del lunes sabe más que las toneladas, a las que les falta el domingo: su última semana no cabe en la tira. */
function abanico(p, fechas, y) {
  const van = p.semanas.map((s) => [enDia(s.fecha, fechas), s]).filter(([x]) => x < enX(fechas.length + FUTURO)), inicio = `${enDia(p.corte, fechas)} ${y(p.semanas[0].base).toFixed(1)}`;
  return html`${franjas(p).map((n) => trazo(`cad-abanico cad-abanico-${n}`, franja(van, inicio, y, FRANJAS[n])))}${trazo('cad-linea cad-linea-p', `M${inicio}${van.map(([x, s]) => `L${x} ${y(s.p50).toFixed(1)}`).join('')}`)}`;
}
/** El último día suelto ya pasó: va siempre, haya o no pronóstico. Sin él, un salto de tres días no se vería. */
const ultimoDia = ({ reciente: r }, fechas) => (r && r.fecha > fechas.at(-1) ? [enDia(r.fecha, fechas), r.indice] : null);
/** Hasta dónde sube el precio: lo que hubo, lo usual, lo de después y lo que viene, todo en la misma escala desde cero. */
const techo = (v, usual, nodo, p) => 1.08 * Math.max(...[...v, ...usual, nodo.reciente?.indice ?? null, ...(p?.semanas ?? []).map((s) => s.p90)].filter((x) => x !== null));
/** La línea y sus marcas, que van aparte: dentro de un dibujo que se estira, un punto sale ovalado en Safari. */
function linea(nodo, fechas, i, p) {
  const en = new Map(nodo.serie), v = fechas.map((f) => en.get(f) ?? null), usual = [...fechas.map((f) => usualDe(nodo, f)), ...(nodo.usualesQueVienen ?? []).slice(0, FUTURO).map(([, q]) => q)], tope = techo(v, usual, nodo, p), y = (q) => ALTO_PRECIO * (1 - q / tope), fin = fechas.length - 1;
  const despues = html`${trazo('cad-linea', raya(v, y, i, fin))}${p ? abanico(p, fechas, y) : ''}`, ultimo = ultimoDia(nodo, fechas);
  const hilo = ultimo && v[fin] !== null ? trazo(`cad-linea cad-hilo${i < fin ? ' cad-luego' : ''}`, `M${enX(fin)} ${y(v[fin]).toFixed(1)}L${ultimo.map((q, j) => (j ? y(q) : q).toFixed(1)).join(' ')}`) : ''; // sin él, el cuadro de un salto se leía como lo que viene
  return {
    cuerpo: html`${trazo('cad-suelo', suelo(usual, y))}${trazo('cad-usual', raya(usual, y, 0, usual.length - 1))}${hilo}<g class="${i < fin ? 'cad-luego' : ''}">${despues}</g>${trazo('cad-linea', raya(v, y, 0, i))}`,
    marcas: [...(ultimo ? [[ultimo[0], y(ultimo[1]), `cad-cuadro${i < fin ? ' cad-luego' : ''}`]] : []), ...(v[i] === null ? [] : [[enX(i), y(v[i]), 'cad-punto']])],
  };
}

// --- La tira --------------------------------------------------------------------------------------------------------------

const marca = (ancho, alto) => ([x, y, clase]) => html`<svg class="${clase}" x="${((100 * x) / ancho).toFixed(2)}%" y="${((100 * y) / alto).toFixed(2)}%" overflow="visible">${clase === 'cad-punto' ? html`<circle r="4.5"/>` : html`<rect x="-4.5" y="-4.5" width="9" height="9"/>`}</svg>`;
const dibujo = (cuerpo, ancho, alto, dice, marcas = []) => html`<svg class="cad-tira${alto === ALTO ? '' : ' cad-alta'}" role="img" aria-label="${dice} Está en la tabla de semanas, más abajo."><svg viewBox="0 0 ${ancho} ${alto}" width="100%" height="100%" preserveAspectRatio="none">${cuerpo}</svg>${marcas.map(marca(ancho, alto))}</svg>`;
/** El mes va bajo su primera semana. Todas las columnas miden lo mismo, y así cada nombre cae en la suya. */
export const meses = (fechas) => html`<div class="cad-meses" aria-hidden="true">${fechas.map((f, k) => html`<span>${k === 0 || f.slice(5, 7) !== fechas[k - 1].slice(5, 7) ? MES[Number(f.slice(5, 7)) - 1] : ''}</span>`)}</div>`;
const conLoQueViene = (fechas) => [...fechas, ...Array.from({ length: FUTURO }, (_, k) => sumaDias(fechas.at(-1), 7 * (k + 1)))];
const suRacha = (x, i) => (racha(x, i) > 1 ? `. Van ${racha(x, i)} semanas con menos de la mitad de lo usual` : '');
/** «de 2021 a 2025». Un documento que no dice los años se queda con «de otros años». */
const losAnos = ({ normal }) => (normal?.anos ? `de ${normal.anos.join(' a ')}` : 'de otros años');
/** Qué es cada línea de la tira del precio. La de puntos va solo si hay pronóstico: sale del último precio con que se hizo, y no del punto negro, que es el promedio
 *  de su semana. */
function claveDelPrecio({ precio, pronostico: p }, ultima) {
  const r = precio.reciente;
  const puntos = p && (p.clase === 'simple' ? `los puntos siguen el precio del ${fechaCorta(p.corte)}` : 'los puntos, lo más probable');
  return [`En gris, lo usual ${losAnos(precio)}${loUsualQueViene(precio)}`, r && r.fecha > ultima && `el cuadro, el ${fechaCorta(r.fecha)}`, puntos].filter(Boolean).join('; ');
}
/** El precio de la semana y el del último día, a la vista juntos, se contradecían si entre los dos hubo un salto: primero va cuál es antes. */
const antesDelSalto = (precio, fecha) => { const v = fecha === precio.hoy.fecha ? salto(precio) : 0; return v ? `Antes ${v > 0 ? 'del alza' : 'de la baja'}, semana` : 'Semana'; };
const rotuloDelPrecio = (a, fecha, ultima) => html`<p class="cad-rotulo" data-desde="1"><b>Precio al por mayor en Lima</b><small>${antesDelSalto(a.precio, fecha)} al ${fechaCorta(fecha)}: <strong>${comparado(a.precio, fecha) || SD}</strong>, todas las variedades. <span data-desde="2">${claveDelPrecio(a, ultima)}.</span></small></p>`;
/** ``precio``: el nodo del precio, al por mayor o en el puesto. Sin pronóstico no hay renglón. */
export const viene = ({ pronostico: p, precio }) => (p ? html`<p class="cad-viene" data-desde="1"><b>Lo que viene.</b> ${loQueViene(p, precio.reciente)}</p>` : '');
/** ``x``: el lugar elegido o el total de Lima. ``a``: el alimento, con su precio y su pronóstico. ``botones``: los que mueven las semanas. */
export function tiempo(x, a, { i, n, desde, botones }) {
  const fechas = a.origen.semanas, todas = conLoQueViene(fechas), ancho = todas.length * 10, precio = linea(a.precio, fechas, i, a.pronostico);
  return html`<div class="cad-tiempo"><p class="cad-rotulo" data-desde="1"><b>${nombreDe(x)}</b><small>${t(x.serie[i])} en la semana al ${fechaCorta(fechas[i])}; suele ser ${t(x.usual[i])}${suRacha(x, i)}</small></p>${dibujo(columnas(x, fechas, i, n), ancho, ALTO, `${nombreDe(x)}, ${fechas.length} semanas: lo que mandó y lo que suele mandar.`)}
    ${rotuloDelPrecio(a, fechas[i], fechas.at(-1))}${dibujo(precio.cuerpo, ancho, ALTO_PRECIO, 'Precio al por mayor en las mismas semanas, y el usual.', precio.marcas)}
    <div class="cad-botones">${botones}</div><div class="cad-regla">${meses(todas)}<input type="range" name="semana" aria-label="Semana" min="${desde}" max="${fechas.length - 1}" value="${i}" aria-valuetext="${semanaDe(fechas, i, n)}"></div>
    ${viene(a)}${anos(x, fechas, i, n)}</div>`;
}
