// Lo que cada persona elige ver y en qué orden. Solo presentación: nunca los datos, los permisos ni las reglas de gravedad.
// Se guarda en este navegador: identificadores de secciones, temas, diseño e indicadores, un peso de 0 a 2 de lo que se quitó, cómo se calcula el color de cada tema, y de cada
// fórmula, su límite y los departamentos que elige. Nunca un dato, un resultado ni un nombre (docs/tablero/preferencias.md).
import { revisaAnchos } from './anchos.js';
import { DE_BASE, disenoDe } from './disenos.js';
import { CUANTAS, revisaFormula } from './formulas.js';
import { DE_BASE_NIVEL, METODOS, PESOS } from './nivel-tema.js';
import { TEMAS } from './temas.js';

const CLAVE = 'enso-tablero-preferencias-v1';

export const NO_GUARDA = 'Este navegador no deja guardar su vista: los cambios duran hasta que cierre o recargue la página.';
export const NO_SE_LEE = 'No se pudo leer la vista que tenía guardada: se muestra la original. Puede volver a armarla en «Personalizar».';

export const EN_PARTE = 'Una parte de la vista que tenía guardada no se pudo leer y quedó como la original: revise en «Personalizar» el cálculo del color y el ancho de las secciones.';

/** Las secciones de cada pantalla, en el orden de siempre, y su nombre. */
export const SECCIONES = { amanecio: ['afuera', 'mapa', 'adentro'], viene: ['previstos', 'mapa-viene', 'medidas'] };
export const SECCION = { afuera: 'Frente externo', mapa: 'Mapa', adentro: 'Frente interno', previstos: 'Frente externo', 'mapa-viene': 'Mapa', medidas: 'Medidas y señales' };
/** Las que se pliegan a un lado. En «Cómo amaneció» queda siempre una abierta. */
export const SE_PLIEGAN = ['afuera', 'mapa', 'adentro', 'mapa-viene', 'medidas'];
/** ¿Es la única abierta de «Cómo amaneció»? Plegarla dejaría la pantalla sin nada. */
export const esLaUltima = (plegadas, id) => SECCIONES.amanecio.includes(id) && SECCIONES.amanecio.every((x) => x === id || plegadas.includes(x));

/** ``temas`` es de la vista anterior, con doce filas: se acepta al leer y no se usa. Los cinco temas de hoy son ``tarjetas``. */
const CON_ORDEN = ['amanecio', 'viene', 'tarjetas', 'bloques', 'temas'];
const SE_OCULTAN = ['tarjetas', 'bloques', 'temas'];
/** ``ocultos``: qué quitó la persona y cuánto pesaba al quitarlo (``gravedad``, en disposicion.js): si empeora, vuelve. */
/** ``anchos``: las partes de cada sección de «Cómo amaneció» (anchos.js); vacío, los de siempre. */
/** ``niveles``: de cada tema, cómo se calcula su color y los pesos que no son 1; solo si no es lo de siempre. */
/** ``numeros``: los elegidos de cada tema, solo si no son los de siempre. ``formulas``: las que armó, se vean o no. */
export const DE_SIEMPRE = Object.freeze({ v: 1, orden: {}, plegadas: [], ocultos: {}, diseno: DE_BASE, numeros: {}, formulas: [], niveles: {}, anchos: {} });

// --- El orden ------------------------------------------------------------------------------------------------------

/** Los ``ids`` de hoy en el orden guardado. Uno que no estaba guardado (un tema nuevo) entra detrás del que lo precede de
 * siempre, no al final: ahí nadie lo vería llegar. Uno guardado que hoy no viene se salta. */
export function enOrden(ids, guardado = []) {
  const lista = guardado.filter((id) => ids.includes(id));
  ids.forEach((id, k) => { if (!lista.includes(id)) lista.splice(k ? lista.indexOf(ids[k - 1]) + 1 : 0, 0, id); });
  return lista;
}

/** Las secciones de una pantalla, en el orden de la persona. Las dos van en un solo renglón. */
export const renglones = (pref, pantalla) => [enOrden(SECCIONES[pantalla], pref.orden[pantalla])];

const corre = (lista, x, a) => { const sin = lista.filter((y) => y !== x); return [...sin.slice(0, a), x, ...sin.slice(a)]; };

/** Mueve ``id`` ``paso`` lugares, hacia el principio (negativo) o hacia el final. En el borde no cambia nada. */
export function movido(lista, id, paso) {
  return corre(lista, id, Math.min(lista.length - 1, Math.max(0, lista.indexOf(id) + paso)));
}

// --- Los cambios. Cada uno devuelve otra vista; ninguno toca la anterior --------------------------------------------

/** ``ids``, el orden nuevo de una lista. Si es ``original``, no se guarda ninguno: volver a mano a la vista original es tenerla. */
export const conOrden = (pref, lista, ids, original = []) => ({ ...pref, orden: { ...pref.orden, [lista]: ids.join() === original.join() ? [] : ids } });
/** Los dos que siguen reciben cómo tiene que quedar, y no «lo contrario de antes»: con dos pestañas, lo de antes pudo cambiar. */
export function conPliegue(pref, id, plegada) {
  const demas = pref.plegadas.filter((x) => x !== id);
  return { ...pref, plegadas: plegada && SE_PLIEGAN.includes(id) && !esLaUltima(demas, id) ? [...demas, id] : demas };
}
export const conAnchos = (pref, anchos) => ({ ...pref, anchos });
/** Una vista ya hecha (anchos.js, REPARTOS). Lo plegado en «Lo que viene» no cambia. */
export const conReparto = (pref, { plegadas, anchos }) => ({ ...pref, anchos, plegadas: [...pref.plegadas.filter((id) => !SECCIONES.amanecio.includes(id)), ...plegadas] });
/** Quita ``id`` de la vista, con lo que pesa hoy; con ``peso`` nulo, lo devuelve. */
export function conOculto(pref, lista, id, peso) {
  const { [id]: _, ...demas } = pref.ocultos[lista] || {};
  return { ...pref, ocultos: { ...pref.ocultos, [lista]: peso === null ? demas : { ...demas, [id]: peso } } };
}
export const conTodos = (pref, lista) => ({ ...pref, ocultos: { ...pref.ocultos, [lista]: {} } });

export const conDiseno = (pref, id) => ({ ...pref, diseno: disenoDe(id).id });
/** Los números de un tema; si son los de siempre, no se guardan: así uno nuevo se ve cuando llegue. */
export function conNumerosDe(pref, tema, ids, original) {
  const { [tema]: _, ...demas } = pref.numeros;
  return { ...pref, numeros: !ids.length || ids.join() === original.join() ? demas : { ...demas, [tema]: ids } };
}
const nivelDe = (pref, tema) => ({ metodo: DE_BASE_NIVEL, pesos: {}, ...pref.niveles[tema] });
/** Lo de siempre no se guarda. */
function conNivel(pref, tema, { metodo, pesos }) {
  const { [tema]: _, ...demas } = pref.niveles, son = Object.fromEntries(Object.entries(pesos).filter(([, w]) => w !== 1));
  return { ...pref, niveles: metodo === DE_BASE_NIVEL && !Object.keys(son).length ? demas : { ...demas, [tema]: { metodo, pesos: son } } };
}
export const conMetodo = (pref, tema, metodo) => conNivel(pref, tema, { ...nivelDe(pref, tema), metodo });
export const conPeso = (pref, tema, id, peso) => { const { metodo, pesos } = nivelDe(pref, tema); return conNivel(pref, tema, { metodo, pesos: { ...pesos, [id]: peso } }); };
/** Una fórmula nueva, con el primer id libre. Devuelve también ese id; '' si no se entiende o ya hay muchas. */
export function conFormula(pref, x) {
  const usados = pref.formulas.map((f) => f.id), n = Array.from({ length: CUANTAS + 1 }, (_, k) => k + 1).find((k) => !usados.includes(`f${k}`)), f = revisaFormula({ ...x, id: `f${n}` });
  return f && pref.formulas.length < CUANTAS ? { pref: { ...pref, formulas: [...pref.formulas, f] }, id: f.id } : { pref, id: '' };
}
/** La fórmula se va de la lista y del tema que la mostraba. */
export function sinFormula(pref, id) {
  const numeros = Object.entries(pref.numeros).map(([t, ids]) => [t, ids.filter((x) => x !== id)]).filter(([, ids]) => ids.length);
  const sin = { ...pref, numeros: Object.fromEntries(numeros), formulas: pref.formulas.filter((f) => f.id !== id) };
  return Object.keys(pref.niveles).reduce((p, tema) => conPeso(p, tema, id, 1), sin); // la próxima fórmula toma este id, y no su peso
}

/** ¿Se ve como siempre? Sus fórmulas guardadas no cambian lo que se ve. */
export const seVeDeSiempre = (pref) => pref.diseno === DE_BASE && !Object.keys(pref.numeros).length && !Object.keys(pref.niveles).length && !Object.keys(pref.anchos).length && pref.plegadas.join() === DE_SIEMPRE.plegadas.join() && Object.values(pref.orden).every((l) => !l.length) && Object.values(pref.ocultos).every((o) => !Object.keys(o).length);

export const esDeSiempre = (pref) => seVeDeSiempre(pref) && !pref.formulas.length;
/** «Volver a la vista original» no borra las fórmulas: armarlas costó, y sin elegirlas no se ven. */
export const original = (pref) => ({ ...DE_SIEMPRE, formulas: pref.formulas });

// --- Guardar y leer ------------------------------------------------------------------------------------------------

const esId = (id) => typeof id === 'string' && /^[a-z][a-z0-9_-]{0,63}$/.test(id);
const esLista = (x) => Array.isArray(x) && x.length <= 100 && x.every(esId) && new Set(x).size === x.length;
const esPeso = (n) => [0, 1, 2].includes(n);
const esObjeto = (x) => Boolean(x) && typeof x === 'object' && !Array.isArray(x);
const cada = (x, claves, vale) => esObjeto(x) && Object.entries(x).every(([k, y]) => claves.includes(k) && vale(y));
const sonPesos = (x) => esObjeto(x) && esLista(Object.keys(x)) && Object.values(x).every(esPeso);

/** Una vista guardada antes del rediseño: el mapa toma el lugar de «No cuadra», y lo de las doce filas se deja. */
function deHoy({ temas: _, ...queda }) {
  return queda.amanecio ? { ...queda, amanecio: queda.amanecio.map((id) => (id === 'nocuadra' ? 'mapa' : id)) } : queda;
}

/** Un tema cuyo cálculo no se entiende vuelve al de siempre, que es el más prudente; los demás quedan. */
const esNivel = ([t, x]) => TEMAS.some((y) => y.id === t) && esObjeto(x) && typeof x.metodo === 'string' && Object.hasOwn(METODOS, x.metodo) && esObjeto(x.pesos) && esLista(Object.keys(x.pesos)) && Object.values(x.pesos).every((w) => PESOS.includes(w));
/** El peso de una fórmula que ya no está no se guarda: la próxima toma ese mismo lugar («f1») y nacería sin contar. */
const sinHuerfanos = (pesos, formulas) => Object.fromEntries(Object.entries(pesos).filter(([id]) => !/^f\d+$/.test(id) || formulas.some((f) => f.id === id)));
const nivelesDe = (x, formulas) => (esObjeto(x) ? Object.fromEntries(Object.entries(x).filter(esNivel).map(([t, { metodo, pesos }]) => [t, { metodo, pesos: sinHuerfanos(pesos, formulas) }])) : {});

/** Lo que se agregó después: una vista guardada antes no lo trae. Una fórmula que ya no se entiende se salta y no se lleva la vista entera. */
function agregado({ diseno, numeros = {}, formulas = [], niveles = {}, anchos = {} }) {
  if (!esObjeto(numeros) || !Object.entries(numeros).every(([t, ids]) => esId(t) && esLista(ids)) || !Array.isArray(formulas)) return null;
  const son = formulas.map(revisaFormula).filter(Boolean);
  return { diseno: disenoDe(diseno).id, numeros: Object.fromEntries(Object.entries(numeros).filter(([t]) => TEMAS.some((x) => x.id === t))), formulas: son.filter((f, k) => son.findIndex((g) => g.id === f.id) === k).slice(0, CUANTAS), niveles: nivelesDe(niveles, son), anchos: revisaAnchos(anchos) };
}

/** Si lo guardado las pliega todas, «Frente externo» se abre: lleva los avisos. */
const abreUna = (plegadas) => (SECCIONES.amanecio.every((id) => plegadas.includes(id)) ? plegadas.filter((id) => id !== 'afuera') : plegadas);

/** Lo guardado, ya revisado, o null si no se entiende. Se guarda lo oculto y no lo visible: así un tema nuevo se ve. */
export function revisa(x) {
  if (x?.v !== 1 || !esLista(x.plegadas) || !cada(x.orden, CON_ORDEN, esLista) || !cada(x.ocultos, SE_OCULTAN, sonPesos)) return null;
  const mas = agregado(x);
  return mas && { v: 1, orden: deHoy(x.orden), plegadas: abreUna(x.plegadas.filter((id) => SE_PLIEGAN.includes(id))), ocultos: deHoy(x.ocultos), ...mas };
}

const cuantas = (x) => (esObjeto(x) ? Object.keys(x).length : 1);
const menosPesos = (niveles, quedan) => Object.entries(quedan).some(([t, { pesos }]) => cuantas(niveles[t].pesos) > cuantas(pesos));
/** ¿Se dejó algo de lo guardado porque no se entiende? */
const perdio = ({ niveles = {}, anchos = {} }, valor) => cuantas(niveles) > cuantas(valor.niveles) || menosPesos(niveles, valor.niveles) || cuantas(anchos) > cuantas(valor.anchos);

/** ``almacen`` es una función: con las cookies bloqueadas, hasta nombrar ``localStorage`` da error. */
export function lee(almacen) {
  let texto = null;
  try { texto = almacen().getItem(CLAVE); } catch { return { valor: DE_SIEMPRE, aviso: NO_SE_LEE, sinAcceso: true }; }
  if (texto === null) return { valor: DE_SIEMPRE, aviso: '' };
  try {
    const guardado = JSON.parse(texto), valor = revisa(guardado);
    if (valor) return { valor, aviso: perdio(guardado, valor) ? EN_PARTE : '' };
  } catch { /* Una vista ilegible no puede impedir ver el tablero. */ }
  return { valor: DE_SIEMPRE, aviso: NO_SE_LEE };
}

// --- Deshacer ------------------------------------------------------------------------------------------------------

/** Una lista de cambios vacía y una que no está son lo mismo: al releer lo guardado, la vacía desaparece. */
const lleno = (x) => (esObjeto(x) && !Object.keys(x).length ? undefined : x);
const igual = (a, b) => JSON.stringify(lleno(a)) === JSON.stringify(lleno(b));
/** Quita de ``ahora`` lo que cambió de ``de`` a ``a``, y deja lo demás: otra pestaña pudo tocar otra cosa. Lo que ya no está como quedó en
 * ``a`` lo cambió alguien después, y no se toca. */
function sinCambio(ahora, de, a) {
  if (igual(de, a)) return ahora;
  if ([ahora, de, a].every(esObjeto)) {
    const claves = [...new Set([...Object.keys(ahora), ...Object.keys(de)])];
    return Object.fromEntries(claves.map((k) => [k, sinCambio(ahora[k], de[k], a[k])]).filter(([, x]) => x !== undefined));
  }
  return igual(ahora, a) ? de : ahora;
}
const sinPliegues = (ahora, de, a) => [...ahora.filter((id) => de.includes(id) || !a.includes(id)), ...de.filter((id) => !a.includes(id) && !ahora.includes(id))];
/** ``hechos``: [[de, a], …], cada cambio de una persona en orden. Devuelve ``pref`` sin ellos. */
export const deshace = (pref, hechos) => hechos.reduceRight((p, [de, a]) => {
  const plegadas = sinPliegues(p.plegadas, de.plegadas, a.plegadas);
  return { ...sinCambio(p, de, a), plegadas: igual([...plegadas].sort(), [...de.plegadas].sort()) ? de.plegadas : abreUna(plegadas) };
}, pref);
/** Lo que aquí cambió desde ``base`` y no se pudo guardar, puesto sobre lo que hay guardado ahora. Son solo preferencias: ningún dato de adentro espera aquí. */
export const conPendiente = (guardado, base, pref) => deshace(guardado, [[pref, base]]);
/** Suma un cambio a los hechos: los seguidos se juntan en uno. */
export function conHecho(hechos, de, a) {
  const ultimo = hechos.at(-1);
  return ultimo && JSON.stringify(ultimo[1]) === JSON.stringify(de) ? [...hechos.slice(0, -1), [ultimo[0], a]] : [...hechos, [de, a]];
}

/** Devuelve qué decirle a la persona: nada si quedó guardado. La vista de siempre se borra en vez de guardarse. */
export function guarda(almacen, pref) {
  try {
    if (esDeSiempre(pref)) almacen().removeItem(CLAVE);
    else almacen().setItem(CLAVE, JSON.stringify(pref));
    return '';
  } catch { return NO_GUARDA; }
}

export const esMia = (evento) => evento.key === CLAVE || evento.key === null;
