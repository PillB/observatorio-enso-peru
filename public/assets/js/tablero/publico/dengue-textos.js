// Lo que dicen la página de dengue y su línea en «Lo que viene»: fechas, conteos y si la lista todavía sirve. Sin página.
import { DIA, diaLima, fechaCorta, sumaDias } from '../tiempo.js';

/** Días sin un corte nuevo desde los que la lista deja de servir para decidir. */
export const VIEJA = 10;

/** «7 500» con un espacio que no se parte entre dos renglones. */
export const miles = (n) => String(Math.round(n)).replace(/\B(?=(\d{3})+$)/g, '\u00a0');

/** Lo mismo para los números de un texto que ya viene escrito en el documento: «41 000», «13 %». */
export const junto = (texto) => texto.replace(/(\d) (?=\d{3}\b|%)/g, '$1\u00a0');

/** Una suma con casillas tapadas de 1 a 4 es un mínimo: «12 o más». Si todas lo estaban, solo se sabe que hubo alguno. */
export const conteo = ({ casos, oMas }) => (oMas ? `${miles(Math.max(1, casos))} o más` : miles(casos));

export const entre = ([a, b]) => `entre ${miles(a)} y ${miles(b)}`;

export const tramo = (p) => `del ${fechaCorta(p.desde)} al ${fechaCorta(p.hasta)}`;

/** Las cuatro semanas que terminan con ``semana``, la última cerrada: las que cuentan «ultimas4» y «estimado4». */
export const ventana = (semana) => ({ desde: sumaDias(semana.hasta, -27), hasta: semana.hasta });

/** Casos esperados por cada 100 000 habitantes, con dos cifras: lo esperado tampoco trae más. */
export const tasa = (f) => Number(((1e5 * f.esperado) / f.contexto.poblacion).toPrecision(2));

const dias = (desde, hasta) => Math.round((Date.parse(hasta) - Date.parse(desde)) / DIA);

/** Por qué la lista ya no sirve para decidir hoy, o null si sirve. */
export function caduca(doc, ahora) {
  const hoy = diaLima(ahora), n = dias(doc.corte, hoy);
  if (hoy > doc.periodo.hasta) return `Esta lista era para las semanas ${tramo(doc.periodo)}, que ya pasaron.`;
  return n > VIEJA ? `Los casos son del ${fechaCorta(doc.corte)}, hace ${n} días: la lista no se ha podido actualizar.` : null;
}

/** «de cada 100» redondeado; null se queda en null, para que nadie lea un cero donde no hay dato. */
export const cien = (x) => (x === null || x === undefined ? null : Math.round(100 * x));

/** «69 %», o qué decir si no hay dato. */
export const parte = (x, sinDato = 'Sin dato') => (cien(x) === null ? sinDato : `${cien(x)}\u00a0%`);

const decimal = (x) => (100 * x).toFixed(1).replace('-0.0', '0.0').replace('.', ',').replace('-', '\u2212');

/** Una diferencia entre dos partes con su intervalo: «2,1 puntos (entre 0,5 y 3,0)». */
export const puntos = ([d, a, b]) => `${decimal(d)} puntos (entre ${decimal(a)} y ${decimal(b)})`;

/** Cuánto menor es un error que otro, de su cociente con intervalo: «23 % menor (entre 14 y 32)». */
export const menor = ([d, a, b]) => `${100 - cien(d)}\u00a0% menor (entre ${100 - cien(b)} y ${100 - cien(a)})`;

/** «14 de cada 100 (entre 8 y 21)». */
export const deCien = ([d, a, b]) => `${cien(d)} de cada 100 (entre ${cien(a)} y ${cien(b)})`;

/** «2023, 2024 y 2026». */
export const enumera = (lista) => (lista.length < 2 ? lista.join('') : `${lista.slice(0, -1).join(', ')} y ${lista.at(-1)}`);
