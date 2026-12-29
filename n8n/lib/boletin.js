// Boletín de eventos El Niño por correo: decide si se manda, a quién y con qué.
//
// El boletín lo arma la actualización diaria (python/enso/boletin.py → data/boletin.json): cada edición nueva trae
// sus cambios y la regla de cada uno («inmediata» o «resumen»), y ``recent`` guarda los de las últimas ediciones. Este
// código solo compara con la última edición que este n8n ya mandó (``lastEdition``, en los datos estáticos del flujo)
// y junta los cambios de todas las ediciones nuevas, así no se pierde ninguno aunque salgan dos entre dos revisiones
// ni se repite uno ya enviado.
//
//   - Algún cambio «inmediata» (aviso rojo o naranja nuevo, un departamento que sube a naranja o rojo, otro estado
//     del ENFEN, un aviso importante cancelado): se manda ya.
//   - Solo cambios «resumen»: se manda en la hora del resumen diario (``digestHour``, hora de Lima), una vez al día.
//   - Sin ediciones nuevas: nada.
//   - Primera vez (sin estado): el boletín completo, como «primer boletín».
//   - Suscripción nueva (que este flujo no conoce): el boletín completo en la revisión siguiente, a cualquier hora, como
//     «bienvenida»; desde ahí, solo los cambios posteriores, según la frecuencia que eligió.
//   - Frecuencia «diario» o «semanal»: un resumen al día o a la semana (el lunes) a la hora del resumen, con su propio
//     puntero; en las demás revisiones de cada hora esas suscripciones no reciben nada.
//   - Cada resumen (el diario de los menores, la vía diaria y la semanal) se revisa una vez por período a su hora: si
//     a esa hora no hay nada nuevo, el período queda revisado y lo que llegue después va en el resumen siguiente (antes,
//     una edición de las 15:00 salía en un «resumen» a las 15:00, y la semanal, el martes si el lunes no hubo nada).
//   - Envío parcial (bandeja de salida): cada correo lleva un id (vía, destinatario y fecha de la edición). Si Gmail manda unos y
//     falla otros, «Guardar estado» anota los que salieron (``outbox``) sin mover los punteros, y la hora siguiente
//     solo se reintentan los que faltan; tras MAX_TRIES revisiones fallidas, el correo se da por perdido (``dead``) y
//     los punteros avanzan, para que un destinatario que no acepta correos no detenga a los demás.
//   - Numeración reiniciada (la actualización no pudo leer el boletín anterior y volvió a la N° 1): una edición con
//     número menor o igual al último enviado pero de fecha posterior (``editionAt``) es de una serie nueva y se
//     manda completa, en vez de darla por enviada. Si el sitio volvió a una publicación anterior y siguió desde ahí
//     (docs/operaciones.md, «Volver a una publicación anterior»), los números también retroceden, pero ``recent`` todavía
//     trae ediciones ya enviadas: se sigue desde la última de ellas, sin mandar el boletín completo a todos. Por eso la
//     bienvenida de cada suscripción se guarda con la fecha de su edición: con el número, quien se suscribió en la
//     publicación retirada se quedaba sin el aviso rojo de la edición nueva que repite ese número.
//   - Corrección (``corrections``, python/enso/correcciones.py): un aviso que ya se mandó estaba mal. Un correo propio, una
//     vez, a quien recibió una edición equivocada, con cualquier frecuencia y a cualquier hora. Una por aviso, con una fila por
//     departamento: si después cambia una fila, se le escribe otra vez solo a quien sigue ese departamento.

/** Direcciones de una lista separada por comas, punto y coma o espacios, sin repetidas (en minúsculas). */
function parseRecipients(text) {
  const seen = new Set();
  const out = [];
  for (const raw of String(text || '').split(/[\s,;]+/)) {
    const a = raw.trim().toLowerCase();
    if (/^[^@\s<>"]+@[^@\s<>"]+\.[a-z]{2,}$/.test(a) && !seen.has(a)) { seen.add(a); out.push(a); }
  }
  return out;
}

/** Hora, día y semana en Lima (UTC−5, sin horario de verano). ``week``: la fecha del lunes de esa semana. */
function limaClock(now) {
  const d = new Date(now - 5 * 3600000);
  const monday = new Date(d.getTime() - ((d.getUTCDay() + 6) % 7) * 86400000);
  return { hour: d.getUTCHours(), day: d.toISOString().slice(0, 10), week: monday.toISOString().slice(0, 10) };
}

const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

/**
 * Por dónde va una vía: {last, restarted}. ``ed`` y ``at``: la última edición que mandó y su fecha. Si los números no
 * crecieron desde entonces, o la numeración volvió a empezar (0: el boletín completo), o el sitio volvió a una publicación
 * anterior: ahí ``recent`` trae ediciones de fecha ya enviada, y se sigue desde la última de ellas.
 */
function pointer(doc, ed, at) {
  const n = Number(ed) || 0, sentAt = Date.parse(at || '');
  const rows = editionRows(doc);
  const old = rows.filter((r) => Date.parse(r.at) <= sentAt);
  const renumbered = rows.some((r) => Number(r.edition) <= n && Date.parse(r.at) > sentAt);
  if (!renumbered) return { last: n, restarted: false };
  return { last: Math.max(0, ...old.map((r) => Number(r.edition) || 0)), restarted: !old.length };
}

const listOf = (v) => (Array.isArray(v) ? v : []);

const editionRows = (doc) => [...listOf(doc.recent), { edition: doc.edition, at: doc.editionAt }];

/** {suscripción: fecha de la edición de su bienvenida, en milisegundos}. Hasta el 25 de diciembre de 2026 se guardaba el
 * número: se busca su fecha y, si el sitio volvió a una publicación anterior, no puede ser posterior a la última que sigue
 * valiendo (``last``). Una que ya no está en ``recent`` cuenta como 0: todo es posterior, y es mejor repetir que callar. */
function welcomeDates(doc, st, last) {
  const at = new Map(editionRows(doc).map((r) => [Number(r.edition), Date.parse(r.at)]));
  const cap = last < Number(st.lastEdition) ? last : Infinity;
  const date = (v) => (typeof v === 'number' ? at.get(Math.min(v, cap)) : Date.parse(v)) || 0;
  return Object.fromEntries(Object.entries(st.welcomed || {}).map(([k, v]) => [k, date(v)]));
}

/** Los cambios de las ediciones posteriores a ``lastEdition``, de la más vieja a la más nueva. Los marcados «correccion» no
 * van en estos correos: la corrección tiene el suyo, y lo que estaba mal no se anuncia como nuevo a quien no lo recibió. ``since``: la
 * bienvenida de una persona; el cambio neto se cuenta desde ella, porque lo de antes ya venía en ese boletín. */
function pendingChanges(doc, lastEdition, since) {
  const segments = Object.fromEntries(listOf(doc.segments).map((s) => [s.code, { ...s, lost: lostIn(doc, s.code), unread: unconfirmedIn(doc, s.code) }]));
  const read = (r) => Date.parse(r.at) <= since;
  const after = listOf(doc.recent).filter((r) => Number(r.edition) > lastEdition).sort((a, b) => a.edition - b.edition);
  const eds = after.filter((r) => !read(r));
  // Si n8n estuvo apagado más de lo que guarda ``recent``, se avisa: faltan ediciones de por medio. Las que ya leyó no faltan.
  const gap = eds.length > 0 && lastEdition > 0 && Number(after[0].edition) > lastEdition + 1 && !read(after[0]);
  const all = eds.flatMap((r) => listOf(r.changes).map((c) => ({ ...c, edition: r.edition, at: r.at })));
  const changes = all.flatMap((c) => [...movesIn(c, segments), ...(c.tier === 'correccion' ? [] : [c])]);
  return { editions: eds.map((r) => r.edition), changes: consolidate(changes, segments, correctedIn(all)).map((c) => stillThere(doc, c)), gap };
}

/** La frase de un aviso que salió, si hoy nadie pudo volver a leerlo. Con otro más alto en ese departamento no hay ninguna baja que lo diga. */
const stillThere = (doc, c) => (!isEnd(c) && listOf(doc.unconfirmed).some((a) => a.key === c.key)
  ? { ...c, text: `${c.text} Después no se pudo confirmar si sigue.` } : c);

/** {departamento: la primera edición con una corrección cuyo correo habló de él}. */
const correctedIn = (changes) => Object.fromEntries(changes.filter((c) => c.rule === 'correccion')
  .flatMap((c) => (c.table || c.deps).map((d) => [d, Number(c.edition)])).reverse());

/** Los cambios de las ediciones posteriores a ``last``. Si el sitio volvió a una publicación anterior y siguió desde ahí (``backAt``) después
 * del último correo de esa vía (``at``), se cuentan desde esa y no desde lo último que alguien leyó: quien recibió «baja de rojo a naranja»,
 * o una corrección, se quedaba con eso con el sitio otra vez en rojo. Entonces se dicen también los niveles de ahora. */
function newsSince(doc, { last, at }, backAt, { since, deps = [] } = {}) {
  const p = pendingChanges(doc, last, since);
  const back = Math.max(Date.parse(at) || 0, since || 0) < Date.parse(backAt);
  return back ? { ...p, changes: [...levelsNow(doc, deps), ...p.changes] } : p;
}

/** El nivel más alto que nadie pudo volver a leer en un departamento (``unconfirmed``), o -1. */
const unconfirmedIn = (doc, dep) => Math.max(-1, ...listOf(doc.unconfirmed).filter((a) => listOf(a.deps).includes(dep)).map((a) => Number(a.rank)));

/** Hasta qué nivel puede seguir allí un aviso que alguna edición no pudo confirmar. Si hoy falta leer una fuente, cualquiera: uno de hace
 * más de una semana sale de la lista del sitio sin que nadie haya visto que terminó. */
function lostIn(doc, dep) {
  const allRead = Array.isArray(doc.unconfirmed) && !listOf(doc.sources?.failed).length;
  return allRead ? unconfirmedIn(doc, dep) : Infinity;
}

/** Cuándo volvió el sitio a una publicación anterior y siguió desde ahí. ``st.seenAt``: la edición más nueva que vio el flujo; si ya no está
 * entre las del sitio, se retiró. */
function backSince(doc, st) {
  const seen = Date.parse(st.seenAt), dates = editionRows(doc).map((r) => Date.parse(r.at));
  const gone = seen > Math.min(...dates) && seen < Date.parse(doc.editionAt) && !dates.includes(seen);
  return gone ? doc.editionAt : st.backAt;
}
/** Lo que se anota para ``backSince``, también si la revisión no terminó. */
const seenNow = (doc, st) => ({ seenAt: Date.parse(st.seenAt) > Date.parse(doc.editionAt) ? st.seenAt : doc.editionAt, backAt: backSince(doc, st) });

/** Los departamentos en naranja o rojo, hoy o en los próximos días, de los que sigue esa persona (``deps``; vacío, todos), con los rojos
 * primero. Lo que aún no empieza va con su fecha: «Piura: amarillo; llega a rojo desde mié 11 nov, 00:00». Quien leyó «Cancelado» en la
 * edición retirada no tiene otro correo que se lo diga hasta que empiece. Y lo que nadie pudo volver a leer se dice también. */
function levelsNow(doc, deps) {
  const mine = doc.segments.filter((s) => !deps.length || deps.includes(s.code)).map((s) => ({ ...s, top: Math.max(s.rank, s.rankLater || 0), lost: unconfirmedIn(doc, s.code) }));
  const high = mine.filter((s) => s.top >= 2), unread = mine.filter((s) => s.lost >= 2 && s.lost > (s.now === false ? -1 : s.rank));
  const ahead = (s) => s.now === false || s.rankLater > 0;
  const today = together(high.filter((s) => !ahead(s)), (s) => LEVEL_WORD[s.rank]).map(([word, names]) => `${word} en ${joinEs(names)}`).join('; ');
  const lost = together(unread, (s) => `: no se pudo confirmar si sigue su aviso ${LEVEL_WORD[s.lost]}`);
  const later = together(high.filter(ahead), (s) => `${s.now === false ? '' : `: ${LEVEL_WORD[s.rank]};`} ${comingText(s, s.rank)}`);
  const lines = [...lost, ...later].map(([text, names]) => `${joinEs(names)}${names.length > 1 ? text.replace(/(^|; )( ?)llega /, '$1$2llegan ') : text}`);
  const text = ['El sitio volvió a una publicación anterior', ...(today ? [`Niveles de ahora: ${today}`] : []), ...lines].join('. ');
  const all = [...high, ...unread];
  return all.length ? [{ rule: 'niveles', tier: 'inmediata', deps: [...new Set(all.map((s) => s.code))], text: `${text}.` }] : [];
}

/** [[lo que dice ``say``, [los departamentos de los que lo dice]]], los de más nivel primero. */
function together(segments, say) {
  const by = new Map();
  for (const s of [...segments].sort((a, b) => Math.max(b.top, b.lost) - Math.max(a.top, a.lost))) by.set(say(s), [...(by.get(say(s)) || []), s.name]);
  return [...by];
}

/** Los cambios de departamento que van dentro de la frase de un aviso («Nuevo aviso rojo… (sube a rojo: Piura)»), con esa frase en
 * ``within``. Sin ellos, el cambio neto de Piura empezaba después de esa subida. */
function movesIn(c, segments) {
  const doubt = (dep) => listOf(c.falls).find((d) => d.dep === dep)?.doubt;
  return Object.entries(c.moves || {}).filter(([dep]) => segments[dep]).map(([dep, [from, rank]]) => (
    { rule: `departamento-${rank > from ? 'sube' : 'baja'}`, dep, deps: [dep], from, rank, doubt: doubt(dep), within: c, edition: c.edition, at: c.at }));
}

/** Las frases de un aviso que terminó. La de uno reemplazado va siempre en el resumen: el aviso nuevo tiene la suya. */
const ENDS = ['aviso-cancelado', 'aviso-reemplazado'];
const isEnd = (c) => ENDS.includes(c?.rule);

/** Junta dos frases del motivo, sin espacio de más si una falta. */
const addReason = (r, t) => (t ? (r ? `${r} ${t}` : t) : r);

const LEVEL_WORD = { 3: 'rojo', 2: 'naranja', 1: 'amarillo', 0: 'sin nivel', '-1': 'sin avisos' };

/** « Sin confirmar: el nivel rojo de Tumbes…», de un cambio con una corrección en duda (python/enso/correcciones.py). */
const doubtMark = (c) => c.doubt || '';

/** Lo que va después de la frase del nivel, si se escribe de nuevo: por qué bajó (``why``, « El pronóstico que regía hasta… le daba
 * rojo.»), que solo la edición sabe, y la duda. */
const afterLevel = (c) => (c.why ? ` ${c.why}` : '') + doubtMark(c);

/** El nivel más alto que le dan a un departamento (``name``) las frases de avisos que van en el correo (``lines``). La de uno cancelado no
 * trae nivel. «Nuevo aviso rojo: lluvias en Tumbes» nombra solo los lugares de ese nivel: del naranja de Piura no dice nada, salvo en
 * «(sube a naranja: Piura)». */
function announcedIn(lines, dep, name) {
  const rank = (c) => Number(c.depRanks?.[dep] ?? c.rank ?? 0);
  const here = lines.filter((c) => (c.deps || []).includes(dep) && (rank(c) === Number(c.rank ?? 0) || String(c.text).includes(name)));
  return Math.max(-1, ...here.map(rank));
}

/** De qué nivel parte un departamento que ahora está en ``to``: el de antes de sus frases ``g`` o, si el correo anuncia un aviso
 * más alto que ya terminó allí, ese. Sin esto, el correo decía «nuevo aviso rojo en Tumbes» y callaba que ya había bajado. Una baja
 * parte del nivel del que alguna edición dijo que bajó: si ninguna lo dijo, solo se arregló un error nuestro. */
function startsFrom(g, to, announced) {
  const first = Number(g[0].from);
  const fell = Math.max(-1, ...g.filter((c) => c.rule === 'departamento-baja').map((c) => Number(c.from)));
  if (fell > Math.max(first, to) && announced >= fell) return fell;
  return to < first ? Math.max(to, Math.min(first, fell)) : first;
}

/** «A, B y C»; con ``limit``, «A, B, C y 5 más». «e» ante el sonido i. Como ``join_es`` de python/enso/boletin.py: pasan los mismos casos
 * (python/tests/fixtures/listas.json). */
function joinEs(list, limit = Infinity) {
  const xs = list.filter(Boolean), last = xs[xs.length - 1] || '';
  if (xs.length > limit + 1) return `${xs.slice(0, limit).join(', ')} y ${xs.length - limit} más`;
  return xs.length > 1 ? `${xs.slice(0, -1).join(', ')} ${/^(i|í|hi(?!e))/i.test(last) ? 'e' : 'y'} ${last}` : last;
}

const comingText = (segment, to) => segment.coming || `llega a ${String(segment.labelLater || LEVEL_WORD[to]).toLowerCase()} en los próximos días`;

/** «Tumbes sube de amarillo a rojo: lluvias», «Tumbes: amarillo; llega a rojo desde mié 11 nov, 00:00» si baja y después vuelve a subir, o
 * «Tumbes llega a rojo desde…» si aún no empieza: como ``_dep_change`` de python/enso/boletin.py, con el departamento como está en este
 * boletín. */
function levelSentence(segment, name, from, to) {
  // Con ``told``, el nivel es uno que ya se dijo: rige, aunque la página diga que hoy no hay nada.
  const coming = comingText(segment, to), ahead = segment.now === false && segment.told === undefined;
  if (to < from && ahead && to > 0) return aheadSentence(segment, name, coming);
  if (to < from) return segment.rankLater ? `${name}: ${LEVEL_WORD[to]}; ${coming}` : `${name} baja de ${LEVEL_WORD[from]} a ${LEVEL_WORD[to]}`;
  const why = segment.hazards?.length ? `: ${joinEs(segment.hazards, 3)}` : '';
  return `${name} ${ahead ? coming : `sube de ${LEVEL_WORD[from]} a ${LEVEL_WORD[to]}`}${why}`;
}

/** Un departamento donde lo leído no da nada hoy y sí otro día. «Sin avisos hoy» se dice solo si se leyó todo: si falta una fuente (``lost``), se
 * dice lo que viene; si hay un aviso que nadie pudo volver a leer, también eso. */
function aheadSentence({ unread = -1, lost = -1 }, name, coming) {
  if (unread >= 0) return `${name}: no se pudo confirmar si sigue su aviso ${LEVEL_WORD[unread]}; ${coming}`;
  return lost === Infinity ? `${name} ${coming}` : `${name}: sin avisos hoy; ${coming}`;
}

/** El cambio neto dicho de nuevo, con el porqué y la duda que llevaba la última frase. */
function netSentence(last, segment, from, to) {
  const up = to > from, name = segment.name || String(last.text).split(/[ :]/)[0];
  // El enlace es al aviso que dio el nivel de esa edición: con otro nivel, o si al final bajó, lo explicaría un aviso que no es.
  const said = up && to === Number(last.rank) ? last : withoutLink(last);
  return { ...said, from, rank: to, rule: up ? 'departamento-sube' : 'departamento-baja', tier: up && to >= 2 ? 'inmediata' : 'resumen',
    text: `${levelSentence(segment, name, from, to)}.${afterLevel(last)}` };
}

const withoutLink = ({ url, ...rest }) => rest;

/** Una subida no enlaza un aviso que el mismo correo da por cancelado: si el nivel sigue, es por otro. */
const linkInForce = (net, ended) => ([...ended.keys()].some((c) => listOf(net?.events).includes(c.key)) ? withoutLink(net) : net);

/**
 * El cambio neto de un departamento entre dos correos, o null si no hay nada que contar. ``segment``: cómo está ahora, que puede no ser
 * lo que dice su última frase. Si un aviso nuevo lo volvió a subir, lo cuenta la línea del aviso, y «baja de rojo a amarillo» sería
 * falso con el departamento otra vez en rojo; si lo que lo subió fue un error nuestro, la baja está en la corrección.
 * ``lines``: las frases de avisos que van en el correo. ``told``: el último nivel que dio el boletín, si terminó un pronóstico y aún no sale
 * el siguiente; la página ya muestra menos, y nadie dijo que bajara.
 */
function netChange(g, segment, lines) {
  const last = lastOf(g);
  const to = Number(segment?.told ?? segment?.rank ?? last.rank), announced = announcedIn(lines, last.dep, segment?.name);
  const from = startsFrom(g, to, announced), lost = unreadAfter(g, segment);
  return lost > to ? unreadSentence(last, segment || {}, { from: Math.max(from, lost), to, lost }) : readChange(g, segment, lines, from, to);
}

/** El de un departamento con todos sus avisos leídos. */
function readChange(g, segment, lines, from, to) {
  const last = lastOf(g);
  if (from === to || to > Math.max(from, Number(last.rank)) || saidInside(g, segment, { from, to, lines })) return null;
  return to === Number(last.rank) && holds(g, segment, to > from) ? last : netSentence(last, segment || {}, from, to);
}

/** El nivel de un aviso que alguna de esas ediciones no pudo volver a leer, y que ninguna leyó después, o -1. Que otro aviso haya subido el
 * departamento, o que otro haya terminado, no dice nada de ese. */
function unreadAfter(g, segment) {
  const lost = g.map((c, i) => (g.slice(i + 1).some((x) => Number(x.rank) >= unreadIn(c)) ? -1 : unreadIn(c)));
  return Math.max(stillUnread(g, segment), Math.min(Math.max(-1, ...lost), segment?.lost ?? Infinity));
}

/** El que nadie puede leer hoy, si el departamento estaba al menos en ese nivel en el último correo. Ninguna edición lo dijo si ese día lo
 * tapaba un nivel más alto que resultó un error. */
const stillUnread = (g, segment) => (Number(g[0].from) >= segment?.unread ? segment.unread : -1);

/** El de una edición. Nunca más que el nivel que se dijo ahí. Hasta el 28 de diciembre de 2026 se guardaba ``true``. */
const unreadIn = (c) => (c.unread === undefined ? -1 : c.unread === true ? Number(c.from) : Math.min(Number(c.unread), Number(c.from)));

/** «Piura: estaba en rojo y no se pudo confirmar si el aviso sigue», con el departamento como está ahora: como ``_unread_change`` de
 * python/enso/boletin.py. */
function unreadSentence(last, segment, { from, to, lost }) {
  const name = segment.name || String(last.text).split(/[ :]/)[0];
  const what = lost >= from ? `${name}: estaba en ${LEVEL_WORD[from]} y no se pudo confirmar si el aviso sigue` :
    `${name} estaba en ${LEVEL_WORD[from]}, y no se pudo confirmar si sigue su aviso ${LEVEL_WORD[lost]}`;
  const starts = segment.now === false && segment.told === undefined ? String(segment.coming || '').match(/ (desde .+)$/) : null;
  const read = to >= 0 ? ` Con lo que sí se leyó, ${LEVEL_WORD[to]}${starts ? ` ${starts[1]}` : ''}.` : '';
  const later = segment.rankLater ? ` En los próximos días, ${LEVEL_WORD[segment.rankLater]}.` : '';
  return { ...withoutLink(last), from, rank: to, unread: lost, rule: 'departamento-baja', tier: 'resumen', text: `${what}.${read}${later}${afterLevel(last)}` };
}

/** El cambio neto, o la subida que siguió a una corrección (``corrected``: la primera edición que corrigió ese departamento): su correo
 * decía el nivel de ese día. De rojo a amarillo y otra vez a rojo no es un cambio neto, pero quien recibió la corrección leyó
 * «Piura, amarillo». No se sabe quién la recibió ni en cuál de las ediciones siguientes: se cuenta desde el nivel más bajo que tuvo desde
 * entonces. */
function sinceLastMail(g, segment, lines, corrected) {
  const up = (net) => net?.rule === 'departamento-sube';
  const all = netChange(g, segment, lines);
  const cuts = [corrected, ...g.map((c) => Number(c.edition)).filter((n) => n > corrected)];
  const rises = cuts.map((n) => g.filter((c) => Number(c.edition) > n)).filter((later) => later.length).map((later) => netChange(later, segment, lines)).filter(up);
  const rise = rises.sort((a, b) => a.from - b.from)[0];
  // Lo que nadie pudo confirmar ya trae el nivel de ahora: si para quien leyó la corrección es una subida, solo cambia a quién le llega.
  return rise && all?.unread !== undefined ? { ...all, tier: rise.tier } : rise || all;
}

/** La línea de un aviso que terminó, con los departamentos que bajaron por eso y siguen más abajo (``falls``, cambios netos): su nivel de
 * ahora, que en un correo que sale tarde puede ser otro, y a cuál vuelve a subir. Como ``with_falls`` de python/enso/boletin.py. */
function endLine(c, falls, segments) {
  if (!c.base) return c;
  const tail = falls.map((d) => {
    const s = segments[d.dep];
    if (s.now === false && s.told === undefined && d.rank > 0) return aheadSentence(s, s.name, comingText(s, d.rank));
    return `${s.name} baja a ${LEVEL_WORD[d.rank]}${s.rankLater ? ` y ${comingText(s, d.rank)}` : ''}`;
  }).join('; ');
  return { ...c, text: (tail ? `${c.base.replace(/\.$/, '')} (${tail}).` : c.base) + falls.map(doubtMark).join('') };
}

/** ¿Ya lo dice la frase de un aviso que va en el correo? Una corregida se escribió de nuevo, sin «(sube a rojo: Piura)». La de uno que
 * terminó se completa después (``endLine``). «(sube a naranja: Piura)» no dice que el rojo que esa persona leyó ya no está. Una subida a
 * naranja o rojo no se da por dicha en una frase que solo va en el resumen: a quien
 * pidió solo los cambios importantes no le llega. */
function saidInside(g, segment, { from, to, lines }) {
  const last = lastOf(g);
  const written = (to > from || isEnd(last.within)) && lines.includes(last.within) && !last.within.corrected && !last.within.base;
  const heard = lines.filter((c) => to < 2 || c.tier === 'inmediata');
  return written || (to > from && announcedIn(heard, last.dep, segment?.name) >= to && g.some((c) => c.within && c.rank >= to));
}

/** ¿Vale la última frase tal como se escribió? Lo que anunciaba para después («llega a rojo desde…») pudo empezar, cancelarse, corregirse o
 * cambiar de día. Lo que no se pudo confirmar (``unread``) llega aquí cuando ya se leyó. */
function holds(g, segment, up) {
  const last = lastOf(g);
  if (last.within || last.unread !== undefined) return false;
  if (up && last.ahead) return !segment || stillComing(last, segment);
  return g.length === 1 && (up || (!last.ahead && !segment?.rankLater));
}

const stillComing = (last, segment) => segment.now === false && String(last.text).includes(segment.coming || '');

/**
 * Los cambios de varias ediciones, sin lo que se repite ni lo que se deshizo antes de mandarlos: un departamento que
 * subió y volvió a su nivel, un aviso que salió y se canceló, el ENFEN que cambió y volvió, dos comunicados seguidos
 * (cuenta el último). Lo que queda dice el cambio neto desde el último correo. Los cambios de ediciones viejas, sin
 * ``key``/``from``, pasan como están (sin repetir el mismo texto). ``corrected``: {departamento: la primera edición que lo corrigió}.
 */
function consolidate(changes, segments = {}, corrected = {}) {
  const groups = new Map();
  changes.forEach((c, i) => {
    const k = groupKey(c, i);
    groups.set(k, [...(groups.get(k) || []), c]);
  });
  const all = [...groups.values()].filter((g) => !passed(g));
  const lines = all.map(lastOf).filter(isLine);
  const falls = new Map(lines.filter(isEnd).map((c) => [c, []]));
  const place = (g) => {
    const { dep, within } = lastOf(g);
    const net = linkInForce(sinceLastMail(g, segments[dep], lines, corrected[dep] ?? Infinity), falls);
    const end = net?.rule === 'departamento-baja' && net.unread === undefined && within?.base ? falls.get(within) : null;
    end?.push(net);
    return end ? null : net;
  };
  const net = (g) => (isPlace(g[0]) ? place(g) : isLine(g[0]) ? avisoLine(g) : STATUS[g[0].rule] ? statusChange(g) : sameText(g));
  const out = all.map(net).filter(Boolean).map((c) => (falls.has(c) ? endLine(c, falls.get(c), segments) : c));
  // Con un cambio de estado del ENFEN, el comunicado que lo trae ya está dicho.
  return byWeight(out.some((c) => c.rule === 'enfen-estado') ? out.filter((c) => c.rule !== 'enfen-comunicado') : out);
}

const lastOf = (g) => g[g.length - 1];
const isPlace = (c) => /^departamento-/.test(c.rule) && Boolean(c.dep) && c.from !== undefined;
const isLine = (c) => /^aviso-/.test(c.rule) && Boolean(c.key);
/** Los cambios de estado: del que había en el último correo al de ahora. */
const STATUS = {
  'enfen-estado': (from, to) => `El ENFEN cambió su estado: de «${from}» a «${to}».`,
  'noaa-estado': (from, to) => `La NOAA pasó de «${from}» a «${to}».`,
};

/** Los cambios que hablan de lo mismo, que se cuentan juntos. */
function groupKey(c, i) {
  if (c.rule === 'inicial') return `i${i}`;
  if (isPlace(c)) return `dep:${c.dep}`;
  if (isLine(c)) return `aviso:${c.key}`;
  const alone = (STATUS[c.rule] && c.from !== undefined) || c.rule === 'enfen-comunicado' || c.rule === 'escenario-nuevo';
  return alone ? c.rule : `t:${c.text}`;
}

/** Un aviso que salió y terminó entre dos correos no se cuenta. Uno que terminó y volvió, sí: quien recibió en medio una corrección leyó en
 * ella que ya no regía. Y si volvió y terminó de nuevo, también: quien pidió solo los cambios importantes pudo no saber de la primera vez,
 * porque un aviso reemplazado va en el resumen. */
const passed = (g) => g[0].rule === 'aviso-nuevo' && !g[0].again && isEnd(lastOf(g));

/** Una frase que se repite va una vez, para todos los departamentos a los que alguna edición se la dijo. Una sin ``deps`` es para todos. */
function sameText(g) {
  return { ...lastOf(g), deps: g.every((c) => listOf(c.deps).length) ? [...new Set(g.flatMap((c) => c.deps))] : [] };
}

function statusChange(g) {
  const last = lastOf(g), [{ from }] = g;
  if (g.length === 1) return last;
  return from === last.to ? null : { ...last, from, text: STATUS[last.rule](from, last.to) };
}

/** La última frase de un aviso. Si cambió entre dos correos y sigue, es importante si alguna de sus frases lo fue; y si salió, se canceló y
 * volvió, para quien lo lee es nuevo. */
function avisoLine(g) {
  const last = lastOf(g);
  if (isEnd(last)) return last;
  const urgent = g.some((c) => !isEnd(c) && c.tier === 'inmediata');
  const fresh = last.again && g[0].rule === 'aviso-nuevo' && !g[0].again;
  return { ...last, tier: urgent ? 'inmediata' : last.tier, text: fresh ? last.text.replace('Vuelve a regir el aviso', 'Nuevo aviso') : last.text };
}

/** Primero lo importante y, dentro de eso, el nivel más alto. Lo que pasó mientras faltaba un pronóstico va al final y en el orden en que pasó:
 * por nivel, «pasó de naranja a amarillo» podía salir antes que «pasó de amarillo a naranja», que fue primero. */
function byWeight(changes) {
  const rank = { inmediata: 0, resumen: 1 }, level = (c) => (c.rule === 'pronostico-falta' ? -9 : c.rank || 0);
  return [...changes].sort((a, b) => (rank[a.tier] ?? 2) - (rank[b.tier] ?? 2) || level(b) - level(a));
}

/** El enlace de un cambio a lo que publicó la institución (``_official_link``, boletin.py), o ''. */
const official = (c) => (/^https?:\/\/[^\s<>"']+$/i.test(c.url || '') ? c.url : '');

/** Bloque «Qué cambió» del correo, con los cambios de todas las ediciones nuevas. */
function changesHtml(changes, gap) {
  const list = changes.filter((c) => c.rule !== 'inicial');
  if (!list.length && !gap) return '';
  // «Importante» solo distingue algo cuando hay de los dos tipos; si todos lo son, ya lo dice el asunto.
  const mixed = list.some((c) => c.tier === 'inmediata') && list.some((c) => c.tier !== 'inmediata');
  const tag = (c) => (mixed && c.tier === 'inmediata' ? '<strong class="tx" style="color:#a3141f">Importante:</strong> ' : '');
  const link = (c) => (official(c) ? ` <a href="${esc(official(c))}" style="color:#0b4f71">Fuente oficial</a>` : '');
  const items = list.slice(0, 12).map((c) => `<li style="margin:0 0 4px">${tag(c)}${esc(c.text)}${link(c)}</li>`).join('');
  // Con las clases de la hoja del correo (email_html, boletin.py), que en modo oscuro cambian el fondo y la letra.
  return '<div class="warn" style="background-color:#fff8e1;border-left:4px solid #ef8a2b;padding:8px 12px;margin:0 0 12px">'
    + '<div class="tx" style="font:700 13px Arial,sans-serif;margin:0 0 4px">Qué cambió desde el último correo</div>'
    + `<ul style="margin:0;padding-left:18px;font:13px/1.4 Arial,sans-serif">${items}</ul>`
    + (list.length > 12 ? `<p style="margin:4px 0 0;font:12px Arial,sans-serif">Y ${list.length - 12} cambios más en el sitio.</p>` : '')
    + (gap ? '<p style="margin:4px 0 0;font:12px Arial,sans-serif">Hubo ediciones que este correo no alcanzó a cubrir: vea el boletín completo en el sitio.</p>' : '')
    + '</div>';
}

/** Cambios que le tocan a quien eligió departamentos: los de esos departamentos y los de todo el país (ENFEN, NOAA,
 * CENEPRED). Un cambio sin ``deps`` (de una edición anterior a la suscripción por departamentos) cuenta para todos. */
function relevantChanges(changes, deps) {
  if (!Array.isArray(deps) || !deps.length) return changes;
  return changes.filter((c) => !Array.isArray(c.deps) || !c.deps.length || c.deps.some((d) => deps.includes(d)));
}

// ------------------------------------------------------------------ correo en MIME para la API de Gmail
// Base64 de texto UTF-8 hecho a mano: en algunos n8n (ejecución de Code en «task runners») no hay Buffer, ni
// TextEncoder/TextDecoder, ni escape/unescape. Solo se usa lo que trae cualquier motor de JavaScript.
const B64 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
function utf8Bytes(s) {
  const out = [];
  for (const ch of String(s)) {
    let cp = ch.codePointAt(0);
    if (cp >= 0xd800 && cp < 0xe000) cp = 0xfffd; // medio par sustituto suelto: no es UTF-8 válido
    if (cp < 0x80) out.push(cp);
    else if (cp < 0x800) out.push(0xc0 | (cp >> 6), 0x80 | (cp & 63));
    else if (cp < 0x10000) out.push(0xe0 | (cp >> 12), 0x80 | ((cp >> 6) & 63), 0x80 | (cp & 63));
    else out.push(0xf0 | (cp >> 18), 0x80 | ((cp >> 12) & 63), 0x80 | ((cp >> 6) & 63), 0x80 | (cp & 63));
  }
  return out;
}
function toB64(s) {
  const b = utf8Bytes(s);
  let out = '';
  for (let i = 0; i < b.length; i += 3) {
    const n = (b[i] << 16) | ((b[i + 1] || 0) << 8) | (b[i + 2] || 0);
    out += B64[n >> 18] + B64[(n >> 12) & 63] + (i + 1 < b.length ? B64[(n >> 6) & 63] : '=') + (i + 2 < b.length ? B64[n & 63] : '=');
  }
  return out;
}
/** Base64 (estándar o «url-safe», con o sin relleno ni espacios) → texto UTF-8; null si no es base64 válido. */
function fromB64(v) {
  if (typeof v !== 'string') return null;
  const t = v.replace(/\s+/g, '').replace(/-/g, '+').replace(/_/g, '/').replace(/=+$/, '');
  if (!/^[A-Za-z0-9+/]*$/.test(t) || t.length % 4 === 1) return null;
  const bytes = [];
  for (let i = 0; i < t.length; i += 4) {
    const c = [0, 1, 2, 3].map((k) => (i + k < t.length ? B64.indexOf(t[i + k]) : 0));
    const n = (c[0] << 18) | (c[1] << 12) | (c[2] << 6) | c[3];
    bytes.push(n >> 16);
    if (i + 2 < t.length) bytes.push((n >> 8) & 255);
    if (i + 3 < t.length) bytes.push(n & 255);
  }
  // UTF-8 estricto: secuencias demasiado largas, sustitutos o puntos > U+10FFFF se cambian por U+FFFD.
  let out = '';
  for (let i = 0; i < bytes.length;) {
    const b = bytes[i];
    const cont = (k) => i + k < bytes.length && (bytes[i + k] & 0xc0) === 0x80;
    let cp = 0xfffd, n = 1;
    if (b < 0x80) cp = b;
    else if (b >= 0xc2 && b < 0xe0 && cont(1)) { cp = ((b & 0x1f) << 6) | (bytes[i + 1] & 63); n = 2; }
    else if (b >= 0xe0 && b < 0xf0 && cont(1) && cont(2)) {
      const c = ((b & 0x0f) << 12) | ((bytes[i + 1] & 63) << 6) | (bytes[i + 2] & 63);
      if (c >= 0x800 && (c < 0xd800 || c > 0xdfff)) { cp = c; n = 3; }
    } else if (b >= 0xf0 && b < 0xf5 && cont(1) && cont(2) && cont(3)) {
      const c = ((b & 7) << 18) | ((bytes[i + 1] & 63) << 12) | ((bytes[i + 2] & 63) << 6) | (bytes[i + 3] & 63);
      if (c >= 0x10000 && c <= 0x10ffff) { cp = c; n = 4; }
    }
    out += String.fromCodePoint(cp);
    i += n;
  }
  return out;
}
const oneLine = (s) => String(s == null ? '' : s).replace(/[\r\n]+/g, ' ').trim();
/** Cabecera con acentos (RFC 2047), en trozos para no pasar de 75 caracteres por palabra codificada. */
function encHeader(s) {
  const v = oneLine(s);
  if (/^[\x20-\x7e]*$/.test(v)) return v;
  // Trozos de hasta 45 bytes (60 caracteres en base64), sin partir un carácter ni un par sustituto.
  const parts = [];
  let cur = '', size = 0;
  for (const ch of v) {
    const n = utf8Bytes(ch).length;
    if (size + n > 45) { parts.push(cur); cur = ''; size = 0; }
    cur += ch; size += n;
  }
  if (cur) parts.push(cur);
  return parts.map((p) => `=?UTF-8?B?${toB64(p)}?=`).join('\r\n ');
}
const wrap76 = (s) => s.replace(/.{1,76}/g, '$&\r\n');
/**
 * Un correo listo para la API de Gmail (users.messages.send, campo «raw»): multipart/alternative con texto y HTML en
 * base64, y las cabeceras de la lista. Con List-Unsubscribe y List-Unsubscribe-Post (RFC 2369 y RFC 8058) Gmail,
 * Yahoo y Apple Mail muestran «Anular suscripción» junto al remitente; el nodo de Gmail de n8n no deja poner cabeceras,
 * por eso se manda por la API.
 */
function mime({ from, to, bcc, subject, html, text, headers = {} }, seed = '') {
  const b = `enso-${toB64(`${seed}${to}${subject}`).replace(/[^A-Za-z0-9]/g, '').slice(0, 24)}`;
  const lines = [
    from ? `From: ${from}` : null, `To: ${oneLine(to)}`, bcc ? `Bcc: ${oneLine(bcc)}` : null, `Subject: ${encHeader(subject)}`,
    'MIME-Version: 1.0', ...Object.entries(headers).map(([k, v]) => `${k}: ${oneLine(v)}`),
    `Content-Type: multipart/alternative; boundary="${b}"`, '',
    `--${b}`, 'Content-Type: text/plain; charset=UTF-8', 'Content-Transfer-Encoding: base64', '', wrap76(toB64(text || '')),
    `--${b}`, 'Content-Type: text/html; charset=UTF-8', 'Content-Transfer-Encoding: base64', '', wrap76(toB64(html || '')),
    `--${b}--`, '',
  ].filter((x) => x !== null);
  return toB64(lines.join('\r\n')).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

// El reemplazo es una función: en uno de texto, ``$&`` o ``$` `` de un enlace copiarían ahí un trozo del correo.
const withBlock = (html, block) => html.replace(/<!--cambios-->[\s\S]*?<!--\/cambios-->/, () => `<!--cambios-->${block}<!--/cambios-->`);
const cut = (html, tag) => html.replace(new RegExp(`<!--${tag}-->[\\s\\S]*?<!--\\/${tag}-->`, 'g'), '');

/**
 * El cuerpo de un correo. El primero lleva el boletín completo. Los demás, solo lo nuevo: qué cambió, la frase y los
 * contadores de ahora y el botón al boletín; sin el mapa, los más críticos ni «qué hacer» (iguales a los del correo
 * anterior y a un clic en el sitio), y sin el recuadro del ENFEN si el ENFEN no cambió.
 */
function body(doc, changes, gap, full, siteUrl = '') {
  const block = full ? '' : changesHtml(changes, gap);
  let html = withBlock(String(doc.email.html), block);
  if (!full) {
    html = cut(html, 'detalle');
    if (!changes.some((c) => /^enfen-/.test(c.rule))) html = cut(html, 'enfen');
  }
  if (full) return { block, html, text: String(doc.email.text || '') };
  const list = changes.filter((c) => c.rule !== 'inicial');
  const site = String(siteUrl || '').replace(/\/?$/, '/');
  const text = [`Qué cambió desde el último correo:\n${list.slice(0, 12).map((c) => `- ${c.text}${official(c) ? ` Fuente oficial: ${official(c)}` : ''}`).join('\n')}`
    + (list.length > 12 ? `\n- Y ${list.length - 12} cambios más en el sitio.` : '') + (gap ? '\n(Hubo ediciones que este correo no alcanzó a cubrir.)' : ''),
  doc.summary ? `Ahora: ${doc.summary}` : '',
  `Boletín completo (N° ${doc.edition}): ${siteUrl ? `${site}#/boletin` : 'en el sitio'}`,
  'Este boletín no es una alerta oficial: los niveles son los de cada institución.'].filter(Boolean).join('\n\n');
  return { block, html, text };
}

/** El asunto: en un correo de cambios, el cambio principal (lo que hay que saber sin abrirlo), no el estado de siempre. */
function subjectFor(doc, changes, prefix, full) {
  const base = oneLine(doc.email.subject);
  if (full) return `${prefix}${base}`;
  const list = changes.filter((c) => c.rule !== 'inicial');
  if (!list.length) return `${prefix}${base}`;
  let lead = oneLine(list[0].text).replace(/\.$/, '');
  if (lead.length > 90) lead = `${lead.slice(0, 89).replace(/\s+\S*$/, '')}…`;
  const more = list.length > 1 ? ` (+${list.length - 1} ${list.length === 2 ? 'cambio' : 'cambios'})` : '';
  return `${prefix}${lead}${more} · Boletín El Niño N° ${doc.edition}`;
}

/** El pie de cada suscriptor: por qué le llega y sus enlaces de preferencias y de baja. */
function personalize(html, text, sub, names) {
  const deps = (sub.deps || []).map((d) => names[d] || d);
  const why = `Recibe este correo porque se suscribió al Boletín de eventos El Niño${deps.length ? ` (departamentos: ${deps.join(', ')})` : ''}.`;
  const foot = `<p style="margin:10px 0 0;font:12px/1.5 Arial,sans-serif;color:#4a5560">${esc(why)} <a href="${esc(sub.preferencias)}" style="color:#0b4f71">Preferencias</a> · <a href="${esc(sub.baja)}" style="color:#0b4f71">Darse de baja</a></p>`;
  const h = /<!--baja-->[\s\S]*?<!--\/baja-->/.test(html) ? html.replace(/<!--baja-->[\s\S]*?<!--\/baja-->/, () => `<!--baja-->${foot}<!--/baja-->`) : html.replace(/<\/body>/i, () => `${foot}</body>`);
  return { html: h, text: `${text}\n\n—\n${why}\nPreferencias: ${sub.preferencias}\nDarse de baja: ${sub.baja}` };
}

// ------------------------------------------------------------------ correcciones de un aviso ya mandado
const LANE = { diario: 'dailyEditionAt', semanal: 'weeklyEditionAt' };
/** De qué habla el asunto cuando la tabla trae de todo: primero un error, después una duda, después una confirmación. */
const ROW_KINDS = ['error', 'duda', 'bien'];

const isCorrection = (x) => Boolean(x) && Boolean(x.id) && Boolean(x.key) && Boolean(x.heads) && Array.isArray(x.rows) && Array.isArray(x.paragraphs);
/** Lo que se anota como tratado de una corrección: cada departamento con lo que se dijo de él. Si otra corrección del mismo aviso
 * repite un departamento igual, a quien solo sigue ese no se le escribe de nuevo. */
const rowRef = (x, r) => `${x.key}|${r.ref}`;

/** El aviso y el departamento de una anotación, sin lo que se dijo de él. */
const placeOf = (ref) => String(ref).slice(0, String(ref).lastIndexOf('|') + 3);
const byPlace = (refs) => new Map(refs.map((ref) => [placeOf(ref), String(ref)]));

const corrections = (doc) => (Array.isArray(doc.corrections) ? doc.corrections : []).filter(isCorrection);
const treated = (st) => (Array.isArray(st.corrections) ? st.corrections : []);

/** El id del correo lleva los departamentos que cuenta. Así se sabe qué fue lo último que se le contó a ``key`` de cada uno, aunque
 * la revisión no terminara porque falló el correo de otra persona. Después de esa, vale lo que ya trató el flujo. Si en esa misma revisión le
 * llegó otra vez lo equivocado, lo que se le contó antes ya no vale. */
const correctionId = (key, x, rows) => `correccion:${key}:${rows.map((r) => rowRef(x, r)).join(',')}`;
function untold(st, key) {
  const start = `correccion:${key}:`, before = byPlace(treated(st));
  const mine = outboxOf(st).sent.map(String).filter((id) => id.split(':')[1] === key);
  return (x) => x.rows.filter((r) => {
    const ref = rowRef(x, r), place = placeOf(ref);
    const after = (told, id) => (id.startsWith(start) ? byPlace(id.slice(start.length).split(',')).get(place) ?? told : saidIn(r, Number(id.split(':').pop())) ? '' : told);
    return mine.reduce(after, before.get(place)) !== ref;
  });
}
/** ¿Es de las ediciones que dijeron lo que esa fila corrige? */
const saidIn = (r, at) => at >= Date.parse(r.sent[0]) && at <= Date.parse(r.sent[1]);

/** ¿Le llegó a ``key`` una edición de esas fechas en una revisión que no terminó? Los punteros no se movieron, porque falló el
 * correo de otra persona, pero esta ya lo tiene. La fecha va al final del id de cada correo (``mailId``). ``st.partial``: los de
 * revisiones que después terminaron sin mandar esa edición, porque ya estaba corregida. */
const gotPartial = (st, key, first, last) => halfSent(st, key).some((at) => at >= first && at <= last);
const halfSent = (st, key) => [...outboxOf(st).sent, ...listOf(st.partial)].map((id) => String(id).split(':'))
  .filter(([, who]) => who === key).map(([, , at]) => Number(at)); // el id de una corrección no trae fecha: NaN, que no cae en ningún rango
/** Hasta qué edición, antes de esta, leyó ``key``: la de su bienvenida o la última que le llegó en una revisión que no terminó. El cambio se
 * le cuenta desde ahí: si leyó «Piura baja a sin avisos» y el aviso volvió antes de que esa revisión terminara, para él sube. */
const readUntil = (doc, st, key, welcome) => Math.max(welcome || 0, ...halfSent(st, key).filter((at) => at < editionTime(doc)));
/** Cierra la bandeja de una revisión que terminó y deja anotado quién ya recibió qué edición. */
function closeOutbox(st, editionAt) {
  const partial = keptPartial(st, Date.parse(editionAt) || 0);
  delete st.outbox;
  delete st.partial;
  if (partial.length) st.partial = partial;
}
/** Los correos de ``st.partial`` más los de la bandeja que se cierra; dos semanas, lo que dura publicada una corrección. */
function keptPartial(st, at) {
  const kept = [...listOf(st.partial), ...outboxOf(st).sent.filter((id) => !String(id).startsWith('correccion:'))];
  return [...new Set(kept)].filter((id) => Number(String(id).split(':').pop()) > at - 14 * 24 * 3600e3).slice(-5000);
}
const editionTime = (doc) => Date.parse(doc.editionAt || doc.cutoff);
const mailId = (kind, key, doc) => `${kind}:${key}:${editionTime(doc)}`;

/** ¿Esta suscripción recibió una edición equivocada en ese departamento? En su bienvenida (``since``, su fecha), o por su vía si
 * ya estaba suscrita. A «importantes» solo le llegan los cambios importantes (``forSub``). Se comparan fechas: al volver a una publicación
 * anterior, los números se repiten. */
function gotWrong(r, sub, st, since) {
  const [first, last] = r.sent.map((t) => Date.parse(t));
  if (since >= first && since <= last) return true;
  if (since === undefined || since > last) return gotPartial(st, sub.key, first, last);
  if (sub.frecuencia === 'importantes' && !r.urgent) return false;
  return Date.parse(st[LANE[sub.frecuencia] || 'lastEditionAt']) >= first || gotPartial(st, sub.key, first, last);
}

const placeList = (rows) => (rows.length < 3 ? rows.map((r) => r.name).join(' y ') : `${rows[0].name} y ${rows.length - 1} departamentos más`);
/** El asunto, con lo que a esta persona le toca saber (``rows``). El del sitio lo arma igual python/enso/correcciones.py. */
function correctionSubject(x, rows) {
  const kind = ROW_KINDS.find((k) => rows.some((r) => r.kind === k));
  return oneLine(`${x.heads[kind]} ${placeList(rows.filter((r) => r.kind === kind))}`);
}

/** El correo de una corrección para quien sigue ``deps`` (vacío: todos): primero lo que rige ahora en sus lugares, después la
 * tabla entera, con los suyos primero. La tabla va entera para que ningún correo contradiga a otro. */
function correctionMail(x, deps, news) {
  const mine = (r) => !deps.length || deps.includes(r.dep);
  const now = (Array.isArray(x.inForce) ? x.inForce : []).filter(mine).map((f) => oneLine(f.text));
  const rows = [...x.rows.filter(mine), ...x.rows.filter((r) => !mine(r))].map((r) => oneLine(r.text));
  const lead = now.length ? 'Avisos oficiales que rigen o se esperan ahora en esos lugares:' : 'El boletín no tiene ahora otro aviso oficial para esos lugares. Puede faltar alguno: mire la página de la institución y las del SENAMHI y el INDECI.';
  const url = /^https:\/\/[^\s"<>]+$/.test(String(x.url || '')) ? String(x.url) : '';
  const subject = correctionSubject(x, news);
  const p = (t) => `<p style="margin:0 0 10px;font:15px/1.5 Arial,sans-serif;color:#1f1f1f">${t}</p>`;
  const ul = (ts) => (ts.length ? `<ul style="margin:0 0 12px;padding-left:20px;font:15px/1.5 Arial,sans-serif;color:#1f1f1f">${ts.map((t) => `<li>${esc(t)}</li>`).join('')}</ul>` : '');
  const foot = 'Este correo no es una alerta oficial: los niveles son los de cada institución.';
  const html = `<!doctype html><html lang="es"><body style="margin:0;padding:16px;background:#ffffff"><div style="max-width:600px;margin:0 auto">
<h1 style="margin:0 0 12px;font:700 20px/1.3 Arial,sans-serif;color:#0b4f71">${esc(subject.replace(/^\[[^\]]*\] /, ''))}</h1>
${p(`<strong>${esc(lead)}</strong>`)}${ul(now)}
${p('<strong>Qué dijimos y qué decía el aviso:</strong>')}${ul(rows)}
${x.paragraphs.map((t) => p(esc(oneLine(t)))).join('\n')}
${url ? p(`<a href="${esc(url)}" style="color:#0b4f71">${esc(oneLine(x.linkText) || 'Página de la institución')}</a>`) : ''}
${p(foot)}<!--baja--><!--/baja--></div></body></html>`;
  const list = (ts) => ts.map((t) => `- ${t}`).join('\n');
  const text = [lead, list(now), 'Qué dijimos y qué decía el aviso:', list(rows), ...x.paragraphs.map(oneLine), url, foot].filter(Boolean).join('\n\n');
  return { subject, html, text };
}

/** Un correo por corrección nueva y por destinatario que recibió el error. ``since``: las fechas de bienvenida. */
function correctionMessages(doc, st, since, { to, bcc, subs, names, from, headers }) {
  const out = [];
  const fixed = [...to, ...bcc].join(',');
  for (const x of corrections(doc)) {
    const forList = untold(st, fixed)(x).filter((r) => Date.parse(st.lastEditionAt) >= Date.parse(r.sent[0]) || gotPartial(st, fixed, ...r.sent.map((t) => Date.parse(t))));
    if (to.length && forList.length) {
      const m = { ...correctionMail(x, [], forList), to: to.join(','), bcc: bcc.join(','), headers };
      out.push({ ...m, id: correctionId(fixed, x, forList), kind: 'Corrección', raw: mime({ from, ...m }) });
    }
    for (const s of subs) {
      const news = untold(st, s.key)(x).filter((r) => (!s.deps.length || s.deps.includes(r.dep)) && gotWrong(r, s, st, since[s.key]));
      if (!news.length) continue;
      const mail = correctionMail(x, s.deps, news);
      const m = { ...mail, ...personalize(mail.html, mail.text, s, names), to: s.email, headers: { ...headers, ...unsubscribe(s) } };
      out.push({ ...m, id: correctionId(s.key, x, news), kind: 'Corrección', frecuencia: s.frecuencia, raw: mime({ from, ...m }, s.email) });
    }
  }
  return out;
}

/** Baja en un clic (RFC 8058). */
const unsubscribe = (sub) => ({ 'List-Unsubscribe': `<${sub.bajaPost}>, <${sub.baja}>`, 'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click' });

const FREQS = ['todo', 'importantes', 'diario', 'semanal'];
/** «Al momento» prometía de más: el sitio se actualiza unas veces al día y este flujo lo mira cada hora. */
const SOON = 'en la hora siguiente a cada actualización del sitio (normalmente dos o más al día; si una falla, tardan más)';
const FREQ_TEXT = {
  todo: `los cambios importantes ${SOON}, y un resumen diario de los menores`,
  importantes: `solo los cambios importantes, ${SOON}`,
  diario: 'un resumen al día con lo que cambió',
  semanal: 'un resumen a la semana, los lunes, con lo que cambió',
};

/** Suscripciones válidas de /api/boletin/lista (cada una con su correo, frecuencia, departamentos y enlaces). */
function cleanSubs(list) {
  const seen = new Set();
  const out = [];
  for (const s of Array.isArray(list) ? list : []) {
    const [email] = parseRecipients(s && s.email);
    if (!email || seen.has(email) || !/^https:\/\//.test(String(s.baja || '')) || !/^https:\/\//.test(String(s.bajaPost || ''))) continue;
    seen.add(email);
    const id = /^[0-9a-f]{32}$/.test(String(s.id || '')) ? String(s.id) : '';
    out.push({ email, key: id || email, frecuencia: FREQS.includes(s.frecuencia) ? s.frecuencia : 'todo', deps: Array.isArray(s.deps) ? s.deps.map(String) : [], baja: s.baja, bajaPost: s.bajaPost, preferencias: String(s.preferencias || s.baja) });
  }
  return out;
}

/** ¿Toca revisar el resumen del día? A su hora o después, si hoy no se revisó. */
function digestDue(clock, digestHour, doneDay) {
  return clock.hour >= digestHour && doneDay !== clock.day;
}

/** Bandeja de salida: quita de ``messages`` los que ya salieron en una revisión que no terminó (``outbox.sent``) y
 * dice cuántos, o '' si ninguno. Las correcciones ya vienen sin lo que se contó (``untold``). */
function dropSent(messages, outbox) {
  const already = new Set(outbox && Array.isArray(outbox.sent) ? outbox.sent : []);
  const before = messages.length;
  for (let i = messages.length - 1; i >= 0; i--) if (messages[i].kind !== 'Corrección' && already.has(messages[i].id)) messages.splice(i, 1);
  const n = before - messages.length;
  if (!n) return '';
  return `${n} ${n === 1 ? 'correo ya había salido' : 'correos ya habían salido'} en la revisión anterior (no se repiten).`;
}

/**
 * Qué hacer con el boletín publicado. ``cfg``: la configuración del flujo; ``st``: el estado guardado
 * ({lastEdition, lastDigestDay, dailyEdition, dailyDay}); ``now``: milisegundos; ``list``: las suscripciones de
 * /api/boletin/lista (o nada). Devuelve {send, reason, messages, ...}: un mensaje para la lista fija de «to»/«bcc» y uno
 * por suscriptor, cada uno con su «raw» para la API de Gmail.
 *
 * Vías: la bienvenida (el boletín completo a cada suscripción nueva); la principal (avisos importantes en la revisión siguiente y el
 * resumen diario de los menores) para «to», «bcc» y las suscripciones «todo» e «importantes» (estas solo los
 * importantes); la diaria y la semanal (un correo al día o a la semana con todo lo que cambió) para las suscripciones
 * «diario» y «semanal», cada una con su propio puntero de edición. ``st.welcomed``: {suscripción: fecha de la edición con
 * la que se le dio la bienvenida}; a cada suscripción solo le llegan los cambios de ediciones posteriores a esa.
 */
function decide(doc, cfg, st, now, list = null) {
  if (!doc || doc.schema !== 'enso-boletin/1' || !Array.isArray(doc.segments) || !doc.email) {
    throw new Error('boletin.json no tiene el formato esperado (enso-boletin/1)');
  }
  const maxAge = Number(cfg.max_age_hours) || 36;
  const age = (now - Date.parse(doc.cutoff)) / 3600000;
  if (!(age <= maxAge)) {
    throw new Error(`El boletín publicado es viejo: corte ${doc.cutoff} (hace ${Math.round(age)} h, máximo ${maxAge} h). Revisar la actualización diaria.`);
  }
  st = st || {};
  const to = parseRecipients(cfg.to);
  const bcc = parseRecipients(cfg.bcc).filter((a) => !to.includes(a));
  const subs = cleanSubs(list).filter((s) => !to.includes(s.email) && !bcc.includes(s.email));
  const { last, restarted } = pointer(doc, st.lastEdition, st.lastEditionAt);
  const lastMail = { last, at: st.lastEditionAt }, site = seenNow(doc, st);
  const clock = limaClock(now);
  const digestHour = Number.isFinite(Number(cfg.digest_hour)) && String(cfg.digest_hour) !== '' ? Number(cfg.digest_hour) : 7;
  const names = Object.fromEntries(doc.segments.map((s) => [s.code, s.name]));
  const base = { edition: doc.edition, editionAt: doc.editionAt, cutoff: doc.cutoff, recipients: to.length + bcc.length + subs.length };
  const host = String(cfg.site || '').replace(/^https?:\/\//, '').replace(/\/.*$/, '') || 'enso-peru';
  const from = /^[^@\s<>"]+@[^@\s<>"]+$/.test(String(cfg.from_address || '')) ? `${encHeader(cfg.sender_name || 'Observatorio ENSO Perú')} <${cfg.from_address}>` : null;
  const listHeaders = { 'List-Id': `Boletin El Nino Peru <boletin.${host}>`, 'Auto-Submitted': 'auto-generated', Precedence: 'bulk' };
  const messages = [];
  const personal = (sub, prefix, changes, gap, first, kind, intro = null) => {
    const b = body(doc, changes, gap, first, cfg.site);
    if (intro) Object.assign(b, { html: withBlock(b.html, intro.html), text: `${intro.text}\n\n${b.text}` });
    const subject = subjectFor(doc, changes, first ? '' : prefix, first);
    const p = personalize(b.html, b.text, sub, names);
    const headers = { ...listHeaders, ...unsubscribe(sub) };
    messages.push({ id: mailId(kind, sub.key, doc), to: sub.email, kind, frecuencia: sub.frecuencia, subject, html: p.html, headers, raw: mime({ from, to: sub.email, subject, html: p.html, text: p.text, headers }, sub.email) });
  };

  // Primero las correcciones: con los punteros de antes de esta revisión, que dicen quién recibió la edición equivocada.
  const since = welcomeDates(doc, st, last);
  messages.push(...correctionMessages(doc, st, since, { to, bcc, subs, names, from, headers: listHeaders }));
  let reason = correctionReason(messages.length);

  // Bienvenida: sin «welcomed» (estado de antes de esta vía) nadie recibió aún el boletín completo, así que todas son nuevas.
  const fresh = subs.filter((s) => !Object.prototype.hasOwnProperty.call(since, s.key));
  const welcomed = Object.fromEntries(subs.map((s) => [s.key, new Date(since[s.key] ?? editionTime(doc)).toISOString()]));
  for (const s of fresh) {
    const how = FREQ_TEXT[s.frecuencia];
    personal(s, '', [], false, true, 'Bienvenida', {
      html: `<div style="background:#e8f3f8;border-left:4px solid #0b4f71;padding:8px 12px;margin:0 0 12px;font:13px/1.4 Arial,sans-serif"><strong>Bienvenida.</strong> Este es el boletín completo de hoy. Desde ahora le llegan ${esc(how)}.</div>`,
      text: `Bienvenida. Este es el boletín completo de hoy. Desde ahora le llegan ${how}.`,
    });
  }
  const isFresh = new Set(fresh.map((s) => s.key));
  // Lo que le toca a una suscripción: sus departamentos y solo lo posterior a su bienvenida. Las ediciones que faltan, también: a quien le
  // falló un correo le pueden faltar otras que a la lista fija.
  const forSub = (s, ptr) => {
    const { changes, gap } = newsSince(doc, ptr, site.backAt, { since: readUntil(doc, st, s.key, since[s.key]), deps: s.deps });
    const mine = relevantChanges(changes, s.deps);
    return { gap, changes: s.frecuencia === 'importantes' ? onlyImportant(mine) : mine };
  };
  reason = addReason(reason, fresh.length ? `Bienvenida para ${fresh.length} ${fresh.length === 1 ? 'suscripción nueva' : 'suscripciones nuevas'}.` : '');

  // Vía principal.
  let main = null;
  let pending = 0;
  // El resumen del día se revisa a su hora aunque no haya nada nuevo: así un cambio menor que llega a las 15:00 espera
  // al de mañana, como dice el pie del correo, en vez de salir en un «resumen» a las 15:00.
  let digestChecked = false;
  if (last >= doc.edition && last > 0) {
    reason = addReason(reason, `Sin ediciones nuevas (la última enviada es la N° ${last}).`);
    digestChecked = digestDue(clock, digestHour, st.lastDigestDay);
  }
  else {
    const fixed = [...to, ...bcc].join(','), first = last === 0;
    const { editions, changes, gap } = newsSince(doc, lastMail, site.backAt, { since: readUntil(doc, st, fixed) });
    // También si solo lo es para alguien que se suscribió en medio: de rojo a naranja baja, pero para quien empezó en amarillo sube.
    const inLane = subs.filter((s) => !isFresh.has(s.key) && s.frecuencia !== 'diario' && s.frecuencia !== 'semanal');
    const urgent = first || [changes, ...inLane.map((s) => forSub(s, lastMail).changes)].some((cs) => cs.some((c) => c.tier === 'inmediata'));
    if (!urgent && !digestDue(clock, digestHour, st.lastDigestDay)) {
      reason = addReason(reason, `Solo cambios para el resumen diario: se mandan a las ${digestHour}:00 (hora de Lima).`);
      pending = changes.length;
    } else {
      const kind = restarted ? 'Boletín completo (numeración reiniciada)' : first ? 'Primer boletín' : urgent ? 'Aviso' : 'Resumen diario';
      const prefix = first ? '' : urgent ? '[Aviso] ' : '[Resumen] ';
      main = { editions, changes, gap, first, urgent, kind, prefix, subject: subjectFor(doc, changes, prefix, first) };
      Object.assign(main, body(doc, changes, gap, first, cfg.site));
      // Sin nada que contar (lo que cambió se deshizo, o era solo una corrección), la lista fija no recibe un correo vacío.
      if (to.length && hasNews(main)) {
        messages.push({ id: mailId('lista', fixed, doc), to: to.join(','), bcc: bcc.join(','), kind: 'lista', subject: main.subject, html: main.html, headers: listHeaders, raw: mime({ from, to: to.join(','), bcc: bcc.join(','), subject: main.subject, html: main.html, text: main.text, headers: listHeaders }) });
      }
      for (const s of inLane) {
        if (s.frecuencia === 'importantes' && !urgent) continue;
        const rel = first ? { changes: relevantChanges(changes, s.deps), gap } : forSub(s, lastMail);
        if (!first && !rel.changes.length) continue;
        personal(s, main.prefix, rel.changes, rel.gap, first, kind);
      }
      reason = addReason(reason, `${kind}: ediciones ${editions.join(', ') || doc.edition}, ${changes.length} cambios.`);
    }
  }

  // Vías diaria y semanal: a la hora del resumen, una vez por día o por semana, si hubo ediciones desde la última.
  const periodic = (freq, edKey, atKey, periodKey, period, prefix, kind) => {
    const list = subs.filter((s) => s.frecuencia === freq && !isFresh.has(s.key));
    const ptr = { last: pointer(doc, st[edKey], st[atKey]).last, at: st[atKey] };
    if (!list.length || clock.hour < digestHour || st[periodKey] === period) return null;
    // A su hora y sin nada nuevo: el período queda revisado (se guarda sin mandar nada), y lo que llegue más tarde va
    // en el resumen siguiente, el de mañana o el del lunes que viene, no en uno a deshora.
    if (doc.edition <= ptr.last) return { editions: [], changes: [], gap: false };
    const p = newsSince(doc, ptr, site.backAt);
    let n = 0;
    for (const s of list) {
      const rel = forSub(s, ptr);
      if (!rel.changes.length) continue;
      personal(s, prefix, rel.changes, rel.gap, false, kind);
      n++;
    }
    reason = addReason(reason, `${kind} para ${n} ${n === 1 ? 'suscripción' : 'suscripciones'}.`);
    return p;
  };
  const daily = periodic('diario', 'dailyEdition', 'dailyEditionAt', 'dailyDay', clock.day, '[Resumen diario] ', 'Resumen diario');
  const weekly = periodic('semanal', 'weeklyEdition', 'weeklyEditionAt', 'weeklyWeek', clock.week, '[Resumen semanal] ', 'Resumen semanal');
  const sentFlags = { mainSent: Boolean(main), dailySent: Boolean(daily), weeklySent: Boolean(weekly), digestChecked, welcomed: Array.isArray(list) ? welcomed : null, digestWeek: clock.week, corrections: seenCorrections(doc, st), site };
  reason = addReason(reason, dropSent(messages, st.outbox));

  if (!messages.length) {
    if (main && !to.length && !subs.length) reason = 'Falta la dirección «to» en Configuración y no hay suscripciones: no se manda nada.';
    else if (main) reason = `${reason} Ningún destinatario tiene cambios de sus departamentos.`;
    return { ...base, send: false, reason: reason || 'Nada que mandar.', pending, messages: [], ...sentFlags, digest: main ? !main.urgent : false, digestDay: clock.day };
  }
  const willSend = cfg.send === true || cfg.send === 'true';
  const first = messages.find((m) => m.kind === 'lista') || messages[0];
  return {
    ...base, send: willSend, simulate: !willSend, reason, kind: main ? main.kind : first.kind, digest: main ? !main.urgent : false,
    digestDay: clock.day, ...sentFlags, to: to.join(','), bcc: bcc.join(','),
    subject: main ? main.subject : first.subject, html: main ? main.html : String(doc.email.html), text: main ? main.text : String(doc.email.text || ''),
    whatsapp: doc.whatsapp || '', messages,
  };
}

/** Para «importantes»: los cambios importantes, y las bajas de los departamentos que ellos nombran. Sin la baja, un correo que se atrasó
 * anuncia un rojo que ya terminó. Un cambio menor de otro lugar no va, aunque uno importante adelante el correo de todos. */
function onlyImportant(changes) {
  const named = new Set(changes.filter((c) => c.tier === 'inmediata').flatMap((c) => c.deps || []));
  return changes.filter((c) => c.tier === 'inmediata' || (c.rule === 'departamento-baja' && named.has(c.dep)));
}

const correctionReason = (n) => (n ? `Corrección de un aviso ya mandado: ${n} ${n === 1 ? 'correo' : 'correos'}.` : '');
const hasNews = ({ first, gap, changes }) => first || gap || changes.length > 0;

/** Las correcciones tratadas, también si no le tocaban a nadie: quien se suscribe después no recibió el error. De cada aviso y
 * departamento, solo lo último que se contó: si pasa de «sin confirmar» a «es correcto» y vuelve a la duda, hay que decirlo. También lo que
 * salió en una revisión que no terminó, aunque el sitio ya no lo lleve: a quien recibió una duda le falta la respuesta. */
function seenCorrections(doc, st) {
  const half = outboxOf(st).sent.map(String).filter((id) => id.startsWith('correccion:')).flatMap((id) => id.split(':').slice(2).join(':').split(','));
  return [...byPlace([...treated(st), ...half, ...corrections(doc).flatMap((x) => x.rows.map((r) => rowRef(x, r)))]).values()].slice(-500);
}

/** El estado que se guarda después de mandar los correos. */
function nextState(st, sent) {
  const out = { ...(st || {}) };
  if (sent.mainSent !== false) {
    Object.assign(out, { lastEdition: sent.edition, lastEditionAt: sent.editionAt || null, lastSentAt: new Date(sent.at || Date.now()).toISOString() });
  }
  const day = digestDayAfter(out.lastDigestDay, sent);
  if (day) out.lastDigestDay = day;
  if (sent.dailySent) Object.assign(out, { dailyEdition: sent.edition, dailyEditionAt: sent.editionAt || null, dailyDay: sent.digestDay });
  if (sent.weeklySent) Object.assign(out, { weeklyEdition: sent.edition, weeklyEditionAt: sent.editionAt || null, weeklyWeek: sent.digestWeek });
  Object.assign(out, checkedLists(sent), sent.site);
  closeOutbox(out, sent.editionAt);
  return out;
}

/** Las suscripciones de esta revisión, con la edición de su bienvenida (las bajas salen de aquí solas), y las correcciones ya
 * tratadas. */
function checkedLists({ welcomed, corrections }) {
  return { ...(welcomed && typeof welcomed === 'object' ? { welcomed: { ...welcomed } } : {}), ...(Array.isArray(corrections) ? { corrections } : {}) };
}

/** El día del resumen después de esta revisión: el de hoy si se mandó el resumen o se revisó sin novedades; el de
 * hoy también la primera vez que se manda algo (así el primer aviso del día no deja el resumen para mañana… salvo que
 * ya haya uno); si no, el que había. Un aviso inmediato no cuenta como el resumen del día. */
function digestDayAfter(prev, sent) {
  if (sent.digestChecked) return sent.digestDay;
  if (sent.mainSent === false) return prev;
  return sent.digest || !prev ? sent.digestDay : prev;
}

/** Lo que se anota sin correos que mandar (lo hace «Decidir envío», porque sin correos no se llega a «Guardar
 * estado»): lo revisado, para no revisarlo de nuevo a deshora. En simulacro («send» = false), nada. */
function quietState(cfg, st, out, now) {
  const live = cfg.send === true || cfg.send === 'true';
  return live && !out.send ? nextState(st, { ...out, at: now }) : {};
}

/** Escribe el estado nuevo en los datos estáticos del flujo, que no se pueden reemplazar por otro objeto: también borra lo que ya no
 * está, como la bandeja de una revisión que terminó. ``{}``: no hay nada que anotar. */
function store(st, next) {
  if (!Object.keys(next).length) return;
  for (const k of Object.keys(st)) if (!(k in next)) delete st[k];
  Object.assign(st, next);
}

/** Revisiones seguidas en que puede fallar el mismo correo antes de darlo por perdido. */
const MAX_TRIES = 3;
/**
 * El estado después de mandar, con lo que contestó Gmail por cada correo (``results``: [{id, ok, error}], en el orden
 * de ``sent.messages``). Todo salió: ``nextState``. Algo falló: se anotan los que salieron (``outbox.sent``) y cuántas
 * veces falló cada uno (``outbox.tries``), sin mover los punteros, para reintentar solo lo que falta; si todo lo que
 * falta ya falló MAX_TRIES veces, se da por perdido (``dead``, los últimos 20) y los punteros avanzan.
 * Devuelve {state, failed, gaveUp}.
 */
function settle(st, sent, results) {
  const prev = outboxOf(st);
  const failed = results.filter((r) => !r.ok);
  const tries = countTries(prev.tries, failed);
  if (failed.some((f) => tries[f.id] < MAX_TRIES)) {
    const sentIds = lastOfEach([...prev.sent, ...results.filter((r) => r.ok).map((r) => r.id)]).slice(-5000);
    return { state: { ...(st || {}), ...sent.site, outbox: { sent: sentIds, tries } }, failed, gaveUp: [] };
  }
  const state = nextState(st, sent);
  if (failed.length) state.dead = deadLetters(st, failed, sent.at);
  return { state, failed, gaveUp: failed };
}

/** Sin repetidos, y cada uno donde salió por última vez: una corrección, una duda y otra vez la corrección terminan en la corrección
 * (``untold``). */
const lastOfEach = (ids) => [...new Set([...ids].reverse())].reverse();
/** La bandeja guardada, con sus dos partes siempre presentes. */
function outboxOf(st) {
  const o = (st && st.outbox) || {};
  return { sent: Array.isArray(o.sent) ? o.sent : [], tries: o.tries && typeof o.tries === 'object' ? o.tries : {} };
}

/** Intentos fallidos por correo, sumando los de esta revisión. */
function countTries(prevTries, failed) {
  const tries = { ...prevTries };
  for (const f of failed) tries[f.id] = (Number(tries[f.id]) || 0) + 1;
  return tries;
}

/** Los últimos 20 correos dados por perdidos, con cuándo y por qué. */
function deadLetters(st, failed, at) {
  const when = new Date(at || Date.now()).toISOString();
  const old = st && Array.isArray(st.dead) ? st.dead : [];
  return [...old, ...failed.map((f) => ({ id: f.id, at: when, error: String(f.error || '').slice(0, 200) }))].slice(-20);
}

// @export
if (typeof module !== 'undefined') module.exports = { parseRecipients, limaClock, pendingChanges, consolidate, changesHtml, body, subjectFor, relevantChanges, mime, encHeader, cleanSubs, decide, pointer, nextState, quietState, settle, store, MAX_TRIES };
