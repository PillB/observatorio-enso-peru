// Los feriados nacionales del Perú, con la misma lista que usa el robot (python/enso/tablero/ext_ritmo.py). Los días no laborables que el
// Gobierno agrega cada año no están.
import { sumaDias } from './tiempo.js';

export const FIJOS = ['01-01', '05-01', '06-07', '06-29', '07-23', '07-28', '07-29', '08-06', '08-30', '10-08', '11-01', '12-08', '12-09', '12-25'];

/** El domingo de Pascua (algoritmo gregoriano anónimo), «2027-03-28». */
function pascua(anio) {
  const e = Math.floor, a = anio % 19, b = e(anio / 100), c = anio % 100;
  const h = (19 * a + b - e(b / 4) - e((b - e((b + 8) / 25) + 1) / 3) + 15) % 30;
  const m = (((32 + 2 * (b % 4) + 2 * e(c / 4) - h - (c % 4)) % 7) + 7) % 7;
  const n = h + m - 7 * e((a + 11 * h + 22 * m) / 451) + 114;
  return `${anio}-${String(e(n / 31)).padStart(2, '0')}-${String((n % 31) + 1).padStart(2, '0')}`;
}

/** ¿Ese día («2026-12-25») es feriado nacional? Los fijos, y el jueves y el viernes santos. */
export const esFeriado = (dia) => FIJOS.includes(dia.slice(5)) || [-3, -2].some((n) => sumaDias(pascua(Number(dia.slice(0, 4))), n) === dia);
