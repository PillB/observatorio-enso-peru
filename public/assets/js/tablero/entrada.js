// La puerta de lo que manda el robot: lo que no puede ser cierto no pasa, y así ninguna cifra, suma, mapa ni color lo usa. El robot ya rechaza
// casi todo esto; aquí se mira otra vez porque un documento cortado o a medio escribir también llega. Funciones puras.
import { DEP_NAMES } from '../lib/departamentos.js';

const DIA = 86400000;
/** Un reporte puede llevar la hora de su cierre, que cae unas horas después de que se leyó. Más de un día es un error. */
const esFecha = ({ datosHasta }, generado) => { const t = Date.parse(datosHasta); return Number.isFinite(t) && !(t - generado > DIA) && esDelCalendario(datosHasta); };
/** El navegador lee «30 de febrero» como 2 de marzo. */
const existe = (dia) => { const t = Date.parse(`${dia}T00:00:00Z`); return Number.isFinite(t) && new Date(t).toISOString().startsWith(dia); };
/** Miles de indicadores repiten unos pocos días: cada uno se mira una vez. */
const DIAS_VISTOS = new Map();
function esDelCalendario(texto) {
  const [dia] = String(texto).split('T');
  if (!DIAS_VISTOS.has(dia)) DIAS_VISTOS.set(dia, existe(dia));
  return DIAS_VISTOS.get(dia);
}
/** Lo que se cuenta no baja de cero ni pasa de su total. Un cambio sí puede ser negativo, hasta −100 %. */
const ES_CAMBIO = /-cambio$/, CON_SIGNO = /%|°|anomal|índice/i;
function minimo({ id, unidad }) {
  if (ES_CAMBIO.test(id.split(':')[0])) return -100;
  return CON_SIGNO.test(unidad || '') ? -Infinity : 0;
}
const esCifra = (i) => Number.isFinite(i.valor) && i.valor >= minimo(i) && !(Number.isFinite(i.denominador) && i.valor > i.denominador);

/** «no respondió (HTTP 404)», «(omitido: …)» y «en esta corrida» son para quien arregla el robot; a quien lee le basta con que no respondió. El documento los sigue trayendo. */
export const sinCodigo = (texto) => String(texto).replace(/ \((?:HTTP \w+|omitido:[^)]*)\)| en esta corrida| de la corrida| para [\w-]+\.json/g, '');
const sin = (i, motivo) => ({ ...i, valor: null, nivel: null, estado: 'sin_dato', motivo, serie: undefined });
const SIN_LUGAR = 'un lugar sin identificar';
/** Un código que no existe no va a ningún departamento, pero su nivel se sigue viendo: callarlo escondería un rojo. */
function conLugar(i) {
  const { nivel, codigo } = i.ambito;
  return nivel === 'departamento' && !Object.hasOwn(DEP_NAMES, codigo) ? { ...i, ambito: { ...i.ambito, nombre: SIN_LUGAR } } : i;
}
function revisa(i, generado) {
  if (i.estado === 'sin_dato' || (i.datosHasta === null && i.estado !== 'vigente')) return i;
  if (!esFecha(i, generado)) return { ...sin(i, 'Llegó con una fecha que no puede ser y no se usa'), datosHasta: null };
  return i.valor === null || esCifra(i) ? i : sin(i, 'Llegó una cifra que no puede ser y no se usa');
}
const momento = (i) => Date.parse(i.datosHasta) || 0; // y no por el texto: dos horas con otra zona se ordenan mal
/** De dos filas iguales, la de peor nivel y, si empatan, la más reciente. */
const peor = (a, b) => (b.nivel?.rango ?? -1) - (a.nivel?.rango ?? -1) || momento(b) - momento(a);
function sinRepetidas(l) {
  const de = new Map();
  for (const i of l) de.set(i.id, de.has(i.id) ? [de.get(i.id), i].sort(peor)[0] : i);
  return [...de.values()];
}
/** Los indicadores del documento que se pueden usar; de los demás queda la fila, sin dato y con su motivo. */
export function queEntran({ indicadores, generadoEn }) {
  const generado = Date.parse(generadoEn);
  return sinRepetidas(indicadores.map((i) => conLugar(revisa(i.motivo ? { ...i, motivo: sinCodigo(i.motivo) } : i, generado))));
}
