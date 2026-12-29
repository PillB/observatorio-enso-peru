// El titular de «Cómo amaneció» cuando ya pasó algo grande: qué, cuánto, dónde, quién lo dice y a qué hora. Un aviso dice lo que puede
// pasar; con 90 fallecidos, abrir con el aviso esconde la gravedad. Solo cuenta lo que una institución informó y sigue vigente.
import { fmtNumber } from '../lib/format.js';
import { cuando, turnoDe } from './tiempo.js';

/** Desde cuánto un hecho abre la página. Son del Tablero y provisionales. */
export const DESDE = { fallecidos: 10, tramos: 3 };
const CABEN = 2;

const vivo = (i) => i.estado === 'vigente' && i.valor !== null;
const mayor = (lista) => lista.reduce((a, b) => (b.valor > (a?.valor ?? 0) ? b : a), null);

/** Los de un solo peligro, el que más tiene: sumar dos mínimos de listas que pueden repetir a la misma persona no da un número cierto. */
function fallecidos(lista, ahora) {
  const i = mayor(lista.filter((x) => /^fallecidos-(huaicos|lluvias)$/.test(x.familia) && x.ambito.codigo === 'PE' && vivo(x)));
  if (!i || i.valor < DESDE.fallecidos) return null;
  return { texto: `Al menos ${fmtNumber(i.valor)} fallecidos por ${i.familia.split('-')[1]}`, fuente: `COEN, ${cuando(i.datosHasta, ahora)}` };
}

/** El nombre de la vía, si todos los tramos cerrados del departamento son de la misma; si no, ``null``. */
function viaDe(lista, codigo, cuantos) {
  const suyos = lista.filter((i) => i.familia === 'tramo' && i.estado === 'vigente' && i.ambito.codigo.startsWith(codigo) && i.nombre.includes(', cerrada por '));
  const vias = new Set(suyos.map((i) => i.nombre.split(', km ')[0]));
  return suyos.length === cuantos && vias.size === 1 && /^Panamericana|^Carretera/.test([...vias][0]) ? [...vias][0] : null;
}

/** El departamento con más tramos cerrados. No dice «aislado»: el reporte no sabe si queda otra ruta. */
function cerradas(lista, ahora) {
  const i = mayor(lista.filter((x) => x.familia === 'vias' && x.ambito.nivel === 'departamento' && vivo(x)));
  if (!i || i.valor < DESDE.tramos) return null;
  const via = viaDe(lista, i.ambito.codigo, i.valor), cuantos = `${fmtNumber(i.valor)} tramos`, donde = i.ambito.nombre;
  return { texto: via ? `${via} cerrada en ${donde}, en ${cuantos}` : `${cuantos} de vía nacional cerrados en ${donde}`, fuente: `MTC, ${turnoDe(i.datosHasta)}` };
}

/** ``{ texto, fuentes: [] }`` con lo más grave que ya pasó, o ``null`` si nada llega al corte: entonces abre el aviso, como siempre. */
export function hechosGraves(filas, ahora) {
  const lista = filas.flatMap((f) => f.lista), hay = [fallecidos, cerradas].map((de) => de(lista, ahora)).filter(Boolean).slice(0, CABEN);
  return hay.length ? { texto: hay.map((h) => h.texto).join('. '), fuentes: hay.map((h) => h.fuente) } : null;
}
