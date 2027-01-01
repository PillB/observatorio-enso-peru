// K23: «qué alimentos van a costar más en el puesto esta semana». Cuándo un pronóstico puede llevar esa probabilidad al lado de lo usual, y a quién se nombra.
import { dias, enLima, exige, firmado, num } from './reglas-base.js';

/** Cuánto más, en %, y por cuántos puntos tiene que pasar de lo usual para que se nombre (docs/tablero/cadenas/pronostico-alza.md). Solo se examinó con esa regla. */
const CORTE = 5, MAS = 0.1, REGLA = 'junta+corrige', LUNES = 104, VECES = 1.5, CAMPOS = 'acierto,corte,destaca,firma,usual,vale';
/** El pronóstico se hace con lo sabido hasta el domingo y su alza vale hasta el martes de la semana que sigue: a más tardar ese día hay otra. */
const VALE = 9;
const aprobo = (a) => a?.lunes >= LUNES && a.casos > 0 && num(a.paso) && a.usual > 0 && a.paso >= VECES * a.usual;
const suPregunta = (p, doc) => doc.nodos.find((n) => n.id === p.nodo)?.grupo === 'consumo' && p.modelo === REGLA && !p.rangoAncho;
const bienNombrado = (a, dice) => num(dice) && num(a.usual) && a.usual >= 0 && a.usual <= 1 && a.destaca === (dice >= a.usual + MAS - 1e-9);

export function alza(p, doc) {
  if (p.alza === undefined) return;
  const donde = `la probabilidad de que suba «${p.nodo}»`, a = p.alza ?? {}, dice = p.semanas[0].pasa?.[CORTE], hoy = enLima(doc.generado);
  exige(Object.keys(a).sort().join() === CAMPOS && a.corte === CORTE, 'K23', `${donde} no trae ${CAMPOS}, o habla de otro corte`);
  exige(p.publicable && suPregunta(p, doc), 'K23', `${donde} va con un pronóstico que no se publica, o con uno distinto del que se examinó`);
  exige(firmado(a) && aprobo(a.acierto), 'K23', `${donde} no trae firma, o los nombrados no subieron ${VECES} veces lo usual en su examen`);
  exige(dias(p.corte, a.vale) === VALE && hoy <= a.vale, 'K23', `${donde} vale hasta el ${a.vale} y hoy es ${hoy}: ya no habla de esta semana`);
  exige(bienNombrado(a, dice), 'K23', `${donde} nombra a uno que no pasa de lo usual por ${100 * MAS} puntos, o calla a uno que sí`);
}
