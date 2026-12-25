// La franja de la portada: en cuántos departamentos hay ahora un aviso oficial en rojo, antes que cualquier otra cosa.
//
// Usa las mismas cuentas que el mapa de alertas (alertmap.js: ``prepare`` y ``depState``): las dos no pueden diferir.
// No asigna niveles ni vigencias: repite los que dio cada institución, cada una por separado. Nunca dice «no hay avisos
// en rojo»: el sitio solo sabe lo que leyó. Dice cuántos leyó y que ninguno está en rojo; y si la lectura es vieja,
// faltó una fuente o hay un aviso con el nivel sin leer, dice que no lo sabe (``dudas``).

import { html, raw } from './lib/dom.js';
import { ICON } from './icons.js';
import { DEP_NAMES } from './lib/departamentos.js';
import { joinEs, SIN_NIVEL } from './zona.js';
import { prepare, depState, rankNow, rankLater, ago } from './alertmap.js';
import { PHONES } from './content.js';

const H = 36e5;
const ROJO = 3;
const AHORA = new Set(['vigente', 'en-curso']);
/** Pasadas estas horas la lectura es vieja: la misma cuenta con que el mapa la marca (``alertmap.scopeNote``). */
const HORAS_VIEJA = 12;
/** Lo que llega por una copia del recolector del Perú, que corre una vez al día: el límite de ``observatory.py``
 * (``RELAY_STALE_HOURS``). El sitio acepta copias de hasta 7 días y la fuente sigue figurando como leída. */
const HORAS_COPIA = 36;
/** Un mensaje «en evaluación» (la DHN mira si un sismo genera un tsunami) importa un día (``severity.EVALUATION_HOURS``). */
const HORAS_EVALUA = 24;
/** Fuentes del grupo que nunca dan un nivel (focos de calor y sismos medidos): si fallan, no hay un rojo por conocer. */
const SIN_AVISOS = new Set(['firms-focos', 'usgs-sismos']);
/** De qué avisan los rojos, en este orden: primero lo que deja menos tiempo. El 25-12-2026 había rojo por lluvias en
 * la costa norte y por incendios forestales en Lima, y «rojo en 8 departamentos» se leía como lluvias en los ocho. El
 * título se mira solo si la publicación no clasificó el aviso (los de «precipitaciones para 24 horas» llegan así), salvo
 * para un tsunami, que la publicación clasifica como sismo y pide hacer otra cosa. */
const TSUNAMI = 'Tsunami';
const MOTIVOS = [
  [TSUNAMI, [], /tsunami/i], ['Sismo', ['sismo'], /sismo/i], ['Volcán', ['volcan'], /volc[aá]n/i], ['Huaicos', ['huaico'], /quebrada|hua[iy]co/i],
  ['Ríos e inundaciones', ['inundacion'], /\br[ií]o\b|caudal|desborde/i], ['Lluvias', ['lluvias'], /lluvia|precipitaci/i], ['Oleaje', ['oleaje'], /oleaje/i],
  ['Viento', ['viento'], /viento/i], ['Incendios forestales', ['incendio'], /incendio/i], ['Calor', ['calor'], /calor/i], ['Frío', ['frio'], /fr[ií]o|friaje|helada/i],
  ['Falta de agua', ['sequia'], /sequ[ií]a/i],
];
const OTROS = 'Otros avisos';
const ORDEN = [...MOTIVOS.map(([m]) => m), OTROS];

/** De qué avisa: el primero de sus peligros en ese orden o, si llegó sin clasificar, el que dice su título. */
export function motivoDe(a) {
  if (/tsunami/i.test(a.title)) return TSUNAMI;
  const hit = MOTIVOS.find(([, hz]) => a.hazards.some((h) => hz.includes(h))) || MOTIVOS.find(([, , re]) => re.test(a.title));
  return hit ? hit[0] : OTROS;
}

const nombres = (codes) => joinEs(codes.map((c) => DEP_NAMES[c]));
const cuantos = (n, uno, varios) => (n === 1 ? uno : `${n} ${varios}`);

/** Un aviso que puede estar en rojo sin que el sitio lo sepa: sin nivel ni zonas, de un tipo al que sí se le asigna. */
const porSaber = (a) => AHORA.has(a.phase) && !a.sev && !a.zones.size && !SIN_NIVEL.has(a.status?.code) && !evalua(a);
const evalua = (a) => a.status?.code === 'en-evaluacion';
/** La DHN evalúa: su boletín es un reporte de un sismo que ya pasó, no un aviso vigente, y puede acabar en alerta. */
const enEvaluacion = (a, now) => evalua(a) && now - Date.parse(a.date) <= HORAS_EVALUA * H;
/** Aquí sale con un nivel menor y otra fuente oficial le da rojo (``levelConflict``: el PDF y el mapa no coinciden). */
const discrepa = (a) => AHORA.has(a.phase) && /roj[oa]/i.test(a.conflict?.label || '') && Math.max(rankNow(a, ''), rankLater(a, '')) < ROJO;

/** Las zonas rojas del aviso en un departamento. */
const zonasRojas = (a, d) => a.detail.zones.filter((z) => (z.levels?.[ROJO] || []).some((c) => c.startsWith(d)));
/** Hasta cuándo está en rojo un departamento con este aviso: el fin de su última zona roja allí o, si el aviso no trae
 * zonas, el del aviso ('' si no lo dice). No es el fin del aviso: el N° 533 vence el sábado 26 y deja el rojo de
 * Cajamarca el jueves 24. */
const finDelRojo = (a, d) => (a.zones.size ? zonasRojas(a, d).map((z) => z.until || '').sort().at(-1) : a.valid?.until) || '';
/** Desde cuándo lo estará: el inicio de su primera zona roja que aún no empieza, o el del aviso. */
const inicioDelRojo = (a, d, now) => (a.zones.size ? zonasRojas(a, d).map((z) => z.from || '').filter((x) => Date.parse(x) > now).sort()[0] : a.valid?.from) || '';

/** Apunta los avisos rojos de un departamento (o de ninguno: ``d`` = '') en cada peligro: quién lo dio, cuándo, y desde
 * o hasta cuándo (``cuando``). Dos instituciones no se juntan: cada una dio su plazo. Si una dio dos del mismo peligro
 * para el mismo lugar, queda el que cubre más (``mejor``). */
function apunta(motivos, d, rojos, cuando, mejor) {
  for (const a of rojos) {
    const m = motivoDe(a);
    if (!motivos.has(m)) motivos.set(m, { deps: [], sinLugar: false, filas: [] });
    const x = motivos.get(m), f = { d, inst: a.inst, date: a.date, plazo: cuando(a) };
    if (!d) x.sinLugar = true;
    else if (!x.deps.includes(d)) x.deps.push(d);
    const i = x.filas.findIndex((y) => y.d === d && y.inst === a.inst);
    if (i < 0) x.filas.push(f);
    else if (mejor(f, x.filas[i])) x.filas[i] = f;
  }
}
const masTarde = (a, b) => b.plazo && (!a.plazo || a.plazo > b.plazo);
const masPronto = (a, b) => a.plazo && (!b.plazo || a.plazo < b.plazo);

/** Suma un lugar a la cuenta: su nivel de hoy, de qué es cada rojo de ahora y cada rojo que viene (si no está ya). */
function suma(out, d, list, now) {
  const st = depState(list, d);
  if (d && !st.soon && st.rank > 0) out[st.rank].push(d);
  apunta(out.motivos, d, list.filter((a) => AHORA.has(a.phase) && rankNow(a, d) === ROJO), (a) => finDelRojo(a, d), masTarde);
  const yaEsta = (a) => { const x = out.motivos.get(motivoDe(a)); return Boolean(x) && (d ? x.deps.includes(d) : x.sinLugar); };
  apunta(out.viene, d, list.filter((a) => rankLater(a, d) === ROJO && !yaEsta(a)), (a) => inicioDelRojo(a, d, now), masPronto);
}

/** Las fuentes de avisos: cuántas respondieron, cuáles no y las que llegaron en una copia de hace ``HORAS_COPIA``. */
function fuentesDe(feed, now) {
  const src = ((feed.groups || []).find((g) => g.id === 'alertas')?.sources || []).filter((s) => !SIN_AVISOS.has(s.id));
  const horas = (s) => (now - Date.parse(s.copyAt)) / H;
  return { total: src.length, ok: src.filter((s) => s.ok).length, faltan: src.filter((s) => !s.ok),
    viejas: src.filter((s) => s.ok && s.copyAt && !(horas(s) <= HORAS_COPIA)), copia: src.filter((s) => s.ok && s.copyAt).map((s) => s.copyAt).sort()[0] || '' };
}

/** Los departamentos con cada nivel ahora (``3`` rojo, ``2`` naranja, ``1`` amarillo), por código; de qué es cada rojo
 * de ahora (``motivos``) y cada uno que viene (``viene``), también los que la fuente publicó sin departamento, como una
 * amenaza de tsunami para todo el litoral; y lo que impide saber si hay otro. */
export function nivelesHoy(feed, now = Date.now()) {
  const { alerts, generatedAt } = prepare(feed, now);
  const out = { 3: [], 2: [], 1: [], motivos: new Map(), viene: new Map(), fuentes: fuentesDe(feed, now), generatedAt,
    vigentes: alerts.filter((a) => AHORA.has(a.phase)).length, porSaber: alerts.filter(porSaber).length,
    discrepan: alerts.filter(discrepa).length, evaluan: [...new Set(alerts.filter((a) => enEvaluacion(a, now)).map((a) => a.inst))] };
  for (const d of Object.keys(DEP_NAMES).sort()) suma(out, d, alerts.filter((a) => a.deps.includes(d)), now);
  suma(out, '', alerts.filter((a) => !a.deps.length), now);
  return out;
}

/** El nombre corto de una fuente: sin lo que va entre paréntesis (su servidor). */
const corto = (s) => String(s.name || s.id || '').replace(/\s*\(.*$/, '');
const cuales = (list) => (list.length <= 2 && list.every(corto) ? ` (${joinEs(list.map(corto))})` : '');

const hace = (iso, now) => ago(iso, now) || 'una hora que no se conoce';

/** Lo que falta por la lectura: es vieja, una fuente no respondió o lo suyo llegó en una copia vieja. */
function dudasDeLectura(n, now) {
  const { total, faltan, viejas, copia } = n.fuentes;
  return [
    (now - Date.parse(n.generatedAt)) / H <= HORAS_VIEJA ? '' : `la última lectura es de ${hace(n.generatedAt, now)}`,
    faltan.length ? `${faltan.length} de ${total} fuentes de avisos no ${faltan.length === 1 ? 'respondió' : 'respondieron'}${cuales(faltan)}` : '',
    viejas.length ? `lo último de ${cuantos(viejas.length, 'una fuente', 'fuentes')}${cuales(viejas)} es de ${hace(copia, now)}` : '',
  ];
}

/** Por qué el sitio no puede decir que no hay otro rojo: por la lectura, o por un aviso cuyo nivel no se conoce. */
export function dudas(n, now) {
  return [
    ...dudasDeLectura(n, now),
    n.porSaber ? `el nivel de ${cuantos(n.porSaber, 'un aviso vigente', 'avisos vigentes')} no se pudo leer` : '',
    n.discrepan ? `otra fuente oficial da rojo a ${cuantos(n.discrepan, 'un aviso que aquí sale', 'avisos que aquí salen')} con un nivel menor` : '',
    n.evaluan.length ? `${joinEs(n.evaluan.map((i) => `la ${i}`))} todavía ${n.evaluan.length === 1 ? 'evalúa' : 'evalúan'} si un sismo genera un tsunami` : '',
  ].filter(Boolean);
}

const mapa = html`<a href="#/noticias">Ver el mapa de alertas</a>`;
const fuentes = html`el <a href="https://www.senamhi.gob.pe/?p=aviso-meteorologico" rel="noopener" target="_blank">SENAMHI</a> y el <a href="https://www.gob.pe/indeci" rel="noopener" target="_blank">INDECI</a>`;
const telefonos = html`En una emergencia llame al ${PHONES.slice(0, 2).map(([n, quien], i) => html`${i ? ' o al ' : ''}<a href="tel:${n}">${n}</a> (${quien})`)}.`;
const DHN = html`<p>El nivel de un tsunami para el Perú lo da la <a href="https://www.dhn.mil.pe/portal/boletin-sismo-tsunami" rel="noopener" target="_blank">Dirección de Hidrografía y Navegación (DHN)</a>. Otros centros solo informan a los países.</p>`;
const DIA = new Intl.DateTimeFormat('es-PE', { timeZone: 'America/Lima', weekday: 'long', day: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false });
const dia = (iso) => DIA.format(new Date(iso));
const SIN_DEP = 'su fuente no indica el departamento';

/** ``corto`` se ve siempre; ``mas`` = [título, cuerpo] se abre al tocarlo. En un teléfono empieza cerrado: la franja no
 * debe sacar el estado del ENFEN de la primera pantalla. */
const caja = (cls, icon, corta, mas, abierta) => html`<div class="notice hoy ${cls}" role="status">${raw(icon)}<div><p>${corta}</p>${mas ? html`<details class="more"${raw(abierta ? ' open' : '')}><summary>${mas[0]}</summary>${mas[1]}</details>` : ''}</div></div>`;
/** Cuándo se leyó y, si algo llegó en una copia bastante más vieja, de cuándo es esa. */
const leido = (n, now) => html`<p>${mapa}. <span class="muted small">Leído ${ago(n.generatedAt, now)}${n.fuentes.copia && Date.parse(n.generatedAt) - Date.parse(n.fuentes.copia) > 6 * H ? `; una parte, en una copia de ${ago(n.fuentes.copia, now)}` : ''}.</span></p>`;

const grupos = (motivos) => ORDEN.filter((m) => motivos.has(m)).map((m) => [m, motivos.get(m)]);
const conDep = (x, deps) => [deps, x.sinLugar ? SIN_DEP : ''].filter(Boolean).join('; ');
/** «Lluvias: Piura y Tumbes.» Con muchos departamentos, cuántos: los nombres están en el detalle. */
const corta = (m, x, muchos) => html` <strong>${m}:</strong> ${conDep(x, muchos && x.deps.length > 3 ? `${x.deps.length} departamentos` : nombres(x.deps))}.`;
/** Un rojo sin clasificar se nombra arriba solo donde no hay otro: la copia del INDECI del aviso N° 533 llega sin decir
 * de qué es, y «Otros avisos» en los mismos cinco departamentos parecía otro peligro. En el detalle está siempre. */
function aLaVista(motivos) {
  const ya = new Set(grupos(motivos).filter(([m]) => m !== OTROS).flatMap(([, x]) => x.deps));
  return grupos(motivos).map(([m, x]) => (m === OTROS ? [m, { ...x, deps: x.deps.filter((d) => !ya.has(d)) }] : [m, x])).filter(([, x]) => x.deps.length || x.sinLugar);
}
const cortas = (motivos) => {
  const de = aLaVista(motivos), muchos = de.reduce((k, [, x]) => k + x.deps.length, 0) > 10;
  return de.map(([m, x]) => corta(m, x, muchos));
};
const hasta = (f) => (f.plazo ? `hasta el ${dia(f.plazo)}` : `emitido el ${dia(f.date)}, sin hora de término`);
const desde = (f) => (f.plazo ? `desde el ${dia(f.plazo)}` : 'sin hora de inicio');
/** Las filas de una institución, juntas las que tienen el mismo plazo: «Piura y Tumbes, hasta el sábado 26, 23:59; …». */
function porPlazo(filas, frase) {
  const por = new Map();
  for (const f of [...filas].sort((a, b) => (a.plazo < b.plazo ? -1 : a.plazo > b.plazo ? 1 : 0))) por.set(frase(f), [...(por.get(frase(f)) || []), f.d]);
  return [...por].map(([t, deps]) => `${conDep({ sinLugar: deps.includes('') }, nombres(deps.filter(Boolean)))}, ${t}`).join('; ');
}
/** «Lluvias, SENAMHI: …», una línea por institución. */
const largas = (motivos, frase) => grupos(motivos).flatMap(([m, x]) => [...new Set(x.filas.map((f) => f.inst))]
  .map((inst) => html`<li><strong>${m}</strong>, ${inst}: ${porPlazo(x.filas.filter((f) => f.inst === inst), frase)}.</li>`));
/** Los rojos que vienen, con quién los dio y desde cuándo. */
const loQueViene = (n) => (n.viene.size ? html`<p>Llegan a rojo en los próximos días:</p><ul>${largas(n.viene, desde)}</ul>` : '');
const viene = (n) => (n.viene.size ? html` <strong>Llega a rojo en los próximos días:</strong>${cortas(n.viene)}` : '');
const deTsunami = (n) => (n.motivos.has(TSUNAMI) || n.evaluan.length ? DHN : '');

function sinRojo(n, now, abierta) {
  const otros = [[2, 'naranja'], [1, 'amarillo']].filter(([k]) => n[k].length).map(([k, t]) => html`<li>En ${t}: ${nombres(n[k])}.</li>`);
  const mas = [n.viene.size ? 'Quién lo dio y desde cuándo' : otros.length ? 'Qué otros niveles hay' : 'De cuándo es esta lectura',
    html`${loQueViene(n)}${otros.length ? html`<p>Hoy:</p><ul>${otros}</ul>` : ''}${deTsunami(n)}${leido(n, now)}`];
  const no = dudas(n, now);
  if (no.length) return caja('notice-warn', ICON.triangle, html`<strong>No sabemos si hay avisos oficiales en rojo ahora:</strong> ${joinEs(no)}. Véalos en ${fuentes}.${viene(n)}`, mas, abierta);
  const leidos = n.vigentes ? `Ninguno de los avisos oficiales vigentes que leyó este sitio (${n.vigentes}) está en rojo.` : 'Este sitio no leyó ningún aviso oficial vigente.';
  if (n.viene.size) return caja('notice-warn', ICON.triangle, html`${leidos}${viene(n)}`, mas, abierta);
  return caja('notice-info', ICON.info, html`${leidos} Eso no quiere decir que no haya peligro.`, mas, abierta);
}

function conRojo(n, now, abierta) {
  const no = dudas(n, now);
  return caja('notice-alert', ICON.octagon,
    html`<strong>Avisos oficiales en rojo ahora${n[3].length ? ', en zonas de' : ''}:</strong>${cortas(n.motivos)}${no.length ? html` <strong>Puede haber más:</strong> ${joinEs(no)}.` : ''}`,
    ['Quién los dio y hasta cuándo', html`<ul>${largas(n.motivos, hasta)}</ul>${loQueViene(n)}${deTsunami(n)}<p>${telefonos}</p>${leido(n, now)}`], abierta);
}

/** La franja. ``feed``: undefined mientras se lee, null si no se pudo leer. ``abierta``: con el detalle a la vista. */
export function franjaHoy(feed, now = Date.now(), abierta = false) {
  if (feed === undefined) return caja('notice-info hoy-lee', ICON.info, html`<span class="muted">Leyendo los avisos oficiales de hoy…</span>`);
  const n = feed ? nivelesHoy(feed, now) : null;
  if (!n || !n.fuentes.ok) return caja('notice-warn', ICON.triangle, html`No se pudieron leer los avisos oficiales: esta página no sabe si su zona tiene uno. Véalos en ${fuentes}. ${telefonos}`);
  return (n.motivos.size ? conRojo : sinRojo)(n, now, abierta);
}
