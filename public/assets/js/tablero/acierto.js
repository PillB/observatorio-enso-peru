// Cuánto acierta el pronóstico de lluvia, en una frase. La usan «Indicadores» y quien muestre la probabilidad: así el número de
// una pantalla y el de otra salen de la misma cuenta (python/enso/tablero/verificacion.py).
import { comprobado } from './modelo2.js';

const FUERTE = 'lluvia24h>20mm';
const CERCA = '1-3';

const deAltas = ({ desde, ocurrio, dias }) => `Cuando dijo ${Math.round(desde * 100)} % o más de pasar de 20 mm, pasó en el pluviómetro ${Math.round(ocurrio * 100)} de cada 100 veces (${dias} días medidos)`;

/** ¿Lleva este documento la corrección de más de 20 mm? El robot la quita solo si deja de mejorar, y uno de antes no la trae. */
export const corregida = (doc) => (doc?.pronosticos || []).some((x) => (x.probabilidades || []).some((q) => typeof q.pModelo === 'number'));

/** ``medido``: si ya hay casos. ``texto``: la cifra de los días 1 a 3, que es con la que se decide; sin ella, por qué falta. */
export function acierto(doc) {
  const altas = (doc?.verificacion || []).find((v) => v.evento === FUERTE && v.tramo === CERCA)?.altas;
  if (altas) return { medido: true, texto: deAltas(altas) };
  return comprobado(doc) ? { medido: true, texto: 'Aún son pocos días para dar una cifra' } : { medido: false, texto: 'Falta la lluvia medida' };
}
