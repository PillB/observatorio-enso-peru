// Las vías nacionales cerradas o con paso limitado, una por una y por ruta. Funciones puras.
//
// El contrato no tiene campos para el kilómetro ni para la ruta alterna: el robot los escribe siempre igual en el nombre
// (``_tramo`` en ext_mtc.py) y aquí se leen. Si un nombre no se entiende, queda la tabla común.
import { colorPropio } from './reciente.js';
import { DIA, ms } from './tiempo.js';

const FAMILIAS = new Set(['tramo', 'via-limitada', 'via-demora']);
export const PASO = { 3: 'Cerrada', 2: 'Con límite', 1: 'Con demora' };

const TEXTO = /^(.+?), (km .+?|sin kilómetro en el reporte), (?:cerrada|paso restringido) por (.+?)(?:; ([^;.]+?))?( \(sin fecha del hecho\)| \(el reporte dice que desde el \d\d\/\d\d\/\d{4}\))?( \(fecha del daño; no se sabe si cambió después\))?(?:\. Tramo: (.+?))?(?:\. Ruta alterna: (.+))?$/;

/** Desde cuándo está así: la hora del dato o, si el robot la recortó por ser de hace más de un año, la que escribió el MTC. */
function desdeDe(nota, i) {
  const [, dia, mes, anio] = /(\d\d)\/(\d\d)\/(\d{4})/.exec(nota || '') || [];
  if (anio) return ms(`${anio}-${mes}-${dia}T05:00:00Z`);
  return nota ? null : ms(i.datosHasta);
}

/** Las rutas que unen regiones van con su nombre y lo que unen; el libro escribe «Interoceánico» de dos maneras. */
const RUTAS = [[/^Panamericana Sur$/, 'Panamericana Sur', 'Une Lima con Arequipa, Moquegua y Tacna'], [/^Panamericana Norte$/, 'Panamericana Norte', 'Une Lima con la costa norte, hasta Tumbes'],
  [/^Carretera Central$/, 'Carretera Central', 'Une Lima con Junín y la selva central'], [/interoce[aá]nico sur/i, 'Interoceánica Sur', 'Une Madre de Dios con Cusco, Puno y Apurímac']];
/** Los departamentos de cada ruta que sale de Lima, en el orden en que se llega. */
const DESDE_LIMA = { 'Panamericana Sur': ['15', '11', '04', '18', '23'], 'Panamericana Norte': ['15', '02', '13', '14', '20', '24'], 'Carretera Central': ['15', '12'] };
/** Lo cerrado entre Lima y un departamento, por su ruta principal y fuera de él: lo que falta ahí puede estar detenido más atrás. ``{via, son}`` por ruta. */
export function enElCamino(cerradas, depto) {
  return Object.entries(DESDE_LIMA).map(([via, orden]) => ({ via, son: cerradas.filter((c) => c.via === via && orden.slice(0, Math.max(0, orden.indexOf(depto))).includes(c.codigo.slice(0, 2))) })).filter((x) => x.son.length);
}
const rutaDe = (via) => RUTAS.find(([regla]) => regla.test(via));

/** Un indicador del robot como tramo, o ``null`` si su texto no se entiende. */
export function tramoDe(i) {
  const m = TEXTO.exec(i.nombre);
  if (!m) return null;
  const [, lugar, departamento = i.ambito.nombre] = /^(.*?)(?: \((.*)\))?$/.exec(i.ambito.nombre), ruta = rutaDe(m[1]);
  return { id: i.id, codigo: i.ambito.codigo, nombre: i.ambito.nombre, punto: i.ambito.punto, lugar, departamento, via: ruta?.[1] || m[1], km: m[2], que: [m[3], m[4]].filter(Boolean).join(', '),
    desde: desdeDe(m[5], i), incierta: Boolean(m[6]), entre: m[7] || '', alterna: m[8] || '', rango: colorPropio(i), principal: Boolean(ruta) };
}

/** «km 764+900 a 764+940» en metros: [764900, 764940]. Con un solo kilómetro, los dos iguales; si no se entiende, ``null``. */
function metros(km) {
  const [a, b = a] = [...km.matchAll(/(\d+)\+(\d{1,3})/g)].map((m) => Number(m[1]) * 1000 + Number(m[2]));
  return a === undefined ? null : [Math.min(a, b), Math.max(a, b)];
}

/** En cuántos lugares distintos caen unos registros del MTC. El MTC anota cada daño, y varios pueden caer dentro de un cierre más largo de
 * la misma vía: contarlos por separado exagera. Los que no dicen el kilómetro pueden ser el mismo cierre, así que son al menos un lugar de su
 * vía, y ninguno si esa vía ya tiene otro (``seguros`` lo dice). */
export function lugaresDeVia(indicadores) {
  const vias = new Map();
  let n = 0;
  for (const i of indicadores) {
    const t = tramoDe(i), m = t && metros(t.km), clave = `${t?.via}|${i.ambito.codigo.slice(0, 2)}`;
    vias.set(clave, [...(vias.get(clave) || []), ...(m ? [m] : [])]);
  }
  for (const suyos of vias.values()) {
    if (!suyos.length) n += 1;
    let fin = -1;
    for (const [a, b] of suyos.sort((x, y) => x[0] - y[0])) { if (a > fin) n += 1; fin = Math.max(fin, b); }
  }
  return n;
}

/** ¿Todos dicen su kilómetro? Si no, la cuenta de lugares es un mínimo. */
export const seguros = (indicadores) => indicadores.every((i) => metros(tramoDe(i)?.km || '') !== null);

/** En cuántos lugares de un departamento hay una vía nacional cerrada, como ``(codigo) => número``. ``null`` si no llegó el reporte de hoy
 * o si vino sin toda su lista: cero solo se dice cuando se miró. */
export function cierresPorDepto(indicadores) {
  const pais = indicadores.find((i) => i.familia === 'vias' && i.ambito.codigo === 'PE' && i.estado === 'vigente');
  const tramos = indicadores.filter((i) => i.familia === 'tramo' && i.estado === 'vigente'), completo = Boolean(pais) && tramos.length === pais.valor;
  return (codigo) => (completo ? lugaresDeVia(tramos.filter((i) => i.ambito.codigo.startsWith(codigo))) : null);
}

/** Lo cerrado primero y, en un mismo estado, lo más reciente. */
const porGravedad = (a, b) => b.rango - a.rango || (b.desde ?? 0) - (a.desde ?? 0);
const cuenta = (l, rango) => l.filter((x) => x.rango === rango).length;
const grupo = (nombre, une, tramos) => ({ nombre, une, tramos, cerrados: cuenta(tramos, 3), limitados: cuenta(tramos, 2), demoran: cuenta(tramos, 1) });

/** Una tarjeta por ruta principal, la que tiene más cierres antes; después, las demás vías cerradas. */
function rutas(tramos) {
  const suyas = RUTAS.map(([, nombre, une]) => grupo(nombre, une, tramos.filter((x) => x.principal && x.via === nombre)));
  const otras = grupo('Otras vías cerradas', '', tramos.filter((x) => !x.principal && x.rango === 3));
  return [...suyas.sort((a, b) => b.cerrados - a.cerrados || b.limitados - a.limitados), otras].filter((g) => g.tramos.length);
}

/** «Junín 5, Huánuco 4»: cuántas por departamento, de más a menos. */
function porDepartamento(l) {
  const m = l.reduce((a, x) => a.set(x.departamento, (a.get(x.departamento) || 0) + 1), new Map());
  return [...m].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'es'));
}

/** Un tramo es nuevo si su daño, o su cierre, es de los últimos tres días. */
const NUEVO = 3 * DIA;

/** Todo lo que muestra la vista, o ``null`` si no se puede armar: faltó el reporte o la lista de sus tramos. ``tarde`` es el
 * aviso de que el reporte no es de hoy: la lista se muestra igual, porque una vía cerrada no se abre porque falte un reporte. */
export function viasDe(lista, ahora) {
  const total = lista.find((i) => i.familia === 'vias' && i.ambito.codigo === 'PE' && i.estado !== 'sin_dato');
  const tramos = lista.filter((i) => FAMILIAS.has(i.familia) && i.estado !== 'sin_dato').map(tramoDe);
  if (!total || tramos.includes(null) || (total.denominador > 0 && !tramos.length)) return null;
  tramos.sort(porGravedad);
  const de = (rango) => tramos.filter((x) => x.rango === rango), cerrados = de(3), limitados = de(2), otros = limitados.filter((x) => !x.principal);
  return {
    tramos, cerrados, limitados, rutas: rutas(tramos), otros: { cuantos: otros.length, donde: porDepartamento(otros) }, conAlterna: cerrados.filter((x) => x.alterna).length,
    nuevos: tramos.filter((x) => x.rango > 1 && x.desde !== null && ahora - x.desde <= NUEVO + DIA).length, demoran: Math.max(0, total.denominador - cerrados.length - limitados.length),
    departamentos: porDepartamento(cerrados).map(([d]) => d), hora: total.datosHasta, enlace: total.enlace, tarde: total.estado === 'atrasado' ? total.motivo : '',
  };
}

const RESUMIDAS = new Set([...FAMILIAS, 'vias', 'vias-provincia']);
/** Los conteos por provincia son del panel del mapa: en la tabla común repetirían los de su departamento. */
export const sinProvincias = (lista) => lista.filter((i) => i.familia !== 'vias-provincia');
/** Lo que esta vista no resume: lo anotado a mano, lo que prevé un modelo. */
export const sinVias = (lista) => lista.filter((i) => !RESUMIDAS.has(i.familia));
/** Los departamentos sin ninguna vía cerrada. */
export const sinCierres = (lista) => lista.filter((i) => i.familia === 'vias' && i.valor === 0 && i.ambito.nivel !== 'nacional');

// --- El mapa ------------------------------------------------------------------------------------------------------

/** El punto de cada distrito con vías cortadas. El reporte da coordenadas, pero el contrato no las lleva: va el centro del
 * distrito, y dos tramos del mismo distrito comparten punto: lleva el peor color y ``cuantos`` tiene de ese color. */
export function puntos(pais, tramos) {
  const sitio = (codigo) => pais.points[codigo] || pais.departments.find((d) => d.code === codigo.slice(0, 2))?.label;
  const m = new Map();
  for (const x of tramos) m.set(x.codigo, [...(m.get(x.codigo) || []), x]);
  return [...m].filter(([codigo]) => sitio(codigo)).map(([codigo, l]) => {
    const [x, y] = sitio(codigo), rango = Math.max(...l.map((t) => t.rango));
    return { x, y, rango, cuantos: cuenta(l, rango), lugar: l[0].lugar };
  }).sort((a, b) => a.rango - b.rango);
}
