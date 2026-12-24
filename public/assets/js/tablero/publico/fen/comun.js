// Lo que comparten la vista única, los temas y el mapa de la subpestaña «fen»: cifras, enlaces y vigencia de un dato.
import { html, safeUrl } from '../../../lib/dom.js';
import * as F from '../../../lib/format.js';

/** Días enteros entre dos fechas AAAA-MM-DD. */
export const dias = (desde, hasta) => Math.round((Date.parse(hasta) - Date.parse(desde)) / 864e5);

/** Días de un dato en la fecha en que se mira, y si ya pasó su plazo. Sin plazo (un archivo), nunca se atrasa. */
export function edad(i, hoy) {
  const n = dias(i.corte.slice(0, 10), hoy);
  return { n, atrasado: i.maxDias !== null && n > i.maxDias };
}

/** Estado de un indicador en la fecha en que se mira: [color de la etiqueta, texto]. */
export function estadoHoy(i, hoy) {
  if (i.estado === 'sin_dato') return ['na', 'Sin dato'];
  const { n, atrasado } = edad(i, hoy);
  return atrasado ? ['watch', `Atrasado: dato de hace ${n} ${n === 1 ? 'día' : 'días'}`] : ['ok', 'Vigente'];
}

export const numero = (v) => F.fmtNumber(v, Number.isInteger(v) ? 0 : String(v).split('.')[1].length);

/** Si no hay nada que mostrar. Un pronóstico en palabras (``texto``) no tiene cifra, y aun así es un dato. */
export const sinDato = (i) => i.valor === null && !i.texto;

/** Lo que dice un indicador: su cifra o, si la fuente no da un número, sus palabras. */
export const textoCifra = (i) => (sinDato(i) ? 'sin dato' : i.texto || numero(i.valor));

export const ext = (url, text) => (/^https?:/.test(url || '') ? html`<a href="${safeUrl(url)}" rel="noopener" target="_blank">${text}</a>` : text);
