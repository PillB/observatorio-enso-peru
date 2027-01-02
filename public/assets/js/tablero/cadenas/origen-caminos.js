// Los caminos de hoy: qué parte de lo que suele llegar de un alimento tiene una vía cortada entre su origen y Lima. Es una cuenta de dos listas que
// coinciden, la de los orígenes y la de los cortes: no dice que la carga dejó de llegar, y ninguna frase de aquí lo sugiere.
import { PROVINCIA } from '../lugares-peru.js';
import { lista, soles } from '../publico/alimentos-modelo.js';
import { fechaCorta, ms, DIA } from '../tiempo.js';
import { fmtNumber, MESES } from '../../lib/format.js';
import { contraSuDia, SALTO, salto } from './origen-modelo.js';
import { conArticulo, conMayuscula } from './origen-nombres.js';

/** Desde qué parte, en %, el aviso va arriba de todo y en el botón del alimento. Con menos sale en su tubo y en la leyenda: 4 % no es la noticia del día. */
export const GRAVE = 10;
const OTROS = 'otros';
/** «otros» junta orígenes con caminos distintos: viene sin cortes ni desvío. */
const cortado = (o) => (o.cortes ?? []).length > 0;
const num = (v) => typeof v === 'number', suma = (l, que) => l.reduce((s, o) => s + (o[que] ?? 0), 0);
/** Un cierre que les toca a dos orígenes es uno solo. */
const cierresDe = (origenes) => [...new Map(origenes.flatMap((o) => o.cortes).map((c) => [`${c.via} ${c.lugar} ${c.km ?? ''}`, c])).values()];

/** Un reporte de vías vale los días que dice su fuente: pasado eso, avisar «vía cortada» es mandar a mirar donde ya no es. */
const DIAS = 2;
export const vencido = (x, maxDias, ahora) => Boolean(x?.fecha) && (ahora - Date.parse(`${x.fecha}T05:00:00Z`)) / 864e5 > (maxDias ?? DIAS) + 1;

/** «Zarumilla (Tumbes)»: la fila y el tubo llevan el nombre del departamento, y sin él no se sabe cuál es. */
function conDepto({ lugar, nombre }, deptos) {
  const d = deptos.find((x) => x.lugar === lugar.slice(0, 2))?.nombre;
  return d && d !== nombre ? `${nombre} (${d === 'Lima' ? 'región Lima' : d})` : nombre;
}
/** Lo que tiene una vía cortada, o null si nada. ``suele`` es su parte en esta época y ``manda``, la de las cuatro últimas semanas: cuenta la mayor, ``parte``,
 *  porque quien cubre un hueco pesa más que otros años. Un origen sin ``ahora`` mandó muy poco para salir aparte: no suma ni se nombra entre los de ahora.
 *  ``sinOtra``: la parte que tampoco tiene otra ruta sin cortes. ``solia``: lo que suelen mandar en las mismas cuatro semanas que ``manda``, que es lo de la tabla; ``suele`` mira las semanas de
 *  alrededor del reporte y es lo que decide. En palabras va la de la tabla: dos cifras de «lo que suele» en una misma página no se entienden. De mayor a menor. */
export function cortadas(camino, deptos = []) {
  const son = (camino?.origenes ?? []).filter(cortado).map((o) => ({ ...o, nombre: conDepto(o, deptos) })), deHoy = son.filter((o) => num(o.ahora));
  if (!son.length) return null;
  const suele = suma(son, 'parte'), manda = deHoy.length ? suma(deHoy, 'ahora') : null, deAhora = manda > suele, peso = deAhora ? 'ahora' : 'parte';
  const origenes = [...son].sort((x, y) => (y[peso] ?? 0) - (x[peso] ?? 0));
  return { fecha: camino.fecha, origenes, nombres: (deAhora ? origenes.filter((o) => num(o.ahora)) : origenes).map((o) => o.nombre), suele, manda, deAhora, parte: deAhora ? manda : suele, solia: deHoy.some((o) => num(o.suele)) ? suma(deHoy, 'suele') : suele, sinOtra: suma(origenes.filter((o) => o.desvio !== 'abierto'), peso), cierres: cierresDe(origenes) };
}

/** El tubo de un origen: el de su provincia si está abierta, el de su departamento o, si no tiene, «Otros». */
function suToma(tomas, lugar) {
  const exacta = tomas.findIndex((x) => x.lugar === lugar), deptos = tomas.findIndex((x) => x.depto === lugar.slice(0, 2) && (x.resto || x.lugar === x.depto));
  return [exacta, deptos, tomas.findIndex((x) => x.lugar === OTROS)].find((k) => k >= 0);
}
/** Qué parte de cada toma, de 0 a 1, tiene hoy su vía cortada: eso es lo que cierra la compuerta. */
export function cierres(camino, tomas) {
  const van = tomas.map(() => ({ todo: 0, cerrado: 0 }));
  for (const o of (camino?.origenes ?? []).filter((x) => x.lugar !== OTROS)) {
    const x = van[suToma(tomas, o.lugar)];
    if (x) Object.assign(x, { todo: x.todo + o.parte, cerrado: x.cerrado + (cortado(o) ? o.parte : 0) });
  }
  return van.map(({ todo, cerrado }) => (todo ? cerrado / todo : 0));
}

// --- En palabras ----------------------------------------------------------------------------------------------------------

const CONOCIDA = { 'PE-1S': 'la Panamericana Sur', 'PE-1N': 'la Panamericana Norte', 'PE-22': 'la Carretera Central' };
export const laVia = (via) => CONOCIDA[via] ?? `la ${via}`;
/** Dónde: entre qué lugares, si el reporte lo dice; si no, en qué provincia empieza. De una que la página no conoce no se escribe el código. */
const enKm = ({ km, hasta }) => (!km ? '' : hasta && hasta !== km ? `del km ${km} al ${hasta}` : `en el km ${km}`);
const enLugar = ({ entre, lugar }) => entre || (PROVINCIA[lugar] ? `en ${PROVINCIA[lugar]}` : '');
const unCierre = (c) => [...(c.hasta ? [enLugar(c), enKm(c)] : [enKm(c), enLugar(c)]), `desde el ${fechaCorta(c.desde)}`, c.protesta === true && 'por una protesta'].filter(Boolean).join(', ');
/** «el 13 %»; lo que no llega a uno no se escribe como cero. */
export const elPorciento = (v) => (v < 1 ? 'menos del 1\u00a0%' : `el ${Math.round(v)}\u00a0%`);
/** «y con 3 tramos de paso restringido»: por horas, un carril o un desvío. No es un corte, y callarlo haría ver libre la otra ruta. */
function aMedias(origenes) {
  const n = Math.max(0, ...origenes.map((o) => o.desvioRestringido ?? 0));
  return n ? ` y con ${n === 1 ? 'un tramo' : `${n} tramos`} de paso restringido` : '';
}
/** El reporte anota cortes, no rutas abiertas: de una ruta sin cortes se dice eso y no que está abierta. Y sin otra en el mapa, «conocida»: puede haberla. */
function otraRuta({ origenes, parte, sinOtra }) {
  if (!sinOtra) return `Hay otra ruta, sin cortes en ese reporte${aMedias(origenes)}.`;
  if (sinOtra < parte) return `${conMayuscula(elPorciento(sinOtra))} no tiene otra ruta conocida sin cortes; el resto, sí.`;
  return origenes.every((o) => o.desvio === 'no-hay') ? 'Sin otra ruta conocida.' : 'Sin otra ruta conocida que no tenga cortes.';
}
/** «tres de cada cuatro» se entiende de una; lo que no cae cerca de una fracción así va en %. */
const FRACCIONES = [[10, 'una de cada diez'], [20, 'una de cada cinco'], [25, 'una de cada cuatro'], [33.3, 'una de cada tres'], [50, 'una de cada dos'], [66.7, 'dos de cada tres'], [75, 'tres de cada cuatro'], [80, 'cuatro de cada cinco'], [90, 'nueve de cada diez']];
const PEGADA = 1.5;
/** Con todo cortado la lista no cabe en un aviso: van los que más pesan y cuántos quedan. La lista entera está con la tabla. */
const NOMBRADOS = 3;
export const losQue = (l, n = NOMBRADOS) => (l.length <= n + 1 ? lista(l) : lista([...l.slice(0, n), `${l.length - n} provincias más`]));
/** «Arequipa mandó el 85 % de la cebolla que llegó a Lima en las últimas cuatro semanas»: quién es, cuánto pesa y de cuándo es la cuenta. */
export function deQuien({ parte, solia, nombres, deAhora }, alimento, viejo) {
  const uno = nombres.length === 1, esa = deAhora ? parte : solia, [, en] = FRACCIONES.find(([v]) => Math.abs(v - esa) <= PEGADA) ?? [], cuanto = `${en ? `${en} toneladas` : elPorciento(esa)} de ${conArticulo(alimento)}`.replace('de el ', 'del ');
  const hace = deAhora ? `${uno ? 'mandó' : 'mandaron'} ${cuanto} que llegó a Lima en las ${viejo ? `cuatro semanas al ${fechaCorta(viejo)}` : 'últimas cuatro semanas'}` : `${uno ? 'suele' : 'suelen'} mandar ${cuanto} que llega a Lima en esta época`;
  return `${losQue(nombres)} ${hace}`;
}
/** El aviso en sus partes: de quién depende y qué vía está cerrada, dónde, y si hay otra ruta. Dice cuánto manda ese lugar y qué está cerrado; no dice que haya
 *  dejado de llegar. ``viejo``: el reporte ya venció, y lo que decía se cuenta en pasado y con su
 *  fecha; trae la última semana con datos, que tampoco es ya «la última». */
export function aviso(x, alimento, viejo = '') {
  const [uno, ...mas] = x.cierres, dia = fechaCorta(x.fecha), reporte = `(MTC, ${dia}${viejo ? ', último reporte' : ''}).`, cuando = viejo ? `al ${dia} ` : '';
  const que = mas.length ? `${cuando}${viejo ? 'había' : 'hay'} vías cerradas en su camino` : `${cuando}${laVia(uno.via)} ${viejo ? 'estaba' : 'está'} cerrada`;
  const lugares = mas.length ? [...x.cierres.slice(0, x.cierres.length > 3 ? 2 : 3).map((c) => `${laVia(c.via)}, ${unCierre(c)}`), ...(mas.length > 2 ? [`y ${mas.length - 1} cierres más`] : [])].join('; ') : unCierre(uno);
  return { titulo: `${deQuien(x, alimento, viejo)}, y ${que}.`, donde: `${conMayuscula(lugares)} ${reporte}`, otra: otraRuta(x) };
}
/** Lo que entró después de la última semana, si ningún día bajó de lo que suele traer. Si alguno bajó, no se resume: van los días, uno por uno. */
export function sigueLlegando(sueltos, alimento) {
  const bien = sueltos?.length && sueltos.every((d) => ['igual', 'mas'].includes(contraSuDia(d)));
  return bien ? `Hasta el ${fechaCorta(sueltos.at(-1).fecha)} siguió llegando ${alimento.toLowerCase()}, no menos de lo normal para esos días.` : '';
}
const DIAS_LARGOS = ['domingo', 'lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado'];
/** Con cuántos días iguales de antes se compara un día suelto: ``IGUALES`` de ``documento.py``. */
const IGUALES = 'cinco';
/** Si el día de mercado anterior al primer corte ya había traído menos que esos días iguales, va al lado del aviso: juntos, el corte del 29 y el alza del 30 se leían como
 *  causa y efecto. Solo el hecho: cuánto sumó el corte no lo midió nadie. */
const elPrimero = (cierres) => cierres.map((c) => c.desde).sort()[0];
export function yaVenia({ cierres }, sueltos, alimento) {
  const corte = elPrimero(cierres), d = (sueltos ?? []).filter((x) => x.fecha < corte).at(-1);
  if (!d || contraSuDia(d) !== 'menos') return '';
  const cuantos = Math.round((ms(corte) - ms(d.fecha)) / DIA), dia = DIAS_LARGOS[new Date(ms(d.fecha)).getUTCDay()], fecha = `${Number(d.fecha.slice(8))} de ${MESES[Number(d.fecha.slice(5, 7)) - 1]}`;
  return `El ${dia} ${fecha}, ${cuantos === 1 ? 'un día' : `${cuantos} días`} antes del corte, ya llegó menos ${alimento.toLowerCase()}: ${fmtNumber(d.valor)}\u00a0t. En los ${IGUALES} ${dia.replace(/o$/, 'os')} anteriores llegaron de ${fmtNumber(d.desde)} a ${fmtNumber(d.hasta)}.`;
}
/** El aviso va arriba, en rojo, y el alza de golpe debajo: juntos, cuatro de cuatro leían que el corte la trajo. Si el día de mercado anterior al primer corte ya costaba lo que aquí se
 *  llama un salto, va el hecho, con las dos fechas. ``diario``: el precio de cada día, que puede ser de otra variedad; si no dice lo mismo que el titular, nada. */
export function yaHabiaSubido({ cierres }, precio = {}, diario = []) {
  const { reciente: r } = precio, corte = elPrimero(cierres), de = new Map(diario), [dia, v] = diario.filter(([f, x]) => f < corte && x !== null).at(-1) ?? [];
  const esLaMisma = r?.antes && [r, r.antes].every(({ fecha, valor }) => de.get(fecha) === valor), subio = esLaMisma && salto(precio) > 0 && dia > r.antes.fecha && v >= r.antes.valor * (1 + SALTO / 100);
  return subio ? `Antes del corte el precio ya había subido: el ${fechaCorta(dia)}, ${soles(v)} el kilo; el ${fechaCorta(r.antes.fecha)}, ${soles(r.antes.valor)}.` : '';
}
/** Lo que pasó antes y después del corte, y no lo deja leer como la causa: si siguió llegando o ya venía menos, y si el precio ya había subido. */
export const alLadoDelCorte = ({ cortes, nombre, nodo, precio, diario }) => [sigueLlegando(nodo.sueltos, nombre) || yaVenia(cortes, nodo.sueltos, nombre), yaHabiaSubido(cortes, precio, diario)].filter(Boolean).join(' ');
/** «mandó el 85 %; suele mandar el 76 %»: las dos partes, la de ahora y la de esta época. */
const sePesa = ({ solia, manda }, uno) => [manda === null ? '' : `${uno ? 'mandó' : 'mandaron'} ${elPorciento(manda)}`, `${uno ? 'suele' : 'suelen'} mandar ${elPorciento(solia)}`].filter(Boolean).join('; ');
/** En la leyenda, al lado del triángulo. Sin decir quién manda ese porcentaje, se leía como lo que estaba llegando. */
export function enLeyenda(x) {
  const uno = x.origenes.length === 1;
  return `${uno ? 'lugar' : 'lugares'} con una vía cortada en su camino, al ${fechaCorta(x.fecha)}: ${sePesa(x, uno)}`;
}
const DESVIO = { abierto: 'hay otra ruta, sin cortes en ese reporte', cortado: 'la otra ruta también tiene un corte', 'no-hay': 'sin otra ruta conocida' };
/** Cada origen con todos sus cierres, como los anota el reporte. */
export const porOrigen = (x) => x.origenes.map((o) => `${o.nombre} (${sePesa({ solia: o.suele ?? o.parte, manda: o.ahora ?? null }, true)}; ${DESVIO[o.desvio]}${aMedias([o])}): ${o.cortes.map((c) => `${c.via}, ${unCierre(c)}, ${c.que}`).join('; ')}.`);
