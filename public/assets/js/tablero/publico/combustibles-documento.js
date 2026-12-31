// Revisa el documento de «Combustibles» antes de dibujar nada: si falta algo, la página lo dice y no muestra un cuadro a medias como si fuera
// completo. Un precio que no llega queda en null, que se lee «sin dato», y nunca en 0.
import { DEP_NAMES } from '../../lib/departamentos.js';

export const ESQUEMA = 'tablero-combustibles/1';
export const PRODUCTOS = ['regular', 'premium', 'diesel', 'glp', 'gnv', 'balon'];
const FUENTES = ['precios', 'planta', 'boletin', 'existencias', 'referencia', 'petroleo'], FECHA = /^\d{4}-\d{2}-\d{2}$/;
/** Lo que cuesta de verdad cada cosa en el Perú, con holgura: un precio fuera de aquí es un error de unidad o de columna. */
const RANGO = { regular: [10, 60], premium: [10, 60], diesel: [10, 60], glp: [3, 40], gnv: [0.8, 10], balon: [25, 120] };

const exige = (bien, que) => { if (!bien) throw new Error(`visor.json no se puede usar: ${que}`); };
const esFecha = (f) => typeof f === 'string' && FECHA.test(f) && Number.isFinite(Date.parse(f)) && new Date(f).toISOString().slice(0, 10) === f;
const esPrecio = (q, v) => Number.isFinite(v) && v >= RANGO[q][0] && v <= RANGO[q][1];
const esLugar = (c) => c === 'PE' || Object.hasOwn(DEP_NAMES, c.slice(0, 2));
const esProducto = (q) => PRODUCTOS.includes(q);

function fuentes({ fuentes: l, extraido }) {
  exige(esFecha(extraido), 'no trae qué día se extrajo');
  for (const id of FUENTES) {
    const f = l.find((x) => x.id === id);
    exige(f && esFecha(f.datosHasta) && f.maxDias > 0 && /^https:\/\//.test(f.url), `la fuente «${id}» no trae su enlace o hasta qué día llega`);
    exige(f.datosHasta <= extraido, `la fuente «${id}» llega a un día posterior al de la extracción (${extraido})`);
  }
}

function serie(q, lugares, largo) {
  exige(lugares?.PE, `falta la serie del país de «${q}»`);
  for (const [c, l] of Object.entries(lugares)) {
    exige(esLugar(c) && c.length === 2 && l.length === largo, `la serie de «${q}» en «${c}» no tiene un valor por fecha`);
    exige(l.every((v) => v === null || esPrecio(q, v)), `la serie de «${q}» en «${c}» trae un precio imposible`);
  }
}

/** Con menos de ``minimo`` establecimientos la mediana es casi el precio de uno: el archivo no debe traerla. */
function foto(dia, lugares, minimo) {
  exige(esFecha(dia) && lugares.PE, `la foto del ${dia} no trae el país`);
  for (const [c, x] of Object.entries(lugares)) {
    for (const [q, [v, n]] of Object.entries(x)) {
      exige(esLugar(c) && esProducto(q) && esPrecio(q, v), `la foto del ${dia} trae algo imposible en «${c}»`);
      exige(Number.isInteger(n) && n >= minimo, `la foto del ${dia} publica «${c}» con ${n} establecimientos y el mínimo es ${minimo}`);
    }
  }
}

function series(doc) {
  const { fechas } = doc, corte = doc.fuentes.find((f) => f.id === 'precios').datosHasta;
  exige(fechas.length > 1 && fechas.every(esFecha) && fechas.every((f, k) => !k || f > fechas[k - 1]), 'las fechas de la serie faltan o están en desorden');
  exige(fechas.at(-1) === corte && doc.fotos[corte], `la serie no llega al ${corte}, que es el día que dice su fuente`);
  for (const q of PRODUCTOS) serie(q, doc.serie[q], fechas.length);
  for (const [dia, x] of Object.entries(doc.fotos)) foto(dia, x, doc.minimo);
}

const cifras = (x, cuales) => cuales.every((k) => x[k] === null || Number.isFinite(x[k]));
function cuadros({ planta, abastecimiento, referencia, internacional }) {
  const PREVIOS = ['precio', 'semana', 'mes', 'anio'];
  exige(planta.filas.every((x) => x.planta && esLugar(x.departamento) && esProducto(x.producto) && cifras(x, PREVIOS)), 'una fila de precios en planta vino incompleta');
  exige(referencia.filas.every((x) => esLugar(x.departamento) && esProducto(x.producto) && cifras(x, PREVIOS)), 'una fila del promedio semanal vino incompleta');
  exige(abastecimiento.filas.every((x) => esProducto(x.producto) && cifras(x, ['demanda', 'demandaAntes', 'importado', 'dias', 'usual'])), 'una fila de abastecimiento vino incompleta');
  exige(internacional.diesel.every(([f, a, b]) => esFecha(f) && Number.isFinite(a) && Number.isFinite(b)), 'la cotización del diésel vino incompleta');
}

/** Devuelve el documento listo para dibujar, o falla diciendo qué le falta. */
export function revisa(doc) {
  exige(doc?.schema === ESQUEMA, `vino con otro formato (${doc?.schema})`);
  exige(['fuentes', 'fechas'].every((k) => Array.isArray(doc[k])) && Number.isInteger(doc.minimo) && doc.minimo >= 5, 'le faltan listas o el mínimo de establecimientos');
  fuentes(doc);
  series(doc);
  cuadros(doc);
  return doc;
}
