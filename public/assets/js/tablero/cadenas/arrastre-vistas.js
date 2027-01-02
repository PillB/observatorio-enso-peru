// «Lo que arrastra El Niño»: el dibujo. Cajas en columnas, del mar a la gente, y tubos entre ellas. En una pantalla ancha avanza hacia la derecha; en un teléfono, hacia abajo.
// Un tubo no dice cuánto pasa, salvo los que entran a la economía: esos van a la medida de los puntos que le quitan, y con color.
import { html } from '../../lib/dom.js';
import { CIEN, DE_CIEN, esPaso, loSuyo, sitios, suHistoria, susCifras } from './arrastre-modelo.js';
import { bajoElNombre, enCorto, entera, fue, loQueNoSeLee, seEspera, suAno, suCondicion } from './arrastre-dice.js';

const n1 = (v) => (Math.round(v * 10) / 10).toString();
/** Lo que mide cada cosa, en letras. ``caja``: a lo ancho de su columna; ``fondo``: hacia donde avanza la cadena. */
const ANCHO = { caja: 5.1, paso: 1, aire: 0.55 }, ANGOSTO = { caja: 18.6, holgada: 24, paso: 2.5, fondo: 3.3, hueco: 2.3 };
/** En un teléfono, una fila con tres cajas o menos las lleva más anchas: «Economía» no cabe en una de cinco. */
const POCAS = 3;
const sonPocas = (l) => l.filter((id) => !esPaso(id)).length <= POCAS;
/** Cuántos píxeles mide un punto del PBI en los tubos que entran a la economía. */
const PUNTO = 30;
/** Qué parte de la cuenta del PBI entra por cada flecha. */
const PARTE = { 'comida>pbi': 'campo', 'pesca>pbi': 'pesca', 'industria>pbi': 'fabricas' };
export const COLOR = { comida: 'campo', pesca: 'pesca', industria: 'fabricas' };

/** Cuánto mide el dibujo entero. En ancho, la columna más llena manda el alto; en un teléfono, cuántas columnas hay. */
export function medidas({ columnas }, { ancha, letra, sobra = 0 }) {
  if (!ancha) return { ...ANGOSTO, cajaDe: (l) => (sonPocas(l) ? ANGOSTO.holgada : ANGOSTO.caja), todo: 100, letra, alto: (columnas.length * ANGOSTO.fondo + (columnas.length - 1) * ANGOSTO.hueco) * letra };
  const suma = ({ l }) => l.reduce((s, id) => s + (esPaso(id) ? ANCHO.paso : ANCHO.caja), 0) + (l.length + 1) * ANCHO.aire, alto = Math.max(...columnas.map(suma)) * letra + sobra;
  return { cajaDe: () => ANCHO.caja * letra, paso: ANCHO.paso * letra, fondo: 15, todo: alto, letra, alto };
}
/** Lo que mide una caja hacia donde avanza la cadena, en partes de cien. */
const fondoDe = ({ ancha, fondo, letra, alto }) => (ancha ? fondo : (fondo * letra * 100) / alto);
/** El camino de un tubo: entre dos puntos, una curva que sale y llega derecha; por un paso, recto. ``pon``: de (avance, reparto) a (x, y). */
const trazo = (l, pon) => l.slice(1).reduce((d, [x, y], i) => { const [x0, y0] = l[i], medio = (x0 + x) / 2; return `${d}C${pon(medio, y0)} ${pon(medio, y)} ${pon(x, y)}`; }, `M${pon(...l[0])}`);
const deOtros = (p) => (p.otros ?? 0) + (p.hidrocarburos ?? 0);
/** La cuenta del año que se espera: lo que entra por cada tubo, en puntos. */
const loQueEntra = (m) => { const c = m.cajas.get('pbi'), ano = c?.esperado && suAno(c.esperado); return c?.partes?.find((p) => String(p.ano) === ano) ?? null; };
function tubo({ f, l, parado }, { pon, punta, cuenta, va }) {
  const parte = cuenta?.[PARTE[`${f.de}>${f.a}`]], clase = `arr-tubo arr-${f.clase.replace(' ', '-')} ${parte ? `arr-c-${PARTE[`${f.de}>${f.a}`]}` : ''} ${va && !va.flechas.has(f) ? 'arr-lejos' : ''}`, d = trazo(l, pon);
  const con = f.clase !== 'van juntos';
  return { dibujo: parte ? html`<path class="${clase} arr-medida" d="${d}" stroke-width="${n1(parte * PUNTO)}"/>` : html`<path class="${clase}" d="${d}"/>`, cabeza: con && !parte ? punta(l, parado, clase) : '' };
}
/** Lo que le quitan a la economía los demás sectores, que no son una caja: un tubo corto que entra por arriba. Sin él, lo que entra no suma lo que dice la caja. */
function loDemas(cuenta, donde, { ancha, alto, lejos }) {
  const v = cuenta ? deOtros(cuenta) : 0;
  if (!v) return [];
  const { avance: [a, b], medio, mide } = donde('pbi'), clase = `arr-tubo arr-medida arr-c-otros ${lejos ? 'arr-lejos' : ''}`, g = n1(v * PUNTO), arriba = medio - mide / 2;
  if (!ancha) { const y = n1(((a + b) / 200) * alto); return [{ dibujo: html`<path class="${clase}" d="M${n1(arriba * 10 - 60)} ${y}H${n1(arriba * 10)}" stroke-width="${g}"/>`, cabeza: '' }]; }
  const x = a + (b - a) * 0.15;
  return [{ dibujo: html`<path class="${clase}" d="M${n1(x * 10)} ${n1(arriba - 24)}V${n1(arriba)}" stroke-width="${g}"/>`, cabeza: html`<text class="arr-rotulo" x="${n1(x + 1)}%" y="${n1(arriba - 8)}">los demás sectores</text>` }];
}
const GIRO = { abajo: 'rotate(90)', arriba: 'rotate(-90)', derecha: '' };
const hacia = ([[x0, y0], [x1, y1]], parado, ancha) => (parado ? (ancha ? (y1 > y0 ? 'abajo' : 'arriba') : y1 > y0 ? 'derecha' : 'izquierda') : ancha ? 'derecha' : 'abajo');
/** Los tubos, debajo de las cajas. */
export function tubos(m, mide, va) {
  const { ancha, alto, todo } = mide, cuenta = loQueEntra(m), x1000 = (v) => n1(v * 10), pon = ancha ? (a, r) => `${x1000(a)} ${n1(r)}` : (a, r) => `${x1000(r)} ${n1((a * alto) / 100)}`;
  const punta = (l, parado, clase) => { const [a, r] = l.at(-1), [x, y] = ancha ? [a, r] : [r, (a * alto) / 100], h = hacia(l.slice(-2), parado, ancha); return html`<svg class="arr-punta ${clase}" x="${n1(x)}%" y="${n1(y)}"><path transform="${h === 'izquierda' ? 'rotate(180)' : GIRO[h]}" d="M-8 -4.5L0 0L-8 4.5Z"/></svg>`; };
  const { tubos: t, donde } = sitios(m, { todo, cajaDe: mide.cajaDe, paso: mide.paso, fondo: fondoDe(mide) }), l = [...t.map((x) => tubo(x, { pon, punta, cuenta, va })), ...loDemas(cuenta, donde, { ...mide, lejos: va && !va.cajas.has('pbi') })];
  return html`<svg class="arr-tubos" aria-hidden="true"><svg viewBox="0 0 1000 ${n1(alto)}" width="100%" height="100%" preserveAspectRatio="none">${l.map((x) => x.dibujo)}</svg>${l.map((x) => x.cabeza)}</svg>`;
}

/** Una barra con su cifra encima: lo seguro, lleno; hasta dónde podría llegar, más claro. ``mucho``: lo más grande de esa caja, que mide todo el ancho. */
const barra = (clase, [a, b], mucho) => html`<svg class="arr-barra" aria-hidden="true"><rect class="${clase} arr-hasta" width="${n1((Math.max(Math.abs(a), Math.abs(b)) / mucho) * 100)}%" height="100%"/><rect class="${clase}" width="${n1(a * b < 0 ? 0 : (Math.min(Math.abs(a), Math.abs(b)) / mucho) * 100)}%" height="100%"/></svg>`;
/** Lo que mide la barra más larga: lo más grande de la caja o, si se cuenta de cada 100, los 100. Con lo más grande a todo el ancho, «90» parecería lo entero. */
const suTope = (c, l) => Math.max(...l.map(Math.abs), c.unidad === DE_CIEN ? CIEN : 0);
/** Si es de este El Niño, sus dos años van del mismo color. */
const deEste = (c, x) => x === c.esperado || x === c.otroAno;
/** La cifra que se espera, con su condición al lado si la tiene: ``cual``, la corta o la entera. */
const laQueSeEspera = (c, cual) => { const si = suCondicion(c)[cual]; return html`<b>${seEspera(c)}</b>${si ? html`<span class="arr-si">${si}</span>` : ''}`; };
const seDibuja = (c) => (x) => x !== c.esperado || suCondicion(c) !== null;
function cifras(c) {
  const l = susCifras(c).filter(seDibuja(c)), suyo = (x) => loSuyo(c, x), mucho = suTope(c, l.flatMap(suyo));
  return html`<span class="arr-cifras">${l.map((x) => html`<span${x === c.esperado && suCondicion(c)[0] ? html` class="arr-con-si"` : ''}>${barra(deEste(c, x) ? 'arr-espera' : 'arr-antes', suyo(x), mucho)}<i>${suAno(x)}</i> ${x === c.esperado ? laQueSeEspera(c, 0) : fue(x)}</span>`)}</span>`;
}
/** Con fondo gris, la que no tiene cifra para este año y queda con la de otros; con borde de puntos, la que no viene de El Niño. */
const suEstado = (c) => [c.esperado ? '' : 'arr-de-otros-anos', c.afuera ? 'arr-afuera' : ''].join(' ');
/** Lo que lleva escrito una caja en una pantalla ancha: su frase y lo último contado, o sus cifras con su unidad. Con tres renglones, la unidad va al lado del nombre. */
function loEscrito(c) {
  if (c.soloFrase) return html`<small class="arr-frase">${entera(c.dice)}</small>${c.ultimo ? html`<span class="arr-cifras"><span><i>${suAno(c.ultimo)}</i> ${fue(c.ultimo)}</span></span>` : ''}`;
  return susCifras(c).length ? html`${c.otroAno ? '' : bajoElNombre(c)}${cifras(c)}` : '';
}
export function caja(c, { ancha, puesta, va }) {
  const lejos = va && !va.cajas.has(c.id);
  return html`<button type="button" class="arr-caja ${COLOR[c.id] ? `arr-de-${COLOR[c.id]}` : ''} ${lejos ? 'arr-lejos' : ''} ${suEstado(c)}" data-caja="${c.id}" aria-pressed="${String(puesta === c.id)}"><strong>${enCorto(c, !ancha)}${ancha && c.otroAno ? html` ${bajoElNombre(c)}` : ''}</strong>${ancha ? loEscrito(c) : ''}<span class="visually-hidden">${loQueNoSeLee(c, ancha)}</span></button>`;
}
export const columnas = (m, mide, puesta, va) => m.columnas.map(({ l }) => html`<div class="arr-columna${sonPocas(l) ? ' arr-holgada' : ''}">${l.map((id) => (m.cajas.has(id) ? caja(m.cajas.get(id), { ...mide, puesta, va }) : html`<span class="arr-paso"></span>`))}</div>`);

/** Al contar cómo baja, cada columna aparece entera y espera un momento; después se llenan los tubos hasta la siguiente. */
const ESPERA = 0.45;
export function frente(parte, n, fondo) {
  const k = Math.min(n - 1, Math.floor(parte * n)), corre = Math.max(0, (parte * n - k - ESPERA) / (1 - ESPERA)), hueco = (100 - n * fondo) / Math.max(1, n - 1);
  return Math.min(100, k * (fondo + hueco) + fondo + corre * hueco);
}
/** Lo que no ha llegado va tapado. ``hasta``: por dónde va la cuenta, de 0 a 12. */
export const velo = ({ hasta }, n, k) => { const { ancha } = k, x = frente(hasta / 12, n, fondoDe(k)), v = n1(x), q = n1(100 - x); return hasta < 12 ? html`<svg class="arr-velo" aria-hidden="true">${ancha ? html`<rect x="${v}%" width="${q}%" height="100%"/>` : html`<rect y="${v}%" width="100%" height="${q}%"/>`}</svg>` : ''; };

// --- Una caja de cerca ----------------------------------------------------------------------------------------------------

/** Todas sus cifras, un año bajo otro, con la misma vara. */
export function historia(c) {
  const l = suHistoria(c).filter(seDibuja(c)), suyo = (x) => loSuyo(c, x), mucho = suTope(c, l.flatMap(suyo));
  return !l.length ? '' : html`<ul class="arr-historia">${l.map((x) => html`<li><span>${suAno(x)}</span><span>${barra(deEste(c, x) ? 'arr-espera' : 'arr-antes', suyo(x), mucho)}${x === c.esperado ? laQueSeEspera(c, 1) : fue(x)}</span></li>`)}</ul>`;
}
/** Por dónde le quitó a la economía cada vez: varias tomas que entran a un tubo. Todas a la misma escala, y cada tubo mide lo que suman sus tomas. */
const TOMAS = [['campo', 'el campo'], ['pesca', 'la pesca'], ['fabricas', 'las fábricas'], ['otros', 'lo demás']];
const AIRE = 7, LARGO = 100;
const deTomas = (p) => TOMAS.map(([id]) => [id, id === 'otros' ? deOtros(p) : p[id] ?? 0]).filter(([, v]) => v > 0);
export function entradas(partes, { letra }) {
  const mayor = Math.max(...partes.map((p) => p.total)), k = (letra * 4.4) / mayor, alto = mayor * k + AIRE * (TOMAS.length - 1);
  const una = (p) => { const l = deTomas(p), suma = l.reduce((s, [, v]) => s + v, 0) * k; let y = (alto - suma - AIRE * (l.length - 1)) / 2, z = (alto - suma) / 2; return l.map(([id, v]) => { const g = v * k, a = [y, z]; y += g + AIRE; z += g; const medio = LARGO * 0.45; return html`<path class="arr-f-${id}" d="M0 ${n1(a[0])}C${medio} ${n1(a[0])} ${medio} ${n1(a[1])} ${LARGO} ${n1(a[1])}V${n1(a[1] + g)}C${medio} ${n1(a[1] + g)} ${medio} ${n1(a[0] + g)} 0 ${n1(a[0] + g)}Z"/>`; }); };
  return html`<ol class="arr-entradas">${partes.map((p) => html`<li><svg viewBox="0 0 ${LARGO} ${n1(alto)}" height="${n1(alto)}" preserveAspectRatio="none" role="img" aria-label="${p.ano}: ${deTomas(p).map(([id, v]) => `${TOMAS.find(([x]) => x === id)[1]}, ${n1(v).replace('.', ',')}`).join('; ')}">${una(p)}</svg><b>${n1(p.total).replace('.', ',')}</b><span>${p.ano}${p.esperado ? html` <small>se espera</small>` : ''}</span></li>`)}</ol>`;
}
export const claveDeTomas = () => TOMAS.map(([id, dice]) => html`<span><i class="arr-i-${id}"></i>${dice}</span>`);
