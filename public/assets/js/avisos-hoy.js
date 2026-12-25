// La franja de la portada: en cuántos departamentos hay ahora un aviso oficial en rojo, antes que cualquier otra cosa.
//
// Usa las mismas cuentas que el mapa de alertas (alertmap.js: ``prepare`` y ``depState``): las dos no pueden diferir.
// No asigna niveles: repite el que dio cada institución. «No hay rojo» se dice con cuántas fuentes contestaron y sin
// tranquilizar, porque una fuente caída no es un lugar sin peligro.

import { html, raw } from './lib/dom.js';
import { ICON } from './icons.js';
import { DEP_NAMES } from './lib/departamentos.js';
import { joinEs } from './zona.js';
import { prepare, depState, rankNow, ago } from './alertmap.js';
import { PHONES } from './content.js';

const ROJO = 3;
const AHORA = new Set(['vigente', 'en-curso']);
/** De qué avisan los rojos, en este orden: el 25-12-2026 había rojo por lluvias en la costa norte y por incendios
 * forestales en Lima, y «rojo en 8 departamentos» sin decir de qué se leía como lluvias en los ocho. Un aviso que la
 * publicación no clasificó se busca por su título (los de «precipitaciones para 24 horas» llegan sin clasificar). */
const MOTIVOS = [
  ['Lluvias', ['lluvias'], /lluvia|precipitaci/i], ['Ríos e inundaciones', ['inundacion'], /\br[ií]o\b|caudal|desborde/i], ['Huaicos', ['huaico'], /quebrada|hua[iy]co/i],
  ['Oleaje', ['oleaje'], /oleaje/i], ['Sismo o tsunami', ['sismo'], /sismo|tsunami/i], ['Volcán', ['volcan'], /volc[aá]n/i], ['Viento', ['viento'], /viento/i],
  ['Incendios forestales', ['incendio'], /incendio/i], ['Calor', ['calor'], /calor/i], ['Frío', ['frio'], /fr[ií]o|friaje|helada/i],
];
const OTROS = 'Otros avisos';
/** El primer motivo, en ese orden, de los avisos en rojo de un departamento. */
export function motivoDe(rojos) {
  const hit = MOTIVOS.find(([, hz, re]) => rojos.some((a) => a.hazards.some((h) => hz.includes(h)) || re.test(a.title)));
  return hit ? hit[0] : OTROS;
}
const zonas = (codes) => `zonas de ${codes.length} ${codes.length === 1 ? 'departamento' : 'departamentos'}`;
const nombres = (codes) => joinEs(codes.map((c) => DEP_NAMES[c]));

/** Suma un departamento a la cuenta: su nivel de hoy y, si está en rojo, de qué. */
function suma(out, d, list) {
  const st = depState(list, d);
  const hoy = st.soon ? 0 : st.rank;
  if (hoy > 0) out[hoy].push(d);
  if (st.later === ROJO || (st.soon && st.rank === ROJO)) out.luego.push(d);
  if (hoy !== ROJO) return;
  const m = motivoDe(list.filter((a) => AHORA.has(a.phase) && rankNow(a, d) === ROJO));
  out.motivos.set(m, [...(out.motivos.get(m) || []), d]);
}

/** Los departamentos con cada nivel ahora (``3`` rojo, ``2`` naranja, ``1`` amarillo) y los que llegan a rojo en los
 * próximos días sin estarlo hoy (``luego``), por código. */
export function nivelesHoy(feed, now = Date.now()) {
  const { alerts, sources, generatedAt } = prepare(feed, now);
  const out = { 3: [], 2: [], 1: [], luego: [], motivos: new Map(), sources, generatedAt };
  for (const d of Object.keys(DEP_NAMES).sort()) suma(out, d, alerts.filter((a) => a.deps.includes(d)));
  return out;
}

const mapa = html`<a href="#/noticias">Ver el mapa de alertas</a>`;
const telefonos = html`En una emergencia llame al ${PHONES.slice(0, 2).map(([n, quien], i) => html`${i ? ' o al ' : ''}<a href="tel:${n}">${n}</a> (${quien})`)}.`;
/** «Leído hace 3 h», y cuántas fuentes faltaron si faltó alguna. */
const leido = (n, now) => {
  const faltan = n.sources.total - n.sources.ok;
  return `Leído ${ago(n.generatedAt, now)}${faltan ? `; ${faltan} de ${n.sources.total} fuentes de avisos no ${faltan === 1 ? 'respondió' : 'respondieron'}` : ''}.`;
};
const porMotivo = (n) => [...MOTIVOS.map(([m]) => m), OTROS].filter((m) => n.motivos.has(m)).map((m) => html`<strong>${m}:</strong> ${nombres(n.motivos.get(m))}. `);
const luego = (n) => (n.luego.length ? html` En los próximos días llega a rojo ${n[3].length ? 'también ' : ''}en ${zonas(n.luego)}: ${nombres(n.luego)}.` : '');

const caja = (cls, icon, body) => html`<div class="notice hoy ${cls}" role="status">${raw(icon)}<p>${body}</p></div>`;

function sinRojo(n, now) {
  const otros = [[2, 'naranja'], [1, 'amarillo']].filter(([k]) => n[k].length).map(([k, t]) => `${t} en ${zonas(n[k])}`);
  return caja(n.luego.length ? 'notice-warn' : 'notice-info', n.luego.length ? ICON.triangle : ICON.info,
    html`Ahora no hay avisos oficiales en rojo${otros.length ? `; hay ${otros.join(' y ')}` : ''}.${luego(n)} Eso no quiere decir que no haya peligro. ${mapa}. <span class="muted small">${leido(n, now)}</span>`);
}

/** La franja. ``feed``: undefined mientras se lee, null si no se pudo leer. */
export function franjaHoy(feed, now = Date.now()) {
  if (feed === undefined) return caja('notice-info', ICON.info, html`<span class="muted">Leyendo los avisos oficiales de hoy…</span>`);
  const n = feed ? nivelesHoy(feed, now) : null;
  if (!n || !n.sources.ok) {
    return caja('notice-warn', ICON.triangle, html`No se pudieron leer los avisos oficiales: esta página no sabe si su zona tiene uno. Véalos en el <a href="https://www.senamhi.gob.pe/?p=aviso-meteorologico" rel="noopener" target="_blank">SENAMHI</a> y el <a href="https://www.gob.pe/indeci" rel="noopener" target="_blank">INDECI</a>. ${telefonos}`);
  }
  if (!n[3].length) return sinRojo(n, now);
  return caja('notice-alert', ICON.octagon,
    html`<strong>Avisos oficiales en rojo ahora, en ${zonas(n[3])}.</strong> ${porMotivo(n)}${luego(n)} ${mapa}. ${telefonos} <span class="muted small">${leido(n, now)}</span>`);
}
