// Revisa el documento de «Alimentos y combustibles» antes de calcular nada. Lo que falta tiene que notarse: si no llega un departamento, la
// página lo dice y no muestra una lista de 24 como si fuera completa. Un número que no llega queda en null, que se lee «sin dato», y nunca en 0.
import { DEP_NAMES } from '../../lib/departamentos.js';

export const ESQUEMA = 'tablero-alimentos/1';
const REDES = ['conectado', 'sin_via'], ESTADOS = ['abierta', 'restringida', 'cerrada'], FECHA = /^\d{4}-\d{2}-\d{2}$/;
const AREAS = ['bajo', 'medio', 'alto', 'muyAlto'];

const exige = (bien, que) => { if (!bien) throw new Error(`panorama.json no se puede usar: ${que}`); };
const esFecha = (f) => typeof f === 'string' && FECHA.test(f) && !Number.isNaN(Date.parse(f));
const numero = (v) => (Number.isFinite(v) ? v : null);

function codigos(l) {
  const van = l.map((d) => d.codigo), faltan = Object.keys(DEP_NAMES).filter((c) => !van.includes(c));
  exige(!faltan.length, `no trae ${faltan.map((c) => DEP_NAMES[c]).join(', ')}`);
  exige(van.length === new Set(van).size && van.length === Object.keys(DEP_NAMES).length, 'repite un departamento o trae uno que no existe');
}

function vias(d) {
  const { red, entradas } = d.acceso ?? {}, de = DEP_NAMES[d.codigo];
  exige(REDES.includes(red) && Array.isArray(entradas), `las vías de ${de} vienen de otra forma`);
  exige(entradas.every((e) => ESTADOS.includes(e.estado) && Object.hasOwn(DEP_NAMES, e.desde)), `una entrada de ${de} trae un estado desconocido`);
  exige(red === 'sin_via' || entradas.length > 0, `${de} no trae sus entradas`);
}

const conAreas = (l) => (Array.isArray(l) ? l.filter((c) => AREAS.every((k) => Number.isFinite(c[k]))) : []);
function limpio(d) {
  exige(Array.isArray(d.emergencia), `faltan las emergencias de ${DEP_NAMES[d.codigo]}`);
  exige(d.produccion === null || Array.isArray(d.produccion?.caidas), `la producción de ${DEP_NAMES[d.codigo]} viene de otra forma`);
  const cultivos = conAreas(d.cultivos), serie = (d.canasta?.serie ?? []).filter(Number.isFinite);
  return { ...d, canasta: { ...d.canasta, familia: numero(d.canasta?.familia), anual: numero(d.canasta?.anual), serie }, inseguridad: numero(d.inseguridad), cultivos: cultivos.length ? cultivos : null };
}

const conFecha = (f, id) => exige(f && esFecha(f.datosHasta) && f.maxDias > 0, `la fuente «${id}» no trae hasta qué día llega`);

/** Devuelve el documento listo para calcular, o falla diciendo qué le falta. ``ids``: las fuentes que usan los temas. */
export function revisa(doc, ids) {
  exige(doc?.schema === ESQUEMA, `vino con otro formato (${doc?.schema})`);
  exige(['departamentos', 'fuentes', 'hechos'].every((k) => Array.isArray(doc[k])), 'le faltan listas');
  codigos(doc.departamentos);
  doc.departamentos.forEach(vias);
  ids.forEach((id) => conFecha(doc.fuentes.find((x) => x.id === id), id));
  exige(Number.isFinite(doc.nacional?.canasta?.anual) && Array.isArray(doc.nacional.emergencia), 'faltan las cifras del país');
  return { ...doc, departamentos: doc.departamentos.map(limpio) };
}

/** El mapa del país, o un error: con otra forma, el dibujo fallaría más tarde y nadie lo atraparía. */
export function revisaMapa(m) {
  const bien = Array.isArray(m?.departments) && m.departments.length === Object.keys(DEP_NAMES).length && m.departments.every((x) => Object.hasOwn(DEP_NAMES, x.code) && x.d && x.label) && m.width > 0 && m.height > 0;
  if (!bien) throw new Error('llegó con otra forma');
  return m;
}
