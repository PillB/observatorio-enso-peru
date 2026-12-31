// Lo que cada persona guarda de una pantalla aparte: una subpestaña que declara sus secciones (subpestanas.js, ``pantalla``). Cada una tiene su orden, sus
// anchos, lo plegado y lo quitado, y ninguno toca los de «Cómo amaneció». Solo identificadores y números. Funciones puras.
import { esAncho } from './anchos.js';
import { esPeriodo } from './periodo.js';

/** Nada propio. ``orden``: {secciones: [ids], <lista>: [ids]}; ``ocultos``: {<lista>: {id: cuánto pesaba al quitarlo}}. ``numeros``: {<sección>: [ids
 * elegidos]}; ``formulas``: las que armó, con identificadores y números; ``opciones``: {<método>: cuál}; ``periodo``: cuál se mira, vacío si es el de siempre de esa pantalla. */
export const VACIA = Object.freeze({ orden: {}, plegadas: [], ocultos: {}, anchos: {}, numeros: {}, formulas: [], opciones: {}, periodo: '' });
const CUANTAS = 20;
/** Cuántas fórmulas caben por pantalla: las mismas que en «Cómo amaneció». */
export const CUANTAS_F = 12;
/** Lo más largo que puede ser una lista: entran todos los distritos. */
const TOPE = 2000;

const esObjeto = (x) => Boolean(x) && typeof x === 'object' && !Array.isArray(x);
const esId = (id) => typeof id === 'string' && /^[a-z][a-z0-9_-]{0,63}$/.test(id);
const esLista = (x) => Array.isArray(x) && x.length <= TOPE && x.every(esId) && new Set(x).size === x.length;
const cada = (x, vale) => esObjeto(x) && Object.entries(x).every(([k, y]) => esId(k) && vale(y));
/** Una parte de una fórmula: un identificador («papa», «06»), un número o una lista corta de ellos. Qué quiere decir lo revisa su pantalla. */
const esParte = (y) => (typeof y === 'string' ? /^[a-z0-9][a-z0-9_-]{0,63}$/.test(y) : Number.isFinite(y));
const esFormula = (f) => esObjeto(f) && /^f\d{1,12}$/.test(f.id) && Object.keys(f).length <= 12 && Object.entries(f).every(([k, y]) => esId(k) && (esParte(y) || (Array.isArray(y) && y.length <= 40 && y.every(esParte))));
const sonFormulas = (l) => Array.isArray(l) && l.length <= CUANTAS_F && l.every(esFormula) && new Set(l.map((f) => f.id)).size === l.length;
const VALE = {
  numeros: (x) => cada(x, esLista), formulas: sonFormulas, opciones: (x) => cada(x, (y) => typeof y === 'string' && esId(y)), periodo: (x) => x === '' || esPeriodo(x),
  orden: (x) => cada(x, esLista), plegadas: esLista, ocultos: (x) => cada(x, (o) => cada(o, (n) => [0, 1, 2].includes(n))), anchos: (x) => cada(x, esAncho) };
/** ¿Se entiende? Se pregunta al leer y también antes de guardar: lo que no se podría leer se llevaría lo demás de la pantalla. */
export const seEntiende = (y) => Object.keys(VALE).every((k) => y[k] === undefined || VALE[k](y[k]));

/** Sin lo vacío; null si no queda nada propio. */
function limpia(x) {
  const lleno = (o) => Object.fromEntries(Object.entries(o).filter(([, y]) => Object.keys(y).length));
  const son = lleno({ orden: lleno(x.orden), plegadas: x.plegadas, ocultos: lleno(x.ocultos), anchos: x.anchos, numeros: lleno(x.numeros), formulas: x.formulas, opciones: x.opciones, periodo: x.periodo });
  return Object.keys(son).length ? son : null;
}
export const suyaDe = (pref, id) => ({ ...VACIA, ...pref.pantallas[id] });
/** La vista con lo propio de ``id`` cambiado. Sin nada propio, no se guarda. */
export function conSuya(pref, id, nueva) {
  const { [id]: _, ...demas } = pref.pantallas, queda = limpia({ ...VACIA, ...nueva });
  return { ...pref, pantallas: queda ? { ...demas, [id]: queda } : demas };
}
/** Lo guardado. Una pantalla que no se entiende vuelve a la de siempre y no se lleva a las demás. Qué secciones existen se mira al dibujar: su lista
 * puede no haber llegado. */
export function revisaPantallas(x) {
  if (!esObjeto(x)) return {};
  const buenas = Object.entries(x).filter(([id, y]) => esId(id) && esObjeto(y) && seEntiende(y));
  return Object.fromEntries(buenas.slice(0, CUANTAS).map(([id, y]) => [id, limpia({ ...VACIA, ...y })]).filter(([, y]) => y));
}

// --- Contra lo que la pantalla declara ------------------------------------------------------------------------------

const tabla = (secciones, que) => Object.fromEntries(secciones.map((s) => [s.id, s[que]]));
/** Lo que dibuja y mide a partir de ``secciones``: [{id, nombre, normal, minimo}], de izquierda a derecha; ``normal`` y ``minimo``, en partes de 100. */
export function declara({ secciones }) {
  const ids = secciones.map((s) => s.id);
  return { ids, pliegan: ids, nombre: tabla(secciones, 'nombre'), normal: tabla(secciones, 'normal'), minimo: tabla(secciones, 'minimo'), ultima: (plegadas, id) => ids.every((x) => x === id || plegadas.includes(x)) };
}
/** Las plegadas que existen. Si son todas, la primera se abre. */
export function plegadasDe({ ids }, { plegadas }) {
  const son = plegadas.filter((id) => ids.includes(id));
  return ids.every((id) => son.includes(id)) ? son.filter((id) => id !== ids[0]) : son;
}
/** Por qué se ve algo aunque lo hayan quitado; '' si se puede quitar. Lo que está en rojo, lo que no tiene dato y lo que empeoró, siempre. */
export function porQueQueda({ gravedad = null, fijo = '' }, peso) {
  if (fijo) return fijo;
  if (gravedad === null) return 'no tiene dato';
  if (gravedad >= 2) return 'está en rojo';
  return gravedad > peso ? 'empeoró desde que lo quitó' : '';
}
/** Las cosas que estuvieron en rojo en esta visita y no se sabe que hayan bajado: sin dato no es una mejora. */
export function recuerdaRojas(cosas, antes = new Set()) {
  return new Set(cosas.filter(({ id, gravedad = null }) => (gravedad === null ? antes.has(id) : gravedad >= 2)).map((x) => x.id));
}
/** ``cosas``, ya en el orden de la persona, con lo rojo primero: en un orden propio podía quedar último. */
export const rojasPrimero = (cosas, rojas) => [...cosas].sort((a, b) => rojas.has(b.id) - rojas.has(a.id));
/** Una sola abierta o todas: las vistas ya hechas de cualquier pantalla. */
export const repartosDe = ({ ids, nombre }) => [{ id: 'todas', nombre: 'Todas', plegadas: [] }, ...ids.map((id) => ({ id: `solo-${id}`, nombre: `Solo ${nombre[id]}`, plegadas: ids.filter((x) => x !== id) }))];
