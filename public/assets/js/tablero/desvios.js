// Los desvíos, las rutas alternas y los planes de contingencia por vías cerradas: qué rutas hay, dónde y qué tan al día están. Solo decide;
// lo dibuja desvios-vista.js. Dos orígenes: la lista revisada a mano (assets/capas/desvios.json, ver docs/tablero/desvios.md) y las rutas alternas
// que el MTC escribe junto a cada tramo cerrado, que llegan solas con el reporte del día.
import { DEP_NAMES } from '../lib/departamentos.js';
import { pideJson } from './cortes-geo.js';
import { cerradasDe, cortesDe } from './desvios-cortes.js';
import { vigentesDelMtc } from './desvios-mtc.js';
import { DIA, diaLima, ms } from './tiempo.js';

/** Por lo que son, no por cómo las llame cada institución: rodear un punto dentro de la ciudad, llegar por otra carretera, o un servicio que se corta o cambia. */
export const TIPOS = [['desvio', 'Desvíos', 'Desvío'], ['alterna', 'Rutas alternas', 'Ruta alterna'], ['contingencia', 'Contingencia', 'Contingencia']];
export const TODOS = Object.freeze(TIPOS.map(([id]) => id));

/** Una lista a la que le falta algo cuenta como que no cargó: si pasara, dejaría sin dibujar todo el Tablero. */
function completa(doc) {
  if (!Array.isArray(doc?.rutas) || !Array.isArray(doc.cierres) || !doc.cobertura || !doc.fuentes) throw new Error('lista de rutas incompleta');
  return doc;
}

/** Pide la lista solo cuando alguien enciende la capa. Si falla, se vuelve a pedir la próxima vez. */
export function desvios({ avisa, pide = pideJson }) {
  let pedido = false;
  const suyo = {
    doc: null, falla: false,
    async trae() {
      if (pedido) return;
      pedido = true;
      try { suyo.doc = completa(await pide('assets/capas/desvios.json')); suyo.falla = false; } catch { pedido = false; suyo.falla = true; }
      avisa();
    },
  };
  return suyo;
}

/** Cambia un tipo de los que se ven. El último no se apaga: una capa encendida que no muestra nada parecería decir que no hay rutas. */
export function conTipo(tipos, id) {
  const quedan = tipos.includes(id) ? tipos.filter((x) => x !== id) : TODOS.filter((x) => x === id || tipos.includes(x));
  return quedan.length ? quedan : tipos;
}

/** Las rutas alternas del reporte del MTC. Un tramo sin ruta alterna escrita no sale: no se propone una. */
export function delMtc(filas) {
  const { lista, fecha, enlace } = vigentesDelMtc(filas);
  return lista.filter(({ t }) => t.alterna).map(({ i, t }) => ({
    id: `mtc:${t.id}`, tipo: 'alterna', estado: 'indicada', lugar: `${t.via}, ${t.km}, ${t.lugar}`, codigo: t.codigo, porque: `Vía afectada por ${t.que}`,
    sentidos: [{ hacia: t.entre ? `Tramo ${t.entre}` : 'La fuente no dice el sentido', por: t.alterna.split(/\s+-\s+/) }], vehiculos: '', emisor: 'MTC', fecha,
    tarde: i.estado === 'atrasado', enlace, delDia: true,
    nota: 'Va como la escribió el MTC. No se revisó si en esa ruta hay otro cierre.',
  }));
}

/** Una indicación para una vía que ya se cerró envejece en días; un plan escrito para toda la temporada, en semanas. Lo que nadie confirmó no mejora con los días. */
const VENCE = { indicada: 3, limitada: 3, abriendo: 3, cerrado: 3, restringido: 3, previsto: 45, pasada: Infinity, duda: Infinity };
const DICE = { indicada: 'Indicada', limitada: 'Con restricción', pasada: 'De un cierre anterior', previsto: 'Solo si se cierra', abriendo: 'Todavía no se abre', duda: 'Sin confirmar', cerrado: 'Cerrado', restringido: 'Con restricción', vieja: 'Puede haber cambiado' };
/** ¿Sigue valiendo? Sirve para una ruta y para un cierre. ``clave``: su estado, o vieja. Los días cuentan desde la última vez que una fuente lo confirmó. */
export function comoEsta(ruta, ahora) {
  const dias = Math.round((ms(`${diaLima(ahora)}T00:00:00Z`) - ms(`${ruta.confirmada || ruta.fecha}T00:00:00Z`)) / DIA);
  const clave = ruta.tarde || dias > VENCE[ruta.estado] ? 'vieja' : ruta.estado;
  return { clave, palabra: DICE[clave] };
}

const depto = (ruta) => ruta.codigo.slice(0, 2);
/** Una ruta es del departamento donde está el cierre y de los que atraviesa (``pasa``). */
export const deptosDe = (ruta) => [...new Set([depto(ruta), ...(ruta.pasa || [])])];
const cuenta = (rutas) => Object.fromEntries(TODOS.map((t) => [t, rutas.filter((r) => r.tipo === t).length]));
/** Los departamentos con rutas, del que tiene más al que tiene menos. */
function porDepartamento(rutas) {
  const m = rutas.flatMap(deptosDe).reduce((a, d) => a.set(d, (a.get(d) || 0) + 1), new Map());
  return [...m].map(([codigo, cuantas]) => ({ codigo, nombre: DEP_NAMES[codigo], cuantas })).sort((a, b) => b.cuantas - a.cuantas || a.nombre.localeCompare(b.nombre, 'es'));
}

/** ¿Es de este lugar? ``codigo``: un departamento, el punto de una marca del mapa o, vacío, todo el país. */
export const esDe = (ruta, codigo) => (codigo.length > 2 ? ruta.codigo === codigo : !codigo || deptosDe(ruta).includes(codigo));
/** Si ya se buscó en ese lugar, cuándo, y qué quedó sin leer. */
const loBuscado = (doc, donde) => ({ buscado: doc?.cobertura[donde] || '', falta: doc?.faltan?.[donde] || '' });
/** Las rutas que se ven y tienen su carretera trazada, con su línea en las unidades del mapa. ``trazos``: assets/capas/desvios/trazos.json. */
const lineasDe = (vistas, trazos) => vistas.filter((r) => trazos?.carretera[r.id]).map((ruta) => ({ ruta, d: trazos.carretera[ruta.id].d, cortes: ruta.cortes }));
/** Lo que muestra la capa. ``donde``: el departamento que se mira o '' si es el país. ``doc`` null: la lista todavía no llega o falló. */
export function rutasDe({ doc, falla }, filas, tipos, donde = '', trazos = null) {
  const cerradas = cerradasDe(filas, doc), todas = [...delMtc(filas), ...(doc?.rutas || [])].map((r) => ({ ...r, cortes: cortesDe(r, trazos, cerradas) }));
  const aqui = todas.filter((r) => esDe(r, donde)), vistas = aqui.filter((r) => tipos.includes(r.tipo));
  return { doc, falla, tipos, donde, todas, cuantas: cuenta(aqui), vistas, lineas: lineasDe(vistas, trazos), cerradas, cierres: cerradas.filter((c) => esDe(c, donde)), deptos: porDepartamento(vistas), ...loBuscado(doc, donde) };
}

/** Los puntos del mapa. En el país, uno por departamento; de cerca, uno por distrito o provincia con el cierre. Una ruta que solo pasa por el departamento va en la lista y no lleva marca. */
const sitioDe = (codigo, pais) => pais.points[codigo] || pais.departments.find((d) => d.code === codigo.slice(0, 2))?.label;
export function puntosDe({ vistas, donde }, pais) {
  const m = new Map(), claves = (r) => (donde ? [r.codigo].filter((c) => c.startsWith(donde)) : deptosDe(r));
  for (const r of vistas) for (const c of claves(r)) m.set(c, [...(m.get(c) || []), r]);
  return [...m].map(([codigo, rutas]) => ({ codigo, rutas, xy: sitioDe(codigo, pais) })).filter((p) => p.xy);
}

/** Dónde va la cruz de cada vía cerrada: una por lugar, en el país también. */
export function crucesDe({ cierres, donde }, pais) {
  const m = new Map();
  for (const c of cierres) if (c.codigo.startsWith(donde)) m.set(c.codigo, [...(m.get(c.codigo) || []), c]);
  return [...m].map(([codigo, suyos]) => ({ codigo, suyos, xy: sitioDe(codigo, pais) })).filter((p) => p.xy);
}
