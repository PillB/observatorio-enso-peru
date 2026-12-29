// El lugar que nombra una pregunta: departamento, provincia o distrito, con los nombres de Mi zona (resumen.json).
//
// Antes se buscaba solo el nombre de un departamento dentro del texto: «va a llover en san martin de porres» mandaba a
// una persona de Lima a los avisos de San Martín, en la selva. Aquí gana siempre el nombre más largo, y si un nombre es
// de varios lugares (Miraflores está en Lima y en Arequipa) se pregunta cuál.

import { DEP_NAMES } from './departamentos.js';
import { palabras, casi } from './texto.js';

/** Los códigos con sus dos cifras: ``DEP_NAMES`` guarda «10» como número. */
const DEPS = Object.fromEntries(Object.entries(DEP_NAMES).map(([c, n]) => [String(c).padStart(2, '0'), n]));

/** Otros nombres de uso diario → el nombre oficial y dónde está. Los que son un pueblo llevan su nombre bien escrito, para
 * decir en qué distrito o provincia está (``apodoEn``). */
const APODOS = [
  ['chosica', 'Lurigancho', '15', 'Chosica'], ['cajamarquilla', 'Lurigancho', '15', 'Cajamarquilla'], ['sjl', 'San Juan de Lurigancho', '15'], ['smp', 'San Martín de Porres', '15'],
  ['vmt', 'Villa María del Triunfo', '15'], ['sjm', 'San Juan de Miraflores', '15'], ['villa salvador', 'Villa El Salvador', '15'],
  ['surco', 'Santiago de Surco', '15'], ['cercado de lima', 'Lima', '1501'], ['huaycan', 'Ate', '15', 'Huaycán'], ['manchay', 'Pachacámac', '15', 'Manchay'],
  ['pucallpa', 'Coronel Portillo', '25', 'Pucallpa'], ['puerto maldonado', 'Tambopata', '17', 'Puerto Maldonado'], ['cerro de pasco', 'Pasco', '19', 'Cerro de Pasco'], ['tingo maria', 'Rupa-rupa', '10', 'Tingo María'],
  ['machu picchu', 'Machupicchu', '08'],
];

/** Nombres de lugar que también son palabras de todos los días («mala», «llama», «la mar»): solo cuentan si la frase los
 * nombra como lugar («en Mala», «distrito de Mala») o si no dice nada más. */
const COMUNES = new Set([
  'alca', 'ambar', 'anco', 'anta', 'arma', 'arenal', 'asia', 'ate', 'balsas', 'baños', 'belen', 'caja', 'canas', 'chao', 'choco', 'chupa', 'cocas', 'copa',
  'cuenca', 'cura', 'frias', 'grau', 'hongos', 'huaso', 'iberia', 'independencia', 'jesus', 'lagunas', 'llama', 'lomas', 'mala', 'manas', 'mangas', 'manta', 'mara', 'marca', 'marcas',
  'marco', 'maria', 'marias', 'mito', 'mato', 'molino', 'moro', 'pampas', 'paras', 'pausa', 'progreso', 'quinua', 'recta', 'roble', 'rosario', 'sama', 'sana', 'sandia', 'sano',
  'santa', 'sauce', 'sexi', 'sucre', 'supe', 'suyo', 'tambo', 'tanta', 'tate', 'tigre', 'tinta', 'tomas', 'toro', 'unido', 'vice', 'victoria', 'pilar', 'constitucion',
  'el alto', 'el milagro', 'el oro', 'el prado', 'la capilla', 'la cruz', 'la cuesta', 'la mar', 'la matanza', 'la morada', 'la pampa', 'la primavera', 'las lomas', 'las piedras',
  'rio grande', 'rio negro', 'rio santiago', 'rio tambo', 'tres unidos',
].map((n) => palabras(n).join(' ')));
/** Lo que va delante de un lugar, como suena («asia» es «hacia»). */
const ANTES_LUGAR = new Set(['en', 'desde', 'asia', 'bibo']);
/** «Avenida Piura», «jirón Cusco»: una calle con ese nombre está en cualquier ciudad. */
// «El río Rímac» pasa por muchos distritos: no es el del Rímac. El río Piura sí se busca en su departamento.
const CALLE = new Set(['abenida', 'ab', 'kaye', 'jiron', 'jr', 'pasaje', 'psje', 'kay']);
const NIVEL = { departamento: 2, rejion: 2, probinsia: 4, distrito: 6 };

const clave = (n) => palabras(n).join(' ');
/** Los códigos del lugar que tiene ese apodo. */
const deApodo = (m, oficial, dentro) => (m.get(clave(oficial)) || []).filter((c) => c.startsWith(dentro) && c !== dentro);
/** Map(nombre como suena → [códigos]) de los nombres del sitio, o solo de los departamentos si aún no se leyeron. */
export function indice(nombres) {
  const m = new Map();
  const pon = (n, c) => m.set(clave(n), [...(m.get(clave(n)) || []), c]);
  const { departamento, provincia, distrito } = nombres || { departamento: DEPS };
  for (const de of [departamento, provincia, distrito]) Object.entries(de || {}).forEach(([c, n]) => pon(n, c));
  for (const [apodo, oficial, dentro] of APODOS) deApodo(m, oficial, dentro).forEach((c) => pon(apodo, c));
  return m;
}
const HECHO = new WeakMap();
const SOLO_DEPS = indice(null);
/** El índice de esos nombres: se arma una vez. */
export function indiceDe(nombres) {
  if (!nombres) return SOLO_DEPS;
  if (!HECHO.has(nombres)) HECHO.set(nombres, indice(nombres));
  return HECHO.get(nombres);
}

const LARGO = 7; // palabras del nombre de lugar más largo
/** La palabra que dice de qué se habla antes de ``i``, sin «de», «la» ni «el». */
function antes(t, i) {
  let k = i - 1;
  while (k >= 0 && ['de', 'la', 'el', 'del', 'los', 'las'].includes(t[k])) k--;
  return t[k] || '';
}
/** Si el nombre que empieza en ``i`` y tiene ``n`` palabras está dicho como lugar. */
function valeAqui(t, i, n, nombre) {
  const p = antes(t, i);
  if (CALLE.has(p) || (p === 'rio' && !SOLO_DEPS.has(nombre))) return false;
  return !COMUNES.has(nombre) || n === t.length || ANTES_LUGAR.has(p) || p in NIVEL;
}
/** El nombre más largo que empieza en la palabra ``i``: { n, codigos, nombre } o null. */
function desde(t, i, m) {
  for (let n = Math.min(LARGO, t.length - i); n > 0; n--) {
    const nombre = t.slice(i, i + n).join(' ');
    if (m.has(nombre) && valeAqui(t, i, n, nombre)) return { i, n, codigos: nivelPedido(m.get(nombre), antes(t, i)) };
  }
  return null;
}
/** «Provincia de Piura»: solo las provincias. Si no hay ninguna de ese nivel, todas. */
function nivelPedido(codigos, p) {
  const de = codigos.filter((c) => c.length === NIVEL[p]);
  return de.length ? de : codigos;
}

function hallados(t, m) {
  const out = [];
  for (let i = 0; i < t.length; i++) {
    const x = desde(t, i, m);
    if (x) { out.push(x); i += x.n - 1; }
  }
  return out;
}

const dentroDe = (a, b) => a !== b && a.startsWith(b);
const sueltos = (codigos) => codigos.filter((c) => !codigos.some((b) => dentroDe(c, b)));
/** De los códigos con el mismo nombre, el más grande: «Piura» es el departamento, que contiene a su provincia y su
 * distrito. El nombre de un departamento es siempre el departamento. Los que no están dentro de otro quedan. */
function mayores(codigos) {
  const dep = codigos.find((c) => c.length === 2);
  return dep ? [dep] : sueltos(codigos);
}
/** «El Porvenir, Trujillo»: de los varios El Porvenir, el que está dentro del otro lugar nombrado. */
function afinados(x, todos) {
  const otros = todos.filter((y) => y !== x).flatMap((y) => y.codigos);
  const en = x.codigos.filter((c) => otros.some((o) => dentroDe(c, o)));
  return mayores(en.length ? en : x.codigos);
}

/** Los códigos de lugar que nombra una frase (``palabras``): uno si está claro, varios si hay que preguntar. */
export function lugaresEn(t, m) {
  const xs = hallados(t, m);
  const cs = [...new Set(xs.flatMap((x) => afinados(x, xs)))];
  return cs.filter((c) => !cs.some((d) => dentroDe(d, c)));
}
/** Lo que dice la frase además del lugar: nada en «distrito de San Juan de Lurigancho». */
export function sinLugares(t, m) {
  const dichos = new Set(hallados(t, m).flatMap((x) => Array.from({ length: x.n }, (_, k) => x.i + k)));
  return t.filter((w, i) => !dichos.has(i) && w !== 'en' && !(w in NIVEL));
}

/** El pueblo que nombra la frase, si el sitio lo busca por su distrito: «Chosica» es de Lurigancho. O ''. */
export function apodoEn(t, m) {
  const dichos = new Set(hallados(t, m).map((x) => t.slice(x.i, x.i + x.n).join(' ')));
  return APODOS.find(([apodo, , , nombre]) => nombre && dichos.has(clave(apodo)))?.[3] || '';
}

/** Los otros lugares que se llaman igual que ``code`` y no están dentro de él: hay un distrito La Libertad en Huaraz. */
export function homonimos(code, m) {
  const mismos = [...m.values()].find((cs) => cs.includes(code)) || [];
  return sueltos(mismos.filter((c) => c !== code && !dentroDe(c, code)));
}

/** Los lugares que se escriben casi así, si no se halló ninguno: «chiclyo» → Chiclayo. Solo palabras largas dichas como
 * un lugar («en chiclyo») o casi solas: «segura» se escribe casi como Sechura. */
export function parecidos(t, m) {
  const largas = t.filter((w, i) => w.length >= 6 && (t.length <= 2 || ANTES_LUGAR.has(antes(t, i))));
  const cs = [...m].filter(([n]) => n.length >= 6 && largas.some((w) => Math.abs(w.length - n.length) <= 1 && casi(n, w))).flatMap(([, c]) => mayores(c));
  return cs.length <= 3 ? cs : [];
}

/** El departamento que nombra un texto, sin la lista de distritos. «San Martín de Porres» no es San Martín: un nombre
 * seguido de «de» es de otro lugar, y no se dice ninguno. */
export function depIn(texto) {
  const t = palabras(texto);
  const x = hallados(t, SOLO_DEPS).find((y) => t[y.i + y.n] !== 'de');
  return x ? x.codigos[0] : '';
}
