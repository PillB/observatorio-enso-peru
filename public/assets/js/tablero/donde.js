// Dónde está lo que cuenta cada número grande: la lista entera, con departamento, provincia y distrito, y sus pines en el mapa.
// El número y su lista salen de las mismas filas; si no suman igual, se dice. Funciones puras, sin HTML.
import { DEP_NAMES } from '../lib/departamentos.js';
import { fmtNumber } from '../lib/format.js';
import { PROVINCIA } from './lugares-peru.js';
import { eventosDe } from './reciente.js';
import { danadaPorHuaico } from './temas.js';

const vivo = (i) => i.estado === 'vigente';
const alta = (i) => vivo(i) && i.rango >= 2;
const CODIGO = new Map(Object.entries(DEP_NAMES).map(([codigo, nombre]) => [nombre, codigo]));
/** Una estación no trae el código de su departamento: lo dice entre paréntesis, «Tambogrande (Piura)». */
const deptoDe = ({ nivel, codigo, nombre }) => (nivel === 'estacion' ? CODIGO.get(/\(([^()]+)\)$/.exec(nombre)?.[1]) || '' : codigo.slice(0, 2));
const sinParentesis = (nombre) => nombre.replace(/ \([^()]*\)$/, '');

/** Un hecho suelto con su lugar, hasta donde la fuente lo diga. */
const suelto = (i) => ({ codigo: i.ambito.codigo, depto: deptoDe(i.ambito), provincia: ['provincia', 'distrito'].includes(i.ambito.nivel) ? PROVINCIA[i.ambito.codigo.slice(0, 4)] || '' : '',
  lugar: i.ambito.nivel === 'departamento' ? '' : i.ambito.nivel === 'provincia' ? '' : sinParentesis(i.ambito.nombre), que: i.nombre, nivel: i.nivel?.texto || '', rango: i.rango, valor: 1, hora: i.datosHasta, enlace: i.enlace, quien: i.institucion });
const sueltos = (lista, sirve) => lista.filter(sirve).map(suelto).sort((a, b) => (b.rango ?? 0) - (a.rango ?? 0) || String(b.hora).localeCompare(String(a.hora)) || a.codigo.localeCompare(b.codigo));

/** Un conteo por departamento: ahí el valor es cuántos, y no hay nada más fino. ``mas``: otra familia que se dice al lado. */
function porDepto(lista, familia, unidad, mas) {
  const otra = new Map(mas ? lista.filter((i) => i.familia === mas[0] && i.valor !== null).map((i) => [i.ambito.codigo, i.valor]) : []);
  return lista.filter((i) => i.familia === familia && i.ambito.nivel === 'departamento' && i.valor > 0)
    .map((i) => ({ ...suelto(i), valor: i.valor, que: [`${fmtNumber(i.valor)} ${unidad}`, otra.has(i.ambito.codigo) && `${fmtNumber(otra.get(i.ambito.codigo))} ${mas[1]}`].filter(Boolean).join('; ') }))
    .sort((a, b) => b.valor - a.valor);
}
/** Si no llegó el detalle, al menos cuántos hay en cada departamento. */
const oConteo = (suyos, lista, familia, unidad) => (suyos.length ? suyos : porDepto(lista.filter(vivo), familia, unidad));
const SOLO_PAIS = 'La fuente solo da el total del país: no se sabe en qué departamentos.';
const FALLECIDOS = 'fallecidos en el año';

/** Por número: la capa que va debajo de los pines, qué se lista y qué hay que saber de esa lista. */
const DE = {
  dengue: { capa: 'dengue', lee: (l) => porDepto(l, 'dengue-se', 'casos en la semana', ['dengue-muertes', FALLECIDOS]), nota: 'El CDC lo publica aquí por departamento.' },
  leptospirosis: { capa: 'leptospirosis', lee: (l) => porDepto(l, 'leptospirosis-se', 'casos en la semana', ['leptospirosis-muertes', FALLECIDOS]), nota: 'El CDC lo publica aquí por departamento.' },
  diarreas: { capa: 'diarreas', prefijo: 'episodios en el año', lee: (l) => porDepto(l, 'diarreas-casos', 'episodios en el año') },
  respiratorias: { capa: null, lee: () => [], vacio: SOLO_PAIS },
  rios: { capa: 'rios', lee: (l) => sueltos(l, (i) => i.familia === 'rio-estacion' && alta(i)), nota: 'Cada punto es la estación que mide el río; no confirma un desborde.' },
  lluvia: { capa: 'lluvia', lee: (l) => sueltos(l, (i) => i.familia === 'aviso-lluvia' && i.ambito.nivel === 'provincia' && alta(i)), nota: 'Una provincia lleva el nivel de su peor distrito.' },
  'huaicos-vias': { capa: 'quebradas', lee: (l) => sueltos(l, (i) => vivo(i) && danadaPorHuaico(i)), nota: 'Debajo de los pines va el aviso de posible huaico. El pin va en el centro del distrito: el MTC da la vía y el kilómetro.' },
  quebradas: { capa: 'quebradas', lee: (l) => sueltos(l, (i) => i.familia === 'aviso-quebradas' && alta(i)) },
  agua: { capa: 'agua', lee: (l) => oConteo(eventosDe(l, 'corte-imprevisto', 'corte-programado').map(suelto), l, 'agua-cortes', 'cortes en curso'), nota: 'El pin va en el centro del distrito.' },
  transporte: { capa: 'transporte', lee: (l) => oConteo(sueltos(l, (i) => i.familia === 'tramo' && vivo(i)), l, 'vias', 'vías cerradas'), nota: 'Son las vías cerradas. Las de paso restringido están en «Vías», en Detalle.' },
  camas: { capa: null, lee: (l) => porDepto(l, 'camas-dengue-libres', 'camas libres', ['camas-dengue', 'habilitadas']), vacio: 'Todavía no se lee el panel de camas para dengue. Las camas de todo el hospital no las publica ninguna institución.' },
  medicinas: { capa: 'medicinas', lee: (l) => sueltos(l, (i) => i.familia === 'medicina-falta' && vivo(i)), nota: 'La Contraloría visita pocos establecimientos: donde no hay nota, no se sabe.' },
};
export const capaDe = (id) => DE[id]?.capa || null;

/** {lugares, nota, vacio, porValor}: todo lo que cuenta ese número. ``porValor``: cada lugar trae una cantidad, y no es un hecho suelto. */
export function dondeDe(id, filas) {
  const { lee, nota = '', vacio = 'Hoy no hay ninguno.' } = DE[id] || { lee: () => [], vacio: 'Esta página todavía no sabe dónde.' };
  const lugares = lee(filas.flatMap((f) => f.lista));
  return { lugares, nota, vacio, porValor: lugares.some((x) => x.valor !== 1) };
}

/** Los departamentos de una lista, del que más tiene al que menos: [{codigo, nombre, valor}]. */
export function porDepartamento(lugares) {
  const m = new Map();
  for (const x of lugares) m.set(x.depto, (m.get(x.depto) || 0) + x.valor);
  return [...m].map(([codigo, valor]) => ({ codigo, nombre: DEP_NAMES[codigo] || 'Sin precisar', valor })).sort((a, b) => b.valor - a.valor || a.nombre.localeCompare(b.nombre, 'es'));
}

/** Lo que va debajo de un número en la versión con departamentos: {hay, que, lugares}. ``hay`` es falso si nadie lo publica por lugar. Un
 * número que ya cuenta departamentos no se reparte entre ellos. */
export function desglosa(numero, filas) {
  const hay = Boolean(capaDe(numero.id)) && !/^departamentos/.test(numero.que);
  return { hay, que: DE[numero.id]?.prefijo || '', lugares: hay ? porDepartamento(dondeDe(numero.id, filas).lugares) : [] };
}

/** «La lista trae 22 de los 24»: si el número y su lista no suman igual, quien lee tiene que saberlo. */
export function noSuma(numero, { lugares, porValor }) {
  const dice = Number(String(numero.grande).replace(/\D/g, ''));
  if (porValor || !numero.hay || !lugares.length || /^departamentos/.test(numero.que) || dice === lugares.length) return '';
  return `El número dice ${numero.grande} y la fuente detalla ${fmtNumber(lugares.length)}.`;
}

// --- Los pines ------------------------------------------------------------------------------------------------------------

/** Más pines que estos se tapan entre sí: va uno por departamento, con cuántos hay. */
const CABEN = 60;
const sitioDe = (pais, estaciones) => (codigo, depto) => {
  const e = estaciones?.[codigo], p = pais.lonLat;
  if (e && p) return [(e[1] - p.lon0) * p.k * p.cos, (p.lat1 - e[0]) * p.k];
  return (codigo.length > 2 && pais.points?.[codigo]) || pais.departments.find((d) => d.code === depto)?.label;
};
function junta(lugares, clave, sitio) {
  const m = new Map();
  for (const x of lugares) {
    const k = clave(x), antes = m.get(k), xy = antes?.xy || sitio(k, x.depto);
    if (xy) m.set(k, { xy, depto: x.depto, valor: (antes?.valor || 0) + x.valor, nombre: antes?.nombre || (k.length > 2 && (x.lugar || x.provincia)) || DEP_NAMES[x.depto] });
  }
  return [...m.values()];
}
/** [{xy, depto, nombre, valor}], el más grande primero para que no tape a los demás. ``estaciones``: código → [latitud, longitud]. */
export function pinesDe({ lugares, porValor }, pais, estaciones) {
  const sitio = sitioDe(pais, estaciones), cerca = junta(lugares, (x) => x.codigo, sitio);
  const son = porValor || cerca.length > CABEN ? junta(lugares, (x) => x.depto, sitio) : cerca;
  return son.sort((a, b) => b.valor - a.valor);
}
