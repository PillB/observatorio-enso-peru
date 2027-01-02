// El mapa de una ventana y de un tema de «Detalle»: qué capas pinta y qué lugares lleva encima. Salen de las mismas filas que su lista; lo que
// una fuente da para todo el país no tiene dónde ponerse: su mapa va sin colores y lo dice.
import { DEP_NAMES } from '../lib/departamentos.js';
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { leeCapas } from './capas.js';
import { capaDe, dondeDe, suelto } from './donde.js';
import { capaPrevista, JUNTOS, PREVISTAS } from './porvenir.js';
import { porciento } from './modelo2.js';
import { caeEn } from './zoom-niveles.js';
import { cifra } from './cifras.js';
import { zoom } from './zoom.js';

const DEPTOS = Object.keys(DEP_NAMES);
/** Una capa sin color propio: cuántos de la lista caen en cada departamento. El gris no es un nivel. */
export function deLista(titulo, lugares) {
  const cuantos = (c) => lugares.filter((x) => x.depto === c).length;
  return { id: 'lista', titulo, corte: 'departamento', niveles: 'propio', sinColor: true, finos: new Map(), deptos: new Map(DEPTOS.map((c) => { const k = cuantos(c); return [c, { rango: 0, dice: k ? `${fmtNumber(k)} en la lista` : 'nada en la lista' }]; })) };
}
export const conNombre = (x) => ({ ...x, nombre: x.lugar || x.provincia || DEP_NAMES[x.depto] });
/** Los lugares de unos indicadores. Lo del país entero no va: no tiene lugar. */
export const lugaresDe = (lista) => lista.map(suelto).filter((x) => DEP_NAMES[x.depto]).map(conNombre);
/** Cada vía cerrada, con su triángulo. */
export const deVias = (cerradas = []) => cerradas.map((c) => ({ codigo: c.codigo, depto: c.codigo.slice(0, 2), nombre: c.lugar, que: [c.via, c.km, c.que].filter(Boolean).join(', '), marca: 'via', enlace: c.enlace, quien: 'MTC', ...(c.punto && { punto: c.punto }) }));

const SOLO_PAIS = 'Su fuente no dice en qué departamento. El mapa sirve para ubicarse: lleva los distritos, los ríos y los sitios de cada ciudad, sin repartir este dato.';
/** El mapa de lo que no tiene lugar, o no llegó hoy: va sin colores, y dice por qué. ``capa``: la que falta, si es eso. */
export const sinLugar = (capa) => ({ id: 'sin-lugar', titulo: capa?.titulo || 'Sin lugar', corte: 'departamento', niveles: 'propio', sinColor: true, finos: new Map(), deptos: new Map(), aclara: capa ? `Sin dato por lugar: ${capa.motivo || 'no llegó su fuente'}. El mapa va sin colores.` : SOLO_PAIS });
/** El mapa con su lista debajo: al acercarse, la lista deja solo lo de ese lugar. ``capas``: [{capa, lugares, porValor, pais}]. */
export function conMapa(id, capas, cuerpo) {
  const hay = capas.filter((x) => x && !x.capa.falta), van = hay.length ? hay : [{ capa: sinLugar(capas.find((x) => x)?.capa) }];
  return html`<div data-zoom-lista="${id}"><div class="tb-con-mapa">${zoom(id, { capas: van, leyenda: true, propio: true })}</div><div><p class="tb-nota" role="status" data-zoom-cuenta></p>${cuerpo}</div></div>`;
}
/** Sin la cifra de la semana, la de lo que va del año de cada departamento, si la fuente la da. */
const delAno = ({ id, que }, filas) => deFamilias(que, filas.flatMap((f) => f.lista).filter((i) => i.familia === `${id}-casos` && i.estado === 'vigente' && DEP_NAMES[i.ambito.codigo]))[0];
/** El de un número: su capa y los lugares que cuenta. */
export function deNumero(numero, filas, capas) {
  const { lugares, porValor } = dondeDe(numero, filas), suya = capas[capaDe(numero)], van = lugares.map(conNombre);
  if (!suya || suya.falta) return lugares.length ? { capa: deLista(numero.que, van), lugares: van, porValor } : delAno(numero, filas) || (suya && { capa: suya });
  return { capa: suya, lugares: van, porValor };
}
/** Los de un tema: cada una de sus capas, con los lugares del número que la usa. */
export const deTema = (t, filas, capas) => t.capas.map((id) => { const x = [...t.numeros, ...t.despues].find((y) => capaDe(y) === id && dondeDe(y, filas).lugares.length); return x ? deNumero(x, filas, capas) : { capa: capas[id] }; });
/** Los de una fila de «Detalle»: las capas que salen de ella y, encima, sus lugares con alguna alerta. */
export function deFila(fila) {
  const capas = leeCapas([fila]), lugares = lugaresDe(fila.lista.filter((i) => i.estado === 'vigente' && i.ambito.codigo !== 'PE' && (i.rango === null ? i.valor !== 0 : i.rango > 0)));
  const suyas = Object.entries(capas).filter(([id, c]) => !['coinciden', 'grave'].includes(id) && !c.falta).map(([, c]) => c), primera = suyas.find((c) => c.id === fila.id);
  const van = [primera, ...suyas.filter((c) => c !== primera)].filter(Boolean).map((capa, k) => ({ capa, lugares: k || capa.niveles !== 'nota' && !capa.finos.size && lugares.every((x) => x.codigo.length === 2) ? [] : lugares }));
  return van.length ? van : lugares.length ? [{ capa: deLista(fila.titulo, lugares), lugares }] : [];
}
/** Una sola medida: la cifra de cada departamento, sin color porque no tiene un nivel; si son hechos sueltos, cada uno en su lugar. */
export function deFamilias(titulo, lista) {
  const lugares = lugaresDe(lista), cifras = lista.filter((i) => DEP_NAMES[i.ambito.codigo] && Number.isFinite(i.valor));
  if (!cifras.length) return lugares.length ? [{ capa: deLista(titulo, lugares), lugares }] : [];
  const deptos = new Map(cifras.map((i) => [i.ambito.codigo, { tramo: 0, temas: [1], valor: fmtNumber(i.valor), dice: cifra(i) || fmtNumber(i.valor) }]));
  return [{ capa: { id: 'cifras', titulo, corte: 'departamento', niveles: 'temas', cifras: true, maximo: 1, finos: new Map(), deptos }, leyenda: false }];
}

// --- Las demás ventanas -----------------------------------------------------------------------------------------------------

/** Una capa más suelta: solo sus lugares. Sin ninguno no hay mapa. */
const sueltos = (titulo, lugares) => (lugares.length ? [{ capa: deLista(titulo, lugares), lugares }] : []);
/** Una ciudad, un titular o un caso: con el código de su zona. */
const enZona = (codigo, nombre, que, mas = {}) => ({ codigo, depto: codigo.slice(0, 2), nombre, que, ...mas });
export const deUnaZona = (titulo, codigo, nombre, que) => sueltos(titulo, [enZona(codigo, nombre, que, { ciudad: true })]);
/** Lo que se espera: la capa de cada pronóstico y, en la de lluvia, sus ciudades. */
const mayor = (z) => z.dias.filter((c) => c && c.fuerte !== null).reduce((a, c) => Math.max(a, c.fuerte), -1);
export const ciudades = ({ tabla }) => tabla.map((z) => ({ z, p: mayor(z) })).filter(({ p }) => p >= 0).sort((a, b) => b.p - a.p).map(({ z, p }) => enZona(z.codigo, z.nombre, `hasta ${porciento(p)} de probabilidad de más de 20 mm en un día`, { ciudad: true }));
export const deLoQueViene = (leido, dia = JUNTOS, ids = Object.keys(PREVISTAS)) => ids.map((id) => ({ capa: capaPrevista(id, dia, leido), lugares: id === 'lluvia-viene' ? ciudades(leido) : [] }));
/** Las capas de los cinco temas, con «Dónde coinciden» primero. ``temas``: los de capas.js. */
export const deTodo = (temas, capas) => [capas.coinciden, ...temas.flatMap((t) => t.capas.map((id) => capas[id])).filter((c) => !c.aparte)].map((capa) => ({ capa, lugares: capa.id === 'transporte' ? deVias(capa.cerradas) : [] }));
export const deTitulares = (dichos) => sueltos('Dichos por lugar', dichos.filter((x) => caeEn(x.lugar)).map((x) => enZona(caeEn(x.lugar), x.lugar.nombre, `${x.quien}: «${x.titular}»`, { enlace: x.enlace, quien: x.medio })));
/** Los avisos oficiales: en cada departamento, el más alto de los que lo nombran. */
export function deAvisos(filas) {
  const deptos = new Map(DEPTOS.map((c) => { const suyos = filas.filter((f) => f.donde.includes(DEP_NAMES[c])); return [c, { rango: Math.max(0, ...suyos.map((f) => f.rango || 0)), dice: suyos.length ? `${fmtNumber(suyos.length)} ${suyos.length === 1 ? 'aviso lo nombra' : 'avisos lo nombran'}` : 'ningún aviso lo nombra' }]; }));
  return [{ capa: { id: 'avisos', titulo: 'Avisos oficiales', corte: 'departamento', niveles: 'oficial', finos: new Map(), deptos, falta: !filas.length } }];
}
export const codigosDe = (nombres) => DEPTOS.filter((c) => nombres.includes(DEP_NAMES[c])).join(' ');
/** Lo que hay que verificar: cada agencia en su punto, y lo demás en su departamento. ``sedes``: las que trae lo interno. */
export function deCasos(lineas, sedes = []) {
  const lugares = lineas.filter((x) => DEP_NAMES[x.lugar]).map((x) => { const s = sedes.find((y) => y.nombre === x.titulo); return enZona(s?.ubigeo || x.lugar, x.titulo, x.accion, { rango: x.rango, ...(Number.isFinite(s?.lat) && { punto: [s.lat, s.lon] }) }); });
  return sueltos('Casos por verificar', lugares);
}
/** Quién debe un reporte: cada sede en su punto y, de lo que se anota por zona, su departamento. */
export const deVencidos = (bloques, sedes = [], nombra = (_, ambito) => ambito) => sueltos('Reportes vencidos', bloques.flatMap((b) => b.quienes.map(({ ambito }) => {
  const s = sedes.find((x) => x.id === ambito), codigo = s?.ubigeo || ambito.split(':')[0];
  return enZona(codigo, nombra(b.id, ambito), b.titulo, Number.isFinite(s?.lat) ? { punto: [s.lat, s.lon] } : {});
})).filter((x) => DEP_NAMES[x.depto]));
/** Las rutas y los cierres de «Desvíos». */
export const deDesvios = (titulo, lista, dice) => sueltos(titulo, lista.filter((x) => x.codigo).map((x) => enZona(x.codigo, x.lugar, dice(x), x.punto ? { punto: x.punto } : {})));
