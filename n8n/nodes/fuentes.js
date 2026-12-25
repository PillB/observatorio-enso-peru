// Lista de URL a descargar, del registro de fuentes (registry/sources.json,
// «enso-source-registry/1»). Usa el registro leído de GitHub por el nodo
// «Leer registro» y, si no se pudo leer, la copia incluida al construir el
// flujo. Cada fuente aporta su URL y sus URL alternativas (réplicas): el
// pipeline pide cada una por separado y busca la copia por URL exacta.
const cfg = $('Configuración').first().json;
const EMBEDDED = __REGISTRY__;
const SCHEMA = 'enso-source-registry/1';
let registry = null;
let origin = '';
let prev = {};
try { prev = $('Leer registro').first().json; } catch (e) { /* el flujo de validación no lee el registro */ }
// Con «Response Format: Text» n8n deja el cuerpo en «data» (en algunas versiones, en «body»).
const prevBody = prev.data !== undefined ? prev.data : prev.body;
if (prev.statusCode === 200 && prevBody) {
  try {
    const j = typeof prevBody === 'string' ? JSON.parse(prevBody) : prevBody;
    if (j && j.schema === SCHEMA && Array.isArray(j.sources) && j.sources.length) {
      registry = j;
      origin = `GitHub ${cfg.repo}@${cfg.registry_ref}:${cfg.registry_path} (${j.generated_at || 'sin fecha'})`;
    }
  } catch (e) { /* se usa la copia incluida */ }
}
if (!registry) {
  registry = EMBEDDED;
  origin = `incluido en el flujo (versión __VERSION__, registro del ${EMBEDDED.generated_at || 'sin fecha'})`;
}
const year = new Intl.DateTimeFormat('en', { timeZone: 'America/Lima', year: 'numeric' }).format(new Date());
const only = String(cfg.only || '').trim();
const scope = String(cfg.scope || 'todas');
// Terminación de la URL (extensión), o la ruta completa si no tiene extensión.
const ext = (u) => {
  const path = String(u).split(/[?#]/)[0].replace(/^https?:\/\//i, '');
  return ((path.match(/\.([a-z0-9]{2,5})$/i) || [])[1] || path).toLowerCase();
};
const seen = new Set();
const out = [];
// robots.txt que hay que leer antes de pedir las URL «robots: unknown», uno por servidor.
const robotsByOrigin = new Map();
for (const s of registry.sources) {
  if (only && !s.id.includes(only) && s.group !== only) continue;
  // Una fuente con «n8n: false» no se pide en ningún alcance: n8n no la
  // atiende (p. ej. no verifica su certificado) y su medición no diría nada
  // de la red.
  if (s.n8n === false) continue;
  const sourceRule = { status: s.geoblock && s.geoblock.status, channels: s.channels || [] };
  const urls = [s.url, ...(s.alt_urls || [])];
  urls.forEach((raw, k) => {
    const url = String(raw).replace('{year}', year);
    // Una alternativa es a veces otra cosa (el listado HTML de una API JSON):
    // conserva el tipo esperado solo si la URL termina igual que la principal
    // (misma extensión o, sin extensión, la misma dirección).
    // El registro trae «alt_expect» (alineado con alt_urls); en registros
    // anteriores se deduce por la terminación.
    const altExpect = k && Array.isArray(s.alt_expect) ? s.alt_expect[k - 1] : null;
    const expect = altExpect || (!k || ext(url) === ext(s.url) ? s.expect || 'any' : 'any');
    if (seen.has(url)) return;
    // Canales por URL (registro «by_url»); si la URL no figura, valen los de
    // la fuente. Sin canales o con robots.txt en contra, no se pide nunca.
    // «n8n»: solo lo que el registro asigna a n8n (p. ej. no el portal del
    // ENFEN, que solo responde desde el Perú). «todas»: también mide el resto.
    const u = s.by_url && s.by_url[raw] && Array.isArray(s.by_url[raw].channels) ? s.by_url[raw] : sourceRule;
    // Lectores de feeds («reader»): las lee solo el pipeline, como un lector
    // de RSS, y n8n no las pide en ningún alcance. Tampoco lo que robots.txt
    // no permite: el registro ya aplica la excepción de las entidades públicas
    // del Perú («allowed»), y lo que sigue «disallowed» en una de ellas es una
    // redirección a otro servidor que lo prohíbe. Se comparan los valores
    // explícitos para que un registro anterior, sin «robots», siga sirviendo.
    if (!u.channels.length || u.status === 'robots-disallowed' || u.reader) return;
    if (u.robots === 'disallowed') return;
    if (scope === 'n8n' && !u.channels.includes('n8n')) return;
    seen.add(url);
    const target = {
      id: k ? `${s.id}#${k + 1}` : s.id, group: s.group, name: s.name, url, expect,
      follow: k === 0 && s.follow ? s.follow : null, channels: u.channels, pass: 1, registry: origin,
    };
    if (u.crawl_delay != null) target.crawl_delay = u.crawl_delay;
    // Nadie pudo leer su robots.txt al medir («unknown»): primero se lee aquí
    // (nodo «Analizar»), y la URL se pide en la segunda pasada solo si lo permite.
    // Con «hop» (la URL redirige ahí y el robots.txt de ese servidor no respondió
    // al medir), se lee el robots.txt del destino y se juzga la ruta del destino.
    if (u.robots === 'unknown') {
      if (u.hop) target.hop = u.hop;
      // Sin «URL»: el nodo Code de n8n no la tiene.
      const m = /^(https?:\/\/([^/?#]+))/i.exec(u.hop || url);
      if (!m) return;
      const base = m[1].toLowerCase();
      const host = m[2].toLowerCase();
      let r = robotsByOrigin.get(base);
      if (!r) {
        r = { id: `robots:${host}`, group: s.group, name: `robots.txt de ${host}`, url: `${base}/robots.txt`,
          expect: 'any', role: 'robots', deferred: [], pass: 1, registry: origin };
        if (u.crawl_delay != null) r.crawl_delay = u.crawl_delay;
        robotsByOrigin.set(base, r);
        out.push({ json: r });
      }
      r.deferred.push(target);
      return;
    }
    out.push({ json: target });
  });
}
// Un registro que cambió de forma podría dejar la corrida sin fuentes y
// terminar «bien» sin descargar nada: mejor fallar y que avise n8n.
if (!out.length) {
  throw new Error(`Ninguna fuente para descargar (alcance «${scope}»${only ? `, filtro «${only}»` : ''}; registro: ${origin}). Revisar registry/sources.json o la configuración.`);
}
// Las URL se bajan de a una: se intercalan los servidores (una de cada uno por
// vuelta) para no pedir seguido al mismo, y entre dos peticiones al mismo
// servidor público del Perú se espera su Crawl-delay o 1 s (nodo «Pausa»).
const hostOf = (u) => ((/^https?:\/\/([^/?#]+)/i.exec(u) || [])[1] || '').toLowerCase();
const queues = new Map();
for (const it of out) {
  const h = hostOf(it.json.url);
  if (!queues.has(h)) queues.set(h, []);
  queues.get(h).push(it);
}
// «shard» = «i/n»: esta corrida pide solo una de n partes de los servidores.
// Cada servidor va entero a una parte (así su pausa se respeta) y las partes se
// equilibran por lo que tardan: de mayor a menor, cada servidor a la parte con
// menos carga. Una URL que solo responde desde el Perú agota aquí los 60 s de
// espera, dos veces (también en la segunda pasada), y vale por muchas de las
// que contestan en un segundo: contadas igual, el 24-12-2026 una parte tardaba
// 19 min y las otras tres, 2 a 4. Todas las partes calculan el mismo reparto,
// así que juntas piden todo y sin repetir.
const shard = /^(\d+)\/(\d+)$/.exec(String(cfg.shard || '').trim());
if (String(cfg.shard || '').trim() && !(shard && Number(shard[2]) >= 1 && Number(shard[1]) < Number(shard[2]))) throw new Error(`Parte inválida: «${cfg.shard}»`);
const partOf = new Map();
if (shard) {
  const load = new Array(Number(shard[2])).fill(0);
  const costOf = (j) => ((j.channels || []).length && j.channels.every((c) => c === 'peru-server') ? 60 : 1);
  const hosts = [...queues.entries()].map(([h, q]) => [h, q.reduce((n, it) => n + costOf(it.json), 0)])
    .sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1));
  for (const [h, cost] of hosts) {
    const k = load.indexOf(Math.min(...load));
    partOf.set(h, k);
    load[k] += cost;
  }
}
const mine = (h) => !shard || partOf.get(h) === Number(shard[1]);
const spread = [];
const kept = [...queues.entries()].filter(([h]) => mine(h)).map(([, q]) => q);
const total = kept.reduce((n, q) => n + q.length, 0);
while (spread.length < total) {
  for (const q of kept) if (q.length) spread.push(q.shift());
}
if (!spread.length) {
  throw new Error(`Ninguna fuente para descargar en la parte ${cfg.shard} (alcance «${scope}»; registro: ${origin}).`);
}
pacing(spread.map((it) => it.json)).forEach((p, i) => { spread[i].json.pause_s = p; });
return spread;
