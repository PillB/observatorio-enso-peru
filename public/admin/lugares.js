// Lugares del Perú para la consola de lugares: nombres, orden, búsqueda y qué hacer con lo elegido que no se agregó.
// Sin pantalla. Un lugar es su UBIGEO: 2 dígitos el departamento, 4 la provincia y 6 el distrito.

const llano = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();

/** [código, nombre] en orden alfabético. Un objeto con claves como «10» y «01» sale con «10» primero. */
export const porNombre = (nombres, prefijo = '') => Object.entries(nombres).filter(([c]) => c.startsWith(prefijo)).sort((a, b) => a[1].localeCompare(b[1], 'es'));

export function nombreDe(g, code) {
  const dep = g.departments[code.slice(0, 2)] || code.slice(0, 2);
  if (code.length === 2) return dep;
  const prov = g.provinces[code.slice(0, 4)] || code.slice(0, 4);
  return code.length === 4 ? `${prov} (provincia, ${dep})` : `${g.districts[code] || code} (${prov}, ${dep})`;
}

/** [rótulo, código] de cada sugerencia de la búsqueda, cada nivel en orden alfabético. */
export const rotulos = (g) => [
  ...porNombre(g.departments).map(([c, n]) => [`${n} — departamento`, c]),
  ...porNombre(g.provinces).map(([c, n]) => [`${n} — provincia de ${g.departments[c.slice(0, 2)]}`, c]),
  ...porNombre(g.districts).map(([c, n]) => [`${n} — distrito de ${g.provinces[c.slice(0, 4)]}, ${g.departments[c.slice(0, 2)]}`, c]),
];

/** Los lugares que se llaman como lo escrito, sin mirar acentos; una sugerencia completa es uno solo. */
export function busca(g, texto) {
  const q = llano(texto);
  if (!q) return [];
  const exacta = rotulos(g).find(([r]) => llano(r) === q);
  if (exacta) return [exacta[1]];
  return [g.departments, g.provinces, g.districts].flatMap((n) => porNombre(n)).filter(([, n]) => llano(n) === q).map(([c]) => c);
}

/** `elegidos` con `code`: uno más preciso reemplaza a su departamento o provincia, y al revés. */
export const conLugar = (elegidos, code) => [...elegidos.filter((c) => !c.startsWith(code) && !code.startsWith(c)), code];

/**
 * Al guardar, lo que quedó en las listas o en la búsqueda sin tocar «Agregar» también cuenta: guardar sin eso grababa los
 * lugares equivocados de antes como si una persona los hubiera corregido.
 *   elegidos: los de la lista; revisados: si la persona ya agregó o quitó alguno; sueltos: códigos sin agregar
 * → {elegidos, quedan}. `quedan`: los de antes que nadie miró; con alguno hay que preguntar en vez de guardar
 */
export function alGuardar({ elegidos, revisados, sueltos }) {
  const dentro = (code) => elegidos.includes(code) || (revisados && elegidos.some((c) => c.startsWith(code)));
  const nuevos = sueltos.filter((c) => c && !dentro(c));
  const todos = nuevos.reduce(conLugar, elegidos);
  return { elegidos: todos, quedan: nuevos.length && !revisados ? todos.filter((c) => !nuevos.includes(c)) : [] };
}
