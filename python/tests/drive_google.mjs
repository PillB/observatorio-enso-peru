// Un Google de mentira para probar la puerta de verdad: corre tools/drive_puerta.js tal como se pega en script.google.com, con lo que esa página le da
// (UrlFetchApp, LockService…) y un Google Drive en la memoria. Lee una orden por línea y contesta en una línea; quien lo usa es tests/drive_mentira.py.
//
// Lo que imita de Drive sale de su documentación: las búsquedas, la huella sha256Checksum, los motivos de cada error, que la papelera alcanza a lo de
// adentro, y que lo recién creado puede tardar en aparecer en una búsqueda.
import { createHash, randomUUID } from 'node:crypto';
import { createInterface } from 'node:readline';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

let g; // el Google de esta prueba

const firmados = (b) => Array.from(new Int8Array(b.buffer, b.byteOffset, b.length));
const huella = (b) => createHash('sha256').update(b).digest('hex');
const blob = (x) => ({ getBytes: () => firmados(Buffer.from(x)) });

const error = (codigo, motivo) => ({ codigo, cuerpo: Buffer.from(JSON.stringify({ error: { code: codigo, message: `de mentira: ${motivo}`, errors: [{ reason: motivo }] } })) });
const bien = (o) => ({ codigo: 200, cuerpo: Buffer.from(JSON.stringify(o)) });
const enPapelera = (f) => Boolean(f) && (f.trashed || (f.parents || []).some((p) => enPapelera(g.archivos.get(p))));
const ve = (f) => ({ ...f, datos: undefined, trashed: enPapelera(f), ...(g.sinHuella ? { sha256Checksum: undefined } : {}) });

const CONDICIONES = [
  [/^appProperties has \{ key='([^']*)' and value='([^']*)' \}$/, (f, k, v) => (f.appProperties || {})[k] === v],
  [/^trashed = false$/, (f) => !enPapelera(f)],
  [/^mimeType != '([^']*)'$/, (f, t) => f.mimeType !== t],
];

function cumple(f, condicion) {
  for (const [forma, mira] of CONDICIONES) {
    const m = forma.exec(condicion);
    if (m) return mira(f, ...m.slice(1));
  }
  throw new Error(`este Google de mentira no entiende la búsqueda «${condicion}»`);
}

function lista(url) {
  const partes = url.searchParams.get('q').split(/ and (?![^{]*\})/);
  const todos = [...g.archivos.values()].filter((f) => f.turno + g.demora <= g.turno && partes.every((c) => cumple(f, c)));
  if (g.primeraVacia && !url.searchParams.has('pageToken')) return bien({ files: [], nextPageToken: '0' });
  const desde = Number(url.searchParams.get('pageToken') || 0);
  const hasta = desde + Math.min(g.pagina, Number(url.searchParams.get('pageSize')));
  return bien({ files: todos.slice(desde, hasta).map(ve), ...(hasta < todos.length ? { nextPageToken: String(hasta) } : {}) });
}

function crea(que, datos) {
  if (que.parents && !g.archivos.has(que.parents[0])) return error(404, 'notFound');
  if (g.limite && g.usado + datos.length > g.limite) return error(403, 'storageQuotaExceeded');
  const f = { id: `id_${randomUUID()}`, ...que, parents: que.parents || ['mi-unidad'], trashed: false, turno: g.turno, datos };
  if (que.mimeType !== 'application/vnd.google-apps.folder') Object.assign(f, { size: String(datos.length), sha256Checksum: huella(datos) });
  g.archivos.set(f.id, f);
  g.usado += datos.length;
  return bien(ve(f));
}

function sube(con) {
  const borde = /boundary=(.+)$/.exec(con.contentType)[1];
  const cuerpo = Buffer.from(Int8Array.from(con.payload).buffer);
  const corte = cuerpo.indexOf(`\r\n--${borde}\r\n`);
  const de = JSON.parse(cuerpo.subarray(cuerpo.indexOf('\r\n\r\n') + 4, corte));
  return crea(de, Buffer.from(cuerpo.subarray(cuerpo.indexOf('\r\n\r\n', corte + 2) + 4, cuerpo.lastIndexOf(`\r\n--${borde}--`))));
}

function uno(url) {
  const f = g.archivos.get(url.pathname.split('/').pop());
  if (!f) return error(404, 'notFound');
  return url.searchParams.get('alt') === 'media' ? { codigo: 200, cuerpo: f.datos } : bien(ve(f));
}

function drive(url, con) {
  if (con.headers.Authorization !== 'Bearer permiso') return error(401, 'authError');
  if (g.motivo) return error(...g.motivo);
  if (url.pathname === '/upload/drive/v3/files') return sube(con);
  if (url.pathname === '/drive/v3/about') return bien({ storageQuota: { ...(g.limite ? { limit: String(g.limite) } : {}), usage: String(g.usado) } });
  if (url.pathname !== '/drive/v3/files') return uno(url);
  return con.method === 'post' ? crea(JSON.parse(con.payload), Buffer.alloc(0)) : lista(url);
}

function pide(direccion, con) {
  g.pedidos += 1;
  const r = drive(new URL(direccion), con);
  return { getResponseCode: () => r.codigo, getContentText: () => r.cuerpo.toString(), getContent: () => firmados(r.cuerpo) };
}

/** Lo que script.google.com le da a un programa. */
function mundo() {
  const memoria = new Map();
  const vale = ([id, hasta]) => (g.segundo < hasta ? id : null);
  return {
    CacheService: { getScriptCache: () => ({ get: (k) => vale(memoria.get(k) || [null, 0]), put: (k, v, dura) => memoria.set(k, [v, g.segundo + dura]) }) },
    ContentService: { MimeType: { JSON: 'json' }, createTextOutput: (t) => ({ setMimeType: () => t }) },
    LockService: { getScriptLock: () => ({ tryLock: () => !g.ocupada, releaseLock: () => {} }) },
    ScriptApp: { getOAuthToken: () => 'permiso' },
    UrlFetchApp: { fetch: pide },
    Utilities: {
      DigestAlgorithm: { SHA_256: 'sha256' }, getUuid: randomUUID, newBlob: blob,
      base64Decode: (t) => firmados(Buffer.from(t, 'base64')), base64Encode: (b) => Buffer.from(Int8Array.from(b).buffer).toString('base64'),
      computeDigest: (_, b) => firmados(createHash('sha256').update(Buffer.from(Int8Array.from(b).buffer)).digest()),
    },
  };
}

const HACE = {
  empieza(o) {
    const puerta = vm.createContext(mundo());
    vm.runInContext(readFileSync(o.puerta, 'utf8').replace('__HUELLA_ESCRIBE__', o.escribe).replace('__HUELLA_LEE__', o.lee), puerta);
    g = { archivos: new Map(), puerta, turno: 0, segundo: 0, demora: 0, pagina: 1000, limite: 15e9, usado: 0, pedidos: 0, ...o.con };
    return {};
  },
  cambia: (o) => (Object.assign(g, o.con), {}),
  pide(o) {
    g.turno += 1;
    g.segundo = o.segundo;
    return { codigo: 200, cuerpo: g.puerta.doPost({ postData: { contents: o.cuerpo } }) };
  },
  hay: () => ({ archivos: [...g.archivos.values()].map((f) => ({ ...ve(f), sha256: huella(f.datos), donde: donde(f) })), pedidos: g.pedidos }),
  toca: (o) => (Object.assign(g.archivos.get(o.id), o.con, 'texto' in o ? { datos: Buffer.from(o.texto), sha256Checksum: huella(Buffer.from(o.texto)) } : {}), {}),
  borra,
};

/** Para siempre, y con lo de adentro. */
function borra(o) {
  g.archivos.delete(o.id);
  for (const f of [...g.archivos.values()]) if (f.parents[0] === o.id) borra(f);
  return {};
}

function donde(f) {
  const madre = g.archivos.get(f.parents[0]);
  return madre ? `${donde(madre)}/${f.name}` : f.name;
}

for await (const linea of createInterface({ input: process.stdin })) {
  let r;
  try {
    const o = JSON.parse(linea);
    r = HACE[o.hace](o);
  } catch (e) {
    r = { error: String(e.stack || e) };
  }
  process.stdout.write(`${JSON.stringify(r)}\n`);
}
