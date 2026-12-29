// Dos direcciones por aviso: la página que abre una persona y la respuesta de datos que leyó el observatorio.
//
// El SENAMHI publica varios avisos (lluvias de 24 horas, ríos, quebradas, incendios) como capas de datos, sin una
// página por aviso. Hasta el 25-12-2026 el título de esos avisos abría el archivo de datos: una pantalla de texto que
// nadie entiende. Desde entonces feed.json trae ``url`` (página para personas), ``urlOf`` = «institucion» si esa página
// es la de la institución y no la del aviso, y ``dataUrl`` (lo que se leyó). Lo arma python/enso/enlaces.py; aquí está
// la misma regla para las publicaciones anteriores, que solo traen ``url``.

import { html, safeUrl } from './dom.js';

/** Lo que delata una consulta de datos en la dirección, y un archivo de datos por su extensión. */
const CONSULTA = /[?&](?:service=wfs|outputformat=|f(?:ormat)?=(?:p?json|geojson|csv)\b)|\/rest\/services\//i;
const ARCHIVO = /\.(?:(?:geo)?json|csv)$/i;

/** Si la dirección responde datos y no una página que una persona pueda leer. */
export function esDato(url) {
  const u = String(url || '');
  return CONSULTA.test(u) || ARCHIVO.test(u.split(/[?#]/)[0]);
}

/** La página de cada institución que publica avisos como datos, con el artículo de su nombre. */
const PAGINA = {
  SENAMHI: 'https://www.senamhi.gob.pe/', INDECI: 'https://portal.indeci.gob.pe/', USGS: 'https://earthquake.usgs.gov/',
  'NASA FIRMS': 'https://firms.modaps.eosdis.nasa.gov/',
};
const DE = { 'NASA FIRMS': 'de la NASA', DHN: 'de la DHN' };

/** «SENAMHI» de «SENAMHI», «SENAMHI · avisos hidrológicos (…)» o «SENAMHI (Telegram)». */
const institucion = (it) => String(it.institution || it.outlet || it.name || '').split(/ [·(]/)[0].trim();

/**
 * Las direcciones de un aviso o de una nota: ``pagina`` (vacía si no se conoce ninguna para personas), ``general`` si
 * esa página es la de la institución y no la del aviso, y ``datos``, la respuesta que se leyó.
 */
export function enlaces(it) {
  const url = it.url || '';
  if (esDato(url)) return { pagina: PAGINA[institucion(it)] || '', general: true, datos: it.dataUrl || url };
  return { pagina: url, general: it.urlOf === 'institucion', datos: it.dataUrl || '' };
}

/** El texto de un enlace: si abre un archivo de datos, lo dice. */
export const nombra = (url, texto) => (esDato(url) && !/archivo de datos/.test(texto) ? `${texto} (archivo de datos)` : texto);

/** Un enlace que se abre en otra pestaña. ``atributos``: lo que se agrega, ya marcado con ``raw()``. */
const enlace = (url, texto, atributos = '') => html`<a href="${safeUrl(url)}" rel="noopener" target="_blank"${atributos}>${nombra(url, texto)}</a>`;

/** El nombre del enlace a la fuente: ``propio`` si es la página del aviso, o la página de quien lo publica. */
export const nombrePagina = (it, propio) => (enlaces(it).general ? `Página ${DE[institucion(it)] || `del ${institucion(it)}`}` : propio);

/** Un título: el enlace a la página del aviso, o solo el texto si el aviso no tiene una. Nunca el archivo de datos ni una
 * portada que no habla del aviso. */
export function titulo(it, texto, atributos = '') {
  const { pagina, general } = enlaces(it);
  return pagina && !general ? enlace(pagina, texto, atributos) : texto;
}

/** Un título y, entre paréntesis, lo que haya si el aviso no tiene página propia: la de su institución y el archivo de
 * datos. Para las listas que no llevan una línea de fuentes. */
export function tituloYDatos(it, texto, atributos = '') {
  const { pagina, general, datos } = enlaces(it);
  const mas = [general && pagina ? enlace(pagina, nombrePagina(it), atributos) : '', datos ? enlace(datos, 'archivo de datos', atributos) : ''].filter(Boolean);
  return html`${titulo(it, texto, atributos)}${mas.length ? html` <span class="muted small">(${mas.map((x, i) => html`${i ? ' · ' : ''}${x}`)})</span>` : ''}`;
}
