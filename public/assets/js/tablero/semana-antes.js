// La bandera de cada número: subió o bajó frente a hace una semana. Roja si empeora, verde si mejora, gris si está igual. Lo que solo se acumula compara lo que se sumó
// en la semana con lo de la anterior: un total nunca baja. Sin una lectura de hace una semana que mida lo mismo no hay bandera, y se dice por qué.
// REFERENCIA de diseño, no es para unir: docs/tablero/referencia-banderas.md.
import { fmtNumber } from '../lib/format.js';
import { fechaCorta, sumaDias } from './tiempo.js';

const DIAS = 7;
const suma = (l) => l.reduce((a, v) => a + v, 0);
const deTodas = (filas) => filas.flatMap((f) => f.lista);
const pais = (filas, familia) => deTodas(filas).find((i) => i.familia === familia && i.ambito.codigo === 'PE');
const tonoDe = (delta) => (delta > 0 ? 'peor' : delta < 0 ? 'mejor' : 'igual');
/** Una bandera. En todos los números que la llevan, subir es peor. */
const bandera = (delta, cifra, largo, unidad = ' %') => ({ tono: tonoDe(delta), delta, unidad, signo: delta > 0 ? '▲' : delta < 0 ? '▼' : '=', cifra, largo });
const sinLectura = (corto, largo) => ({ tono: 'no', delta: null, signo: '', cifra: '', corto, largo });
/** Siempre en porcentaje. De cero a cinco no lo hay: ahí van las dos cifras. Un cambio de menos de 1 % lleva su decimal. Si el número se movió, aunque sea poco, va en verde o rojo; en gris, solo si está igual. */
function porciento(ahora, antes, largo) {
  if (!antes) return ahora ? bandera(ahora, `de 0 a ${fmtNumber(ahora)}`, `${largo}. Desde cero no hay un porcentaje`, '') : bandera(0, '0 %', largo);
  const exacto = (ahora / antes - 1) * 100, chico = Math.abs(exacto) < 1, v = chico ? Math.round(exacto * 10) / 10 : Math.round(exacto);
  const minimo = exacto !== 0 && v === 0;
  return bandera(minimo ? exacto : v, minimo ? 'menos de 0,1 %' : `${fmtNumber(Math.abs(v), chico && v ? 1 : 0)} %`, largo);
}

/** Las dos últimas semanas completas de una serie semanal. */
function semanas(serie) {
  let k = serie ? serie.valores.length - serie.incompletos - 1 : 0;
  const sube = k > 0 && serie.incompletos > 1 && serie.valores[k + 1] > serie.valores[k]; // la que sigue ya terminó y todavía se completa: si ya pasó a la anterior, subió al menos eso
  if (sube) k += 1;
  const dia = (n) => sumaDias(serie.desde, n * serie.dias);
  return k > 0 && serie.valores[k - 1] > 0 ? { ahora: serie.valores[k], antes: serie.valores[k - 1], resto: sube ? '. Todavía puede subir más' : '', de: `del ${fechaCorta(dia(k))} al ${fechaCorta(sumaDias(dia(k), 6))}` } : null;
}
const SIN_SERIE = sinLectura('sin semana anterior', 'Falta una de las dos semanas que se comparan');
function dengue(_, filas) {
  const s = semanas(pais(filas, 'dengue-se')?.serie);
  return s ? porciento(s.ahora, s.antes, `Casos por semana: ${fmtNumber(s.ahora)} en la semana ${s.de}, y ${fmtNumber(s.antes)} en la anterior. El acumulado solo puede subir: por eso se compara lo que se sumó en cada semana${s.resto}`) : SIN_SERIE;
}
function muertesDengue(_, filas) {
  const s = semanas(pais(filas, 'dengue-muertes')?.serie);
  return s ? porciento(s.ahora, s.antes, `Fallecidos por semana: ${fmtNumber(s.ahora)} en la semana ${s.de}, y ${fmtNumber(s.antes)} en la anterior, con los que se investigan${s.resto}`) : SIN_SERIE;
}
/** Los hechos que empezaron en los últimos 7 días completos contra los 7 de antes, sin lo que una sola falla anotó muchas veces. */
const hechos = (familia, que, ojo = '') => (_, filas) => {
  const son = pais(filas, familia)?.acumula?.nuevos;
  if (!son || son.valores.length < 2 * DIAS) return SIN_SERIE;
  const hasta = son.valores.length - 1, dia = (n) => sumaDias(son.desde, n), valores = son.valores.map((v, n) => v - ((son.juntos || []).find((j) => j.dia === dia(n))?.cuantos || 0)), dos = valores.slice(-2 * DIAS);
  if (dos.some((v) => !Number.isFinite(v))) return SIN_SERIE;
  const antes = suma(dos.slice(0, DIAS)), ahora = suma(dos.slice(DIAS)), falla = (son.juntos || []).filter((j) => j.dia > dia(hasta - 2 * DIAS));
  return porciento(ahora, antes, `${que}: ${fmtNumber(ahora)} del ${fechaCorta(dia(hasta - DIAS + 1))} al ${fechaCorta(dia(hasta))}, y ${fmtNumber(antes)} en los 7 días de antes${falla.map((j) => `. No cuenta ${fmtNumber(j.cuantos)} registros de una sola falla del ${fechaCorta(j.dia)}`).join('')}${ojo}`);
};
/** Una cuenta de lugares contra la lectura de hace una semana, que hoy el documento no trae. En un periodo el número grande cuenta días, y no lugares: no se comparan. */
const lugares = (que) => (x, _, antes) => {
  if (x.tramo || !antes) return SIN_SERIE;
  return porciento(Number(String(x.grande).replace(/\D/g, '')), antes.valor, `${que} en rojo: ${x.grande} ahora y ${fmtNumber(antes.valor)} el ${antes.dia}`);
};
/** El dato ya es un porcentaje: la bandera dice cuánto cambió en proporción, y la nota, los puntos. */
const puntos = (n) => (Math.abs(n) < 0.05 ? 'sin cambio' : `${fmtNumber(Math.abs(n), 1)} puntos ${n < 0 ? 'menos' : 'más'}`);
const camas = ({ ahora, antes, donde, dia, diaAntes, nota, ojo = '' }) => ({ ...porciento(ahora, antes, `Camas ocupadas ${donde}: ${fmtNumber(ahora, 1)} % en el corte del ${dia} y ${fmtNumber(antes, 1)} % en el del ${diaAntes}, ${puntos(ahora - antes)}. La bandera es el cambio en proporción${ojo}`), nota });
/** Los cortes en curso contra los de hace una semana; en un periodo, los que empezaron. */
const NUEVOS = hechos('agua-cortes', 'Cortes de agua que empezaron');
function agua(x, filas) {
  const s = pais(filas, 'agua-cortes')?.serie, dia = s && sumaDias(s.desde, s.valores.length - DIAS), antes = s?.valores.at(-DIAS);
  if (x.tramo || !x.hay || !Number.isFinite(antes)) return NUEVOS(x, filas);
  return porciento(Number(x.grande), antes, `Cortes de agua en curso: ${x.grande} ahora y ${fmtNumber(antes)} el ${fechaCorta(dia)}`);
}
const DE = {
  dengue,
  agua,
  luz: hechos('luz-cortes', 'Registros de cortes de luz', '. Las empresas registran tarde: los últimos días pueden subir'),
  lluvia: lugares('Provincias con aviso de lluvia'), rios: lugares('Estaciones de río'),
};
const FALLECIDOS = new Set(['dengue']);
/** ``antes``: las lecturas de hace una semana que el documento no trae: id → {valor, dia}, {ahora, antes, donde}, {ahora, antes, largo} o {corto, motivo}. */
function banderaDe(x, filas, antes) {
  const suyo = antes[x.id];
  if (DE[x.id]) return DE[x.id](x, filas, suyo);
  if (!suyo) return null;
  if (suyo.motivo) return sinLectura(suyo.corto, suyo.motivo);
  return suyo.largo ? { ...porciento(suyo.ahora, suyo.antes, suyo.largo), nota: suyo.nota } : camas(suyo);
}
export function conBandera(x, filas, antes = {}) {
  if (x.elegido || !x.hay) return x;
  const suya = banderaDe(x, filas, antes), otra = FALLECIDOS.has(x.id) ? muertesDengue(x, filas) : antes[`${x.id}-otra`] ? banderaDe({ id: `${x.id}-otra` }, filas, antes) : null;
  if (!suya) return x;
  return { ...x, bandera: suya, banderaOtra: otra, cambio: suya.delta === null ? null : { delta: suya.delta, unidad: suya.unidad, frente: 'hace una semana', subirEsPeor: true } };
}
