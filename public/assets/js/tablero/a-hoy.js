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

/** Por qué no hay total, si su historia llegó; vacío si nunca la trajo. */
export function porQueNoSuma(id, lista) {
  const semana = delPais(lista, `${id}-se`);
  return semana?.serie ? desdeInicio(serieDe({}, semana)).falta : '';
}
/** Hasta qué día llega la suma. Con días que aún se completan, «parcial»: qué puede subir lo dice su ventana. */
export const loQueVa = (suma, sube) => `${rangoDeDias(suma)}${sube ? '; parcial' : ''}`;
/** «2026»: el año de «Casos de dengue de 2026, hasta el 30/12». */
export const anioDe = ({ nombre }) => /\bde (20\d\d), hasta\b/.exec(nombre)?.[1] || '';
/** «2026» si todo lo que va desde noviembre está dentro de la cuenta de ese año; vacío desde enero, cuando la del año empieza de nuevo. */
export function parteDelAnio(id, lista) {
  const anio = anioDe(delPais(lista, `${id}-casos`) || { nombre: '' }), va = aHoyDe(id, lista);
  return va && [va.desde, va.hasta].every((dia) => dia.startsWith(anio)) ? anio : '';
}
const parte = (n, pct) => `${fmtNumber(n)} (${pct} %)`;
/** «13–19 dic»: la de «…, del 13/12 al 19/12». */
export const semanaCorta = (nombre) => semanaDe(nombre).replace(/^del (\d+)( [a-z]+)? al /, '$1$2–');
/** De 1 a 4 personas no se da el número, tampoco restando. */
const sePublica = (total, firmes) => total > 0 && total >= firmes && ![firmes, total - firmes].some((n) => n > 0 && n < 5);
/** Un renglón solo si se sabe cuántos son de cada tipo. */
function renglon(cuando, total, firmes) {
  if (!sePublica(total, firmes)) return '';
  const resto = total - firmes;
  const pct = Math.round(100 * firmes / total); // el otro, por resta: juntos dan 100
  return html`<tr><th scope="row">${cuando}</th><td>${parte(firmes, pct)}</td><td>${parte(resto, 100 - pct)}</td><td>${fmtNumber(total)}</td></tr>`;
}
const NOTA = '«Probable» es como el CDC llama al caso que todavía no está confirmado; muchos le dicen sospechoso. El número grande suma los dos. En los días más recientes hay más probables, porque el laboratorio tarda.';
/** Dos lecturas se separan en confirmados y probables solo si son del mismo corte. */
const mismoCorte = (a, b) => a && b && a.datosHasta === b.datosHasta;
const dePuedeSubir = (semana) => (semana.serie?.incompletos > 0 ? ', puede subir' : '');
/** «Hasta hoy» y la semana que va en la tarjeta, si las dos lecturas son del mismo corte. En enero puede quedar solo la semana. */
function renglones(x, lista) {
  const de = x.enfermedad || x.id;
  const [firmes, total, semana, suyos, delAnio, firmesDelAnio] = ['a-hoy-confirmados', 'a-hoy', 'se', 'confirmados-se', 'casos', 'casos-confirmados'].map((f) => delPais(lista, `${de}-${f}`));
  const anio = mismoCorte(delAnio, firmesDelAnio) && renglon(`Acumulado ${anioDe(delAnio)}`, delAnio.valor, firmesDelAnio.valor);
  const hoy = firmes && total && renglon(`Hasta hoy, ${rangoDeDias(aHoyDe(de, lista))}`, total.valor, firmes.valor);
  const son = [anio, hoy, mismoCorte(semana, suyos) && renglon(`Semana ${semanaCorta(semana.nombre)}${dePuedeSubir(semana)}`, semana.valor, suyos.valor)].filter(Boolean);
  return son.length ? son : null;
}
/** Las que dicen en su tarjeta cuántos son confirmados y cuántos probables, como los da la sala del CDC. */
const EN_TARJETA = new Set(['dengue']);
const PARES = [['casos', 'casos-confirmados'], ['a-hoy', 'a-hoy-confirmados'], ['se', 'confirmados-se']];
/** Los de un periodo de semanas completas: suma los confirmados de las mismas semanas. ``undefined`` si a alguna le faltan o si los casos no dan el mismo total. */
function deSemanas(id, lista, valor, tramo) {
  const [casos, firmes] = ['se', 'confirmados-se'].map((f) => delPais(lista, `${id}-${f}`)?.serie);
  if (!tramo || !casos || !firmes || casos.desde !== firmes.desde) return undefined;
  const van = casos.valores.map((_, k) => k).filter((k) => { const dia = sumaDias(casos.desde, k * casos.dias); return dia >= tramo.desde && dia <= tramo.hasta; });
  const suma = (s) => (van.every((k) => Number.isFinite(s.valores[k])) ? van.reduce((a, k) => a + s.valores[k], 0) : NaN);
  const son = suma(firmes);
  return van.length && suma(casos) === valor && sePublica(valor, son) ? [{ valor }, { valor: son }] : undefined;
}
/** {firmes, probables} del número que se muestra, o ``null``: solo si las dos lecturas son del mismo corte y juntas dan ese número. Así nunca acompañan al total de otros días. */
export function tiposDe(id, lista, valor, tramo = null) {
  if (!EN_TARJETA.has(id)) return null;
  const [par = deSemanas(id, lista, valor, tramo)] = PARES.map((dos) => dos.map((f) => delPais(lista, `${id}-${f}`))).filter(([total, suyos]) => total && suyos && total.valor === valor && total.datosHasta === suyos.datosHasta && sePublica(total.valor, suyos.valor));
  if (!par) return null;
  const firmes = par[1].valor, pct = Math.round(1000 * firmes / valor) / 10; // el otro, por resta: juntos dan 100
  return { firmes, probables: valor - firmes, pct, resto: Math.round(1000 - 10 * pct) / 10 };
}
/** Los fallecidos desde noviembre hasta el corte, con los de la semana en curso; ``null`` si su sala no los da. */
export function muertesAHoy(id, lista) {
  const i = delPais(lista, `${id}-a-hoy-muertes`);
  return i ? { valor: i.valor, hora: i.datosHasta, hasta: hastaEl(i) } : null;
}
/** Confirmados y probables, al abrir el número; vacío si su fuente no los separa. */
export function detalleTipos(x, filas) {
  const son = x.boletin && renglones(x, deSalud(filas));
  return son ? html`<h3>Confirmados y probables</h3><div class="tb-corre-x"><table class="tb-tabla tb-variacion"><thead><tr><th scope="col">Cuándo</th><th scope="col">Confirmados</th><th scope="col">Probables</th><th scope="col">Total</th></tr></thead><tbody>${son}</tbody></table></div><p class="tb-nota">${NOTA}</p>` : '';
}
