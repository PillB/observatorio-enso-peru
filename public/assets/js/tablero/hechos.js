// Lo más grave que ya pasó, primero en la cinta y arriba en papel: qué, cuánto, dónde, quién lo dice y a qué hora. Un aviso dice lo que puede
// pasar; con 90 fallecidos, abrir con el aviso esconde la gravedad. Solo cuenta lo que una institución informó y sigue vigente.
import { fmtNumber } from '../lib/format.js';
import { leFaltan } from './cifras.js';
import { cuando, turnoDe } from './tiempo.js';
import { lugaresDeVia, seguros, tramoDe } from './vias.js';

/** Desde cuánto un hecho va primero. Son del Tablero y provisionales. */
export const DESDE = { fallecidos: 10, cierres: 3 };
const CABEN = 2;

const vivo = (i) => i.estado === 'vigente' && i.valor !== null;
const mayor = (lista) => lista.reduce((a, b) => (b.valor > (a?.valor ?? 0) ? b : a), null);

/** Los de un solo peligro, el que más tiene: sumar dos mínimos de listas que pueden repetir a la misma persona no da un número cierto. */
function fallecidos(lista, ahora) {
  const i = mayor(lista.filter((x) => /^fallecidos-(huaicos|lluvias)$/.test(x.familia) && x.ambito.codigo === 'PE' && vivo(x)));
  if (!i || i.valor < DESDE.fallecidos) return null;
  const desde = /desde el (\d\d\/\d\d)/.exec(i.nombre)?.[1];
  return { tema: i.dimension, emisor: 'COEN', hora: i.datosHasta, texto: `Al menos ${fmtNumber(i.valor)} fallecidos por ${i.familia.split('-')[1]}${desde ? ` desde el ${desde}` : ''}`, fuente: `COEN, ${leFaltan(i) && `${leFaltan(i)}; `}${desde ? `desde el ${desde}; ` : ''}${cuando(i.datosHasta, ahora)}` };
}

/** Los registros de cierre de un departamento, si llegó la lista entera; si no, ``null``. */
function cierresDe(lista, i) {
  const suyos = lista.filter((x) => x.familia === 'tramo' && x.estado === 'vigente' && x.ambito.codigo.startsWith(i.ambito.codigo));
  return suyos.length === i.valor ? suyos : null;
}
const PRINCIPAL = /^(Panamericana|Carretera|Interoce)/; // «PE-34A» no le dice nada a quien lee
/** Las vías principales cerradas de un departamento, cada una con sus lugares. */
function principales({ cierres, ...d }) {
  const viaDe = (i) => tramoDe(i)?.via || '', vias = [...new Set((cierres || []).map(viaDe))].filter((via) => PRINCIPAL.test(via));
  return vias.map((via) => { const suyos = cierres.filter((i) => viaDe(i) === via); return { ...d, via, cierres: suyos, valor: lugaresDeVia(suyos) }; });
}

/** Dónde hay más cierres. Primero, si llega al corte, una vía principal: une regiones, y cuatro rutas locales no pesan lo mismo (T345).
 * Cuenta lugares y no registros, que se superponen; sin la lista entera dice los registros. No dice «aislado»: el reporte no sabe si
 * queda otra ruta. */
function cerradas(lista, ahora) {
  const deptos = lista.filter((x) => x.familia === 'vias' && x.ambito.nivel === 'departamento' && vivo(x)).map((i) => {
    const cierres = cierresDe(lista, i);
    return { donde: i.ambito.nombre, hora: i.datosHasta, cierres, valor: cierres ? lugaresDeVia(cierres) : i.valor };
  });
  const d = [deptos.flatMap(principales), deptos].map(mayor).find((x) => x?.valor >= DESDE.cierres);
  return d ? { tema: 'transporte', emisor: 'MTC', hora: d.hora, texto: diceCierre(d), fuente: `MTC, ${turnoDe(d.hora)}` } : null;
}
function diceCierre({ donde, valor, cierres, via }) {
  const k = `${cierres && !seguros(cierres) ? 'al menos ' : ''}${fmtNumber(valor)}`;
  if (via) return `${via} cerrada en ${k} lugares de ${donde}`;
  return cierres ? `Vías nacionales cerradas en ${k} lugares de ${donde}` : `${k} cierres de vía nacional registrados en ${donde}`;
}

/** ``{ texto, fuentes: [], hechos: [] }`` con lo más grave que ya pasó, o ``null`` si nada llega al corte. ``texto``: todo junto, para el papel. */
export function hechosGraves(filas, ahora) {
  const lista = filas.flatMap((f) => f.lista), hay = [fallecidos, cerradas].map((de) => de(lista, ahora)).filter(Boolean).slice(0, CABEN);
  return hay.length ? { texto: hay.map((h) => h.texto).join('. '), fuentes: hay.map((h) => h.fuente), hechos: hay } : null;
}

/** Lo mismo como lo lleva la cinta: cada hecho con su tema, quién lo informa y su hora. Uno cuyo tema no está en las filas no se puede abrir, y no va. */
export function hechosEnCinta(graves, filas) {
  return (graves?.hechos || []).flatMap(({ tema, emisor, hora, texto }) => {
    const f = filas.find((x) => x.id === tema);
    return f ? [{ tema, titulo: f.titulo, tipoOrigen: 'oficial', emisor, texto, hora }] : [];
  });
}
