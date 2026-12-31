// Dónde está lo que cuenta cada número grande: la lista entera, con departamento, provincia y distrito, y sus pines en el mapa.
// El número y su lista salen de las mismas filas; si no suman igual, se dice. Funciones puras, sin HTML.
import { DEP_NAMES } from '../lib/departamentos.js';
import { fmtNumber } from '../lib/format.js';
import { deptoDe, n, semanaDe } from './capas.js';
import { sonPocos } from './cifras.js';
import { PROVINCIA } from './lugares-peru.js';
import { eventosDe } from './reciente.js';
import { danadaPorHuaico, danosDe, distritosDe } from './temas.js';
import { lugaresDeVia, seguros } from './vias.js';

const vivo = (i) => i.estado === 'vigente';
const alta = (i) => vivo(i) && i.rango >= 2;
const sinParentesis = (nombre) => nombre.replace(/ \([^()]*\)$/, '');

/** Un hecho suelto con su lugar, hasta donde la fuente lo diga. */
export const suelto = (i) => ({ codigo: i.ambito.codigo, depto: deptoDe(i.ambito), provincia: ['provincia', 'distrito'].includes(i.ambito.nivel) ? PROVINCIA[i.ambito.codigo.slice(0, 4)] || '' : '',
  lugar: i.ambito.nivel === 'departamento' ? '' : i.ambito.nivel === 'provincia' ? '' : sinParentesis(i.ambito.nombre), que: i.nombre, nivel: i.nivel?.texto || '', rango: i.rango, valor: 1, hora: i.datosHasta, enlace: i.enlace, quien: i.institucion });
const sueltos = (lista, sirve) => lista.filter(sirve).map(suelto).sort((a, b) => (b.rango ?? 0) - (a.rango ?? 0) || String(b.hora).localeCompare(String(a.hora)) || a.codigo.localeCompare(b.codigo));

const cuantos = (i) => (i.valor === null ? sonPocos(i) && 'menos de 5' : fmtNumber(i.valor));
/** El conteo de un departamento, escrito. Un lugar de la lista nunca vale cero: cero aquí es «menos de 5, sin número». */
export const enCuenta = (v) => (v ? fmtNumber(v) : '<5');
const deSemana = (i, unidad) => (/en la semana$/.test(unidad) ? semanaDe(i) : '');
/** Un conteo por departamento: ahí el valor es cuántos, y no hay nada más fino. ``mas``: otra familia que se dice al lado. */
function porDepto(lista, familia, unidad, mas) {
  const otra = new Map(mas ? lista.filter((i) => i.familia === mas[0]).map((i) => [i.ambito.codigo, cuantos(i)]) : []);
  return lista.filter((i) => i.familia === familia && i.ambito.nivel === 'departamento' && i.valor !== 0 && cuantos(i))
    .map((i) => ({ ...suelto(i), valor: i.valor ?? 0, que: [`${cuantos(i)} ${unidad}${deSemana(i, unidad)}`, otra.get(i.ambito.codigo) && `${otra.get(i.ambito.codigo)} ${mas[1]}`].filter(Boolean).join('; ') }))
    .sort((a, b) => b.valor - a.valor);
}
/** Si no llegó el detalle, al menos cuántos hay en cada departamento. */
const oConteo = (suyos, lista, familia, unidad) => (suyos.length ? suyos : porDepto(lista.filter(vivo), familia, unidad));
const SOLO_PAIS = 'La fuente solo da el total del país: no se sabe en qué departamentos.';
const FALLECIDOS = 'fallecidos en el año';

const SIN_ESSALUD = 'Son hospitales del MINSA y de los gobiernos regionales; EsSalud y las clínicas no informan aquí.';
/** Los hospitales con camas ocupadas por dengue. El distrito va en el identificador, y el nombre lo trae entre paréntesis. */
function hospitales(lista) {
  return lista.filter((i) => i.familia === 'camas-dengue-hospital' && i.valor).map((i) => {
    const codigo = i.id.split(':')[1];
    return { ...suelto({ ...i, ambito: { nivel: 'distrito', codigo, nombre: i.ambito.nombre } }), valor: i.valor, que: `${fmtNumber(i.valor)} camas ocupadas por dengue` };
  }).sort((a, b) => b.valor - a.valor);
}

const diaDe = (i) => /COEN del ([\d/, ]+)$/.exec(i.nombre)?.[1] || 'sin día';
/** «50 viviendas destruidas (24/12)»: con el día de su reporte, que puede ser anterior al de los demás. */
const viviendas = (i) => `${n(i.valor, 'vivienda destruida', 'viviendas destruidas')} (${diaDe(i)})`;
/** Las viviendas destruidas (u otro daño) de cada distrito y, de su departamento, las que ningún distrito suyo cuenta: Map de código a indicador. */
function conViviendas(lista, peligro, familia = `viviendas-destruidas-${peligro}`) {
  const son = lista.filter((i) => i.familia === familia && vivo(i) && i.ambito.nivel !== 'nacional');
  const enDistritos = (depto) => son.filter((i) => i.ambito.nivel === 'distrito' && i.ambito.codigo.startsWith(depto)).reduce((a, i) => a + i.valor, 0);
  const quedan = son.map((i) => (i.ambito.nivel === 'distrito' ? i : { ...i, valor: i.valor - enDistritos(i.ambito.codigo) }));
  return new Map(quedan.filter((i) => i.valor > 0).map((i) => [i.ambito.codigo, i]));
}
const conDepto = ({ codigo, nivel }, nombre) => (nivel === 'distrito' ? `${sinParentesis(nombre)} (${DEP_NAMES[codigo.slice(0, 2)]})` : `${nombre}, sin precisar el distrito`);
/** Los lugares con viviendas destruidas que no están en la lista van en la nota: la lista y sus pines cuentan personas. No dice que ahí no
 * murió nadie: el reporte puede dar los fallecidos solo por departamento. */
const otrasViviendas = (peligro) => (lista) => {
  const ya = new Set(victimas(peligro)(lista).map((x) => x.codigo));
  const otras = [...conViviendas(lista, peligro)].filter(([codigo]) => !ya.has(codigo)).map(([, i]) => i).sort((a, b) => b.valor - a.valor);
  return otras.length ? ` También hay viviendas destruidas en: ${otras.map((i) => `${conDepto(i.ambito, i.ambito.nombre)}, ${fmtNumber(i.valor)} (${diaDe(i)})`).join('; ')}.` : '';
};
const VACIO = 'No hay ninguno en lo que se leyó.';
/** Sin ningún lugar con víctimas no se pinta la nota, y las viviendas van aquí. */
const sinVictimas = (peligro) => (lista) => `${VACIO}${otrasViviendas(peligro)(lista)}`;
/** Fallecidos y desaparecidos por distrito y, donde el reporte no lo dice, por departamento. */
const victimas = (peligro) => (lista) => {
  const de = (familia) => lista.filter((i) => i.familia === `${familia}-${peligro}` && vivo(i) && i.valor > 0 && i.ambito.nivel !== 'nacional');
  const lugares = new Map();
  for (const [familia, dice] of [['fallecidos', ['fallecido', 'fallecidos']], ['desaparecidos', ['desaparecido', 'desaparecidos']]]) for (const i of de(familia)) {
    const x = lugares.get(i.ambito.codigo) || lugares.set(i.ambito.codigo, { ...suelto(i), valor: 0, dichos: [] }).get(i.ambito.codigo);
    if (familia === 'fallecidos') x.valor = i.valor;
    x.dichos.push(n(i.valor, ...dice));
  }
  for (const [codigo, i] of conViviendas(lista, peligro)) lugares.get(codigo)?.dichos.push(viviendas(i));
  const conDistrito = new Set([...lugares.keys()].filter((c) => c.length > 2).map((c) => c.slice(0, 2)));
  return [...lugares].filter(([c]) => c.length > 2 || !conDistrito.has(c)).map(([, { dichos, ...x }]) => ({ ...x, que: dichos.join('; ') })).sort((a, b) => b.valor - a.valor);
};
/** Dónde fue lo que la tarjeta da en grande: las viviendas o, si ningún reporte las da, las personas. */
const danos = (peligro) => (lista) => {
  const [[pais, uno, varios] = []] = danosDe(lista, peligro);
  return pais ? [...conViviendas(lista, peligro, pais.familia).values()].map((i) => ({ ...suelto(i), valor: i.valor, que: `${n(i.valor, uno, varios)} (${diaDe(i)})` })).sort((a, b) => b.valor - a.valor) : [];
};
const DEL_COEN = 'Es un mínimo: suma los reportes del COEN que se leyeron desde la fecha que dice, y no toda la temporada. Son cifras preliminares: un reporte nuevo puede corregirlas.';

/** El MTC anota cada daño, y varios caen dentro de otro: se dice en cuántos lugares son, si son menos que los registros. */
function seSuperponen(cierres) {
  const k = lugaresDeVia(cierres);
  if (!seguros(cierres)) return `Son ${cierres.length} registros del MTC en al menos ${k} ${k === 1 ? 'lugar' : 'lugares'}: algunos no dicen el kilómetro y pueden ser el mismo cierre. `;
  return k < cierres.length ? `Son ${cierres.length} registros del MTC en ${k} lugares, porque algunos caen dentro de otro más largo. ` : '';
}

/** Los rojos que cuenta la tarjeta y, después, los naranjas; si a ella le falta el nivel de todos, los que sí se conocen. */
function enQuebradas(l) {
  const { son } = distritosDe(l);
  return sueltos(son.length ? son : l.filter((i) => i.familia === 'aviso-quebradas'), alta);
}
/** Por número: la capa que va debajo de los pines, qué se lista y qué hay que saber de esa lista. */
/** La medida con las muertes de cada enfermedad que las da por semana. */
export const FALLECIDOS_DE = { dengue: 'dengue-muertes', leptospirosis: 'leptospirosis-muertes' };
const DE = {
  dengue: { capa: 'dengue', lee: (l) => porDepto(l, 'dengue-se', 'casos en la semana', ['dengue-muertes', FALLECIDOS]), nota: 'El CDC da el dato por departamento. Si son menos de 5 personas, el Tablero no muestra el número.' },
  leptospirosis: { capa: 'leptospirosis', lee: (l) => porDepto(l, 'leptospirosis-se', 'casos en la semana', ['leptospirosis-muertes', FALLECIDOS]), nota: 'El CDC da el dato por departamento. Si son menos de 5 personas, el Tablero no muestra el número.' },
  diarreas: { capa: 'diarreas', lee: (l) => porDepto(l, 'diarreas-se', 'episodios en la semana', ['diarreas-muertes', FALLECIDOS]) },
  neumonias: { capa: null, lee: () => [], vacio: SOLO_PAIS },
  respiratorias: { capa: 'respiratorias', lee: (l) => porDepto(l.map((i) => (i.familia === 'respiratorias-razon' ? { ...i, valor: Math.round(i.valor / 100) } : i)), 'respiratorias-razon', 'episodios por cada 100 niños menores de 5, en el año'), prefijo: 'Por cada 100 niños en el año', nota: 'Por departamento el CDC no da los casos de la semana, sino cuántos episodios hubo en el año por cada niño.' },
  'victimas-huaicos': { capa: 'quebradas', lee: victimas('huaicos'), vacio: sinVictimas('huaicos'), nota: (l) => `${DEL_COEN}${otrasViviendas('huaicos')(l)} Debajo va el aviso de posible huaico.` },
  'victimas-lluvias': { capa: 'lluvia', lee: victimas('lluvias'), vacio: sinVictimas('lluvias'), nota: (l) => `${DEL_COEN}${otrasViviendas('lluvias')(l)}` },
  'danos-huaicos': { capa: 'quebradas', lee: danos('huaicos'), porValor: true, vacio: 'Ningún reporte leído dice en qué lugar.', nota: DEL_COEN },
  lagunas: { capa: 'lagunas', lee: (l) => sueltos(l, (i) => i.familia === 'laguna' && i.rango > 0), vacio: 'Ninguna laguna leída está en amarillo, naranja o rojo.', nota: 'El color es el del INAIGEM, que vigila cinco lagunas. Un nivel alto no es un desborde.' },
  rios: { capa: 'rios', lee: (l) => sueltos(l, (i) => i.familia === 'rio-estacion' && alta(i)), nota: 'Cada punto es la estación que mide el río; no confirma un desborde.' },
  lluvia: { capa: 'lluvia', lee: (l) => sueltos(l, (i) => i.familia === 'aviso-lluvia' && i.ambito.nivel === 'provincia' && alta(i)), nota: 'Una provincia lleva el nivel de su peor distrito.' },
  'huaicos-vias': { capa: 'quebradas', lee: (l) => sueltos(l, (i) => vivo(i) && danadaPorHuaico(i)), nota: (l) => `${seSuperponen(l.filter((i) => vivo(i) && danadaPorHuaico(i)))}El MTC cuenta tramos de vía, no huaicos: en un tramo puede haber muchos. Debajo de los pines va el aviso de posible huaico. El pin va en el centro del distrito: el MTC da la vía y el kilómetro.` },
  quebradas: { capa: 'quebradas', lee: enQuebradas, cuenta: (x) => x.rango === 3, enMapa: (que) => que.replace(/ en rojo$/, ' naranja o rojo'), nota: 'El número cuenta solo los de nivel rojo. Aquí van también los de nivel naranja.' },
  agua: { capa: 'agua', lee: (l) => oConteo(eventosDe(l, 'corte-imprevisto', 'corte-programado').map(suelto), l, 'agua-cortes', 'cortes en curso'), nota: 'El pin va en el centro del distrito.' },
  luz: { capa: 'luz', lee: (l) => porDepto(l, 'luz-cortes', 'cortes registrados en 24 horas').map((x) => (x.valor === 1 ? { ...x, que: '1 corte registrado en 24 horas' } : x)), porValor: true, nota: 'Un corte que toca dos departamentos va en los dos. Cada corte, con su lugar y su retorno, está en «Electricidad», en Detalle.' },
  transporte: { capa: 'transporte', lee: (l) => oConteo(sueltos(l, (i) => i.familia === 'tramo' && vivo(i)), l, 'vias', 'tramos cerrados'), nota: (l) => `${seSuperponen(l.filter((i) => i.familia === 'tramo' && vivo(i)))}Son los tramos cerrados. Las de paso restringido están en «Vías», en Detalle.` },
  camas: { capa: 'camas', lee: (l) => porDepto(l, 'camas-disponibles', 'camas libres', ['camas-uci-disponibles', 'de cuidados intensivos']), nota: SIN_ESSALUD },
  uviclin: { capa: 'uviclin', lee: (l) => porDepto(l, 'camas-uviclin-libres', 'camas libres', ['camas-uviclin', 'en total']), nota: SIN_ESSALUD },
  'camas-dengue': { capa: 'uviclin', lee: hospitales, nota: `Un pin por hospital con 5 o más camas ocupadas por dengue: los de menos no traen el número. ${SIN_ESSALUD}` },
  medicinas: { capa: 'medicinas', lee: (l) => sueltos(l, (i) => i.familia === 'medicina-falta' && vivo(i)), nota: 'Son los lugares donde la Contraloría encontró que faltan medicinas, vacunas o insumos. Visita pocos: no quiere decir que solo falten ahí.' },
};
export const capaDe = ({ id, donde }) => (donde || DE[id])?.capa || null;

/** {lugares, nota, vacio, porValor}: todo lo que cuenta ese número. ``porValor``: cada lugar trae una cantidad, y no es un hecho suelto. Uno
 * que eligió la persona trae los suyos (formulas.js). */
export function dondeDe({ id, donde }, filas) {
  if (donde) return donde;
  const { lee, porValor = false, nota = '', vacio = VACIO } = DE[id] || { lee: () => [], vacio: 'Esta página todavía no sabe dónde.' };
  const lista = filas.flatMap((f) => f.lista), lugares = lee(lista);
  const dice = (x) => (typeof x === 'function' ? x(lista) : x);
  return { lugares, nota: dice(nota), vacio: dice(vacio), porValor: porValor || lugares.some((x) => x.valor !== 1) };
}

/** Cómo se llama lo que se ve en el mapa y en su lista: de «cuánto creció» se ven los casos de cada lugar, y no cuánto creció ahí. */
export const loDelMapa = (x) => x.donde?.que || DE[x.id]?.enMapa?.(x.que) || x.que;
/** Los departamentos de una lista, del que más tiene al que menos: [{codigo, nombre, valor, dice}]. ``dice``: la cifra escrita; un porcentaje o
 * una tasa trae la suya, porque ahí el valor solo cuenta lugares. */
export function porDepartamento(lugares) {
  const m = new Map();
  for (const x of lugares) m.set(x.depto, { valor: (m.get(x.depto)?.valor || 0) + x.valor, dice: m.has(x.depto) ? '' : x.dice });
  return [...m].map(([codigo, { valor, dice }]) => ({ codigo, nombre: DEP_NAMES[codigo] || 'Sin precisar', valor, dice: dice || enCuenta(valor) })).sort((a, b) => b.valor - a.valor || a.nombre.localeCompare(b.nombre, 'es'));
}

/** «7 departamentos con…» y «1 departamento con…»: ya los cuenta. */
const CUENTA_DEPTOS = /^departamentos? /;
/** Una enfermedad va en grande desde noviembre y sus departamentos, por la última semana: sin decirlo, parecerían partes de ese total. */
const deSuSemana = ({ suma, enSemana }) => (suma && enSemana ? `Semana ${enSemana.split(':')[0]}` : '');
/** Los lugares que suma el número. El de huaicos cuenta solo los rojos: los naranjas, en su ventana y en el mapa. */
const queSuma = ({ id, donde }) => (donde ? null : DE[id]?.cuenta) || (() => true);
/** Lo que va debajo de un número en la versión con departamentos: {hay, que, lugares}. ``hay`` es falso si nadie lo publica por lugar. Un
 * número que ya cuenta departamentos no se reparte entre ellos, y una fórmula que no cuenta ni suma, tampoco: ``callado``. */
export function desglosa(numero, filas) {
  if ((numero.donde && !numero.donde.reparte) || CUENTA_DEPTOS.test(numero.que)) return { hay: false, que: '', lugares: [], callado: true };
  const hay = Boolean(numero.donde || capaDe(numero));
  return { hay, que: DE[numero.id]?.prefijo || deSuSemana(numero), lugares: hay ? porDepartamento(dondeDe(numero, filas).lugares.filter(queSuma(numero))) : [] };
}

/** «La lista trae 22 de los 24»: si el número y su lista no suman igual, quien lee tiene que saberlo. */
export function noSuma(numero, { lugares, porValor }) {
  const dice = Number(String(numero.grande).replace(/\D/g, ''));
  if (numero.tramo || porValor || (numero.donde && !numero.donde.cuenta) || !numero.hay || !lugares.length || CUENTA_DEPTOS.test(numero.que) || dice === lugares.length) return '';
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
const nombreDe = (x, codigo) => (codigo.length > 2 && (x.lugar || x.provincia)) || DEP_NAMES[x.depto];
function junta(lugares, clave, sitio) {
  const m = new Map();
  for (const x of lugares) {
    const k = clave(x), antes = m.get(k);
    if (antes) antes.valor += x.valor;
    else m.set(k, { xy: sitio(k, x.depto), depto: x.depto, valor: x.valor, nombre: nombreDe(x, k) });
  }
  return [...m.values()].filter((p) => p.xy);
}
/** [{xy, depto, nombre, valor}], el más grande primero para que no tape a los demás. ``estaciones``: código → [latitud, longitud]. */
export function pinesDe({ lugares, porValor }, pais, estaciones) {
  const sitio = sitioDe(pais, estaciones), cerca = junta(lugares, (x) => x.codigo, sitio);
  const son = porValor || cerca.length > CABEN ? junta(lugares, (x) => x.depto, sitio) : cerca;
  return son.sort((a, b) => b.valor - a.valor);
}
