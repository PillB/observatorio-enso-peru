// Las dos columnas de un número que se suma: a la izquierda su total, que no lleva porcentaje; a la derecha, qué parte de ese total es de los últimos 2 meses, y
// qué parte de esos 2 meses es de la última semana. Cada una con su color. Aquí está la cuenta y cómo se dibuja; las demás vistas del número no cambian.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { delAnioEntero, deSalud, loQueVa, ultimasSemanas } from './a-hoy.js';
import { BIMESTRE, hechosEn, tramoEn } from './periodo.js';
import { DIA, fechaCorta, ms, rangoDeDias } from './tiempo.js';
import { gradoDe } from './umbrales.js';

/** Las enfermedades cuya sala da el total del año y cada semana, las de siempre y las que elige una persona. */
const SEMANALES = /^(?:dengue|leptospirosis|diarreas|neumonias|respiratorias)-se$/;
/** Con menos que esto antes, un porcentaje de cambio no dice nada: de 1 a 2 no es «el doble». */
const MINIMO = 5;
const parte = (a, b) => { const v = 100 * a / b; return a > 0 && v < 1 ? 'menos de 1 %' : `${fmtNumber(v, 0)} %`; };
const dias = (a, b) => Math.round((ms(`${b}T00:00:00Z`) - ms(`${a}T00:00:00Z`)) / DIA);
const conSigno = (v) => `${v > 0 ? '+' : v < 0 ? '−' : ''}${fmtNumber(Math.abs(v), 0)} %`;

/** Hacia dónde va y qué tan grande es, con los cortes de umbrales.js: {signo, grado, dice}. Sin con qué comparar no hay color, y se dice. */
function ritmo(x, ahora, antes, plazo, contra) {
  if (!(antes >= MINIMO)) return { signo: '', grado: '', dice: 'sin color: antes hubo muy pocos o no se sabe' };
  const delta = Math.round(100 * (ahora - antes) / antes), tono = delta > 0 ? 'peor' : delta < 0 ? 'mejor' : 'igual';
  const { grado, dice } = gradoDe({ ...x, cambio: { delta, unidad: ' %', plazo } }, tono);
  return { signo: { peor: '▲', mejor: '▼', igual: '=' }[tono], grado, dice: `${conSigno(delta)} ${contra}${dice && `, ${dice.split('; magnitud')[0]}`}` };
}
/** El ritmo de los 2 meses contra el del resto del año: casos por día en uno y en otro. Sin otros 2 meses antes en el mismo año no se compara. */
function contraElResto(x, total, dos) {
  const antes = dias(`${total.anio}-01-01`, dos.desde), van = dias(dos.desde, dos.hasta) + 1, resto = total.valor - dos.valor;
  return antes < van ? ritmo(x, 0, 0) : ritmo(x, dos.valor / van * antes, resto, 'mes', `por día frente al resto de ${total.anio}`);
}

/** Una enfermedad: el total es el del año que da su sala. Si el año recién empieza y no cubre los 2 meses, el de noviembre en adelante. */
function deEnfermedad(x, { m, i, tramo }, filas) {
  const id = m.familia.replace(/-se$/, ''), lista = deSalud(filas), anio = delAnioEntero(id, lista), dos = ultimasSemanas(id, lista, BIMESTRE.semanas), sem = tramoEn(m, i, filas, 'semana');
  const nuevo = dos || tramo, sirve = anio && `${anio.anio}-01-01` <= nuevo.desde && anio.valor >= nuevo.valor, total = sirve ? { ...anio, de: `en ${anio.anio}, al ${fechaCorta(anio.hasta)}` } : { valor: tramo.valor, de: [loQueVa(tramo, tramo.sube), tramo.nota].filter(Boolean).join('; ') };
  return { total, anual: Boolean(sirve), dos: dos && { ...dos, ritmo: sirve ? contraElResto(x, total, dos) : ritmo(x, 0, 0) }, sem };
}
/** Un hecho que se cuenta el día en que empezó: el total es desde donde llega su historia, nunca antes del 1 de noviembre. */
function deHechos(x, { h, i, tramo }) {
  const dos = hechosEn(i, h.cual, BIMESTRE.id), { ahora, antes } = dos.previo || {};
  return { total: { valor: tramo.valor, de: `desde ${fechaCorta(tramo.desde)}` }, dos: dos.falta || dos.parcial ? null : { ...dos, ritmo: ritmo(x, ahora, antes, 'mes', `frente a ${BIMESTRE.frente}`) }, sem: hechosEn(i, h.cual, 'semana'), desde: tramo.desde };
}
const SIN = (rotulo, porque) => ({ rotulo, dice: 's/d', signo: '', grado: '', todo: `${rotulo}: sin dato. ${porque}` });
const fila = (rotulo, t, de, que, r) => ({ rotulo, dice: parte(t.valor, de), signo: r.signo, grado: r.grado, todo: `${rotulo}, ${rangoDeDias(t)}: ${fmtNumber(t.valor)}, ${parte(t.valor, de)} ${que}; ${r.dice}` });
/** Sin los 2 meses, la semana se compara con el total, y lo dice. */
function laSemana(x, { total, dos, sem }) {
  if (sem.falta) return SIN('1 semana', sem.falta);
  const { ahora, antes } = sem.previo || {};
  return fila('1 semana', sem, (dos || total).valor, dos ? 'de esos 2 meses' : 'del total', ritmo(x, ahora, antes, 'semana', 'frente a la semana anterior'));
}
/** {total, de, filas} o ``null``: un promedio, una fórmula o un cero no se parten. */
export function columnasDe(x, cuenta, filas) {
  if (cuenta.tramo.promedio || !(cuenta.h || SEMANALES.test(cuenta.m.id))) return null;
  const c = cuenta.h ? deHechos(x, cuenta) : deEnfermedad(x, cuenta, filas);
  if (!(c.total.valor > 0)) return null;
  const arriba = c.dos ? fila('2 meses', c.dos, c.total.valor, 'del total', c.dos.ritmo) : SIN('2 meses', c.desde ? `Hay datos desde el ${fechaCorta(c.desde)}.` : 'Falta una semana en su historia.');
  return { grande: fmtNumber(c.total.valor), de: c.total.de, anual: Boolean(c.anual), filas: [arriba, laSemana(x, c)] };
}
/** El número con sus dos columnas en ``columnas``: {grande, de, corto, lejos, filas}. Lo demás queda como estaba: lo usan la ventana, el mapa y el color del tema. */
export function enColumnas(x, cuenta, filas, periodo) {
  const c = periodo === 'temporada' ? columnasDe(cuenta.de, cuenta, filas) : null;
  return c ? { ...x, columnas: { ...c, corto: cuenta.h?.dos || x.corto || x.que, lejos: cuenta.h?.sala, fallecidos: c.anual ? cuenta.de.fallecidos : x.fallecidos } } : x;
}
/** Lo mismo entero, para la ventana: cuánto es, de qué días, qué parte y contra qué se comparó. */
export const detalleColumnas = ({ columnas: c }) => (c ? html`<h3>Total, últimos 2 meses y última semana</h3><dl class="tb-de-donde"><div><dt>Total</dt><dd>${c.grande}, ${c.de}</dd></div>${c.filas.map((f) => html`<div><dt>${f.rotulo}</dt><dd>${f.todo.slice(f.rotulo.length + 2)}</dd></div>`)}</dl>` : '');
/** La columna de la derecha. */
export const vistaColumnas = ({ columnas: c }) => (c ? html`<span class="tb-dos">${c.filas.map((f) => html`<span class="tb-dos-f" title="${f.todo}"><span class="tb-dos-r">${f.rotulo.replace('ana', '')}<span class="tb-de-cerca">${f.rotulo.includes('ana') ? 'ana' : ''}</span></span> <b>${f.dice}</b>${f.signo ? html` <i class="tb-giro-${f.grado}" aria-hidden="true">${f.signo}</i>` : ''}<span class="visually-hidden"> ${f.todo}</span></span>`)}</span>` : '');
