// Lo que cada persona elige ver y en qué orden. Solo presentación: nunca los datos, los permisos ni las reglas de gravedad.
// Se guarda en este navegador: identificadores de secciones, temas, diseño e indicadores, si quiere ver las marcas de color, su estilo y su modo claro u oscuro, qué efectos prendió, un peso de 0 a 2 de lo que se quitó, cómo se calcula el color de cada tema, y de cada
// fórmula, su límite y los departamentos que elige. Nunca un dato, un resultado ni un nombre (docs/tablero/preferencias.md).
import { revisaAnchos } from './anchos.js';
import { DE_BASE, disenoDe } from './disenos.js';
import { revisaEfectos } from './efectos.js';
import { ESTILO_BASE, esModo, estiloDe, MODO_BASE } from './estilos.js';
import { CUANTAS, revisaFormula } from './formulas.js';
import { revisaLectura } from './lectura.js';
import { DE_BASE_NIVEL, METODOS, PESOS } from './nivel-tema.js';
import { DE_BASE_PERIODO, esPeriodo } from './periodo.js';
import { revisaPantallas } from './pantallas-suyas.js';
import { TEMAS } from './temas.js';
import { DE_BASE_TEXTO, textoDe } from './texto-nivel.js';

const CLAVE = 'enso-tablero-preferencias-v1';

export const NO_GUARDA = 'Este navegador no deja guardar su vista: los cambios duran hasta que cierre o recargue la página.';
export const NO_SE_LEE = 'No se pudo leer la vista que tenía guardada: se muestra la original. Puede volver a armarla en «Personalizar».';

export const EN_PARTE = 'Una parte de la vista que tenía guardada no se pudo leer o no cupo, y quedó como la original: revise en «Personalizar» los indicadores, el cálculo del color y el ancho de las secciones.';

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
/** ``marcas``: si quiere ver las marcas de color junto a los números. De siempre no se ven. */
/** ``cinta``: si se ve la cinta de avisos y eventos en rojo. De siempre, sí. */
/** ``estilo`` y ``modo``: el aspecto (estilos.js). */
/** ``texto``: cuánto dice cada número en su tarjeta, de 1 a 4 (texto-nivel.js). */
/** ``anchos``: las partes de cada sección de «Cómo amaneció» (anchos.js); vacío, los de siempre. */
/** ``niveles``: de cada tema, cómo se calcula su color y los pesos que no son 1; solo si no es lo de siempre. */
/** ``numeros``: los elegidos de cada tema, solo si no son los de siempre. ``formulas``: las que armó, se vean o no. */
/** ``efectos``: los que prendió la persona (efectos.js); vacío, ninguno. */
/** ``periodo``: qué periodo se mira (periodo.js). No es parte de la vista: elegirlo no la vuelve personal, y «Volver a la vista original» no lo cambia. */
/** ``lectura``: tamaño, contraste, letra, espacio y movimiento (lectura.js). Tampoco es parte de la vista: quien necesita la letra grande no la pierde con «Volver a la vista original». */
/** ``pantallas``: lo propio de cada pantalla aparte (pantallas-suyas.js). Va en un campo suyo: metido en ``orden`` o ``anchos``, una pestaña con el código de antes dejaría toda la vista. */
export const DE_SIEMPRE = Object.freeze({ v: 1, orden: {}, plegadas: [], ocultos: {}, diseno: DE_BASE, numeros: {}, formulas: [], niveles: {}, anchos: {}, marcas: false, cinta: true, texto: DE_BASE_TEXTO, estilo: ESTILO_BASE, modo: MODO_BASE, efectos: [], periodo: DE_BASE_PERIODO, lectura: {}, pantallas: {} });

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
export const conMarcas = (pref, marcas) => ({ ...pref, marcas });
export const conCintaDe = (pref, cinta) => ({ ...pref, cinta });
export const conTextoDe = (pref, nivel) => ({ ...pref, texto: textoDe(nivel).nivel });
export const conEfecto = (pref, id, si) => ({ ...pref, efectos: revisaEfectos(si ? [...pref.efectos, id] : pref.efectos.filter((x) => x !== id)) });
export const conEstilo = (pref, id) => ({ ...pref, estilo: estiloDe(id).id });
/** El estilo y el modo de siempre: es lo que una pantalla aparte comparte con las demás. */
export const sinAspecto = (pref) => ({ ...pref, ...aspectoDe(ESTILO_BASE, MODO_BASE) });
export const conModo = (pref, modo) => ({ ...pref, ...aspectoDe(pref.estilo, modo) });
export const conPeriodoDe = (pref, periodo) => ({ ...pref, periodo });
export const conLecturaDe = (pref, lectura) => ({ ...pref, lectura });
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
export const nivelDe = (pref, tema) => ({ metodo: DE_BASE_NIVEL, pesos: {}, ...pref.niveles[tema] });
/** Lo de siempre no se guarda. */
export function conNivel(pref, tema, { metodo, pesos }) {
  const { [tema]: _, ...demas } = pref.niveles, son = Object.fromEntries(Object.entries(pesos).filter(([, w]) => w !== 1));
  return { ...pref, niveles: metodo === DE_BASE_NIVEL && !Object.keys(son).length ? demas : { ...demas, [tema]: { metodo, pesos: son } } };
}
export const conMetodo = (pref, tema, metodo) => conNivel(pref, tema, { ...nivelDe(pref, tema), metodo });
export const conPeso = (pref, tema, id, peso) => { const { metodo, pesos } = nivelDe(pref, tema); return conNivel(pref, tema, { metodo, pesos: { ...pesos, [id]: peso } }); };
/** Un nombre que no se repite. Con el primero libre («f1»), el de una fórmula borrada pasaba a otra, y una segunda pestaña le aplicaba a la nueva lo que era de la vieja. */
export const nombreNuevo = () => `f${Math.floor(Math.random() * 1e12)}`;
/** Una fórmula nueva. Devuelve también su id; '' si no se entiende o ya hay muchas. */
export function conFormula(pref, x, nombra = nombreNuevo) {
  let id = nombra();
  while (pref.formulas.some((f) => f.id === id)) id = nombra();
  const f = revisaFormula({ ...x, id });
  return f && pref.formulas.length < CUANTAS ? { pref: { ...pref, formulas: [...pref.formulas, f] }, id } : { pref, id: '' };
}
/** La fórmula se va de la lista y del tema que la mostraba. */
export function sinFormula(pref, id) {
  const numeros = Object.entries(pref.numeros).map(([t, ids]) => [t, ids.filter((x) => x !== id)]).filter(([, ids]) => ids.length);
  const sin = { ...pref, numeros: Object.fromEntries(numeros), formulas: pref.formulas.filter((f) => f.id !== id) };
  return Object.keys(pref.niveles).reduce((p, tema) => conPeso(p, tema, id, 1), sin); // ni su peso queda guardado
}

/** ¿Se ve como siempre? Sus fórmulas guardadas no cambian lo que se ve. */
const conSuAspecto = (pref) => pref.marcas || !pref.cinta || pref.estilo !== ESTILO_BASE || pref.modo !== MODO_BASE || pref.texto !== DE_BASE_TEXTO;
export const seVeDeSiempre = (pref) => pref.diseno === DE_BASE && !conSuAspecto(pref) && !pref.efectos.length && !Object.keys(pref.numeros).length && !Object.keys(pref.niveles).length && !Object.keys(pref.anchos).length && pref.plegadas.join() === DE_SIEMPRE.plegadas.join() && Object.values(pref.orden).every((l) => !l.length) && Object.values(pref.ocultos).every((o) => !Object.keys(o).length);

export const esDeSiempre = (pref) => seVeDeSiempre(pref) && !pref.formulas.length && pref.periodo === DE_BASE_PERIODO && !Object.keys(pref.lectura).length && !Object.keys(pref.pantallas).length;
/** «Volver a la vista original» no toca lo de otra pantalla ni borra las fórmulas: armarlas costó, y sin elegirlas no se ven. */
export const original = (pref) => ({ ...DE_SIEMPRE, formulas: pref.formulas, periodo: pref.periodo, lectura: pref.lectura, pantallas: pref.pantallas });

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
/** Una fórmula que ya no está no deja ni su lugar ni su peso. */
export const quedaEn = (formulas) => (id) => !/^f\d+$/.test(id) || formulas.some((f) => f.id === id);
const sinHuerfanos = (pesos, formulas) => Object.fromEntries(Object.entries(pesos).filter(([id]) => quedaEn(formulas)(id)));
export const numerosDe = (numeros, formulas) => Object.fromEntries(Object.entries(numeros).map(([t, ids]) => [t, TEMAS.some((x) => x.id === t) ? ids.filter(quedaEn(formulas)) : []]).filter(([, ids]) => ids.length));
const nivelesDe = (x, formulas) => (esObjeto(x) ? Object.fromEntries(Object.entries(x).filter(esNivel).map(([t, { metodo, pesos }]) => [t, { metodo, pesos: sinHuerfanos(pesos, formulas) }]).filter(([, x]) => x.metodo !== DE_BASE_NIVEL || Object.keys(x.pesos).length)) : {});

const seVen = ({ marcas, cinta }) => ({ marcas: marcas === true, cinta: cinta !== false });
const aspectoDe = (estilo, modo) => ({ estilo: estiloDe(estilo).id, modo: esModo(modo) ? modo : MODO_BASE });

/** Lo que se agregó después: una vista guardada antes no lo trae. Una fórmula que ya no se entiende se salta y no se lleva la vista entera. */
function agregado({ diseno, numeros = {}, formulas = [], niveles = {}, anchos = {}, estilo, modo, efectos, periodo, lectura, pantallas, texto, ...resto }) {
  if (!esObjeto(numeros) || !Object.entries(numeros).every(([t, ids]) => esId(t) && esLista(ids)) || !Array.isArray(formulas)) return null;
  const validas = formulas.map(revisaFormula).filter(Boolean), son = validas.filter((f, k) => validas.findIndex((g) => g.id === f.id) === k).slice(0, CUANTAS);
  return { diseno: disenoDe(diseno).id, numeros: numerosDe(numeros, son), formulas: son, niveles: nivelesDe(niveles, son), anchos: revisaAnchos(anchos), ...seVen(resto), texto: textoDe(texto).nivel, ...aspectoDe(estilo, modo), efectos: revisaEfectos(efectos), periodo: esPeriodo(periodo) ? periodo : DE_BASE_PERIODO, lectura: revisaLectura(lectura), pantallas: revisaPantallas(pantallas) };
}

/** Si lo guardado las pliega todas, «Frente externo» se abre: lleva los avisos. */
export const abreUna = (plegadas) => (SECCIONES.amanecio.every((id) => plegadas.includes(id)) ? plegadas.filter((id) => id !== 'afuera') : plegadas);

/** Lo guardado, ya revisado, o null si no se entiende. Se guarda lo oculto y no lo visible: así un tema nuevo se ve. */
export function revisa(x) {
  if (x?.v !== 1 || !esLista(x.plegadas) || !cada(x.orden, CON_ORDEN, esLista) || !cada(x.ocultos, SE_OCULTAN, sonPesos)) return null;
  const mas = agregado(x);
  return mas && { v: 1, orden: deHoy(x.orden), plegadas: abreUna(x.plegadas.filter((id) => SE_PLIEGAN.includes(id))), ocultos: deHoy(x.ocultos), ...mas };
}

const cuantas = (x) => (esObjeto(x) ? Object.keys(x).length : 1);
/** «El peor» sin pesos es lo de siempre: que no se guarde no es una pérdida. */
const propios = (niveles) => (esObjeto(niveles) ? Object.fromEntries(Object.entries(niveles).filter(([, x]) => x?.metodo !== DE_BASE_NIVEL || !esObjeto(x.pesos) || cuantas(x.pesos))) : niveles);
const menosPesos = (niveles, quedan) => Object.entries(quedan).some(([t, { pesos }]) => cuantas(niveles[t].pesos) > cuantas(pesos));
const cuantosIds = (numeros) => Object.values(numeros).flat().length;
/** ¿Se dejó algo de lo guardado porque no se entiende? */
const perdio = ({ niveles = {}, anchos = {}, formulas = [], numeros = {} }, valor) => new Set(formulas.map((f) => f?.id)).size > valor.formulas.length || cuantosIds(numeros) > cuantosIds(valor.numeros) || cuantas(propios(niveles)) > cuantas(valor.niveles) || menosPesos(niveles, valor.niveles) || cuantas(anchos) > cuantas(valor.anchos);

/** ``almacen`` es una función: con las cookies bloqueadas, hasta nombrar ``localStorage`` da error. */
export function lee(almacen) {
  let texto = null;
  try { texto = almacen().getItem(CLAVE); } catch { return { valor: DE_SIEMPRE, aviso: NO_SE_LEE, sinAcceso: true }; }
  if (texto === null) return { valor: DE_SIEMPRE, aviso: '' };
  try {
    const guardado = JSON.parse(texto), valor = revisa(guardado);
    if (valor) return { valor, aviso: perdio(guardado, valor) || cuantas(guardado.pantallas ?? {}) > cuantas(valor.pantallas) ? EN_PARTE : '' };
  } catch { /* Una vista ilegible no puede impedir ver el tablero. */ }
  return { valor: DE_SIEMPRE, aviso: NO_SE_LEE };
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
