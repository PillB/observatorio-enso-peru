// Los desvíos, las rutas alternas y los planes de contingencia por vías cerradas: qué rutas hay, dónde y qué tan al día están. Solo decide;
// lo dibuja desvios-vista.js. Dos orígenes: la lista revisada a mano (assets/capas/desvios.json, ver docs/tablero/desvios.md) y las rutas alternas
// que el MTC escribe junto a cada tramo cerrado, que llegan solas con el reporte del día.
import { DEP_NAMES } from '../lib/departamentos.js';
import { pideJson } from './cortes-geo.js';
import { enElPais } from './donde.js';
import { cerradasDe, cortesDe, sinComparar } from './desvios-cortes.js';
import { lee } from './desvios-lee.js';
import { llegoDelMtc, vigentesDelMtc } from './desvios-mtc.js';
import { DIA, diaLima, fechaCorta, ms } from './tiempo.js';

/** Por lo que son, no por cómo las llame cada institución: rodear un punto dentro de la ciudad, llegar por otra carretera, o un servicio que se corta o cambia. */
export const TIPOS = [['desvio', 'Desvíos', 'Desvío'], ['alterna', 'Rutas alternas', 'Ruta alterna'], ['contingencia', 'Contingencia', 'Contingencia']];
export const TODOS = Object.freeze(TIPOS.map(([id]) => id));

/** Un televisor deja la página abierta por días: sin volver a pedirla, una vía cortada hoy seguiría como estaba al encenderlo. */
export const RELEE = 30 * 60e3;
/** Pide la lista solo cuando alguien enciende la capa, y otra vez cada media hora. Si falla, se pide al minuto siguiente y queda la última que se leyó, con su hora. */
export function desvios({ avisa, pide = pideJson, hora = () => Date.now(), registra = (...x) => console.error(...x) }) {
  let pedido = false, dicho = '';
  /** En la consola va cada motivo, una sola vez mientras no cambie: se pide cada minuto. */
  const anota = (motivos) => { const todo = motivos.join('\n'); if (todo && todo !== dicho) registra(todo); dicho = todo; };
  const suyo = {
    doc: null, falla: false,
    async trae() {
      if (pedido || (suyo.doc && hora() - suyo.doc.leida < RELEE)) return;
      pedido = true;
      try {
        suyo.doc = { ...lee(await pide('assets/capas/desvios.json'), CONOCE), leida: hora() };
        suyo.falla = false;
        anota(suyo.doc.malas.map((m) => `Desvíos: no se pudo leer ${m.nombre} (${m.que}). ${m.motivos.join('. ')}`));
      } catch (e) { suyo.falla = true; anota([`Desvíos: ${e.message}`]); }
      pedido = false;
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
const DICE = { indicada: 'Indicada', limitada: 'Con restricción', pasada: 'De un cierre anterior', previsto: 'Solo si se cierra', abriendo: 'Todavía no se abre', duda: 'Sin confirmar', cerrado: 'Cerrado', restringido: 'Con restricción' };
/** Lo que vale por días lleva el día en que se vio, si no fue hoy: «Indicada» a secas se lee como revisada hoy. */
const VISTO = { indicada: 'Indicada', limitada: 'Con restricción', abriendo: 'No se abría', cerrado: 'Cerrado', restringido: 'Con restricción' };
/** Un cierre viejo no se dice abierto: se dice cuándo se vio cerrado. */
const CIERRES = ['cerrado', 'restringido', 'duda'];
const CONOCE = { tipos: TODOS, deRuta: ['previsto', 'indicada', 'limitada', 'abriendo', 'pasada', 'duda'], deCierre: CIERRES };
const diasDe = (dia, ahora) => Math.round((ms(`${diaLima(ahora)}T00:00:00Z`) - ms(`${dia}T00:00:00Z`)) / DIA);
const alDia = (estado, vista, dias) => (dias > 0 && VISTO[estado] ? `${VISTO[estado]} el ${fechaCorta(vista)}; falta confirmar hoy` : DICE[estado]);
const pasado = (estado, vista, dias) => (dias > 0 && VISTO[estado] && CIERRES.includes(estado) ? `${VISTO[estado]} el ${fechaCorta(vista)}; puede haber cambiado` : 'Puede haber cambiado');
/** ¿Sigue valiendo? Sirve para una ruta y para un cierre. ``clave``: su estado, o vieja; ``hoy``: si no hace falta confirmarla. Los días cuentan desde la última vez
 * que una fuente lo confirmó. Vale solo lo que se demuestra: un día que no se entiende o que no llegó, o un estado nuevo, no cuentan como recientes. */
export function comoEsta(ruta, ahora) {
  const vista = ruta.confirmada || ruta.fecha, dias = diasDe(vista, ahora), vale = !ruta.tarde && dias >= 0 && dias <= VENCE[ruta.estado];
  if (!vale) return { clave: 'vieja', palabra: pasado(ruta.estado, vista, dias), hoy: false };
  return { clave: ruta.estado, palabra: alDia(ruta.estado, vista, dias), hoy: !(dias > 0 && VISTO[ruta.estado]) };
}
/** ¿Se está usando hoy? Un plan, o una indicación que nadie confirmó hoy, no. */
export const enUso = (ruta, ahora) => { const { clave, hoy } = comoEsta(ruta, ahora); return hoy && ['indicada', 'limitada'].includes(clave); };
/** La lista entera también envejece: a los tres días sin que nadie la revise se dice. */
export const sinRevisar = (doc, ahora) => { const dias = diasDe(doc.revisado, ahora); return !(dias >= 0 && dias <= VENCE.indicada); };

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
const lineasDe = (vistas, trazos) => vistas.filter((r) => trazos?.carretera?.[r.id]?.d).map((ruta) => ({ ruta, d: trazos.carretera[ruta.id].d, cortes: ruta.cortes }));
/** Lo que muestra la capa. ``donde``: el departamento que se mira o '' si es el país. ``doc`` null: la lista todavía no llega o falló. */
export function rutasDe({ doc, falla }, filas, tipos, donde = '', trazos = null) {
  const cerradas = cerradasDe(filas, doc), hay = llegoDelMtc(filas), todas = [...delMtc(filas), ...(doc?.rutas || [])].map((r) => ({ ...r, cortes: cortesDe(r, trazos, cerradas), sinComparar: sinComparar(r, trazos, hay) }));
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

/** El punto que da la fuente en el dibujo, o null: uno que no son dos números, o fuera del país, no se usa. */
function suPunto({ punto }, pais) {
  if (!pais.lonLat || !Array.isArray(punto) || punto.length !== 2 || !punto.every(Number.isFinite)) return null;
  const [x, y] = enElPais(pais, punto);
  return x >= 0 && y >= 0 && x <= pais.width && y <= pais.height ? [x, y] : null;
}
/** Dónde cae un cierre en el dibujo del país: en el punto que da la fuente (``exacto``) o en el centro de su distrito. */
export function lugarDe(c, pais) {
  const suyo = suPunto(c, pais), xy = suyo || sitioDe(c.codigo, pais);
  return xy ? { xy, exacto: Boolean(suyo) } : null;
}
/** Dónde va la cruz de cada vía cerrada: en el punto que da el MTC o, sin él, en el centro de su distrito o provincia (``exacto`` false).
 * ``cerca``: las de un mismo distrito a menos de esa distancia van en una sola, que así se puede tocar. */
export function crucesDe({ cierres, donde }, pais, cerca = 1) {
  const cruces = [];
  for (const c of cierres.filter((x) => x.codigo.startsWith(donde))) {
    const { xy, exacto } = lugarDe(c, pais) || {};
    const junto = xy && cruces.find((k) => k.codigo === c.codigo && k.exacto === exacto && Math.hypot(k.xy[0] - xy[0], k.xy[1] - xy[1]) < cerca);
    if (junto) junto.suyos.push(c);
    else if (xy) cruces.push({ codigo: c.codigo, suyos: [c], xy, exacto });
  }
  return cruces.sort((a, b) => a.exacto - b.exacto); // las exactas se dibujan encima de los aros
}
