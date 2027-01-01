// «En la chacra», los próximos meses: el dibujo. De la papa, un tubo por cada mes de siembra, tan grueso como lo que se siembra en él; las noches van en la boca, y lo que
// quitan sale de cada tubo y se junta al pie del tronco, que es la cosecha. De los otros, que no tienen una pérdida que se sostenga, un calendario de grados.
import { html } from '../../lib/dom.js';
import { fmtNumber } from '../../lib/format.js';
import { fechaCorta, MES } from '../tiempo.js';
import { conMas, grados, mesDe } from './chacra-dice.js';
import { MARGEN } from './chacra-modelo.js';
import { enElBoton, entero, menos, queFue, suNombre, todoLoSembrado } from './casos-dice.js';
import { enCamino, suyo } from './casos-modelo.js';
import { banda } from './viaje-vistas.js';

const n1 = (v) => (Math.round(v * 10) / 10).toString(), oculto = (x) => html`<span class="visually-hidden">${x}</span>`;

// --- Los tres calores ---------------------------------------------------------------------------------------------------------

/** Cada botón ya dice su respuesta: los tres se comparan sin tocar nada. */
export const calores = (f, x, k) => html`<div class="cas-calores" role="group" aria-label="${f.enSiembras ? 'Cómo serían las noches' : 'Cómo sería el calor'}">${f.nombres.map((_, i) => html`<button type="button" class="cas-calor" data-caso="${i}" aria-pressed="${String(i === k)}"><b>${suNombre(f, i)}</b><small data-desde="2">${queFue(f, x, i)}</small><span>${enElBoton(f, x, i)}</span></button>`)}</div>`;

// --- Los tubos de la papa -----------------------------------------------------------------------------------------------------

/** En % del ancho: dónde están las noches, dónde terminó de quitar, hasta dónde va derecho y dónde llega al tronco. */
const ANCHA = { noche: 30, quita: 42, suelta: 52, toca: 72 }, ANGOSTA = { noche: 36, quita: 54, suelta: 84, toca: 100 };
/** Uno solo también necesita un renglón arriba del tronco y otro abajo. */
const renglones = (n) => Math.max(2, n);
/** Cada siembra, con su sitio a la entrada (``y``) y en el tronco (``fin``), y cuánto de su grueso queda. ``da``: lo que le quita la noche, como va en el dibujo. */
function sitios(l, da, { alto, aire }) {
  const tronco = alto - renglones(l.length) * aire, k = tronco / l.reduce((s, x) => s + x.parte, 0), arriba = aire + (alto - 2 * aire - tronco) / 2;
  let y = aire, fin = arriba;
  const salen = l.map((x, j) => { const g = x.parte * k, parte = (v) => (g * Math.min(100, Math.abs(v))) / 100, s = { y, fin, g, seguro: parte(da[j].menos), quiza: parte(da[j].alMenos ? 100 : da[j].mas) }; y += g + aire; fin += g; return s; });
  return { salen, arriba, tronco };
}
/** El tubo entra entero; de las noches en adelante, lo de abajo es lo que se pierde: ``seguro``, lo menos que dan los estudios, y ``quiza``, hasta dónde. Al tronco cada
 *  uno llega entero, uno bajo otro: el alto del tronco es la cosecha de un año normal. */
export function traza(l, da, { alto, aire, ancha = true }) {
  const { noche, quita, suelta, toca } = ancha ? ANCHA : ANGOSTA, { salen, arriba, tronco } = sitios(l, da, { alto, aire });
  const pierde = ({ y, fin, g }, v) => { const orilla = (r, r0 = r) => [[noche, y + r0], [quita, y + r], [suelta, y + r], [toca, fin + r], [100, fin + r]]; return v > 0 ? banda(orilla(g - v, g), orilla(g)) : ''; };
  const entero = ({ y, fin, g }) => banda([[0, y], [suelta, y], [toca, fin], [100, fin]], [[0, y + g], [suelta, y + g], [toca, fin + g], [100, fin + g]]);
  return { arriba, tronco, salen, noche, trazos: salen.map((s) => ({ hay: entero(s), quiza: pierde(s, s.quiza), seguro: pierde(s, s.seguro) })) };
}
/** El anillo de la boca: más ancho mientras más pasan las noches de lo que le conviene. */
const FINO = 0.35;
function anillo({ y, g }, { sobre }, noche) {
  const w = FINO * (1 + Math.max(0, sobre));
  return html`<rect class="${sobre >= MARGEN ? 'cha-sobre' : 'cas-fresca'}" x="${n1(noche - w / 2)}" y="${n1(y - 3)}" width="${n1(w)}" height="${n1(g + 6)}"/>`;
}
/** ``camino``: de qué caso a cuál va el dibujo. Las cifras son las del que se escogió. */
export function maquina(x, camino, { alto, aire, ancha }) {
  const { k } = camino, l = x.siembras, da = l.map((s) => enCamino(s.da, camino)), t = traza(l, da, { alto, aire, ancha });
  const rotulo = (s, j) => { const y = n1(t.salen[j].y - aire * 0.3), c = s.da[k]; return html`<text class="cas-rotulo" x="0" y="${y}"><tspan class="cas-mes">${mesDe(s.siembra)}</tspan> ${entero(s.parte)}<tspan class="via-largo"> de cada 100 ha</tspan></text><text class="cas-rotulo" x="${t.noche}%" y="${y}" text-anchor="middle"><tspan class="cas-mes">${grados(c.valor)}</tspan></text><text class="cas-rotulo" x="${ancha ? ANCHA.quita : ANGOSTA.quita}%" y="${y}">${menos(c)}</text>`; };
  return html`<svg class="cas-maquina" height="${n1(alto)}" role="img" aria-label="${l.map((s) => `${mesDe(s.siembra)}, ${grados(s.da[k].valor)}: ${menos(s.da[k])}`).join('; ')}"><svg viewBox="0 0 100 ${n1(alto)}" width="100%" height="100%" preserveAspectRatio="none">${t.trazos.map((z) => html`<path class="cas-hay" d="${z.hay}"/><path class="cas-papel" d="${z.quiza}"/><path class="cha-hasta" d="${z.quiza}"/><path class="cha-menos" d="${z.seguro}"/>`)}${da.map((c, j) => anillo(t.salen[j], c, t.noche))}</svg>
    ${l.map(rotulo)}<text class="cas-rotulo cas-fin via-largo" x="100%" y="${n1(t.arriba - aire * 0.3)}"><tspan class="cas-mes">${todoLoSembrado(x)}</tspan></text>${x.juntas ? html`<text class="cas-rotulo cas-fin cas-suma via-largo" x="100%" y="${n1(t.arriba + t.tronco + aire * 0.78)}">${menos(suyo(x, k))}</text>` : ''}</svg>`;
}
export const cabezas = (x) => html`<div class="cas-cabezas" aria-hidden="true"><span><b>Siembra</b><span class="via-largo">${x.zona ? ` de ${x.zona === 'Lima' ? 'la región Lima' : x.zona}` : ''}</span><span class="cha-corto"> de cada 100 ha</span></span><span><b>Noches</b><span class="via-largo"> en que forma los tubérculos</span></span><span><b>Rinde</b></span></div>`;
const suRegion = (x) => (x.zona === 'Lima' ? 'región Lima' : x.zona === x.nombre ? 'provincia' : x.zona);
const barra = ({ menos: a, mas: b, alMenos }) => { const poco = Math.min(100, Math.abs(a)), mucho = alMenos ? 100 : Math.min(100, Math.abs(b)); return html`<svg class="cas-barra" aria-hidden="true"><rect class="cas-hay" width="100%" height="100%"/><rect class="cas-papel" x="${n1(100 - mucho)}%" width="${n1(mucho)}%" height="100%"/><rect class="cha-hasta" x="${n1(100 - mucho)}%" width="${n1(mucho - poco)}%" height="100%"/><rect class="cha-menos" x="${n1(100 - poco)}%" width="${n1(poco)}%" height="100%"/></svg>`; };
/** Las provincias, de la que más pierde a la que menos. La barra entera es la cosecha de un año normal. */
export const filas = (f, puesto, camino) => html`<div class="cas-provincias"><p class="cas-cabeza" data-desde="1">${todoLoSembrado(f.lugares[0])}</p><ul class="cas-filas" aria-label="Provincias, de la que más perdería a la que menos">${f.lugares.map((x) => html`<li><button type="button" class="cas-fila" data-sitio-caso="${x.lugar}" aria-pressed="${String(x.lugar === puesto)}"><span><b>${x.nombre}</b> <small>${suRegion(x)}</small></span><i>${menos(suyo(x, camino.k))}</i>${barra(enCamino([0, 1, 2].map((i) => suyo(x, i)), camino))}</button></li>`)}</ul></div>`;

// --- El calendario de los otros --------------------------------------------------------------------------------------------------

/** Lo más alto que se pasa del límite, en cualquier lugar, mes y caso: la escala no cambia al pasar de uno a otro. */
const tope = (f) => Math.max(1, ...f.lugares.flatMap((x) => [...x.valores.values()].flat()).map((v) => v - f.regla.limite));
/** En un teléfono la decimal no cabe: «27,1» junto a «26,9» se leían como un solo número. Cuál se ve lo decide la hoja de estilo. */
const cifra = (v) => html`<span class="via-largo">${fmtNumber(v, 1)}</span><span class="cas-entero">${Math.round(v)}</span>`;
function celda(x, mes, f, camino, { hasta, alto: todo }) {
  const da = x.valores.get(mes);
  if (!da) return html`<td class="cas-sin">${oculto('casi no hay cultivo en esa etapa')}</td>`;
  const pasa = x.pasa[camino.k].includes(mes), alto = (v) => (todo * Math.max(0, v - f.regla.limite)) / hasta, h = alto(enCamino(da, camino)), cada = Math.min(h, alto(da[0])), de = pasa ? 'cha-sobre' : 'cha-hay';
  return html`<td class="${pasa ? 'cas-pasa' : ''}"><svg height="${n1(todo)}" aria-hidden="true"><rect class="${de} cha-cada" x="0" y="${n1(todo - cada)}" width="100%" height="${n1(cada)}"/><rect class="${de}" x="0" y="${n1(todo - h)}" width="100%" height="${n1(h - cada)}"/></svg>${cifra(da[camino.k])}${pasa ? oculto(', más de lo que le conviene') : ''}</td>`;
}
const DE = { minima: 'de noche', media: 'del mes', maxima: 'de día' };
/** ``alto``: los píxeles de las barras de una fila. */
export function calendario(f, puesto, camino, alto) {
  const mide = { hasta: tope(f), alto };
  return html`<table class="cas-calendario"><caption>Promedio ${DE[f.regla.variable]}, en °C. La barra es lo que pasa de ${grados(f.regla.limite)}.</caption><thead><tr><th scope="col">Provincia</th>${f.meses.map((m) => { const mes = MES[Number(m.slice(5)) - 1]; return html`<th scope="col" aria-label="${mesDe(m)}">${mes[0]}<i class="via-largo">${mes.slice(1)}</i></th>`; })}</tr></thead><tbody>${f.lugares.map((x) => html`<tr class="${x.lugar === puesto ? 'cas-puesta' : ''}"><th scope="row"><button type="button" class="cas-fila" data-sitio-caso="${x.lugar}" aria-pressed="${String(x.lugar === puesto)}"><span><b>${x.nombre}</b> <small>${suRegion(x)}</small></span></button></th>${f.meses.map((m) => celda(x, m, f, camino, mide))}</tr>`)}</tbody></table>`;
}

// --- La clave y la tabla -----------------------------------------------------------------------------------------------------------

export const clave = (f) => html`<p class="cad-clave" data-desde="1">${f.enSiembras ? html`<span><i class="cas-c-hay"></i>lo que rinde</span><span><i class="cha-c-menos"></i>lo que rinde de menos</span><span data-desde="2"><i class="cha-c-hasta"></i>puede llegar hasta aquí</span><span><i class="cha-c-sobre"></i>noches de más de ${grados(f.regla.limite)}</span>` : claveDelCalendario(f)}</p>`;
const claveDelCalendario = (f) => html`<span><i class="cha-c-sobre"></i>más de lo que le conviene</span><span data-desde="2"><i class="cha-c-cada"></i>lo pasa también en un año normal</span><span data-desde="2"><i class="cas-c-borde"></i>al borde</span>${f.lugares.some((x) => x.valores.size < f.meses.length) ? html`<span data-desde="2">Un espacio vacío es un mes en que casi no hay cultivo en esa etapa.</span>` : ''}`;
/** La papa, siembra por siembra y caso por caso. El calendario ya es una tabla. */
export function tabla(f) {
  if (!f.enSiembras) return '';
  const fila = (x, s) => html`<tr><th scope="row">${x.nombre}</th><td>${mesDe(s.siembra)}</td><td>${mesDe(s.cosecha)}</td><td>${fechaCorta(s.desde)} a ${fechaCorta(s.hasta)}</td>${s.da.map((c) => html`<td>${grados(c.valor)} (${conMas(c.sobre)}), ${menos(c)}</td>`)}</tr>`;
  return html`<div class="tb-tabla-marco"><table class="tb-tabla"><caption>${f.nombre}: cada siembra, con los tres calores</caption><thead><tr><th scope="col">Provincia</th><th scope="col">Se siembra en</th><th scope="col">Se cosecha en</th><th scope="col">Noches que cuentan</th>${f.nombres.map((_, i) => html`<th scope="col">${suNombre(f, i)}</th>`)}</tr></thead><tbody>${f.lugares.flatMap((x) => x.siembras.map((s) => fila(x, s)))}</tbody></table></div>`;
}
