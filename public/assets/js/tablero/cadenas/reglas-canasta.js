// K17: cuánto costará comer lo básico en cada departamento, las próximas cuatro semanas contra las cuatro que terminaron.
//
// Lo que esto no sabe: qué departamento pasará de 10 %. Se probó en 2022 y 2023, y ningún modelo acertó más que decir siempre la frecuencia de antes. Por eso un
// renglón que traiga una probabilidad no pasa, y la frase da siempre el rango y nunca «subirá» (docs/tablero/cadenas/pronostico-canasta.md).
import { dias, dentro, enLima, esFecha, exige, firmado, num, ordenados } from './reglas-base.js';
import { MEJORA, ORIGENES, SOLO } from './reglas-pronosticos.js';

const BANDAS = ['p05', 'p10', 'p25', 'p50', 'p75', 'p90', 'p95'], CAMPOS = ['departamento', 'nombre', 'modelo', 'clase', 'desde', 'hasta', 'vale', 'cambio', 'acierto', 'publicable', 'motivo', 'firma', 'yaCambio'], YA = ['desde', 'hasta', 'pct', 'usual'];
/** Cuatro semanas, de lunes a domingo. Y hasta el martes que sigue: a más tardar ese día hay otro. */
const CUATRO = 27, HASTA_EL_MARTES = 8, LUNES = 1;
const ordenada = (c) => c && Object.keys(c).join() === BANDAS.join() && ordenados(BANDAS.map((k) => c[k]));
const enSusSemanas = (b) => [b.desde, b.hasta, b.vale].every(esFecha) && new Date(b.desde).getUTCDay() === LUNES && dias(b.desde, b.hasta) === CUATRO && dias(b.desde, b.vale) === HASTA_EL_MARTES;
const gana = (a) => a.mejora >= MEJORA && a.li95 > 0;
const paso = ({ acierto: a, clase }) => a?.origenes >= ORIGENES && num(a.cobertura80) && dentro(a.cobertura80, SOLO) && (clase === 'simple' || (clase === 'modelo' && gana(a)));
/** De cuánto a cuánto, sin decimales: el rango de 8 de cada 10. Si queda todo de un lado del cero va el de 9 de cada 10, porque esas veces el primero contuvo 70 de cada 100 alzas y
 *  54 bajas. */
export function exacto(cambio) {
  const [de, a] = [cambio.p10, cambio.p90].map(Math.round);
  return de >= 0 || a <= 0 ? [cambio.p05, cambio.p95] : [cambio.p10, cambio.p90];
}
export const rango = (cambio) => exacto(cambio).map(Math.round);
/** Un rango más ancho que los que se pudieron probar, o todo de baja, no se publica: no se sabe si se cumple. */
const seFirmo = ({ cambio, acierto }) => cambio.p90 - cambio.p10 <= acierto.anchoMayor && rango(cambio)[1] > 0;
/** Lo que ya cambió, si viene: una cuenta de las cuatro semanas que terminan el día antes de que empiece el pronóstico. El que calla porque le faltan precios no la trae. */
const lasQueTerminaron = ({ desde, hasta }, lunes) => esFecha(desde) && esFecha(hasta) && dias(desde, hasta) === CUATRO && dias(hasta, lunes) === 1;
const yaPaso = ({ yaCambio: y, cambio, desde }) => y === undefined || (Boolean(cambio) && Object.keys(y ?? {}).filter((k) => k !== 'alimentos').join() === YA.join() && lasQueTerminaron(y, desde) && num(y.pct) && y.usual?.length === 2 && ordenados(y.usual));
/** Qué alimentos lo subieron más, si viene: de uno a tres, de más a menos, con los soles que agregó cada uno de cada 100. Solo donde subió más de lo usual. Si son menos de tres, ningún otro
 *  subió: juntos no pueden quedar por debajo de lo que subió todo. */
const NOMBRAN = 3, REDONDEO = 0.2;
const deMasAMenos = (l) => l.every((x, k) => Object.keys(x).join() === 'nombre,soles' && x.nombre && num(x.soles) && x.soles > 0 && (k === 0 || x.soles <= l[k - 1].soles));
const juntos = (l) => l.reduce((s, x) => s + x.soles, 0);
const loSubieron = ({ alimentos: l, pct, usual }) => Array.isArray(l) && l.length <= NOMBRAN && pct > usual[1] && deMasAMenos(l) && (l.length === NOMBRAN || juntos(l) >= pct - REDONDEO);
function publicado(b, donde) {
  exige(paso(b) && firmado(b), 'K17', `${donde} se da por publicable sin haber ganado su prueba o sin firma`);
  exige(seFirmo(b), 'K17', `${donde} se da por publicable con un rango más ancho que los que se probaron, o todo de baja`);
}
export function basico(b, doc) {
  const donde = `lo básico de «${b.departamento}»`, hoy = enLima(doc.generado);
  const sobran = Object.keys(b).filter((k) => !CAMPOS.includes(k));
  exige(sobran.length === 0, 'K17', `${donde} trae ${sobran.join(', ')}: aquí solo va el rango. Pasar de un corte no se sabe anunciar`);
  exige(/^\d{2}$/.test(b.departamento) && b.nombre && b.modelo && enSusSemanas(b), 'K17', `${donde} no dice de quién es, o no compara cuatro semanas enteras desde un lunes`);
  exige(b.desde <= hoy && hoy <= b.vale, 'K17', `${donde} es del ${b.desde} y hoy es ${hoy}: ya no habla de las próximas cuatro semanas`);
  // La pantalla escribe las fechas una sola vez, encima de cada columna.
  exige(b.desde === doc.basicos[0].desde, 'K17', `${donde} es del ${b.desde} y el primero de la lista, del ${doc.basicos[0].desde}: no hablan de las mismas semanas`);
  exige(b.publicable === false ? Boolean(b.motivo) : b.publicable === true, 'K17', `${donde} no dice si se puede publicar, o por qué no`);
  exige(ordenada(b.cambio) || (b.cambio === null && !b.publicable), 'K17', `${donde} trae sus rangos en desorden o incompletos`);
  exige(yaPaso(b), 'K17', `${donde} dice cuánto cambió ya sin las cuatro semanas que terminaron, sin lo usual o sin tener precios de ahora`);
  exige(!b.yaCambio?.alimentos || loSubieron(b.yaCambio), 'K17', `${donde} nombra los alimentos que más lo subieron sin orden, sin sus soles o donde no subió más de lo usual`);
  if (b.publicable) publicado(b, donde);
}

/** La frase firmada por quien valida, solo de uno publicable. */
export function costaria({ nombre, cambio }) {
  const [de, a] = rango(cambio);
  return `En ${nombre === 'Callao' ? 'el Callao' : nombre}, comer lo básico costaría de ${de < 0 ? `${-de} % menos` : de} a ${a} % más en las próximas cuatro semanas que en las cuatro que terminaron.`;
}
