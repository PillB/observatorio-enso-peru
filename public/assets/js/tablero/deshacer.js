// Juntar dos vistas personales: deshacer lo de una ventana sin borrar lo que otra pestaña cambió, y volver a poner lo que el navegador no dejó
// guardar. Son solo preferencias: ningún dato de adentro espera aquí. Funciones puras.
import { CUANTAS } from './formulas.js';
import { DE_BASE_NIVEL } from './nivel-tema.js';
import { abreUna, conNivel, DE_SIEMPRE, nivelDe, numerosDe, quedaEn } from './preferencias.js';

const esObjeto = (x) => Boolean(x) && typeof x === 'object' && !Array.isArray(x);
/** Sin lo vacío y con sus partes en orden: al releer lo guardado, una lista de cambios vacía desaparece y otra puede volver en otro orden. */
function canon(x) {
  if (!esObjeto(x)) return x;
  const son = Object.keys(x).sort().map((k) => [k, canon(x[k])]).filter(([, y]) => y !== undefined);
  return son.length ? Object.fromEntries(son) : undefined;
}
const igual = (a, b) => JSON.stringify(canon(a)) === JSON.stringify(canon(b));
/** ¿Son la misma vista? */
export const mismaVista = igual;

/** Un valor que cambió de ``de`` a ``a`` vuelve a ``de``, salvo que alguien lo haya cambiado después. */
const vuelve = (ahora, de, a) => (!igual(de, a) && igual(ahora, a) ? de : ahora);
/** Lo mismo, parte por parte: lo que otra pestaña agregó al lado queda. */
function porPartes(ahora = {}, de = {}, a = {}) {
  const claves = [...new Set([...Object.keys(ahora), ...Object.keys(de)])];
  return Object.fromEntries(claves.map((k) => [k, vuelve(ahora[k], de[k], a[k])]).filter(([, x]) => x !== undefined));
}
const enCada = (ahora, de, a) => Object.fromEntries([...new Set([...Object.keys(ahora), ...Object.keys(de)])].map((k) => [k, porPartes(ahora[k], de[k], a[k])]).filter(([, x]) => Object.keys(x).length));
const pliegues = (ahora, de, a) => abreUna([...ahora.filter((id) => de.includes(id) || !a.includes(id)), ...de.filter((id) => !a.includes(id) && !ahora.includes(id))]);

/** El método y cada peso por separado. Lo que no está guardado vale «el peor» y 1. ``son``: las fórmulas que quedan. */
function niveles(p, de, a, son) {
  return [...new Set([p, de, a].flatMap((x) => Object.keys(x.niveles)))].reduce((q, tema) => {
    const [hoy, antes, luego] = [p, de, a].map((x) => nivelDe(x, tema)), peso = ({ pesos }, id) => pesos[id] ?? 1;
    const ids = [...new Set([hoy, antes, luego].flatMap((x) => Object.keys(x.pesos)))].filter(quedaEn(son));
    return conNivel(q, tema, { metodo: vuelve(hoy.metodo, antes.metodo, luego.metodo) || DE_BASE_NIVEL, pesos: Object.fromEntries(ids.map((id) => [id, vuelve(peso(hoy, id), peso(antes, id), peso(luego, id))])) });
  }, { niveles: {} }).niveles;
}

const cambiaId = (pref, era, es) => {
  const en = (id) => (id === era ? es : id);
  return {
    ...pref, formulas: pref.formulas.map((f) => ({ ...f, id: en(f.id) })),
    numeros: Object.fromEntries(Object.entries(pref.numeros).map(([t, ids]) => [t, ids.map(en)])),
    niveles: Object.fromEntries(Object.entries(pref.niveles).map(([t, { metodo, pesos }]) => [t, { metodo, pesos: Object.fromEntries(Object.entries(pesos).map(([id, w]) => [en(id), w])) }])),
  };
};
const tiene = (formulas, f) => formulas.some((g) => igual(f, g));
/** Las fórmulas, una por una: se van las que se armaron y vuelven las que se borraron. Si otra pestaña tomó el mismo nombre para otra cuenta,
 * la que vuelve toma uno libre, también donde se usa. Devuelve [formulas, de], con los nombres nuevos ya puestos en ``de``. */
function formulas(p, de, a) {
  const quedan = p.formulas.filter((f) => tiene(de.formulas, f) || !tiene(a.formulas, f)), nuevas = de.formulas.filter((f) => !tiene(a.formulas, f) && !tiene(p.formulas, f));
  let base = de;
  for (const f of nuevas) {
    if (quedan.length >= CUANTAS) break;
    const usados = [...quedan, ...base.formulas].map((g) => g.id), choca = quedan.some((g) => g.id === f.id);
    const id = choca ? `f${Array.from({ length: 2 * CUANTAS + 1 }, (_, k) => k + 1).find((k) => !usados.includes(`f${k}`))}` : f.id;
    if (choca) base = cambiaId(base, f.id, id);
    quedan.push({ ...f, id });
  }
  return [quedan, base];
}

function sinUno(p, [antes, a]) {
  if (igual(antes, a)) return p;
  if (igual(p, a)) return antes;
  const [son, de] = formulas(p, antes, a), numeros = porPartes(p.numeros, de.numeros, a.numeros);
  return {
    ...DE_SIEMPRE, ...p, diseno: vuelve(p.diseno, de.diseno, a.diseno), anchos: vuelve(p.anchos, de.anchos, a.anchos), marcas: vuelve(p.marcas, de.marcas, a.marcas),
    orden: porPartes(p.orden, de.orden, a.orden), ocultos: enCada(p.ocultos, de.ocultos, a.ocultos), plegadas: pliegues(p.plegadas, de.plegadas, a.plegadas),
    formulas: son, numeros: numerosDe(numeros, son), niveles: niveles(p, de, a, son),
  };
}
/** ``hechos``: [[de, a], …], cada cambio de una persona en orden. Devuelve ``pref`` sin ellos. */
export const deshace = (pref, hechos) => hechos.reduceRight(sinUno, pref);
/** Lo que aquí cambió desde ``base`` y no se pudo guardar, puesto sobre lo que hay guardado ahora. */
export const conPendiente = (guardado, base, pref) => deshace(guardado, [[pref, base]]);
/** Suma un cambio a los hechos: los seguidos se juntan en uno. */
export function conHecho(hechos, de, a) {
  const ultimo = hechos.at(-1);
  return ultimo && igual(ultimo[1], de) ? [...hechos.slice(0, -1), [ultimo[0], a]] : [...hechos, [de, a]];
}
