// Alimentos y cosechas (#/publico/alimentos): qué pinta el mapa, con qué tono y qué se dice. Funciones puras, sin HTML.
// Los tonos son criterio del equipo, no avisos de una institución. Reglas y fuentes: docs/tablero/alimentos.md.
import { DEP_NAMES } from '../../lib/departamentos.js';
import { fmtNumber } from '../../lib/format.js';
import { DIA, fechaCorta, finDelDia } from '../tiempo.js';
import { decisivo, ENVASE } from './alimentos-costo.js';
import { DEL_MES, dice, esDelMes } from './alimentos-periodos.js';

const NBSP = '\u00a0';
const signo = (v) => (v > 0 ? '+' : v < 0 ? '−' : '');
/** Un cambio que se redondea a cero va sin signo: «0 %», y no «+0 %». */
export function pct(v, dec = 0) {
  const r = +v.toFixed(dec);
  return `${signo(r)}${fmtNumber(Math.abs(r), dec)}${NBSP}%`;
}
/** Un precio siempre con sus dos decimales: «4,50», y no «4,5». */
export const precio = (v) => v.toFixed(2).replace('.', ',');
export const soles = (v) => `S/${NBSP}${precio(v)}`;
export const toneladas = (v) => `${fmtNumber(v)}${NBSP}t`;
/** «Piura, Lambayeque y Tumbes»; «Lima e Ica». */
export const lista = (l) => (l.length < 2 ? l.join('') : `${l.slice(0, -1).join(', ')} ${/^h?i(?![aeo])/i.test(l.at(-1)) ? 'e' : 'y'} ${l.at(-1)}`);
/** «Carne de res» → «carne-de-res»: va en la dirección. */
export const clave = (t) => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');

// --- Vigencia ---------------------------------------------------------------------------------------------------------------

/** Una foto no se vuelve cierta por seguir publicada: pasado su plazo, la fuente está atrasada. */
export const vigente = (f, ahora) => ahora <= finDelDia(f.datosHasta) + f.maxDias * DIA;

// --- ¿Está crítico el departamento entero? ---------------------------------------------------------------------------------------

/** % en el mes. El 10 es el corte de «alto» del Programa Mundial de Alimentos para el costo de una canasta de un mes a otro; el 5, criterio del equipo. */
export const CRITICO = 10, VIGILA = 5;
export const nivelConjunto = (x) => (x.cambio >= CRITICO ? 2 : x.cambio >= VIGILA ? 1 : 0);
export const DICHO = ['sin alerta', 'en vigilancia', 'crítico'];
/** Los departamentos con cifra, del que más sube al que menos: [código, conjunto]. */
export const enConjunto = (doc) => doc.departamentos.filter((d) => d.conjunto).map((d) => [d.codigo, d.conjunto]).sort((a, b) => b[1].cambio - a[1].cambio);
export const NOMBRE_COSTO = 'Costo mensual de alimentos básicos por persona';
/** Cuántos alimentos suma, del departamento con menos al que tiene más: «12 a 18». */
export const conRango = (doc) => { const l = enConjunto(doc).map(([, x]) => Object.keys(x.kilos).length); return `${Math.min(...l)} a ${Math.max(...l)}`; };
export const enCuantos = (doc) => `${enConjunto(doc).filter(([, x]) => nivelConjunto(x) === 2).length} de ${enConjunto(doc).length}`;
/** Llega al corte con esta fuente y no con la otra del MIDAGRI: es crítico, y se dice que está en el límite. Si el archivo no trae la otra cifra, no se dice nada. */
export const enLimite = (x) => nivelConjunto(x) === 2 && x.otraFuente < CRITICO;
/** «Lambayeque y Pasco están en el límite: …» */
export function losDelLimite(doc) {
  const l = enConjunto(doc).filter(([, x]) => enLimite(x));
  return l.length ? `En el límite, porque con los precios diarios del SISAP no llegan a ${CRITICO}${NBSP}%: ${lista(l.map(([c, x]) => `${DEP_NAMES[c]} (${pct(x.otraFuente, 1)})`))}.` : '';
}
/** Los que comparten el primer lugar con la cifra que se lee: 17,3 y 16,8 salen los dos como «+17 %», y nombrar a uno solo contradice al mapa. */
export const primeros = (doc) => { const l = enConjunto(doc); return l.filter(([, x]) => pct(x.cambio) === pct(l[0][1].cambio)); };
export const conjuntoDe = (doc, codigo) => doc.departamentos.find((d) => d.codigo === codigo)?.conjunto ?? null;

/** Los que no tienen costo: hay que nombrarlos junto a los críticos, o callar se lee como estar bien. */
export const sinCosto = (doc) => doc.departamentos.filter((d) => !d.conjunto).map((d) => DEP_NAMES[d.codigo]).sort((a, b) => a.localeCompare(b, 'es'));
/** «Sin el alza en papa, solo Piura seguiría en nivel crítico.» Sin críticos no dice nada. */
export function deQuienDepende(doc) {
  const x = decisivo(doc.departamentos.filter((d) => d.conjunto && nivelConjunto(d.conjunto) === 2), CRITICO);
  if (!x) return '';
  const quien = [`ningún departamento seguiría`, `solo ${DEP_NAMES[x.siguen[0]]} seguiría`][x.siguen.length] ?? `${x.siguen.length} departamentos seguirían`;
  return `Sin el alza en ${x.n.toLowerCase()}, ${quien} en nivel crítico.`;
}
/** Solo cuando un departamento llega a otro día que su fuente. */
export const ultimoPrecio = ({ hasta }) => (hasta ? `último precio, ${fechaCorta(hasta)}` : '');

/** En otro periodo hace falta precio en los dos tramos que se comparan. */
const enTramos = ({ ultimo, hay }) => (hay ? 'faltan precios de sus alimentos básicos en uno de los dos tramos' : `sin precio en los dos tramos${ultimo ? `; el último es del ${fechaCorta(ultimo)}` : ''}`);
/** Por qué un departamento no tiene cambio de precio: no es lo mismo no reportar que reportar un solo día. */
export function motivo({ falta }) {
  if (!falta) return 'sin precio suficiente';
  if (falta.tramos) return enTramos(falta);
  if (falta.dias) return `solo ${falta.dias} ${falta.dias === 1 ? 'día' : 'días'} de precio en diciembre`;
  return falta.ultimo ? `sin precio en diciembre; el último es del ${fechaCorta(falta.ultimo)}` : 'no figura en los precios del MIDAGRI';
}

// --- Qué se puede ver en el mapa ----------------------------------------------------------------------------------------------

/** Un alimento entra al selector si cinco departamentos o más tienen su cambio del mes: con menos no hay qué comparar. */
const MINIMO = 5;
function alimentosComparables(doc) {
  const cuantos = new Map();
  for (const d of doc.departamentos) for (const x of d.alimentos) if (x.mes !== null) cuantos.set(x.n, (cuantos.get(x.n) ?? 0) + 1);
  return [...cuantos].filter(([, n]) => n >= MINIMO).map(([n]) => n).sort((a, b) => a.localeCompare(b, 'es'));
}
export const COSTO = 'costo';
/** ``id``: lo que va en la dirección. La primera es la que abre: el alimento que más subió en el mes. El costo por departamento queda como dato general. */
export function vistas(doc) {
  const enEl = dice(doc).enEl, van = alimentosComparables(doc), abre = doc.alimentos.map((x) => x.n).find((n) => van.includes(n)) ?? van[0];
  const deAlimento = (n) => ({ id: clave(n), tipo: 'precio', nombre: `${n}: precio ${enEl}`, alimento: n }), costo = { id: COSTO, tipo: 'conjunto', nombre: 'Dato general: costo de alimentos básicos' };
  const envios = doc.criticas.filter((c) => c.tipo === 'envio' && c.envios.length).map((c) => ({ id: `${clave(c.alimento)}-a-lima`, tipo: 'envio', nombre: `${c.alimento}: envío a Lima`, alimento: c.alimento, envios: c.envios }));
  const cambios = [...(abre ? [deAlimento(abre)] : []), costo, ...van.filter((n) => n !== abre).map(deAlimento)];
  return [...cambios, ...envios, ...deCosecha(doc), ...van.flatMap(enOtraMedida)];
}
/** Lo mismo de un alimento, medido de otra manera. Van al final: se eligen con «Medida» y no llenan la lista. */
export const MEDIDAS = { cambio: 'Cuánto cambió', anual: 'En un año', soles: 'Cuánto cuesta' };
const enOtraMedida = (n) => ['anual', 'soles'].map((medida) => ({ id: `${clave(n)}-${medida}`, tipo: medida, nombre: `${n}: ${MEDIDAS[medida].toLowerCase()}`, alimento: n, medida }));
/** El riesgo por clima de una cosecha en cada departamento (SENAMHI), si llegó. */
const deCosecha = (doc) => Object.keys(doc.cosechas ?? {}).map((n) => ({ id: `${clave(n)}-en-riesgo`, tipo: 'cosecha', nombre: `${n}: cosecha en riesgo por el clima`, cultivo: n }));
export const laVista = (doc, id) => { const l = vistas(doc); return l.find((v) => v.id === id) ?? l[0]; };

/** Hasta dónde llega cada tono. El 0 es «no subió» o «no envió menos». */
export const CORTES = { precio: [0.5, 10, 20, 30, 50], envio: [0, 500, 1000, 2000], soles: [0, 5, 10, 25, 50], cosecha: [0, 10, 25, 50, 75] };
const tramo = (cortes, v) => cortes.filter((c) => v > c).length;

/** La fuente da la leche por lata y el aceite por botella: decir «el kilo» los haría ver más baratos de lo que son. */
export const porUnidad = (n) => ENVASE[n]?.dice ?? 'el kilo';
const precioDe = (d, n) => d.alimentos.find((x) => x.n === n);
function pintaPrecio(d, { alimento: n }, doc) {
  const x = precioDe(d, n);
  if (!x || x.mes === null) return null;
  const anio = x.anual === null ? '' : `; ${pct(x.anual)} en un año`;
  return { tramo: tramo(CORTES.precio, x.mes), valor: pct(x.mes).replace(`${NBSP}%`, ''), dice: conDia(d, `${pct(x.mes)} ${dice(doc).enEl}; ${soles(x.precio)} ${porUnidad(n)}${anio}`) };
}
function pintaAnual(d, { alimento: n }) {
  const x = precioDe(d, n);
  return Number.isFinite(x?.anual) ? { tramo: tramo(CORTES.precio, x.anual), valor: pct(x.anual).replace(`${NBSP}%`, ''), dice: conDia(d, `${pct(x.anual)} en un año; ${soles(x.precio)} ${porUnidad(n)}`) } : null;
}
/** El precio del lugar que queda en la mitad: contra ese se compara cada uno. */
export function medioDe(doc, n) {
  const l = doc.departamentos.map((d) => precioDe(d, n)?.precio).filter((v) => v > 0).sort((a, b) => a - b), k = Math.floor(l.length / 2);
  return l.length % 2 ? l[k] : (l[k - 1] + l[k]) / 2;
}
function pintaSoles(d, { alimento: n }, doc) {
  const x = precioDe(d, n);
  if (!(x?.precio > 0)) return null;
  const mas = 100 * (x.precio / medioDe(doc, n) - 1);
  return { tramo: tramo(CORTES.soles, +mas.toFixed(6)), valor: precio(x.precio), dice: conDia(d, `${soles(x.precio)} ${porUnidad(n)}, ${pct(mas)} frente al departamento que queda en la mitad`) };
}
function pintaCosecha(d, { cultivo }, doc) {
  const v = doc.cosechas[cultivo][d.codigo];
  return Number.isFinite(v) ? { tramo: tramo(CORTES.cosecha, v), valor: fmtNumber(Math.round(v)), dice: `${fmtNumber(Math.round(v))}${NBSP}% del cultivo en riesgo alto o muy alto` } : null;
}
const registro = (t) => (t ? toneladas(t) : 'sin registro');
function pintaEnvio(d, envios) {
  const e = envios.find((x) => x.departamento === d.codigo);
  if (!e) return null;
  const mas = e.hoy - e.antes, miles = +(mas / 1000).toFixed(1);
  return { tramo: tramo(CORTES.envio, -mas), valor: `${signo(miles)}${fmtNumber(Math.abs(miles), miles ? 1 : 0)}`, dice: `${signo(mas)}${toneladas(Math.abs(mas))}: ${registro(e.hoy)} este año y ${registro(e.antes)} el anterior` };
}
/** Los tonos de «en conjunto»: gris si no subió, amarillo claro sin alerta, ámbar en vigilancia y rojo en crítico. */
export const TONO_CONJUNTO = [0, 1, 3, 4];
/** En soles redondos: «S/ 101 en diciembre, S/ 15 más que en noviembre». Un cambio de centavos es «lo mismo», y no «S/ 0 más». */
export function cuesta(x, { ahora, que } = DEL_MES) {
  const mas = Math.abs(Math.round(x.mas));
  return `S/${NBSP}${Math.round(x.costo)} ${ahora}, ${mas ? `S/${NBSP}${mas} ${x.mas < 0 ? 'menos' : 'más'}` : 'lo mismo'} ${que}`;
}
const conDia = (d, dice) => [dice, ultimoPrecio(d)].filter(Boolean).join('; ');
function pintaConjunto(d, v, doc) {
  const x = d.conjunto;
  if (!x) return null;
  const n = nivelConjunto(x);
  return { tramo: TONO_CONJUNTO[x.cambio < 0.5 ? 0 : n + 1], valor: pct(x.cambio).replace(`${NBSP}%`, ''), dice: conDia(d, `${pct(x.cambio, 1)} ${dice(doc).enEl}, ${DICHO[n]}${enLimite(x) ? ', en el límite' : ''}; ${cuesta(x, dice(doc))}`) };
}
const PINTA = { conjunto: pintaConjunto, precio: pintaPrecio, anual: pintaAnual, soles: pintaSoles, cosecha: pintaCosecha, envio: (d, v) => pintaEnvio(d, v.envios) };

/** Una capa con la forma que dibuja mapa.js, con la cifra de cada departamento encima. ``marcado``: el que se tocó, con borde grueso. */
export function capa(doc, v, marcado) {
  const deptos = new Map(doc.departamentos.map((d) => [d.codigo, PINTA[v.tipo](d, v, doc)]).filter(([, x]) => x).map(([c, x]) => [c, { ...x, temas: [1], lider: c === marcado }]));
  return { id: `alimentos-${v.id || 'conjunto'}`, titulo: titulo(doc, v)[0], niveles: 'temas', maximo: 100, deptos, finos: new Map() };
}
/** «28 dic»: hasta qué día llega una fuente. Va junto a cada cifra del mes, o el promedio se lee como el precio de hoy. */
export const diaDe = (doc, id) => fechaCorta(doc.fuentes.find((f) => f.id === id).datosHasta);
/** Título y unidad del mapa: qué se mide, dónde, contra qué y hasta qué día. */
export function titulo(doc, v) {
  const dia = diaDe(doc, v.tipo === 'envio' ? 'lima' : 'precio'), { frente } = dice(doc), promedio = esDelMes(doc) ? `promedio del 1 al ${dia}` : `al ${dia}`;
  return {
    conjunto: [`${NOMBRE_COSTO}, por departamento`, `Variación en %, ${esDelMes(doc) ? 'del 1 ' : ''}al ${dia} ${frente}`],
    precio: [`${v.alimento}: precio al consumidor, por departamento`, `Cambio en %, ${promedio} ${frente}`],
    anual: [`${v.alimento}: precio al consumidor frente a hace un año`, `Cambio en %, ${promedio} frente a los mismos días del año anterior`],
    soles: [`${v.alimento}: cuánto cuesta en cada departamento`, `Soles por ${porUnidad(v.alimento ?? '').replace(/^el |^la /, '')}, ${promedio}`],
    cosecha: [`${v.cultivo}: qué parte del cultivo corre riesgo por el clima`, '% del área cultivada en riesgo alto o muy alto este mes, según el SENAMHI'],
    envio: [`${v.alimento} que cada departamento envía a Lima`, `Diferencia en miles de toneladas, del 1 al ${dia} frente a los mismos días del año anterior`],
  }[v.tipo];
}
/** Los departamentos sin color de esta vista, con su motivo. */
const sinCifra = { envio: () => false, cosecha: () => false, anual: (d, v) => !Number.isFinite(precioDe(d, v.alimento)?.anual), soles: (d, v) => !(precioDe(d, v.alimento)?.precio > 0), conjunto: (d) => d.falta || !d.conjunto };
/** Hay precios, pero no de este alimento: si vino por cortes, se dicen. */
function sinEste(d, n) {
  const cortes = d.alimentos.filter((x) => x.n.startsWith(`${n}, `) && x.mes !== null);
  return cortes.length ? `lo reporta por cortes: ${lista(cortes.map((x) => `${x.n.slice(n.length + 2)} ${pct(x.mes)}`))}` : 'sin precio de este alimento en los dos meses';
}
const faltaEnMapa = { precio: (d, v) => (precioDe(d, v.alimento)?.mes ?? null) === null };
const porQueFalta = (d, v) => (v.tipo === 'precio' && d.alimentos.length ? sinEste(d, v.alimento) : v.tipo === 'anual' && precioDe(d, v.alimento) ? 'sin precio de hace un año' : motivo(d));
export const sinColor = (doc, v) => doc.departamentos.filter((d) => (sinCifra[v.tipo] ?? faltaEnMapa[v.tipo])(d, v)).map((d) => [DEP_NAMES[d.codigo], porQueFalta(d, v)]);

/** Un departamento con varias ciudades se pinta con la mediana: se dice cuánto cambió cada una, o «+99 %» en Jaén parecería un error frente al «+23» de Cajamarca. */
export function porCiudad(doc, v) {
  if (v.tipo !== 'precio') return []; // en un año y en soles se pinta la misma ciudad, y su porqué ya está aquí
  return Object.entries(doc.porCiudad).filter(([, x]) => x[v.alimento]).map(([c, x]) => `${DEP_NAMES[c]}, por ciudad: ${lista(x[v.alimento].map(([n, m]) => `${n} ${pct(m)}`))}. El mapa muestra la mediana de sus ciudades.`);
}

// --- Las variaciones críticas ---------------------------------------------------------------------------------------------------

/** El lugar en palabras y el departamento que abre el mapa. «Jaén (Cajamarca)», «Piura». */
export const lugar = (c) => (c.ciudad && c.ciudad !== DEP_NAMES[c.departamento] ? [`${c.ciudad} (`, c.departamento, ')'] : ['', c.departamento, '']);
/** Pasar a cero en un registro no prueba que no salió nada: se dice como lo dice el mapa. */
export const deCuanto = (o) => (o.sinRegistro ? 'sin registro este año' : pct(o.cambio));
export const vistaDe = (c) => clave(c.alimento) + (c.tipo === 'envio' && c.envios?.length !== 0 ? '-a-lima' : '');
// --- La dirección -----------------------------------------------------------------------------------------------------------------

/** «06», «06/papa» o «papa». Lo que no se entiende se ignora. */
export function pedido(resto, doc) {
  const van = resto.split('/');
  return { depto: van.find((x) => Object.hasOwn(DEP_NAMES, x)) || '', vista: van.find((x) => x && vistas(doc).some((v) => v.id === x)) || '' };
}
export const direccion = (depto, vista) => [depto, vista].filter(Boolean).join('/');
/** El que abre la página si la dirección no pide otro: donde más subió el costo de lo básico. */
export const primero = (doc) => (enConjunto(doc)[0] ?? [doc.departamentos[0].codigo])[0];
