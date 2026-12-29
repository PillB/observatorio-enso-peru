// node correcciones-simuladas.mjs <escenarios.jsonl>: pasa cada publicación por los nodos de n8n, tal como se importan, con doce
// suscripciones y la lista fija, y escribe en JSON lo que salió mal. Los escenarios los arma test_correcciones_simuladas.py.
import { createReadStream } from 'node:fs';
import { createInterface } from 'node:readline';
import { nodeCode } from '../../../n8n/build.mjs';

const AsyncFunction = (async () => {}).constructor;
const NODES = Object.fromEntries(['boletin', 'boletin-guardar'].map((name) => [name, new AsyncFunction('$', '$getWorkflowStaticData', 'Date', nodeCode(name, { VERSION: 'test' }))]));

/** Un reloj que marca ``t``: los nodos preguntan la hora. */
const clockAt = (t) => class extends Date {
  constructor(...args) { super(...(args.length ? args : [t])); }

  static now() { return t; }
};

/** Corre un nodo Code del flujo a la hora ``t``: ``inputs`` es lo que dejó cada nodo anterior, y ``st``, los datos estáticos. */
async function run(name, inputs, st, t) {
  const $ = (n) => ({ first: () => ({ json: inputs[n][0] }), all: () => inputs[n].map((json, item) => ({ json, pairedItem: { item } })) });
  return (await NODES[name]($, () => st, clockAt(t)))[0].json;
}

const RANK = { rojo: 3, naranja: 2, amarillo: 1, ninguno: 0 };
const WORD = { 3: 'rojo', 2: 'naranja', 1: 'amarillo' };
const HOUR = 3600e3;
const FIXED = 'yo@x.pe';
const PLACES = [[], ['20'], ['02', '24']];
const ESC = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ESC[c]);

/** Números al azar que se repiten con la misma semilla (mulberry32). */
function random(seed) {
  let a = seed;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** El nivel de un aviso en un departamento. Uno sin mapa trae ``depRanks`` vacío: da el mismo en todos. */
const rankIn = (x, dep) => (Object.keys(x.depRanks || {}).length ? x.depRanks[dep] || 0 : x.rank || 0);
const doubted = (m) => /Sin confirmar/.test(m.html);
/** ¿Es el boletín completo, y no los cambios ni una corrección? */
const isWhole = (m) => m.kind === 'Bienvenida' || (m.kind !== 'Corrección' && !/Qué cambió desde/.test(m.html));
const partsOf = (row) => { const [, said, says] = row.ref.split(':'); return { said: RANK[said], says: RANK[says] || 0 }; };
/** Desde qué nivel lo que se dijo de ese lugar está mal, o en duda. */
const floorOf = (row) => (row.kind === 'error' ? partsOf(row).says : partsOf(row).said - 1);

/** Los niveles que dice el cambio de un departamento, y por qué avisos: «Piura: amarillo; llega a rojo desde…» dice dos. */
const givenBy = (c) => [{ rank: c.rank, events: c.events || [] }, ...(c.later ? [c.later] : [])];

/** Lo que dice un cambio: de qué aviso, dónde y con qué nivel. ``when``: desde cuándo lo dice así. */
function saidBy(c, edition, doc) {
  const when = Date.parse(c.correctedAt || edition.at);
  const name = (dep) => doc.segments.find((s) => s.code === dep).name;
  if (c.key) return (c.deps || []).map((dep) => ({ key: c.key, dep, rank: rankIn(c, dep), when, doubt: String(c.doubt || '').includes(name(dep)) }));
  // «Piura sube a naranja» sigue siendo cierto si otro aviso lo tiene en ese nivel.
  const now = doc.segments.find((s) => s.code === c.dep);
  return givenBy(c).flatMap(({ rank, events }) => events.map((key) => ({ key, dep: c.dep, rank, when, doubt: Boolean(c.doubt), still: Math.max(now.rank, now.rankLater || 0) >= rank })));
}

/** Lo que va antes del nombre de un departamento: una etiqueta, o dentro de la línea de un aviso que terminó, «(» o «; ». */
const FIRST = '(?:>|\\(|; |\\. )';
const OTHERS = '[^<>:;().]+?';
/** Un departamento al comienzo de lo que se dice de él, solo o con otros: «Áncash, Piura y Tumbes: amarillo; llegan a rojo desde…». */
const about = (name) => `${FIRST}(?:${OTHERS}(?:, | y ))?${name}(?:(?:, | y )${OTHERS})?`;
/** «Piura: estaba en rojo y no se pudo confirmar si el aviso sigue. Con lo que sí se leyó, amarillo.» */
const unsure = (name) => new RegExp(`${FIRST}${name}:? estaba en ([a-z]+),? y no se pudo confirmar si (?:el aviso sigue|sigue su aviso [a-z]+)\\.(?: Con lo que sí se leyó, ([a-z ]+?)(?: desde [^.]+)?\\.)?`);
/** Los cambios de una edición, también las bajas que van dentro de la línea de un aviso que terminó. */
const changesOf = (r) => r.changes.flatMap((c) => [c, ...(c.falls || [])]);
const isEnd = (c) => ['aviso-cancelado', 'aviso-reemplazado'].includes(c.rule);
const isActive = (e) => !['cancelado', 'reemplazado'].includes(e.phase);
/** ¿Está esa frase en el correo? La de un aviso que volvió, para quien no supo de él, dice «Nuevo aviso». */
const inMail = (m, c) => [c.text, c.text.replace('Vuelve a regir el aviso', 'Nuevo aviso')].some((t) => m.html.includes(esc(t)));

/** Los departamentos de los que un correo dice todo lo de ahora: los de la corrección, o todos en el boletín completo. */
const wholeIn = (m, rows, now) => (m.kind === 'Corrección' ? rows.map(([, r]) => r.dep) : /Qué cambió desde/.test(m.html) ? [] : Object.keys(now));

/** Los cambios que cuenta un correo. n8n junta los de un departamento en una frase nueva («Piura sube de sin avisos a rojo»): dice lo
 * del último que lo dejó en ese nivel. */
function changesIn(m, doc) {
  const names = Object.fromEntries(doc.segments.map((s) => [s.code, s.name]));
  const joined = new Set();
  return doc.recent.flatMap((r) => changesOf(r).map((c) => ({ c, r }))).filter(({ c }) => {
    if (c.tier === 'correccion') return false;
    if (!/^departamento-/.test(c.rule)) return inMail(m, c);
    const says = `${c.dep}:${c.rank}`, name = names[c.dep], word = WORD[c.rank];
    const read = (m.html.match(unsure(name)) || [])[2] === word;
    if (joined.has(says) || !word || !(read || new RegExp(`${about(name)}(?: (?:sube|baja)(?: de (?:sin )?[a-z]+)? a ${word}|: ${word};| llegan? a ${word} )`).test(m.html))) return false;
    joined.add(says);
    return true;
  });
}

/** Lo que le dice un correo a quien lo recibe: el boletín completo, o los cambios que cuenta. */
function told(m, doc) {
  if (m.kind === 'Bienvenida' || !/Qué cambió desde/.test(m.html)) {
    return doc.events.filter(isActive).flatMap((e) => e.deps.map((dep) => ({ key: e.key, dep, rank: rankIn(e, dep), when: Date.parse(doc.editionAt), doubt: doubted(m), still: true })));
  }
  return changesIn(m, doc).flatMap(({ c, r }) => saidBy(c, r, doc));
}

/** «Piura: amarillo; llega a rojo desde…», «Piura baja a amarillo y llega a rojo desde…» o «Piura llega a rojo desde…». */
const saysComing = (m, s) => Boolean(s.coming) && new RegExp(`${about(s.name)}(?:: [a-z ]+;| baja a [a-z ]+ y)? ${s.coming.replace(/^llega /, 'llegan? ')}`).test(m.html);

/** Donde hoy no hay nada leído, el nivel que se dice es el que viene, como en el sitio: «sin avisos hoy; llega a naranja desde…». */
const comingWord = (now, rest) => (/^(sin avisos hoy|no se pudo confirmar)/.test(now) ? rest.match(/^ llegan? a ([a-z]+)/)?.[1] : now);

/** El nivel más alto de un departamento que hoy nadie pudo volver a leer, si pasa del que sí se leyó (``read``); si no, 0. */
function lostIn(doc, s, read = s.rank) {
  const lost = Math.max(0, ...doc.unconfirmed.filter((a) => a.deps.includes(s.code)).map((a) => a.rank));
  return lost > read ? lost : 0;
}
/** El nivel que rige hoy: ``rank`` es el de lo próximo si hoy no hay nada. */
const today = (s) => (s.now === false ? -1 : s.rank);

/** «Niveles de ahora: rojo en Piura y Tumbes; naranja en Áncash. Lima: amarillo; llega a rojo desde…»: el de hoy de ese departamento, o
 * undefined si no está entre los que ya lo tienen. */
function levelNow(m, name) {
  const [, levels = ''] = m.html.match(/Niveles de ahora: ([^<.]*)\./) || [];
  const named = (names) => names.split(/, | y /).includes(name);
  const [word] = levels.split('; ').map((x) => x.split(' en ')).find(([, names = '']) => named(names)) || [];
  return RANK[word];
}

/** ¿Ese aviso no llegaba ahí a ese nivel, o lo que corrige ``doc`` dice que fue un error? ``at``: la fecha de la edición que lo mostraba. */
function lied(doc, e, dep, rank, at) {
  if (!e.deps.includes(dep) || rankIn(e, dep) < rank) return true;
  const rows = doc.corrections.filter((x) => x.key === e.key).flatMap((x) => x.rows);
  return rows.some((r) => r.dep === dep && r.kind === 'error' && partsOf(r).says < rank && at >= Date.parse(r.sent[0]) && at <= Date.parse(r.sent[1]));
}

/** «Nuevo aviso rojo… (suben a rojo: Piura y Tumbes)»: ese aviso les da ese nivel a los que nombra. */
function badTail(c, names) {
  const [, word, list] = String(c.text).match(/\(suben? a ([a-z]+): ([^)]+)\)/) || [];
  return word && Object.entries(names).some(([dep, name]) => list.split(/, | y /).includes(name) && rankIn(c, dep) !== RANK[word]);
}

/** El nivel con que el sitio mostraba ese aviso ahí. */
function shown(doc, { key, dep }) {
  const e = doc.events.find((x) => x.key === key && isActive(x));
  return e ? rankIn(e, dep) : 0;
}

/** ¿Esa edición anunció ahí más de lo que daba el aviso, y más de lo que dice la corrección (``floor``)? */
function says({ doc, truth }, { key, dep }, floor) {
  const mine = doc.recent.filter((r) => r.edition === doc.edition).flatMap((r) => changesOf(r).flatMap((c) => saidBy(c, r, doc)));
  return mine.some((c) => c.key === key && c.dep === dep && c.rank > Math.max(truth[key][dep], floor));
}

const DAY = 24 * HOUR;
const [DAYS, MONTHS] = [['dom', 'lun', 'mar', 'mié', 'jue', 'vie', 'sáb'], ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']];

/** «mié 11 nov, 00:00», en la hora de Lima. */
function dateText(t) {
  const d = new Date(t - 5 * HOUR);
  return `${DAYS[d.getUTCDay()]} ${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]}, ${d.toISOString().slice(11, 16)}`;
}

class Scenario {
  constructor(sc) {
    this.steps = sc.steps.map((s) => ({ ...s, t: Date.parse(s.t) }));
    this.origin = Date.parse(sc.start);
    this.orders = sc.orders;
    this.random = random(sc.seed + 1);
    this.start = this.steps[0].t;
    this.end = this.steps.at(-1).t;
    this.fails = this.random() < 0.35; // en uno de cada tres, Gmail falla a veces
    this.people = ['todo', 'importantes', 'diario', 'semanal'].flatMap((f, i) => PLACES.map((deps, j) => this.person(f, deps, i * 3 + j)));
    this.got = Object.fromEntries([FIXED, ...this.people.map((p) => p.email)].map((e) => [e, { said: [], fixes: new Map(), mailed: new Map() }]));
    this.state = {};
    this.paused = 0;
    this.settled = new Set();
    this.lost = new Set();
    this.level = {}; // {correo: {departamento: el nivel que esa persona cree que tiene}}
    this.doubts = {}; // {correo: {aviso|departamento: lo último que se le dijo, si fue «sin confirmar»}}
    this.running = {}; // {correo: {aviso que se le anunció en naranja o rojo y no sabe que terminó: la edición que se lo dijo}}
    const each = (make) => Object.fromEntries(Object.keys(this.got).map((e) => [e, make()]));
    this.seen = each(() => []); // {correo: las fechas de las ediciones que recibió}
    this.ahead = each(() => new Set()); // {correo: los departamentos de los que leyó qué viene y desde cuándo}
    this.unsure = each(() => new Set()); // {correo: los departamentos con un aviso del que leyó que no se pudo confirmar si sigue}
    this.wrong = [];
    this.count = { places: 0, extra: 0, ended: 0, endedUrgent: 0 };
  }

  person(frecuencia, deps, n) {
    const joined = this.random() < 0.6 ? 0 : this.start + this.random() * (this.end - this.start);
    return { id: n.toString(16).repeat(32), email: `${frecuencia}${n}@x.pe`, frecuencia, deps, baja: 'https://x/b', bajaPost: 'https://x/p', joined };
  }

  bad(what, ...where) { this.wrong.push([what, ...where].join(' ')); }

  /** Una hora del flujo. Un día después del último cambio todo vuelve a andar, para que no quede nada pendiente. */
  async hour(t) {
    const calm = t > this.end + 24 * HOUR;
    if (new Date(t - 5 * HOUR).getUTCHours() !== 7 && (calm || this.random() < 0.35)) return;
    if (this.paused <= 0 && this.random() < 0.02) this.paused = 1 + Math.floor(this.random() * 20);
    this.paused -= 1;
    await this.run(t, calm);
  }

  async run(t, calm) {
    const { doc } = this.steps.filter((s) => s.t <= t).at(-1);
    const cfg = { to: FIXED, bcc: '', send: calm || this.paused < 0, use_list: true, digest_hour: 7, max_age_hours: 1e6, site: 'https://x/', from_address: 'a@x.pe' };
    const subs = this.people.filter((p) => p.joined <= t);
    const out = await run('boletin', { Configuración: [cfg], 'Leer boletín': [{ statusCode: 200, data: doc }], 'Leer suscripciones': [{ statusCode: 200, data: { subs } }] }, this.state, t);
    // «<strong>Importante:</strong> Piura sube…»: sin la marca, cada frase empieza después de una etiqueta.
    for (const m of out.messages || []) m.html = m.html.replace(/<strong[^>]*>Importante:<\/strong> /g, '');
    if (out.send) await this.send(out, doc, t, calm);
    if (cfg.send && !this.state.outbox) this.check(doc);
  }

  async send(out, doc, t, calm) {
    const gmail = out.messages.map(() => (calm || !this.fails || this.random() > 0.12 ? { id: 'g' } : { error: 'x' }));
    out.messages.filter((m, i) => !gmail[i].error).forEach((m) => this.receive(m, doc));
    await run('boletin-guardar', { 'Decidir envío': [out], 'Repartir correos': out.messages, 'Enviar por Gmail': gmail }, this.state, t);
    const lost = (this.state.dead || []).filter((d) => Date.parse(d.at) === t).map((d) => d.id);
    out.messages.filter((m) => lost.includes(m.id)).forEach((m) => this.settle(m, doc));
  }

  /** Un correo que se dio por perdido después de tres intentos: el flujo lo avisa, y aquí no cuenta como olvidado. */
  settle(m, doc) {
    this.lost.add(m.to);
    for (const [x, r] of this.rows(m, doc)) this.settled.add(`${m.to}|${x.key}|${r.ref}`);
  }

  rows(m, doc) {
    const x = m.kind === 'Corrección' ? doc.corrections.find((y) => m.id.includes(`${y.key}|`)) : null;
    return x ? x.rows.map((r) => [x, r]) : [];
  }

  receive(m, doc) {
    const { said, fixes } = this.got[m.to];
    const rows = this.rows(m, doc);
    if (rows.length && !this.fails && this.repeats(m, rows, fixes)) this.bad('repetida', m.to, rows[0][0].id);
    for (const [x, r] of rows.filter(([, q]) => q.kind !== 'bien' && this.follows(m.to, q.dep))) {
      this.count.places += 1;
      this.count.extra += this.wrongFor(m.to, x, r).length ? 0 : 1;
    }
    for (const [x, r] of rows) fixes.set(`${x.key}|${r.dep}`, r.ref);
    const open = this.asked(m, rows);
    this.learn(m, doc, rows);
    this.follow(m, doc, rows);
    if (m.kind === 'Corrección') return;
    this.seen[m.to].push(doc.editionAt);
    for (const c of told(m, doc)) {
      if (!c.doubt) open[`${c.key}|${c.dep}`] = null;
      said.push({ ...c, at: Date.parse(doc.editionAt) });
      this.announces(c, m, doc);
    }
    this.reviews(m, doc);
  }

  /** Lo que se mira en cada correo de cambios, sin importar qué recibió antes esa persona. */
  reviews(m, doc) {
    this.drops(m, doc);
    this.ends(m, doc);
    this.arrives(m, doc);
    // Las guardadas alcanzan para todo el escenario: nunca falta una.
    if (m.html.includes('no alcanzó a cubrir')) this.bad('dice que faltan ediciones', m.to, m.kind, doc.edition);
  }

  /** ¿Es la misma corrección otra vez, o cuenta por los mismos lugares (los de su id) lo último que ya contó? Leer un lugar en la tabla de
   *  otra no basta: si después se respondió y volvió a la duda, el correo dice algo nuevo. */
  repeats(m, rows, fixes) {
    const { mailed } = this.got[m.to];
    const own = rows.map(([x, r]) => `${x.key}|${r.ref}`).filter((ref) => m.id.includes(ref));
    const [{ id, key }] = rows[0];
    const same = mailed.get(key) === id && rows.every(([, r]) => fixes.get(`${key}|${r.dep}`) === r.ref);
    const told = own.every((ref) => mailed.get(ref.slice(0, key.length + 3)) === ref);
    mailed.set(key, id);
    for (const ref of own) mailed.set(ref.slice(0, key.length + 3), ref);
    return same || told;
  }

  /** Las dudas que esa persona tiene abiertas. La tabla de una corrección va entera, pero el correo es por los lugares que lleva su id: la
   *  duda de otro va para quien recibió ese nivel. */
  asked(m, rows) {
    const open = this.doubts[m.to] ||= {};
    for (const [x, r] of rows) {
      if (r.kind !== 'duda') open[`${x.key}|${r.dep}`] = null;
      else if (m.id.includes(`${x.key}|${r.ref}`) && this.follows(m.to, r.dep)) open[`${x.key}|${r.dep}`] = r.ref;
    }
    return open;
  }

  /** El nivel que cree cada persona, por lo que lee: el boletín completo y la corrección dicen el de ahora; una frase del departamento, el
   *  suyo; la de un aviso solo puede subirlo, y que uno terminó no dice el nivel de ningún lugar. */
  learn(m, doc, rows) {
    const mine = this.level[m.to] ||= {};
    const now = Object.fromEntries(doc.segments.map((s) => [s.code, s]));
    if (isWhole(m)) for (const s of doc.segments) mine[s.code] = s.rank;
    for (const [, r] of rows) this.fixesUnsure(m, doc, now[r.dep]);
    // El correo de la corrección dice también lo que viene, como el boletín completo: «Piura, amarillo, luego naranja… llega a naranja desde…».
    for (const [, r] of rows) mine[r.dep] = Math.max(now[r.dep].rank, now[r.dep].rankLater || 0);
    for (const dep of wholeIn(m, rows, now)) this.ahead[m.to].add(dep);
    if (m.kind !== 'Corrección') this.reads(m, doc, mine);
  }

  /** El correo de la corrección dice el nivel de ahora de esos lugares, y si allí falta confirmar otro aviso. */
  fixesUnsure(m, doc, s) {
    const others = doc.unconfirmed.filter((a) => !m.id.includes(`${a.key}|`));
    if (!lostIn({ unconfirmed: others }, s, today(s)) || !this.follows(m.to, s.code)) return;
    if (new RegExp(`${FIRST}${s.name}[:,][^<]*no se pudo confirmar si sigue`).test(m.html)) this.unsure[m.to].add(s.code);
    else this.bad('la corrección calla lo que no se pudo confirmar', m.to, s.name);
  }

  /** Los avisos que esa persona cree vigentes, si supo de ellos en naranja o rojo: por la frase del aviso, o por el boletín completo. */
  follow(m, doc, rows) {
    const mine = this.running[m.to] ||= new Map();
    const high = (x) => x.deps.some((d) => this.follows(m.to, d) && rankIn(x, d) >= 2);
    if (m.kind === 'Corrección') rows.filter(([, r]) => r.kind === 'error' && !partsOf(r).says).forEach(([x]) => mine.delete(x.key));
    else if (!/Qué cambió desde/.test(m.html)) this.running[m.to] = new Map(doc.events.filter((e) => isActive(e) && high(e)).map((e) => [e.key, doc.editionAt]));
    else {
      const lines = doc.recent.flatMap((r) => r.changes).filter((c) => c.key && c.tier !== 'correccion');
      lines.filter((c) => isEnd(c) && m.html.includes(esc((c.base || c.text).replace(/\.$/, '')))).forEach((c) => mine.delete(c.key));
      lines.filter((c) => !isEnd(c) && inMail(m, c) && high(c)).forEach((c) => mine.set(c.key, doc.editionAt));
    }
  }

  /** Un aviso que se le anunció en naranja o rojo y que después se canceló: algún correo le dijo «Cancelado». A quien pidió solo los
   *  importantes le toca si esa línea lo es. Uno que en medio salió del sitio sin más y volvió se cuenta como otro, y solo se dice la baja. De
   *  un «vuelve a regir» que se retiró con su edición habla la corrección, no una cancelación de antes. */
  cancelled(p, doc) {
    const lines = doc.recent.flatMap((r) => r.changes.filter((c) => /^aviso-/.test(c.rule)).map((c) => ({ r, c })));
    for (const [key, at] of this.running[p.email] || []) {
      const { r, c } = lines.find((x) => (x.c.key || x.c.said?.key) === key) || {}; // de una corregida entera queda la clave en ``said``
      if (c?.rule === 'aviso-cancelado' && this.concerns(p, c) && at < r.at && this.stays(key, at, r.at)) this.bad('no supo que se canceló', p.email, p.frecuencia, key, r.edition);
    }
  }

  concerns(p, c) { return c.deps.some((d) => this.follows(p.email, d)) && (p.frecuencia !== 'importantes' || c.tier === 'inmediata'); }

  /** ¿Estuvo ese aviso en el sitio, vigente o cerrado, en todas las ediciones entre esas dos fechas? */
  stays(key, from, to) {
    return this.steps.filter((s) => s.doc.editionAt >= from && s.doc.editionAt < to).every((s) => s.doc.events.some((e) => e.key === key));
  }

  /** Quien leyó una edición que después se retiró: algún correo le dijo, con su fecha, el naranja o el rojo que viene en sus lugares, si
   *  siguió viniendo desde la primera edición después de volver atrás. */
  wentBack(p, doc) {
    const kept = (d) => new Set(d.recent.map((r) => r.at));
    const i = this.steps.findLastIndex((s, n) => n > 0 && !kept(s.doc).has(this.steps[n - 1].doc.editionAt) && this.steps[n - 1].doc.editionAt !== s.doc.editionAt);
    if (i < 0) return;
    const after = this.steps.slice(i).map((s) => s.doc), withdrawn = this.steps[i - 1].doc.editionAt;
    if (!this.seen[p.email].includes(withdrawn)) return;
    const comes = (d, code) => { const s = d.segments.find((q) => q.code === code); return (s.now === false ? s.rank : s.rankLater || 0) >= 2; };
    for (const s of doc.segments.filter((q) => this.follows(p.email, q.code) && after.every((d) => comes(d, q.code)))) {
      if (!this.ahead[p.email].has(s.code)) this.bad('no supo lo que viene tras volver atrás', p.email, p.frecuencia, s.code, s.coming);
    }
  }

  reads(m, doc, mine) {
    for (const c of doc.recent.flatMap((r) => r.changes).filter((q) => q.key && q.tier !== 'correccion' && inMail(m, q))) {
      for (const s of doc.segments.filter((x) => c.deps.includes(x.code) && (rankIn(c, x.code) === c.rank || c.text.includes(x.name)))) mine[s.code] = Math.max(mine[s.code] ?? -1, rankIn(c, s.code));
    }
    for (const s of doc.segments) this.readsUnsure(m, doc, s, mine);
    for (const s of doc.segments) this.readsPlace(m, s, mine);
  }

  readsPlace(m, s, mine) {
    if (saysComing(m, s)) this.ahead[m.to].add(s.code);
    const here = levelNow(m, s.name);
    if (here) mine[s.code] = here;
    const [, sube, hoy, llega, rest] = m.html.match(new RegExp(`${about(s.name)}(?: (?:sube|baja)(?: de (?:sin )?[a-z]+)? a ((?:sin )?[a-z]+)|: ([a-z ]+);| llegan? a ([a-z]+) )([^<]*)`)) || [];
    const word = sube || comingWord(hoy, rest) || llega;
    if (word) mine[s.code] = RANK[word] || 0;
    if (word && !/Sin confirmar/.test(rest)) this.closes(m.to, s.code);
  }

  /** ¿Recibe también los cambios menores de ese lugar? Que un aviso no se pudo confirmar es uno. */
  digests(email, dep) { return !email.startsWith('importantes') && this.follows(email, dep); }

  /** Un aviso que nadie pudo volver a leer: nunca «baja» para quien no sabe todavía que falta confirmarlo, ni «no se pudo confirmar» si hoy
   *  se leyó. */
  readsUnsure(m, doc, s, mine) {
    const told = this.unsure[m.to], lost = lostIn(doc, s);
    const [was, , read] = m.html.match(unsure(s.name)) || [];
    if (was) mine[s.code] = RANK[read] || 0;
    if (was || new RegExp(`${about(s.name)}: no se pudo confirmar si sigue su aviso`).test(m.html)) this.hearsUnsure(m, s, doc);
    else this.backUnsure(m, doc, s);
    if (new RegExp(`${s.name}[^<]* Después no se pudo confirmar si sigue\\.`).test(m.html)) this.hearsUnsure(m, s, doc);
    if (!lost) told.delete(s.code);
    else if (!told.has(s.code) && mine[s.code] >= lost) this.calms(m, s);
  }

  /** El primer correo después de volver a una publicación anterior dice lo que falta confirmar, aunque venga un nivel más alto. */
  backUnsure(m, doc, s) {
    const calls = /El sitio volvió a una publicación anterior/.test(m.html) && this.follows(m.to, s.code);
    if (calls && lostIn(doc, s, today(s)) >= 2) this.bad('al volver atrás calla lo que no se pudo confirmar', m.to, s.name);
  }

  hearsUnsure(m, s, doc) {
    this.unsure[m.to].add(s.code);
    if (!doc.sources.failed.length) this.bad('dice sin confirmar lo que ya se leyó', m.to, m.kind, s.name);
  }

  calms(m, s) {
    if (this.digests(m.to, s.code) && new RegExp(`[ (]${s.name} baja `).test(m.html)) this.bad('dice «baja» de lo que nadie pudo confirmar', m.to, m.kind, s.name);
  }

  closes(email, dep) {
    const open = this.doubts[email];
    for (const k of Object.keys(open).filter((x) => x.endsWith(`|${dep}`))) open[k] = null;
  }

  /** El nivel más alto de un departamento ese día, según lo que el sitio leyó de los avisos (no lo que calculó el boletín). */
  levelOn(step, dep, day) { return Math.max(0, ...step.days.map((byDay) => byDay[day]?.[dep] || 0)); }

  /** «Piura: amarillo; llega a rojo desde mié 11 nov, 00:00»: hoy es amarillo, el rojo es lo más alto que viene y empieza ahí. */
  arrives(m, doc) {
    const code = Object.fromEntries(doc.segments.map((s) => [s.name, s.code]));
    const step = this.steps.find((s) => s.doc === doc);
    const today = Math.floor((Date.parse(doc.cutoff) - this.origin) / DAY);
    for (const [, name, only, fell, word, when] of m.html.matchAll(/(?:>|\(|; |\. )([^<>:;().]+?)(?:: ([a-z ]+);| baja a ([a-z ]+) y)? llegan? a ([a-z]+) desde ([^<:]+:\d\d)/g)) {
      const now = (only || fell)?.replace(/^(sin avisos hoy|no se pudo confirmar si sigue su aviso [a-z ]+)$/, 'sin avisos');
      for (const one of name.split(/, | y /).filter((x) => x in code)) this.comes(m, { name: one, now, word, when }, (i) => this.levelOn(step, code[one], today + i), today);
    }
  }

  comes(m, { name, now, word, when }, level, today) {
    const days = Array.from({ length: 14 - today }, (_, i) => level(i));
    const top = Math.max(...days);
    const start = dateText(this.origin + (today + days.indexOf(top)) * DAY);
    if (WORD[top] !== word || when !== start || (now ? (WORD[days[0]] || 'sin avisos') !== now : days[0] > 0)) this.bad('anuncia lo que no viene', m.to, m.kind, name, now, word, when, start);
  }

  /** Al final, cuando ya salió todo: nadie cree que un departamento tiene menos nivel que el naranja o el rojo que tiene, ni se quedó con una
   *  duda que ya tiene respuesta. */
  finish() {
    const { doc } = this.steps.at(-1);
    // Con el sitio todavía en una publicación anterior no sale ningún correo: lo dice la edición siguiente.
    if (this.steps.some((s) => s.doc.editionAt > doc.editionAt)) return;
    for (const p of [{ email: FIXED }, ...this.people].filter((q) => !this.lost.has(q.email) && this.level[q.email])) {
      for (const s of doc.segments.filter((q) => q.rank >= 2 && this.follows(p.email, q.code))) {
        if ((this.level[p.email][s.code] ?? -1) < s.rank) this.bad('no supo que subió', p.email, s.code, s.rank, this.level[p.email][s.code]);
      }
      this.confirmed(p, doc);
      this.ended(p.email, doc);
      this.answered(p.email, doc);
      this.cancelled(p, doc);
      this.wentBack(p, doc);
    }
  }

  /** Quien cree vigente un nivel que nadie pudo volver a leer sabe que falta confirmarlo. A quien pidió solo los importantes se le dice con el
   *  próximo cambio importante de ese lugar. */
  confirmed(p, doc) {
    for (const s of doc.segments.filter((q) => lostIn(doc, q) && this.digests(p.email, q.code))) {
      if (this.level[p.email][s.code] >= lostIn(doc, s) && !this.unsure[p.email].has(s.code)) this.bad('no supo que falta confirmar', p.email, p.frecuencia, s.code);
    }
  }

  /** Quien se queda creyendo un naranja o un rojo que ya no está, ni viene, ni falta confirmar. Se cuenta y no es una falla: le dice que hay
   *  más peligro del que hay (T54). Aparte, quien pidió solo los importantes: una baja no lo es, y no se le manda (``endedUrgent``). */
  ended(email, doc) {
    const which = email.startsWith('importantes') ? 'endedUrgent' : 'ended';
    for (const s of doc.segments.filter((q) => this.follows(email, q.code))) {
      const most = Math.max(s.rank, s.rankLater || 0, lostIn(doc, s)), believed = this.level[email][s.code];
      if (believed >= 2 && believed > most) this.count[which] += 1;
    }
  }

  /** Si el sitio retiró la respuesta porque volvió a leer mal ese aviso, ya no la da. */
  answered(email, doc) {
    const shown = new Set(doc.corrections.flatMap((x) => x.rows.map((r) => r.ref)));
    for (const [place, ref] of Object.entries(this.doubts[email] || {}).filter(([, r]) => r)) {
      const [key, dep] = place.split('|');
      const last = this.orders.filter((o) => o.key === key && o.dep === dep && doc.state.corrections.includes(o.id)).at(-1);
      if (last && last.says !== 'sin-confirmar' && shown.has(last.ref)) this.bad('se quedó con la duda', email, last.id, ref, last.ref);
    }
  }

  follows(email, dep) {
    const p = this.people.find((q) => q.email === email);
    return !p || !p.deps.length || p.deps.includes(dep);
  }

  /** «Piura baja de rojo a amarillo»: algún aviso le dio de verdad ese nivel a Piura, o esa edición todavía no sabe que fue un error. */
  drops(m, doc) {
    const code = Object.fromEntries(doc.segments.map((s) => [s.name, s.code]));
    for (const [, name, word] of m.html.matchAll(/>([^<>]+?) baja de (rojo|naranja|amarillo) a /g)) {
      const ever = this.steps.filter((s) => s.t <= Date.parse(doc.cutoff)).some((s) => s.doc.events.some((e) => !lied(doc, e, code[name], RANK[word], Date.parse(s.doc.editionAt))));
      if (!ever) this.bad('baja de un nivel que no tuvo', m.to, m.kind, name, word);
    }
  }

  /** «Piura baja de rojo a amarillo» en un correo que sale tarde: ese tiene que ser el nivel de ahora, no el de una edición ya pasada. */
  ends(m, doc) {
    const now = Object.fromEntries(doc.segments.map((s) => [s.name, s.rank]));
    const names = Object.fromEntries(doc.segments.map((s) => [s.code, s.name]));
    for (const c of doc.recent.flatMap((r) => r.changes).filter((q) => q.key && m.html.includes(esc(q.text)) && badTail(q, names))) this.bad('dice un nivel que ese aviso no da ahí', m.to, m.kind, c.text.slice(-60));
    for (const [, name, word] of m.html.matchAll(/(?:>|\(|; )([^<>;()]+?) (?:(?:sube|baja) de (?:sin )?[a-z]+|baja) a ((?:sin )?[a-z]+)/g)) {
      if (name in now && (WORD[now[name]] || (now[name] ? 'sin avisos' : 'sin nivel')) !== word) this.bad('dice un nivel que ya no es', m.to, m.kind, name, word);
    }
  }

  /** ¿Es de las fechas del error? Lo de antes también, si es el mismo error: entonces la corrección está mal fechada. */
  dated(at, c, r) {
    const [first, last] = r.sent.map((s) => Date.parse(s));
    return at <= last && (at >= first || (r.kind === 'error' && this.sameError(at, first, c, floorOf(r))));
  }

  /** ¿El sitio mostró de más ahí desde que una edición lo dijo, en ``at`` o antes, hasta ``first``? Si en medio mostró lo cierto, era
   *  otro error. Lo que ninguna edición dijo no lo sabe la orden (T54). */
  sameError(at, first, c, floor) {
    const steps = this.steps.filter((s) => s.t <= first);
    const run = steps.slice(steps.findLastIndex((s) => shown(s.doc, c) <= (s.truth[c.key]?.[c.dep] || 0)) + 1);
    return run.some((s) => s.t <= at && says(s, c, floor));
  }

  /** ¿El correo da por bueno algo que esa misma edición corrige o pone en duda? */
  announces(c, m, doc) {
    const x = doc.corrections.find((y) => y.key === c.key);
    const r = x && x.rows.find((q) => q.dep === c.dep);
    if (!r || c.still || c.rank <= floorOf(r) || !this.dated(c.when, c, r)) return;
    if (r.kind === 'error') this.bad('anuncia lo corregido', m.to, m.kind, r.ref);
    if (r.kind === 'duda' && !doubted(m)) this.bad('anuncia la duda sin decirlo', m.to, m.kind, r.ref);
  }

  /** Terminada una revisión, quien recibió algo equivocado o dudoso ya tiene que tener su corrección. */
  check(doc) {
    for (const x of doc.corrections) {
      for (const r of x.rows.filter((q) => q.kind !== 'bien')) {
        for (const p of [{ email: FIXED, deps: [] }, ...this.people].filter((q) => !q.deps.length || q.deps.includes(r.dep))) this.missing(p.email, x, r);
      }
    }
  }

  /** Lo equivocado o dudoso que recibió esa persona de ese lugar. */
  wrongFor(email, x, r) {
    return this.got[email].said.filter((c) => c.key === x.key && c.dep === r.dep && c.rank > floorOf(r) && this.dated(c.at, c, r));
  }

  missing(email, x, r) {
    const { fixes } = this.got[email];
    // Lo último que se le dijo de ese lugar: un aviso posterior que ya lleva «Sin confirmar» también cuenta la duda.
    const here = this.wrongFor(email, x, r);
    const had = here.length > 0 && !(r.kind === 'duda' && here.at(-1).doubt);
    const id = `${email}|${x.key}|${r.ref}`;
    if (!had || this.settled.has(id) || fixes.get(`${x.key}|${r.dep}`) === r.ref) return;
    this.settled.add(id);
    this.bad('recibió el error y no la corrección', email, x.id, r.ref);
  }
}

// ``places``: departamentos corregidos o puestos en duda que le llegaron a alguien; ``extra``: los de quien no había recibido ese nivel (T54).
// ``ended``: departamentos en que alguien se quedó creyendo un nivel que ya no está; ``endedIn``: en cuántas secuencias pasó. ``Urgent``: a quien pidió solo los
// importantes.
const out = { mails: 0, corrections: 0, places: 0, extra: 0, ended: 0, endedIn: 0, endedUrgent: 0, endedUrgentIn: 0, wrong: [] };
for await (const line of createInterface({ input: createReadStream(process.argv[2]) })) {
  const sc = JSON.parse(line);
  const s = new Scenario(sc);
  for (let t = s.start + 0.3 * HOUR; t < s.end + 9 * DAY; t += HOUR) await s.hour(t);
  s.finish();
  out.mails += Object.values(s.got).reduce((n, g) => n + g.said.length, 0);
  out.corrections += Object.values(s.got).reduce((n, g) => n + g.fixes.size, 0);
  for (const k of Object.keys(s.count)) out[k] += s.count[k];
  out.endedIn += s.count.ended ? 1 : 0;
  out.endedUrgentIn += s.count.endedUrgent ? 1 : 0;
  out.wrong.push(...s.wrong.map((w) => `${sc.seed}: ${w}`));
}
console.log(JSON.stringify(out));
