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

const rankIn = (x, dep) => (x.depRanks ? x.depRanks[dep] || 0 : x.rank || 0);
const doubted = (m) => /Sin confirmar/.test(m.html);
const partsOf = (row) => { const [, said, says] = row.ref.split(':'); return { said: RANK[said], says: RANK[says] || 0 }; };
/** Desde qué nivel lo que se dijo de ese lugar está mal, o en duda. */
const floorOf = (row) => (row.kind === 'error' ? partsOf(row).says : partsOf(row).said - 1);

/** Lo que dice un cambio: de qué aviso, dónde y con qué nivel. ``when``: desde cuándo lo dice así. */
function saidBy(c, edition, doc) {
  const when = Date.parse(c.correctedAt || edition.at);
  if (c.key) return (c.deps || []).map((dep) => ({ key: c.key, dep, rank: rankIn(c, dep), when, doubt: Boolean(c.doubt) }));
  // «Piura sube a naranja» sigue siendo cierto si otro aviso lo tiene en ese nivel.
  const still = doc.segments.some((s) => s.code === c.dep && s.rank >= c.rank);
  return (c.events || []).map((key) => ({ key, dep: c.dep, rank: c.rank, when, doubt: Boolean(c.doubt), still }));
}

/** Los cambios que cuenta un correo. n8n junta los de un departamento en una frase nueva («Piura sube de sin avisos a rojo»): dice lo
 * del último que lo dejó en ese nivel. */
function changesIn(m, doc) {
  const names = Object.fromEntries(doc.segments.map((s) => [s.code, s.name]));
  const joined = new Set();
  return doc.recent.flatMap((r) => r.changes.map((c) => ({ c, r }))).filter(({ c }) => {
    if (c.tier === 'correccion') return false;
    if (!/^departamento-/.test(c.rule)) return m.html.includes(esc(c.text));
    const says = `${c.dep}:${c.rank}`;
    if (joined.has(says) || !new RegExp(`${names[c.dep]} (sube|baja) de (sin )?[a-z]+ a ${WORD[c.rank]}`).test(m.html)) return false;
    joined.add(says);
    return true;
  });
}

/** Lo que le dice un correo a quien lo recibe: el boletín completo, o los cambios que cuenta. */
function told(m, doc) {
  if (m.kind === 'Bienvenida' || !/Qué cambió desde/.test(m.html)) {
    return doc.events.filter((e) => e.phase !== 'cancelado').flatMap((e) => e.deps.map((dep) => ({ key: e.key, dep, rank: rankIn(e, dep), when: Date.parse(doc.editionAt), doubt: doubted(m), still: true })));
  }
  return changesIn(m, doc).flatMap(({ c, r }) => saidBy(c, r, doc));
}

/** ¿Ese aviso no llegaba ahí a ese nivel, o lo que corrige ``doc`` dice que fue un error? ``at``: la fecha de la edición que lo mostraba. */
function lied(doc, e, dep, rank, at) {
  if (!e.deps.includes(dep) || rankIn(e, dep) < rank) return true;
  const rows = doc.corrections.filter((x) => x.key === e.key).flatMap((x) => x.rows);
  return rows.some((r) => r.dep === dep && r.kind === 'error' && partsOf(r).says < rank && at >= Date.parse(r.sent[0]) && at <= Date.parse(r.sent[1]));
}

/** El nivel con que el sitio mostraba ese aviso ahí. */
function shown(doc, { key, dep }) {
  const e = doc.events.find((x) => x.key === key && x.phase !== 'cancelado');
  return e ? rankIn(e, dep) : 0;
}

/** ¿Esa edición anunció ahí más de lo que daba el aviso? */
function says({ doc, truth }, { key, dep }) {
  const mine = doc.recent.filter((r) => r.edition === doc.edition).flatMap((r) => r.changes.flatMap((c) => saidBy(c, r, doc)));
  return mine.some((c) => c.key === key && c.dep === dep && c.rank > truth[key][dep]);
}

class Scenario {
  constructor(sc) {
    this.steps = sc.steps.map((s) => ({ ...s, t: Date.parse(s.t) }));
    this.random = random(sc.seed + 1);
    this.start = this.steps[0].t;
    this.end = this.steps.at(-1).t;
    this.fails = this.random() < 0.35; // en uno de cada tres, Gmail falla a veces
    this.people = ['todo', 'importantes', 'diario', 'semanal'].flatMap((f, i) => PLACES.map((deps, j) => this.person(f, deps, i * 3 + j)));
    this.got = Object.fromEntries([FIXED, ...this.people.map((p) => p.email)].map((e) => [e, { said: [], fixes: new Map() }]));
    this.state = {};
    this.paused = 0;
    this.settled = new Set();
    this.wrong = [];
    this.count = { places: 0, extra: 0 };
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
    for (const [x, r] of this.rows(m, doc)) this.settled.add(`${m.to}|${x.key}|${r.ref}`);
  }

  rows(m, doc) {
    const x = m.kind === 'Corrección' ? doc.corrections.find((y) => m.id.includes(`${y.key}|`)) : null;
    return x ? x.rows.map((r) => [x, r]) : [];
  }

  receive(m, doc) {
    const { said, fixes } = this.got[m.to];
    const rows = this.rows(m, doc);
    if (rows.length && !this.fails && rows.every(([x, r]) => fixes.get(`${x.key}|${r.dep}`) === r.ref)) this.bad('repetida', m.to, rows[0][0].id);
    for (const [x, r] of rows.filter(([, q]) => q.kind !== 'bien' && this.follows(m.to, q.dep))) {
      this.count.places += 1;
      this.count.extra += this.wrongFor(m.to, x, r).length ? 0 : 1;
    }
    for (const [x, r] of rows) fixes.set(`${x.key}|${r.dep}`, r.ref);
    if (m.kind === 'Corrección') return;
    for (const c of told(m, doc)) {
      said.push({ ...c, at: Date.parse(doc.editionAt) });
      this.announces(c, m, doc);
    }
    this.drops(m, doc);
    this.ends(m, doc);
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
    for (const [, name, word] of m.html.matchAll(/>([^<>]+?) (?:sube|baja) de (?:sin )?[a-z]+ a ((?:sin )?[a-z]+)/g)) {
      if (name in now && (WORD[now[name]] || (now[name] ? 'sin avisos' : 'sin nivel')) !== word) this.bad('dice un nivel que ya no es', m.to, m.kind, name, word);
    }
  }

  /** ¿Es de las fechas del error? Lo de antes también, si es el mismo error: entonces la corrección está mal fechada. */
  dated(at, c, r) {
    const [first, last] = r.sent.map((s) => Date.parse(s));
    return at <= last && (at >= first || (r.kind === 'error' && this.sameError(at, first, c)));
  }

  /** ¿El sitio mostró de más ahí desde que una edición lo dijo, en ``at`` o antes, hasta ``first``? Si en medio mostró lo cierto, era
   *  otro error. Lo que ninguna edición dijo no lo sabe la orden (T30). */
  sameError(at, first, c) {
    const steps = this.steps.filter((s) => s.t <= first);
    const run = steps.slice(steps.findLastIndex((s) => shown(s.doc, c) <= (s.truth[c.key]?.[c.dep] || 0)) + 1);
    return run.some((s) => s.t <= at && says(s, c));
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

// ``places``: departamentos corregidos o puestos en duda que le llegaron a alguien; ``extra``: los de quien no había recibido ese nivel (T30).
const out = { mails: 0, corrections: 0, places: 0, extra: 0, wrong: [] };
for await (const line of createInterface({ input: createReadStream(process.argv[2]) })) {
  const sc = JSON.parse(line);
  const s = new Scenario(sc);
  for (let t = s.start + 0.3 * HOUR; t < s.end + 9 * 24 * HOUR; t += HOUR) await s.hour(t);
  out.mails += Object.values(s.got).reduce((n, g) => n + g.said.length, 0);
  out.corrections += Object.values(s.got).reduce((n, g) => n + g.fixes.size, 0);
  for (const k of Object.keys(s.count)) out[k] += s.count[k];
  out.wrong.push(...s.wrong.map((w) => `${sc.seed}: ${w}`));
}
console.log(JSON.stringify(out));
