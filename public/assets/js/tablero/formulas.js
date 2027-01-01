// Los indicadores que cada persona arma con una fórmula ya hecha, como las medidas rápidas de Power BI o CONTAR.SI de Excel.
// Cada uno usa una sola medida, y así no mezcla temas, fuentes ni unidades. Funciones puras, sin HTML.
//
// Tres reglas que ninguna fórmula puede saltarse: el total del país es el que publica la fuente, nunca una suma de aquí; lo que
// falta se cuenta y se dice; y el resultado no lleva color, porque un nivel solo lo pone una institución.
import { DEP_NAMES } from '../lib/departamentos.js';
import { fmtNumber } from '../lib/format.js';
import { enSoles, mesDe, semanaDe, sonPocos, comoSeVe } from './cifras.js';
import { suelto } from './donde.js';
import { POBLACION, PROVINCIA } from './lugares-peru.js';
import { medidaDe, SACA } from './medidas.js';
import { CASOS_MINIMOS } from './modelo1.js';
import { conCuantos, alPais, cerrada, contraElAno, crecimiento, desdeInicio, hastaDe, quizasLlega, SEMANAS, serieDe, sinElPais, sumaSeries, TEMPORADA } from './serie.js';
import { cambioElegido, medidaSemanal } from './tendencia-indicador.js';
import { fechaCorta } from './tiempo.js';

const NIVELES = { 1: 'amarillo o más alto', 2: 'naranja o rojo', 3: 'rojo' };
/** Cuántos distritos listados bastan para contarlos: si el documento pesa de más, el robot los recorta (temas.js). */
const CASI = 0.95;
const CIEN_MIL = 1e5;

// --- Las fórmulas que hay ------------------------------------------------------------------------------------------------

const conLugar = (m) => Boolean(m.lugar);
const deTipo = (m, ...tipos) => conLugar(m) && tipos.includes(m.tipo);
const comparaAyer = (m) => m.tipo === 'conteo' && !m.boletin && !m.alMenos;
const seriePorLugar = (m) => conLugar(m) && m.serie === true; // de lo que se promedia (camas, cortes) ningún departamento llega al mínimo
const porHabitante = (m) => conLugar(m) && Boolean(m.habitantes);
/** Los que se eligen por departamento: una estación o un embalse no trae el suyo en el código. */
const DE_PUNTO = ['estacion', 'embalse'];

/** ``excel``: cómo se llama lo mismo ahí, para quien ya lo usa. ``vale``: con qué medidas tiene sentido. Sumar o promediar porcentajes
 * de lugares de distinto tamaño no lo tiene, y por eso no se ofrece: de ellos se da la mediana. ``condicion``: si pide un límite. ``elige``: si hay que
 * elegir departamentos: sin ellos sería el total del país, que ya está entre los listos. ``semanas``: si compara dos tramos de 1, 2 o 4 semanas
 * completas; ``serie``: si sale de la historia por semana (serie.js). */
export const FORMULAS = {
  contar: { titulo: 'Cuántos lugares cumplen algo', excel: 'CONTAR.SI', condicion: true, vale: conLugar },
  parte: { titulo: 'Qué porcentaje de los lugares cumple algo', excel: 'CONTAR.SI ÷ CONTAR', condicion: true, vale: (m) => conLugar(m) && !m.total && !m.alMenos },
  total: { titulo: 'Total de los departamentos que elija', excel: 'SUMAR.SI', elige: true, ojo: 'La suma puede no coincidir con el total del país: lo que abarca dos departamentos puede contarse en los dos, y lo que la fuente no asigna a uno solo queda fuera.', vale: (m) => deTipo(m, 'conteo') && m.lugar.id === 'departamento' },
  proporcion: { titulo: 'Qué porcentaje es del total', excel: 'A ÷ B', vale: (m) => Boolean(m.parte) },
  tasa: { titulo: 'Por cada 100 000 habitantes', excel: 'A ÷ B', vale: porHabitante },
  tasaMaxima: { titulo: 'Dónde hay más por habitante', excel: 'MAX', vale: porHabitante },
  crece: { titulo: 'Cuánto creció en 1, 2 o 4 semanas', excel: '(AHORA − ANTES) ÷ ANTES', serie: true, semanas: true, vale: (m) => Boolean(m.serie) },
  crecen: { titulo: 'En cuántos departamentos creció tanto', excel: 'CONTAR.SI', serie: true, semanas: true, condicion: true, vale: seriePorLugar },
  creceMas: { titulo: 'Dónde crece más', excel: 'MAX', serie: true, semanas: true, vale: seriePorLugar },
  anual: { titulo: 'Cambio contra el año pasado', excel: '(ESTE AÑO − EL PASADO) ÷ EL PASADO', serie: true, semanas: true, vale: (m) => Boolean(m.anual) },
  temporada: { titulo: 'Acumulado desde el 1 de noviembre', excel: 'SUMAR.SI', serie: true, vale: (m) => m.serie === true },
  maximo: { titulo: 'Lo más alto, y dónde', excel: 'MAX', vale: (m) => deTipo(m, 'conteo', 'porcentaje', 'tasa') },
  minimo: { titulo: 'Lo más bajo, y dónde', excel: 'MIN', vale: (m) => deTipo(m, 'porcentaje', 'tasa') },
  mediana: { titulo: 'El lugar del medio', excel: 'MEDIANA', vale: (m) => deTipo(m, 'porcentaje', 'tasa') },
  promedio: { titulo: 'Promedio por lugar', excel: 'PROMEDIO', vale: (m) => deTipo(m, 'conteo') && !m.alMenos },
  cambio: { titulo: 'Cambio desde ayer', excel: 'HOY − AYER', vale: (m) => m.pais && comparaAyer(m) && !m.saca },
};
export const formulasDe = (m) => Object.keys(FORMULAS).filter((id) => FORMULAS[id].vale(m));
/** ¿Se pueden elegir departamentos? El cambio se mide solo con el total del país. */
export const eligeDonde = (formula, m) => formula !== 'cambio' && conLugar(m) && !DE_PUNTO.includes(m.lugar.id);

// --- Revisar lo guardado ---------------------------------------------------------------------------------------------------

const MAXIMO = 1e9;
export const CUANTAS = 12;
/** De un mínimo se sabe que hay «5 o más», no que haya «5 o menos». */
export const opcionesDe = (m) => (m.alMenos ? ['min'] : ['min', 'max']);
/** Lo que se lee lleva un decimal: con más, «0,04 o más» se leería «0 o más». */
export const unDecimal = (v) => Math.abs(v * 10 - Math.round(v * 10)) < 1e-6;
/** «0 o más» lo cumplen todos, y una cantidad no baja de cero: ese límite no pregunta nada. */
const limiteDeCifra = (m, { formula, op, limite }) => typeof limite === 'number' && Math.abs(limite) <= MAXIMO && (m.signo || formula === 'crecen' || (op === 'min' ? limite > 0 : limite >= 0)) && unDecimal(limite);
const condicionVale = (f, m) => (m.tipo === 'nivel' ? f.op === 'min' && [1, 2, 3].includes(f.limite) : opcionesDe(m).includes(f.op) && limiteDeCifra(m, f));
const esDonde = (l) => Array.isArray(l) && l.every((c) => typeof c === 'string' && Object.hasOwn(DEP_NAMES, c)) && new Set(l).size === l.length;
const planDe = (x) => (typeof x?.formula === 'string' && Object.hasOwn(FORMULAS, x.formula) ? FORMULAS[x.formula] : null);

/** ¿Trae lo que su fórmula pide: un límite, unos departamentos? */
const completa = (plan, x, m) => (!plan.semanas || SEMANAS.includes(x.semanas)) && (!plan.condicion || condicionVale(x, m)) && (!plan.elige || x.donde.length > 0);

const sirve = (plan, m) => Boolean(m && plan?.vale(m));

/** Una fórmula guardada o recién armada, limpia; ``null`` si no se entiende o si esa cuenta no tiene sentido con esa medida. */
export function revisaFormula(x) {
  const m = medidaDe(x?.medida), plan = planDe(x);
  if (!sirve(plan, m) || typeof x.id !== 'string' || !/^f\d{1,12}$/.test(x.id) || !esDonde(x.donde)) return null;
  if (!completa(plan, x, m)) return null;
  const limpia = { id: x.id, formula: x.formula, medida: m.id, donde: eligeDonde(x.formula, m) ? [...x.donde].sort() : [] };
  return { ...limpia, ...(plan.semanas && { semanas: x.semanas }), ...(plan.condicion && { op: x.op, limite: x.limite }) };
}

// --- Leer los datos --------------------------------------------------------------------------------------------------------

/** Las filas parten lo reciente y lo antiguo; una cifra mensual cae en lo segundo y sigue siendo la última publicada. */
const DE_SALUD = ['salud', 'enfermedades']; // una enfermedad puede cambiar de fila, y su número no debe perderse por eso
/** Cada carga pregunta lo mismo cientos de veces. Se guarda por la lista que llega: con otro documento, son otras filas y se arma de nuevo. */
const YA = new WeakMap();
const juntas = (id, filas) => filas.filter((x) => (DE_SALUD.includes(id) ? DE_SALUD : [id]).includes(x.id)).flatMap((f) => [...f.lista, ...(f.antiguos || [])]);
function deFila(id, filas) {
  if (!YA.has(filas)) YA.set(filas, new Map());
  const de = YA.get(filas);
  if (!de.has(id)) de.set(id, juntas(id, filas));
  return de.get(id);
}
const delPais = (lista, familia, sitio = 'PE') => lista.find((i) => i.familia === familia && i.ambito.codigo === sitio) || null;
const deptosDe = (lista, familia) => lista.filter((i) => i.familia === familia && i.ambito.nivel === 'departamento');
const dep = (i) => i.ambito.codigo.slice(0, 2);
export const valorDe = (m, i) => (m.tipo === 'nivel' ? i.rango : m.saca ? SACA[m.saca](i) : i.valor);
const conDato = (m, lista, estado) => lista.filter((i) => i.estado === estado && valorDe(m, i) !== null);
const suma = (l) => l.reduce((a, b) => a + b, 0);
const SIN_FUENTE = 'No llegó su fuente';

/** Sin ningún aviso de lluvia no llegan provincias, sino los 25 departamentos sin aviso: ahí cada provincia está en cero, y no sin dato. */
function provinciasEnCalma(m, lista) {
  const deptos = deptosDe(lista, m.familia).filter((i) => i.estado === 'vigente');
  if (m.lugar.id !== 'provincia' || deptos.length < 25 || deptos.some((i) => i.rango !== 0)) return [];
  const de = new Map(deptos.map((i) => [i.ambito.codigo, i]));
  return Object.entries(PROVINCIA).map(([codigo, nombre]) => ({ ...de.get(codigo.slice(0, 2)), ambito: { nivel: 'provincia', codigo, nombre } }));
}

/** Los distritos en aviso que dice el total de su fuente, en los departamentos elegidos o en todo el país; ``null`` si no llegó. */
function enTotal(m, donde, lista) {
  const son = (donde.length ? deptosDe(lista, m.total).filter((i) => donde.includes(dep(i))) : [delPais(lista, m.total)]).filter((i) => i?.estado === 'vigente' && i.valor !== null);
  return son.length === (donde.length || 1) ? { son, valor: suma(son.map((i) => i.valor)) } : null;
}
const provincias = (donde) => Object.keys(PROVINCIA).filter((c) => !donde.length || donde.includes(c.slice(0, 2))).length;
/** Cuántos lugares deberían venir. */
function cuantos(m, donde, llegaron) {
  if (m.lugar.id === 'provincia') return provincias(donde);
  if (m.algunos) return llegaron;
  if (m.lugar.id === 'departamento') return donde.length || m.lugar.hay;
  return donde.length ? llegaron : m.lugar.hay || llegaron; // de un departamento no se sabe cuántas ciudades mide el INEI
}

const motivoDe = (...listas) => listas.flat().find((i) => i.motivo)?.motivo || SIN_FUENTE;
/** Por qué no hay nada en los lugares elegidos. */
function faltaEn(m, donde, suyas, lista) {
  const deEsta = lista.filter((i) => i.familia === m.familia);
  if (!m.algunos || suyas.length || !deEsta.length) return motivoDe(suyas, deEsta, lista);
  if (donde.length) return m.algunos;
  const pais = delPais(deEsta, m.familia);
  if (pais?.estado !== 'vigente' || pais.valor === null) return motivoDe(deEsta, lista);
  return (pais.valor === 0 && m.ninguno) || SOLO_PAIS; // si el país llegó, el motivo de otra fila no viene al caso
}
/** Los lugares de una medida, con dato o sin él, en los departamentos elegidos o en todo el país. */
function lugaresDe(m, donde, lista) {
  const llegan = lista.filter((i) => i.familia === m.familia && i.ambito.nivel === m.lugar.ambito), todas = llegan.length ? llegan : provinciasEnCalma(m, lista);
  return donde.length ? todas.filter((i) => donde.includes(dep(i))) : todas;
}
/** Los que tienen dato de hoy o, de un boletín atrasado, lo último que dijo. */
function conLugares(m, donde, filas, historia = false) {
  const lista = deFila(m.fila, filas), suyas = lugaresDe(m, donde, lista);
  const vivas = conDato(m, suyas, 'vigente'), viejas = !vivas.length && m.boletin ? conDato(m, suyas, 'atrasado') : [];
  const son = vivas.length ? vivas : viejas;
  const pocos = suyas.filter(sonPocos);
  if (!son.length && !m.total && !(historia && pocos.length)) return { falta: faltaEn(m, donde, suyas, lista) };
  return { son, pocos, viejo: viejas.length > 0, esperan: cuantos(m, donde, suyas.length), lista };
}
/** De una lista de solo los lugares en aviso: vacía vale cero si su total también lo dice; si faltan muchos, no se cuenta. */
function deLista(m, donde, filas) {
  const con = conLugares(m, donde, filas), t = enTotal(m, donde, con.lista);
  if (!t) return { falta: motivoDe(con.lista.filter((i) => i.familia === m.total)) };
  if (con.son.length < CASI * t.valor) return { falta: `No llegó la lista entera: ${fmtNumber(con.son.length)} de ${fmtNumber(t.valor)}` };
  return { ...con, esperan: t.valor, usa: con.son.length ? con.son : t.son };
}

/** El total del país, el que publica la fuente. */
function conPais(m, filas) {
  const pais = delPais(deFila(m.fila, filas), m.familia, m.sitio), viejo = pais?.estado === 'atrasado';
  if (!pais || pais.valor === null || !(pais.estado === 'vigente' || (viejo && m.boletin))) return { falta: pais?.motivo || SIN_FUENTE };
  return { son: [pais], pocos: [], viejo, esperan: 1 };
}
/** El indicador de una medida en un lugar: «PE» o un departamento. */
export const indicadorDe = (m, codigo, filas) => delPais(deFila(m.fila, filas), m.familia, codigo);
/** Lo mismo, con su historia y hasta la misma semana que el país. */
export function serieEn(m, i, filas) {
  const pais = indicadorDe(m, m.sitio || 'PE', filas), suya = serieDe(m, i), del = serieDe(m, pais);
  if (i === pais) return suya;
  return alPais(suya, del.falta ? sinElPais(deFila(m.fila, filas).filter((x) => x.familia === m.familia && x.ambito.nivel === 'departamento' && (x.estado === 'vigente' || sonPocos(x))).map((x) => serieDe(m, x))) : del);
}
/** Con historia, también entra el que esta semana tiene menos de 5: las semanas que se comparan son otras. */
const conHistoria = (con) => (con.falta === undefined ? { ...con, son: [...con.son, ...con.pocos], pocos: [] } : con);
/** ¿Esta fórmula sale del total que publica la fuente y no de una lista de lugares? */
const usaPais = (f) => f.formula === 'cambio' || (!f.donde.length && ['proporcion', 'tasa', 'crece', 'anual', 'temporada'].includes(f.formula));
/** Entre semanas completas no hace falta la última: si el país tuvo en ella menos de 5, se compara igual que un departamento. */
function conSuHistoria(m, f, filas) {
  const pais = ['crece', 'anual'].includes(f.formula) && indicadorDe(m, m.sitio || 'PE', filas);
  return pais && sonPocos(pais) ? { son: [pais], pocos: [], viejo: false, esperan: 1 } : null;
}
function base(m, f, filas) {
  if (usaPais(f)) return conSuHistoria(m, f, filas) || conPais(m, filas);
  if (FORMULAS[f.formula].serie) return conHistoria(conLugares(m, f.donde, filas, true));
  return m.total ? deLista(m, f.donde, filas) : conLugares(m, f.donde, filas);
}

/** Cuánta gente vive en el lugar de ``i``; ``null`` si la fuente no la dio. */
export function gente(m, i, filas) {
  if (m.habitantes === 'censo') return i.ambito.codigo === 'PE' ? suma(Object.values(POBLACION)) : POBLACION[i.ambito.codigo] ?? null;
  return deFila('salud', filas).find((x) => x.familia === 'dengue-casos' && x.ambito.codigo === i.ambito.codigo)?.denominador ?? null;
}

// --- Las cuentas ------------------------------------------------------------------------------------------------------------

const signo = (v) => (v > 0 ? '+' : v < 0 ? '−' : '');
const conSigno = (v) => `${signo(v)}${fmtNumber(Math.abs(v), 1)}`;
/** Un porcentaje con un decimal; un conteo, entero salvo que la fuente lo dé con decimales (kilómetros). */
export function cifraDe(m, v) {
  if (m.tipo === 'precio') return enSoles(v);
  const n = m.signo ? conSigno(v) : fmtNumber(v, 1);
  return m.tipo === 'porcentaje' ? `${n} %` : n;
}
const porciento = (a, b) => `${fmtNumber(100 * a / b, 1)} %`;
const lugares = (m, n) => (n === 1 ? m.lugar.uno : m.lugar.varios);

/** «aviso de lluvia naranja o rojo», «50 o más casos de dengue en una semana» o «agua almacenada de 30 % o menos». */
export function condicionDe(m, { op, limite }) {
  if (m.tipo === 'nivel') return `con ${m.que} ${NIVELES[limite]}`;
  if (limite === 0 && !m.signo) return `sin ${m.que}`;
  const borde = op === 'min' ? 'o más' : 'o menos';
  return ['porcentaje', 'precio'].includes(m.tipo) ? `con ${m.que} de ${cifraDe(m, limite)} ${borde}` : `con ${cifraDe(m, limite)} ${borde} ${m.que}`;
}
/** Se compara la cifra que se ve, con un decimal, igual que en los cortes del semáforo: «90 %» contado como menos de 90 parecería un error. */
export { comoSeVe };
const llega = ({ op, limite }, v) => (op === 'min' ? comoSeVe(v) >= limite : comoSeVe(v) <= limite);
const cumple = (m, f) => (i) => llega(f, valorDe(m, i));

// Con menos de 5 personas no se da el número (capas.js). No es un dato que falte: se sabe que va de 0 a 4, y a veces eso alcanza para
// contestar. Cuando no alcanza no se adivina, y dejarlo fuera de un promedio o de una tasa la subiría sin decirlo.
const TOPE = 4;
const EN_POCOS = 'Donde son menos de 5 personas no se da el número';
const pocosEn = (pocos) => (pocos.length === 1 ? pocos[0].ambito.nombre : `${fmtNumber(pocos.length)} lugares`);
const noAlcanza = (pocos) => ({ falta: `${EN_POCOS}: así está ${pocosEn(pocos)}`, corto: 'hay lugares con menos de 5, sin número' });
/** Los que cumplen, con los de menos de 5 si el límite permite saberlo; ``null`` si no se puede saber. */
function losQueCumplen(m, f, { son, pocos }) {
  if (pocos.length && (f.op === 'min' ? f.limite <= TOPE : f.limite < TOPE)) return null;
  return [...son.filter(cumple(m, f)), ...(f.op === 'min' ? [] : pocos)];
}
const PIDE_CINCO = { falta: `${EN_POCOS}: pida un límite de 5 o más`, corto: 'pida un límite de 5 o más' };

/** El extremo de una lista de [fila, valor], y cuántos lo comparten: con empate, nombrar a uno solo sería inventar un primero. */
function extremo(m, pares, mejor) {
  const v = mejor(...pares.map(([, x]) => x)), iguales = pares.filter(([, x]) => x === v);
  return { valor: v, donde: iguales.length === 1 ? iguales[0][0].ambito.nombre : `empatan ${fmtNumber(iguales.length)} ${lugares(m, iguales.length)}` };
}
const elExtremo = (mejor, dice) => (m, f, { son, pocos }) => {
  const { valor, donde } = extremo(m, son.map((i) => [i, valorDe(m, i)]), mejor);
  if (pocos.length && valor < TOPE) return noAlcanza(pocos);
  return { valor, grande: cifraDe(m, valor), que: `${m.que}: ${donde}, ${dice}`, usa: son, son: son.length + pocos.length };
};
function medio(l) {
  const orden = [...l].sort((a, b) => a - b), n = orden.length, k = Math.floor(n / 2);
  return n % 2 ? orden[k] : (orden[k - 1] + orden[k]) / 2;
}
const conGente = (m, son, filas) => son.map((i) => [i, gente(m, i, filas)]).filter(([, g]) => g > 0);
const SIN_GENTE = { falta: 'La fuente no dio la población' };

// Lo que crece se mide entre dos tramos iguales de semanas completas (serie.js): en la última faltan casos, y contra las de antes parecería que baja.
export const porcientoConSigno = (v) => `${conSigno(v)} %`;
const enSemanas = ({ semanas }) => (semanas === 1 ? '1 semana' : `${semanas} semanas`);
const sinSemana = (m) => m.que.replace(/ en una semana$/, '');
const conCambio = (m, f) => `con ${porcientoConSigno(f.limite)} o ${f.op === 'min' ? 'más' : 'menos'} de cambio en ${sinSemana(m)} en ${enSemanas(f)}`;
const masCrece = (v) => (v > 0 ? 'donde más crece' : v < 0 ? 'donde menos baja' : 'donde no baja');
const hasta = (serie) => `hasta el ${fechaCorta(hastaDe(serie))}`;
const PUEDE_SUBIR = 'todavía puede subir';
/** La última semana ya tiene número, y le siguen llegando casos. */
export const puedeSubir = (i) => i.serie?.incompletos > 0;
/** La serie del país o la suma de los departamentos elegidos. Si falta la de uno, no hay suma: sin él, el crecimiento sería el de otro lugar. */
const serieEntera = (m, son, f, filas) => (f.donde.length > son.length ? { falta: `No llegó el dato de ${hastaTres(nombres(f.donde.filter((c) => !son.some((i) => dep(i) === c))))}` } : sumaSeries(son.map((i) => serieEn(m, i, filas))));
/** Con pocos casos antes, unos cuantos más ya son un alza enorme: el mismo mínimo que pide la fila de salud. */
const crecidas = (m, son, f, filas) => son.map((i) => ({ i, t: crecimiento(serieEn(m, i, filas), f.semanas) })).filter(({ t }) => !t.falta && t.antes >= CASOS_MINIMOS);
/** De cuántos se sabe si creció tanto o si no llega al mínimo. De los demás falta una semana, y se cuentan como lo que son: sin dato. */
const seSabeDe = (m, son, con, f, filas) => son.filter((i) => con.some((x) => x.i === i) || !quizasLlega(serieEn(m, i, filas), f.semanas, CASOS_MINIMOS)).length;
const hastaSemana = (m, i, filas) => hasta(cerrada(serieEn(m, i, filas)));
const DESDE_CUANTOS = (son, con) => (con.length < son.length ? `en ${fmtNumber(con.length)} con ${CASOS_MINIMOS} o más antes` : `en ${fmtNumber(con.length)}`);
function ningunoEntra(m, [uno], f, filas) {
  const t = crecimiento(serieEn(m, uno, filas), f.semanas);
  return { falta: t.antes === undefined ? t.falta : `Ningún departamento tuvo ${CASOS_MINIMOS} o más antes` };
}

/** El cambio entre dos tramos, que ``mide`` saca de la serie. */
const entreTramos = (mide) => (m, f, { son }, filas) => {
  const serie = serieEntera(m, son, f, filas), t = mide(serie, f.semanas);
  if (t.falta) return { falta: t.falta };
  return { valor: t.valor, grande: porcientoConSigno(t.valor), que: tituloDe({ ...f, donde: [] }), extra: `${serie.promedio ? 'promedio ' : ''}de ${fmtNumber(t.antes)} a ${fmtNumber(t.ahora)}, ${hasta(cerrada(serie))}${conCuantos(t)}`, usa: son, sinSemana: true };
};

/** Cada cuenta recibe la medida, la fórmula, lo leído y las filas; devuelve su valor, cómo se dice y qué filas usó, o por qué no se
 * puede. ``minimo``: es una cuenta o una suma, y con lugares sin dato el resultado puede ser mayor. */
const CUENTAS = {
  contar(m, f, { son, pocos, usa = son }) {
    const van = losQueCumplen(m, f, { son, pocos });
    if (!van) return PIDE_CINCO;
    return { valor: van.length, grande: fmtNumber(van.length), que: `${lugares(m, van.length)} ${condicionDe(m, f)}`, usa, van, son: son.length + pocos.length, minimo: true };
  },
  parte(m, f, { son, pocos }) {
    const van = losQueCumplen(m, f, { son, pocos }), de = son.length + pocos.length;
    if (!van) return PIDE_CINCO;
    return { valor: 100 * van.length / de, grande: porciento(van.length, de), que: `de ${m.lugar.todos} ${condicionDe(m, f)}`, extra: `${fmtNumber(van.length)} de ${fmtNumber(de)}`, usa: son, van, son: de };
  },
  total(m, f, { son, pocos }) {
    const v = suma(son.map((i) => i.valor));
    return { valor: v, grande: cifraDe(m, v), que: m.que, extra: pocos.length ? `más 0 a ${TOPE * pocos.length} en ${pocosEn(pocos)}: menos de 5, sin número` : '', usa: son, son: son.length + pocos.length, minimo: true };
  },
  proporcion(m, f, { son, pocos }) {
    if (pocos.length) return noAlcanza(pocos);
    const usa = son.filter((i) => i.denominador !== null), a = suma(usa.map((i) => i.valor)), b = suma(usa.map((i) => i.denominador));
    if (!b) return { falta: usa.length ? 'No hay ninguno: el total es cero' : 'La fuente no dio el total' };
    return { valor: 100 * a / b, grande: porciento(a, b), que: `${m.parte} ${m.asi}`, extra: `${fmtNumber(a, 1)} de ${fmtNumber(b, 1)}`, usa };
  },
  tasa(m, f, { son, pocos }, filas) {
    if (pocos.length) return noAlcanza(pocos);
    const con = conGente(m, son, filas), v = CIEN_MIL * suma(con.map(([i]) => i.valor)) / suma(con.map(([, g]) => g));
    return con.length ? { valor: v, grande: fmtNumber(v, 1), que: `${m.que}, por 100 000 habitantes`, usa: con.map(([i]) => i) } : SIN_GENTE;
  },
  tasaMaxima(m, f, { son, pocos }, filas) {
    const con = conGente(m, son, filas);
    if (!con.length) return SIN_GENTE;
    const { valor, donde } = extremo(m, con.map(([i, g]) => [i, CIEN_MIL * i.valor / g]), Math.max);
    const chicos = conGente(m, pocos, filas), podrian = chicos.filter(([, g]) => CIEN_MIL * TOPE / g > valor).map(([i]) => i); // un lugar chico con 4 casos puede tener la tasa más alta
    if (podrian.length) return noAlcanza(podrian);
    return { valor, grande: fmtNumber(valor, 1), que: `${m.que}, por 100 000 habitantes: ${donde}, lo más alto`, usa: con.map(([i]) => i), son: con.length + chicos.length };
  },
  maximo: elExtremo(Math.max, 'lo más alto'),
  minimo: elExtremo(Math.min, 'lo más bajo'),
  mediana(m, f, { son }) {
    const v = medio(son.map((i) => valorDe(m, i)));
    return { valor: v, grande: cifraDe(m, v), que: `${m.que}: la mitad de ${m.lugar.todos} tiene esto o menos`, usa: son };
  },
  promedio(m, f, { son, pocos }) {
    if (pocos.length) return noAlcanza(pocos);
    const v = suma(son.map((i) => i.valor)) / son.length;
    return { valor: v, grande: cifraDe(m, v), que: `${m.que}, promedio por ${m.lugar.uno}`, extra: 'cada uno pesa igual', usa: son };
  },
  crece: entreTramos(crecimiento),
  anual: entreTramos(contraElAno),
  crecen(m, f, { son }, filas) {
    const con = crecidas(m, son, f, filas), van = con.filter(({ t }) => llega(f, t.valor)).map(({ i }) => i);
    if (!con.length) return ningunoEntra(m, son, f, filas);
    return { valor: van.length, grande: fmtNumber(van.length), que: `${lugares(m, van.length)} ${conCambio(m, f)}`, extra: `${DESDE_CUANTOS(son, con)}, ${hastaSemana(m, con[0].i, filas)}`, usa: con.map(({ i }) => i), van, son: seSabeDe(m, son, con, f, filas), minimo: true, sinSemana: true };
  },
  creceMas(m, f, { son }, filas) {
    const con = crecidas(m, son, f, filas);
    if (!con.length) return ningunoEntra(m, son, f, filas);
    const { valor, donde } = extremo(m, con.map(({ i, t }) => [i, t.valor]), Math.max);
    return { valor, grande: porcientoConSigno(valor), que: `${sinSemana(m)}: ${donde}, ${masCrece(valor)} en ${enSemanas(f)}`, extra: `${DESDE_CUANTOS(son, con)}, ${hastaSemana(m, con[0].i, filas)}`, usa: con.map(({ i }) => i), son: seSabeDe(m, son, con, f, filas), sinSemana: true };
  },
  temporada(m, f, { son }, filas) {
    const serie = serieEntera(m, son, f, filas), t = desdeInicio(serie);
    if (t.falta) return t;
    return { valor: t.valor, grande: cifraDe(m, t.valor), que: tituloDe({ ...f, donde: [] }), extra: junta([`${t.periodos} ${t.periodos === 1 ? 'semana' : 'semanas'}, ${hasta(serie)}`, serie.incompletos > 0 && PUEDE_SUBIR]), usa: son, sinSemana: true };
  },
  cambio(m, f, { son: [pais] }) {
    if (!pais.anterior) return { falta: 'No hay lectura de ayer para comparar' };
    if (pais.anterior.datosHasta === pais.datosHasta) return { falta: 'La fuente no publicó nada nuevo desde ayer' };
    const v = pais.valor - pais.anterior.valor;
    return { valor: v, grande: conSigno(v), que: `${m.que}: cambio desde ayer a las 7:00`, extra: `ayer, ${fmtNumber(pais.anterior.valor, 1)}`, usa: [pais] };
  },
};

const nombres = (donde) => donde.map((c) => DEP_NAMES[c]);
const hastaTres = (l) => (l.length > 3 ? `${l.slice(0, 2).join(', ')} y ${l.length - 2} más` : l.join(', ').replace(/, ([^,]+)$/, ' y $1'));
/** Lo que no llegó: en una cuenta o una suma, el resultado es un mínimo. En las demás, sale de menos lugares. */
function cobertura(m, { minimo, usa, son = usa.length }, esperan) {
  const faltan = Math.max(0, esperan - son);
  if (!faltan) return '';
  return minimo ? `al menos: ${faltan === 1 ? 'falta' : 'faltan'} ${fmtNumber(faltan)} ${lugares(m, faltan)}` : `con dato en ${fmtNumber(son)} de ${fmtNumber(esperan)}`;
}

const junta = (l) => l.filter(Boolean).join('; ');
const masVieja = (usa) => usa.map((i) => i.datosHasta).filter(Boolean).sort()[0] || null;
/** El motivo de una fuente puede ser un párrafo, y la tarjeta lo corta: ahí va lo corto, y entero al tocar el número. */
const CABE = 60;
const sinDato = (comun, que, falta, corto = 'su fuente no tiene el dato') => ({ ...comun, que, grande: 's/d', hay: false, extra: falta.length > CABE ? corto : falta, motivo: falta, hora: null, quien: '', usa: [], donde: SIN_LUGARES });
/** Una cifra semanal lleva sus días en vez de la fecha del boletín, que llega hasta una semana que todavía se completa. */
const semana = (usa) => semanaDe(usa[0].nombre);
/** De cuándo es: su semana o su mes. Sin eso, 183 conflictos de noviembre pasaban por los de hoy. */
const deCuando = (usa) => semana(usa) || mesDe(usa[0].nombre);
const comunDe = (id, m) => ({ id, certeza: m.certeza, boletin: Boolean(m.boletin), rango: null, elegido: true });

// --- Dónde está lo que cuenta ---------------------------------------------------------------------------------------------

const SOLO_PAIS = 'La fuente solo da el total del país: no se sabe en qué departamentos.', UN_SITIO = 'Se mide en un solo lugar: el que dice su nombre.';
const CUENTA_LUGARES = ['contar', 'parte', 'crecen'];
/** Un lugar de la lista. Si la fórmula cuenta lugares, cada uno vale uno; si suma, vale lo suyo. Un porcentaje o una tasa no se suman. */
function enLista(m, i, porValor) {
  const v = valorDe(m, i), dice = v === null ? '<5' : cifraDe(m, v), uno = m.lugar.id === 'departamento' ? { dice } : {};
  if (m.tipo === 'nivel') return { ...suelto(i), valor: 1 };
  return { ...suelto(i), ...uno, valor: porValor ? v ?? 0 : 1, que: v === null ? `menos de 5: ${m.que}` : `${dice} ${m.que}` };
}
/** Los que tienen dato, también los de menos de 5. */
function todosLos(m, donde, filas) {
  const { son = [], pocos = [] } = m.lugar ? conLugares(m, donde, filas) : {};
  return [...son, ...pocos];
}
const enOrden = (m, signo, son, porValor) => son.filter((i) => !porValor || i.valor !== 0)
  .sort((a, b) => signo * ((valorDe(m, b) ?? 0) - (valorDe(m, a) ?? 0))).map((i) => enLista(m, i, porValor));
/** Las fórmulas cuyo total sale de sumar sus lugares: solo esas dicen cuánto pone cada departamento. */
const REPARTEN = ['listo', 'total', 'contar'];
const sinDeptos = (m) => (m.sitio ? UN_SITIO : SOLO_PAIS);
/** Los lugares de un número, para su lista, sus pines y sus departamentos (donde.js). ``van``: los que cumplen, o todos. */
function dondeEsta(m, { formula = 'listo' }, van) {
  const cuenta = CUENTA_LUGARES.includes(formula), porValor = !cuenta && m.tipo === 'conteo';
  const base = { capa: m.capa, nota: m.nota || '', porValor, cuenta: formula === 'contar', ...(!cuenta && { que: m.que }) };
  if (!m.lugar) return { ...base, lugares: [], vacio: sinDeptos(m), reparte: false };
  const lugares = enOrden(m, formula === 'minimo' ? -1 : 1, van, porValor);
  return { ...base, lugares, vacio: cuenta ? 'No hay ninguno en lo que se leyó.' : 'Ningún lugar trae el dato.', reparte: REPARTEN.includes(formula) && (base.cuenta || porValor) };
}
const SIN_LUGARES = { capa: null, nota: '', porValor: false, cuenta: false, lugares: [], vacio: '', reparte: false };

/** El resultado con la forma de los números de temas.js, más ``usa``: las filas de donde salió, para poder revisarlo. */
export function calcula(f, filas) {
  const m = medidaDe(f.medida), comun = { ...comunDe(f.id, m), formula: f }, con = base(m, f, filas), r = con.falta === undefined ? CUENTAS[f.formula](m, f, con, filas) : con;
  if (r.falta !== undefined) return sinDato(comun, tituloDe(f), r.falta, r.corto);
  const extra = junta([f.donde.length && `en ${hastaTres(nombres(f.donde))}`, r.extra, cobertura(m, r, con.esperan), r.sinSemana ? '' : junta([deCuando(r.usa), r.usa.some(puedeSubir) && PUEDE_SUBIR]), con.viejo && 'dato atrasado']);
  return { ...comun, ...r, donde: dondeEsta(m, f, r.van || todosLos(m, f.donde, filas)), hay: true, viejo: con.viejo, extra, deSemana: Boolean(semana(r.usa)), hora: masVieja(r.usa), quien: [...new Set(r.usa.map((i) => i.institucion))].join(', ') };
}

/** Un indicador listo: el total que publica la fuente, sin ninguna cuenta. */
export function listo(m, filas) {
  const con = conPais(m, filas), comun = comunDe(m.id, m);
  if (con.falta !== undefined) return sinDato(comun, m.que, con.falta);
  const [pais] = con.son, v = valorDe(m, pais), de = m.parte && pais.denominador !== null ? `de ${fmtNumber(pais.denominador, 1)}` : '';
  if (v === null) return sinDato(comun, m.que, 'La fuente no dio el total');
  const semanal = medidaSemanal(m), cambio = cambioElegido(m, pais, semanal && indicadorDe(semanal, 'PE', filas));
  return { ...comun, valor: v, grande: cifraDe(m, v), que: m.que, cambio, hay: true, viejo: con.viejo, extra: junta([de, deCuando(con.son), puedeSubir(pais) && PUEDE_SUBIR, con.viejo && 'dato atrasado']), deSemana: Boolean(semana(con.son)), hora: pais.datosHasta, quien: pais.institucion, usa: [pais], donde: dondeEsta(m, {}, todosLos(m, [], filas)) };
}

// --- Cómo se dice una fórmula -----------------------------------------------------------------------------------------------

const DICE = {
  contar: (m, f) => `${m.lugar.varios} ${condicionDe(m, f)}`,
  parte: (m, f) => `% de ${m.lugar.todos} ${condicionDe(m, f)}`,
  total: (m) => `total de ${m.que}`,
  proporcion: (m) => `% ${m.parte} que ${m.asi}`,
  tasa: (m) => `${m.que}, por 100 000 habitantes`,
  tasaMaxima: (m) => `${m.que}: dónde hay más por habitante`,
  maximo: (m) => `${m.que}: lo más alto por ${m.lugar.uno}`,
  minimo: (m) => `${m.que}: lo más bajo por ${m.lugar.uno}`,
  mediana: (m) => `${m.que}: ${m.lugar.uno} del medio`,
  promedio: (m) => `${m.que}: promedio por ${m.lugar.uno}`,
  crece: (m, f) => `${sinSemana(m)}: cambio en ${enSemanas(f)}`,
  crecen: (m, f) => `${m.lugar.varios} ${conCambio(m, f)}`,
  creceMas: (m, f) => `${sinSemana(m)}: dónde crece más en ${enSemanas(f)}`,
  anual: (m, f) => `${sinSemana(m)}: cambio contra el año pasado, ${f.semanas === 1 ? 'última semana' : `${f.semanas} últimas semanas`}`,
  temporada: (m) => `${sinSemana(m)} desde el 1 de noviembre`,
  cambio: (m) => `${m.que}: cambio desde ayer`,
};
/** El nombre de una fórmula. Se arma solo: uno escrito a mano podría decir otra cosa que la cuenta. */
export function tituloDe(f) {
  const dice = DICE[f.formula](medidaDe(f.medida), f);
  return f.donde.length ? `${dice}, en ${hastaTres(nombres(f.donde))}` : dice;
}
