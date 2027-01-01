// K17: cuánto costará comer lo básico en cada departamento, las próximas cuatro semanas contra las cuatro que terminaron.
//
// Lo que esto no sabe: qué departamento pasará de 10 %. Se probó en 2022 y 2023, y ningún modelo acertó más que decir siempre la frecuencia de antes. Por eso un
// renglón que traiga una probabilidad no pasa, y la frase da siempre el rango y nunca «subirá» (docs/tablero/cadenas/pronostico-canasta.md).
import { dias, dentro, enLima, esFecha, exige, firmado, num, ordenados } from './reglas-base.js';
import { MEJORA, ORIGENES, SOLO } from './reglas-pronosticos.js';

const BANDAS = ['p05', 'p10', 'p25', 'p50', 'p75', 'p90', 'p95'], CAMPOS = ['departamento', 'nombre', 'modelo', 'clase', 'desde', 'hasta', 'vale', 'cambio', 'acierto', 'publicable', 'motivo', 'firma'];
/** Cuatro semanas, de lunes a domingo. Y hasta el martes que sigue: a más tardar ese día hay otro. */
const CUATRO = 27, HASTA_EL_MARTES = 8, LUNES = 1;
const ordenada = (c) => c && Object.keys(c).join() === BANDAS.join() && ordenados(BANDAS.map((k) => c[k]));
const enSusSemanas = (b) => [b.desde, b.hasta, b.vale].every(esFecha) && new Date(b.desde).getUTCDay() === LUNES && dias(b.desde, b.hasta) === CUATRO && dias(b.desde, b.vale) === HASTA_EL_MARTES;
const gana = (a) => a.mejora >= MEJORA && a.li95 > 0;
const paso = ({ acierto: a, clase }) => a?.origenes >= ORIGENES && num(a.cobertura80) && dentro(a.cobertura80, SOLO) && (clase === 'simple' || (clase === 'modelo' && gana(a)));
export function basico(b, doc) {
  const donde = `lo básico de «${b.departamento}»`, hoy = enLima(doc.generado);
  const sobran = Object.keys(b).filter((k) => !CAMPOS.includes(k));
  exige(sobran.length === 0, 'K17', `${donde} trae ${sobran.join(', ')}: aquí solo va el rango. Pasar de un corte no se sabe anunciar`);
  exige(/^\d{2}$/.test(b.departamento) && b.nombre && b.modelo && enSusSemanas(b), 'K17', `${donde} no dice de quién es, o no compara cuatro semanas enteras desde un lunes`);
  exige(b.desde <= hoy && hoy <= b.vale, 'K17', `${donde} es del ${b.desde} y hoy es ${hoy}: ya no habla de las próximas cuatro semanas`);
  exige(b.publicable === false ? Boolean(b.motivo) : b.publicable === true, 'K17', `${donde} no dice si se puede publicar, o por qué no`);
  exige(ordenada(b.cambio) || (b.cambio === null && !b.publicable), 'K17', `${donde} trae sus rangos en desorden o incompletos`);
  exige(!b.publicable || (paso(b) && firmado(b)), 'K17', `${donde} se da por publicable sin haber ganado su prueba o sin firma`);
}

function deCuantoACuanto(de, a) {
  if (de >= 0) return `de ${de} a ${a} % más`;
  return a <= 0 ? `de ${-a} a ${-de} % menos` : `de ${-de} % menos a ${a} % más`;
}
/** La frase firmada por quien valida, solo de uno publicable: su rango de 8 de cada 10. Sin decimales: el rango mide más de siete puntos. */
export function costaria({ nombre, cambio }) {
  const [de, a] = [cambio.p10, cambio.p90].map(Math.round);
  return `En ${nombre === 'Callao' ? 'el Callao' : nombre}, comer lo básico costaría ${deCuantoACuanto(de, a)} en las próximas cuatro semanas que en las cuatro que terminaron.`;
}
