// «Próximos meses», la papa: los dos años, uno al lado del otro. Ninguno viene marcado ni pesa más: con 1983 abierto, 4 de 4 lectores apostaban a ese. Cada siembra es un tubo tan grueso como
// lo que se siembra en ella; las noches van en la boca y, de ahí en adelante, lo de abajo es lo que se pierde. El tubo entero es un año normal.
import { html } from '../../lib/dom.js';
import { grados, mesDe } from './chacra-dice.js';
import { conCual, entero, juntas, losSuyos, manda, menos, queFue, siembras, todoLoSembrado } from './casos-dice.js';
import { suyo } from './casos-modelo.js';
import { banda } from './viaje-vistas.js';

const n1 = (v) => (Math.round(v * 10) / 10).toString();
/** Los dos años entre los tres calores. El usual es el tubo entero. */
const ANOS = [1, 2];

// --- Los tubos ------------------------------------------------------------------------------------------------------------------

/** En % del ancho, dónde va cada año. En una pantalla ancha, a la izquierda queda sitio para el mes; en un teléfono el mes va en el renglón de encima. */
const ANCHA = [[19, 57], [62, 100]], ANGOSTA = [[0, 47], [53, 100]];
/** Dentro de cada año: dónde están las noches y dónde terminaron de quitar. */
const NOCHE = 0.16, QUITA = 0.36;
/** ``da``: lo que quita la noche en cada siembra. ``seguro``, lo menos que dan los estudios, y ``quiza``, hasta dónde. Van derechos: al subir hacia un tronco, 3 de 4 lectores creyeron que algo subía. */
export function traza(l, da, [x0, x1], { alto, aire }) {
  const noche = x0 + NOCHE * (x1 - x0), quita = x0 + QUITA * (x1 - x0), k = (alto - l.length * aire) / l.reduce((s, x) => s + x.parte, 0);
  let y = aire;
  const salen = l.map((x, j) => { const g = x.parte * k, parte = (v) => (g * Math.min(100, Math.abs(v))) / 100, s = { y, g, seguro: parte(da[j].menos), quiza: parte(da[j].alMenos ? 100 : da[j].mas) }; y += g + aire; return s; });
  const pierde = ({ y: a, g }, v) => (v > 0 ? banda([[noche, a + g], [quita, a + g - v], [x1, a + g - v]], [[noche, a + g], [quita, a + g], [x1, a + g]]) : ''), todo = ({ y: a, g }) => banda([[x0, a], [x1, a]], [[x0, a + g], [x1, a + g]]);
  return { salen, noche, quita, trazos: salen.map((s) => ({ hay: todo(s), quiza: pierde(s, s.quiza), seguro: pierde(s, s.seguro) })) };
}
/** El anillo de la boca: más ancho mientras más pasan las noches de lo que le conviene. Aquí no hay margen: a 15,3 °C el tubo ya pierde, y un anillo gris diría que no. */
const FINO = 0.35;
function anillo({ y, g }, { sobre }, noche) {
  const w = FINO * (1 + Math.max(0, sobre));
  return html`<rect class="${sobre > 0 ? 'cha-sobre' : 'cas-fresca'}" x="${n1(noche - w / 2)}" y="${n1(y - 3)}" width="${n1(w)}" height="${n1(g + 6)}"/>`;
}
/** «16 a 52 % menos»: el «de» no cabe en un teléfono. */
const sinDe = (c) => { const t = menos(c); return t.startsWith('de ') ? html`<tspan class="via-largo">de </tspan>${t.slice(3)}` : t; };
function deUnAno(l, i, sitio, mide) {
  const da = l.map((s) => s.da[i]), t = traza(l, da, sitio, mide), sobre = (j) => n1(t.salen[j].y - mide.letra * 0.35);
  return {
    dibujo: html`${t.trazos.map((z) => html`<path class="cas-hay" d="${z.hay}"/><path class="cas-papel" d="${z.quiza}"/><path class="cha-hasta" d="${z.quiza}"/><path class="cha-menos" d="${z.seguro}"/>`)}${da.map((c, j) => anillo(t.salen[j], c, t.noche))}`,
    rotulos: da.map((c, j) => html`<text class="cas-rotulo" x="${n1(sitio[0])}%" y="${sobre(j)}"><tspan class="cas-mes">${grados(c.valor)}</tspan></text><text class="cas-rotulo" x="${n1(t.quita)}%" y="${sobre(j)}">${sinDe(c)}</text>`),
  };
}
const enVozAlta = (f, l) => l.map((s) => `${mesDe(s.siembra)}: ${ANOS.map((i) => `como en ${f.nombres[i]}, ${grados(s.da[i].valor)} y ${menos(s.da[i])}`).join('; ')}`).join('. ');
/** ``letra``: un renglón. ``aire``: lo que se deja sobre cada tubo, uno o dos renglones. */
export function maquina(f, x, { alto, aire, letra, ancha }) {
  const l = x.siembras, sitios = ancha ? ANCHA : ANGOSTA, mide = { alto, aire, letra }, dos = ANOS.map((i, j) => deUnAno(l, i, sitios[j], mide)), { salen } = traza(l, l.map((s) => s.da[1]), sitios[0], mide);
  const mes = (s, j) => html`<text class="cas-rotulo" x="0" y="${n1(salen[j].y - letra * (ancha ? 0.35 : 1.5))}"><tspan class="cas-mes">${mesDe(s.siembra)}</tspan> ${entero(s.parte)} de cada 100 ha</text>`;
  return html`<svg class="cas-maquina" height="${n1(alto)}" role="img" aria-label="${enVozAlta(f, l)}"><svg viewBox="0 0 100 ${n1(alto)}" width="100%" height="100%" preserveAspectRatio="none">${dos.map((d) => d.dibujo)}</svg>${l.map(mes)}${dos.map((d) => d.rotulos)}</svg><p class="cas-letras" data-desde="1">${enVozAlta(f, l)}</p>`;
}
/** Sobre cada año, cuánto rendiría todo lo sembrado y cuánto más calor fue. «61 de cada 100 ha»: sin eso, los lectores sumaban los tubos y preguntaban por el resto. */
export const cabezas = (f, x) => html`<div class="cas-anos"><p data-desde="1"><b>${x.nombre}</b><span>${x.juntas ? todoLoSembrado(x).join(' ') : ''}</span><small>${entero(x.parte)} de cada 100 ha de ${siembras(x).length > 1 ? 'abr a set' : 'la temporada'}</small></p>${ANOS.map((i) => html`<p data-desde="1"><span>${conCual(f, i)}</span>${x.juntas ? html`<strong>${menos(suyo(x, i))}</strong>` : ''}<small>${queFue(f, x, i)}</small></p>`)}</div>`;

// --- Las provincias -------------------------------------------------------------------------------------------------------------

/** La barra entera es la cosecha de un año normal. */
function barra({ menos: a, mas: b, alMenos }) {
  const poco = Math.min(100, Math.abs(a)), mucho = alMenos ? 100 : Math.min(100, Math.abs(b)), de = (clase, x, w) => html`<rect class="${clase}" x="${n1(x)}%" width="${n1(w)}%" height="100%"/>`;
  return html`<svg class="cas-barra" aria-hidden="true">${de('cas-hay', 0, 100)}${de('cas-papel', 100 - mucho, mucho)}${de('cha-hasta', 100 - mucho, mucho - poco)}${de('cha-menos', 100 - poco, poco)}</svg>`;
}
const oculto = (x) => html`<span class="visually-hidden">${x}</span>`;
/** «7 a 23 %», bajo el nombre de su año. Lo que no cambia va como «0 %». */
function suAno(f, x, i) {
  const c = suyo(x, i), t = menos(c);
  return html`<i>${oculto(`, como en ${f.nombres[i]}, `)}${t === 'como cada año' ? '0\u00a0%' : t.replace(/^de | menos$/g, '')}${oculto(' menos')}${barra(c)}</i>`;
}
/** Cuánto manda a Lima va en cada provincia: sin eso, la que más pierde se leía como lo que le faltará a Lima. La que mezcla valle y sierra no dice cuánto rinde: «como cada año», de Huaura, no lo
 *  creyó ninguno de 4 lectores, y tenían razón. */
const nombreDe = (x) => html`<span><b>${x.nombre}</b> <small>${[manda(x), x.valle && 'solo el valle'].filter(Boolean).join(', ')}</small></span>`;
export const filas = (f, puesto) => html`<div class="cas-provincias"><p class="cas-cabeza" data-desde="1"><span>Manda, ${losSuyos(f)}</span>${ANOS.map((i) => html`<span>Menos, como en ${f.nombres[i]}</span>`)}</p><ul class="cas-filas" aria-label="Provincias, de la que más cambiaría lo que llega a Lima a la que menos">${f.lugares.map((x) => (x.sierra
    ? html`<li class="cas-fila cas-alta">${nombreDe(x)}<i>costa y sierra</i></li>`
    : html`<li><button type="button" class="cas-fila" data-sitio-caso="${x.lugar}" aria-pressed="${String(x.lugar === puesto)}">${nombreDe(x)}${ANOS.map((i) => suAno(f, x, i))}</button></li>`))}</ul>${juntas(f) ? html`<p class="cas-todas" data-desde="1">${juntas(f)}</p>` : ''}</div>`;
