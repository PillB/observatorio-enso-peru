// Lo que cada persona elige ver y en qué orden. Solo presentación: nunca los datos, los permisos ni las reglas de gravedad.
// Se guarda en este navegador: identificadores de secciones y temas, y un peso de 0 a 2 de lo que se quitó. Nunca una cifra, un
// nombre ni un lugar (docs/tablero/preferencias.md).
const CLAVE = 'enso-tablero-preferencias-v1';

export const NO_GUARDA = 'Este navegador no deja guardar su vista: los cambios duran hasta que cierre o recargue la página.';
export const NO_SE_LEE = 'No se pudo leer la vista que tenía guardada: se muestra la original. Puede volver a armarla en «Personalizar».';

/** Las secciones de cada pantalla, en el orden de siempre, y su nombre. */
export const SECCIONES = { amanecio: ['afuera', 'mapa', 'adentro'], viene: ['lluvia', 'zonas', 'medidas'] };
export const SECCION = { afuera: 'Frente externo', mapa: 'Mapa', adentro: 'Frente interno', lluvia: 'Probabilidad de lluvia fuerte', zonas: 'Riesgo, capacidad y recuperación', medidas: 'Medidas y señales' };
/** Las que se pliegan a un lado. «Frente externo» no: lleva los avisos, y es la que crece cuando las otras se pliegan. */
export const SE_PLIEGAN = ['mapa', 'adentro', 'zonas', 'medidas'];

/** ``temas`` es de la vista anterior, con doce filas: se acepta al leer y no se usa. Los cinco temas de hoy son ``tarjetas``. */
const CON_ORDEN = ['amanecio', 'viene', 'tarjetas', 'bloques', 'temas'];
const SE_OCULTAN = ['tarjetas', 'bloques', 'temas'];
/** ``ocultos``: qué quitó la persona y cuánto pesaba al quitarlo (``gravedad``, en disposicion.js): si empeora, vuelve. */
export const DE_SIEMPRE = Object.freeze({ v: 1, orden: {}, plegadas: [], ocultos: {} });

// --- El orden ------------------------------------------------------------------------------------------------------

/** Los ``ids`` de hoy en el orden guardado. Uno que no estaba guardado (un tema nuevo) entra detrás del que lo precede de
 * siempre, no al final: ahí nadie lo vería llegar. Uno guardado que hoy no viene se salta. */
export function enOrden(ids, guardado = []) {
  const lista = guardado.filter((id) => ids.includes(id));
  ids.forEach((id, k) => { if (!lista.includes(id)) lista.splice(k ? lista.indexOf(ids[k - 1]) + 1 : 0, 0, id); });
  return lista;
}

/** La lluvia ocupa todo el ancho: va arriba o abajo de las otras dos, nunca en medio. */
const enRenglones = (ids) => {
  const chicas = ids.filter((id) => id !== 'lluvia');
  return ids[0] === 'lluvia' ? [['lluvia'], chicas] : [chicas, ['lluvia']];
};

/** Las secciones de una pantalla por renglones, en el orden de la persona. */
export function renglones(pref, pantalla) {
  const ids = enOrden(SECCIONES[pantalla], pref.orden[pantalla]);
  return pantalla === 'viene' ? enRenglones(ids) : [ids];
}

const corre = (lista, x, a) => { const sin = lista.filter((y) => y !== x); return [...sin.slice(0, a), x, ...sin.slice(a)]; };

/** Mueve ``id`` ``paso`` lugares, hacia el principio (negativo) o hacia el final. En el borde no cambia nada. */
export function movido(lista, id, paso) {
  return corre(lista, id, Math.min(lista.length - 1, Math.max(0, lista.indexOf(id) + paso)));
}

/** Lo mismo entre renglones: quien está en el borde del suyo se lleva el renglón entero. */
export function movidoEnRenglones(filas, id, paso) {
  const suya = filas.find((f) => f.includes(id)), dentro = movido(suya, id, paso);
  if (dentro.join() !== suya.join()) return filas.map((f) => (f === suya ? dentro : f)).flat();
  return corre(filas, suya, Math.min(filas.length - 1, Math.max(0, filas.indexOf(suya) + paso))).flat();
}

// --- Los cambios. Cada uno devuelve otra vista; ninguno toca la anterior --------------------------------------------

/** ``ids``, el orden nuevo de una lista. Si es ``original``, no se guarda ninguno: volver a mano a la vista original es tenerla. */
export const conOrden = (pref, lista, ids, original = []) => ({ ...pref, orden: { ...pref.orden, [lista]: ids.join() === original.join() ? [] : ids } });
/** Los dos que siguen reciben cómo tiene que quedar, y no «lo contrario de antes»: con dos pestañas, lo de antes pudo cambiar. */
export function conPliegue(pref, id, plegada) {
  const demas = pref.plegadas.filter((x) => x !== id);
  return { ...pref, plegadas: plegada && SE_PLIEGAN.includes(id) ? [...demas, id] : demas };
}
/** Quita ``id`` de la vista, con lo que pesa hoy; con ``peso`` nulo, lo devuelve. */
export function conOculto(pref, lista, id, peso) {
  const { [id]: _, ...demas } = pref.ocultos[lista] || {};
  return { ...pref, ocultos: { ...pref.ocultos, [lista]: peso === null ? demas : { ...demas, [id]: peso } } };
}
export const conTodos = (pref, lista) => ({ ...pref, ocultos: { ...pref.ocultos, [lista]: {} } });

export const esDeSiempre = (pref) => pref.plegadas.join() === DE_SIEMPRE.plegadas.join() && Object.values(pref.orden).every((l) => !l.length) && Object.values(pref.ocultos).every((o) => !Object.keys(o).length);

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

/** Lo guardado, ya revisado, o null si no se entiende. Se guarda lo oculto y no lo visible: así un tema nuevo se ve. */
export function revisa(x) {
  if (x?.v !== 1 || !esLista(x.plegadas) || !cada(x.orden, CON_ORDEN, esLista) || !cada(x.ocultos, SE_OCULTAN, sonPesos)) return null;
  return { v: 1, orden: deHoy(x.orden), plegadas: x.plegadas.filter((id) => SE_PLIEGAN.includes(id)), ocultos: deHoy(x.ocultos) };
}

/** ``almacen`` es una función: con las cookies bloqueadas, hasta nombrar ``localStorage`` da error. */
export function lee(almacen) {
  try {
    const texto = almacen().getItem(CLAVE);
    const valor = texto === null ? DE_SIEMPRE : revisa(JSON.parse(texto));
    if (valor) return { valor, aviso: '' };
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
