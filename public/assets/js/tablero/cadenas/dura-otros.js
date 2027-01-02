// «El Niño en 2027», lo de otros años: cuánto costó la comida en 1998 y qué se sembró después de un año seco, caluroso o caro. Va aparte del calendario de este año: debajo de sus meses se leía como un pronóstico.
import { html } from '../../lib/dom.js';
import { fmtNumber } from '../../lib/format.js';
import { lista } from '../publico/alimentos-modelo.js';
import { enlace } from '../piezas.js';
import { entera } from './arrastre-dice.js';
import { deMesAMes } from './casos-dice.js';
import { entonces } from './dura-dice.js';
import { loQueCosto, seguidos, suCosecha } from './dura-modelo.js';
import { loCaro, mesesDeAntes } from './dura-vistas.js';
import { conArticulo } from './origen-nombres.js';

const mayuscula = (t) => t[0].toUpperCase() + t.slice(1);
/** Desde cuánto se dice «el doble». */
const DOBLE = 100;
/** Lo que se ve en la fila, dicho del mismo alimento: la frase del documento habla de doce a la vez, y sus meses son otros. */
export function loMasCaro(f, meses, ano) {
  const ym = (i) => `${ano}-${String(i + 1).padStart(2, '0')}`, l = seguidos(meses, (v) => v >= DOBLE), quien = mayuscula(conArticulo(f.nombre));
  if (l.length) return `${quien} costó el doble o más ${lista(l.map(({ desde, hasta }) => deMesAMes([ym(desde), ym(hasta - 1)])))}.`;
  const i = meses.indexOf(Math.max(...meses)); return `${quien} llegó a costar ${Math.round(meses[i] / 5) * 5}\u00a0% más que lo usual, ${deMesAMes([ym(i)])}.`;
}
/** Un año que ya pasó: lo dicen su título y, desde «Breve», sus frases. Con lo esencial queda la del alimento que se mira. */
function losPrecios(m, f, mide) {
  const { suyo, meses: l } = loQueCosto(m, f);
  return html`<div class="dur-lo-caro"><h3>En ${m.caro.ano}, ${suyo ? `${conArticulo(f.nombre)} costó` : 'los precios'} <small>${suyo ? 'al por mayor en Lima' : m.caro.que}, % más que lo usual</small></h3><div>${mesesDeAntes(mide)}${loCaro(m, l, mide)}</div>
    ${suyo ? html`<p class="dur-frase" data-desde="1">${loMasCaro(f, l, m.caro.ano)}</p>` : ''}${suCosecha(m, f) ? html`<p class="dur-frase" data-desde="2">${suCosecha(m, f).dice}</p>` : ''}<p class="dur-frase" data-desde="2">${m.caro.frases.join(' ')}</p></div>`;
}

// --- Qué se sembró ------------------------------------------------------------------------------------------------------------------

const num = (v) => fmtNumber(v, 1).replace(/,0$/, ''), conSigno = (v) => { const n = Math.round(v); return n === 0 ? '0' : `${n < 0 ? '−' : '+'}${Math.abs(n)}`; };
/** Cada renglón con lo que cambió ese año: no son la misma cantidad, y sin decirla se compararían los largos. */
const renglones = ({ lluvia: l, calor: k, precio: p }) => [
  [`${Math.abs(l.porcentajeDeLluvia)}\u00a0% menos de lluvia`, 'papa', l], [`${num(k.grados)}\u00a0°C más de calor`, 'papa', k.papa],
  [`${num(k.grados)}\u00a0°C más de calor`, 'cebolla, tomate y zanahoria', k.verduras], [`Papa ${p.porcentajeDePrecio}\u00a0% más cara`, 'papa', p],
];
/** Del borde de la vara a la raya del cero hay media vara. */
const MEDIA = 50;
/** La que no toca el cero va llena; la que lo cruza, hueca: pudo ser más o menos, o nada. */
function suVara([cuando, que, { valor, rango: [de, a] }], tope) {
  const x = (v) => MEDIA + (v / tope) * MEDIA, n = (v) => `${Math.round(x(v) * 10) / 10}%`, ancho = `${Math.round((x(a) - x(de)) * 10) / 10}%`, toca = de <= 0 && a >= 0;
  return html`<li><span class="dur-cuando"><b>${cuando}</b> <small>${que}</small></span><svg class="dur-vara" aria-hidden="true"><rect class="${toca ? 'dur-pudo' : 'dur-fue'}" x="${n(de)}" y="25%" width="${ancho}" height="50%"/><line class="dur-cero" x1="50%" x2="50%" y1="0" y2="100%"/><circle class="${toca ? 'dur-pudo' : 'dur-fue'}" cx="${n(valor)}" cy="50%" r="5"/></svg><span class="dur-de-a">de ${conSigno(de)} a ${conSigno(a)}\u00a0%</span></li>`;
}
/** La campaña más seca: lo que suele ser con esa lluvia y lo que fue. Lo que va de una a otra va punteado, sin nombre: la lluvia sola no lo explica, y qué fue no se sabe. */
function laMasSeca({ campana, porcentajeDeLluvia, esperado, valor }, tope) {
  const x = (v) => `${Math.round((MEDIA + (v / tope) * MEDIA) * 10) / 10}%`;
  return html`<li><span class="dur-cuando"><b>${Math.abs(porcentajeDeLluvia)}\u00a0% menos de lluvia</b> <small data-desde="1">papa, al sembrar, en ${campana}</small></span><svg class="dur-vara" aria-hidden="true"><line class="dur-hueco" x1="${x(valor)}" x2="${x(esperado)}" y1="50%" y2="50%"/><line class="dur-cero" x1="50%" x2="50%" y1="0" y2="100%"/><line class="dur-suele" x1="${x(esperado)}" x2="${x(esperado)}" y1="22%" y2="78%"/><circle class="dur-fue" cx="${x(valor)}" cy="50%" r="5"/></svg><span class="dur-de-a">${conSigno(valor)}\u00a0% <small>suele ser ${conSigno(esperado)}</small></span></li>`;
}
/** Las varas van con la tabla: al lado de las frases nadie sabía por qué una iba llena y tres huecas, y «papa más cara» se leía como un pronóstico. */
export function lasVaras(x) {
  const [lluvia, ...l] = renglones(x), tope = Math.ceil(Math.max(Math.abs(x.seca.valor), ...[lluvia, ...l].flatMap(([, , c]) => c.rango.map(Math.abs))));
  return html`<div class="dur-sembrado"><h3>${x.titulo} <small>cifra oficial de lo sembrado, % de menos o de más</small></h3><ul class="dur-varas"><li class="dur-lados" aria-hidden="true"><span></span><span><i>menos</i><i>igual</i><i>más</i></span><span></span></li>${suVara(lluvia, tope)}${laMasSeca(x.seca, tope)}${l.map((r) => suVara(r, tope))}</ul></div>`;
}
/** La campaña más seca va pegada a la lluvia: sin ella, lo que «suele» pasar se lee como lo que cae en una sequía. */
const lasTres = ({ lluvia: l, seca: s, calor: k, precio: p }) => [['Lluvia', l, s], ['Calor', k], ['Precio', p]];
/** Las tres van juntas siempre, cada una con lo que cambió: seguidas en un solo párrafo, dos de cuatro lectores lo dejaban a la mitad. */
function loSembrado(x) {
  return html`<div data-desde="2"><h3>${x.titulo}</h3>
    <dl class="dur-tres">${lasTres(x).map(([de, ...dicen]) => html`<div><dt>${de}</dt>${dicen.map(({ frase }) => html`<dd>${entera(frase)}</dd>`)}</div>`)}</dl>
    <p class="tb-nota" data-desde="1">Campañas ${x.campanas}. ${x.fuentes.map((q, i) => html`${i ? '; ' : ''}${enlace(q.url, q.institucion)}`)}.</p></div>`;
}

// --- La aceituna --------------------------------------------------------------------------------------------------------------------

/** Cada cosecha con el mar del invierno de antes, con su año: al lado de «1984» solo, el calor se leería como el de 1984. El marco entero es lo usual. Este invierno no lleva renglón, lo dice la frase: uno vacío al lado de los otros se leería como un pronóstico. */
const suCosechaDe = ({ cuando, valor, mar }) => html`<tr><th scope="row">${cuando}</th><td>+${num(mar)} <small>en ${cuando - 1}</small></td><td><span class="ace-celda"><svg class="ace-vara" aria-hidden="true"><rect class="ace-usual" width="100%" height="100%"/><rect class="ace-fue" width="${valor}%" height="100%"/></svg><b>${valor}</b></span></td></tr>`;
export const laAceituna = ({ frase, fuentes, casos }) => html`<div class="dur-dos dur-aceituna"><div><h3 tabindex="-1">La aceituna, después de un invierno con el mar muy cálido</h3><p class="dur-frase" data-desde="2">${entera(frase)}</p>
    <p class="tb-nota" data-desde="1">${fuentes.map((q, i) => html`${i ? '; ' : ''}${enlace(q.url, q.quien)}`)}.</p></div>
    <table class="ace-tabla"><thead><tr><th scope="col">Cosecha de</th><th scope="col">Mar en invierno, grados más que lo usual</th><th scope="col">De cada 100 toneladas usuales</th></tr></thead><tbody>${casos.map(suCosechaDe)}</tbody></table></div>`;
/** El que no tiene siembras en la cuenta dice solo cuánto se cosechó otros años: sin él, quien lo cultiva creería que la lista no es para él. */
export const sinSusMeses = (f) => html`<li class="dur-alimento dur-sin-meses"><span class="dur-quien">${f.nombre}</span><p class="dur-entonces" data-desde="1">${entonces(f)}</p></li>`;
/** Su renglón en la lista de las cosechas, sin meses y sin casillas: una vacía se leería como un pronóstico. Lleva su razón: sola, se juntaba con «el calor de 1998» del dibujo; y dice cómo fue el último invierno, que si no cada uno lo ponía de su cuenta. Quien compra aceitunas cerraba la página ahí: «una lista que termina sin lo mío me dice que no es para mí». */
export const suRenglon = ({ aceituna: x }) => (x ? html`<li class="dur-alimento dur-sin-meses dur-olivo"><span class="dur-quien">Aceituna</span><div class="dur-entonces"><span data-desde="2">Al año siguiente de un invierno con el mar muy cálido, el país cosechó menos de la mitad de lo usual: ${lista(x.casos.map((c) => `${c.cuando}`))}. El invierno de ${x.ahora.invierno} fue tan cálido como el mayor de esos.</span> <button type="button" class="cad-ver" data-baja="aceituna">Ver esas cosechas</button></div></li>` : '');
/** En un teléfono el cuadro de la aceituna sale debajo de su botón (dura.js), y aquí no se repite. */
const aqui = ({ aceituna }, { ancha }) => (ancha ? aceituna : null), hayDeAntes = (m, mide) => Boolean(m.caro || m.sembrado || aqui(m, mide));
export const otrosAnos = (m, f, mide) => (hayDeAntes(m, mide) ? html`<section class="tb-panel cad-panel dur-otros"><h2 class="cad-pregunta">¿Qué pasó en otros años?</h2><div class="dur-dos">${m.caro ? losPrecios(m, f, mide) : ''}${m.sembrado ? loSembrado(m.sembrado) : ''}</div>${aqui(m, mide) ? laAceituna(m.aceituna) : ''}</section>` : '');
