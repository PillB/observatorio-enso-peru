// Mi zona: para un lugar elegido (departamento, provincia o distrito), lo que pasó antes, lo que hay hoy y qué
// meses suelen ser los peores, en una sola página, y lo que se espera: el escenario de riesgo por lluvias del CENEPRED
// para cada distrito y, donde evaluó manzanas ante El Niño 2026-2027, ese detalle.
//
// No calcula nada propio: la historia es la de Memoria de desastres (historico-model.js, el mismo cálculo que los
// CSV del equipo), los avisos son los de feed.json con el nivel que dio cada institución, y la fase del ENSO la
// de resumen.json. Lo pasado no es un pronóstico, y la página lo dice. El riesgo esperado es el nivel que el CENEPRED
// dio a cada distrito por movimientos en masa y por inundaciones (assets/capas/escenario-distritos.json, de
// tools.build_escenario_distritos) y a cada manzana (assets/capas/manzanas-riesgo.json, la misma capa que la vista
// «Daños y pobreza» de la Memoria): aquí solo se muestran y se cuentan, con los dos peligros siempre a la vista y el
// más alto primero. La página no da recomendaciones propias: enlaza a las oficiales.
//
// «Usar mi ubicación» pide la posición al navegador y busca los distritos más cercanos aquí mismo: la posición no se
// envía a ningún servidor ni se guarda.

import { html, raw, esc, safeUrl, $, storage, pushRoute } from './lib/dom.js';
import * as F from './lib/format.js';
import { joinEs } from './lib/lista.js';
import { ICON } from './icons.js';
import { PHONES } from './content.js';
import * as M from './historico-model.js';
import * as LEC from './historico-lectura.js';
import { loadAll, downloadTeamCsv, dl } from './historico.js';
import { blocksOrFail } from './historico-detalle.js';
import { phaseOf } from './alertmap.js';
import { faltaPorLectura, motivoDe } from './avisos-hoy.js';
import { avisoKey, mergeCopies } from './lib/avisos.js';
import { opcional, pedido, espera } from './lib/archivo.js';
import { sinMapaHoy } from './lib/zones.js';
import { DEP_NAMES } from './lib/departamentos.js';
import { distritosEn } from './lib/limites.js';
import { placeLabels, matchPlace, frase, listaOpciones, alSalir } from './lib/lugares.js';
import { aLaVista, sube } from './lib/a-la-vista.js';
import { SIN_NIVEL, POR_SABER, donde, nombraA, touches, levelHere, reach, etiqueta, vigencia, finDeHoy, desdeCuando, quePide } from './lib/aviso-lugar.js';
import { tituloYDatos } from './lib/enlaces.js';
import { remembers } from './ab.js';

export { avisoKey, mergeCopies, placeLabels, matchPlace, joinEs, SIN_NIVEL, touches, levelHere };

const CODE_RE = /^\d{2}(\d{2}){0,2}$/;
const LEVEL = { 2: 'departamento', 4: 'provincia', 6: 'distrito' };
/** Clase de la etiqueta de cada nivel del CENEPRED, de «Muy Alto» a «Bajo» (las mismas etiquetas que los avisos). */
const RISK_CLS = ['lvl-r3', 'lvl-r2', 'lvl-r1', 'lvl-r0'];
/** Más lejos que esto del centro del distrito más cercano, la posición no está en el Perú (o es un error). */
export const NEAR_MAX_KM = 150;
const KM_PER_DEG = 111.32;
const collator = new Intl.Collator('es');
/** El escenario por distrito: primero el que publica la actualización diaria (data/escenario-distritos.json, leído
 * cada día del SIGRID por ``enso.cenepred_escenario``) y, si falta o no se puede leer, la copia incluida en el sitio. */
const usable = (S) => (S && S.districts && Object.keys(S.districts).length && S.scenario ? S : null);
async function scenario(load) {
  const S = usable(await load('escenario-distritos.json').catch(() => null));
  if (S) return S;
  const B = usable(await opcional('assets/capas/escenario-distritos.json'));
  return B && { ...B, bundled: true };
}
/** Nombre completo de un código: «Lurigancho, Lima, Lima». */
export function placeName(names, code) {
  const parts = [names.distrito[code], names.provincia[code.slice(0, 4)], names.departamento[code.slice(0, 2)]];
  return (code.length === 6 ? parts : code.length === 4 ? parts.slice(1) : parts.slice(2)).filter(Boolean).join(', ');
}

/** Los lugares un nivel por debajo de ``code`` («» = los departamentos), ordenados por nombre: [[código, nombre], …]. */
export function childrenOf(names, code = '') {
  const src = code.length === 0 ? names.departamento : code.length === 2 ? names.provincia : code.length === 4 ? names.distrito : {};
  return Object.entries(src).filter(([c]) => c.startsWith(code)).sort((a, b) => collator.compare(a[1], b[1]) || (a[0] < b[0] ? -1 : 1));
}

/** Los ``n`` distritos cuyo punto central queda más cerca de una posición, del más cercano al más lejano:
 * [{code, km}, …]. Vacío si la posición no es válida o el más cercano queda a más de ``NEAR_MAX_KM`` (fuera del Perú).
 * Es el punto central, no el límite: por eso la página ofrece varios y la persona elige el suyo. */
export function nearestDistricts(peru, names, lat, lon, n = 3) {
  const p = peru?.lonLat;
  if (!p || !Number.isFinite(lat) || !Number.isFinite(lon) || Math.abs(lat) > 90 || Math.abs(lon) > 180) return [];
  const x = (lon - p.lon0) * p.cos * p.k, y = (p.lat1 - lat) * p.k;
  const out = [];
  for (const [code, pt] of Object.entries(peru.points || {})) {
    if (code.length !== 6 || !names.distrito[code] || !Array.isArray(pt)) continue;
    out.push({ code, km: (Math.hypot(pt[0] - x, pt[1] - y) / p.k) * KM_PER_DEG });
  }
  out.sort((a, b) => a.km - b.km || (a.code < b.code ? -1 : 1));
  return out.length && out[0].km <= NEAR_MAX_KM ? out.slice(0, n) : [];
}

/** Lo que el CENEPRED evaluó dentro del lugar (manzanas-riesgo.json): manzanas, personas y viviendas por nivel, el
 * nivel más alto que aparece, el total en riesgo alto o muy alto y los centros poblados con más personas en ese
 * riesgo. ``null`` si no hay ninguna manzana evaluada en el lugar. No calcula un nivel propio para el distrito. */
export function expectedRisk(K, area) {
  const levels = K?.levels || [];
  const rows = (K?.blocks || []).filter((b) => String(b[2]).startsWith(area) && levels[b[4]]);
  if (!area || !rows.length) return null;
  const by = levels.map((name) => ({ name, n: 0, pob: 0, viv: 0 }));
  const cp = new Map();
  for (const [, , , place, l, pob, viv] of rows) {
    by[l].n++; by[l].pob += pob || 0; by[l].viv += viv || 0;
    if (l <= 1 && place) cp.set(place, (cp.get(place) || 0) + (pob || 0));
  }
  const high = by.slice(0, 2).reduce((a, x) => ({ n: a.n + x.n, pob: a.pob + x.pob, viv: a.viv + x.viv }), { n: 0, pob: 0, viv: 0 });
  return {
    n: rows.length, by, worst: by.findIndex((x) => x.n), high,
    distritos: new Set(rows.map((b) => String(b[2]))).size,
    places: [...cp.entries()].filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1] || collator.compare(a[0], b[0])).slice(0, 5),
  };
}

/** El escenario por distrito del CENEPRED (escenario-distritos.json) para un distrito: por peligro, el nivel
 * (índice en ``levels``) y lo que hay en las áreas de mayor susceptibilidad; ``worst``, el nivel más alto de los dos
 * y qué peligros lo tienen. ``null`` si el distrito no está en la tabla. No combina ni corrige nada. */
export function districtScenario(S, code) {
  const row = S?.districts?.[code];
  if (!row) return null;
  const hazards = Object.keys(S.hazards || {}).map((key, i) => {
    const r = row[i];
    return r && S.levels[r[0]] ? { key, name: S.hazards[key], level: r[0], personas: r[1] || 0, viviendas: r[2] || 0, salud: r[3] || 0, educativas: r[4] || 0, viasKm: r[5] || 0 } : null;
  }).filter(Boolean);
  if (!hazards.length) return null;
  const worst = Math.min(...hazards.map((h) => h.level));
  return { hazards, worst, worstHazards: hazards.filter((h) => h.level === worst).map((h) => h.key) };
}

/** El escenario para un departamento o una provincia: cuántos distritos hay en cada nivel por cada peligro, cuántos
 * están en riesgo alto o muy alto por al menos uno, y cuántos tiene la tabla. ``null`` si no hay ninguno. */
export function scenarioSummary(S, area) {
  const keys = Object.keys(S?.hazards || {});
  const rows = Object.entries(S?.districts || {}).filter(([c]) => c.startsWith(area));
  if (!area || !rows.length || !keys.length) return null;
  const by = S.levels.map((name) => ({ name, n: keys.map(() => 0) }));
  let highAny = 0;
  const high = keys.map(() => 0);
  for (const [, row] of rows) {
    let any = false;
    keys.forEach((_, i) => {
      const l = row[i]?.[0];
      if (!by[l]) return;
      by[l].n[i]++;
      if (l <= 1) { high[i]++; any = true; }
    });
    if (any) highAny++;
  }
  return { n: rows.length, hazards: keys.map((k) => S.hazards[k]), by, high, highAny };
}

/** «enero a marzo de 2027» de un escenario ({from: '2027-01', until: '2027-03'}); «octubre de 2026» de un mes. */
export function monthEs(ym) {
  const [y, m] = String(ym || '').split('-').map(Number);
  return F.MESES[m - 1] && y ? `${F.MESES[m - 1]} de ${y}` : '';
}
export function scenarioPeriod(sc) {
  const a = monthEs(sc?.from), b = monthEs(sc?.until);
  if (!a || !b) return '';
  return sc.from.slice(0, 4) === sc.until.slice(0, 4) ? `${a.split(' de ')[0]} a ${b}` : `${a} a ${b}`;
}

/** De cuándo es la copia del escenario que se muestra y qué pasa si no se pudo renovar (texto llano). ``today``:
 * «AAAA-MM» (por omisión, el mes de hoy). */
export function scenarioFreshness(S, today = new Date().toISOString().slice(0, 7)) {
  const parts = [];
  const sc = S?.scenario || {};
  const day = (iso) => (iso ? F.fmtDate(String(iso).slice(0, 10)) : '');
  if (S?.bundled || S?.seed || !S?.retrievedAt) {
    parts.push('Es la copia incluida en el sitio: la actualización diaria no pudo leer el SIGRID.');
  } else if (S.carried) {
    parts.push(`No se pudo consultar el SIGRID en la última actualización${S.problem ? ` (${S.problem})` : ''}: es el último leído, del ${day(S.retrievedAt)}.`);
  } else {
    parts.push(`El observatorio consulta el SIGRID cada día; esta tabla se bajó el ${day(S.retrievedAt)}.`);
  }
  if (sc.until && sc.until < today) parts.push(`Su vigencia terminó en ${monthEs(sc.until)}.`);
  const nxt = S?.listed?.next;
  if (nxt && nxt.from) parts.push(`El CENEPRED ya publicó el siguiente, para ${scenarioPeriod(nxt)}: se mostrará cuando empiece.`);
  return parts.join(' ');
}

/** Registros por peligro y mes: {peligro: [12 cuentas]} de los registros con mes conocido, y el total por peligro. */
export function seasonality(recs) {
  const by = new Map();
  for (const r of recs) {
    if (!r.m) continue;
    if (!by.has(r.t)) by.set(r.t, new Array(12).fill(0));
    by.get(r.t)[r.m - 1]++;
  }
  return [...by.entries()].map(([t, m]) => ({ t, m, n: m.reduce((a, b) => a + b, 0) })).sort((a, b) => b.n - a.n);
}

/** Clase de color 0 a 4 de una cuenta respecto del máximo de su fila (0 = ninguno). */
export const heat = (v, max) => (v > 0 && max > 0 ? Math.min(4, 1 + Math.floor((3.999 * v) / max)) : 0);

/** El último lugar que la persona abrió, solo en este navegador (no se manda a ningún servidor). */
export const PLACE_KEY = 'enso-mi-zona';
/** Su nombre, para la tarjeta del Resumen (que no carga el catálogo de lugares). */
export const PLACE_NAME_KEY = 'enso-mi-zona-nombre';

/** El último lugar abierto, {code, name}, o null. ``name`` es '' si se guardó antes de que se guardara el nombre. */
export function savedPlace() {
  const code = storage(PLACE_KEY) || '';
  return CODE_RE.test(code) ? { code, name: storage(PLACE_NAME_KEY) || '' } : null;
}
/** Primero olvida el anterior: si no hay espacio para los dos datos, el código nuevo no queda con el nombre del otro lugar.
 * El que ya está guardado no se toca: un navegador que dejó de guardar lo perdería al volver a abrirlo. */
export function rememberPlace(code, name) {
  const p = savedPlace();
  if (p?.code === code && p.name === name) return;
  forgetPlace(); storage(PLACE_KEY, code); storage(PLACE_NAME_KEY, name);
}
export function forgetPlace() { storage(PLACE_KEY, null); storage(PLACE_NAME_KEY, null); }

// --- Los avisos de hoy en el lugar ---------------------------------------------------------------------------------
// Qué dice cada aviso de un lugar (si llega, con qué nivel, hasta cuándo, qué pide) está en lib/aviso-lugar.js.

/** El primero de la lista con el valor más alto de ``rank`` (sin contar los que no tienen), o null. */
const mayor = (list, rank) => list.map((a) => [a, rank(a)]).filter(([, r]) => r !== null)
  .reduce((m, x) => (!m || x[1] > m[1] ? x : m), null)?.[0] || null;

/** El aviso con el nivel más alto de hoy en el lugar ``code``, y el que lo supera en los próximos días (null si ninguno).
 * Van aparte: con uno naranja hoy y otro «Amarillo aquí, luego Rojo», nombrar solo uno esconde o el nivel de hoy o el
 * rojo que viene. */
export function worstAlerts({ now: live, soon }, code = '', now = Date.now()) {
  const de = (a) => levelHere(a, code, now);
  const deHoy = (a) => { const l = de(a); return l && l.today !== 0 ? l.rank : null; };
  const hoy = mayor(live, deHoy);
  const luego = mayor([...live, ...soon], (a) => { const l = de(a); return l && Math.max(l.rank, l.later || 0); });
  const alcanza = (a) => reach(a, code, now);
  return { hoy, luego: luego && (!hoy || alcanza(luego) > deHoy(hoy)) ? luego : null };
}

/** Los avisos, cada uno una vez y separados con las mismas reglas de vigencia que el mapa de alertas (``phaseOf``):
 * vigentes o en curso, y próximos. Los vencidos y los reportes pasados no se muestran aquí. */
export function currentAlerts(items, now) {
  const withPhase = mergeCopies(items).map((x) => sinMapaHoy(x, now)).map((a) => ({ a, phase: phaseOf(a, now) }));
  return {
    now: withPhase.filter((x) => x.phase === 'vigente' || x.phase === 'en-curso').map((x) => x.a),
    soon: withPhase.filter((x) => x.phase === 'proxima').map((x) => x.a),
  };
}

const TOCA = ['aqui', 'parte'];
/** Los avisos del momento según qué dicen del lugar (``donde``). Los focos de calor de satélite van aparte: son una
 * medida, no un aviso, y la portada los contaba como «avisos oficiales». */
function delLugar(items, code, now) {
  const { now: live, soon } = currentAlerts(items, now);
  const casos = new Map([...live, ...soon].map((a) => [a, donde(a, code, now)]));
  const son = (list, ...cuales) => list.filter((a) => a.kind !== 'deteccion' && cuales.includes(casos.get(a)));
  const de = (...cuales) => ({ now: son(live, ...cuales), soon: son(soon, ...cuales) });
  return {
    aqui: de('aqui'), parte: de('parte'), lista: de(...TOCA), otra: son([...live, ...soon], 'otra'),
    sinLugar: son([...live, ...soon], 'sin-lugar').filter((a) => reach(a, code, now)), // un verde («no genera tsunami») no avisa de nada
    detecciones: live.filter((a) => a.kind === 'deteccion' && TOCA.includes(casos.get(a))),
  };
}

const plural = (n, one, many) => `${F.fmtNumber(n)} ${n === 1 ? one : many}`;
/** «toca», «tocan», «puede tocar», «tocan o pueden tocar»: según si el aviso dice que llega o solo nombra el departamento. */
function verbo(n, parte) {
  const toca = n === 1 ? 'toca' : 'tocan', puede = n === 1 ? 'puede tocar' : 'pueden tocar';
  if (!parte) return toca;
  return parte === n ? puede : `${toca} o ${puede}`;
}

const NINGUNA = 'Ninguna fuente oficial tiene un aviso vigente ni próximo que toque este lugar. Eso no quiere decir que no haya peligro.';
/** Lo que hay hoy para un lugar: cuántos avisos oficiales vigentes y próximos (``n``, ``text``), el nivel más alto de hoy
 * y el que viene, y el de un aviso que nombra todo el departamento si es más alto (``quiza``). Es la única cuenta: la
 * usan la tarjeta de la portada y el bloque «Hoy» de Mi zona, que así no pueden diferir. */
export function placeSummary(items, code, now) {
  const L = delLugar(items, code, now), todos = [...L.lista.now, ...L.lista.soon], n = todos.length;
  const alcanza = (a) => (a ? reach(a, code, now) : -1);
  const peor = worstAlerts(L.aqui, code, now), otro = worstAlerts(L.parte, code, now), q = otro.luego || otro.hoy;
  const parts = [L.lista.now.length ? plural(L.lista.now.length, 'aviso oficial vigente', 'avisos oficiales vigentes') : '',
    L.lista.soon.length ? plural(L.lista.soon.length, 'próximo', 'próximos') : ''].filter(Boolean);
  return {
    ...L, n, todos, ...peor, text: n ? `${parts.join(' y ')} ${verbo(n, L.parte.now.length + L.parte.soon.length)} este lugar.` : NINGUNA,
    quiza: alcanza(q) > Math.max(alcanza(peor.hoy), alcanza(peor.luego)) ? q : null, unread: todos.filter((a) => alcanza(a) === POR_SABER).length,
  };
}

/** El nivel de un aviso, el de hoy o el que alcanza después, con quién lo dio y hasta cuándo o desde cuándo. */
function nivelDe(a, code, now, despues = false) {
  const l = etiqueta(a, code, now, despues), cuando = despues ? desdeCuando(a, code, now) : finDeHoy(a, code, now);
  return html`<span class="lvl lvl-r${l.rank}" title="${l.title}">${l.label}</span> (${a.institution})${cuando ? `, ${despues ? 'desde' : 'hasta'} ${cuando}` : ''}`;
}

/** Lo mismo para otro lugar que el de la página: sin «aquí». */
const nivelAlla = (a, code, now) => { const l = levelHere(a, code, now); return html`<span class="lvl lvl-r${Math.max(l.rank, l.later || 0)}">${nombreDe(a, code, now)}</span> (${a.institution})`; };

/** Por qué no se sabe si un aviso ``parte`` llega al lugar. */
function noDiceSiLlega(a, code) {
  const n = nombraA(a, code);
  return n ? `nombra ${n} sin decir qué partes` : 'no se pudo leer toda su lista de lugares';
}

/** Si el nivel de hoy ya es rojo, lo que no se pudo leer no puede ser más alto: el rojo es el máximo. */
const masAlto = (yaRojo) => (yaRojo ? '' : ': puede ser más alto');
const sinLeer = (n, yaRojo) => (n ? ` ${n === 1 ? 'Uno tiene' : `${n} tienen`} un nivel que no se pudo leer${masAlto(yaRojo)}.` : '');
/** Lo que no entra en la cuenta y puede importar: un aviso que no dice en qué lugares y lo que ven los satélites. */
function ademas({ sinLugar, detecciones }) {
  const d = detecciones.length, s = sinLugar.length;
  return `${s ? ` Además, ${s === 1 ? 'un aviso no dice' : `${s} avisos no dicen`} en qué lugares.` : ''}${d ? ` Hay también ${d === 1 ? 'una detección de satélite, que no es un aviso' : `${d} detecciones de satélite, que no son avisos`}.` : ''}`;
}

/** La cuenta del lugar en una línea, con el nivel más alto de hoy y el que viene. Si no hay ninguno y la lectura tiene
 * dudas (es vieja, faltó una fuente), no se sabe: hasta el 28-12-2026 la portada decía «Ninguna fuente oficial tiene hoy
 * un aviso» con una lectura de tres días antes. */
export function lineaHoy(s, falta, code, now) {
  if (!s.n) return html`${falta.length ? 'No sabemos si alguna fuente oficial tiene un aviso para este lugar.' : NINGUNA}${ademas(s)}`;
  const hoy = s.hoy ? html` Nivel más alto hoy: ${nivelDe(s.hoy, code, now)}.` : '';
  const luego = s.luego ? html` ${s.hoy ? 'En' : 'Nivel más alto en'} los próximos días: ${nivelDe(s.luego, code, now, true)}.` : '';
  const quiza = s.quiza ? html` ${s.hoy || s.luego ? 'Otro' : 'El más alto'} ${noDiceSiLlega(s.quiza, code)}: ${nivelDe(s.quiza, code, now)}.` : '';
  return html`${s.text}${hoy}${luego}${quiza}${sinLeer(s.unread, nivelEn(s.hoy, code, now)?.rank === ROJO)}${ademas(s)}`;
}

const itemsDe = (feed) => feed?.groups?.find((g) => g.id === 'alertas')?.items;
const DONDE_MIRAR = html`<a href="https://www.senamhi.gob.pe/?p=aviso-meteorologico" rel="noopener" target="_blank">SENAMHI</a> y el <a href="https://www.gob.pe/indeci" rel="noopener" target="_blank">INDECI</a>`;
const puedeFaltar = (falta) => (falta.length ? html` <strong>Puede faltar alguno:</strong> ${joinEs(falta)}. Mire también el ${DONDE_MIRAR}.` : '');

/** La tarjeta del Resumen: su último lugar y sus avisos de hoy, o una línea que lleva a Mi zona. ``feed``: undefined
 * mientras se lee, null si no se pudo leer. */
export function placeCard(feed, now = Date.now(), porLectura = faltaPorLectura) {
  const p = savedPlace();
  if (!p) {
    return html`<p class="mine-cta">${raw(ICON.pin)}<span><strong>¿Y en su lugar?</strong> <a href="#/zona">Mi zona</a> reúne los avisos oficiales de hoy, el riesgo esperado por lluvias y la historia de su departamento, provincia o distrito. ${remembers() ? 'El último lugar que abra allí aparecerá aquí.' : 'Este navegador no deja guardarlo: tendrá que elegirlo en cada visita.'}</span></p>`;
  }
  return html`<section class="card mine-card" aria-labelledby="mine-h" data-place="${p.code}">
    <div class="section-head"><h2 id="mine-h">Su lugar${p.name ? `: ${p.name}` : ''}</h2><a href="#/zona?area=${p.code}">Ver Mi zona</a></div>
    <p>${placeLine(feed, p.code, now, porLectura)}</p>
    <p class="muted small">Incluye los avisos que nombran toda su provincia o su departamento. Es el último lugar que abrió en Mi zona, guardado solo en este navegador. El observatorio no emite alertas: siga al INDECI y a su municipalidad.</p>
  </section>`;
}

/** La línea de avisos de la tarjeta: leyendo, no se pudo leer, o la cuenta con el nivel más alto y lo que puede faltar. */
function placeLine(feed, code, now, porLectura) {
  if (feed === undefined) return html`<span class="muted">Leyendo los avisos oficiales de hoy…</span>`;
  const items = itemsDe(feed);
  if (!items) return html`No se pudieron leer los avisos oficiales en esta actualización: no sabemos si hay uno para este lugar. Mire el ${DONDE_MIRAR}.`;
  const falta = porLectura(feed, now);
  return html`${lineaHoy(placeSummary(items, code, now), falta, code, now)}${puedeFaltar(falta)}`;
}

/** Cuántos avisos se listan por lugar. Solo se cortan los de naranja para abajo y las detecciones (``seCorta``); los de
 * un tipo sin niveles se suman a los ocho, para no sacar a uno naranja. */
const MAX_ALERTS = 8;
const NARANJA = 2;
const ROJO = 3;
/** Sin nivel no es menos que verde: un oleaje especial de la DHN o un «SENAMHI, en este momento» va al final, porque
 * ponerlo entre los niveles sería asignarle uno, pero siempre se ve. */
const SIEMPRE = 'sin-escala';

const seCorta = (a, code, now) => reach(a, code, now) <= NARANJA && a.levelStatus?.code !== SIEMPRE;

/** Primero el que alcanza el nivel más alto en el lugar; entre iguales, el que ya lo tiene hoy, y después el orden
 * de la fuente. Hasta el 25-12-2026 salían en el orden del archivo y se cortaba en ocho: en el
 * departamento de Piura se veía un amarillo y un rojo quedaba en «Y 1 más». */
export function byLevelHere(list, code, now) {
  const today = (a) => { const l = levelHere(a, code, now); return l ? l.today ?? l.rank : -1; };
  return [...list].sort((x, y) => reach(y, code, now) - reach(x, code, now) || today(y) - today(x));
}

const chip = (a, l) => (l ? html`<span class="lvl lvl-r${l.rank}" title="${l.title}">${l.label}</span>`
  : html`<span class="muted" title="${a.levelStatus?.why || 'La fuente no asigna nivel a este aviso'}">${(a.levelStatus?.label || 'sin nivel').toLowerCase()}</span>`);
/** Lo que falta saber de un aviso en este lugar: por qué sigue en curso un aviso de río, si llega, y si otra fuente oficial
 * le da otro nivel. */
function notas(a, code, now) {
  const parte = donde(a, code, now) === 'parte' ? `Este aviso ${noDiceSiLlega(a, code)}: no sabemos si llega aquí.` : '';
  const otro = a.levelConflict?.label ? `Otra fuente oficial le da «${a.levelConflict.label}».` : '';
  return [a.note, parte, otro].filter(Boolean).map((t) => html`<span class="zn-nota">${t}</span>`);
}

/** Un aviso: quién, qué nivel tiene aquí, hasta cuándo, y su título. El título de la lista del SENAMHI no trae los días, y
 * la única fecha era la de emisión: un aviso en rojo hasta el 26 se leía como cosa del 22. */
function fila(a, code, now) {
  const fin = vigencia(a, code, now);
  const tambien = a.alsoBy?.length ? html` <span class="muted small">(también lo difundió ${joinEs(a.alsoBy)})</span>` : '';
  return html`<li><strong>${a.institution}</strong>${tambien} · ${chip(a, levelHere(a, code, now))} · <span class="zn-fin">${fin}</span>
    <span class="zn-tit">${tituloYDatos(a, a.title)}</span>${fin.startsWith('publicado') ? '' : html` <span class="muted small">Emitido el ${F.fmtDate(a.date)}.</span>`}${notas(a, code, now)}</li>`;
}

export function alertList(all, code, now) {
  const list = byLevelHere(all, code, now);
  let caben = MAX_ALERTS - list.filter((a) => reach(a, code, now) > NARANJA).length;
  const shown = list.filter((a) => !seCorta(a, code, now) || caben-- > 0);
  return html`<ul class="link-list">${shown.map((a) => fila(a, code, now))}</ul>
    ${list.length > shown.length ? html`<p class="muted small">Y ${list.length - shown.length} más en <a href="#/noticias">Noticias</a>.</p>` : ''}`;
}

const COLOR = { 3: 'rojo', 2: 'naranja', 1: 'amarillo' };
const nombreDe = (a, code, now) => etiqueta(a, code, now, true)?.label.replace(/ aquí$/, '');
/** Lo que pide cada nivel que hay en el lugar, del más alto al más bajo, y con qué otras palabras lo dice su fuente:
 * «Nivel 4» y «Umbral rojo» no le decían a nadie qué hacer. La pauta de lluvias dice lo mismo que la de otros peligros y
 * algo más: si en un nivel hay de los dos, va esa. */
/** Desde cuándo rige aquí el nivel ``rank``, o '' si alguno de los avisos ya lo tiene hoy. ``hoy``: el nivel más alto de hoy. */
const desdeCuandoRige = (list, rank, hoy, code, now) => (rank === POR_SABER || rank <= hoy ? ''
  : unica(list.filter((a) => reach(a, code, now) === rank).map((a) => desdeCuando(a, code, now))));
/** La fecha si es una sola; con varias, o con alguno que ya rige, ninguna: «desde el lunes» decía que hoy no había rojo. */
const unica = (fechas) => (new Set(fechas).size === 1 ? fechas[0] : '');
function pautas(list, code, now, hoy) {
  const by = new Map();
  for (const a of list) {
    const rank = reach(a, code, now), texto = quePide(rank, motivoDe({ ...a, title: a.title || '', hazards: a.hazards || [] }));
    if (!texto) continue;
    const x = by.get(rank) || { rank, nombres: new Set(), texto: '' };
    if (rank !== POR_SABER) x.nombres.add(nombreDe(a, code, now));
    by.set(rank, { ...x, texto: texto.length > x.texto.length ? texto : x.texto });
  }
  return [...by.values()].sort((x, y) => y.rank - x.rank).map((x) => ({ ...x, desde: desdeCuandoRige(list, x.rank, hoy, code, now) }));
}
function pauta({ rank, nombres, texto, desde }) {
  if (rank === POR_SABER) return html`<strong>Un aviso con el nivel sin leer:</strong> ${texto}`;
  const otros = [...nombres].filter((n) => n && n.toLowerCase() !== COLOR[rank]);
  return html`<strong>Qué pide el nivel ${COLOR[rank]}${desde ? `, desde ${desde}` : ''}</strong>${otros.length ? ` (aquí también dice ${joinEs(otros.map((n) => `«${n}»`))})` : ''}<strong>:</strong> ${texto}`;
}
const LLAME = html`Si hay peligro ahora, llame al ${PHONES.slice(0, 2).map(([n, quien], i) => html`${i ? ' o al ' : ''}<a href="tel:${n}">${n}</a> (${quien})`)}.`;
/** Lo que pide el nivel más alto va antes de la lista; lo de los demás niveles, después. */
const pideArriba = ([top]) => (top ? html`<p class="zn-pide" id="zn-pide">${pauta(top)}${top.rank === ROJO ? html` ${LLAME}` : ''}</p>` : '');
const pideAbajo = ([top, ...mas]) => (top ? html`${mas.length ? html`<h3 class="zn-sub">Qué piden los demás niveles</h3><ul id="zn-pide-mas">${mas.map((x) => html`<li>${pauta(x)}</li>`)}</ul>` : ''}
    <p class="muted small">Son pautas generales basadas en las recomendaciones del INDECI. Manda siempre lo que diga su autoridad local.</p>` : '');

const lista = (titulo, list, code, now) => (list.length ? html`<h3 class="zn-sub">${titulo}</h3>${alertList(list, code, now)}` : '');
/** Los avisos del mismo departamento que no son para este lugar: dicen por qué el mapa está en rojo y aquí no. */
function otrasPartes(otra, code, now) {
  if (!otra.length || code.length === 2) return '';
  const dep = code.slice(0, 2), alto = mayor(otra, (a) => (levelHere(a, dep, now) ? reach(a, dep, now) : null));
  return html`<p id="zn-otras">En otras partes del departamento de ${DEP_NAMES[dep]} hay ${otra.length === 1 ? 'un aviso más' : `${otra.length} avisos más`}${alto ? html`; el nivel más alto allí es ${nivelAlla(alto, dep, now)}` : ''}. <a href="#/zona?area=${dep}">Ver todo el departamento</a></p>`;
}

/** Los avisos que tocan el lugar. ``feed``: undefined mientras se lee, null si no llegó. Sin él no se sabe si hay avisos:
 * hasta el 25-12-2026 la página decía que ninguna fuente tenía uno, también cuando no los había podido leer. */
export function alertsCard(feed, now, code, porLectura = faltaPorLectura) {
  if (feed === undefined) return html`<p class="muted" id="zn-avisos-leyendo">Leyendo los avisos oficiales de hoy…</p>`;
  const items = itemsDe(feed);
  if (!items) return html`<div class="notice notice-alert" id="zn-avisos-no">${raw(ICON.octagon)}<p><strong>No se pudieron leer los avisos oficiales.</strong> Puede haber avisos para este lugar que aquí no se ven: mírelos en el ${DONDE_MIRAR}, o vuelva a cargar la página.</p></div>`;
  const falta = porLectura(feed, now), s = placeSummary(items, code, now), P = pautas(s.todos, code, now, s.hoy ? etiqueta(s.hoy, code, now).rank : 0);
  return html`<p id="zn-nivel">${lineaHoy(s, falta, code, now)}</p>
    ${falta.length ? html`<p id="zn-avisos-falta">${puedeFaltar(falta)}</p>` : ''}${pideArriba(P)}
    ${lista('Vigentes ahora', s.lista.now, code, now)}${lista('Próximos', s.lista.soon, code, now)}
    ${lista('No dicen en qué lugares', s.sinLugar, code, now)}${lista('Detecciones de satélite (no son avisos)', s.detecciones, code, now)}
    ${otrasPartes(s.otra, code, now)}${pideAbajo(P)}`;
}

// --- La historia ---------------------------------------------------------------------------------------------------

function statCard(label, value, note) {
  return html`<div class="card metric"><div class="metric-name">${label}</div><div class="metric-val" style="font-size:1.6rem;font-weight:700">${value}</div><div class="muted small">${note}</div></div>`;
}

/** Los peligros por los que se abre esta página: siempre a la vista, aunque otros tengan más registros. La tabla se cortaba
 * en ocho sin decirlo, y en Piura faltaban los 86 registros de huaicos. */
const SIEMPRE_A_LA_VISTA = new Set(['Huayco/Alud', 'Deslizamiento', 'Inundacion fluvial', 'Inundacion pluvial', 'Inundacion', 'Desborde de rio', 'Lluvias intensas']);
const PRIMEROS = 5;

// En el teléfono cada fila se vuelve un bloque con sus doce meses (app.css), y un ``display`` que no es de tabla le quita
// al lector de pantalla las filas y las columnas: por eso los ``role`` van escritos.
const filaMeses = ({ t, m, n }) => { const max = Math.max(...m); return html`<tr role="row"><th scope="row" role="rowheader">${dl(t)}</th>${m.map((v, i) => html`<td role="cell" class="zn-h${heat(v, max)}" data-m="${F.MES_CORTO[i]}">${v || ''}</td>`)}<td role="cell" class="zn-tot"><strong>${F.fmtNumber(n)}</strong></td></tr>`; };
const tablaMeses = (rows, titulo) => html`<div class="table-wrap"><table class="data zn-season" role="table"><caption class="visually-hidden">${titulo}</caption>
    <thead role="rowgroup"><tr role="row"><th scope="col" role="columnheader">Peligro</th>${F.MESES.map((m, i) => html`<th scope="col" role="columnheader" title="${m}">${F.MES_CORTO[i]}</th>`)}<th scope="col" role="columnheader">Total</th></tr></thead>
    <tbody role="rowgroup">${rows.map(filaMeses)}</tbody></table></div>`;

export function seasonTable(rows) {
  if (!rows.length) return html`<p class="muted">Ningún registro de este lugar trae el mes.</p>`;
  const va = (r, i) => i < PRIMEROS || SIEMPRE_A_LA_VISTA.has(r.t);
  const resto = rows.filter((r, i) => !va(r, i)), n = resto.reduce((a, r) => a + r.n, 0);
  return html`${tablaMeses(rows.filter(va), 'Registros por peligro y mes')}
    ${resto.length ? html`<details class="more zn-otros"><summary>Ver ${resto.length === 1 ? 'otro peligro' : `los otros ${resto.length} peligros`} (${plural(n, 'registro', 'registros')}): ${joinEs(resto.map((r) => dl(r.t)))}</summary>${tablaMeses(resto, 'Registros por mes de los otros peligros')}</details>` : ''}
    <p class="muted small">Cada fila se colorea respecto de su propio mes más alto. Solo cuenta registros con mes conocido.</p>`;
}

// --- El riesgo esperado --------------------------------------------------------------------------------------------

const OFFICIAL = html`<p class="muted small">El observatorio no da recomendaciones propias ni es un servicio de alerta. Qué hacer antes, durante y después lo dicen el <a href="https://www.gob.pe/indeci" rel="noopener" target="_blank">INDECI</a> y su municipalidad; los escenarios de riesgo completos los publica el <a href="https://www.gob.pe/cenepred" rel="noopener" target="_blank">CENEPRED</a> en su sistema SIGRID.</p>`;

const lvl = (S, l) => html`<span class="lvl ${RISK_CLS[l] || ''}">${S.levels[l]}</span>`;

/** Un distrito: los dos peligros lado a lado (nunca en pestañas), con el más alto arriba y nombrado. */
function scenarioDistrict(S, d) {
  const names = d.hazards.filter((h) => h.level === d.worst).map((h) => h.name.split(' (')[0].toLowerCase());
  return html`<p id="zn-rie-sum">Nivel más alto: ${lvl(S, d.worst)} por <strong>${joinEs(names)}</strong>.${d.hazards.length > 1 && d.worstHazards.length === 1 ? ' El otro peligro tiene un nivel menor: mire los dos.' : ''}</p>
    <div class="grid zn-haz">${d.hazards.map((h) => html`<div class="zn-haz-c" data-hazard="${h.key}"><h3>${h.name}</h3>
      <p>Nivel de riesgo: ${lvl(S, h.level)}</p>
      <dl class="zn-dl"><div><dt>Personas</dt><dd>${F.fmtNumber(h.personas)}</dd></div><div><dt>Viviendas</dt><dd>${F.fmtNumber(h.viviendas)}</dd></div>
        <div><dt>Establecimientos de salud</dt><dd>${F.fmtNumber(h.salud)}</dd></div><div><dt>Instituciones educativas</dt><dd>${F.fmtNumber(h.educativas)}</dd></div>
        <div><dt>Vías</dt><dd>${F.fmtNumber(h.viasKm, 1)} km</dd></div></dl></div>`)}</div>
    <p class="muted small">Las cifras son lo que el CENEPRED cuenta <strong>en las áreas de mayor susceptibilidad</strong> del distrito, no todo el distrito. Un cero con un nivel alto quiere decir que no ubicó personas o viviendas en esas áreas, no que no haya riesgo: el nivel también pesa la vulnerabilidad.</p>`;
}

/** Un departamento o una provincia: distritos por nivel, un peligro por columna. */
function scenarioArea(S, a) {
  return html`<p id="zn-rie-sum"><strong>${F.fmtNumber(a.highAny)} de ${F.fmtNumber(a.n)} distritos</strong> están en riesgo alto o muy alto por al menos uno de los dos peligros.</p>
    <div class="table-wrap"><table class="data zn-risk zn-scen"><caption class="visually-hidden">Distritos por nivel de riesgo y peligro</caption>
      <thead><tr><th scope="col">Nivel de riesgo</th>${a.hazards.map((h) => html`<th scope="col">${h.split(' (')[0]}</th>`)}</tr></thead>
      <tbody>${a.by.map((x, i) => html`<tr><th scope="row">${lvl(S, i)}</th>${x.n.map((v) => html`<td>${F.fmtNumber(v)}</td>`)}</tr>`)}</tbody></table></div>
    <p class="muted small">Número de distritos en cada nivel. Elija un distrito para ver sus dos niveles y lo que hay en sus áreas de mayor susceptibilidad.</p>`;
}

function scenarioPart(S, area) {
  if (!usable(S)) return html`<p class="muted" id="zn-rie-none">${S === undefined ? 'Cargando el escenario del CENEPRED…' : 'No se pudo cargar el escenario del CENEPRED. Vuelva a intentarlo más tarde.'}</p>`;
  const sc = S.scenario;
  const source = html`<p class="muted small" id="zn-rie-src">Fuente: CENEPRED, SIGRID, escenario de riesgo por lluvias para ${scenarioPeriod(sc)}, elaborado en ${monthEs(sc.prepared)}. <a href="${safeUrl(S.url)}" rel="noopener" target="_blank">Página de escenarios del SIGRID</a>${S.document ? html` · <a href="${safeUrl(S.document)}" rel="noopener" target="_blank">documento del escenario</a>` : ''} · <a href="${safeUrl(S.table)}" rel="noopener">tabla original (ZIP)</a>${/^archive\/sources\/[a-z0-9-]+\/[0-9a-f]{12}\.zip$/.test(S.archive || '') ? html` · <a href="${safeUrl('data/' + S.archive)}" rel="noopener" title="Copia del ZIP que bajó el observatorio">copia archivada</a>` : ''}${S.bundled ? '' : html` · <a href="data/csv/escenario-distritos.csv" download>todos los distritos (CSV)</a>`}. ${scenarioFreshness(S)}</p>`;
  if (area.length === 6) {
    const d = districtScenario(S, area);
    return d ? html`${scenarioDistrict(S, d)}${source}` : html`<p id="zn-rie-none">Este distrito no está en la tabla del escenario del CENEPRED. <strong>Eso no quiere decir que aquí no haya riesgo.</strong> Mire su provincia.</p>${source}`;
  }
  const a = scenarioSummary(S, area);
  return a ? html`${scenarioArea(S, a)}${source}` : html`<p id="zn-rie-none">Este lugar no está en la tabla del escenario del CENEPRED. <strong>Eso no quiere decir que aquí no haya riesgo.</strong></p>${source}`;
}

/** Los departamentos con manzanas evaluadas (manzanas-riesgo.json; lo comprueba zona.test.mjs). */
export const DEPS_MANZANAS = ['14', '20', '24'];
/** El detalle por manzana, solo donde el CENEPRED lo evaluó (zonas de Piura, Tumbes y Lambayeque). ``K``: undefined
 * mientras se lee, null si no llegó. */
function blocksPart(K, area) {
  if (!K) return DEPS_MANZANAS.includes(area.slice(0, 2)) ? html`<p class="muted" id="zn-mz-none">${K === null ? 'No llegó el detalle por manzana del CENEPRED, que evaluó zonas de este departamento. Toque «Reintentar» arriba de la página.' : 'Cargando el detalle por manzana del CENEPRED…'}</p>` : '';
  const r = expectedRisk(K, area);
  if (!r) return '';
  const worst = r.by[r.worst];
  return html`<h3 id="zn-mz">Detalle por manzana ante El Niño 2026-2027</h3>
    <p id="zn-mz-sum">${r.high.n
    ? html`<strong>${F.fmtNumber(r.high.pob)} personas</strong> y ${F.fmtNumber(r.high.viv)} viviendas están en las ${F.fmtNumber(r.high.n)} manzanas que el CENEPRED calificó en riesgo alto o muy alto (censo 2017).`
    : html`Ninguna de las manzanas que el CENEPRED evaluó aquí está en riesgo alto o muy alto.`}
      Nivel más alto entre las ${F.fmtNumber(r.n)} manzanas evaluadas: <span class="lvl ${RISK_CLS[r.worst] || ''}">${worst.name}</span></p>
    <div class="table-wrap"><table class="data zn-risk zn-blocks"><caption class="visually-hidden">Manzanas evaluadas por el CENEPRED, por nivel de riesgo</caption>
      <thead><tr><th scope="col">Nivel de riesgo</th><th scope="col">Manzanas</th><th scope="col">Personas</th><th scope="col">Viviendas</th></tr></thead>
      <tbody>${r.by.map((x, i) => html`<tr><th scope="row"><span class="lvl ${RISK_CLS[i] || ''}">${x.name}</span></th><td>${F.fmtNumber(x.n)}</td><td>${F.fmtNumber(x.pob)}</td><td>${F.fmtNumber(x.viv)}</td></tr>`)}</tbody></table></div>
    ${r.places.length ? html`<p>Centros poblados con más personas en riesgo alto o muy alto: ${r.places.map(([n, v], i) => html`${i ? '; ' : ''}${n} (${F.fmtNumber(v)})`)}.</p>` : ''}
    <p class="muted small">Es otra evaluación del CENEPRED, más fina y solo de algunas zonas${area.length === 6 ? ' de este distrito' : ` (${F.fmtNumber(r.distritos)} ${r.distritos === 1 ? 'distrito' : 'distritos'} de este lugar)`}: una manzana que no aparece aquí no está libre de riesgo. Fuente: CENEPRED, SIGRID, escenario de riesgo ante El Niño 2026-2027; personas y viviendas por manzana del censo 2017 (INEI), no de hoy. <a href="#/memoria?area=${area}">Ver las manzanas en el mapa de la Memoria</a> (vista «Daños y pobreza»).</p>`;
}

function riskCard(S, K, area) {
  const period = scenarioPeriod(S?.scenario);
  return html`<section class="card" aria-labelledby="zn-rie"><h2 id="zn-rie">Riesgo esperado por lluvias${period ? `: ${period}` : ''}</h2>
    ${scenarioPart(S, area)}${blocksPart(K, area)}${OFFICIAL}</section>`;
}

/** Preguntas que la página debe responder sin que nadie la explique: qué es, de cuándo es y qué no dice. */
export const FAQ = [
  ['¿Esto es una alerta?', 'No. El observatorio no emite alertas ni recomendaciones propias: junto a un nivel repite pautas generales basadas en las del INDECI. Los avisos de la sección «Hoy» son los que publican el SENAMHI, el INDECI y otras instituciones, con el nivel que dio cada una y un enlace al original.'],
  ['¿De cuándo son los datos?', 'Cada bloque dice su fecha. La frecuencia de daños usa las temporadas 1970-71 a 2014-15 de DesInventar; los registros llegan hasta el último que figura arriba. Los avisos son los que las instituciones habían publicado en la última actualización del sitio y siguen vigentes; lo emitido después aún no está aquí. El riesgo esperado es el escenario del CENEPRED vigente hoy, con su periodo en el título y su mes de elaboración en la fuente: el observatorio consulta el SIGRID cada día y cambia de escenario cuando el CENEPRED publica uno nuevo. El panel «¿Qué tan recientes son estos datos?» dice si está al día.'],
  ['¿Por qué hay dos niveles de riesgo?', 'Porque el CENEPRED evalúa por separado los movimientos en masa (huaycos y deslizamientos) y las inundaciones, y un distrito puede estar bajo en uno y muy alto en el otro. La página muestra siempre los dos y nombra el más alto; no los combina en un nivel propio.'],
  ['¿Qué cuenta como persona o vivienda en el riesgo esperado?', 'Las que el CENEPRED ubica en las áreas de mayor susceptibilidad del distrito, no todo el distrito. Por eso un distrito puede tener un nivel alto y cero viviendas: el nivel también pesa la vulnerabilidad. En el detalle por manzana son las personas y viviendas del censo 2017.'],
  ['¿Un nivel bajo, o pocos registros, quiere decir que es seguro?', 'No. El nivel es un resumen del distrito, y la historia cuenta solo lo que alguien registró. Una quebrada, una ladera o la ribera de un río pueden ser peligrosas en un distrito con nivel bajo o con pocos registros.'],
  ['¿Qué pasa con mi ubicación si uso «Usar mi ubicación»?', 'Se usa en su dispositivo para buscar los distritos más cercanos y se descarta. No se envía a ningún servidor ni se guarda.'],
  ['¿Qué debo hacer ante una emergencia?', 'Siga las indicaciones del INDECI, del SENAMHI y de su municipalidad. Esta página ayuda a entender el lugar; no reemplaza a esas instituciones.'],
];

/** El ICEN de la publicación del día (el mismo de Resumen y El Niño Costero) como [periodo, valor]; el del catálogo
 * histórico, que se reconstruye de vez en cuando, solo si la publicación no lo trae. Antes Mi zona leía siempre el
 * del catálogo y, cuando este quedaba atrás, mostraba otro ICEN que las demás pestañas. */
export function lastIcen(icenNow, fromCatalog) {
  if (icenNow && !icenNow.stale && Number.isFinite(icenNow.value)) return [icenNow.period, icenNow.value];
  return fromCatalog || [];
}

/** Las cifras de Mi zona en palabras (informe UX del 21-12-2026): «72 %» y «×6,5» en tarjetas grandes se leían como
 * pronósticos aunque la página dice que no lo son. Las tasas con su intervalo quedan en «con su margen de error». */
export function plainEvery(conDanos, total, years) {
  const span = years.length ? `temporadas ${years[0]}-${years[years.length - 1]} (DesInventar)` : 'DesInventar';
  if (!conDanos) return span;
  const share = conDanos / total;
  // En tercios, con enteros: 30 de 45 es justo dos de cada tres. Con el retorno redondeado (1,5), 31 de 45 salía como
  // «uno de cada 2».
  const thirds = 3 * conDanos - 2 * total;
  if (share >= 0.9) return `casi todos los años, ${span}`;
  if (share >= 0.6) return `${thirds > 0 ? 'más de ' : thirds < 0 ? 'casi ' : ''}dos de cada tres años, ${span}`;
  return `más o menos uno de cada ${Math.round(total / conDanos)} años, ${span}`;
}

// --- Las partes de la página ----------------------------------------------------------------------------------------
// Cada parte se pinta sola, cuando llega lo suyo: los avisos de hoy (57 KB) no esperan a la historia (1,1 MB). Hasta el
// 28-12-2026 todo esperaba a la historia, y si no llegaba no había ni avisos ni nombre del lugar.
// ``v``: { area, nombre, en, now, N, feed, S, K, D, icenNow, porLectura }; lo que no se leyó es undefined, y lo que no
// llegó, null.

/** El nombre que se da a un lugar mientras no llega la lista: «Un distrito de Piura». */
const sinNombre = (nombre) => /^Una? /.test(nombre);

/** «Castilla», «la provincia de Piura», «el departamento de Piura», o «este distrito» si no se sabe cuál. */
function enLugar(nombre, code) {
  const corto = nombre.split(',')[0];
  if (sinNombre(nombre)) return `est${code.length === 4 ? 'a provincia' : 'e distrito'}`;
  return code.length === 2 ? `el departamento de ${corto}` : code.length === 4 ? `la provincia de ${corto}` : corto;
}

function fase({ N, icenNow }) {
  if (!N) return '';
  const [period, icen] = lastIcen(icenNow, N.icenUltimo);
  return html`<p class="muted small">${N.eventoEnCurso ? html`Evento en curso en el catálogo: <strong>${N.eventoEnCurso}</strong>.` : 'Sin un evento ENSO en curso en el catálogo.'}${period ? html` Último ICEN publicado: <strong>${F.fmtValue(icen, 'degC')}</strong> (${F.fmtMonth(period)}).` : ''}</p>`;
}

const parteLugar = ({ nombre, area, nota }) => html`<h2 id="zn-lugar" tabindex="-1">${nombre} <span class="muted">(${LEVEL[area.length]})</span></h2>${nota ? html`<p id="zn-nota">${nota}</p>` : ''}`;

const parteHoy = (v) => html`<section class="card" aria-labelledby="zn-hoy"><h2 id="zn-hoy">Hoy en ${v.en}</h2>
      ${alertsCard(v.feed, v.now, v.area, v.porLectura)}${fase(v)}</section>`;

/** Mientras la historia baja, o si no llegó, se dice en su sitio: los avisos de arriba no dependen de ella. */
function sinHistoria(D) {
  if (D === undefined) return html`<div class="skeleton" aria-hidden="true"></div><p class="muted" id="zn-historia-leyendo">Cargando la historia de desastres…</p>`;
  return html`<div class="notice notice-warn" id="zn-historia-no">${raw(ICON.triangle)}<p>No llegó la historia de desastres. Lo de hoy, arriba, no depende de ella. Toque «Reintentar» arriba de la página, o descargue el catálogo completo: <a href="assets/historico/eventos.zip" download>CSV (en un ZIP)</a>.</p></div>`;
}

/** Los registros de un lugar y sus cifras. */
function historia(D, area) {
  const recs = D.recs.filter((r) => r.u.startsWith(area)), years = M.coverageYears(D.sum.cobertura.homogenea, 0, 0);
  return { recs, years, st: M.summarize(recs, years, D.nino, D.great, D.hom, area.length) };
}

function cifras(D, area, { recs, years, st }) {
  const desde = recs.length ? recs.reduce((m, r) => (r.d < m ? r.d : m), '9999').slice(0, 4) : '—';
  return html`<div class="grid g3">
      ${statCard('Registros', F.fmtNumber(st.registros), `desde ${desde}, todas las fuentes`)}
      ${statCard('Años con daños', `${st.aniosConEvento} de ${st.aniosCobertura}`, plainEvery(st.aniosConEvento, st.aniosCobertura, years))}
      ${statCard('Con El Niño costero', ...LEC.ninoCard(D, area, years))}
      ${statCard('Último registro', st.ultimo ? F.fmtDate(st.ultimo.d) : '—', st.ultimo ? dl(st.ultimo.t) : 'ninguno')}
    </div>`;
}

const intervalo = (a, f) => (a && a[0] !== null ? `${f(a[0])}–${f(a[1])}` : '—');
function margenes(D, area, st) {
  return html`<details class="more zn-stats"><summary>Las mismas cifras con su margen de error</summary>
      <p class="muted small">Es la historia del catálogo, no un pronóstico. El intervalo (IC 95 %) dice entre qué valores puede estar cada cifra con los años que hay.</p>
      <ul>
        <li>Un año con daños cada ${st.periodoRetorno ? `${F.fmtNumber(st.periodoRetorno, 1)} años` : '—'} (IC 95 %: ${intervalo(st.periodoRetornoIC, (x) => F.fmtNumber(x, 1))}).</li>
        <li>Probabilidad de al menos un año con daños en 5 años, si se repite la frecuencia de 1970-2015: ${LEC.rangoPct(st.prob5AniosIC)} (IC 95 %). ${LEC.prob5Prueba(D.sum.validacion, area, st.prob5Anios)} <a href="#/memoria?vista=resumen">Ver la prueba en Memoria de desastres</a>.</li>
        <li>Con El Niño costero: ${st.razonNino ? `×${F.fmtNumber(st.razonNino, 1)} ${LEC.queCuenta(area)} frente a las demás temporadas (IC 95 %: ${LEC.rangoRazon(st.razonNinoIC)})` : LEC.lowerFirst(LEC.sinRazon(st))}.</li>
      </ul></details>
    ${st.muestraPequena ? html`<div class="notice notice-warn">${raw(ICON.triangle)}<p>Pocos años con registros: los intervalos son muy anchos. Mire también la provincia y el departamento.</p></div>` : ''}`;
}

function parteAntes({ D, area, en }) {
  const h = D && historia(D, area);
  return html`<section aria-labelledby="zn-antes"><h2 id="zn-antes">Qué pasó antes en ${en}</h2>
    <p class="muted small">Es la historia del catálogo, no un pronóstico: dice con qué frecuencia pasó, no cuándo volverá a pasar.</p>
    ${h ? html`${cifras(D, area, h)}${margenes(D, area, h.st)}` : sinHistoria(D)}</section>`;
}

const parteMeses = ({ D, area }) => (D ? html`<section class="card" aria-labelledby="zn-est"><h2 id="zn-est">Qué meses suelen ser los peores</h2>${seasonTable(seasonality(historia(D, area).recs))}</section>` : '');

const parteSeguir = ({ D, area }) => html`<section class="card" aria-labelledby="zn-des"><h2 id="zn-des">Seguir</h2>
      <ul class="link-list">
        <li><a href="#/memoria?area=${area}">Ficha completa en Memoria de desastres</a> (mapa, ríos, cuencas, declaratorias)</li>
        ${D ? html`<li><button type="button" id="zn-csv" class="btn">Descargar los ${F.fmtNumber(historia(D, area).recs.length)} registros de este lugar (CSV)</button> <span class="muted small">En el esquema del tablero del equipo de prevención (Date, DangerType, Ubicacion, Distrito, Provincia, Departamento, Descripción, DuraciónEvento, Ubigeo, TipoEvento, Fuente, Latitud, Longitud) y los metadatos de la Memoria, con los mismos valores que <a href="assets/historico/eventos.zip" download>el catálogo completo</a>.</span><span class="small" id="zn-csv-st" role="status" aria-live="polite"></span></li>` : ''}
      </ul></section>`;

/** Lo de hoy primero, después lo que se espera, y al final lo que pasó: en un teléfono «Hoy» empezaba dos pantallas abajo. */
const PARTES = { lugar: parteLugar, hoy: parteHoy, riesgo: ({ S, K, area }) => riskCard(S, K, area), antes: parteAntes, meses: parteMeses, seguir: parteSeguir };

// --- La página ------------------------------------------------------------------------------------------------------

const RESUMEN = 'assets/historico/resumen.json';
const HISTORIA = 'assets/historico/eventos.json';
/** Lo que se espera a lo de hoy antes de pedir la historia: con mala red, bajar las dos a la vez atrasa los avisos. */
const HOY_MS = 3000;
/** Con el teclado, una lista cerrada cambia con cada letra: «pi» abría Pasco antes de llegar a Piura. */
const LISTA_MS = 400;
const REPASO_MS = 60000;
const TODOS = { dep: 'Elija…', prov: 'Todo el departamento', dist: 'Toda la provincia' };
const GEO_ERR = { 1: 'No dio permiso para usar su ubicación. Puede escribir el nombre o elegirlo en las listas.', 2: 'Su dispositivo no pudo determinar la ubicación. Escriba el nombre o elíjalo en las listas.', 3: 'La ubicación tardó demasiado. Inténtelo de nuevo o escriba el nombre.' };
const FUERA = 'Su ubicación no parece estar en el Perú. Escriba el nombre o elíjalo en las listas.';

const ruta = (code) => (code ? `#/zona?area=${code}` : '#/zona');
const enRuta = (k) => new URLSearchParams(location.hash.split('?')[1] || '').get(k);
/** El lugar de la dirección: «» si no trae ninguno, null si lo que trae no es un código. */
function leeArea() {
  const a = enRuta('area');
  return a ? (CODE_RE.test(a) ? a : null) : '';
}

/** Guarda como «su lugar» el que se abre, y lo nombra. El de ejemplo del tutorial (tour-pasos.js) no se guarda. Que es un
 * ejemplo lo dice la dirección, que no cambia al volver con «Atrás» o recargar con el tutorial ya cerrado; el que la persona
 * elija durante el tutorial sí se guarda. */
export function openPlace(names, area) {
  const name = placeName(names, area), text = `${name} · ${LEVEL[area.length]}`;
  if (enRuta('ejemplo')) return `${text}. Es el ejemplo del tutorial: no se guarda como su lugar.`;
  rememberPlace(area, name);
  return `${text}.`;
}
const pon = (el, texto) => { if (el.textContent !== texto) el.textContent = texto; };

/** Los distritos donde puede estar una posición: por su límite (assets/historico/mapa.json, el mismo que pinta la Memoria) o,
 * si no llegó, por el punto central. */
async function cercanos(names, lat, lon) {
  const [mapa, peru] = await Promise.all([opcional('assets/historico/mapa.json'), opcional('assets/peru-map.json')]);
  const porLimite = distritosEn(mapa, peru?.lonLat, lat, lon);
  if (mapa && peru) return { list: porLimite, limite: true };
  return { list: nearestDistricts(peru, names, lat, lon, 5), limite: false, falta: !peru };
}
const distanciaA = (km, limite) => {
  if (limite && km < 0.05) return 'su ubicación cae aquí';
  return `a ${F.fmtNumber(km, km < 10 ? 1 : 0)} km ${limite ? 'de su límite' : 'de su punto central'}`;
};
const opcionesCerca = (names, { list, limite }) => html`<p><strong>Distritos más cercanos a su ubicación:</strong></p>
            <div class="zn-near">${list.map((d) => html`<a class="btn ghost" href="${ruta(d.code)}">${placeName(names, d.code)} <span class="muted small">${distanciaA(d.km, limite)}</span></a>`)}</div>
            <p class="muted small">Si no está el suyo, elíjalo en las listas. ${limite ? 'Cerca de un límite no se puede asegurar de qué lado está usted.' : 'No llegaron los límites de los distritos: se compara con el punto central de cada uno.'} Su ubicación no salió de este dispositivo.</p>`;

/** La página montada: el buscador, las listas, y el lugar elegido con sus partes. */
class Zona {
  constructor(load, icenNow, porLectura) {
    Object.assign(this, { load, icenNow, porLectura, area: '', aviso: '', nota: '', pendiente: '', buscado: null, reloj: 0, tras: 0 });
    this.p = { feed: undefined, N: undefined, S: undefined, K: undefined, D: undefined };
    this.pintado = new Map(); // parte del informe → el texto que se pintó
    this.opciones = new Map(); // lista → sus opciones
    for (const [k, id] of Object.entries({ root: 'zn-root', q: 'zn-q', msg: 'zn-msg', ops: 'zn-ops', near: 'zn-near', geo: 'zn-geo', ficha: 'zn-form' })) this[k] = $(`#${id}`);
    this.sel = { dep: $('#zn-dep'), prov: $('#zn-prov'), dist: $('#zn-dist') };
  }

  viva() { return this.root.isConnected; }

  // --- lo que se pide -------------------------------------------------------------------------------------------------
  /** Los botones responden desde el primer momento: lo que se escribió antes de tener los nombres se busca al llegar. */
  async monta() {
    this.escucha();
    this.conNombres = this.pide({ N: () => opcional(RESUMEN) });
    const hoy = Promise.all([this.conNombres, this.pide({ feed: () => this.load('feed.json'), S: () => scenario(this.load) })]);
    this.trasHoy = pedido(HISTORIA) ? Promise.resolve() : espera(hoy, HOY_MS);
    this.reponLugar();
    await espera(hoy);
    await this.historia();
  }

  pide(que) {
    return Promise.all(Object.entries(que).map(([k, trae]) => trae().catch((e) => { console.error(e); return null; }).then((x) => { this.p[k] = x; if (this.viva()) this.llego(k); })));
  }

  llego(k) {
    if (k === 'D' && this.p.D && !this.p.N) { this.p.N = this.p.D.sum; this.nombres(); } else if (k === 'N') this.nombres();
    else this.pinta();
  }

  /** La historia pesa 1,1 MB: se pide cuando hay un lugar elegido, y después de lo de hoy. */
  historia() {
    if (!this.area) return null;
    this.bajando ||= this.trasHoy.then(() => (this.viva() ? this.pide({ D: loadAll, K: blocksOrFail }) : null));
    return this.bajando;
  }

  // --- los nombres ----------------------------------------------------------------------------------------------------
  /** Los nombres del catálogo o, si no llegaron, los 25 departamentos: con ellos se llega a los avisos. */
  get names() { return this.p.N?.nombres || { departamento: DEP_NAMES, provincia: {}, distrito: {} }; }

  nombres() {
    this.labels = placeLabels(this.names);
    this.etiquetas = new Map([...this.labels].map(([l, c]) => [c, l]));
    $('#zn-list').innerHTML = [...this.labels.keys()].map((l) => `<option value="${esc(l)}"></option>`).join('');
    const eligiendo = this.reloj ? this.elegido() : '';
    this.reponLugar();
    if (eligiendo) this.llena(eligiendo); // la persona ya movió la lista y el lugar aún no se abre: no vuelve al de antes
    const texto = this.pendiente;
    this.pendiente = '';
    if (texto) this.busca(texto);
  }

  /** El nombre completo de un lugar; sin el catálogo, el que se guardó en la última visita o su departamento. */
  nombre(code) {
    if (this.p.N) return placeName(this.names, code);
    const p = savedPlace(), dep = DEP_NAMES[code.slice(0, 2)];
    if (p?.code === code && p.name) return p.name;
    return code.length === 2 ? dep : `${code.length === 4 ? 'Una provincia' : 'Un distrito'} de ${dep}`;
  }

  existe(code) { return this.p.N ? this.etiquetas.has(code) : Boolean(DEP_NAMES[code.slice(0, 2)]); }

  // --- mostrar --------------------------------------------------------------------------------------------------------
  /** Muestra el lugar de la dirección, sin mover la página ni el foco. */
  reponLugar() {
    const a = leeArea();
    const area = a && this.existe(a) ? a : '';
    if (area !== this.area) { this.pintado.clear(); this.root.innerHTML = ''; }
    const habia = this.area;
    this.area = area;
    this.llena(area);
    $('.zn-intro').hidden = Boolean(area);
    if (!area) this.sinLugar(a === '' ? '' : 'Ese código no existe en el catálogo.', habia);
    else this.conLugar();
  }

  sinLugar(problema, habia) {
    if (habia) { this.q.value = ''; this.aviso = ''; }
    // Quien vuelve cada día a su lugar lo tiene a un toque. No se abre solo: «Elija…» trae aquí a propósito, y un enlace
    // sin lugar no debe llevar al de otra persona.
    const p = savedPlace();
    const vuelve = p && !problema && this.existe(p.code) && !this.aviso;
    if (!this.aviso) this.ops.innerHTML = vuelve ? String(html`<a class="btn" id="zn-last" href="${ruta(p.code)}">Volver a ${this.nombre(p.code)}</a> <button type="button" class="linkish" id="zn-forget">Olvidarlo</button>`) : '';
    this.msg.dataset.r = '';
    pon(this.msg, this.aviso || problema);
  }

  conLugar() {
    this.quien = this.p.N ? openPlace(this.names, this.area) : `${this.nombre(this.area)} · ${LEVEL[this.area.length]}.`;
    const etiquetaLugar = this.etiquetas?.get(this.area);
    // ``buscado``: el navegador avisa «change» al salir del campo aunque lo último lo haya escrito la página.
    if (etiquetaLugar && !this.aviso && !this.pendiente && !this.escribe) this.q.value = this.buscado = etiquetaLugar;
    if (!this.root.firstChild) this.root.innerHTML = Object.keys(PARTES).map((k) => `<div data-parte="${k}"></div>`).join('');
    this.pinta();
    this.historia();
  }

  /** Pinta las partes que cambiaron. La hora cuenta: un aviso empieza a medianoche con la página abierta. */
  pinta() {
    if (!this.area) return;
    const nombre = this.nombre(this.area);
    const v = { ...this.p, area: this.area, nombre, nota: this.nota, en: enLugar(nombre, this.area), now: Date.now(), icenNow: this.icenNow, porLectura: this.porLectura };
    this.quieto(() => {
      for (const [k, parte] of Object.entries(PARTES)) this.ponParte(k, String(parte(v)));
      this.dice(v);
    });
  }

  /** Lo que cambia más arriba no mueve el control que la persona está usando: la línea bajo el buscador ocupa dos renglones
   * con un lugar y cinco con otro, y las listas quedan debajo. */
  quieto(haz) {
    const el = document.activeElement, cajas = [this.ficha, this.root].filter((c) => c.contains(el));
    const donde = () => el.getBoundingClientRect().top, antes = donde();
    haz();
    if (cajas.length && el.isConnected && antes > 0 && antes < innerHeight) scrollBy(0, donde() - antes);
  }

  /** Repinta una parte solo si dice otra cosa, y deja el foco en el mismo enlace. */
  ponParte(k, texto) {
    if (this.pintado.get(k) === texto) return;
    this.pintado.set(k, texto);
    const el = $(`[data-parte="${k}"]`, this.root), foco = el.contains(document.activeElement) ? document.activeElement : null;
    const sena = foco && (foco.id ? `#${foco.id}` : foco.getAttribute('href') && `a[href="${CSS.escape(foco.getAttribute('href'))}"]`);
    el.innerHTML = texto;
    if (foco) (sena && $(sena, el) || $('#zn-lugar', this.root)).focus({ preventScroll: true });
  }

  /** La línea bajo el buscador: el lugar que se ve y lo que tiene hoy, en una frase. Es lo único que un lector de pantalla
   * anuncia; antes anunciaba el informe entero, 5 000 letras y dos veces. */
  dice({ nombre, en, feed, now }) {
    const { texto, rank } = hoyEnBreve(feed, this.area, now, this.porLectura);
    this.msg.dataset.r = this.aviso ? '' : rank;
    pon(this.msg, this.aviso ? `${this.aviso} Abajo sigue lo de ${sinNombre(nombre) ? en : nombre}.` : `${this.quien} ${texto}`);
  }

  // --- elegir ---------------------------------------------------------------------------------------------------------
  /** Abre un lugar. La dirección se escribe aquí y no con ``location.hash``, que pintaría la pestaña entera de nuevo: la
   * página volvía arriba y el foco se perdía. ``va``: lleva la página y el foco al lugar (el buscador, una opción); las
   * listas no, porque la persona sigue en ellas. */
  elige(code, va = true, nota = '') {
    this.noBusques?.();
    if (!pushRoute('zona', code && `area=${code}`)) return; // la persona ya se fue a otra pestaña
    Object.assign(this, { nota, aviso: '', pendiente: '', escribe: false });
    if (this.p.D === null) Object.assign(this, { p: { ...this.p, D: undefined }, bajando: null }); // no llegó: otro intento
    this.near.innerHTML = '';
    this.ops.innerHTML = '';
    this.reponLugar();
    if (va && this.area) this.lleva($('#zn-lugar', this.root));
  }

  /** Lleva el foco a un sitio, y la página si no está a la vista. */
  lleva(el) {
    sube(el);
    el.focus({ preventScroll: true });
  }

  /** Lo que respondió el buscador, justo debajo de él, y a la vista también en un teléfono chico. */
  responde(texto, opciones = '') {
    this.aviso = texto;
    this.near.innerHTML = '';
    this.ops.innerHTML = String(opciones);
    if (this.area) this.pinta(); else pon(this.msg, texto);
    aLaVista(String(opciones) ? this.ops : this.msg, this.q);
  }

  busca(texto) {
    this.noBusques?.();
    this.escribe = false;
    if (!this.labels) { this.pendiente = texto; this.responde(`Buscando «${texto.trim().slice(0, 60)}»: la lista de lugares aún está llegando.`); return; }
    const m = matchPlace(this.labels, texto);
    // Chosica es un pueblo de Lurigancho: quien la buscó tiene que saber por qué se abre un lugar con otro nombre.
    if (m.code) { this.elige(m.code, true, m.otro ? `«${m.otro}» está en el distrito de ${this.names.distrito[m.code]}.` : ''); return; }
    const siNo = this.p.N ? undefined : 'No llegó la lista de provincias y distritos: elija su departamento, o toque «Reintentar» arriba de la página.';
    this.responde(frase(texto, m, siNo), listaOpciones(m.choices, ruta));
  }

  // --- las listas -----------------------------------------------------------------------------------------------------
  /** Las tres listas siguen al lugar elegido, venga del buscador, de un enlace o de la ubicación. La que la persona está
   * usando no se vuelve a armar: perdería el foco o la letra que acaba de escribir. */
  llena(area) {
    this.lista('dep', '', area.slice(0, 2));
    this.lista('prov', this.sel.dep.value, area.length >= 4 ? area.slice(0, 4) : '');
    this.lista('dist', this.sel.prov.value, area.length === 6 ? area : '');
  }

  lista(k, padre, valor) {
    const el = this.sel[k], hijos = k === 'dep' || padre ? childrenOf(this.names, padre) : [];
    const texto = `<option value="">${TODOS[k]}</option>${hijos.map(([c, n]) => `<option value="${esc(c)}">${esc(n)}</option>`).join('')}`;
    if (this.opciones.get(el) !== texto) el.innerHTML = texto;
    this.opciones.set(el, texto);
    el.disabled = !hijos.length;
    el.value = hijos.some(([c]) => c === valor) ? valor : '';
  }

  /** Una lista cambió: la siguiente se llena en el acto; el lugar se abre cuando la persona deja de moverse por ella. */
  cambioLista(k) {
    const { dep, prov, dist } = this.sel;
    if (k === 'dep') this.lista('prov', dep.value, '');
    if (k !== 'dist') this.lista('dist', prov.value, '');
    clearTimeout(this.reloj);
    this.noBusques?.();
    this.reloj = setTimeout(() => this.abreLista(), LISTA_MS);
  }

  abreLista() {
    clearTimeout(this.reloj);
    this.reloj = 0;
    if (this.viva()) this.quieto(() => this.elige(this.elegido(), false));
  }

  /** Lo que marcan las tres listas: lo más preciso. */
  elegido() {
    const { dep, prov, dist } = this.sel;
    return dist.value || prov.value || dep.value;
  }

  // --- la ubicación ---------------------------------------------------------------------------------------------------
  /** La posición se usa aquí y se descarta; nunca se envía ni se guarda. */
  ubica() {
    if (this.geo.disabled) return;
    this.noBusques?.();
    this.geo.disabled = true;
    this.responde('Buscando su ubicación…');
    const fin = (f) => (x) => { this.geo.disabled = false; if (this.viva()) f(x); };
    navigator.geolocation.getCurrentPosition(
      (pos) => this.conNombres.then(() => cercanos(this.names, pos.coords.latitude, pos.coords.longitude)).then(fin((r) => this.ofrece(r))),
      fin((err) => this.responde(GEO_ERR[err?.code] || GEO_ERR[2])),
      { enableHighAccuracy: false, timeout: 15000, maximumAge: 600000 });
  }

  ofrece(r) {
    if (r.falta || !this.p.N) { this.responde('No llegaron los límites de los distritos: no podemos ubicarle. Escriba el nombre o elíjalo en las listas.'); return; }
    if (!r.list.length) { this.responde(FUERA); return; }
    this.responde(`Encontramos ${r.list.length} distritos cerca de usted. Elija el suyo.`);
    this.near.innerHTML = String(opcionesCerca(this.names, r));
    aLaVista(this.near, this.q);
  }

  // --- los oyentes ----------------------------------------------------------------------------------------------------
  escucha() {
    const busca = () => { this.buscado = this.q.value; this.busca(this.q.value); };
    this.q.addEventListener('input', () => { this.escribe = true; this.buscado = null; });
    // Enter busca siempre, también lo mismo otra vez; «change» sirve a quien toma una opción o pasa a otro campo.
    this.q.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); busca(); } });
    this.noBusques = alSalir(this.q, this.ficha, () => { if (this.viva() && this.q.value.trim() && this.q.value !== this.buscado) busca(); });
    for (const [k, el] of Object.entries(this.sel)) {
      el.addEventListener('change', () => this.cambioLista(k));
      el.addEventListener('blur', () => { if (this.reloj) this.abreLista(); });
    }
    for (const caja of [this.ficha, this.root]) caja.addEventListener('click', (e) => this.toque(e));
    this.geo.hidden = !navigator.geolocation;
    this.geo.addEventListener('click', () => this.ubica());
    const id = setInterval(() => { if (this.viva()) this.repasa(); else clearInterval(id); }, REPASO_MS);
  }

  /** La hora avanza con la página abierta: se vuelve a mirar qué rige. */
  repasa() { if (this.viva() && !document.hidden) this.pinta(); }

  /** Un enlace a otro lugar cambia el lugar, no la página. Con Ctrl o el botón del medio, el navegador hace lo suyo. */
  toque(e) {
    if (e.target.closest('#zn-forget')) { forgetPlace(); this.ops.innerHTML = ''; this.q.focus(); return; }
    if (e.target.closest('#zn-csv')) { this.baja(e.target.closest('#zn-csv')); return; }
    const m = /^#\/zona\?area=(\d+)$/.exec(e.target.closest('a[href]')?.getAttribute('href') || '');
    if (!m || e.ctrlKey || e.metaKey || e.shiftKey) return;
    e.preventDefault();
    this.elige(m[1]);
  }

  /** El mismo archivo que la tabla de la Memoria con este lugar elegido, del más reciente al más antiguo. */
  async baja(btn) {
    if (btn.disabled) return;
    btn.disabled = true;
    const recs = [...historia(this.p.D, this.area).recs].sort((a, b) => (b.d < a.d ? -1 : b.d > a.d ? 1 : b.i - a.i));
    try {
      await downloadTeamCsv(this.p.D, recs, `mi-zona-${this.area}.csv`, $('#zn-csv-st', this.root), () => btn.isConnected);
    } finally {
      btn.disabled = false;
    }
  }
}

/** Lo de hoy en una frase corta, para la línea que se anuncia: la cuenta y el nivel más alto (``rank``, el color de su
 * borde), o que no se sabe. */
export function hoyEnBreve(feed, code, now, porLectura) {
  if (feed === undefined) return { texto: 'Leyendo los avisos oficiales de hoy…', rank: '' };
  const items = itemsDe(feed);
  if (!items) return { texto: 'No se pudieron leer los avisos oficiales.', rank: '' };
  const s = placeSummary(items, code, now), duda = porLectura(feed, now).length ? ' Puede faltar alguno.' : '';
  return s.n ? enBreveCon(s, duda, code, now) : enBreveSin(s, duda);
}

/** Sin avisos que toquen el lugar: que no haya, que no se sepa, o que haya alguno sin lugares. */
function enBreveSin({ sinLugar }, duda) {
  const n = sinLugar.length;
  if (n) return { texto: `${n === 1 ? 'Un aviso oficial no dice' : `${n} avisos oficiales no dicen`} en qué lugares: no sabemos si llega aquí.${duda}`, rank: '' };
  return { texto: duda ? 'No sabemos si hay avisos oficiales para este lugar.' : NINGUNA, rank: '' };
}

/** El nivel que un aviso tiene en el lugar, o null si no hay aviso. */
const nivelEn = (a, code, now, despues) => (a ? etiqueta(a, code, now, despues) : null);

/** El que viene, solo si sube sobre el de hoy, con desde cuándo. */
function fraseLuego(a, hoy, luego, code, now) {
  if (!luego) return '';
  const desde = desdeCuando(a, code, now);
  return `${hoy ? 'En' : 'Nivel más alto en'} los próximos días: ${luego.label}${desde ? `, desde ${desde}` : ''}.`;
}

/** Lo que queda sin saber: un nivel que no se leyó o un aviso que no dice lugares. */
const porSaber = ({ unread, sinLugar }, yaRojo) => [unread ? `Hay avisos con un nivel que no se pudo leer${masAlto(yaRojo)}.` : '',
  sinLugar.length ? 'Hay avisos que no dicen en qué lugares.' : ''];

/** El color del borde: el del nivel más alto. Si queda algo sin saber, solo el rojo, que ya no puede subir. */
function colorDe(dudas, niveles) {
  const rangos = niveles.filter(Boolean).map((l) => l.rank);
  const alto = rangos.length ? Math.max(...rangos) : '';
  return alto === ROJO || !dudas.some(Boolean) ? alto : '';
}

/** El nivel de hoy y todo lo que puede ser más alto: el que viene, el que no dice si llega, el que no se pudo leer y el que
 * no dice lugares. */
function enBreveCon(s, duda, code, now) {
  const hoy = nivelEn(s.hoy, code, now);
  const luego = nivelEn(s.luego, code, now, true);
  const sube = luego && luego.rank > (hoy?.rank ?? 0) ? luego : null;
  const quiza = nivelEn(s.quiza, code, now);
  const dudas = porSaber(s, hoy?.rank === ROJO);
  const partes = [s.text, hoy && `Nivel más alto hoy: ${hoy.label}.`, fraseLuego(s.luego, hoy, sube, code, now),
    quiza && `${hoy || luego ? 'Otro' : 'El más alto'}, que no dice si llega aquí: ${quiza.label}.`, ...dudas];
  return { texto: `${partes.filter(Boolean).join(' ')}${duda}`, rank: colorDe(dudas, [hoy, sube, quiza]) };
}

let ACTUAL = null; // la página montada
if (typeof document !== 'undefined') document.addEventListener('visibilitychange', () => ACTUAL?.repasa());

export const zonaView = {
  title: 'Mi zona',
  render() {
    return html`<div class="page-head"><div class="eyebrow">Mi zona</div><h1>¿Qué hay hoy en mi lugar, y qué pasó antes?</h1>
      <p class="zn-intro">Elija un departamento, una provincia o un distrito. Verá los avisos oficiales de hoy, el riesgo esperado por lluvias según el CENEPRED, y cuántas veces y en qué meses hubo daños.</p></div>
      <div class="card" id="zn-form"><label for="zn-q"><strong>Lugar</strong></label>
        <input id="zn-q" class="input" type="search" enterkeyhint="search" list="zn-list" autocomplete="off" placeholder="Distrito, provincia o departamento, por ejemplo Catacaos">
        <datalist id="zn-list"></datalist>
        <p id="zn-msg" role="status"></p>
        <div id="zn-ops"></div>
        <div id="zn-near"></div>
        <button type="button" id="zn-geo" class="btn ghost" hidden>Usar mi ubicación</button>
        <div class="zn-pick" role="group" aria-label="O elija por pasos">
          <label>Departamento <select id="zn-dep" class="input" disabled></select></label>
          <label>Provincia <select id="zn-prov" class="input" disabled></select></label>
          <label>Distrito <select id="zn-dist" class="input" disabled></select></label>
        </div></div>
      <div id="zn-root" data-tour-id="zona"></div>
      <section class="card zn-faq" aria-labelledby="zn-faq-h"><h2 id="zn-faq-h">Preguntas frecuentes sobre esta página</h2>
        ${FAQ.map(([q, a]) => html`<details class="more"><summary>${q}</summary><p>${a}</p></details>`)}</section>`;
  },
  after(load, icenNow = null, porLectura = faltaPorLectura) {
    ACTUAL = new Zona(load, icenNow, porLectura);
    return ACTUAL.monta();
  },
  /** La dirección cambió dentro de la pestaña (Atrás, un enlace del menú): muestra ese lugar sin pintar la pestaña de
   * nuevo. Devuelve si lo hizo; si no, quien llama la pinta. */
  cambia() {
    if (!ACTUAL?.viva()) return false;
    Object.assign(ACTUAL, { aviso: '', nota: '' });
    ACTUAL.reponLugar();
    return true;
  },
};
