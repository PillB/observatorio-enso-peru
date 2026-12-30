// Alimentos y cosechas (#/publico/alimentos): qué pinta el mapa, con qué tono y qué se dice. Funciones puras, sin HTML.
// Los tonos y los puntos son criterio del equipo, no avisos de una institución. Reglas y fuentes: docs/tablero/alimentos.md.
import { DEP_NAMES } from '../../lib/departamentos.js';
import { fmtNumber } from '../../lib/format.js';
import { DIA, fechaCorta, finDelDia } from '../tiempo.js';
import { decisivo } from './alimentos-costo.js';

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
const toneladas = (v) => `${fmtNumber(v)}${NBSP}t`;
/** «Piura, Lambayeque y Tumbes»; «Lima e Ica». */
export const lista = (l) => (l.length < 2 ? l.join('') : `${l.slice(0, -1).join(', ')} ${/^h?i(?![aeo])/i.test(l.at(-1)) ? 'e' : 'y'} ${l.at(-1)}`);
/** «Carne de res» → «carne-de-res»: va en la dirección. */
export const clave = (t) => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');

// --- Vigencia ---------------------------------------------------------------------------------------------------------------

/** Una foto no se vuelve cierta por seguir publicada: pasado su plazo, la fuente está atrasada. */
export const vigente = (f, ahora) => ahora <= finDelDia(f.datosHasta) + f.maxDias * DIA;

// --- Costo y producción: lo básico que sube en el mes y la cosecha que baja en el año -------------------------------------------

/** Cada 1 % vale 2,5 puntos, hasta 50 por lado. No se usa la mediana de los alimentos: la mayoría no se mueve, y daba 0 donde la papa subió 58 %. */
export const POR_PUNTO = 2.5;
const lado = (v) => Math.min(50, Math.max(0, POR_PUNTO * v));
export const partes = (d) => (!d.conjunto || !d.produccion ? null : [lado(d.conjunto.cambio), lado(-d.produccion.cambio)]);
export function puntos(d) {
  const p = partes(d);
  return p && Math.round(p[0] + p[1]);
}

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

/** Por qué un departamento no tiene cambio de precio: no es lo mismo no reportar que reportar un solo día. */
export function motivo({ falta, conjunto }) {
  if (!falta) return conjunto ? 'sin producción agrícola registrada' : 'sin precio suficiente';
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
/** ``id``: lo que va en la dirección. El primero, sin id, es el mapa general. */
export function vistas(doc) {
  const envios = doc.criticas.filter((c) => c.tipo === 'envio');
  return [{ id: '', tipo: 'conjunto', nombre: 'Costo de alimentos básicos' }, { id: 'presion', tipo: 'presion', nombre: 'Costo y producción' }, ...alimentosComparables(doc).map((n) => ({ id: clave(n), tipo: 'precio', nombre: `${n}: precio en el mes`, alimento: n })),
    ...envios.map((c) => ({ id: `${clave(c.alimento)}-a-lima`, tipo: 'envio', nombre: `${c.alimento}: envío a Lima`, alimento: c.alimento, envios: c.envios }))];
}

/** Hasta dónde llega cada tono. El 0 es «no subió» o «no envió menos». */
export const CORTES = { precio: [0.5, 10, 20, 30, 50], envio: [0, 500, 1000, 2000], presion: [0, 10, 20, 30, 40] };
const tramo = (cortes, v) => cortes.filter((c) => v > c).length;

/** La fuente da la leche por lata: decir «el kilo» la haría ver a menos de la mitad de lo que cuesta. */
export const enLata = (n) => n === 'Leche';
const porUnidad = (n) => (enLata(n) ? 'la lata de 395 g' : 'el kilo');
const precioDe = (d, n) => d.alimentos.find((x) => x.n === n);
function pintaPrecio(d, n) {
  const x = precioDe(d, n);
  if (!x || x.mes === null) return null;
  const anio = x.anual === null ? '' : `; ${pct(x.anual)} en un año`;
  return { tramo: tramo(CORTES.precio, x.mes), valor: pct(x.mes).replace(`${NBSP}%`, ''), dice: conDia(d, `${pct(x.mes)} en el mes; ${soles(x.precio)} ${porUnidad(n)}${anio}`) };
}
const registro = (t) => (t ? toneladas(t) : 'sin registro');
function pintaEnvio(d, envios) {
  const e = envios.find((x) => x.departamento === d.codigo);
  if (!e) return null;
  const mas = e.hoy - e.antes, miles = +(mas / 1000).toFixed(1);
  return { tramo: tramo(CORTES.envio, -mas), valor: `${signo(miles)}${fmtNumber(Math.abs(miles), miles ? 1 : 0)}`, dice: `${signo(mas)}${toneladas(Math.abs(mas))}: ${registro(e.hoy)} este año y ${registro(e.antes)} el anterior` };
}
function pintaPresion(d) {
  const p = puntos(d);
  return p === null ? null : { tramo: tramo(CORTES.presion, p), valor: String(p), dice: `${p} puntos de 100: costo de alimentos básicos ${pct(d.conjunto.cambio, 1)} en el mes y producción ${pct(d.produccion.cambio, 1)} en un año` };
}
/** Los tonos de «en conjunto» saltan de dos en dos: son cuatro y se tienen que distinguir. */
export const TONO_CONJUNTO = [0, 1, 3, 5];
/** En soles redondos: «S/ 101 en diciembre, S/ 15 más que en noviembre». */
export const cuesta = (x) => `S/${NBSP}${Math.round(x.costo)} en diciembre, S/${NBSP}${Math.abs(Math.round(x.mas))} ${x.mas < 0 ? 'menos' : 'más'} que en noviembre`;
const conDia = (d, dice) => [dice, ultimoPrecio(d)].filter(Boolean).join('; ');
function pintaConjunto(d) {
  const x = d.conjunto;
  if (!x) return null;
  const n = nivelConjunto(x);
  return { tramo: TONO_CONJUNTO[x.cambio < 0.5 ? 0 : n + 1], valor: pct(x.cambio).replace(`${NBSP}%`, ''), dice: conDia(d, `${pct(x.cambio, 1)} en el mes, ${DICHO[n]}${enLimite(x) ? ', en el límite' : ''}; ${cuesta(x)}`) };
}
const PINTA = { conjunto: (d) => pintaConjunto(d), presion: (d) => pintaPresion(d), precio: (d, v) => pintaPrecio(d, v.alimento), envio: (d, v) => pintaEnvio(d, v.envios) };

/** Una capa con la forma que dibuja mapa.js, con la cifra de cada departamento encima. ``marcado``: el que se tocó, con borde grueso. */
export function capa(doc, v, marcado) {
  const deptos = new Map(doc.departamentos.map((d) => [d.codigo, PINTA[v.tipo](d, v)]).filter(([, x]) => x).map(([c, x]) => [c, { ...x, temas: [1], lider: v.tipo !== 'presion' && c === marcado }]));
  return { id: `alimentos-${v.id || 'conjunto'}`, titulo: titulo(doc, v)[0], niveles: 'temas', maximo: 100, deptos, finos: new Map() };
}
/** «28 dic»: hasta qué día llega una fuente. Va junto a cada cifra del mes, o el promedio se lee como el precio de hoy. */
export const diaDe = (doc, id) => fechaCorta(doc.fuentes.find((f) => f.id === id).datosHasta);
/** Título y unidad del mapa: qué se mide, dónde, contra qué y hasta qué día. */
export function titulo(doc, v) {
  const dia = diaDe(doc, v.tipo === 'envio' ? 'lima' : 'precio');
  return {
    presion: ['Presión sobre los alimentos, por departamento', `Puntos de 0 a 100: alza del costo de alimentos básicos en el mes, al ${dia}, y baja de la producción en un año`],
    conjunto: [`${NOMBRE_COSTO}, por departamento`, `Variación en %, del 1 al ${dia} frente a noviembre`],
    precio: [`${v.alimento}: precio al consumidor, por departamento`, `Cambio en %, promedio del 1 al ${dia} frente a noviembre`],
    envio: [`${v.alimento} que cada departamento envía a Lima`, `Diferencia en miles de toneladas, del 1 al ${dia} frente a los mismos días del año anterior`],
  }[v.tipo];
}
/** Los departamentos sin color de esta vista, con su motivo. */
const sinCifra = { envio: () => false, conjunto: (d) => d.falta || !d.conjunto, presion: (d) => d.falta || !partes(d) };
/** Hay precios, pero no de este alimento: si vino por cortes, se dicen. */
function sinEste(d, n) {
  const cortes = d.alimentos.filter((x) => x.n.startsWith(`${n}, `) && x.mes !== null);
  return cortes.length ? `lo reporta por cortes: ${lista(cortes.map((x) => `${x.n.slice(n.length + 2)} ${pct(x.mes)}`))}` : 'sin precio de este alimento en los dos meses';
}
const faltaEnMapa = { precio: (d, v) => (precioDe(d, v.alimento)?.mes ?? null) === null };
const porQueFalta = (d, v) => (v.tipo === 'precio' && !d.falta ? sinEste(d, v.alimento) : motivo(d));
export const sinColor = (doc, v) => doc.departamentos.filter((d) => (sinCifra[v.tipo] ?? faltaEnMapa[v.tipo])(d, v)).map((d) => [DEP_NAMES[d.codigo], porQueFalta(d, v)]);

/** Un departamento con varias ciudades se pinta con la mediana: se dice cuánto cambió cada una, o «+99 %» en Jaén parecería un error frente al «+23» de Cajamarca. */
export function porCiudad(doc, v) {
  if (v.tipo !== 'precio') return [];
  return Object.entries(doc.porCiudad).filter(([, x]) => x[v.alimento]).map(([c, x]) => `${DEP_NAMES[c]}, por ciudad: ${lista(x[v.alimento].map(([n, m]) => `${n} ${pct(m)}`))}. El mapa muestra la mediana de sus ciudades.`);
}

// --- Las variaciones críticas ---------------------------------------------------------------------------------------------------

/** El lugar en palabras y el departamento que abre el mapa. «Jaén (Cajamarca)», «Piura». */
export const lugar = (c) => (c.ciudad && c.ciudad !== DEP_NAMES[c.departamento] ? [`${c.ciudad} (`, c.departamento, ')'] : ['', c.departamento, '']);
/** Pasar a cero en un registro no prueba que no salió nada: se dice como lo dice el mapa. */
export const deCuanto = (o) => (o.sinRegistro ? 'sin registro este año' : pct(o.cambio));
export const vistaDe = (c) => clave(c.alimento) + (c.tipo === 'envio' ? '-a-lima' : '');
/** La línea de arriba: lo mismo que las tarjetas, sin juzgarlo, y siempre de qué departamentos no se sabe. */
export function frase(doc) {
  const alzas = doc.criticas.filter((c) => c.tipo !== 'envio').map((c) => `${c.alimento.toLowerCase()} en ${c.ciudad || DEP_NAMES[c.departamento]} ${pct(c.cambio)}`);
  const callados = sinCosto(doc), criticos = enConjunto(doc).filter(([, x]) => nivelConjunto(x) === 2).map(([c]) => DEP_NAMES[c]);
  const dicho = [criticos.length && `Costo de alimentos básicos en nivel crítico: ${lista(criticos)}`, alzas.length && `En un mes: ${lista(alzas)}`].filter(Boolean);
  return [dicho.length ? `${dicho.join('. ')}.` : 'Ningún alimento pasó los umbrales de esta página.', callados.length && `Sin dato: ${lista(callados)}.`].filter(Boolean).join(' ');
}

// --- La dirección -----------------------------------------------------------------------------------------------------------------

/** «06», «06/papa» o «papa». Lo que no se entiende se ignora. */
export function pedido(resto, doc) {
  const van = resto.split('/');
  return { depto: van.find((x) => Object.hasOwn(DEP_NAMES, x)) || '', vista: van.find((x) => x && vistas(doc).some((v) => v.id === x)) || '' };
}
export const direccion = (depto, vista) => [depto, vista].filter(Boolean).join('/');
/** El que abre la página si la dirección no pide otro: donde más subió el costo de lo básico. */
export const primero = (doc) => (enConjunto(doc)[0] ?? [doc.departamentos[0].codigo])[0];
