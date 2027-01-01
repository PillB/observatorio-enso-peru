// Juntar dos vistas personales: deshacer lo de una ventana sin borrar lo que otra pestaña cambió, y volver a poner lo que el navegador no dejó
// guardar. Son solo preferencias: ningún dato de adentro espera aquí. Funciones puras.
import { revisaEfectos } from './efectos.js';
import { DE_BASE_NIVEL } from './nivel-tema.js';
import { conSuya, suyaDe } from './pantallas-suyas.js';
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
const unoPorUno = (ahora, de, a) => [...ahora.filter((id) => de.includes(id) || !a.includes(id)), ...de.filter((id) => !a.includes(id) && !ahora.includes(id))];
const pliegues = (ahora, de, a) => abreUna(unoPorUno(ahora, de, a));
/** Lo de cada pantalla aparte, con el mismo detalle: cada pliegue, cada lista y cada cosa quitada por separado. Si quedan todas plegadas, una se abre al dibujar. */
function pantallas(p, de, a) {
  const ids = new Set([p, de].flatMap((x) => Object.keys(x.pantallas)));
  return [...ids].reduce((q, id) => {
    const [hoy, antes, luego] = [p, de, a].map((x) => suyaDe(x, id));
    return conSuya(q, id, { orden: porPartes(hoy.orden, antes.orden, luego.orden), plegadas: unoPorUno(hoy.plegadas, antes.plegadas, luego.plegadas), ocultos: enCada(hoy.ocultos, antes.ocultos, luego.ocultos), anchos: vuelve(hoy.anchos, antes.anchos, luego.anchos),
      numeros: porPartes(hoy.numeros, antes.numeros, luego.numeros), formulas: formulas(hoy, antes, luego), opciones: porPartes(hoy.opciones, antes.opciones, luego.opciones), periodo: hoy.periodo });
  }, { pantallas: {} }).pantallas;
}

/** El método y cada peso por separado. Lo que no está guardado vale «el peor» y 1. ``son``: las fórmulas que quedan. */
function niveles(p, de, a, son) {
  return [...new Set([p, de, a].flatMap((x) => Object.keys(x.niveles)))].reduce((q, tema) => {
    const [hoy, antes, luego] = [p, de, a].map((x) => nivelDe(x, tema)), peso = ({ pesos }, id) => pesos[id] ?? 1;
    const ids = [...new Set([hoy, antes, luego].flatMap((x) => Object.keys(x.pesos)))].filter(quedaEn(son));
    return conNivel(q, tema, { metodo: vuelve(hoy.metodo, antes.metodo, luego.metodo) || DE_BASE_NIVEL, pesos: Object.fromEntries(ids.map((id) => [id, vuelve(peso(hoy, id), peso(antes, id), peso(luego, id))])) });
  }, { niveles: {} }).niveles;
}

/** Las fórmulas, una por una: se van las que se armaron y vuelven las que se borraron. Cada una tiene un nombre que no se repite. Si juntas pasan
 * del máximo quedan todas aquí, y al releerlas se dice que alguna no cupo. */
function formulas(p, de, a) {
  const esta = (l, f) => l.some((g) => g.id === f.id);
  return [...p.formulas.filter((f) => esta(de.formulas, f) || !esta(a.formulas, f)), ...de.formulas.filter((f) => !esta(a.formulas, f) && !esta(p.formulas, f))];
}

/** Cada efecto por separado: uno que otra pestaña prendió al lado queda. */
const efectos = (p, de, a) => revisaEfectos([...p.efectos.filter((x) => de.efectos.includes(x) || !a.efectos.includes(x)), ...de.efectos.filter((x) => !a.efectos.includes(x))]);

function sinUno(p, [de, a]) {
  if (igual(de, a)) return p;
  if (igual(p, a)) return de;
  const son = formulas(p, de, a), numeros = porPartes(p.numeros, de.numeros, a.numeros);
  return {
    ...DE_SIEMPRE, ...p, diseno: vuelve(p.diseno, de.diseno, a.diseno), anchos: vuelve(p.anchos, de.anchos, a.anchos), ...Object.fromEntries(['marcas', 'cinta', 'texto', 'estilo', 'modo'].map((k) => [k, vuelve(p[k], de[k], a[k])])), efectos: efectos(p, de, a), lectura: porPartes(p.lectura, de.lectura, a.lectura), pantallas: pantallas(p, de, a),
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
