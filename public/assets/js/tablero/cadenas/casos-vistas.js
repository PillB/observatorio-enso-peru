// «En la chacra», los próximos meses: los botones, la clave, la tabla y el calendario de los alimentos que no tienen una pérdida que se sostenga. Los tubos de la papa van en casos-siembras.js.
import { html } from '../../lib/dom.js';
import { fmtNumber } from '../../lib/format.js';
import { fechaCorta, MES } from '../tiempo.js';
import { conMas, grados, mesDe } from './chacra-dice.js';
import { conCual, enElBoton, losSuyos, manda, menos, queFue, suNombre } from './casos-dice.js';
import { enCamino } from './casos-modelo.js';

const n1 = (v) => (Math.round(v * 10) / 10).toString(), oculto = (x) => html`<span class="visually-hidden">${x}</span>`;

// --- Los tres calores, para los que van por mes ---------------------------------------------------------------------------------------------------------

/** Cada botón ya dice su respuesta: los tres se comparan sin tocar nada. */
export const calores = (f, x, k) => html`<div class="cas-calores" role="group" aria-label="Cómo sería el calor">${f.nombres.map((_, i) => html`<button type="button" class="cas-calor" data-caso="${i}" aria-pressed="${String(i === k)}"><b>${suNombre(f, i)}</b><small data-desde="2">${queFue(f, x, i)}</small><span>${enElBoton(f, x, i)}</span></button>`)}</div>`;

// --- El calendario de los otros --------------------------------------------------------------------------------------------------

/** Lo más alto que se pasa del límite, en cualquier lugar, mes y caso: la escala no cambia al pasar de uno a otro. */
const tope = (f) => Math.max(1, ...f.lugares.flatMap((x) => [...x.valores.values()].flat()).map((v) => v - f.regla.limite));
/** En un teléfono la decimal no cabe: «27,1» junto a «26,9» se leían como un solo número. Cuál se ve lo decide la hoja de estilo. */
const cifra = (v) => html`<span class="via-largo">${fmtNumber(v, 1)}</span><span class="cas-entero">${Math.round(v)}</span>`;
function celda(x, mes, f, camino, { hasta, alto: todo }) {
  const da = x.valores.get(mes);
  if (!da) return html`<td class="cas-sin">${oculto('casi no hay cultivo en esa etapa')}</td>`;
  const pasa = x.pasa[camino.k].includes(mes), alto = (v) => (todo * Math.max(0, v - f.regla.limite)) / hasta, h = alto(enCamino(da, camino)), cada = x.pasa[0].includes(mes) ? Math.min(h, alto(da[0])) : 0, de = pasa ? 'cha-sobre' : 'cha-hay';
  if (x.sierra) return html`<td class="cas-sin"></td>`; // 15,6 a 18,6 °C sin barras: 4 de 4 lectores entendieron que la cebolla de Arequipa no tiene problema de calor
  return html`<td class="${pasa ? 'cas-pasa' : ''}" data-mes="${mesDe(mes)}"><svg height="${n1(todo)}" aria-hidden="true"><rect class="${de} cha-cada" x="0" y="${n1(todo - cada)}" width="100%" height="${n1(cada)}"/><rect class="${de}" x="0" y="${n1(todo - h)}" width="100%" height="${n1(h - cada)}"/></svg>${cifra(da[camino.k])}${pasa ? oculto(', más de lo que le conviene') : ''}</td>`;
}
const DE = { minima: 'de noche', media: 'del mes', maxima: 'de día' };
const deFila = (x, puesto) => { const dice = html`<span><b>${x.nombre}</b> <small>${manda(x)}${x.sierra ? '; costa y sierra' : x.valle ? '; solo el valle' : ''}</small></span>`; return x.sierra ? html`<span class="cas-fila">${dice}</span>` : html`<button type="button" class="cas-fila" data-sitio-caso="${x.lugar}" aria-pressed="${String(x.lugar === puesto)}">${dice}</button>`; };
/** ``alto``: los píxeles de las barras de una fila. */
export function calendario(f, puesto, camino, alto) {
  const mide = { hasta: tope(f), alto };
  return html`<table class="cas-calendario"><caption><b>${conCual(f, camino.k)}.</b> Promedio ${DE[f.regla.variable]}, en °C. La barra es lo que pasa de ${grados(f.regla.limite)}. Con cada provincia va cuánto manda, ${losSuyos(f)}.</caption><thead><tr><th scope="col">Provincia</th>${f.meses.map((m) => { const mes = MES[Number(m.slice(5)) - 1]; return html`<th scope="col" aria-label="${mesDe(m)}">${mes[0]}<i class="via-largo">${mes.slice(1)}</i></th>`; })}</tr></thead><tbody>${f.lugares.map((x) => html`<tr class="${x.lugar === puesto ? 'cas-puesta' : ''}${x.sierra ? 'cas-alta' : ''}"><th scope="row">${deFila(x, puesto)}</th>${f.meses.map((m) => celda(x, m, f, camino, mide))}${!x.sierra && x.pasa[camino.k].length ? '' : html`<td class="cas-nada">${x.sierra ? 'costa y sierra' : 'ningún mes'}</td>`}</tr>`)}</tbody></table>`;
}

// --- La clave y la tabla -----------------------------------------------------------------------------------------------------------

export const clave = (f) => html`<p class="cad-clave" data-desde="1">${f.enSiembras ? html`<span><i class="cas-c-hay"></i>lo que rinde; el tubo entero es un año normal</span><span><i class="cha-c-menos"></i>lo que rinde de menos</span><span data-desde="2"><i class="cha-c-hasta"></i>puede llegar hasta aquí</span><span><i class="cha-c-sobre"></i>noches de más de ${grados(f.regla.limite)}: más ancho, más calor</span>` : claveDelCalendario(f)}</p>`;
const claveDelCalendario = (f) => html`<span><i class="cha-c-sobre"></i>demasiado calor, más que cada año</span><span data-desde="2"><i class="cha-c-cada"></i>demasiado calor, como cada año</span><span data-desde="2"><i class="cas-c-borde"></i>lo pasa por menos de un grado</span>${f.lugares.some((x) => x.valores.size < f.meses.length) ? html`<span data-desde="2">Un espacio vacío es un mes en que casi no hay cultivo en esa etapa.</span>` : ''}`;
/** La papa, siembra por siembra y caso por caso. El calendario ya es una tabla. */
export function tabla(f) {
  if (!f.enSiembras) return '';
  const fila = (x, s) => html`<tr><th scope="row">${x.nombre}</th><td>${mesDe(s.siembra)}</td><td>${mesDe(s.cosecha)}</td><td>${fechaCorta(s.desde)} a ${fechaCorta(s.hasta)}</td>${s.da.map((c) => html`<td>${grados(c.valor)} (${conMas(c.sobre)}), ${menos(c)}</td>`)}</tr>`;
  return html`<div class="tb-tabla-marco"><table class="tb-tabla"><caption>${f.nombre}: cada siembra, con los tres calores</caption><thead><tr><th scope="col">Provincia</th><th scope="col">Se siembra en</th><th scope="col">Se cosecha en</th><th scope="col">Noches que cuentan</th>${f.nombres.map((_, i) => html`<th scope="col">${suNombre(f, i)}</th>`)}</tr></thead><tbody>${f.lugares.flatMap((x) => x.siembras.map((s) => fila(x, s)))}</tbody></table></div>`;
}
