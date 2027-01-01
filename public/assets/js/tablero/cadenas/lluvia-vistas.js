// «En la chacra», la lluvia: el dibujo. Cada año es una fila con los mismos catorce meses: arriba la lluvia, en barras, y abajo un tubo lleno hasta lo que se cosechó, cuyo
// vidrio es lo usual de ese mes. Entre los dos hay aire: nada entra de la lluvia al tubo, porque no se sabe si uno trae al otro.
import { html } from '../../lib/dom.js';
import { MES } from '../tiempo.js';
import { BAJO, corta, deMenos, enVoz, milimetros, redondo, ventana } from './lluvia-dice.js';
import { ENERO, MENOS, MESES, veniaBajo } from './lluvia-modelo.js';

/** Lo que mide un mes en el dibujo, que después se estira a lo ancho. A lo alto, un píxel es un píxel. */
const M = 100, TODO = MESES * M, MEDIO = M / 2, BARRA = 64;
/** De la fila, lo que va para la lluvia, con un renglón arriba para la cifra de su mes más lluvioso. Lo demás es del tubo. */
const LLUVIA = 0.46, AIRE = 4;
const n = (v) => Math.round(v * 10) / 10;
const centro = (m) => (ENERO + m) * M + MEDIO;
const num = Number.isFinite;

/** Los tramos sin huecos: un mes sin cosecha publicada corta el tubo lleno, y no lo lleva a cero. */
function tramos(l) {
  const salen = [];
  l.forEach((v, m) => { if (!num(v)) return; if (m > 0 && num(l[m - 1])) salen.at(-1).push([m, v]); else salen.push([[m, v]]); });
  return salen;
}
const curva = (l) => l.slice(1).map(([x, y], k) => { const [x0, y0] = l[k], mitad = (x0 + x) / 2; return `C${mitad} ${n(y0)} ${mitad} ${n(y)} ${x} ${n(y)}`; }).join('');
/** Lo lleno de un tramo, centrado en el tubo. ``alto``: lo que mide el vidrio, que es lo usual. */
function cinta(tramo, medio, alto) {
  const borde = (signo) => { const l = tramo.map(([m, v]) => [centro(m), medio + (signo * v * alto) / 2]); return [[l[0][0] - MEDIO, l[0][1]], ...l, [l.at(-1)[0] + MEDIO, l.at(-1)[1]]]; };
  const arriba = borde(-1), abajo = borde(1).reverse();
  return `M${arriba[0][0]} ${n(arriba[0][1])}${curva(arriba)}L${abajo[0][0]} ${n(abajo[0][1])}${curva(abajo)}Z`;
}
/** El mes que más llovió de ese año lleva su cifra; los demás están en la tabla. */
const masLluvioso = ({ lluvia }) => lluvia.reduce((j, x, i) => ((x.mm ?? 0) > (lluvia[j].mm ?? 0) ? i : j), 0);

/** ``k``: hasta qué mes va el dibujo, de 0 a 14. ``alto`` y ``letra``, en píxeles. */
function dibujo(x, f, { alto, letra, k }) {
  const piso = alto * LLUVIA, techo = piso - letra, cabe = alto - piso - AIRE, vidrio = cabe / f.lleno, medio = piso + AIRE + cabe / 2;
  const alta = (mm) => n((mm / f.mm) * techo), j = masLluvioso(x), id = `llu-${f.id}-${x.ano}`, hasta = Math.min(MESES, k);
  return html`<svg class="llu-dibujo" width="100%" height="${Math.round(alto)}" role="img" aria-label="${enVoz(x, f)}"><svg viewBox="0 0 ${TODO} ${Math.round(alto)}" width="100%" height="100%" preserveAspectRatio="none">
    <defs><clipPath id="${id}"><rect x="0" y="0" width="${n(hasta * M)}" height="${Math.round(alto)}"></rect></clipPath></defs>
    <rect class="llu-banda" x="${ENERO * M + (f.r.mesesDeLluvia[0] - 1) * M}" y="0" width="${(f.r.mesesDeLluvia[1] - f.r.mesesDeLluvia[0] + 1) * M}" height="${n(piso)}"></rect><rect class="llu-banda" x="${centro(MENOS[0]) - MEDIO}" y="0" width="${MENOS.length * M}" height="${Math.round(alto)}"></rect>
    <rect class="llu-vidrio" x="${ENERO * M}" y="${n(medio - vidrio / 2)}" width="${12 * M}" height="${n(vidrio)}"></rect>
    <path class="llu-suelo" d="M0 ${n(piso)}H${TODO}"></path><g clip-path="url(#${id})">${x.cosecha ? html`<rect class="llu-falta" x="${centro(MENOS[0]) - MEDIO}" y="${n(medio - vidrio / 2)}" width="${MENOS.length * M}" height="${n(vidrio)}"></rect>` : ''}${x.lluvia.map((g, i) => (g.mm > 0 ? html`<rect class="${g.cuenta ? 'llu-gota' : 'llu-gota llu-fuera'}" x="${i * M + (M - BARRA) / 2}" y="${n(piso - alta(g.mm))}" width="${BARRA}" height="${alta(g.mm)}"></rect>` : ''))}${tramos(x.llena).map((t) => html`<path class="llu-hay" d="${cinta(t, medio, vidrio)}"></path>`)}</g>
    <path class="llu-borde" d="M${ENERO * M} ${n(medio - vidrio / 2)}H${TODO}M${ENERO * M} ${n(medio + vidrio / 2)}H${TODO}"></path></svg>${x.lluvia[j].mm > 0 && k > j ? html`<text class="llu-cifra" x="${n(((j + 0.5) * 100) / MESES)}%" y="${n(piso - alta(x.lluvia[j].mm) - 3)}">${redondo(x.lluvia[j].mm)}</text>` : ''}<text class="llu-antes" x="${n(100 / MESES)}%" y="${n(piso + letra * 1.1)}">${x.ano - 1}</text></svg>`;
}

/** Los meses, con las dos ventanas que hay que mirar encima. ``k``: por cuál va, si se está contando. */
function meses({ r }, { k, corre }) {
  const nombres = Array.from({ length: MESES }, (_, i) => MES[(i + 10) % 12]), va = Math.min(MESES - 1, Math.floor(k));
  return html`<div class="llu-meses" aria-hidden="true"><b class="llu-v-lluvia">la lluvia que se cuenta</b><b class="llu-v-menos">menos cosecha</b>${nombres.map((m, i) => html`<span${corre && i === va ? html` class="llu-va"` : ''}>${m[0]}<i>${m.slice(1)}</i></span>`)}</div>`;
}
const cuando = (hay, x) => (hay ? x : html`<span class="llu-espera">${x}</span>`);
/** La suma de la lluvia sale al pasar su ventana, y la cosecha, al pasar la suya: antes del dibujo serían el final contado al comienzo. */
function suma(x, { r }, k) {
  if (x.suma === null) return html`<small>se cuenta desde enero</small>`;
  return cuando(k >= ENERO + r.mesesDeLluvia[1], html`<b>${milimetros(x.suma)}</b>`);
}
function cosecha(x, k) {
  const c = x.cosecha;
  return c ? cuando(k >= ENERO + MENOS.at(-1) + 1, html`<b>${deMenos(c)}</b> <small>${redondo(c.hay)} mil t; lo usual, ${redondo(c.usual)}</small>${veniaBajo(x) ? html` <small data-desde="2">${BAJO}</small>` : ''}`) : '';
}
/** ``k``: hasta qué mes va el dibujo; quieto, hasta el último. */
export function filas(f, { k, corre }, { alto, letra }) {
  return html`<div class="llu-maquina"><div class="llu-cabeza" aria-hidden="true"><span></span><b>Lluvia, ${corta(f.r)}</b>${meses(f, { k, corre })}<b>${f.nombre} del Perú, ago–set</b></div>
    ${f.filas.map((x) => html`<div class="llu-fila${x.corre ? ' llu-ahora' : ''}"><b class="llu-ano">${x.ano}</b><span class="llu-suma">${suma(x, f, k)}${x.suma === null ? '' : html`<span class="llu-corto"> de ${ventana(f.r)}</span>`}</span>${dibujo(x, f, { alto, letra, k })}<span class="llu-cosecha">${x.cosecha ? html`<span class="llu-corto">Ago–set: </span>` : ''}${cosecha(x, k)}</span></div>`)}</div>`;
}
export const clave = ({ r }) => html`<p class="cad-clave" data-desde="1"><span><i class="llu-c-gota"></i>lluvia del mes en ${r.nombre}</span><span><i class="llu-c-hay"></i>lo que se cosechó en el Perú</span><span data-desde="2"><i class="llu-c-vidrio"></i>lo usual de ese mes</span><span><i class="llu-c-falta"></i>lo que hubo de menos en agosto y setiembre</span></p>`;

// --- La tabla -------------------------------------------------------------------------------------------------------------

const mil = (v) => (v === null || v === undefined ? 's/d' : redondo(v));
const SIN = 'se cuenta desde enero';
export function tabla(f) {
  const { r } = f, fila = (x) => html`<tr><th scope="row">${x.ano}</th><td>${mil(x.antes)}</td><td>${x.suma === null ? SIN : redondo(x.suma)}</td><td>${x.cosecha ? redondo(x.cosecha.hay) : ''}</td><td>${x.cosecha ? redondo(x.cosecha.usual) : ''}</td></tr>`;
  return html`<div class="tb-tabla-marco"><table class="tb-tabla"><caption>${f.nombre}: la lluvia en ${r.nombre} y la cosecha del Perú, año por año</caption><thead><tr><th scope="col">Año</th><th scope="col">Lluvia de noviembre y diciembre, mm</th><th scope="col">Lluvia de ${ventana(r)}, mm</th><th scope="col">Cosecha de agosto y setiembre, miles de t</th><th scope="col">Lo usual, miles de t</th></tr></thead><tbody>${f.filas.map(fila)}</tbody></table></div>`;
}
