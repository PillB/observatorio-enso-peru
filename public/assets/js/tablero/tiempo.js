// Horas y días del tablero, siempre en hora de Lima (UTC−5, sin horario de verano). ``ahora`` va en milisegundos.
import { MES_CORTO } from '../lib/format.js';

export const MES = MES_CORTO;

export const HORA = 3600e3;
export const DIA = 24 * HORA;
const LIMA = -5 * HORA;
const SEMANA = ['dom', 'lun', 'mar', 'mié', 'jue', 'vie', 'sáb'];

export const ms = (iso) => (iso ? Date.parse(iso) : NaN);

/** Horas transcurridas desde ``iso``; una hora del futuro (reloj corrido) cuenta como cero. */
export const horasDesde = (iso, ahora) => Math.max(0, (ahora - ms(iso)) / HORA);

/** Día de Lima («2027-01-04») de un instante. */
export const diaLima = (t) => new Date(t + LIMA).toISOString().slice(0, 10);

/** Fin del día de Lima ``dia``: el primer instante del siguiente. */
export const finDelDia = (dia) => ms(`${dia}T00:00:00Z`) - LIMA + DIA;

export const sumaDias = (dia, n) => new Date(ms(`${dia}T00:00:00Z`) + n * DIA).toISOString().slice(0, 10);

/** «07:00» en Lima. */
export const reloj = (iso) => new Date(ms(iso) + LIMA).toISOString().slice(11, 16);

/** «6 ene». */
export const fechaCorta = (dia) => `${Number(dia.slice(8, 10))} ${MES_CORTO[Number(dia.slice(5, 7)) - 1]}`;
/** «13–19 dic» o «1 nov–19 dic». */
const variosDias = ({ desde, hasta }) => (desde.slice(0, 7) === hasta.slice(0, 7) ? `${Number(desde.slice(8))}–${fechaCorta(hasta)}` : `${fechaCorta(desde)}–${fechaCorta(hasta)}`);
export const rangoDeDias = (t) => (t.desde === t.hasta ? fechaCorta(t.hasta) : variosDias(t));

/** Con su año si no es el de hoy: a fin de año «5 ene» podía ser la semana que viene o hace un año. */
export const fechaConAno = (dia, ahora) => `${fechaCorta(dia)}${dia.slice(0, 4) === diaLima(ahora).slice(0, 4) ? '' : ` ${dia.slice(0, 4)}`}`;

/** «mié 6». */
export const diaSemana = (dia) => `${SEMANA[new Date(`${dia}T00:00:00Z`).getUTCDay()]} ${Number(dia.slice(8, 10))}`;

/** La hora de un dato como se lee en la pantalla: «07:00» si es de hoy, «ayer 19:00» o «12 dic». */
export function cuando(iso, ahora) {
  if (!iso) return '—';
  const dia = diaLima(ms(iso));
  if (dia === diaLima(ahora)) return reloj(iso);
  return dia === diaLima(ahora - DIA) ? `ayer ${reloj(iso)}` : fechaCorta(dia);
}

/** Para «lo que ve es …»: «de las 07:00», «de ayer a las 19:00» o «del 12 dic». */
export function esDe(iso, ahora) {
  const dicho = cuando(iso, ahora);
  if (/^\d\d:/.test(dicho)) return `de las ${dicho}`;
  return dicho.startsWith('ayer') ? `de ayer a las ${reloj(iso)}` : `del ${dicho}`;
}

/** Igual, para un dato del que solo se sabe el día: el robot lo guarda como las 00:00 de Lima, y esa hora nadie la informó. */
export function cuandoFue(iso, ahora) {
  if (!iso || reloj(iso) !== '00:00') return cuando(iso, ahora);
  const dia = diaLima(ms(iso));
  if (dia === diaLima(ahora)) return 'hoy';
  return dia === diaLima(ahora - DIA) ? 'ayer' : fechaCorta(dia);
}

/** «hace 40 min», «hace 7 h», «hace 3 días». Se trunca: 12 h 59 min no son 13. */
export function hace(horas) {
  if (horas < 1) return `hace ${Math.floor(horas * 60)} min`;
  return horas < 48 ? `hace ${Math.floor(horas)} h` : `hace ${Math.floor(horas / 24)} días`;
}

/** «noche del 28 dic»: el reporte de vías da su día y su turno. El lector pone el mediodía para el de la noche, y las cero horas para el de la mañana. */
export function turnoDe(iso) {
  const t = Date.parse(iso);
  return `${reloj(iso) >= '12:00' ? 'noche' : 'mañana'} del ${fechaCorta(diaLima(t))}`;
}
