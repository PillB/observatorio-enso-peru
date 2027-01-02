// Servidor de prueba que imita Cloudflare Pages: archivos estáticos de --site y /api/geo/*, /api/ab/*, /api/uso/*, /api/boletin/*, /api/tablero/*
// y /api/qa/* con las Functions reales (functions/_lib/) sobre una D1 de mentira. Usuarios en GEO_USERS.
//   node dev-server.mjs --site ../public --port 8788
import { readFileSync } from 'node:fs';
import { readFile } from 'node:fs/promises';
import http from 'node:http';
import path from 'node:path';

import { handle } from '../../../functions/_lib/geo-console.js';
import { handle as handleAb } from '../../../functions/_lib/ab.js';
import { handle as handleUso } from '../../../functions/_lib/uso.js';
import { handle as handleBol } from '../../../functions/_lib/boletin-subs.js';
import { handle as handleQa } from '../../../functions/_lib/qa.js';
import { handle as handleTab } from '../../../functions/_lib/tablero.js';
import { crearTablas } from '../../../functions/_lib/tablero-base.js';
import { FakeD1 } from './fake-d1.mjs';

const args = Object.fromEntries(process.argv.slice(2).reduce((acc, a, i, all) => (a.startsWith('--') ? [...acc, [a.slice(2), all[i + 1]]] : acc), []));
const site = path.resolve(args.site || '../public');
const port = Number(args.port || 8788);
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png' };

async function asset(pathname) {
  let p = path.join(site, decodeURIComponent(pathname));
  if (!p.startsWith(site)) return new Response('', { status: 403 });
  if (p.endsWith('/')) p += 'index.html';
  try {
    return new Response(await readFile(p), { headers: { 'Content-Type': TYPES[path.extname(p)] || 'application/octet-stream' } });
  } catch {
    return new Response('no existe', { status: 404 });
  }
}

// BOLETIN_MAIL_WEBHOOK=local: el correo de confirmación no sale; se guarda y se lee en GET /__correos (las pruebas de
// navegador siguen el enlace del correo como lo haría la persona).
const MAILS = [];
if (process.env.BOLETIN_MAIL_WEBHOOK === 'local') {
  process.env.BOLETIN_MAIL_WEBHOOK = 'https://correo.local/webhook/enso-boletin-confirmar';
  const real = globalThis.fetch;
  globalThis.fetch = async (url, init) => {
    if (!String(url).startsWith('https://correo.local/')) return real(url, init);
    const b = JSON.parse(init.body);
    const dec = (k) => Buffer.from(b[`${k}_b64`] || '', 'base64').toString('utf8');
    MAILS.push({ to: b.to, subject: dec('subject'), html: dec('html') });
    return new Response('{"ok":true}', { status: 202 });
  };
}

/** TABLERO_RELOJ=local: el reloj de Cloudflare de verdad, contra un GitHub de mentira. Lo pedido se lee en GET /__pedidos. */
const PEDIDOS = [];
async function conReloj() {
  if (process.env.TABLERO_RELOJ !== 'local') return {};
  // Solo si se pide: hay pruebas que copian public/, functions/ y esta carpeta, sin cloudflare/.
  const { default: reloj } = await import('../../../cloudflare/reloj-tablero/worker.js');
  const real = globalThis.fetch;
  globalThis.fetch = async (url, init = {}) => {
    if (!String(url).startsWith('https://api.github.com/')) return real(url, init);
    if (init.method !== 'POST') return Response.json({ workflow_runs: [] });
    PEDIDOS.push(String(url));
    return new Response(null, { status: 204 });
  };
  return { RELOJ: { fetch: (url, init) => reloj.fetch(new Request(url, init), { ACTIVO: 'si', GITHUB_TOKEN: 'de-mentira' }) } };
}

/** El tablero tiene su propia base. Sin TABLERO_USERS no hay cuentas: la consola lo dice, como en producción. */
function tablero() {
  const nombres = ['TABLERO_USERS', 'TABLERO_INGESTA_TOKEN', 'TABLERO_NUBE_TOKEN', 'TABLERO_TORMENTAS_TOKEN', 'TABLERO_MODO', 'TABLERO_HECHOS', 'TABLERO_CIFRADO', 'TABLERO_ACCESS_EQUIPO', 'TABLERO_ACCESS_AUD'];
  return { TABLERO_DB: new FakeD1(), ...Object.fromEntries(nombres.map((n) => [n, process.env[n]])) };
}

/** Los reportes de problemas: apagados mientras no haya QA_SECRETO, como en producción. */
const reportes = () => ({ QA_DB: new FakeD1(), ...Object.fromEntries(['QA_SECRETO', 'QA_PUBLICO', 'QA_AVISOS'].map((n) => [n, process.env[n]])) });

/** TABLERO_RELLENO=5001: el registro de uso empieza con esos eventos inventados. Pedirlos uno por uno tardaría demasiado. */
async function rellena(db, cuantos) {
  await crearTablas(db);
  const pone = db.sqlite.prepare("INSERT INTO auditoria (at, username, event) VALUES (?, 'relleno', 'prueba')");
  for (let i = 0; i < cuantos; i++) pone.run(new Date().toISOString());
}

const env = { GEO_DB: new FakeD1(), GEO_USERS: process.env.GEO_USERS || '{}', BOLETIN_SECRET: process.env.BOLETIN_SECRET, BOLETIN_LIST_TOKEN: process.env.BOLETIN_LIST_TOKEN, BOLETIN_MAIL_WEBHOOK: process.env.BOLETIN_MAIL_WEBHOOK, BOLETIN_MAIL_WEBHOOK_SECRET: process.env.BOLETIN_MAIL_WEBHOOK_SECRET, SITE_URL: process.env.SITE_URL, ...tablero(), ...await conReloj(), ...reportes(), ASSETS: { fetch: (u) => asset(new URL(u).pathname) } };

// TABLERO_CIFRADO_ARCHIVO: la llave se lee de ahí en cada pedido, para probar que se cambia o se pierde sin perder la base.
const deArchivo = process.env.TABLERO_CIFRADO_ARCHIVO;
if (deArchivo) Object.defineProperty(env, 'TABLERO_CIFRADO', { get: () => readFileSync(deArchivo, 'utf8') });

if (process.env.TABLERO_RELLENO) await rellena(env.TABLERO_DB, Number(process.env.TABLERO_RELLENO));

/** Qué atiende cada ruta: las Functions, el buzón de prueba o (null) los archivos del sitio. */
function apiFor(pathname) {
  if (pathname === '/__pedidos') return async () => Response.json(PEDIDOS);
  if (pathname === '/__correos') return async () => new Response(JSON.stringify(MAILS), { headers: { 'Content-Type': 'application/json' } });
  const routes = [['/api/geo/', handle], ['/api/ab/', handleAb], ['/api/uso/', handleUso], ['/api/boletin/', handleBol],
    ['/api/tablero/', handleTab], ['/api/qa/', handleQa]];
  return (routes.find(([p]) => pathname.startsWith(p)) || [])[1] || null;
}

http.createServer(async (req, res) => {
  const chunks = [];
  for await (const c of req) chunks.push(c);
  const url = `http://localhost:${port}${req.url}`;
  const headers = new Headers();
  for (const [k, v] of Object.entries(req.headers)) headers.set(k, Array.isArray(v) ? v.join(', ') : v);
  headers.set('CF-Connecting-IP', req.socket.remoteAddress || '');
  const request = new Request(url, { method: req.method, headers, body: ['GET', 'HEAD'].includes(req.method) ? undefined : Buffer.concat(chunks) });
  const pathname = new URL(url).pathname;
  const api = apiFor(pathname);
  const r = api ? await api(request, env) : await asset(pathname);
  res.writeHead(r.status, Object.fromEntries(r.headers));
  res.end(Buffer.from(await r.arrayBuffer()));
}).listen(port, '127.0.0.1', () => console.log(`listo en http://localhost:${port}/`));
