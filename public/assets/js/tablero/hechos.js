// El titular de «Cómo amaneció» cuando ya pasó algo grande: qué, cuánto, dónde, quién lo dice y a qué hora. Un aviso dice lo que puede
// pasar; con 90 fallecidos, abrir con el aviso esconde la gravedad. Solo cuenta lo que una institución informó y sigue vigente.
import { fmtNumber } from '../lib/format.js';
import { cuando, turnoDe } from './tiempo.js';
import { lugaresDeVia, tramoDe } from './vias.js';

/** Desde cuánto un hecho abre la página. Son del Tablero y provisionales. */
export const DESDE = { fallecidos: 10, cierres: 3 };
const CABEN = 2;

const vivo = (i) => i.estado === 'vigente' && i.valor !== null;
const mayor = (lista) => lista.reduce((a, b) => (b.valor > (a?.valor ?? 0) ? b : a), null);

/** Los de un solo peligro, el que más tiene: sumar dos mínimos de listas que pueden repetir a la misma persona no da un número cierto. */
function fallecidos(lista, ahora) {
  const i = mayor(lista.filter((x) => /^fallecidos-(huaicos|lluvias)$/.test(x.familia) && x.ambito.codigo === 'PE' && vivo(x)));
  if (!i || i.valor < DESDE.fallecidos) return null;
  return { texto: `Al menos ${fmtNumber(i.valor)} fallecidos por ${i.familia.split('-')[1]}`, fuente: `COEN, ${cuando(i.datosHasta, ahora)}` };
}

/** Los registros de cierre de un departamento, si llegó la lista entera; si no, ``null``. */
function cierresDe(lista, i) {
  const suyos = lista.filter((x) => x.familia === 'tramo' && x.estado === 'vigente' && x.ambito.codigo.startsWith(i.ambito.codigo));
  return suyos.length === i.valor ? suyos : null;
}
/** El nombre de la vía, si todos los cierres son de la misma y su nombre dice algo a quien lee («PE-34A» no). */
function viaDe(cierres) {
  const vias = [...new Set(cierres.map((i) => tramoDe(i)?.via))];
  return vias.length === 1 && /^(Panamericana|Carretera|Interoce)/.test(vias[0]) ? vias[0] : null;
}

/** El departamento con más cierres. Cuenta lugares y no registros, que se superponen; sin la lista entera dice los registros. No dice
 * «aislado»: el reporte no sabe si queda otra ruta. */
function cerradas(lista, ahora) {
  const deptos = lista.filter((x) => x.familia === 'vias' && x.ambito.nivel === 'departamento' && vivo(x)).map((i) => {
    const cierres = cierresDe(lista, i);
    return { donde: i.ambito.nombre, hora: i.datosHasta, cierres, valor: cierres ? lugaresDeVia(cierres) : i.valor };
  });
  const d = mayor(deptos);
  if (!d || d.valor < DESDE.cierres) return null;
  return { texto: diceCierre(d), fuente: `MTC, ${turnoDe(d.hora)}` };
}
function diceCierre({ donde, valor, cierres }) {
  const via = cierres && viaDe(cierres), k = fmtNumber(valor);
  if (via) return `${via} cerrada en ${k} lugares de ${donde}`;
  return cierres ? `Vías nacionales cerradas en ${k} lugares de ${donde}` : `${k} cierres de vía nacional registrados en ${donde}`;
}

/** ``{ texto, fuentes: [] }`` con lo más grave que ya pasó, o ``null`` si nada llega al corte: entonces abre el aviso, como siempre. */
export function hechosGraves(filas, ahora) {
  const lista = filas.flatMap((f) => f.lista), hay = [fallecidos, cerradas].map((de) => de(lista, ahora)).filter(Boolean).slice(0, CABEN);
  return hay.length ? { texto: hay.map((h) => h.texto).join('. '), fuentes: hay.map((h) => h.fuente) } : null;
}
