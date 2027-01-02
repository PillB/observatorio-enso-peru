// K25: la cadena de El Niño a la gente, con cifras publicadas por otros: lo que esperan para 2027 al lado de lo mismo, medido otra vez que pasó.
import { DE_CIEN } from './arrastre-modelo.js';
import { CAUSA, conFuente, dentro, enLima, enlaceWeb, escrito, esFecha, exige, firmado, mismosNumeros, num, ordenados, unicos, valeHoy, yaPaso } from './reglas-base.js';

/** Con menos cajas que digan algo de 2027 ya no es una cadena, y no se muestra. Con más de catorce nadie la lee. */
export const MINIMO = 6;
const MAXIMO = 14, COLUMNAS = 5, DIGITO = /\d/u, MES = /^\d{4}-(0[1-9]|1[0-2])$/;
const deOtraVez = (c) => [c.antes, ...(c.otrosAntes ?? [])].filter(Boolean);
const deAhora = (c) => [c.esperado, ...(c.otrosEsperado ?? [])].filter(Boolean);

/** Quién y qué día: un pronóstico sin el día en que se dijo no se puede comparar con lo que pasó después. */
const esPronostico = (hoy) => (x) => num(x.valor) && escrito(x.cuando) && conFuente(x) && esFecha(x.fecha) && x.fecha <= hoy;
const esMedida = (x) => num(x.valor) && escrito(x.cuando, x.evento) && conFuente(x);
/** La enfermedad se calcula con mucho menos seguridad que lo demás, y lo que una sola persona calcula también: sin su rango se leería como segura. */
const pideRango = (c) => c.id === 'salud' || c.esperado.seguridad === 'baja';
/** El rango rodea su cifra, y la frase lo dice: la pantalla imprime la frase. */
const suRango = ({ dice, esperado: { valor, rango } }) => rango?.length === 2 && ordenados(rango) && dentro(valor, rango) && dice.includes(`entre ${rango[0]} y ${rango[1]}`);
/** «Más de 300» al lado de «más de 320» parece menos lluvia, y los dos son pisos: se imprime la frase y no las dos cifras. */
const dosPisos = (c) => Boolean(c.esperado.masDe && c.antes?.masDe);
/** Si dura lo que se espera y si dura más: solo compara dos números de quien calculó los dos. */
const suDuracion = (p, bien) => escrito(p.unidad, p.dice) && [p.central, p.siDuraMas].every((x) => x && bien(x)) && p.central.quien === p.siDuraMas.quien;
/** Lo mismo en soles, que suele ser de otra fuente: va dentro de lo que se espera para irse con él. Su frase trae esa cifra y ninguna otra, y dice quién la calculó. */
const SOLES = 'millones de soles', cifrasDe = (t) => (t.replace(/(\d)\s(?=\d)/gu, '$1').match(/\d+/gu) ?? []).map(Number), quienEs = (x) => x.quien.split(/ \(|, /u)[0];
const loDiceEnSoles = ({ valor, dice, quien }) => escrito(dice) && dice.includes(SOLES) && cifrasDe(dice).join() === `${Math.abs(valor)}` && dice.includes(quienEs({ quien }));
const suCosto = ({ valor, enSoles: s }, bien) => bien(s) && s.unidad === SOLES && Math.sign(s.valor) === Math.sign(valor) && loDiceEnSoles(s);

/** El otro año del mismo El Niño, de la misma fuente: con uno solo, el golpe parece de otro tamaño. Está en la frase y en la cita, con su año. */
const MILES = /(\d)[\s,](?=\d{3}(?!\d))/gu, junta = (t) => (t ?? '').replace(MILES, '$1');
const susNumeros = (t) => (junta(t).match(/\d+(?:[.,]\d+)?/gu) ?? []).map((n) => Number(n.replace(',', '.')));
/** Con la misma cifra o con la que redondea: de 100 quedan 64, y la frase dice 35,7 o 36. */
const cuantoCambia = ({ valor }, unidad) => Math.abs(unidad === DE_CIEN ? valor - 100 : valor);
const loDiceAhi = (x, unidad) => (t) => susNumeros(t).some((n) => [n, Math.round(n)].includes(cuantoCambia(x, unidad))) && t.includes(x.cuando);
const suOtroAno = ({ dice, unidad, esperado: { otroAno: x, valor, cuando, cita } }) => num(x.valor) && Math.sign(x.valor) === Math.sign(valor) && /^20\d\d$/.test(x.cuando) && x.cuando < cuando && [dice, cita].every(loDiceAhi(x, unidad));
/** Lo que otros calculan va en el rango de su año: el de la caja o el otro que trae. De uno que no trae, se sumaría al equivocado. */
const susAnos = ({ esperado: e, partes }) => [e.cuando, e.otroAno?.cuando, ...(partes ?? []).filter((p) => p.esperado).map((p) => `${p.ano}`)];
const deSuAno = (c) => (c.otrosEsperado ?? []).every((x) => susAnos(c).includes(x.cuando) && (x.cuando === c.esperado.cuando || loDiceAhi(x, c.unidad)(x.cita ?? '')));
/** «64 de cada 100» no puede ser menos que nada, y más del doble ya es otra cuenta. */
const DOBLE = 200, esNivel = (c, l) => c.unidad !== DE_CIEN || l.flatMap((x) => [x, x.otroAno].filter(Boolean)).every((x) => dentro(x.valor, [0, DOBLE]));

/** Las entradas del tubo de la economía se dibujan a escala: si no suman el total, el dibujo miente. Y el total de su año es la cifra de la caja. */
const ENTRADAS = ['campo', 'pesca', 'fabricas', 'hidrocarburos', 'otros'];
const suma = (p) => ENTRADAS.every((k) => num(p[k]) && p[k] >= 0) && Math.abs(ENTRADAS.reduce((s, k) => s + p[k], 0) - p.total) < 0.01;
const suTotal = (c) => (p) => [c.esperado, c.antes].every((x) => !x || x.cuando !== String(p.ano) || Math.abs(x.valor) === p.total);

function loEsperado(c, hoy, donde) {
  const bien = esPronostico(hoy);
  exige(deAhora(c).every(bien), 'K25', `${donde}: lo que se espera no dice cuánto, para cuándo, quién lo dijo o qué día`);
  exige(esFecha(c.esperado.vence?.fecha) && hoy <= c.esperado.vence.fecha, 'K25', `${donde}: lo que se espera ya venció, o no dice hasta cuándo vale`);
  exige(!pideRango(c) || suRango(c), 'K25', `${donde}: su cifra va sin su rango, o la frase no lo dice`);
  exige(!dosPisos(c) || c.soloFrase === true, 'K25', `${donde} compara dos «más de»`);
  exige(!c.esperado.enSoles || suCosto(c.esperado, bien), 'K25', `${donde}: lo que cuesta en soles no dice cuánto, quién lo calculó o qué día, o su frase dice otra cosa`);
  exige(!c.esperado.otroAno || suOtroAno(c), 'K25', `${donde}: la cifra del otro año no es menor que el suyo, no va para el mismo lado o no está en su frase y en su cita`);
  exige(deSuAno(c), 'K25', `${donde}: lo que otros calculan es de un año que la caja no trae, o su cita no lo dice`);
  exige(!c.porDuracion || suDuracion(c.porDuracion, bien), 'K25', `${donde}: lo que pasa si dura más no sale de quien calculó lo otro`);
}
/** Lo que se dijo para 2027 se va entero al vencer: una fecha de vuelta o una segunda opinión sin la cifra no se entienden. */
const sinSobras = (c) => !c.otrosEsperado && !c.vuelve && !c.porDuracion && !(c.partes ?? []).some((p) => p.esperado);

/** «El país crece, pero menos que sin El Niño» solo vale si crece, con lo que se espera de un año que la caja trae y de quien lo calculó. Sus cifras son ese año y ese total. */
const enDecimal = (v) => String(v).replace('.', ',');
const suContraste = ({ ultimo: { valor, sinElNino: t }, esperado: e, partes }) => valor > 0 && Boolean(e) && escrito(t) && t.includes(quienEs(e)) && (partes ?? []).some((p) => p.esperado && t.match(/\d+(?:,\d+)?/gu)?.join(' ') === `${p.ano} ${enDecimal(p.total)}`);

/** Lo último medido trae su propia unidad: no va en la misma escala que lo que se espera. */
function loUltimo(c, hoy, donde) {
  const u = c.ultimo;
  exige(num(u.valor) && escrito(u.unidad, u.que, u.quien) && MES.test(u.mes) && u.mes < hoy.slice(0, 7) && enlaceWeb(u.url), 'K25', `${donde}: lo último medido no dice cuánto, de qué mes o quién lo mide`);
  exige(esFecha(u.vence) && hoy <= u.vence, 'K25', `${donde}: lo último medido ya venció`);
  exige(u.sinElNino === undefined || suContraste(c), 'K25', `${donde}: dice que crece menos, y no crece o esa cifra no es la que se espera`);
}

/** Lo que pasó cada vez que se juntó lo mismo que ahora: cuántas veces fueron y de cuánto a cuánto, contado de sus casos. Con la próxima ya no son esas, y por eso vence. */
const VECES = ['dos', 'tres', 'cuatro', 'cinco', 'seis', 'siete', 'ocho', 'nueve', 'diez'], MEDIO_ANO = 184;
const sonCasos = (casos, hoy) => Array.isArray(casos) && casos.every((x) => num(x.valor) && escrito(x.cuando) && yaPaso(x.cuando, hoy)) && unicos(casos.map((x) => x.cuando));
function suCuenta({ dice, unidad, casos }) {
  const v = casos.map((x) => x.valor), [de, a] = [Math.min(...v), Math.max(...v)], cien = [de, a, 100].map((valor) => ({ valor, unidad }));
  return dice.includes(`las ${VECES[v.length - 2]} veces`) && dice.includes(`de ${de} a ${a} ${unidad}`) && mismosNumeros({ dice, cifras: cien });
}
function lasVeces({ otrasVeces: x }, hoy, donde) {
  exige(escrito(x.dice, x.unidad) && yaPaso(x.dice, hoy) && sonCasos(x.casos, hoy) && suCuenta(x), 'K25', `${donde}: lo que pasó las otras veces no es lo que dan sus casos, o habla de lo que viene`);
  exige(x.fuentes?.length > 0 && x.fuentes.every(conFuente), 'K25', `${donde}: lo que pasó las otras veces no dice de dónde sale`);
  exige(valeHoy(x.vence, hoy, MEDIO_ANO), 'K25', `${donde}: lo que pasó las otras veces ya venció, vale por más de medio año, o no dice hasta cuándo vale`);
}

const SI_LO_TRAE = { otrasVeces: lasVeces, ultimo: loUltimo };
function caja(c, hoy) {
  const donde = `la caja «${c.id}»`, cifras = [...deAhora(c), ...deOtraVez(c)];
  exige(escrito(c.nombre, c.dice) && Number.isInteger(c.columna) && dentro(c.columna, [0, COLUMNAS - 1]), 'K25', `${donde} no trae nombre, frase o columna`);
  exige(c.afuera === true || cifras.length > 0, 'K25', `${donde} no trae ninguna cifra`);
  exige(cifras.every((x) => escrito(x.unidad) && x.unidad === c.unidad), 'K25', `${donde}: sus cifras no están todas en la misma unidad`);
  exige(esNivel(c, cifras), 'K25', `${donde}: «${c.unidad}» no puede ser menos de 0 ni más de ${DOBLE}`);
  exige(deOtraVez(c).every(esMedida), 'K25', `${donde}: lo de otra vez no dice cuánto, cuándo o quién lo midió`);
  exige(c.fuentes?.length > 0 && c.fuentes.every((f) => escrito(f.quien) && enlaceWeb(f.url)), 'K25', `${donde} no dice de dónde salen las cifras de su frase`);
  exige((c.vuelve ?? []).every((v) => conFuente(v) && escrito(v.dice) && MES.test(v.desde)), 'K25', `${donde} dice cuándo se recupera y no quién lo dijo`);
  exige((c.partes ?? []).every((p) => suma(p) && suTotal(c)(p)), 'K25', `${donde}: sus partes no suman el total de ese año`);
  Object.entries(SI_LO_TRAE).filter(([k]) => c[k]).forEach(([, revisa]) => revisa(c, hoy, donde));
  if (c.esperado) loEsperado(c, hoy, donde);
  else exige(sinSobras(c), 'K25', `${donde} ya no dice cuánto se espera, y le quedó algo de 2027`);
}

/** Cómo se sabe cada paso, y qué le toca decir. Lo contado una vez dice cuándo; lo que alguien dice sin contarlo empieza por «Según»; lo que solo va junto no cuenta
 *  una causa; y ``cuenta`` es la suma o la definición de quien publica la cifra. */
const SEGUN = /^Según /u;
const CLASES = {
  medido: (f) => escrito(f.cuando) && !SEGUN.test(f.texto),
  estudio: (f) => !f.cuando && !SEGUN.test(f.texto),
  cuenta: (f) => !f.cuando && !SEGUN.test(f.texto),
  'lo dice': (f) => SEGUN.test(f.texto),
  'van juntos': (f) => !f.cuando && !SEGUN.test(f.texto) && !CAUSA.test(f.texto),
};
/** Un paso puede salir de dos cajas a la vez: el estudio del dengue no separa la lluvia del calor. */
const salen = (f) => [f.de].flat();

function flecha(f, cajas) {
  const donde = `la flecha de «${salen(f).join(' y ')}» a «${f.a}»`, [llega, ...vienen] = [f.a, ...salen(f)].map((id) => cajas.get(id));
  exige(Boolean(llega) && vienen.length > 0 && vienen.every(Boolean) && !vienen.includes(llega), 'K25', `${donde} sale de una caja que no está, llega a una que no está o vuelve a la misma`);
  exige(vienen.every((c) => c.columna <= llega.columna) && !llega.afuera, 'K25', `${donde} va hacia atrás, o entra a lo que viene de afuera`);
  exige(escrito(f.texto) && conFuente(f), 'K25', `${donde} no dice de dónde sale`);
  exige(Object.hasOwn(CLASES, f.clase) && CLASES[f.clase](f), 'K25', `${donde} se presenta como algo que no es: «${f.texto}» va como «${f.clase}»`);
  exige(!DIGITO.test(f.texto), 'K25', `${donde} trae una cifra, que vence y la flecha no: «${f.texto}»`);
}

export function arrastre(x, doc) {
  const donde = 'la cadena de El Niño', hoy = enLima(doc.generado), cajas = new Map((x.cajas ?? []).map((c) => [c.id, c]));
  exige(firmado(x) && escrito(x.quienes) && x.columnas?.length === COLUMNAS, 'K25', `${donde} no dice quién la revisó aparte, de quiénes son las cifras o cómo se llaman sus cinco columnas`);
  exige(cajas.size === x.cajas.length && dentro(x.cajas.length, [MINIMO, MAXIMO]), 'K25', `${donde} repite una caja, o no trae de ${MINIMO} a ${MAXIMO}`);
  x.cajas.forEach((c) => caja(c, hoy));
  exige(x.cajas.filter((c) => c.esperado).length >= MINIMO, 'K25', `${donde}: quedan menos de ${MINIMO} cajas que digan qué se espera`);
  exige(unicos(x.flechas.flatMap((f) => salen(f).map((de) => `${de}>${f.a}`))), 'K25', `${donde} trae dos veces la misma flecha`);
  x.flechas.forEach((f) => flecha(f, cajas));
  exige(x.cajas.every((c) => c.columna === 0 || c.afuera || x.flechas.some((f) => f.a === c.id)), 'K25', `${donde}: a una caja no llega ninguna flecha`);
}
