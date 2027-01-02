// «Comer lo básico»: el dibujo. Un renglón por departamento: a la izquierda, cuánto cambió ya, con lo que suele cambiar detrás; a la derecha, entre cuánto y cuánto cambiaría. Las dos columnas van en la
// misma escala. Del que se mira, su tubo: tan alto como lo que cuesta, y abierto al final hasta donde puede llegar.
import { html } from '../../lib/dom.js';
import { callaCorto, corto, deAa, deAntes, semanas } from './basico-dice.js';
import { alturas, deMas } from './basico-modelo.js';
import { SD } from './origen-dice.js';
import { banda } from './viaje-vistas.js';

const n1 = (v) => (Math.round(v * 10) / 10).toString();
const oculto = (s) => html`<span class="visually-hidden">${s}</span>`;

// --- Los renglones ----------------------------------------------------------------------------------------------------------------------

const largo = ([de, a]) => a - de;
/** De % a lugar en la columna. */
const en = (tramo) => (v) => (100 * (v - tramo[0])) / largo(tramo);
const caja = (clase, a, b) => html`<rect class="${clase}" x="${n1(Math.min(a, b))}%" width="${n1(Math.abs(b - a))}%" height="100%"/>`;
const cero = (x) => html`<line class="bas-cero" x1="${n1(x)}%" x2="${n1(x)}%" y1="-20%" y2="120%"/>`;
function loQueFue({ pct, usual, va }, tramo) {
  const x = en(tramo);
  return html`<svg class="bas-barra" aria-hidden="true">${caja('bas-suele', x(usual[0]), x(usual[1]))}${caja(`bas-fue bas-${va}`, x(0), x(pct))}${cero(x(0))}</svg>`;
}
/** A un lado del cero, más barato; al otro, más caro. */
function loQueVendria([de, a], tramo) {
  const x = en(tramo), medio = Math.max(de, Math.min(a, 0));
  return html`<svg class="bas-barra" aria-hidden="true">${caja('bas-baja', x(de), x(medio))}${caja('bas-sube', x(medio), x(a))}${cero(x(0))}</svg>`;
}
const fila = (m, puesto) => (x) => html`<li><button type="button" class="bas-fila" data-depto="${x.id}" aria-pressed="${String(x.id === puesto)}"><b>${x.nombre}</b>${m.con.length ? html`<span class="bas-ya">${oculto(', ya cambió ')}${x.ya ? html`${loQueFue(x.ya, m.enYa)}<i${deMas(x.ya) ? html` class="bas-fuera"` : ''}>${corto(x.ya.pct)}</i>` : html`<i>${SD}</i>`}</span>` : ''}<span class="bas-va">${oculto(', cambiaría ')}${x.rango ? html`${loQueVendria(x.rango, m.enRango)}<i>${deAa(x.rango)}</i>` : html`<i class="bas-calla">${callaCorto(x)}</i>`}</span></button></li>`;
/** ``data-ya`` y ``data-va``: lo que mide cada columna, para que 1 % ocupe lo mismo en las dos. Lo pone la pantalla. */
export const filas = (m, puesto) => html`<div class="bas-lista${m.con.length ? '' : ' bas-solo'}" data-ya="${largo(m.enYa)}" data-va="${largo(m.enRango)}"><p class="bas-cabeza" data-desde="1"><span></span>${m.yaFue ? html`<span><b>Ya cambió</b> ${semanas(m.yaFue)}</span>` : ''}${m.viene ? html`<span><b>Cambiaría</b> ${semanas(m.viene)}, ${m.con.length ? 'desde ahí' : 'contra las cuatro que terminaron'}</span>` : ''}</p><ul class="bas-filas" aria-label="Departamentos">${m.l.map(fila(m, puesto))}</ul></div>`;
export const clave = (m) => html`<p class="cad-clave" data-desde="1">${m.con.length ? html`<span><i class="bas-c-suele"></i>entre cuánto suele cambiar</span>` : ''}<span><i class="bas-c-sube"></i>entre cuánto y cuánto cambiaría</span></p>`;

// --- El tubo del que se mira ------------------------------------------------------------------------------------------------------------

/** En % del ancho, dónde empieza y acaba cada parte. Entre una y otra, el tubo cambia de alto. */
const PARTES = [[0, 27], [37, 64], [74, 100]], RENGLONES = 2.7;
/** ``alto`` y ``letra`` en píxeles. ``k``: cuántos mide cada 1 %; es la misma en todos los departamentos. */
export function traza(x, { alto, letra }, tope) {
  const { ahora, de, hasta } = alturas(x), y0 = RENGLONES * letra, k = (alto - y0) / tope, y = (v) => alto - v * k, [antes, fue, viene] = PARTES;
  const arriba = [[antes[0], y(100)], [antes[1], y(100)], [fue[0], y(ahora)], [fue[1], y(ahora)]], sigue = (v) => [[fue[1], y(ahora)], [viene[0], y(v)], [viene[1], y(v)]], piso = (a, b) => [[a, alto], [b, alto]];
  return {
    y, todo: banda(arriba, piso(0, fue[1])), demas: ahora > 100 ? banda(arriba.slice(1), [[antes[1], y(100)], [fue[1], y(100)]]) : '',
    ...(de === undefined ? {} : { seguro: banda(sigue(de), piso(fue[1], viene[1])), seguroDemas: de > 100 ? banda(sigue(de), [[fue[1], y(100)], [viene[1], y(100)]]) : '', abre: banda(sigue(hasta), sigue(de)) }),
  };
}
const enVoz = (x) => `${x.nombre}. Antes, 100. ${x.ya ? `Ya cambió: ${corto(x.ya.pct)}. ` : ''}${x.rango ? `Cambiaría: ${deAa(x.rango)}.` : ''}`;
/** Por qué no se abre, donde se abriría: «s/d» al lado de un renglón que dice «cambia demasiado» eran dos cosas distintas. Va en las dos líneas del letrero, y sin las fechas, que no caben. */
function porQueNo(m, x) {
  const dice = callaCorto(x), corte = dice.lastIndexOf(',') < 0 ? dice.lastIndexOf(' ') : dice.lastIndexOf(',');
  return corte < 0 ? [dice, m.viene ? semanas(m.viene) : ''] : [dice.slice(0, corte), dice.slice(corte + 1).trim()];
}
export function tubo(m, x, { alto, letra, quieto }) {
  const t = traza(x, { alto, letra }, m.tope), [, fue, viene] = PARTES, camino = (clase, d) => (d ? html`<path class="${clase}" d="${d}"/>` : '');
  const letrero = (en1, v, uno, dos) => html`<text class="bas-letrero${en1 === viene[1] ? ' bas-al-borde' : ''}" x="${en1}%" y="${n1(t.y(v) - 1.55 * letra)}"><tspan class="bas-cifra">${uno}</tspan><tspan x="${en1}%" dy="${n1(1.1 * letra)}">${dos}</tspan></text>`;
  const { ahora, hasta } = alturas(x);
  return html`<svg class="bas-tubo${quieto ? '' : ' bas-corre'}" data-tubo="${x.id}" height="${n1(alto)}" role="img" aria-label="${enVoz(x)}"><svg viewBox="0 0 100 ${n1(alto)}" width="100%" height="100%" preserveAspectRatio="none">
    ${camino('bas-hay', t.todo)}${camino(`bas-demas bas-${x.ya?.va}`, t.demas)}${camino('bas-hay', t.seguro)}${camino(`bas-demas bas-${x.ya?.va}`, t.seguroDemas)}${camino('bas-abre', t.abre)}</svg>
    ${x.ya ? letrero(0, 100, 'antes', semanas(deAntes(x.ya))) : ''}${x.ya ? letrero(fue[0], ahora, corto(x.ya.pct), semanas(x.ya)) : letrero(fue[0], ahora, 'hoy', '')}${x.rango ? letrero(viene[1], hasta, deAa(x.rango), semanas(x)) : letrero(viene[1], ahora, ...porQueNo(m, x))}</svg>`;
}

// --- El mapa ----------------------------------------------------------------------------------------------------------------------------

/** Los mismos colores de los renglones. Sin lo que ya pasó, el mapa solo dice dónde queda cada uno: un rango no se pinta. */
const pinta = ({ con }, x) => (con.length ? x?.ya && `bas-${x.ya.va}` : x && 'bas-igual') || 'bas-nada';
export function mapa(pais, m, puesto) {
  const de = new Map(m.l.map((x) => [x.id, x])), l = pais.departments.toSorted((a, b) => (a.code === puesto) - (b.code === puesto)); // el que se mira va al final, con su borde entero
  return html`<svg class="bas-pais" viewBox="0 0 ${pais.width} ${pais.height}" role="img" aria-label="Mapa de los departamentos. La lista de al lado dice lo mismo.">${l.map((d) => html`<path class="${pinta(m, de.get(d.code))}${d.code === puesto ? ' bas-puesto' : ''}" ${de.has(d.code) ? html`data-depto="${d.code}"` : ''} d="${d.d}"><title>${d.name}</title></path>`)}</svg>`;
}
const DICE = { mucho: 'subió 10\u00a0% o más', algo: 'subió menos, pero más de lo ordinario', igual: 'dentro de lo ordinario', menos: 'bajó más de lo ordinario' };
export const claveDelMapa = (m) => html`<p class="cad-clave bas-clave" data-desde="1">${Object.entries(DICE).filter(([va]) => m.con.some(({ ya }) => ya.va === va)).map(([va, dice]) => html`<span><i class="bas-c-${va}"></i>${dice}</span>`)}<span><i class="bas-c-nada"></i>sin dato</span></p>`;

// --- La tabla ---------------------------------------------------------------------------------------------------------------------------

export const tabla = (m) => html`<div class="tb-tabla-marco"><table class="tb-tabla"><caption>Cuánto cambia lo que cuesta lo básico en los mercados, en %</caption><thead><tr><th scope="col">Departamento</th>${m.yaFue ? html`<th scope="col">Ya cambió, ${semanas(m.yaFue)}</th><th scope="col">Suele cambiar</th>` : ''}<th scope="col">Cambiaría${m.viene ? `, ${semanas(m.viene)}` : ''}</th></tr></thead><tbody>${m.l.map((x) => html`<tr><th scope="row">${x.nombre}</th>${m.yaFue ? html`<td>${x.ya ? corto(x.ya.pct) : SD}</td><td>${x.ya ? deAa(x.ya.usual) : SD}</td>` : ''}<td>${x.rango ? deAa(x.rango) : callaCorto(x)}</td></tr>`)}</tbody></table></div>`;
