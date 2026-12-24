// El mapa por departamento de la subpestaña «fen»: colores, puntos y la lista que dice en palabras lo mismo.
import { html, raw } from '../../../lib/dom.js';
import { numero } from './comun.js';

const NIVEL_RIO = { 2: 'Naranja', 3: 'Rojo' };
export const SIN_REGISTROS = 'sin registros que entren en este conteo';

export const valoresDe = (i) => i.porDepartamento || i.rangoPorDepartamento || null;

/** El valor de un departamento, en palabras. Lo que falta no es cero: se dice por qué. */
export function textoValor(i, v) {
  if (v === null) return 'sin dato';
  return i.rangoPorDepartamento ? NIVEL_RIO[v] : numero(v);
}

/** Cuánto color lleva un valor. En ``sentido: baja`` lo grave es lo bajo: un embalse vacío, una siembra que cae. */
export const peso = (i, v) => (i.sentido === 'baja' ? Math.max(0, i.tope - v) : v);

/** En un empate manda el orden que traiga el indicador, si trae uno. */
const puesto = (i, dep) => (i.orden ? i.orden.indexOf(dep) : 0);

/** [departamento, valor] de lo más grave a lo menos; lo que no tiene dato, al final. */
export const ordenados = (i) => Object.entries(valoresDe(i))
  .sort(([ca, a], [cb, b]) => (b === null ? -1 : peso(i, b)) - (a === null ? -1 : peso(i, a)) || puesto(i, ca) - puesto(i, cb));

/** El color de un departamento, como atributos de SVG: la política de la página bloquea style="…" y lo dejaría negro. */
function relleno(i, v, max) {
  if (v === undefined) return raw('fill="var(--bg-sunk)"');
  if (v === null) return raw('fill="url(#fen-rayas)"');
  const p = peso(i, v);
  return raw(`fill="var(--brand)" fill-opacity="${p ? (0.2 + (0.8 * p) / max).toFixed(2) : 0}"`);
}

/** Los puntos de un indicador en el centro de su distrito o provincia; varios en el mismo lugar son un solo círculo. */
export function agrupa(i, geo) {
  const sitios = new Map();
  for (const [ubigeo, texto] of i.puntos || []) {
    if (!geo.points[ubigeo]) continue;
    if (!sitios.has(ubigeo)) sitios.set(ubigeo, []);
    sitios.get(ubigeo).push(texto);
  }
  return [...sitios].map(([ubigeo, textos]) => ({ dep: ubigeo.slice(0, 2), xy: geo.points[ubigeo], textos }));
}

const RAYAS = raw('<defs><pattern id="fen-rayas" width="9" height="9" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="9" height="9" fill="var(--bg-elev)"/><rect width="3" height="9" fill="var(--fg-3)"/></pattern></defs>');

function punto({ dep, xy, textos }) {
  const r = (6 + 2 * Math.sqrt(textos.length - 1)).toFixed(1);
  const mas = textos.length > 4 ? `\ny ${textos.length - 4} más` : '';
  return html`<circle data-dep="${dep}" cx="${xy[0]}" cy="${xy[1]}" r="${r}"><title>${textos.slice(0, 4).join('\n')}${mas}</title></circle>`;
}

/** El dibujo. No lo lee un lector de pantalla: a su lado va siempre la lista con los mismos valores. */
export function dibujo(i, geo, elegido = '') {
  const v = valoresDe(i);
  const max = Math.max(1, ...Object.values(v).map((x) => (x === null ? 0 : peso(i, x))));
  const area = (d) => html`<path data-dep="${d.code}" d="${d.d}" ${relleno(i, v[d.code], max)}><title>${d.name}: ${v[d.code] === undefined ? SIN_REGISTROS : textoValor(i, v[d.code])}</title></path>`;
  const contorno = geo.departments.find((d) => d.code === elegido);
  return html`<svg viewBox="0 0 ${geo.width} ${geo.height}" aria-hidden="true" focusable="false">${RAYAS}
      ${geo.departments.map(area)}${contorno ? html`<path class="fen-elegido" d="${contorno.d}"/>` : ''}${agrupa(i, geo).map(punto)}</svg>`;
}

/** Cómo se lee el mapa, en frases. */
export function leyenda(i, geo) {
  const v = valoresDe(i);
  const nulos = Object.values(v).includes(null);
  const grises = geo.departments.some((d) => v[d.code] === undefined);
  return html`El mapa muestra ${i.cuenta}. ${i.sentido === 'baja' ? 'Cuanto más intenso el color, más baja la cifra.' : 'Cuanto más intenso el color, más alta la cifra o el nivel.'}
    ${i.puntos?.length ? 'Cada punto está en el centro de su distrito o provincia, no en el lugar exacto. ' : ''}${nulos ? html`Rayado, «sin dato»: ${i.motivoSinDato} ` : ''}${grises ? 'En gris, los departamentos sin registros que entren en este conteo: pueden tener otros en la tabla, y eso no prueba que no haya casos.' : ''}`;
}

/** Mapa y lista por departamento de un indicador, para las páginas de tema. */
export function porDepartamento(i, geo) {
  const nombre = Object.fromEntries(geo.departments.map((d) => [d.code, d.name]));
  return html`<div class="fen-map">${dibujo(i, geo)}
    <div><p class="small">${leyenda(i, geo)}</p>
      <div class="table-wrap"><table class="data"><caption class="visually-hidden">${i.titulo}, por departamento</caption><thead><tr><th scope="col">Departamento</th><th scope="col">${i.rangoPorDepartamento ? 'Nivel más alto' : 'Cantidad'}</th></tr></thead>
      <tbody>${ordenados(i).map(([c, x]) => html`<tr><th scope="row">${nombre[c]}</th><td>${textoValor(i, x)}</td></tr>`)}</tbody></table></div></div></div>`;
}
