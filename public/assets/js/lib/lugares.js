// Buscar un departamento, una provincia o un distrito por lo que la persona escribe. Lo usan Mi zona y la Memoria de
// desastres: hasta el 28-12-2026 cada una comparaba a su modo, y «Castila», «Castilla, Piura», «Cuzco» o «Chosica» no
// encontraban nada; en la Memoria, tampoco «piura» sin elegirlo de la lista, y la página no decía nada.
//
// Reglas, en este orden: el nombre tal cual; el nombre como suena («Cuzco», «Nasca»); el nombre con su provincia o su
// departamento en cualquier orden («piura castilla»); un nombre que la gente usa y no es el oficial («Chosica»); los que
// empiezan así; y, solo como pregunta, los que lo llevan dentro («surco») o tienen una letra distinta («Castila»). Nunca
// se abre un lugar por parecido: se ofrece. Sin DOM: se prueba con node.

import { html } from './dom.js';

const collator = new Intl.Collator('es');
/** Cuántas opciones se ofrecen de los que empiezan así o se parecen; si hay más se dice cuántas (``mas``). Los que se llaman
 * exactamente así van todos: con diez «Santa Rosa» se cortaba en ocho, y el de Pallasca no se encontraba. */
export const MAX_OPCIONES = 8;

/** Etiqueta única de cada lugar para el buscador: «Chosica · Lima, Lima» (distrito · provincia, departamento). */
export function placeLabels(names) {
  const dep = names.departamento, prov = names.provincia, dist = names.distrito;
  const out = new Map();
  const add = (label, code) => { let l = label, n = 2; while (out.has(l)) l = `${label} (${n++})`; out.set(l, code); };
  for (const [c, n] of Object.entries(dep)) add(`${n} · departamento`, c);
  for (const [c, n] of Object.entries(prov)) add(`${n} · provincia de ${dep[c.slice(0, 2)] || ''}`, c);
  for (const [c, n] of Object.entries(dist)) add(`${n} · ${prov[c.slice(0, 4)] || ''}, ${dep[c.slice(0, 2)] || ''}`, c);
  return out;
}

/** Lo que se escribe corto o con cifras, como está en el nombre oficial: «26 de octubre», «Sta. Rosa», «Pto. Inca». */
const ENTERO = { 26: 'veintiseis', 27: 'veintisiete', sta: 'santa', sto: 'santo', pto: 'puerto' };
/** Sin mayúsculas, tildes, signos ni espacios de más: «  piúra » → «piura». */
const llano = (s) => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
  .replace(/[^a-z0-9]+/g, ' ').trim().split(' ').map((w) => ENTERO[w] || w).join(' ');

/** Lo que en el Perú suena igual se escribe igual: c, k y qu; s, z y c; b y v; ll e y; la h muda. */
const SONIDOS = [[/qu(?=[ei])/g, 'k'], [/c(?=[ei])/g, 's'], [/ch/g, '#'], [/[cq]/g, 'k'], [/h/g, ''], [/#/g, 'ch'],
  [/z/g, 's'], [/v/g, 'b'], [/ll|y/g, 'i'], [/g(?=[ei])/g, 'j'], [/(.)\1+/g, '$1']];
const suena = (s) => SONIDOS.reduce((t, [de, a]) => t.replace(de, a), llano(s));
const junto = (s) => s.replace(/ /g, '');

/** Nombres que la gente usa y no son el oficial de su distrito: su pueblo, sus iniciales o su nombre corto. Los pueblos
 * están en ese distrito según el nomenclátor que usa el proyecto (lo comprueba tests/js/lugares.test.mjs). */
export const OTROS_NOMBRES = {
  Chosica: '150118', 'Ñaña': '150118', Carapongo: '150118', Vitarte: '150103', 'Huaycán': '150103', 'Zárate': '150132',
  Pucallpa: '250101', 'Puerto Maldonado': '170101', 'Cerro de Pasco': '190101', 'Tingo María': '100601', Quillabamba: '080901',
  'Aguaytía': '250301', Yauri: '080801', 'La Merced': '120301', Pedregal: '040520', Cartavio: '130207',
  Huachipa: '150118', Cajamarquilla: '150118', 'Canto Grande': '150132', Manchay: '150123', Surco: '150140', SJL: '150132', SMP: '150135', SJM: '150133', VES: '150142', VMT: '150143', JLO: '140105',
};

const INDICES = new WeakMap();
/** Cada lugar de las etiquetas con las formas de su nombre y los de los lugares que lo contienen. Un nombre de uso común
 * entra como un lugar más de su distrito, que además «contiene» el nombre oficial: «Lurigancho Chosica», «Ate Vitarte». */
function indice(labels) {
  if (!INDICES.has(labels)) {
    const deCodigo = new Map([...labels].map(([l, c]) => [c, { l, n: l.split(' · ')[0] }]));
    const forma = (nombre, code, de, mas) => ({ label: deCodigo.get(code).l, code, llano: llano(nombre), suena: suena(nombre), de: de.map(suena), en: de.map(llano), ...mas });
    const arriba = (code) => [4, 2].filter((n) => n < code.length).map((n) => deCodigo.get(code.slice(0, n))?.n).filter(Boolean);
    const oficiales = [...deCodigo].map(([c, { n }]) => forma(n, c, arriba(c)));
    const otros = Object.entries(OTROS_NOMBRES).filter(([, c]) => deCodigo.has(c)).map(([n, c]) => forma(n, c, [deCodigo.get(c).n, ...arriba(c)], { otro: n }));
    INDICES.set(labels, [...oficiales, ...otros]);
  }
  return INDICES.get(labels);
}

const NIVEL = { distrito: 6, cercado: 6, provincia: 4, departamento: 2, region: 2 };
const PALABRA_NIVEL = /\b(distrito|cercado|provincia|departamento|region)\b/g;
/** Lo escrito, partido: el texto sin «distrito de…» y el nivel que pide (0 si no lo dice o dice dos). «Cercado de Lima»
 * es el distrito que se llama como su provincia. */
function pregunta(text) {
  const t = llano(text).replace(/^(la )?ciudad del? | ciudad$/, ''), dichos = t.match(PALABRA_NIVEL) || [];
  const alInicio = /^(?:el |la )?(distrito|cercado|provincia|departamento|region)\b/.exec(t);
  const nivel = alInicio ? NIVEL[alInicio[1]] : dichos.length === 1 ? NIVEL[dichos[0]] : 0;
  const q = dichos.length ? t.replace(PALABRA_NIVEL, ' ').replace(/^\s*(?:el |la )?\s*(?:de |del )?/, '').replace(/\s+(?:de|del)\s+(?=de|del|$)/g, ' ').replace(/\s+/g, ' ').trim() : t;
  return { q, nivel };
}

/** Lo escrito sin los nombres de ``de`` (la provincia, el departamento), en cualquier orden, y sin el «de» o el «en» que
 * los unía. */
function sinContexto(texto, de) {
  let t = ` ${texto} `;
  for (const n of [...de].sort((a, b) => b.length - a.length)) t = t.replace(` ${n} `, ' ');
  return t.trim().replace(/(^| )((de|del|en) ?)+$/, '');
}
const soloContiene = (resto, de) => !sinContexto(resto, de);

/** El lugar se llama ``q`` y lo demás de lo escrito son su provincia o su departamento: «castilla piura». */
function conSuLugar(p, q) {
  if (q.startsWith(`${p.suena} `) && soloContiene(q.slice(p.suena.length + 1), p.de)) return true;
  return q.endsWith(` ${p.suena}`) && soloContiene(q.slice(0, -p.suena.length - 1), p.de);
}

/** Si dos palabras difieren en una sola letra: una de más, una de menos, una cambiada o dos seguidas al revés. */
export function unaLetra(a, b) {
  if (Math.abs(a.length - b.length) > 1 || a === b) return a === b;
  let i = 0;
  while (i < a.length && a[i] === b[i]) i++;
  if (a.length !== b.length) return a.length > b.length ? a.slice(i + 1) === b.slice(i) : a.slice(i) === b.slice(i + 1);
  return a.slice(i + 1) === b.slice(i + 1) || (a[i] === b[i + 1] && a[i + 1] === b[i] && a.slice(i + 2) === b.slice(i + 2));
}

const LEVEL_ORDER = (a, b) => a.code.length - b.code.length || collator.compare(a.label, b.label);
/** «Chanchamayo (La Merced) · Chanchamayo, Junín»: quien buscó La Merced ve por qué se le ofrece Chanchamayo. */
const rotulo = (p) => (!p.otro || llano(p.label).includes(p.llano) ? p.label : p.label.replace(' · ', ` (${p.otro}) · `));
const unicos = (list) => [...new Map([...list].reverse().map((p) => [p.code, p])).values()].sort(LEVEL_ORDER);
/** Las opciones, de la más grande a la más chica, sin repetir lugar, y cuántas quedaron fuera. */
function opciones(list, extra = {}, tope = MAX_OPCIONES) {
  const orden = unicos(list), mas = orden.length - tope;
  return { choices: orden.slice(0, tope).map((p) => [rotulo(p), p.code]), ...(mas > 0 ? { mas } : {}), ...extra };
}

/** Piura departamento, provincia y distrito son el mismo lugar visto de más lejos o de más cerca: se toma el más
 * grande. Castilla provincia (Arequipa) y Castilla distrito (Piura) no: entonces se pregunta. */
function decide(list, extra, tope) {
  const orden = unicos(list), { code, otro } = orden[0];
  return orden.every((p) => p.code.startsWith(code)) ? { code, ...(otro ? { otro } : {}) } : opciones(orden, extra, tope);
}

const sinArticulo = (q) => q.replace(/^(el|la|los|las) (?=...)/, '');
/** Los pasos que sí abren un lugar, del más seguro al menos seguro. */
const PASOS = [
  (q, list) => list.filter((p) => p.llano === q),
  (q, list) => { const s = suena(q); return list.filter((p) => p.suena === s || junto(p.suena) === junto(s)); },
  (q, list) => { const s = suena(q); return list.filter((p) => conSuLugar(p, s)); },
  (q, list) => { const s = sinArticulo(q); return s === q ? [] : list.filter((p) => p.llano === s); }, // «el Callao»
];

/** Una sola letra distinta, también si partió el nombre en dos. Con tres letras todo se parece a todo. */
const cerca = (a, b) => a.length >= 4 && (unaLetra(a, b) || (a.length >= 6 && unaLetra(junto(a), junto(b))));
/** Lo escrito (``q``; ``s``, como suena) se parece a un lugar: por cómo se escribe, por cómo suena o quitando antes su
 * provincia y su departamento («Castila, Piura»). */
const CASI = [(p, q) => cerca(q, p.llano), (p, q, s) => cerca(s, p.suena), (p, q) => cerca(sinContexto(q, p.en), p.llano), (p, q, s) => cerca(sinContexto(s, p.de), p.suena)];

/** Los que solo se parecen: se ofrecen, nunca se abren. Con las palabras de lo escrito dentro («porres») o con una letra
 * distinta («Castila»). */
function parecidos(q, list) {
  const dentro = q.length >= 4 ? list.filter((p) => ` ${p.llano} `.includes(` ${q} `)) : [];
  if (dentro.length) return opciones(dentro, { casi: true });
  const s = suena(q);
  const casi = CASI.map((es) => () => list.filter((p) => es(p, q, s))).reduce((h, busca) => (h.length ? h : busca()), []);
  return casi.length ? opciones(casi, { casi: true }) : {};
}

/** «San Juan» se llaman cuatro lugares, y «San Juan de Lurigancho» y otros empiezan igual: los que no se ofrecen se cuentan. */
function conLosQueEmpiezan(m, inicio) {
  if (!m.choices) return m;
  const puestos = new Set(m.choices.map(([, c]) => c)), empiezan = unicos(inicio).filter((p) => !puestos.has(p.code)).length - (m.mas || 0);
  return empiezan > 0 ? { ...m, empiezan } : m;
}

/** Lo que escribió la persona. Devuelve ``{ code }`` si hay un lugar que tomar (con ``otro`` si lo dijo con un nombre que
 * no es el oficial), ``{ choices: [[etiqueta, código], …], mas, casi, inicio }`` si hay que elegir (``casi``: ninguno se
 * llama así, solo se parecen; ``inicio``: empiezan así; ``mas``: cuántos no caben; ``empiezan``: cuántos
 * más empiezan así), o ``{}`` si nada se parece.
 * Un nombre que es a la vez departamento, provincia y distrito (Piura, Lima, Cusco) toma el más grande: es lo que pide
 * quien escribe solo «Piura»; la provincia y el distrito quedan a un paso en las listas. Un nombre de lugares distintos
 * (Castilla en Arequipa y en Piura, los varios distritos «Santa Rosa») pide elegir. */
export function matchPlace(labels, text) {
  const raw = String(text || '').trim();
  if (labels.has(raw)) return { code: labels.get(raw) };
  const { q, nivel } = pregunta(raw);
  if (q.length < 2) return {};
  const list = indice(labels).filter((p) => !nivel || p.code.length === nivel);
  const hits = PASOS.reduce((h, paso) => (h.length ? h : paso(q, list)), []);
  const inicio = q.length < 3 ? [] : list.filter((p) => p.llano.startsWith(q));
  if (hits.length) return conLosQueEmpiezan(decide(hits, {}, Infinity), inicio);
  if (q.length < 3) return {};
  return inicio.length ? decide(inicio, { inicio: true }) : parecidos(q, list);
}

const quien = (text) => `«${String(text).trim().slice(0, 60)}»`;
const quisoDecir = (text, n) => `No encontramos ${quien(text)}. ¿Quiso decir ${n === 1 ? 'este lugar' : 'uno de estos'}?`;
const cualEs = (n, inicio) => `Hay ${n} lugares ${inicio ? 'que empiezan así' : 'con ese nombre'}. ¿Cuál es el suyo?`;
const otrosAsi = (n) => (n ? ` Hay ${n} más que ${n === 1 ? 'empieza' : 'empiezan'} así: escriba más del nombre.` : '');
const recorte = (vistos, n) => (n > vistos ? ` Aquí van ${vistos} de ${n}: si no está el suyo, escriba también su provincia o su departamento.` : '');
/** Una frase con lo que halló la búsqueda, para quien la ve y para quien la escucha. ``siNo``: qué hacer cuando no hay
 * nada parecido, que depende de la página (Mi zona tiene listas; la Memoria, un mapa). */
export function frase(text, m = {}, siNo = 'Revise el nombre o elija en las listas.') {
  if (!String(text || '').trim()) return 'Escriba el nombre de un distrito, una provincia o un departamento.';
  if (!m.choices?.length) return `No encontramos ${quien(text)}. ${siNo}`;
  const n = m.choices.length + (m.mas || 0);
  return `${m.casi ? quisoDecir(text, n) : cualEs(n, m.inicio)}${recorte(m.choices.length, n)}${otrosAsi(m.empiezan)}`;
}

/** Con «change» (salir del campo o tomar una opción de la lista) se busca tras una pausa, y solo si la persona no pasó a otro
 * control: la respuesta empuja o redibuja el botón que está tocando, y el toque se perdía. Devuelve cómo dejar de esperar. */
export function alSalir(q, caja, busca, ms = 250) {
  let tras = 0;
  const pasoAOtro = () => document.activeElement !== q && caja.contains(document.activeElement);
  const olvida = () => clearTimeout(tras);
  q.addEventListener('change', () => {
    olvida();
    tras = setTimeout(() => { if (q.isConnected && !pasoAOtro()) busca(); }, ms);
  });
  return olvida;
}

/** Las opciones, una por línea y del tamaño de un dedo. ``href(código)``: a dónde lleva cada una. */
export const listaOpciones = (choices, href) => (choices?.length ? html`<ul class="lugar-ops">${choices.map(([l, c]) => html`<li><a class="btn ghost" href="${href(c)}" data-lugar="${c}">${l}</a></li>`)}</ul>` : '');
