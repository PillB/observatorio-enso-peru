// Los caminos de hoy: qué parte de lo que suele llegar de un alimento tiene una vía cortada entre su origen y Lima. Es una cuenta de dos listas que
// coinciden, la de los orígenes y la de los cortes: no dice que la carga dejó de llegar, y ninguna frase de aquí lo sugiere.
import { PROVINCIA } from '../lugares-peru.js';
import { lista } from '../publico/alimentos-modelo.js';
import { fechaCorta } from '../tiempo.js';
import { contraSuDia } from './origen-modelo.js';
import { conArticulo } from './origen-nombres.js';

/** Desde qué parte, en %, el aviso va arriba de todo y en el botón del alimento. Con menos sale en su tubo y en la leyenda: 4 % no es la noticia del día. */
export const GRAVE = 10;
const OTROS = 'otros';
/** «otros» junta orígenes con caminos distintos: viene sin cortes ni desvío. */
const cortado = (o) => (o.cortes ?? []).length > 0;
const suma = (l) => l.reduce((s, o) => s + o.parte, 0);
/** Un cierre que les toca a dos orígenes es uno solo. */
const cierresDe = (origenes) => [...new Map(origenes.flatMap((o) => o.cortes).map((c) => [`${c.via} ${c.lugar} ${c.km ?? ''}`, c])).values()];

/** Un reporte de vías vale los días que dice su fuente: pasado eso, avisar «vía cortada» es mandar a mirar donde ya no es. */
const DIAS = 2;
export const vencido = (x, maxDias, ahora) => Boolean(x?.fecha) && (ahora - Date.parse(`${x.fecha}T05:00:00Z`)) / 864e5 > (maxDias ?? DIAS) + 1;

/** Lo que tiene una vía cortada, o null si nada. ``sinOtra``: la parte que tampoco tiene otra ruta sin cortes. De mayor a menor. */
export function cortadas(camino) {
  const origenes = (camino?.origenes ?? []).filter(cortado).sort((x, y) => y.parte - x.parte);
  return origenes.length ? { fecha: camino.fecha, origenes, parte: suma(origenes), sinOtra: suma(origenes.filter((o) => o.desvio !== 'abierto')), cierres: cierresDe(origenes) } : null;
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
const laVia = (via) => CONOCIDA[via] ?? `la ${via}`;
/** Dónde: entre qué lugares, si el reporte lo dice; si no, en qué provincia empieza. De una que la página no conoce no se escribe el código. */
const enKm = ({ km, hasta }) => (!km ? '' : hasta && hasta !== km ? `del km ${km} al ${hasta}` : `en el km ${km}`);
const enLugar = ({ entre, lugar }) => entre || (PROVINCIA[lugar] ? `en ${PROVINCIA[lugar]}` : '');
const unCierre = (c) => [...(c.hasta ? [enLugar(c), enKm(c)] : [enKm(c), enLugar(c)]), `desde el ${fechaCorta(c.desde)}`].filter(Boolean).join(', ');
export const enPorciento = (v) => (v < 1 ? 'menos de 1' : Math.round(v));
/** El reporte anota cortes, no rutas abiertas: de una ruta sin cortes se dice eso y no que está abierta. Y sin otra en el mapa, «conocida»: puede haberla. */
function otraRuta({ origenes, parte, sinOtra }) {
  if (!sinOtra) return 'Hay otra ruta, sin cortes en ese reporte.';
  if (sinOtra < parte) return `El ${enPorciento(sinOtra)}\u00a0% no tiene otra ruta conocida sin cortes; el resto, sí.`;
  return origenes.every((o) => o.desvio === 'no-hay') ? 'Sin otra ruta conocida.' : 'Sin otra ruta conocida que no tenga cortes.';
}
/** «Tres de cada cuatro» se entiende de una; lo que no cae cerca de una fracción así va en %. */
const FRACCIONES = [[10, 'Una de cada diez'], [20, 'Una de cada cinco'], [25, 'Una de cada cuatro'], [33.3, 'Una de cada tres'], [50, 'Una de cada dos'], [66.7, 'Dos de cada tres'], [75, 'Tres de cada cuatro'], [80, 'Cuatro de cada cinco'], [90, 'Nueve de cada diez']];
const PEGADA = 1.5;
const del = (alimento) => `de ${conArticulo(alimento)}`.replace(/^de el /, 'del ');
/** Con todo cortado la lista no cabe en un aviso: van los que más pesan y cuántos quedan. La lista entera está con la tabla. */
const NOMBRADOS = 3;
const conResto = (l, n, resto) => (l.length <= n + 1 ? lista(l) : lista([...l.slice(0, n), `${l.length - n} ${resto}`]));
function deQuien({ parte, origenes }, alimento) {
  const de = conResto(origenes.map((o) => o.nombre), NOMBRADOS, 'provincias más'), [, en] = FRACCIONES.find(([v]) => Math.abs(v - parte) <= PEGADA) ?? [];
  return en ? `${en} toneladas de ${alimento.toLowerCase()} que llegan a Lima en esta época ${en.startsWith('Una') ? 'sale' : 'salen'} de ${de}` : `El ${Math.round(parte)}\u00a0% ${del(alimento)} que llega a Lima en esta época sale de ${de}`;
}
/** El aviso en sus tres partes: de quién depende y qué vía está cerrada, dónde, y si hay otra ruta. Dice de dónde suele venir y qué está cerrado; no dice que
 *  haya dejado de llegar. */
export function aviso(x, alimento) {
  const [uno, ...mas] = x.cierres, reporte = `(MTC, ${fechaCorta(x.fecha)}).`;
  const que = mas.length ? 'hay vías cerradas en su camino:' : `${laVia(uno.via)} está cerrada`, lugares = mas.length ? `${conResto(x.cierres.map((c) => `${laVia(c.via)}, ${unCierre(c)}`), 2, 'cierres más')} ${reporte}` : `${unCierre(uno)} ${reporte}`;
  return [`${deQuien(x, alimento)}, y ${que}`, lugares, otraRuta(x)];
}
/** Lo que entró después de la última semana, si ningún día bajó de lo que suele traer. Si alguno bajó, no se resume: van los días, uno por uno. */
export function sigueLlegando(sueltos, alimento) {
  const bien = sueltos?.length && sueltos.every((d) => ['igual', 'mas'].includes(contraSuDia(d)));
  return bien ? `Hasta el ${fechaCorta(sueltos.at(-1).fecha)} siguió llegando ${alimento.toLowerCase()}, sin bajar de lo que suele variar.` : '';
}
const DESVIO = { abierto: 'hay otra ruta, sin cortes en ese reporte', cortado: 'la otra ruta también tiene un corte', 'no-hay': 'sin otra ruta conocida' };
/** Cada origen con todos sus cierres, como los anota el reporte. */
export const porOrigen = (x) => x.origenes.map((o) => `${o.nombre} (${enPorciento(o.parte)}\u00a0% de lo usual; ${DESVIO[o.desvio]}): ${o.cortes.map((c) => `${c.via}, ${unCierre(c)}, ${c.que}`).join('; ')}.`);
