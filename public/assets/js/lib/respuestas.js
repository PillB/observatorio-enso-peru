// Las respuestas del Asistente que salen de dashboard.json: el estado oficial, los valores, los eventos, la perspectiva.
// Cada una repite lo que ya publica el sitio, con su periodo y su fuente. Si un dato falta o venció, dice que no se sabe.

import { html, raw } from './dom.js';
import * as F from './format.js';
import { GLOSSARY, PAST_IMPACTS, PERU_IMPACTS } from '../content.js';
import { dice, palabras } from './texto.js';

/** Una respuesta: lo que se ve y de dónde sale. */
export const out = (h, ev = []) => ({ html: String(h), evidence: ev });
/** El HTML de otra respuesta, dentro de una plantilla. */
const crudo = (a) => raw(a.html);

// ---------------------------------------------------------------------------
// Valores
// ---------------------------------------------------------------------------
const num = (v, units, digits) => F.fmtValue(Math.abs(v), units, { sign: false, digits });
/** «5,68 °C más caliente que lo normal». */
const calor = (v, units, digits) => (v ? `${num(v, units, digits)} más ${v > 0 ? 'caliente' : 'frío'} que lo normal` : 'igual que lo normal');
/** Las series que son una diferencia con lo normal se dicen así primero: «+5,68 °C» solo se leía como la temperatura
 * del mar. El SOI no está: es un índice, no una diferencia. */
const EN_PALABRAS = {
  icen: (v, u) => `frente a la costa norte, el mar estuvo ${calor(v, u)}, en promedio de tres meses`,
  roni: (v, u) => `el centro del Pacífico estuvo ${calor(v, u)}, sin contar lo que se calentó todo el trópico`,
  oni: (v, u) => `el centro del Pacífico estuvo ${calor(v, u)}, en promedio de tres meses`,
  nino12_oisst: (v, u) => `frente a la costa norte del Perú y Ecuador, el mar estuvo ${calor(v, u)}`,
  nino3_oisst: (v, u) => `en esa zona del Pacífico, el mar estuvo ${calor(v, u)}`,
  nino34_oisst: (v, u) => `en el centro del Pacífico, el mar estuvo ${calor(v, u)}`,
  nino4_oisst: (v, u) => `en el oeste del Pacífico, el mar estuvo ${calor(v, u)}`,
  heat_180w100w: (v, u) => `bajo la superficie, hasta 300 metros, el agua estuvo ${calor(v, u)}`,
  cpac850_anom: (v, u) => (v ? `en el centro del Pacífico, los vientos soplaron ${num(v, u)} más ${v > 0 ? 'fuertes' : 'débiles'} que lo normal` : 'los vientos soplaron igual que lo normal'),
};
const periodo = (s, p) => (s.periodKind === 'season' ? F.fmtSeason(p) : F.fmtMonth(p));

/** El dato de la semana y por qué ninguno de los dos es el ICEN: solo para Niño 1+2. */
function semana(S, k, ev) {
  const w = k === 'nino12_oisst' ? S.dash.weekly?.nino12?.latest : null;
  if (!w) return '';
  ev.push(`semanal:nino12@${w.date}`);
  return ` El dato semanal más reciente es ${F.fmtValue(w.anom, 'degC')} (semana centrada en el ${F.fmtDate(w.date)}). Ninguno de los dos es el ICEN: el índice oficial es la media de tres meses que publica ENFEN.`;
}
/** Solo la primera letra en minúscula: «umbral de El Niño muy fuerte», no «de el niño». */
const minus = (x) => x.charAt(0).toLowerCase() + x.slice(1);
const clase = (l) => (l.category?.label ? ` Clasificación: ${minus(l.category.label)}.` : '');
const cambio = (s, l) => (l.previous ? ` Cambio frente a ${periodo(s, l.previous.period)}: ${F.fmtValue(l.previous.change, s.units)}.` : '');

/** Un valor en una oración, con su periodo; '' si la publicación no lo trae. */
function valor(S, k) {
  const s = S.dash.series[k];
  if (!s) return null;
  const l = s.latest, per = periodo(s, l.period), ev = [`serie:${k}@${l.period}`, `fuente:${s.source}`];
  if (l.stale) {
    return { s, ev, p: html`<p><strong>Dato actual no disponible</strong> para ${s.label}. El último valor válido es ${F.fmtValue(l.value, s.units)} y corresponde a ${per}; supera la vigencia de esta serie, por lo que no representa la condición actual.</p>` };
  }
  const cifra = F.fmtValue(l.value, s.units), frase = EN_PALABRAS[k]?.(l.value, s.units);
  return { s, ev, vale: true, p: html`<p><strong>${s.label}:</strong> ${frase ? html`${frase} (${cifra}, diferencia con lo normal)` : cifra}. Válido para <strong>${per}</strong> (${s.frequency}).${clase(l)}${cambio(s, l)}${semana(S, k, ev)}</p>` };
}
export function seriesAnswer(S, k) {
  const v = valor(S, k);
  if (!v) return out('<p>No sabemos: ese dato no está en esta publicación.</p>');
  return out(html`${v.p}${v.vale ? html`<p class="muted small">${v.s.description}</p>` : ''}`, v.ev);
}

/** Pasados estos días, la semana de la NOAA ya no es la última (el mismo límite que ``format.weekAge``). */
const DIAS_SEMANA = 16;
/** «¿Qué tan caliente está el mar?»: los grados y cuánto más que lo normal, de la última semana medida. */
export function marAnswer(S, now) {
  const w = S.dash.weekly?.nino12?.latest;
  if (!F.isNum(w?.anom)) return seriesAnswer(S, 'nino12_oisst');
  const vieja = F.daysBetween(w.date, new Date(now)) > DIAS_SEMANA;
  return out(html`${vieja ? html`<p><strong>No sabemos cómo está el mar hoy:</strong> la última semana medida ya pasó hace días.</p>` : ''}
    <p>Frente a la costa norte del Perú y Ecuador, el mar ${vieja ? 'estaba' : 'está'} <strong>${calor(w.anom, 'degC', 1)}</strong>${F.isNum(w.sst) ? html`: ${num(w.sst, 'degC', 1)} en promedio` : ''}, en la semana del ${F.fmtDate(w.date)}.</p>
    <p>Es el promedio de una zona muy grande del mar (Niño 1+2). No sabemos la temperatura en una playa o en un puerto.</p>
    <p class="muted small">Medición de la NOAA (OISST). Cómo ha cambiado: <a href="#/costero">El Niño Costero</a>.</p>`, [`semanal:nino12@${w.date}`]);
}

// ---------------------------------------------------------------------------
// Estado oficial
// ---------------------------------------------------------------------------
export function officialAnswer(S, who) {
  const o = S.dash.official?.[who];
  const name = who === 'enfen' ? 'ENFEN' : 'NOAA';
  if (!o?.status) return out(`<p>No sabemos el estado de ${name}: no se pudo leer en esta publicación. Consulte la fuente oficial.</p>`);
  const st = who === 'enfen' ? o.status : `${o.statusEs} (${o.status})`;
  const stale = o.stale ? ' Este estado ya no es vigente: debió publicarse un comunicado más reciente que aún no se pudo leer.' : '';
  return out(html`<p>Estado de ${name}: <strong>${st}</strong>${who === 'enfen' ? `, comunicado N° ${o.number}` : ''}, emitido el ${F.fmtDate(o.issued)}.${o.nextIssue ? ` Próximo: ${F.fmtDate(o.nextIssue)}.` : ''}${stale}</p>`, [`oficial:${who}@${o.issued}`]);
}

const FASE = { nino: 'El Niño Costero', nina: 'La Niña Costera' };
const TERMINO = ['ya+se+fue', 'ya+no', 'termino/terminado', 'ya paso', 'acabo/acabado', 'se+fue'];
const PREGUNTA_SI = [...TERMINO, 'hay', 'estamos', 'seguimos', 'llego', 'sigue', 'activo', 'todavia', 'empezo'];
const DICE_ENFEN = {
  vigilancia: (t, fase) => `Todavía no: el ENFEN vigila si llega ${FASE[fase]}.`,
  alerta(t, fase) {
    const otra = fase === 'nina' ? 'nino' : 'nina';
    if (dice(t, [`${otra}.`]) && !dice(t, [`${fase}.`])) return `El ENFEN declara ${FASE[fase]}, no ${FASE[otra]}.`;
    return dice(t, TERMINO) ? `No, no ha terminado: el ENFEN mantiene la alerta de ${FASE[fase]}.` : `Sí, hay ${FASE[fase]}: el ENFEN mantiene la alerta.`;
  },
};
/** Lo primero que quiere saber quien pregunta si hay El Niño, si ya se fue o si sigue: con lo que declaró el ENFEN, y
 * «no sabemos» si su comunicado ya venció o no se pudo leer. */
function directa(t, S) {
  const e = S.dash.official?.enfen;
  if (!e?.status || e.stale) return 'No sabemos cómo está hoy: no tenemos un comunicado vigente del ENFEN.';
  const [grado, fase] = String(e.statusCode).split('_');
  return FASE[fase] && DICE_ENFEN[grado] ? DICE_ENFEN[grado](t, fase) : '';
}

/** «¿Qué tan fuerte es?»: la magnitud del evento en curso, con la clase del ICEN oficial y hasta qué mes. */
function queTanFuerte(S) {
  const e = enCurso(S);
  return e ? `Es de magnitud ${e.magnitude}, según el ICEN oficial hasta ${F.fmtMonth(e.end)}.` : '';
}
const CUAN = ['que+tan/tanto', 'cuan.', 'fuerte', 'intens', 'grave', 'magnitud'];
function lead(t, S) {
  if (dice(t, PREGUNTA_SI)) return directa(t, S);
  return dice(t, CUAN) ? queTanFuerte(S) : '';
}
export function stateAnswer(t, S) {
  const a = officialAnswer(S, 'enfen'), b = officialAnswer(S, 'noaa'), c = valor(S, 'icen');
  const primero = lead(t, S);
  return out(html`${primero ? html`<p><strong>${primero}</strong></p>` : ''}${crudo(a)}${crudo(b)}${c?.p || ''}<p class="muted small">ENFEN declara para la costa peruana (El Niño Costero) y NOAA para el Pacífico central; pueden no coincidir.</p>`, [...a.evidence, ...b.evidence, ...(c?.ev || [])]);
}

const vencido = (o) => (o.stale ? ' Es del último comunicado que se pudo leer, y ya venció.' : '');
const MAGNITUD = { extraordinaria: 'extraordinaria', muy_fuerte: 'muy fuerte', fuerte: 'fuerte', moderada: 'moderada', debil: 'débil', neutra: 'neutra' };
/** Lo que espera el ENFEN para la costa, en una oración, con lo leído de su comunicado. '' si venció o no se leyó. */
function enUnaFrase(e) {
  const o = (e?.outlook || []).find((x) => x.region === 'nino12' && x.phase === 'calida');
  if (!o?.until || !MAGNITUD[o.magnitude] || e.stale) return '';
  return html`<p>El ENFEN espera que <strong>El Niño Costero siga con magnitud ${MAGNITUD[o.magnitude]} hasta ${F.fmtMonth(o.until)}</strong>${MAGNITUD[o.then] ? ` y que después baje a magnitud ${MAGNITUD[o.then]}` : ''}.</p>`;
}
function esperaEnfen(e) {
  const citas = [e?.summary, ...(e?.outlook || []).map((o) => o.quote)].filter(Boolean);
  if (!citas.length) return html`<p><strong>ENFEN:</strong> no sabemos qué espera, porque no se pudo leer en esta publicación. Vea <a href="https://enfen.imarpe.gob.pe/comunicados/" rel="noopener" target="_blank">sus comunicados</a>.</p>`;
  return html`<p><strong>ENFEN</strong> (comunicado N° ${e.number}, ${F.fmtDate(e.issued)}).${vencido(e)}</p>${sinRepetir(citas).map((c) => html`<blockquote>${c}</blockquote>`)}`;
}
const esperaNoaa = (n) => html`<details class="more"><summary>Lo que espera la NOAA (en inglés)</summary><p>${F.fmtDate(n.issued)}.${vencido(n)} <span lang="en">${n.synopsis}</span></p></details>`;
/** Lo que aún no pasó: las perspectivas oficiales, nunca una propia. La de la NOAA está en inglés y va plegada.
 * ``lluvias``: se preguntó por la lluvia de una temporada, y el comunicado habla sobre todo del mar. */
export function outlookAnswer(S, lluvias = false) {
  const n = S.dash.official?.noaa, e = S.dash.official?.enfen;
  return out(html`${enUnaFrase(e)}${lluvias ? html`<p>${PERU_IMPACTS.warm[1]} El riesgo esperado por lluvias en su distrito está en <a href="#/zona">Mi zona</a>.</p>` : ''}
    <p>El observatorio no hace pronósticos propios. Esto es lo que esperan las instituciones:</p>${esperaEnfen(e)}${n?.synopsis ? esperaNoaa(n) : ''}`,
  [e ? `oficial:enfen@${e.issued}` : '', n ? `oficial:noaa@${n.issued}` : ''].filter(Boolean));
}
/** El resumen del comunicado y la perspectiva repiten una oración: se muestra una vez. */
function sinRepetir(citas) {
  const vistas = new Set();
  return citas.map((c) => c.replace(/\.\s+(?=[A-ZÁÉÍÓÚ])/g, '.\n').split('\n').filter((o) => { const k = palabras(o).slice(0, 12).join(' '); return !vistas.has(k) && vistas.add(k); }).join(' ')).filter(Boolean);
}

const CATS = [['calida_extraordinaria', 'El Niño extraordinario'], ['calida_muy_fuerte', 'El Niño muy fuerte'], ['calida_fuerte', 'El Niño fuerte'], ['calida_moderada', 'El Niño moderado'], ['calida_debil', 'El Niño débil'],
  ['neutro', 'ni El Niño ni La Niña'], ['fria_debil', 'La Niña débil'], ['fria_moderada', 'La Niña moderada'], ['fria_fuerte', 'La Niña fuerte']];
/** Los meses que nombra la frase, del 1 al 12. */
const mesesDichos = (t) => F.MESES.map((m, i) => (dice(t, [`${m}.`, ...(i === 8 ? ['septiembre.'] : [])]) ? i + 1 : 0)).filter(Boolean);
/** Los meses de la tabla por los que se pregunta y los que se pidieron y no están; sin ninguno, los cuatro primeros. */
function mesesPedidos(t, months) {
  const dichos = mesesDichos(t), de = (m) => Number(m.slice(5));
  if (!dichos.length) return { si: months.slice(0, 4), no: [] };
  return { si: months.filter((m) => dichos.includes(de(m))), no: dichos.filter((k) => !months.some((m) => de(m) === k)).map((k) => F.MESES[k - 1]) };
}
const unMes = (tabla, m) => {
  const i = tabla.months.indexOf(m);
  return html`<li><strong>${F.fmtMonth(m)}:</strong> ${CATS.filter(([k]) => tabla.categories[k]?.[i] > 0).map(([k, n]) => `${n}, ${tabla.categories[k][i]} %`).join('; ')}.</li>`;
};
/** Por qué no se pueden dar las probabilidades, o '' si se pueden. */
function sinProbabilidad(S, tabla) {
  if (!tabla) return 'las probabilidades del ENFEN no están en esta publicación';
  return S.dash.official.enfen.stale || S.dash.freshness?.items?.['enfen-probabilities']?.state === 'vencido' ? 'las últimas probabilidades del ENFEN que se leyeron ya vencieron' : '';
}
/** Las probabilidades por mes del informe técnico del ENFEN para la costa, tal como las publica. */
export function probabilityAnswer(t, S) {
  const inf = S.dash.official?.enfen?.informe;
  const tabla = (inf?.probabilities || []).find((x) => x.region === 'nino12');
  const no = sinProbabilidad(S, tabla);
  if (no) return out(`<p>No sabemos: ${no}.</p>`);
  const meses = mesesPedidos(t, tabla.months);
  return out(html`${meses.no.length ? html`<p>No sabemos: para ${meses.no.join(' ni ')} el ENFEN todavía no publica una probabilidad. Su cálculo llega hasta ${F.fmtMonth(tabla.months.at(-1))}.</p>` : ''}
    <p>Lo que calcula el ENFEN para la costa del Perú, mes por mes (informe técnico N° ${inf.number}${inf.dataTo ? `, con datos al ${F.fmtDate(inf.dataTo)}` : ''}):</p>
    <ul>${(meses.si.length ? meses.si : tabla.months.slice(0, 4)).map((m) => unMes(tabla, m))}</ul>
    <p>La tabla completa está en <a href="#/costero">El Niño Costero</a>.</p>`, [`informe:enfen@${inf.number}`]);
}

// ---------------------------------------------------------------------------
// Eventos y daños
// ---------------------------------------------------------------------------
const MIDE = 'El ICEN mide cuánto se calentó el mar, no cuánto daño hubo.';
const fin = (e) => (e.ongoing ? 'en curso' : F.fmtMonth(e.end));
/** Un evento, con lo que falta: el que sigue en curso no «termina» en su último mes con ICEN. */
const evento = (e) => html`<li><strong>${e.name}</strong>, ${F.fmtMonth(e.start)} – ${fin(e)}: ICEN ${e.phase === 'cool' ? 'mínimo' : 'máximo'} ${F.fmtValue(e.peak, 'degC')}, magnitud ${e.magnitude}. ${e.ongoing ? `Son ${e.months} meses con ICEN oficial, hasta ${F.fmtMonth(e.end)}; los meses siguientes aún no lo tienen.` : `Duró ${e.months} meses.`}</li>`;
const eventos = (S) => S.dash.events || [];
const lista = (evs, extra = '') => out(html`<ul>${evs.map(evento)}</ul><p class="muted small">Según el ICEN oficial. ${MIDE}</p>${extra}`, evs.map((e) => `evento:${e.start}`));
const enCurso = (S) => eventos(S).find((e) => e.ongoing);
const enAnio = (S, y) => eventos(S).filter((e) => e.start.slice(0, 4) <= y && y <= e.end.slice(0, 4));

/** El último año con ICEN oficial: de ahí en adelante no se sabe, y la respuesta es la perspectiva. */
export const ultimoAnio = (S) => S.dash.series?.icen?.latest?.period?.slice(0, 4) || eventos(S).at(-1)?.end.slice(0, 4) || '';

/** Dos o más El Niño frente a frente: cuál calentó más el mar. */
function cualMas(evs) {
  const xs = evs.filter((e) => e.phase === 'warm').sort((a, b) => b.peak - a.peak);
  return xs.length > 1 ? html`<p><strong>De estos, el que más calentó el mar es el que empezó en ${F.fmtMonth(xs[0].start)}${xs[0].ongoing ? ', que sigue en curso' : ''}.</strong></p>` : '';
}

/** Lo documentado de los eventos de esos años (``PAST_IMPACTS``). */
const danosDe = (years, S) => PAST_IMPACTS.filter((i) => years.some((y) => y === i.start || enAnio(S, y).some((e) => e.phase === 'warm' && e.start.slice(0, 4) <= i.start && i.start <= e.end.slice(0, 4))));
const danos = (hits) => (hits.length ? html`<ul>${hits.map((i) => html`<li>${i.text} <span class="muted small">Fuente: ${i.source}.</span></li>`)}</ul>` : '');

/** Un año sin evento: antes de 1950 no se sabe; después, el ICEN no registró ninguno. */
const sinEvento = (y, primero) => (y < primero ? `No sabemos qué pasó en ${y}: el ICEN empieza en ${primero}.` : `En ${y} no hay un evento El Niño o La Niña costero registrado, según el ICEN oficial.`);
/** Los eventos de esos años. ``compara``: también el que sigue en curso, y cuál calentó más el mar. ``nino``: se
 * preguntó por El Niño, y los fríos de ese año no van si hubo uno cálido. */
export function yearAnswer(years, S, { compara = false, nino = false } = {}) {
  const primero = eventos(S)[0]?.start.slice(0, 4);
  if (!primero) return out('<p>No sabemos: los eventos pasados no están en esta publicación.</p>');
  const todos = [...new Set([...years.flatMap((y) => enAnio(S, y)), ...eventos(S).filter((e) => compara && e.ongoing)])];
  const calidos = todos.filter((e) => e.phase === 'warm');
  const evs = nino && calidos.length ? calidos : todos;
  const sin = years.filter((y) => !enAnio(S, y).length).map((y) => html`<p>${sinEvento(y, primero)}</p>`);
  const resto = html`${compara ? '' : danos(danosDe(years, S))}<p>Los daños, por lugar: <a href="#/memoria">Memoria de desastres</a>.</p>`;
  if (!evs.length) return out(html`${sin}${resto}`);
  const a = lista(evs, resto);
  return out(html`${cualMas(evs)}${sin}${crudo(a)}`, a.evidence);
}

/** «¿Cuándo empezó?», «¿cuántos meses va?»: el evento en curso. «¿Cuándo fue el último?»: ese y el anterior. */
export function currentEventAnswer(t, S) {
  const cur = enCurso(S);
  const antes = eventos(S).filter((e) => e.phase === 'warm' && !e.ongoing).at(-1);
  if (dice(t, ['ultimo', 'anterior'])) return antes || cur ? lista([cur, antes].filter(Boolean)) : null;
  return cur ? lista([cur]) : null;
}

/** Los El Niño costeros con el mar más caliente (por su ICEN máximo): «¿cuál fue el peor Niño?». */
export function strongestAnswer(S) {
  const top = eventos(S).filter((e) => e.phase === 'warm').sort((a, b) => b.peak - a.peak).slice(0, 3);
  if (!top.length) return null;
  return out(html`<p>Los El Niño costeros más intensos, por su ICEN máximo (cuánto se calentó el mar, no cuánto daño hubo):</p>
    <ol>${top.map((e) => html`<li>${F.fmtMonth(e.start)} – ${fin(e)}: ${F.fmtValue(e.peak, 'degC')} (${e.magnitude}).</li>`)}</ol>
    <p>Los daños de cada uno, por lugar: <a href="#/memoria">Memoria de desastres</a>.</p>`, top.map((e) => `evento:${e.start}`));
}

/** «¿Cuántos muertos hubo en 2017?»: lo documentado de ese evento, con su fuente. Sin año, lo de todos los El Niño; y si
 * tampoco se nombra El Niño («¿cuántos muertos hay?»), que no se sabe. */
export function damageAnswer(years, S, esNino) {
  if (!years.length && !esNino) return out(html`<p>No sabemos cuántos: este sitio no lleva la cuenta de los daños de hoy. La publican el <a href="https://www.gob.pe/indeci" rel="noopener" target="_blank">INDECI</a> y su municipalidad.</p><p>Los de otros años, por lugar, están en <a href="#/memoria">Memoria de desastres</a>.</p>`);
  const hits = years.length ? danosDe(years, S) : PAST_IMPACTS;
  const memoria = html`<p>Los registros por lugar y por año están en <a href="#/memoria">Memoria de desastres</a>.</p>`;
  if (!hits.length) return out(html`<p>No sabemos cuántos daños hubo en ${years.join(' ni en ')}: este sitio no tiene una cifra revisada de todo el país.</p>${memoria}`);
  return out(html`${danos(hits)}${memoria}`, hits.map((i) => `impactos:${i.start}`));
}

export const effectsAnswer = () => out(html`<p>Lo que suele traer El Niño al Perú (cada evento es distinto):</p><ul>${PERU_IMPACTS.warm.map((x) => html`<li>${x}</li>`)}</ul><p class="muted small">${PERU_IMPACTS.source}</p>`, ['efectos']);

// ---------------------------------------------------------------------------
// Definiciones
// ---------------------------------------------------------------------------
/** Cómo se nombra cada término del glosario cuando no se escribe entero. */
const NOMBRES = { 'Regiones Niño': ['nino 3', 'nino 4', 'nino 1 2', 'nino 12', 'nino 34', 'rejion nino'], TSM: ['tsm.', 'temperatura superficial'], 'Contenido de calor': ['contenido calor'], 'Ondas Kelvin': ['onda kelvin'], 'Vientos alisios': ['alisio'],
  Huaico: ['huaico'], 'Señal operativa del equipo GRD': ['grd.', 'senal operativa', 'semaforo'], 'El Niño Costero': ['nino costero', 'fenomeno costero'], Termoclina: ['~termoclina', 'd20.', 'isoterma'] };
const nombra = (t, term) => dice(t, NOMBRES[term] || [palabras(term).map((w) => `${w}.`).join(' ')]);
/** El Niño y La Niña a secas: se explican juntos, como el ciclo del que son parte. */
export const terminos = (t) => GLOSSARY.map(([term]) => term).filter((term) => nombra(t, term));
const defs = (terms) => out(html`${GLOSSARY.filter(([term]) => terms.includes(term)).map(([term, d]) => html`<p><strong>${term}:</strong> ${d}</p>`)}`, ['glosario']);

export function definitionAnswer(t, S, esNino) {
  const hits = terminos(t);
  if (hits.length) return defs(hits);
  return esNino ? defs(['ENSO', 'El Niño Costero']) : null;
}

/** «¿Qué diferencia hay entre X e Y?»: las dos definiciones, y cómo se relacionan El Niño Costero y el global. */
export function differenceAnswer(t, S, esNino) {
  if (!esNino) { const hits = terminos(t); return hits.length ? defs(hits) : null; }
  if (dice(t, ['nina.'])) return out(html`<p><strong>El Niño:</strong> el mar se calienta más que lo normal. <strong>La Niña:</strong> el mar se enfría más que lo normal.</p>${crudo(defs(['ENSO']))}`, ['glosario']);
  return out(html`${crudo(defs(['El Niño Costero']))}<p><strong>El Niño global:</strong> el mar se calienta en el centro del Pacífico (región Niño 3.4). Lo declara la NOAA.</p>
    <p>Pueden ocurrir juntos o por separado: en 2017 hubo El Niño Costero sin El Niño en el centro del Pacífico.</p>`, ['glosario']);
}
