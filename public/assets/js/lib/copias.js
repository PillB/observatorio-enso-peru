// Los avisos que no llegaron del SENAMHI, sino de una copia (la capa del INDECI o lo que guardó un recolector), y los que
// faltan porque esa copia ya había terminado (python/enso/respaldos.py). Sin decirlo, un mapa sin color se lee como calma.
import { html } from './dom.js';
import { fmtDate } from './format.js';
import { joinEs } from './lista.js';

/** «SENAMHI · avisos de activación de quebradas (GeoServer…)» → «avisos de activación de quebradas». */
const que = (s) => String(s.name || s.id || '').replace(/^SENAMHI · /, '').replace(/\s*\(.*$/, '');
const dia = (s) => (s.noticeDay ? fmtDate(s.noticeDay, { year: false }) : '');

/** De quién es la copia que se leyó y de qué día es su aviso, o ''. */
export const deQuien = (s) => (s.ok && s.copyFrom ? `copia del ${s.copyFrom}${dia(s) ? ` con el aviso del ${dia(s)}` : ''}` : '');

/** Lo que falta: una línea por fuente cuya copia no sirvió. */
export const faltan = (src) => src.filter((s) => !s.ok && s.copyRejected).map((s) =>
  `No se sabe si el SENAMHI tiene ahora ${que(s)}: su servidor no respondió y ${s.copyFrom ? `la copia del ${s.copyFrom}` : 'la última copia guardada'} no sirve, porque ${s.copyRejected}.`);

/** Lo que se leyó de la copia de otra institución, en una línea, o ''. */
export function copiadas(src) {
  const list = src.filter(deQuien);
  if (!list.length) return '';
  return `El servidor del SENAMHI no respondió y esto se leyó de una copia: ${joinEs(list.map((s) => `${que(s)} (${deQuien(s)})`))}.`;
}

/** Los dos recuadros del mapa. ``icono``: [el de alerta, el de información]. */
export function notas(src = [], [alerta, info]) {
  const no = faltan(src), si = copiadas(src);
  return html`${no.length ? html`<div class="notice notice-alert amap-falta">${alerta}<div>${no.map((t) => html`<p>${t}</p>`)}<p><strong>Un lugar sin color puede tener un aviso.</strong> Consulte al SENAMHI.</p></div></div>` : ''}${si ? html`<p class="notice notice-info amap-copia">${info}<span>${si}</span></p>` : ''}`;
}
