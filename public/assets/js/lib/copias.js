// Los avisos que faltan porque su fuente no se leyó, con copia o sin ella, y los que no llegaron del SENAMHI sino de una copia (la
// capa del INDECI o lo que guardó un recolector: python/enso/respaldos.py). Sin decirlo, un mapa sin color se lee como calma.
import { html } from './dom.js';
import { fmtDate } from './format.js';
import { joinEs } from './lista.js';

/** Fuentes del grupo que nunca dan un nivel (focos de calor y sismos medidos): si fallan, no falta el color de ningún lugar. */
export const SIN_AVISOS = new Set(['firms-focos', 'usgs-sismos']);

/** «SENAMHI · avisos de activación de quebradas (GeoServer…)» → «avisos de activación de quebradas». */
const que = (s) => String(s.name || s.id || '').replace(/^SENAMHI · /, '').replace(/\s*\(.*$/, '');
const dia = (s) => (s.noticeDay ? fmtDate(s.noticeDay, { year: false }) : '');

/** De quién es la copia que se leyó y de qué día es su aviso, o ''. */
export const deQuien = (s) => (s.ok && s.copyFrom ? `copia del ${s.copyFrom}${dia(s) ? ` con el aviso del ${dia(s)}` : ''}` : '');

const rechazada = (s) => `Falta lo que dice ahora el SENAMHI (${que(s)}): no se pudo leer de su servidor y ${s.copyFrom ? `la copia del ${s.copyFrom}` : 'la última copia guardada'} no sirve, porque ${s.copyRejected}.`;
const corto = (s) => String(s.name || s.id || '').replace(/\s*\(.*$/, '');

/** Lo que falta: una línea por fuente cuya copia no sirvió y una con todas las demás que no se leyeron. Si no se leyó ninguna, el
 * mapa ya lo dice y no se repite la lista entera. */
export function faltan(src) {
  const no = src.filter((s) => !s.ok && !SIN_AVISOS.has(s.id));
  const sin = src.some((s) => s.ok) ? no.filter((s) => !s.copyRejected).map(corto) : [];
  return [...no.filter((s) => s.copyRejected).map(rechazada), ...(sin.length ? [`No hay una lectura completa y al día de: ${sin.join('; ')}.`] : [])];
}

/** Lo que se leyó de la copia de otra institución, en una línea, o ''. */
export function copiadas(src) {
  const list = src.filter(deQuien);
  if (!list.length) return '';
  return `El servidor del SENAMHI no respondió y esto se leyó de una copia: ${joinEs(list.map((s) => `${que(s)} (${deQuien(s)})`))}.`;
}

/** Los dos recuadros del mapa. ``icono``: [el de alerta, el de información]. */
export function notas(src = [], [alerta, info]) {
  const no = faltan(src), si = copiadas(src);
  return html`${no.length ? html`<div class="notice notice-alert amap-falta">${alerta}<div>${no.map((t) => html`<p>${t}</p>`)}<p><strong>Un lugar sin color puede tener un aviso.</strong> Consulte a la institución de cada aviso.</p></div></div>` : ''}${si ? html`<p class="notice notice-info amap-copia">${info}<span>${si}</span></p>` : ''}`;
}
