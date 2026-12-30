// Revisa el documento de «Alimentos y cosechas» antes de dibujar nada. Lo que falta tiene que notarse: si no llega un departamento, la página
// lo dice y no muestra un mapa de 24 como si fuera completo. Un número que no llega queda en null, que se lee «sin dato», y nunca en 0.
import { DEP_NAMES } from '../../lib/departamentos.js';

export const ESQUEMA = 'tablero-alimentos/2';
export const FUENTES = ['precio', 'carnes', 'lima', 'produccion', 'consumo'];
const TIPOS = ['precio', 'carne', 'envio'], FECHA = /^\d{4}-\d{2}-\d{2}$/;

const exige = (bien, que) => { if (!bien) throw new Error(`precios.json no se puede usar: ${que}`); };
const esFecha = (f) => typeof f === 'string' && FECHA.test(f) && !Number.isNaN(Date.parse(f));
const numero = (v) => (Number.isFinite(v) ? v : null);
const conCifras = (x, cuales) => ({ ...x, ...Object.fromEntries(cuales.map((k) => [k, numero(x[k])])) });
const esDepto = (c) => Object.hasOwn(DEP_NAMES, c);

function codigos(l) {
  const van = l.map((d) => d.codigo), faltan = Object.keys(DEP_NAMES).filter((c) => !van.includes(c));
  exige(!faltan.length, `no trae ${faltan.map((c) => DEP_NAMES[c]).join(', ')}`);
  exige(van.length === new Set(van).size && van.length === Object.keys(DEP_NAMES).length, 'repite un departamento o trae uno que no existe');
}

function departamento(d) {
  exige(Array.isArray(d.alimentos) && d.alimentos.every((x) => x.n), `los alimentos de ${DEP_NAMES[d.codigo]} vienen de otra forma`);
  exige(!d.conjunto || (['cambio', 'costo', 'mas'].every((k) => Number.isFinite(d.conjunto[k])) && Array.isArray(d.conjunto.empuja)), `el conjunto de ${DEP_NAMES[d.codigo]} vino incompleto`);
  return { ...d, conjunto: d.conjunto ?? null, produccion: d.produccion ?? null, alimentos: d.alimentos.map((x) => conCifras(x, ['precio', 'mes', 'anual'])) };
}

/** La semana trae cuántos suben y cuántos bajan: un 0 a secas puede esconder a varios que suben y varios que bajan. */
function semana(s) {
  if (!s) return null;
  exige(['cambio', 'suben', 'bajan', 'de'].every((k) => Number.isFinite(s[k])), 'una semana vino sin cuántos suben y bajan');
  return s;
}

/** Una variación sin su cifra o de un lugar que no existe no se dibuja a medias. */
function critica(c) {
  exige(TIPOS.includes(c.tipo) && c.id && c.alimento && Number.isFinite(c.cambio), 'una variación crítica vino incompleta');
  const lugares = [...(c.tipo === 'envio' ? c.envios : [c]), ...(c.otros ?? [])];
  exige(lugares.every((x) => esDepto(x.departamento)), `«${c.alimento}» nombra un departamento que no existe`);
}

/** Básicos en riesgo y básicos que una ciudad dejó de reportar: una lista vacía dice «ninguno»; que no llegue la lista es otra cosa y se avisa. */
function riesgo(r) {
  exige(Array.isArray(r?.alimentos) && Array.isArray(r.callan), 'no trae los básicos en riesgo');
  exige(r.alimentos.every((x) => x.alimento && ['mes', 'ingreso', 'hogares'].every((k) => Number.isFinite(x[k]))), 'un básico en riesgo vino incompleto');
  exige(r.callan.every((x) => esDepto(x.departamento) && x.alimentos.length), 'un básico sin reporte no dice de dónde es');
}

/** Quiénes enviaron menos, del que más toneladas quitó al que menos: sale de los envíos, y así no se queda fuera uno que pasó a cero. */
const menosEnvian = (envios) => envios.filter((e) => e.hoy < e.antes).sort((a, b) => a.hoy - a.antes - (b.hoy - b.antes)).slice(0, 3).map((e) => ({ departamento: e.departamento, cambio: 100 * (e.hoy / e.antes - 1) }));
const conSusEnvios = (c) => (c.tipo === 'envio' ? { ...c, otros: menosEnvian(c.envios) } : c);

const conFecha = (f, id) => exige(f && esFecha(f.datosHasta) && f.maxDias > 0, `la fuente «${id}» no trae hasta qué día llega`);

/** Devuelve el documento listo para dibujar, o falla diciendo qué le falta. */
export function revisa(doc) {
  exige(doc?.schema === ESQUEMA, `vino con otro formato (${doc?.schema})`);
  exige(['departamentos', 'fuentes', 'criticas', 'alimentos'].every((k) => Array.isArray(doc[k])), 'le faltan listas');
  codigos(doc.departamentos);
  FUENTES.forEach((id) => conFecha(doc.fuentes.find((x) => x.id === id), id));
  doc.criticas.forEach(critica);
  riesgo(doc.riesgo);
  return { ...doc, criticas: doc.criticas.map(conSusEnvios), porCiudad: doc.porCiudad ?? {}, alimentos: doc.alimentos.map((x) => ({ ...conCifras(x, ['precio', 'mes', 'anual']), semana: semana(x.semana) })), departamentos: doc.departamentos.map(departamento) };
}

/** El mapa del país, o un error: con otra forma, el dibujo fallaría más tarde y nadie lo atraparía. */
export function revisaMapa(m) {
  const bien = Array.isArray(m?.departments) && m.departments.length === Object.keys(DEP_NAMES).length && m.departments.every((x) => esDepto(x.code) && x.d && x.label) && m.width > 0 && m.height > 0;
  if (!bien) throw new Error('llegó con otra forma');
  return m;
}
