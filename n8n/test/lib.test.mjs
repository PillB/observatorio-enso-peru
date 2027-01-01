// Pruebas de las bibliotecas que corren dentro de los nodos Code de n8n.
// Se evalúan tal como las arma build.mjs (sin la línea de exportación), así
// que si algo depende de una global que el nodo no tiene, falla aquí.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHash, randomBytes } from 'node:crypto';
import { readFileSync, readdirSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { libSource, nodeCode } from '../build.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const FIX = join(HERE, '..', '..', 'python', 'tests', 'fixtures');

function load(...names) {
  return loadWith({}, ...names);
}

/** Como en el nodo Code de n8n 1.x: sin TextEncoder ni TextDecoder. */
function loadBare(...names) {
  return loadWith({ TextEncoder: undefined, TextDecoder: undefined }, ...names);
}

function loadWith(shadow, ...names) {
  const exportsList = {
    hash: ['sha256Hex', 'sha1Hex', 'gitBlobSha', 'toBase64'],
    classify: ['classify', 'reachClass', 'detectFormat', 'feedStats', 'fileExtension', 'utf8Decode', 'utf8Encode'],
    enfen: ['deriveEnfenTargets', 'parseListing', 'parseWpPosts', 'cleanWpdm', 'ownHostsOnly'],
    relay: ['buildSnapshot', 'pickResults', 'heartbeat', 'parseTokenExpiry', 'notRequested'],
    robots: ['robotRules', 'robotsAllowed', 'robotsVerdicts', 'robotsFetch', 'publicPeru', 'pacing', 'robotGroup'],
  };
  const code = names.map(libSource).join('\n');
  const all = names.flatMap((n) => exportsList[n]);
  return new Function(...Object.keys(shadow), `${code}\nreturn { ${all.join(', ')} };`)(...Object.values(shadow));
}

const { sha256Hex, sha1Hex, gitBlobSha, toBase64 } = load('hash');
const { classify, reachClass, detectFormat, fileExtension } = load('classify');
const { deriveEnfenTargets, parseListing, cleanWpdm, ownHostsOnly } = load('enfen');
const { buildSnapshot, heartbeat, parseTokenExpiry } = load('hash', 'classify', 'relay');

const enc = (s) => new TextEncoder().encode(s);

test('sha256 y sha1 coinciden con node:crypto en los bordes de bloque', () => {
  for (const n of [0, 1, 55, 56, 63, 64, 65, 119, 120, 1000, 70000]) {
    const b = randomBytes(n);
    assert.equal(sha256Hex(b), createHash('sha256').update(b).digest('hex'), `sha256 ${n}`);
    assert.equal(sha1Hex(b), createHash('sha1').update(b).digest('hex'), `sha1 ${n}`);
  }
});

test('el SHA de blob es el de git', () => {
  assert.equal(gitBlobSha(enc('hello\n')), 'ce013625030ba8dba906f756967f9e9ca394464a');
  assert.equal(gitBlobSha(new Uint8Array(0)), 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391');
});

test('los feeds reales capturados se reconocen como feeds con entradas', () => {
  const dir = join(FIX, 'news-probe');
  let n = 0;
  for (const f of readdirSync(dir).filter((x) => x.endsWith('.xml'))) {
    const body = readFileSync(join(dir, f));
    const c = classify({ url: f, expect: 'feed', status: 200, headers: { 'content-type': 'application/rss+xml' }, body });
    assert.equal(c.verdict, 'ok', `${f}: ${c.verdict} ${c.note}`);
    assert.ok(c.items > 0, f);
    n++;
  }
  assert.ok(n > 100);
});

test('la página de Imunify360 con HTTP 200 es una verificación, no el feed (noviembre de 2026)', () => {
  const body = readFileSync(join(FIX, 'sources', 'blocked', 'imunify360-soltv-piura-20261119.html'));
  const c = classify({ url: 'https://soltvperu.com/category/regiones/piura-noticias/feed/', expect: 'feed', status: 200,
    headers: { 'content-type': 'text/html; charset=utf8' }, body });
  assert.notEqual(c.verdict, 'ok');
  assert.equal(c.block, 'imunify360');
});

test('los textos de la NOAA y el PDF del ENFEN pasan como texto y PDF', () => {
  const txt = readFileSync(join(FIX, 'sources', 'cpc-oni.txt'));
  assert.equal(classify({ url: 'x', expect: 'text', status: 200, body: txt }).verdict, 'ok');
  const pdfDir = join(FIX, 'live-run', 'raw', 'enfen-comunicados');
  const pdf = readFileSync(join(pdfDir, readdirSync(pdfDir).find((f) => f.endsWith('.pdf'))));
  const c = classify({ url: 'x', expect: 'pdf', status: 200, headers: { 'content-type': 'application/force-download' }, body: pdf });
  assert.equal(c.verdict, 'ok');
  assert.equal(fileExtension(c.detected), 'pdf');
});

test('una página de verificación en lugar de un PDF es un bloqueo, no «sin datos»', () => {
  const page = '<!DOCTYPE html><html><head><title>Verificación de seguridad</title></head><body><div class="g-recaptcha"></div></body></html>';
  const c = classify({ url: 'https://www.dhn.mil.pe/x.pdf', expect: 'pdf', status: 200, headers: { 'content-type': 'text/html' }, body: enc(page) });
  assert.equal(c.verdict, 'blocked');
  assert.equal(c.block, 'human-verification');
  assert.equal(c.ok, false);
});

test('desafíos y bloqueos conocidos', () => {
  const cases = [
    [{ status: 403, headers: { server: 'cloudflare', 'cf-mitigated': 'challenge' }, body: '<html><title>Just a moment...</title></html>' }, 'blocked', 'cloudflare-challenge'],
    [{ status: 403, body: '<html>Access Denied</html>' }, 'blocked', 'http-403'],
    [{ status: 429, body: '' }, 'blocked', 'rate-limit'],
    [{ status: 202, body: '<html><script src="/awswaf/challenge.js"></script></html>' }, 'blocked', 'aws-waf'],
    [{ status: 202, body: '' }, 'blocked', 'bot-202'],
    [{ status: 200, body: '<html><body>Request unsuccessful. Incapsula incident ID: 1</body></html>' }, 'blocked', 'imperva'],
    [{ status: 503, body: 'Service Unavailable' }, 'server_error', null],
    [{ status: 404, body: 'no' }, 'not_found', null],
  ];
  for (const [r, verdict, block] of cases) {
    const c = classify({ url: 'u', expect: 'feed', ...r, body: enc(r.body) });
    assert.equal(c.verdict, verdict, JSON.stringify(r));
    assert.equal(c.block, block, JSON.stringify(r));
  }
});

test('errores de red de n8n (axios) y de Node (undici)', () => {
  const cases = [
    ['getaddrinfo ENOTFOUND enfen.imarpe.gob.pe', 'dns', false],
    ['timeout of 40000ms exceeded', 'timeout', true],
    ['UND_ERR_CONNECT_TIMEOUT: Connect Timeout Error', 'timeout', true],
    ['read ECONNRESET', 'connection', true],
    ['Client network socket disconnected before secure TLS connection was established', 'connection', true],
    ['UNABLE_TO_VERIFY_LEAF_SIGNATURE: unable to verify the first certificate', 'tls', false],
  ];
  for (const [error, verdict, transient] of cases) {
    const c = classify({ url: 'u', expect: 'html', error });
    assert.equal(c.verdict, verdict, error);
    assert.equal(c.transient, transient, error);
  }
  // Un proxy de salida que no resuelve el nombre responde 502 «upstream dial failed».
  assert.equal(classify({ url: 'u', status: 502, body: enc('upstream dial failed') }).verdict, 'dns');
});

test('un feed que llega como HTML o vacío no pasa', () => {
  assert.equal(classify({ url: 'u', expect: 'feed', status: 200, body: enc('<!doctype html><html>' + 'x'.repeat(5000)) }).verdict, 'wrong_type');
  assert.equal(classify({ url: 'u', expect: 'feed', status: 200, body: enc('<?xml version="1.0"?><rss><channel><title>t</title></channel></rss>') }).verdict, 'empty');
  assert.equal(classify({ url: 'u', expect: 'feed', status: 200, body: new Uint8Array(0) }).verdict, 'empty');
});

test('detecta el formato sin fiarse del Content-Type', () => {
  assert.equal(detectFormat(enc('﻿<?xml version="1.0"?><rss version="2.0">'), 'text/html'), 'rss');
  assert.equal(detectFormat(enc('<feed xmlns="http://www.w3.org/2005/Atom">'), ''), 'atom');
  assert.equal(detectFormat(enc('[{"id":1}]'), 'text/html'), 'json');
  assert.equal(detectFormat(enc(' SEAS  YR   TOTAL   ANOM'), 'text/plain'), 'text');
});

test('PDF del ENFEN deducidos de los listados reales', () => {
  const dhn = readFileSync(join(FIX, 'sources', 'dhn-comunicados-enfen.html'), 'utf8');
  const items = parseListing(dhn);
  assert.ok(items.length > 5);
  const urls = deriveEnfenTargets([{ url: 'dhn', text: dhn }], new Date('2026-10-20T00:00:00Z'));
  const top = items.filter((i) => i.kind === 'oficial').sort((a, b) => b.year - a.year || b.number - a.number)[0];
  const pad = (n) => String(n).padStart(2, '0');
  assert.ok(urls.includes(`https://www.dhn.mil.pe/Archivos/oceanografia/enfen/comunicado-oficial/${pad(top.number)}-${top.year}.pdf`));
  assert.ok(urls.includes(`https://www.dhn.mil.pe/Archivos/oceanografia/enfen/comunicado-oficial/${pad(top.number + 2)}-${top.year}.pdf`));
  assert.equal(new Set(urls).size, urls.length);
});

test('cada parte pide solo los PDF deducidos de sus propios servidores', () => {
  // 14 dic 2026: el portal del ENFEN (parte 2) dedujo los PDF de la DHN, que estaban en la parte 3.
  const derived = [
    'https://enfen.imarpe.gob.pe/download/comunicado-oficial-enfen-n-22-2026/?wpdmdl=2250',
    'https://www.dhn.mil.pe/Archivos/oceanografia/enfen/comunicado-oficial/22-2026.pdf',
  ];
  const enfenPart = ['https://enfen.imarpe.gob.pe/comunicados/', 'https://enfen.imarpe.gob.pe/robots.txt'];
  const dhnPart = ['https://www.dhn.mil.pe/portal/comunicados-oficiales-enfen'];
  assert.deepEqual(ownHostsOnly(derived, enfenPart), [derived[0]]);
  assert.deepEqual(ownHostsOnly(derived, dhnPart), [derived[1]]);
  assert.deepEqual(ownHostsOnly(derived, ['https://WWW.DHN.MIL.PE/x', 'https://enfen.imarpe.gob.pe/']), derived);
});

test('enlaces de descarga del ENFEN sin el token «refresh» y n.º 01 en enero', () => {
  const html = '<a href="https://enfen.imarpe.gob.pe/download/comunicado-oficial-enfen-n-18-2026/?wpdmdl=2165&amp;refresh=6ad7">x</a>';
  assert.equal(cleanWpdm('https://e/x/?wpdmdl=2165&amp;refresh=6ad7'), 'https://e/x/?wpdmdl=2165');
  const urls = deriveEnfenTargets([{ url: 'c', text: html }], new Date('2027-01-05T00:00:00Z'));
  assert.equal(urls[0], 'https://enfen.imarpe.gob.pe/download/comunicado-oficial-enfen-n-18-2026/?wpdmdl=2165');
  assert.ok(urls.includes('https://www.dhn.mil.pe/Archivos/oceanografia/enfen/comunicado-oficial/01-2027.pdf'));
});

test('desde la API de WordPress se usa el enlace de descarga de la entrada', () => {
  const posts = JSON.stringify([
    { title: { rendered: 'Comunicado Oficial ENFEN N° 18-2026' }, link: 'https://enfen.imarpe.gob.pe/2026/10/10/comunicado-18/',
      content: { rendered: '<p>Comunicado oficial</p><a href="https://enfen.imarpe.gob.pe/download/comunicado-oficial-enfen-n-18-2026/?wpdmdl=2165&#038;refresh=ab">PDF</a>' } },
    { title: { rendered: 'Comunicado Oficial ENFEN N° 17-2026' }, link: 'https://enfen.imarpe.gob.pe/2026/09/26/comunicado-17/', content: { rendered: '<p>sin enlace</p>' } },
  ]);
  const urls = deriveEnfenTargets([{ url: 'wp', text: posts }], new Date('2026-10-20T00:00:00Z'));
  assert.equal(urls[0], 'https://enfen.imarpe.gob.pe/download/comunicado-oficial-enfen-n-18-2026/?wpdmdl=2165');
  assert.ok(urls.includes('https://enfen.imarpe.gob.pe/2026/09/26/comunicado-17/'));
});

function res(url, ok, body, extra = {}) {
  const cls = ok
    ? classify({ url, expect: 'any', status: 200, headers: { 'content-type': 'text/plain' }, body: enc(body) })
    : classify({ url, expect: 'any', error: 'read ECONNRESET' });
  return { id: url, url, group: 'g', fetched_at: '2026-10-21T03:50:00+00:00', pass: 1, cls, body: ok ? enc(body) : null, ...extra };
}

test('la copia guarda los cuerpos válidos y publica index.json aunque todo falle', () => {
  const now = new Date('2026-10-21T03:55:00Z');
  const a = buildSnapshot({ results: [res('u1', true, 'uno'), res('u2', false)], previous: null, now, collector: { kind: 'n8n' } });
  assert.equal(a.index.schema, 'enso-relay/1');
  assert.equal(a.files.length, 1);
  const e1 = a.index.entries.find((e) => e.url === 'u1');
  assert.equal(e1.file, `files/${sha256Hex(enc('uno')).slice(0, 16)}.txt`);
  assert.equal(e1.git_blob, gitBlobSha(enc('uno')));
  assert.equal(a.index.entries.find((e) => e.url === 'u2').file, undefined);
  assert.deepEqual(a.index.summary, { g: '1/2' });
  const none = buildSnapshot({ results: [res('u2', false)], previous: null, now, collector: {} });
  assert.equal(none.files.length, 0);
  assert.equal(none.index.entries.length, 1);
});

test('reutiliza archivos sin cambios y conserva la última copia válida unas horas', () => {
  const t0 = new Date('2026-10-20T03:55:00Z');
  const first = buildSnapshot({ results: [res('u1', true, 'uno'), res('u2', true, 'dos')], previous: null, now: t0, collector: {} });
  const prev = JSON.parse(JSON.stringify(first.index));
  const t1 = new Date('2026-10-21T03:55:00Z');
  const second = buildSnapshot({ results: [res('u1', true, 'uno'), res('u2', false)], previous: prev, now: t1, collector: {} });
  assert.ok(second.files.every((f) => f.body === null), 'nada nuevo que subir');
  const carried = second.index.entries.find((e) => e.url === 'u2');
  assert.equal(carried.carried, true);
  assert.equal(carried.last_attempt.verdict, 'connection');
  assert.equal(carried.fetched_at, prev.entries.find((e) => e.url === 'u2').fetched_at);
  const later = buildSnapshot({ results: [res('u2', false)], previous: second.index, now: new Date('2026-10-24T12:00:00Z'), collector: {} });
  assert.equal(later.index.entries[0].carried, undefined, 'pasadas las 72 h no se conserva');
});

test('un mensaje de error con HTTP 200 no tapa la copia buena, y el latido dice cuál fue', () => {
  const lee = (body) => ({ url: 'capa', id: 'capa', group: 'g', fetched_at: '2026-12-29T03:55:00+00:00', body: enc(body),
    cls: classify({ url: 'capa', expect: 'json', status: 200, body: enc(body) }) });
  const capa = '{"type":"FeatureCollection","features":[{"properties":{"NIVEL":"ROJO"}}]}';
  const arma = (body, previous, dia) => buildSnapshot({ results: [lee(body)], previous, now: new Date(dia), collector: {} });
  const ayer = JSON.parse(JSON.stringify(arma(capa, null, '2026-12-29T03:55:00Z').index));
  for (const [malo, dice] of [
    ['{"error":{"code":400,"message":"Unable to complete operation."}}', /400: Unable to complete operation\./],
    ['<ServiceExceptionReport><ServiceException>Unknown layer</ServiceException></ServiceExceptionReport>', /Unknown layer/],
    [capa.slice(0, -9), /JSON inválido/],
  ]) {
    assert.equal(lee(malo).cls.transient || lee(malo).cls.verdict === 'parse_error', true);
    const hoy = arma(malo, ayer, '2026-12-30T03:55:00Z').index;
    assert.equal(hoy.entries[0].carried, true);
    assert.equal(hoy.entries[0].file, ayer.entries[0].file);
    assert.equal(hoy.entries[0].fetched_at, ayer.entries[0].fetched_at);
    assert.match(heartbeat(hoy, new Date('2026-12-30T03:55:00Z')).failures[0].note, dice);
  }
  // Una capa sin avisos es un dato: reemplaza a la anterior.
  const vacia = arma('{"type":"FeatureCollection","features":[]}', ayer, '2026-12-30T03:55:00Z').index.entries[0];
  assert.equal(vacia.carried, undefined);
  assert.notEqual(vacia.file, ayer.entries[0].file);
});

test('un cuerpo con miles de niveles no detiene la corrida', () => {
  const n = 200000;
  const mira = (body) => classify({ url: 'x', expect: 'json', status: 200, body: enc(body) });
  assert.equal(mira('['.repeat(n)).note, 'JSON inválido');
  for (const dentro of ['['.repeat(n) + ']'.repeat(n), '{"message":'.repeat(n) + '1' + '}'.repeat(n)]) {
    assert.equal(mira(`{"error":${dentro}}`).ok, false);
    assert.equal(mira(`{"error":{"code":${dentro},"message":"mal"}}`).note, 'el servidor respondió un error con HTTP 200: mal');
  }
});

test('si una URL se reintentó, vale el intento que funcionó', () => {
  const r1 = res('u', false);
  const r2 = { ...res('u', true, 'ok'), pass: 2 };
  const s = buildSnapshot({ results: [r1, r2], previous: null, now: new Date(), collector: {} });
  assert.equal(s.index.entries.length, 1);
  assert.equal(s.index.entries[0].verdict, 'ok');
  assert.equal(s.index.entries[0].pass, 2);
});

test('clases de alcance iguales a las del registro (python/enso/reach.py)', () => {
  const c = (r) => classify({ url: 'u', expect: 'rss', ...r, body: r.body === undefined ? undefined : enc(r.body) }).reach;
  assert.equal(c({ status: 200, body: '<rss><channel><item><title>a</title></item></channel></rss>' }), 'ok');
  assert.equal(c({ status: 403, body: 'no' }), 'http-403');
  assert.equal(c({ status: 403, headers: { 'cf-mitigated': 'challenge' }, body: '' }), 'challenge');
  assert.equal(c({ status: 200, body: '<html><title>Verificación de seguridad</title></html>' }), 'challenge');
  assert.equal(c({ status: 404, body: '' }), 'http-4xx');
  assert.equal(c({ status: 502, body: 'bad gateway' }), 'http-5xx');
  assert.equal(c({ error: 'read ECONNRESET' }), 'connect');
  assert.equal(c({ error: 'getaddrinfo ENOTFOUND x' }), 'dns');
  assert.equal(c({ status: 200, body: '<!doctype html><html>' + 'x'.repeat(900) }), 'empty');
  assert.ok(reachClass({ verdict: 'wrong_type' }) === 'empty');
});

test('mismas clases de alcance que python/enso/reach.py (tabla compartida)', () => {
  // La misma tabla corre en python/tests/test_reach_parity.py con enso.reach.judge. «n8n»: la clase que da hoy
  // classify.js donde aún difiere («n8n_fix» dice el cambio que falta); al corregirlo, quitar «n8n» de la fila.
  const { cases } = JSON.parse(readFileSync(join(FIX, 'reach-parity.json'), 'utf8'));
  assert.ok(cases.length >= 50);
  for (const row of cases) {
    const text = (row.body || '') + 'x'.repeat(row.pad || 0);
    const body = row.body_file ? readFileSync(join(FIX, row.body_file))
      : row.encoding === 'latin-1' ? new Uint8Array(Buffer.from(text, 'latin1')) : enc(text);
    const c = classify({ url: 'u', expect: row.expect, status: row.status, headers: row.headers || {}, body });
    assert.equal(c.reach, row.n8n || row.reach, `${row.name}: ${c.verdict} ${c.block || ''} ${c.note}`);
  }
});

test('el latido dice «sin-fuentes» cuando nada respondió en esta corrida', () => {
  const now = new Date('2026-10-21T03:55:00Z');
  const ok = buildSnapshot({ results: [res('u1', true, 'uno'), res('u2', false)], previous: null, now, collector: { kind: 'n8n' } });
  const hb = heartbeat(ok.index, now);
  assert.equal(hb.schema, 'enso-relay-heartbeat/1');
  assert.equal(hb.result, 'ok');
  assert.equal(hb.reachable, '1/2');
  assert.equal(hb.failures[0].verdict, 'connection');
  const down = buildSnapshot({ results: [res('u1', false)], previous: ok.index, now: new Date('2026-10-21T15:55:00Z'), collector: {} });
  assert.equal(down.index.entries[0].carried, true);
  assert.equal(heartbeat(down.index, now).result, 'sin-fuentes');
});

test('sin TextEncoder/TextDecoder (n8n 1.x) se decodifica y codifica igual', () => {
  const bare = loadBare('hash', 'classify');
  const samples = ['', 'ascii', 'Verificación de seguridad — ñandú 🌊', '\u00ff\u0100\uffff'];
  for (const s of samples) {
    const b = new TextEncoder().encode(s);
    assert.deepEqual(bare.utf8Encode(s), b, s);
    assert.equal(bare.utf8Decode(b), s, s);
  }
  assert.equal(bare.utf8Decode(new Uint8Array([0x61, 0xff, 0x62])), 'a\ufffdb');
  const feed = readFileSync(join(FIX, 'news-probe', 'andina.xml'));
  assert.equal(bare.classify({ url: 'u', expect: 'rss', status: 200, body: new Uint8Array(feed) }).verdict, 'ok');
  assert.equal(bare.gitBlobSha(enc('hello\n')), 'ce013625030ba8dba906f756967f9e9ca394464a');
  for (const n of [0, 1, 2, 3, 4, 5, 1000, 70001]) {
    const b = randomBytes(n);
    assert.equal(toBase64(b), b.toString('base64'), `base64 ${n}`);
  }
});

test('si el registro espera HTML y llega texto, se guarda con una nota', () => {
  const txt = readFileSync(join(FIX, 'sources', 'cpc-sstoi.indices'));
  const c = classify({ url: 'u', expect: 'html', status: 200, headers: { 'content-type': 'text/plain' }, body: txt });
  assert.equal(c.verdict, 'ok');
  assert.match(c.note, /esperaba HTML/);
});

async function runCode(name, vars, nodes, input = []) {
  const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
  const $ = (n) => { if (!(n in nodes)) throw new Error(`nodo sin ejecutar: ${n}`); return { first: () => nodes[n][0], all: () => nodes[n] }; };
  // Como en el nodo Code de n8n: sin «URL».
  const fn = new AsyncFunction('$', '$input', 'URL', nodeCode(name, { VERSION: 'test', ...vars }));
  return fn.call({ helpers: {} }, $, { all: () => input, first: () => input[0] }, undefined);
}

test('Fuentes: respeta robots.txt y el alcance «n8n»', async () => {
  const reg = { schema: 'enso-source-registry/1', sources: [
    { id: 'a', group: 'g', url: 'https://a/', alt_urls: ['https://a2/'], expect: 'rss', channels: ['actions', 'n8n'] },
    { id: 'p', group: 'g', url: 'https://p/', expect: 'html', channels: ['peru-server'] },
    { id: 'r', group: 'g', url: 'https://r/', expect: 'json', channels: [], geoblock: { status: 'robots-disallowed' } },
  ] };
  const cfg = (scope) => ({ 'Configuración': [{ json: { scope, only: '' } }] });
  const n8n = await runCode('fuentes', { REGISTRY: JSON.stringify(reg) }, cfg('n8n'));
  assert.deepEqual(n8n.map((i) => i.json.url), ['https://a/', 'https://a2/']);
  const todas = await runCode('fuentes', { REGISTRY: JSON.stringify(reg) }, cfg('todas'));
  assert.deepEqual(todas.map((i) => i.json.id), ['a', 'a#2', 'p']);
  // El registro leído de GitHub (cuerpo en «data») gana sobre el incluido.
  const fromGh = await runCode('fuentes', { REGISTRY: JSON.stringify(reg) }, {
    ...cfg('n8n'), 'Leer registro': [{ json: { statusCode: 200, data: JSON.stringify({ ...reg, sources: [reg.sources[0]] }).replace('https://a2/', 'https://b/') } }],
  });
  assert.deepEqual(fromGh.map((i) => i.json.url), ['https://a/', 'https://b/']);
  assert.match(fromGh[0].json.registry, /^GitHub/);
  // Sin fuentes seleccionadas la corrida falla en vez de terminar sin hacer nada.
  await assert.rejects(runCode('fuentes', { REGISTRY: JSON.stringify(reg) }, { 'Configuración': [{ json: { scope: 'n8n', only: 'no-existe' } }] }), /Ninguna fuente/);
});

test('Fuentes: con alcance «n8n» omite las URL que el registro asigna a otros canales', async () => {
  const reg = { schema: 'enso-source-registry/1', sources: [
    { id: 'e', group: 'enfen', url: 'https://portal/api', alt_urls: ['https://dhn/listado'], alt_expect: ['html'], expect: 'json', channels: ['n8n', 'peru-server'],
      by_url: { 'https://portal/api': { status: 'suspected-geoblock', channels: ['peru-server'] }, 'https://dhn/listado': { status: 'open', channels: ['n8n'] } } },
  ] };
  const cfg = (scope) => ({ 'Configuración': [{ json: { scope, only: '' } }] });
  assert.deepEqual((await runCode('fuentes', { REGISTRY: JSON.stringify(reg) }, cfg('n8n'))).map((i) => i.json.url), ['https://dhn/listado']);
  assert.deepEqual((await runCode('fuentes', { REGISTRY: JSON.stringify(reg) }, cfg('todas'))).map((i) => i.json.url), ['https://portal/api', 'https://dhn/listado']);
  // robots.txt por URL: se salta la URL prohibida, no las demás de la fuente.
  const robots = { schema: 'enso-source-registry/1', sources: [
    { id: 'r', group: 'g', url: 'https://x/api/', alt_urls: ['https://x/listado'], expect: 'json', channels: [], geoblock: { status: 'robots-disallowed' },
      by_url: { 'https://x/api/': { status: 'robots-disallowed', channels: [] }, 'https://x/listado': { status: 'open', channels: ['actions', 'n8n'] } } },
  ] };
  assert.deepEqual((await runCode('fuentes', { REGISTRY: JSON.stringify(robots) }, cfg('todas'))).map((i) => i.json.url), ['https://x/listado']);
  // Feeds que el pipeline lee como lector (robots.txt en contra): nunca desde n8n.
  const reader = { schema: 'enso-source-registry/1', sources: [
    { id: 'gn', group: 'g', url: 'https://news.google/rss', alt_urls: ['https://feed/ok'], expect: 'rss', channels: ['actions', 'n8n'],
      by_url: { 'https://news.google/rss': { status: 'robots-disallowed', channels: ['actions'], reader: true }, 'https://feed/ok': { status: 'open', channels: ['actions', 'n8n'] } } },
    { id: 'r2', group: 'g', url: 'https://reader-only/rss', expect: 'rss', channels: ['actions'], by_url: { 'https://reader-only/rss': { status: 'open', channels: ['actions', 'n8n'], reader: true } } },
  ] };
  for (const scope of ['n8n', 'todas']) {
    assert.deepEqual((await runCode('fuentes', { REGISTRY: JSON.stringify(reader) }, cfg(scope))).map((i) => i.json.url), ['https://feed/ok'], scope);
  }
});

test('Fuentes: no pide lo que robots.txt no permite ni aquello cuyo robots.txt nadie pudo leer', async () => {
  // Revisión del 22 de octubre de 2026 (gap 1): el feed del INDECI y el SNIRH del ANA se pedían sin que nadie
  // hubiera leído su robots.txt; el repositorio del IMARPE no va por n8n (no verifica su certificado).
  const reg = { schema: 'enso-source-registry/1', sources: [
    { id: 'm', group: 'g', url: 'https://ok/feed', alt_urls: ['https://sin-leer/feed', 'https://prohibe/feed', 'https://antes/feed'],
      expect: 'rss', channels: ['actions', 'n8n', 'peru-server'],
      by_url: {
        'https://ok/feed': { status: 'open', channels: ['actions', 'n8n'], robots: 'allowed' },
        'https://sin-leer/feed': { status: 'down', channels: ['actions', 'n8n'], robots: 'unknown' },
        'https://prohibe/feed': { status: 'open', channels: ['actions', 'n8n'], robots: 'disallowed' },
        'https://antes/feed': { status: 'open', channels: ['actions', 'n8n'] }, // registro anterior, sin «robots»
      } },
    { id: 'ana', group: 'ana', url: 'https://snirh/', expect: 'html', channels: ['peru-server'],
      by_url: { 'https://snirh/': { status: 'suspected-geoblock', channels: ['peru-server'], robots: 'unknown' } } },
    { id: 'repo', group: 'imarpe', url: 'https://repo/api', expect: 'json', channels: ['actions'], n8n: false,
      by_url: { 'https://repo/api': { status: 'open', channels: ['actions'], robots: 'allowed' } } },
  ] };
  const cfg = (scope) => ({ 'Configuración': [{ json: { scope, only: '' } }] });
  const run = async (scope) => (await runCode('fuentes', { REGISTRY: JSON.stringify(reg) }, cfg(scope))).map((i) => i.json);
  // «unknown»: primero su robots.txt, y la URL queda en espera («deferred») hasta saber qué dice.
  const n8n = await run('n8n');
  assert.deepEqual(n8n.map((j) => j.url), ['https://ok/feed', 'https://sin-leer/robots.txt', 'https://antes/feed']);
  assert.equal(n8n[1].role, 'robots');
  assert.deepEqual(n8n[1].deferred.map((d) => d.url), ['https://sin-leer/feed']);
  // El repositorio del IMARPE tampoco en la validación: su «tls» desde n8n no es una medición de la red.
  const todas = await run('todas');
  assert.deepEqual(todas.map((j) => j.url), ['https://ok/feed', 'https://sin-leer/robots.txt', 'https://antes/feed', 'https://snirh/robots.txt']);
});

test('robots.txt como python/enso/reach.py: regla más larga, Allow en el empate, grupo propio o «*»', () => {
  const { robotRules, robotsAllowed } = loadWith({ URL: undefined }, 'classify', 'robots');
  const igp = robotRules('User-agent: *\nAllow: /\nDisallow: /api/\n');
  assert.equal(robotsAllowed(igp, 'https://x/api/eventos'), false);
  assert.equal(robotsAllowed(igp, 'https://x/datos/ICEN.txt'), true);
  const tie = robotRules('User-agent: *\nDisallow: /a\nAllow: /a\n');
  assert.equal(robotsAllowed(tie, 'https://x/a'), true);
  const own = robotRules('User-agent: *\nDisallow: /\n\nUser-agent: Observatorio-ENSO-Peru\nDisallow: /privado\n');
  assert.equal(robotsAllowed(own, 'https://x/feed/'), false, 'el nombre actual cae en el grupo *');
  assert.equal(robotsAllowed(own, 'https://x/privado/1'), false);
  const wild = robotRules('User-agent: *\nDisallow: /*.pdf$\nDisallow: /buscar?\n');
  assert.equal(robotsAllowed(wild, 'https://x/a/b.pdf'), false);
  assert.equal(robotsAllowed(wild, 'https://x/a/b.pdf?x=1'), true);
  assert.equal(robotsAllowed(wild, 'https://x/buscar?q=nino'), false);
  assert.equal(robotsAllowed(robotRules('User-agent: *\nDisallow:\n'), 'https://x/'), true);
  assert.equal(robotsAllowed(robotRules('User-agent: *\nDisallow: /\n'), 'https://x/robots.txt'), true);
  assert.equal(robotsAllowed(robotRules('User-agent: *\nDisallow: /\nAllow: /$\n'), 'https://x'), true);
  assert.equal(robotsAllowed(robotRules('User-agent: *\nDisallow: /feed\n'), 'https://X.pe:8443/feed/?paged=1#a'), false);
});

test('el Allow de otro nombre no anula un Disallow del nombre actual o retirado', () => {
  const { robotRules, robotsAllowed } = loadWith({ URL: undefined }, 'classify', 'robots');
  const cases = [
    'User-agent: proyecto-datos-abiertos\nAllow: /publico/lista\nUser-agent: observatorio-enso-peru\nDisallow: /publico\n',
    'User-agent: proyecto-datos-abiertos\nDisallow: /publico\nUser-agent: observatorio-enso-peru\nAllow: /publico/lista\n',
    'User-agent: *\nDisallow: /publico\nUser-agent: observatorio-enso-peru\nAllow: /publico/lista\n',
  ];
  for (const text of cases) assert.equal(robotsAllowed(robotRules(text), 'https://x/publico/lista'), false);
});

test('qué hace n8n con cada respuesta de robots.txt (RFC 9309)', () => {
  const { robotsVerdicts } = loadWith({ URL: undefined }, 'classify', 'robots');
  const urls = ['https://x/feed/', 'https://x/wp-admin/'];
  const v = (r) => robotsVerdicts({ headers: {}, ...r, cls: classify({ url: 'https://x/robots.txt', expect: 'any', headers: r.headers || {}, ...r }) }, urls);
  const rules = v({ status: 200, body: enc('User-agent: *\nDisallow: /wp-admin/\n') });
  assert.deepEqual(rules, { source: 'rules', verdicts: { 'https://x/feed/': 'allowed', 'https://x/wp-admin/': 'disallowed' }, challenge: false, crawl_delay: null });
  assert.equal(v({ status: 200, body: enc('User-agent: *\nCrawl-delay: 5\nDisallow: /wp-admin/\n') }).crawl_delay, 5);
  // Una página HTML (un «no encontrado» con 200) no tiene reglas: se permite todo.
  assert.equal(v({ status: 200, body: enc('<!DOCTYPE html><html><body>' + 'x'.repeat(3000)) }).verdicts['https://x/wp-admin/'], 'allowed');
  assert.equal(v({ status: 404, body: enc('no') }).source, 'absent');
  assert.equal(v({ status: 403, body: enc('<html>Forbidden</html>') }).source, 'absent');
  assert.equal(v({ status: 401, body: enc('<html>Login</html>') }).source, 'absent');
  // El 403 de fábrica de Apache; el de Akamai dice lo mismo, pero con su referencia.
  const apache = '<h1>Forbidden</h1><p>You don\'t have permission to access /robots.txt on this server.</p>';
  assert.equal(v({ status: 403, body: enc(apache) }).source, 'absent');
  assert.equal(v({ status: 403, body: enc(`${apache}Reference&#32;&#35;18.2d3c`) }).source, 'unreachable');
  for (const r of [{ status: 429, body: enc('') }, { status: 503, body: enc('') }, { status: null, error: 'ETIMEDOUT' },
    { status: 403, headers: { 'cf-mitigated': 'challenge' }, body: enc('') },
    { status: 403, body: enc('<html><head><title>Attention Required! | Cloudflare</title></head></html>') },
    { status: 200, body: enc('<!DOCTYPE html><html><head><title>Just a moment...</title></head></html>') }]) {
    assert.equal(v(r).source, 'unreachable', JSON.stringify(r).slice(0, 80));
  }
});

test('Segunda pasada pide lo que robots.txt permite; la copia anota lo que no se pidió', async () => {
  const robotsItem = (verdict) => ({ json: { id: 'robots:x', group: 'g', url: 'https://x/robots.txt', role: 'robots', fetched_at: '2026-10-26T03:50:00+00:00',
    cls: { ok: verdict !== 'unreachable', verdict: verdict === 'unreachable' ? 'blocked' : 'ok', reach: verdict === 'unreachable' ? 'challenge' : 'ok' },
    deferred: [{ id: 'f', group: 'g', name: 'F', url: 'https://x/feed/', expect: 'rss', pass: 1, robots: verdict, fetch: verdict === 'allowed' }] } });
  const second = await runCode('segunda', {}, {}, [robotsItem('allowed')]);
  assert.deepEqual(second.map((i) => [i.json.url, i.json.pass, i.json.robots]), [['https://x/feed/', 2, 'allowed']]);
  for (const verdict of ['disallowed', 'unreachable']) {
    assert.deepEqual(await runCode('segunda', {}, {}, [robotsItem(verdict)]), []);
    const { index } = buildSnapshot({ results: [robotsItem(verdict).json], previous: null, now: new Date('2026-10-26T04:00:00Z'), collector: {} });
    assert.deepEqual(index.entries, []);
    assert.equal(index.not_requested[0].url, 'https://x/feed/');
    assert.equal(index.not_requested[0].robots, verdict);
    assert.equal(index.not_requested[0].reach, verdict === 'unreachable' ? 'challenge' : 'ok');
  }
  // La URL pedida lleva el veredicto en su entrada de index.json.
  const ok = res('https://x/feed/', true, '<rss></rss>');
  const { index } = buildSnapshot({ results: [robotsItem('allowed').json, { ...ok, robots: 'allowed', pass: 2 }], previous: null, now: new Date(), collector: {} });
  assert.deepEqual(index.entries.map((e) => [e.url, e.robots]), [['https://x/feed/', 'allowed']]);
  assert.equal(index.not_requested, undefined);
});

test('Preparar copia: no publica si no pudo leer la copia anterior', async () => {
  const nodes = (prev) => ({ 'Configuración': [{ json: { data_branch: 'data-n8n', carry_hours: 72, max_file_mb: 8 } }], 'Leer copia anterior': [{ json: prev }], Fuentes: [{ json: { registry: 'GitHub x@main (2026-10-21)' } }] });
  await assert.rejects(runCode('preparar', {}, nodes({ statusCode: 500, data: '' })), /no se publica/);
  await assert.rejects(runCode('preparar', {}, nodes({ error: { message: 'ECONNRESET' } })), /ECONNRESET/);
  const first = await runCode('preparar', {}, nodes({ statusCode: 404, data: '' }));
  const idx = first.find((i) => i.json.path === 'index.json');
  assert.ok(idx);
  assert.match(Buffer.from(idx.json.content, 'base64').toString(), /"registry": "GitHub x@main/);
  assert.equal(JSON.parse(Buffer.from(idx.json.content, 'base64').toString()).collector.token_expires_at, null);
  // El vencimiento del token (cabecera de GitHub en «Leer registro») queda en index.json y en el latido.
  const withToken = await runCode('preparar', {}, { ...nodes({ statusCode: 404, data: '' }),
    'Leer registro': [{ json: { statusCode: 200, headers: { 'github-authentication-token-expiration': '2026-11-01 00:00:00 UTC' } } }] });
  for (const path of ['index.json', 'heartbeat.json']) {
    const f = withToken.find((i) => i.json.path === path);
    assert.equal(JSON.parse(Buffer.from(f.json.content, 'base64').toString()).collector.token_expires_at, '2026-11-01T00:00:00+00:00', path);
  }
});

test('vencimiento del token de GitHub, como collector_service.parse_token_expiry', () => {
  assert.equal(parseTokenExpiry('2027-05-10 00:00:00 UTC'), '2027-05-10T00:00:00+00:00');
  assert.equal(parseTokenExpiry('2027-05-09 19:00:00 -0500'), '2027-05-10T00:00:00+00:00');
  assert.equal(parseTokenExpiry('2027-05-09 19:00 -05:00'), '2027-05-10T00:00:00+00:00');
  assert.equal(parseTokenExpiry(undefined), null);
  assert.equal(parseTokenExpiry('nunca'), null);
});

test('Fuentes: una alternativa con otra terminación no hereda el tipo esperado', async () => {
  const reg = { schema: 'enso-source-registry/1', sources: [
    { id: 'icen', group: 'g', url: 'http://x/ICEN.txt', alt_urls: ['https://x/ICEN.txt'], expect: 'text', channels: ['n8n'] },
    { id: 'wp', group: 'g', url: 'https://e/wp-json/wp/v2/posts?search=c', alt_urls: ['https://e/comunicados/'], expect: 'json', channels: ['n8n'] },
  ] };
  const out = await runCode('fuentes', { REGISTRY: JSON.stringify(reg) }, { 'Configuración': [{ json: { scope: 'n8n', only: '' } }] });
  const byUrl = (o) => Object.fromEntries(o.map((i) => [i.json.url, i.json.expect]));
  assert.deepEqual(byUrl(out), { 'http://x/ICEN.txt': 'text', 'https://x/ICEN.txt': 'text', 'https://e/wp-json/wp/v2/posts?search=c': 'json', 'https://e/comunicados/': 'any' });
  reg.sources[1].alt_expect = ['html'];
  const withAlt = await runCode('fuentes', { REGISTRY: JSON.stringify(reg) }, { 'Configuración': [{ json: { scope: 'n8n', only: '' } }] });
  assert.equal(byUrl(withAlt)['https://e/comunicados/'], 'html');
});

test('Vigilante: falla si el sitio está viejo o no responde', async () => {
  const cfg = { 'Configuración': [{ json: { site: 'https://s/', max_age_hours: 30 } }] };
  const ok = await runCode('vigilante', {}, cfg, [{ json: { statusCode: 200, data: JSON.stringify({ generatedAt: new Date().toISOString(), publicationId: 'x' }) } }]);
  assert.equal(ok[0].json.resultado, 'Sitio al día');
  await assert.rejects(runCode('vigilante', {}, cfg, [{ json: { statusCode: 200, data: '{"generatedAt":"2026-08-09T06:04:07+00:00"}' } }]), /desactualizado/);
  await assert.rejects(runCode('vigilante', {}, cfg, [{ json: { statusCode: 404, data: '' } }]), /no responde/);
});

test('Los flujos que nombran el sitio usan el de Cloudflare, o el de N8N_SITE_URL al construir', () => {
  const site = (file, env) => {
    const r = spawnSync(process.execPath, ['--input-type=module', '-e',
      "const m = await import(process.argv[1]); const w = m.WORKFLOWS[process.argv[2]]; console.log(w.nodes.find((n) => n.name === 'Configuración').parameters.assignments.assignments.find((a) => a.name === 'site').value);",
      new URL('../build.mjs', import.meta.url).href, file], { env: { ...process.env, ...env }, encoding: 'utf8' });
    assert.equal(r.status, 0, r.stderr);
    return r.stdout.trim();
  };
  // El de confirmación tenía la dirección escrita: con otro dominio, sus enlaces llevaban al sitio viejo.
  for (const f of ['enso-n8n-vigilante.json', 'enso-n8n-boletin.json', 'enso-n8n-boletin-confirmar.json']) {
    assert.equal(site(f, { N8N_SITE_URL: '' }), 'https://enso-peru.pages.dev/', f);
    assert.equal(site(f, { N8N_SITE_URL: 'https://enso.example.pe/' }), 'https://enso.example.pe/', f);
  }
});

test('Reloj del Tablero: pide a la hora lo que los flujos de GitHub escuchan, y un rechazo se nota', () => {
  const w = JSON.parse(readFileSync(join(HERE, '..', 'dist', 'enso-n8n-reloj.json'), 'utf8'));
  const flujo = (f) => readFileSync(join(HERE, '..', '..', '.github', 'workflows', f), 'utf8');
  const de = (n) => w.nodes.find((x) => x.name === n).parameters;
  const cadaUno = [['Cada hora', 'enso-tablero', 'tablero.yml'], ['Con cada corrida del ECMWF', 'enso-prospectiva', 'tablero-prospectiva.yml']];
  for (const [reloj, evento, archivo] of cadaUno) {
    const pedido = de(w.connections[reloj].main[0][0].node);
    assert.ok(pedido.jsonBody.includes(`event_type: '${evento}'`), reloj);
    assert.ok(flujo(archivo).includes(`types: [${evento}]`), `${archivo} no escucha ${evento}`);
    assert.equal(pedido.options.response, undefined, 'con neverError un token vencido pasaría en silencio');
  }
  assert.equal(w.settings.timezone, 'America/Lima');
  // Los turnos del ECMWF son los de GitHub, en hora de Lima.
  const utc = de('Con cada corrida del ECMWF').rule.interval.flatMap(({ expression }) => {
    const [m, h] = expression.split(' ');
    return h.split(',').map((x) => `${m} ${(Number(x) + 5) % 24} * * *`);
  });
  const enGithub = [...flujo('tablero-prospectiva.yml').matchAll(/cron: '([^']+)'/g)].map((x) => x[1]);
  assert.deepEqual(utc.sort(), enGithub.sort());
});

test('Extractor: valida el pedido y convierte la respuesta de OpenAI', async () => {
  const cfg = { 'Configuración': [{ json: { model: 'gpt-x', max_chars: 50 } }] };
  const pedido = (body) => runCode('extraer-pedido', {}, { ...cfg, 'Petición del pipeline': [{ json: { body } }] });
  const bad = await pedido({ kind: 'otro', schema: {}, text: 'x' });
  assert.deepEqual([bad[0].json.ok, bad[0].json.status], [false, 400]);
  const ok = await pedido({ kind: 'enfen-informe', schema: { type: 'object' }, text: 'a'.repeat(200), url: 'u', published: '2026-10-10' });
  const r = ok[0].json.request;
  assert.equal(ok[0].json.ok, true);
  assert.deepEqual([r.model, r.temperature, r.response_format.type], ['gpt-x', 0, 'json_object']);
  assert.ok(r.messages[1].content.endsWith('a'.repeat(50)) && !r.messages[1].content.includes('a'.repeat(51)));
  const respuesta = (json) => runCode('extraer-respuesta', {}, cfg, [{ json }]);
  const content = JSON.stringify({ data: { icen: 0.85 }, evidence: { icen: 'ICEN 0,85' } });
  const good = await respuesta({ statusCode: 200, body: { model: 'gpt-x-2026', choices: [{ message: { content } }] } });
  assert.deepEqual(good[0].json, { status: 200, body: { data: { icen: 0.85 }, model: 'gpt-x-2026', evidence: { icen: 'ICEN 0,85' }, usage: null } });
  const bare = await respuesta({ statusCode: 200, body: { choices: [{ message: { content: '{"icen":1}' } }] } });
  assert.deepEqual(bare[0].json.body.data, { icen: 1 });
  assert.equal((await respuesta({ statusCode: 429, body: { error: { message: 'cuota' } } }))[0].json.status, 502);
  assert.equal((await respuesta({ statusCode: 200, body: { choices: [{ message: { content: 'no es json' } }] } }))[0].json.status, 502);
});

test('docs/n8n.md cuenta los flujos de n8n/dist', () => {
  const words = { uno: 1, dos: 2, tres: 3, cuatro: 4, cinco: 5, seis: 6, siete: 7 };
  const m = /Hay (\w+) flujos/.exec(readFileSync(join(HERE, '..', '..', 'docs', 'n8n.md'), 'utf8'));
  assert.ok(m);
  assert.equal(words[m[1]], readdirSync(join(HERE, '..', 'dist')).filter((f) => f.endsWith('.json')).length);
});

test('Informe: fila NO PEDIDA con la clase del robots.txt que no respondió', async () => {
  const robots = { id: 'robots:x', group: 'g', url: 'https://x/robots.txt', role: 'robots', fetched_at: '2026-10-26T03:50:00+00:00',
    cls: { ok: false, verdict: 'timeout', reach: 'timeout' }, deferred: [{ id: 'f', group: 'g', url: 'https://x/feed/', robots: 'unreachable' }] };
  const rows = (await runCode('informe', {}, {}, [{ json: robots }])).map((i) => i.json);
  assert.match(rows[0].resultado, /^RESUMEN: 0\/0/);
  assert.deepEqual([rows[1].resultado, rows[1].url, rows[1].alcance, rows[1].robots], ['NO PEDIDA', 'https://x/feed/', 'timeout', 'unreachable']);
  assert.equal(rows.length, 2);
  assert.deepEqual(Object.keys(rows[0]), Object.keys(rows[1]));
});

test('not_requested e Informe llevan el «hop» cuyo robots.txt se leyó', async () => {
  const robots = { id: 'robots:y', group: 'g', url: 'https://y.org/robots.txt', role: 'robots', fetched_at: '2026-10-26T03:50:00+00:00',
    cls: { ok: true, verdict: 'ok', reach: 'ok' },
    deferred: [{ id: 'f', group: 'g', url: 'https://www.x.gob.pe/feed/', hop: 'https://y.org/feed/', robots: 'disallowed', fetch: false }] };
  const rows = (await runCode('informe', {}, {}, [{ json: robots }])).map((i) => i.json);
  assert.deepEqual([rows[1].resultado, rows[1].hop], ['NO PEDIDA', 'https://y.org/feed/']);
  assert.equal(rows[0].hop, '');
  const { notRequested } = loadWith({ URL: undefined }, 'hash', 'classify', 'relay');
  assert.equal(notRequested([robots])[0].hop, 'https://y.org/feed/');
});

test('Segunda pasada: «follow» solo sigue enlaces del mismo servidor que la página', async () => {
  const html = Buffer.from('<a href="https://www.dhn.mil.pe/a/01-2026.pdf">1</a> <a href="https://otro.example/b.pdf">2</a>');
  const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
  const fn = new AsyncFunction('$', '$input', 'URL', nodeCode('segunda', { VERSION: 'test' }));
  const item = { json: { id: 'l', group: 'x', name: 'L', url: 'https://www.dhn.mil.pe/portal/listado', cls: { ok: true }, follow: { pattern: 'https?://[^"\'\\s]+\\.pdf', max: 8 } },
    binary: { data: {} } };
  const out = await fn.call({ helpers: { getBinaryDataBuffer: async () => html } }, () => ({}), { all: () => [item] }, undefined);
  assert.deepEqual(out.map((i) => i.json.url), ['https://www.dhn.mil.pe/a/01-2026.pdf']);
});

test('Segunda pasada en partes: el portal del ENFEN no pide los PDF de la DHN, que son de otra parte', async () => {
  const html = Buffer.from('<a href="https://enfen.imarpe.gob.pe/download/comunicado-oficial-enfen-n-22-2026/?wpdmdl=2250">22</a>');
  const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
  const fn = new AsyncFunction('$', '$input', 'URL', nodeCode('segunda', { VERSION: 'test' }));
  const item = { json: { id: 'enfen-comunicados#2', group: 'enfen', name: 'L', url: 'https://enfen.imarpe.gob.pe/comunicados/', cls: { ok: true } },
    binary: { data: {} } };
  const run = (shard) => fn.call({ helpers: { getBinaryDataBuffer: async () => html } },
    (n) => ({ first: () => ({ json: n === 'Configuración' ? { shard } : {} }) }), { all: () => [item] }, undefined);
  const hosts = (out) => [...new Set(out.map((i) => new globalThis.URL(i.json.url).host))];
  assert.deepEqual(hosts(await run('2/4')), ['enfen.imarpe.gob.pe']);
  // Sin partes se piden todos, como antes.
  assert.deepEqual(hosts(await run('')).sort(), ['enfen.imarpe.gob.pe', 'www.dhn.mil.pe']);
});

test('Segunda pasada: «follow» con «template» arma el ZIP de cada escenario del CENEPRED, los de número mayor primero', async () => {
  const list = Buffer.from(JSON.stringify({ data: [{ id: '40' }, { id: '103' }, { id: '7"x' }, { id: '102' }, { id: '99' }, { id: '101' }] }));
  const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
  const fn = new AsyncFunction('$', '$input', 'URL', nodeCode('segunda', { VERSION: 'test' }));
  const reg = JSON.parse(readFileSync(join(HERE, '..', '..', 'registry', 'sources.json'), 'utf8'));
  const src = reg.sources.find((s) => s.id === 'cenepred-sigrid-escenarios');
  const item = { json: { id: src.id, group: src.group, name: 'L', url: src.url, cls: { ok: true }, follow: src.follow, crawl_delay: 5, robots_public: true },
    binary: { data: {} } };
  const out = await fn.call({ helpers: { getBinaryDataBuffer: async () => list } }, () => ({}), { all: () => [item] }, undefined);
  const base = 'https://sigrid.cenepred.gob.pe/sigridv3/storage/escenario_trimestral/';
  assert.deepEqual(out.map((i) => i.json.url), [`${base}103_tabla.zip`, `${base}102_tabla.zip`, `${base}101_tabla.zip`]);
  assert.ok(out.every((i) => i.json.expect === 'zip' && i.json.crawl_delay === 5));
  // El Crawl-delay del SIGRID (5 s) entre los tres pedidos.
  assert.deepEqual(out.map((i) => i.json.pause_s), [0, 5, 5]);
});

test('Fuentes y Analizar: con «hop», se lee el robots.txt del destino de la redirección', async () => {
  const reg = { schema: 'enso-source-registry/1', sources: [
    { id: 'h', group: 'g', url: 'https://viejo.pe/feed', expect: 'rss', channels: ['actions', 'n8n'],
      by_url: { 'https://viejo.pe/feed': { status: 'open', channels: ['actions', 'n8n'], robots: 'unknown', hop: 'https://nuevo.example/noticias/feed' } } },
  ] };
  const out = await runCode('fuentes', { REGISTRY: JSON.stringify(reg) }, { 'Configuración': [{ json: { scope: 'n8n', only: '' } }] });
  assert.deepEqual(out.map((i) => i.json.url), ['https://nuevo.example/robots.txt']);
  assert.equal(out[0].json.deferred[0].hop, 'https://nuevo.example/noticias/feed');
  const body = Buffer.from('User-agent: *\nDisallow: /noticias/\n');
  const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
  const fn = new AsyncFunction('$', '$input', 'URL', nodeCode('analizar', { SOURCE_NODE: 'Fuentes' }));
  const res2 = await fn.call({ helpers: { getBinaryDataBuffer: async () => body } }, () => ({ all: () => out }),
    { all: () => [{ json: { statusCode: 200, headers: { 'content-type': 'text/plain' } }, binary: { data: {} } }] }, undefined);
  assert.equal(res2[0].json.deferred[0].robots, 'disallowed');
});

test('entidades públicas del Perú: robots.txt no decide, pero una verificación sí (decisión del 26 de octubre)', () => {
  const { robotsVerdicts, robotsFetch, publicPeru } = loadWith({ URL: undefined }, 'classify', 'robots');
  assert.ok(publicPeru('https://www.imarpe.gob.pe/feed/'));
  assert.ok(publicPeru('https://www.dhn.mil.pe/portal/x'));
  assert.ok(!publicPeru('https://ftp.cpc.ncep.noaa.gov/godas/'));
  assert.ok(!publicPeru('https://www.pucp.edu.pe/'));
  assert.ok(!publicPeru('https://gob.pe.example.com/'));
  const v = (r, url) => {
    const out = robotsVerdicts({ headers: {}, ...r, cls: classify({ url: 'u', expect: 'any', headers: r.headers || {}, ...r }) }, [url]);
    return robotsFetch(out.verdicts[url], url, out.challenge);
  };
  const disallowAll = { status: 200, body: enc('User-agent: *\nDisallow: /\n') };
  assert.equal(v(disallowAll, 'https://sigrid.cenepred.gob.pe/descargas/x.zip'), true);
  assert.equal(v(disallowAll, 'https://ejemplo.com/x'), false);
  assert.equal(v({ status: null, error: 'ETIMEDOUT' }, 'https://www.imarpe.gob.pe/feed/'), true);
  assert.equal(v({ status: 503, body: enc('') }, 'https://www.imarpe.gob.pe/feed/'), true);
  // Una verificación antirobots en lugar del robots.txt: nunca se evade, tampoco en el Perú.
  assert.equal(v({ status: 403, headers: { 'cf-mitigated': 'challenge' }, body: enc('') }, 'https://www.imarpe.gob.pe/feed/'), false);
  assert.equal(v({ status: 200, body: enc('<!DOCTYPE html><html><head><title>Just a moment...</title></head></html>') }, 'https://www.imarpe.gob.pe/feed/'), false);
  // También con 503 o 429 y sin «cf-mitigated»: la página es una verificación.
  assert.equal(v({ status: 503, headers: { 'content-type': 'text/html' }, body: enc('<html><title>Just a moment...</title></html>') }, 'https://www.imarpe.gob.pe/feed/'), false);
});

test('n8n le pide la página a un servidor del Estado peruano aunque su robots.txt lo prohíba todo o no se pueda leer (regla del propietario, AGENT.md §8)', async () => {
  const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
  const pide = async (url, respuesta, texto) => {
    const reg = { schema: 'enso-source-registry/1', sources: [{ id: 'f', group: 'g', url, expect: 'html', channels: ['n8n'],
      by_url: { [url]: { status: 'unknown', channels: ['n8n'], robots: 'unknown' } } }] };
    const primera = await runCode('fuentes', { REGISTRY: JSON.stringify(reg) }, { 'Configuración': [{ json: { scope: 'n8n', only: '' } }] });
    assert.deepEqual(primera.map((i) => i.json.role), ['robots']);
    const fn = new AsyncFunction('$', '$input', 'URL', nodeCode('analizar', { SOURCE_NODE: 'Fuentes' }));
    const leido = await fn.call({ helpers: { getBinaryDataBuffer: async () => Buffer.from(texto) } }, () => ({ all: () => primera }),
      { all: () => [{ json: respuesta, ...(texto ? { binary: { data: {} } } : {}) }] }, undefined);
    return (await runCode('segunda', {}, {}, leido)).map((i) => i.json.url);
  };
  const prohibe = [{ statusCode: 200, headers: { 'content-type': 'text/plain' } }, 'User-agent: *\nDisallow: /\n'];
  for (const url of ['https://files.minsa.gob.pe/s/abc/download', 'https://www.dhn.mil.pe/avisos']) {
    assert.deepEqual(await pide(url, ...prohibe), [url]);
    assert.deepEqual(await pide(url, { statusCode: 503, headers: {} }, ''), [url]);
    assert.deepEqual(await pide(url, { error: 'ETIMEDOUT' }, ''), [url]);
    for (const statusCode of [401, 403, 429]) assert.deepEqual(await pide(url, { statusCode, headers: {} }, 'Forbidden'), [url], String(statusCode));
  }
  assert.deepEqual(await pide('https://example.org/x', ...prohibe), []);
});

test('Crawl-delay: el del grupo del observatorio o «*», y se conserva en el reintento', async () => {
  const { robotGroup } = loadWith({ URL: undefined }, 'robots');
  assert.equal(robotGroup('User-agent: *\nCrawl-delay: 3\nDisallow: /x\n').delay, 3);
  assert.equal(robotGroup('User-agent: *\nCrawl-delay: 3\n\nUser-agent: observatorio-enso-peru\nCrawl-delay: 7\n').delay, 7);
  // El nombre de hoy y el anterior valen los dos, y si un sitio escribió para ambos, se cumplen las dos reglas.
  assert.equal(robotGroup('User-agent: *\nCrawl-delay: 3\n\nUser-agent: proyecto-datos-abiertos\nCrawl-delay: 8\n').delay, 8);
  assert.equal(robotGroup('User-agent: proyecto-datos-abiertos\nCrawl-delay: 2\n\nUser-agent: observatorio-enso-peru\nCrawl-delay: 7\n').delay, 7);
  assert.equal(robotGroup('User-agent: otro\nCrawl-delay: 9\n').delay, null);
  const failed = (id) => ({ json: { id, group: 'g', name: id, url: `https://www.imarpe.gob.pe/${id}`, expect: 'html', crawl_delay: 10,
    cls: { ok: false, transient: true, verdict: 'server_error', reach: 'http-5xx' } } });
  const second = await runCode('segunda', {}, {}, [failed('a'), failed('b')]);
  assert.deepEqual(second.map((i) => [i.json.id, i.json.crawl_delay, i.json.pause_s]), [['a', 10, 0], ['b', 10, 10]]);
});

test('Fuentes intercala los servidores para no pedir seguido al mismo', async () => {
  const reg = { schema: 'enso-source-registry/1', sources: ['a1', 'a2', 'a3', 'b1', 'c1', 'b2'].map((id) => (
    { id, group: 'g', url: `https://${id[0]}.pe/${id}`, expect: 'html', channels: ['n8n'] })) };
  const out = await runCode('fuentes', { REGISTRY: JSON.stringify(reg) }, { 'Configuración': [{ json: { scope: 'n8n', only: '' } }] });
  assert.deepEqual(out.map((i) => i.json.id), ['a1', 'b1', 'c1', 'a2', 'b2', 'a3']);
  assert.deepEqual(out.map((i) => i.json.pause_s), [0, 0, 0, 0, 0, 0]);
});

test('Fuentes no pide lo que el registro marca «disallowed», tampoco en entidades públicas del Perú (el registro ya aplica la excepción)', async () => {
  const rule = (robots) => ({ channels: ['n8n'], robots });
  const reg = { schema: 'enso-source-registry/1', sources: [
    { id: 'imarpe', group: 'g', url: 'https://www.imarpe.gob.pe/x', expect: 'html', channels: ['n8n'], by_url: { 'https://www.imarpe.gob.pe/x': rule('disallowed') } },
    { id: 'otro', group: 'g', url: 'https://example.org/x', expect: 'html', channels: ['n8n'], by_url: { 'https://example.org/x': rule('disallowed') } },
  ] };
  // Que siga «disallowed» en un .gob.pe es una redirección a otro servidor que lo prohíbe (registry.py, #54).
  reg.sources.push({ id: 'senamhi', group: 'g', url: 'https://www.senamhi.gob.pe/y', expect: 'html', channels: ['n8n'], by_url: { 'https://www.senamhi.gob.pe/y': rule('allowed') } });
  const out = await runCode('fuentes', { REGISTRY: JSON.stringify(reg) }, { 'Configuración': [{ json: { scope: 'n8n', only: '' } }] });
  assert.deepEqual(out.map((i) => i.json.id), ['senamhi']);
});

test('Fuentes espera entre peticiones al mismo servidor público del Perú', async () => {
  const src = (id, host, extra = {}) => ({ id, group: 'g', url: `https://${host}/${id}`, expect: 'html', channels: ['n8n'], ...extra });
  const reg = { schema: 'enso-source-registry/1', sources: [
    src('i1', 'www.imarpe.gob.pe'), src('i2', 'www.imarpe.gob.pe'), src('i3', 'www.imarpe.gob.pe'),
    src('n1', 'www.noaa.gov'), src('n2', 'www.noaa.gov'),
    src('m1', 'www.dhn.mil.pe', { by_url: { 'https://www.dhn.mil.pe/m1': { channels: ['n8n'], crawl_delay: 10 } } }),
    src('m2', 'www.dhn.mil.pe', { by_url: { 'https://www.dhn.mil.pe/m2': { channels: ['n8n'], crawl_delay: 99 } } }),
  ] };
  const out = await runCode('fuentes', { REGISTRY: JSON.stringify(reg) }, { 'Configuración': [{ json: { scope: 'n8n', only: '' } }] });
  // Orden: i1 n1 m1 i2 n2 m2 i3. Reloj virtual: i2 espera 1 s; m2, 30 s (tope) menos lo ya esperado.
  assert.deepEqual(out.map((i) => [i.json.id, i.json.pause_s]),
    [['i1', 0], ['n1', 0], ['m1', 0], ['i2', 1], ['n2', 0], ['m2', 29], ['i3', 0]]);
});

test('Fuentes: las partes «i/n» se reparten todo el registro, sin repetir y con cada servidor en una sola', async () => {
  const reg = JSON.parse(readFileSync(new URL('../../registry/sources.json', import.meta.url), 'utf8'));
  const run = async (shard) => (await runCode('fuentes', { REGISTRY: JSON.stringify(reg) },
    { 'Configuración': [{ json: { scope: 'todas', only: '', shard } }] })).map((i) => i.json);
  const all = await run('');
  const host = (u) => new URL(u).host;
  const parts = [];
  for (let i = 0; i < 4; i++) parts.push(await run(`${i}/4`));
  assert.ok(parts.every((p) => p.length > 0));
  const urls = parts.flat().map((j) => j.url);
  assert.deepEqual([...urls].sort(), all.map((j) => j.url).sort());
  assert.equal(new Set(urls).size, urls.length);
  const owner = new Map();
  parts.forEach((p, i) => p.forEach((j) => { assert.ok(!owner.has(host(j.url)) || owner.get(host(j.url)) === i); owner.set(host(j.url), i); }));
  // En cada parte, entre dos pedidos al mismo servidor público del Perú pasa al menos su Crawl-delay (o 1 s).
  for (const p of parts) {
    let t = 0;
    const last = new Map();
    for (const j of p) {
      t += j.pause_s;
      const h = host(j.url);
      if (/\.(gob|mil|edu)\.pe$/.test(h) && last.has(h)) assert.ok(t - last.get(h) >= Math.min(30, Math.max(1, Number(j.crawl_delay) || 1)), j.url);
      last.set(h, t);
    }
  }
  await assert.rejects(run('4/4'), /Parte inválida/);
});

test('Fuentes: las URL que solo responden desde el Perú, que agotan la espera, se reparten entre las partes', async () => {
  // 24-12-2026: contadas como las demás, 13 de las 14 cayeron en la misma parte, que tardaba 19 min y las otras 2 a 4.
  const src = (host, k, channels) => ({ id: `${host}-${k}`, group: 'g', url: `https://${host}/${k}`, expect: 'html', channels });
  const many = (host, n, channels) => Array.from({ length: n }, (_, k) => src(host, k, channels));
  const sources = [
    ...many('a.example.org', 12, ['actions', 'n8n']), ...many('b.example.org', 9, ['n8n']), ...many('c.example.org', 6, ['actions']),
    ...['w', 'x', 'y', 'z'].flatMap((h) => many(`${h}.example.org`, 2, ['peru-server'])),
  ];
  const slow = [];
  for (let i = 0; i < 4; i++) {
    const part = await runCode('fuentes', { REGISTRY: JSON.stringify({ schema: 'enso-source-registry/1', sources }) },
      { 'Configuración': [{ json: { scope: 'todas', only: '', shard: `${i}/4` } }] });
    slow.push(part.filter((it) => it.json.channels.includes('peru-server')).length);
  }
  assert.deepEqual(slow, [2, 2, 2, 2]);
});

test('la versión de un flujo cambia con sus nodos, y no con el registro, las credenciales ni la dirección del sitio', async () => {
  const { sealed, VERSIONS, WORKFLOWS } = await import('../build.mjs');
  const registro = JSON.parse(readFileSync(new URL('../../registry/sources.json', import.meta.url), 'utf8'));
  const flow = (reg, cred, site, extra = '') => sealed({ nodes: [{ name: 'Fuentes', parameters: { jsCode: `const E = ${JSON.stringify(reg)}; // enso-version-por-poner${extra}` }, credentials: { id: cred } }, { name: 'Configuración', site }], connections: {}, meta: { ensoVersion: 'enso-version-por-poner' } });
  const base = flow(registro, 'a', 'https://enso-peru.pages.dev/');
  assert.match(base.meta.ensoVersion, /^[0-9a-f]{10}$/);
  assert.ok(base.nodes[0].parameters.jsCode.endsWith(base.meta.ensoVersion), 'el código lleva la misma versión');
  assert.equal(flow(registro, 'b', 'https://enso-peru.pages.dev/').meta.ensoVersion, base.meta.ensoVersion);
  assert.notEqual(flow(registro, 'a', 'https://enso-peru.pages.dev/', ' // otra').meta.ensoVersion, base.meta.ensoVersion);
  // El registro de verdad queda fuera: sin él dentro del nodo, la misma versión.
  assert.equal(sealed(JSON.parse(JSON.stringify(flow(registro, 'a', '')).split(JSON.stringify(JSON.stringify(registro)).slice(1, -1)).join('').split(base.meta.ensoVersion).join('enso-version-por-poner'))).meta.ensoVersion, base.meta.ensoVersion);
  assert.equal(new Set(Object.values(VERSIONS)).size, Object.keys(WORKFLOWS).length);
  // El del boletín la dice al leer la lista.
  const boletin = JSON.parse(readFileSync(join(HERE, '..', 'dist', 'enso-n8n-boletin.json'), 'utf8'));
  const leer = boletin.nodes.find((n) => n.name === 'Leer suscripciones').parameters;
  assert.deepEqual([leer.sendHeaders, leer.headerParameters.parameters], [true, [{ name: 'X-Enso-Flow', value: VERSIONS['enso-n8n-boletin'] }]]);
});
