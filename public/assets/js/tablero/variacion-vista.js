// Cómo se ve la variación de una enfermedad: sus dos porcentajes en la tarjeta y, en su ventana, semana por semana y por departamento. Solo dibuja.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { medidaDe } from './medidas.js';
import { medidaDelNumero } from './semaforo.js';
import { fechaCorta, rangoDeDias, sumaDias } from './tiempo.js';
import { departamentosDe, semanasDe } from './variacion.js';

/** «+11 %», «−7 %» o «0 %», sin decimales. */
export function conSigno(v) {
  const n = Math.round(v);
  return `${n > 0 ? '+' : n < 0 ? '−' : ''}${fmtNumber(Math.abs(n))} %`;
}
const celda = (v, si = '—') => (v === null ? html`<td class="tb-nada">${si}</td>` : html`<td>${conSigno(v)}</td>`);
const casos = (v) => (v === null ? 'sin número' : fmtNumber(v));
const dias = ({ desde, hasta }) => `${fechaCorta(desde)} al ${fechaCorta(hasta)}`;

const deSemana = (s) => html`<tr><th scope="row">${dias(s)}</th><td>${casos(s.valor)}</td>${celda(s.semana, s.sube ? 'puede subir' : '—')}${celda(s.noviembre)}<td>${s.suma === null ? '—' : fmtNumber(s.suma)}</td></tr>`;
const deDepto = (d) => html`<tr><th scope="row">${d.nombre}</th><td>${casos(d.ahora)}</td>${celda(d.semana)}${celda(d.noviembre)}</tr>`;
const tabla = (titulo, columnas, filas) => html`<h3>${titulo}</h3><div class="tb-corre-x"><table class="tb-tabla tb-variacion"><thead><tr>${columnas.map((c) => html`<th scope="col">${c}</th>`)}</tr></thead><tbody>${filas}</tbody></table></div>`;

/** La neumonía y las respiratorias no traen su semana por departamento: una tabla con los 25 «sin número» diría que se ocultan. */
function porDepto(m, v, filas) {
  if (!m.lugar) return html`<p>Por semana, la fuente solo da el total del país: no se sabe en qué departamentos.</p>`;
  const son = departamentosDe(m, filas), sin = son.filter((d) => d.ahora === 0).map((d) => d.nombre);
  return html`${tabla(`Por departamento, semana al ${fechaCorta(v.hasta)}`, ['Departamento', 'En la semana', 'Contra la anterior', 'Contra la primera de noviembre'], son.filter((d) => d.ahora !== 0).map(deDepto))}
    ${sin.length ? html`<p>Sin casos esa semana: ${sin.join(', ')}.</p>` : ''}`;
}
/** Vacía pasado un año desde noviembre: entonces no va ni su título. */
const porSemana = (semanas) => (semanas.length ? tabla('Semana por semana', ['Semana', 'En la semana', 'Contra la anterior', 'Contra la primera de noviembre', 'Suma desde el 1 nov'], semanas.map(deSemana)) : '');
/** «▲ +32 %», «▼ −5 %» o «sin cambio»: lo que se redondea a cero no lleva flecha. */
function flecha(pct) {
  const n = Math.round(pct);
  return n ? `${n > 0 ? '▲' : '▼'} ${conSigno(n)}` : 'sin cambio';
}
/** En la tarjeta del dengue desde noviembre. Va en negro y con su plazo escrito: el triángulo de color es del semáforo y de los demás números. */
export const alzaEnTarjeta = ({ alza: a }) => (a ? html`<span class="tb-alza${a.falta ? ' tb-alza-no' : ''}"><span class="visually-hidden">Los casos, </span><b>${a.falta ? '4 sem. no' : flecha(a.pct)}</b> <span>${a.falta ? 'comparables' : 'en 4 semanas'}</span></span>` : '');
/** En su ventana: de qué días son los dos tramos y cuántos casos hubo, o por qué no se comparan. */
function detalleAlza({ alza: a }) {
  if (a.falta) return html`<p>Las últimas 4 semanas cerradas no se pueden comparar con las 4 anteriores: ${a.falta}.</p>`;
  return html`<p><b>${flecha(a.pct)}</b> en 4 semanas: ${fmtNumber(a.ahora)} casos (${rangoDeDias({ desde: a.corte, hasta: a.hasta })}) contra ${fmtNumber(a.antes)} (${rangoDeDias({ desde: a.desde, hasta: sumaDias(a.corte, -1) })}). Solo semanas cerradas: las que todavía pueden subir no entran.</p>`;
}
/** Cuánto cambia una enfermedad, en su ventana; vacío si no va en porcentaje. */
export const detalleVariacion = (x, filas) => (x.alza ? html`${detalleAlza(x)}${deSuSemana(x, filas)}` : deSuSemana(x, filas));
function deSuSemana(x, filas) {
  const v = x.variacion;
  if (!v) return '';
  const m = medidaDe(medidaDelNumero(x)), nov = v.noviembre === null ? '' : `, y ${conSigno(v.noviembre)} contra la primera de noviembre, que tuvo ${fmtNumber(v.primera)}`;
  return html`<p><b>${conSigno(v.semana)}</b> en la última semana completa, al ${fechaCorta(v.hasta)}: ${fmtNumber(v.ahora)} contra ${fmtNumber(v.antes)} de la anterior${nov}.</p>
    ${porSemana(semanasDe(m, filas))}
    ${porDepto(m, v, filas)}
    <p class="tb-nota">«—»: no se calcula, porque falta una de las dos semanas o porque antes hubo muy pocos casos y el porcentaje engañaría. «Sin número»: hubo menos de 5, se oculta para que no se saque otro restando, o no llegó.</p>`;
}
