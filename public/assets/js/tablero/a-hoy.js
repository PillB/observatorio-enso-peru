// Cuántos casos van de una enfermedad desde el 1 de noviembre hasta el último dato de su fuente: lo que ya estaba más lo nuevo, aunque todavía pueda subir.
// La semana completa, que es la que se compara, va una semana atrás. Aquí está la cuenta y, en su ventana, cuántos son confirmados y cuántos probables.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { semanaDe } from './cifras.js';
import { desdeInicio, hastaDe, serieDe, TEMPORADA } from './serie.js';
import { diaLima, ms, rangoDeDias, sumaDias } from './tiempo.js';

const delPais = (lista, familia) => lista.find((i) => i.familia === familia && i.ambito.codigo === 'PE' && i.estado === 'vigente' && i.valor !== null);
/** «… al 29/12, …» → «2026-12-29». El año es el del corte, salvo en enero, cuando la cuenta todavía llega a un día de diciembre. */
function hastaEl({ nombre, datosHasta }) {
  const [, dia, mes] = / al (\d\d)\/(\d\d)/.exec(nombre) || [], corte = diaLima(ms(datosHasta));
  if (!mes) return corte;
  return `${Number(corte.slice(0, 4)) - (mes > corte.slice(5, 7) ? 1 : 0)}-${mes}-${dia}`;
}
/** Las filas del país en salud: las enfermedades vienen en dos. */
export const deSalud = (filas) => filas.filter((f) => ['salud', 'enfermedades'].includes(f.id)).flatMap((f) => f.lista);
/** Las salas de cada semana dan aparte lo que va de la última, que no está en la historia. Solo se suma si es la que sigue. */
function masElAvance(suma, avance) {
  const hasta = avance && hastaEl(avance);
  return hasta === sumaDias(suma.hasta, 7) ? { ...suma, valor: suma.valor + avance.valor, hasta, hora: avance.datosHasta, sube: true } : suma;
}
/** {valor, desde, hasta, hora, sube}, o ``null``. ``sube``: cuenta días que todavía se completan. Si su sala no da el total del día, la suma de sus semanas. */
export function aHoyDe(id, lista) {
  const total = delPais(lista, `${id}-a-hoy`), semana = delPais(lista, `${id}-se`);
  if (total) return { valor: total.valor, desde: TEMPORADA, hasta: hastaEl(total), hora: total.datosHasta, sube: true };
  const serie = serieDe({}, semana), suma = desdeInicio(serie);
  return Number.isFinite(suma.valor) ? masElAvance({ valor: suma.valor, desde: TEMPORADA, hasta: hastaDe(serie), hora: semana.datosHasta, sube: serie.incompletos > 0 }, delPais(lista, `${id}-avance`)) : null;
}

/** Lo de las últimas ``cuantas`` semanas de una enfermedad, con la que todavía se completa: {valor, desde, hasta}, o ``null``. */
export function ultimasSemanas(id, lista, cuantas) {
  const serie = serieDe({}, delPais(lista, `${id}-se`));
  if (serie.falta || serie.dias !== 7) return null;
  const toda = masElAvance({ valor: 0, hasta: hastaDe(serie) }, delPais(lista, `${id}-avance`)), van = serie.valores.slice(toda.sube ? 1 - cuantas : -cuantas), son = van.length + (toda.sube ? 1 : 0);
  return son < cuantas || van.includes(null) ? null : { valor: toda.valor + van.reduce((a, b) => a + b, 0), desde: sumaDias(toda.hasta, 1 - 7 * cuantas), hasta: toda.hasta };
}
/** Lo de todo el año que da su sala: {valor, anio, hasta, hora}, o ``null``. */
export function delAnioEntero(id, lista) {
  const i = delPais(lista, `${id}-casos`), [, anio] = / de (20\d\d)\b/.exec(i?.nombre || '') || [];
  return anio ? { valor: i.valor, anio, hora: i.datosHasta, hasta: hastaEl({ ...i, nombre: i.nombre.replace('hasta el ', ' al ') }) } : null;
}

/** Por qué no hay total, si su historia llegó; vacío si nunca la trajo. */
export function porQueNoSuma(id, lista) {
  const semana = delPais(lista, `${id}-se`);
  return semana?.serie ? desdeInicio(serieDe({}, semana)).falta : '';
}
/** Hasta qué día llega la suma. Con días que aún se completan, «parcial»: qué puede subir lo dice su ventana. */
export const loQueVa = (suma, sube) => `${rangoDeDias(suma)}${sube ? '; parcial' : ''}`;
const parte = (n, pct) => `${fmtNumber(n)} (${pct} %)`;
/** «13–19 dic»: la de «…, del 13/12 al 19/12». */
export const semanaCorta = (nombre) => semanaDe(nombre).replace(/^del (\d+)( [a-z]+)? al /, '$1$2–');
/** Un renglón solo si se sabe cuántos son de cada tipo. De 1 a 4 personas no se da el número, tampoco restando. */
function renglon(cuando, total, firmes) {
  const resto = total - firmes;
  if (!(total > 0) || resto < 0 || [firmes, resto].some((n) => n > 0 && n < 5)) return '';
  const pct = Math.round(100 * firmes / total); // el otro, por resta: juntos dan 100
  return html`<tr><th scope="row">${cuando}</th><td>${parte(firmes, pct)}</td><td>${parte(resto, 100 - pct)}</td><td>${fmtNumber(total)}</td></tr>`;
}
const NOTA = '«Probable» es como el CDC llama al caso sin resultado de laboratorio; muchos le dicen sospechoso. El número grande suma los dos. En los días más recientes hay más probables, porque el laboratorio tarda.';
/** «Hasta hoy» y la semana que va en la tarjeta, si las dos lecturas son del mismo corte. En enero puede quedar solo la semana. */
function renglones(x, lista) {
  const [firmes, total, semana, suyos] = ['a-hoy-confirmados', 'a-hoy', 'se', 'confirmados-se'].map((f) => delPais(lista, `${x.id}-${f}`));
  const hoy = firmes && total && renglon(`Hasta hoy, ${rangoDeDias(aHoyDe(x.id, lista))}`, total.valor, firmes.valor);
  const deLaMisma = semana && suyos && semana.datosHasta === suyos.datosHasta;
  const son = [hoy, deLaMisma && renglon(`Semana ${semanaCorta(semana.nombre)}${semana.serie?.incompletos > 0 ? ', puede subir' : ''}`, semana.valor, suyos.valor)].filter(Boolean);
  return son.length ? son : null;
}
/** Confirmados y probables, al abrir el número; vacío si su fuente no los separa. */
export function detalleTipos(x, filas) {
  const son = x.boletin && renglones(x, deSalud(filas));
  return son ? html`<h3>Confirmados y probables</h3><div class="tb-corre-x"><table class="tb-tabla tb-variacion"><thead><tr><th scope="col">Cuándo</th><th scope="col">Confirmados</th><th scope="col">Probables</th><th scope="col">Total</th></tr></thead><tbody>${son}</tbody></table></div><p class="tb-nota" data-desde="3">${NOTA}</p>` : '';
}
