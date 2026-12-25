// Suscripción por correo al Boletín de eventos El Niño (docs/boletin.md §Suscripción).
//
// Corre como Pages Function con la base D1 de la consola (GEO_DB), en tablas propias. Doble confirmación: quien se
// anota recibe un correo con un enlace; hasta que lo abre y pulsa «Confirmar», no recibe ningún boletín. Cada boletín
// trae su enlace de baja en un clic (RFC 8058, el que piden Gmail y Yahoo desde 2024) y de preferencias.
//
// Rutas, bajo /api/boletin/:
//   GET  estado        {enabled}: si la suscripción está configurada (base, secreto y una vía de correo).
//   POST suscribir     {email, frecuencia, deps, acepto, sitio_web, ms}. Mismo origen. Responde igual exista o no la
//                      dirección (no se puede averiguar quién está suscrito); manda el correo de confirmación.
//   POST confirmar     {t}. Mismo origen: el botón de la página, nunca el GET del enlace (los filtros de correo abren
//                      los enlaces solos y confirmarían a nadie).
//   POST baja          {t} desde la página, o ?t=… con «List-Unsubscribe=One-Click» desde el programa de correo
//                      (RFC 8058: de otro origen y sin JavaScript). Borra la fila.
//   GET  preferencias  ?t=… → correo enmascarado, frecuencia y departamentos.
//   POST preferencias  {t, frecuencia, deps}. Mismo origen.
//   GET  lista         Authorization: Bearer BOLETIN_LIST_TOKEN → las suscripciones activas, con su enlace de baja y de
//                      preferencias. La lee el flujo de n8n que manda el boletín (n8n/lib/boletin.js).
//   POST diagnostico   {clave: BOLETIN_LIST_TOKEN, enviar_a?}. Mismo origen. Para quien administra: huella (SHA-256,
//                      12 caracteres) y forma de cada secreto, para compararlas con las de n8n sin mostrarlas; prueba
//                      del webhook de n8n con y sin el secreto; con «enviar_a», un correo de prueba de verdad.
//
// Configuración (secretos de Cloudflare Pages): BOLETIN_SECRET (firma de los enlaces), BOLETIN_LIST_TOKEN (lectura de
// la lista) y una vía de correo para la confirmación: RESEND_API_KEY + BOLETIN_FROM (API de Resend) o
// BOLETIN_MAIL_WEBHOOK + BOLETIN_MAIL_WEBHOOK_SECRET (el flujo de n8n «Correo de confirmación», con Gmail). Opcionales:
// SITE_URL, BOLETIN_DAILY_CAP (correos de confirmación por día, 200).
//
// Datos personales (Ley 29733 y su reglamento, D. S. 016-2024-JUS): solo el correo, la frecuencia, los departamentos y
// las fechas. Sin IP: el tope por conexión usa un hash con sal del día, que se borra al día siguiente. Una suscripción
// sin confirmar se borra a los 7 días; la baja borra la fila.

export const FREQS = ['todo', 'importantes', 'diario', 'semanal'];
export const DEPS = ['01', '02', '03', '04', '05', '06', '07', '08', '09', '10', '11', '12', '13', '14', '15', '16', '17', '18', '19', '20', '21', '22', '23', '24', '25'];
export const PENDING_DAYS = 7;
export const PER_ADDRESS = 3; // intentos de correo de confirmación por dirección y día
export const PER_CONN = 5; // intentos de suscripción por conexión y día
export const MIN_MS = 1500; // un formulario llenado en menos tiempo es de un programa
const DAILY_CAP = 200;
const MAX_BODY = 4096;
const CONSENT = 'v1: acepto que guarden mi correo y mis preferencias solo para mandarme este boletín (Ley 29733)';
const EMAIL_RE = /^[^@\s<>"(),;:\\[\]]{1,64}@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*\.[A-Za-z]{2,24}$/;

const SCHEMA = [
  `CREATE TABLE IF NOT EXISTS boletin_subs (id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE, status TEXT NOT NULL,
    freq TEXT NOT NULL DEFAULT 'todo', deps TEXT NOT NULL DEFAULT '', consent TEXT, created_at TEXT NOT NULL,
    confirmed_at TEXT, updated_at TEXT NOT NULL, mail_day TEXT, mail_n INTEGER NOT NULL DEFAULT 0)`,
  `CREATE TABLE IF NOT EXISTS boletin_limits (day TEXT NOT NULL, k TEXT NOT NULL, n INTEGER NOT NULL, PRIMARY KEY (day, k))`,
];

const HEADERS = {
  'Content-Type': 'application/json; charset=utf-8',
  'Cache-Control': 'no-store',
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'no-referrer',
  'X-Robots-Tag': 'noindex, nofollow',
};
const json = (body, status = 200, extra = {}) => new Response(JSON.stringify(body), { status, headers: { ...HEADERS, ...extra } });
const fail = (status, error, extra) => json({ ok: false, error }, status, extra);
const nowIso = () => new Date().toISOString();
const today = () => nowIso().slice(0, 10);

let schemaReady = false;
export function resetSchemaCache() { schemaReady = false; }
async function ensureSchema(db) {
  if (schemaReady) return;
  await db.batch(SCHEMA.map((s) => db.prepare(s)));
  schemaReady = true;
}

// ------------------------------------------------------------------------------------------------- firmas
const enc = new TextEncoder();
const b64url = (buf) => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
async function hmac(secret, text) {
  const key = await crypto.subtle.importKey('raw', enc.encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return b64url(await crypto.subtle.sign('HMAC', key, enc.encode(text)));
}
async function sha256(text) {
  return b64url(await crypto.subtle.digest('SHA-256', enc.encode(text)));
}
function randomId() {
  const b = new Uint8Array(16);
  crypto.getRandomValues(b);
  return [...b].map((x) => x.toString(16).padStart(2, '0')).join('');
}
/** Comparación en tiempo constante (no deja adivinar una firma por cuánto tarda la respuesta). */
function same(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string' || a.length !== b.length) return false;
  let d = 0;
  for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
}

/** Enlace firmado para una suscripción y un uso: id (32 hex) + HMAC(secreto, uso:id:correo). Cambiar de correo o de
 * secreto invalida los enlaces anteriores. */
export async function token(env, purpose, id, email) {
  return id + (await hmac(env.BOLETIN_SECRET, `${purpose}:${id}:${email}`));
}

async function fromToken(env, db, purpose, t) {
  if (typeof t !== 'string' || !/^[0-9a-f]{32}[A-Za-z0-9_-]{43}$/.test(t)) return null;
  const row = await db.prepare('SELECT * FROM boletin_subs WHERE id = ?').bind(t.slice(0, 32)).first();
  if (!row) return null;
  for (const p of [purpose].flat()) if (same(t, await token(env, p, row.id, row.email))) return row;
  return null;
}

// --------------------------------------------------------------------------------------------- validación
export function normEmail(v) {
  const e = String(v || '').trim().toLowerCase();
  return e.length <= 254 && EMAIL_RE.test(e) && !e.includes('..') ? e : null;
}
export const cleanDeps = (v) => (Array.isArray(v) ? [...new Set(v.map(String).filter((d) => DEPS.includes(d)))].sort() : []);
/** Frecuencia pedida: sin ella, «todo»; una que no existe (p. ej. «mensual») es un error y no se cambia en silencio
 * por «todo», que es la más frecuente: quien pidió menos correos recibiría más. ``null``: no válida. */
export const cleanFreq = (v) => (v === undefined || v === null || v === '' ? 'todo' : FREQS.includes(v) ? v : null);
const FREQ_ERR = `Frecuencia no válida: elija una de ${FREQS.join(', ')}.`;
/** «pa***@gmail.com»: lo que muestra la página de preferencias (un correo reenviado no expone la dirección entera). */
export const mask = (e) => e.replace(/^(.{1,2})[^@]*(@.*)$/, (_, a, b) => `${a}***${b}`);

function sameOrigin(request, url) {
  const origin = request.headers.get('Origin');
  if (origin) return origin === url.origin;
  return request.headers.get('Sec-Fetch-Site') === 'same-origin';
}

async function readJson(request) {
  const text = await request.text();
  if (text.length > MAX_BODY) return null;
  try {
    const b = JSON.parse(text || '{}');
    return b && typeof b === 'object' && !Array.isArray(b) ? b : null;
  } catch { return null; }
}

const site = (env, url) => String(env.SITE_URL || `${url.origin}/`).replace(/\/?$/, '/');
const mailer = (env) => (env.RESEND_API_KEY && env.BOLETIN_FROM ? 'resend' : env.BOLETIN_MAIL_WEBHOOK && env.BOLETIN_MAIL_WEBHOOK_SECRET ? 'webhook' : null);
export const enabled = (env) => missing(env).length === 0;
/** Lo que falta para que la suscripción funcione: solo nombres, nunca valores. Lo ven quien tiene BOLETIN_LIST_TOKEN
 * (diagnóstico, lista), no el público. */
export function missing(env) {
  const out = [];
  if (!env.GEO_DB) out.push('GEO_DB (vínculo con la base D1)');
  if (!env.BOLETIN_SECRET) out.push('BOLETIN_SECRET');
  else if (String(env.BOLETIN_SECRET).length < 32) out.push('BOLETIN_SECRET (mínimo 32 caracteres)');
  if (!mailer(env)) {
    if (env.BOLETIN_MAIL_WEBHOOK && !env.BOLETIN_MAIL_WEBHOOK_SECRET) out.push('BOLETIN_MAIL_WEBHOOK_SECRET');
    else if (!env.BOLETIN_MAIL_WEBHOOK && env.BOLETIN_MAIL_WEBHOOK_SECRET) out.push('BOLETIN_MAIL_WEBHOOK');
    else out.push('una vía de correo: BOLETIN_MAIL_WEBHOOK + BOLETIN_MAIL_WEBHOOK_SECRET (n8n) o RESEND_API_KEY + BOLETIN_FROM');
  }
  return out;
}
const offMsg = (env) => `La suscripción está apagada en este despliegue: falta ${missing(env).join(', ')}. Se configura en Cloudflare (Workers y Pages → enso-peru → Configuración → Variables y secretos, entorno «Producción») y vale desde el despliegue siguiente.`;

// ------------------------------------------------------------------------------------------------- correo
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif";

/** Correo corto de una sola columna (confirmación o «ya está suscrito»), con versión de texto. */
export function shortMail({ title, lead, button, href, note }) {
  const html = `<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light dark"><title>${esc(title)}</title></head>
<body style="margin:0;padding:0;background-color:#f2f4f6"><table role="presentation" width="100%" cellspacing="0" cellpadding="0" bgcolor="#f2f4f6"><tr><td align="center" style="padding:16px 8px">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" bgcolor="#ffffff" style="max-width:520px;background-color:#ffffff;border-radius:8px">
<tr><td bgcolor="#0b4f71" style="background-color:#0b4f71;padding:14px 20px;border-radius:8px 8px 0 0;font:700 18px/1.3 ${FONT};color:#ffffff">Boletín de eventos El Niño · Perú</td></tr>
<tr><td style="padding:18px 20px;font:15px/1.5 ${FONT};color:#1f1f1f"><h1 style="font:700 19px/1.3 ${FONT};margin:0 0 10px;color:#1f1f1f">${esc(title)}</h1><p style="margin:0 0 16px">${esc(lead)}</p>
<table role="presentation" cellspacing="0" cellpadding="0"><tr><td bgcolor="#0b4f71" style="border-radius:6px;background-color:#0b4f71"><a href="${esc(href)}" style="display:inline-block;padding:12px 18px;font:700 15px ${FONT};color:#ffffff;text-decoration:none">${esc(button)}</a></td></tr></table>
<p style="margin:16px 0 0;font:13px/1.5 ${FONT};color:#4a5560">Si el botón no funciona, copie este enlace en el navegador:<br><a href="${esc(href)}" style="color:#0b4f71;word-break:break-all">${esc(href)}</a></p>
<p style="margin:12px 0 0;font:13px/1.5 ${FONT};color:#4a5560">${esc(note)}</p></td></tr></table></td></tr></table></body></html>`;
  const text = `${title}\n\n${lead}\n\n${button}: ${href}\n\n${note}\n\nObservatorio ENSO Perú`;
  return { html, text };
}

/** Manda un correo. Si falla, deja el motivo en el registro de la función (Cloudflare → Workers y Pages → enso-peru →
 * Registros en tiempo real), sin direcciones: la página solo dice que no se pudo. */
/** Nombre del programa en cada pedido a n8n o Resend. Un fetch de Cloudflare no manda User-Agent, y muchos
 * servidores (nginx con reglas contra robots delante de n8n) contestan 403 a un pedido sin él, antes de llegar a n8n. */
const UA = 'EnsoPeru-Boletin/1 (+https://enso-peru.pages.dev/)';

/** Tiempo máximo de cada pedido a n8n o Resend: uno colgado no deja la función esperando. */
const MAIL_TIMEOUT_MS = 10000;

/** Por qué no salió un correo, en una línea sin la dirección del destinatario. */
async function mailFailure(how, r) {
  const body = (await r.text().catch(() => '')).replace(/\s+/g, ' ').slice(0, 200);
  let hint = '';
  if (how === 'webhook' && r.status === 404) hint = ' El flujo «correo de confirmación» de n8n no está publicado (activo), o la ruta no es /webhook/enso-boletin-confirmar.';
  else if (how === 'webhook' && r.status === 403 && /<html/i.test(body) && !/authorization/i.test(body)) hint = ' La página 403 es de un servidor delante de n8n (nginx, cortafuegos), no de n8n: revise sus reglas.';
  else if (how === 'webhook' && (r.status === 401 || r.status === 403)) hint = ' BOLETIN_MAIL_WEBHOOK_SECRET no coincide con la credencial «Header Auth» del disparador (cabecera X-Enso-Secret).';
  else if (how === 'webhook' && r.status >= 500) hint = ' El flujo de n8n corrió y falló: ver su ejecución en n8n (credencial de Gmail).';
  return `boletin: no se pudo mandar el correo de confirmación por ${how}: HTTP ${r.status} ${body}.${hint}`;
}

/** Texto UTF-8 → base64 (btoa solo acepta bytes). */
function b64(str) {
  const bytes = new TextEncoder().encode(String(str));
  let bin = '';
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(bin);
}

/** Manda un correo. Devuelve {ok, detail}; si falla, deja ``detail`` en el registro de la función (Cloudflare →
 * Workers y Pages → enso-peru → Registros en tiempo real), sin direcciones: la página solo dice que no se pudo. */
async function sendMail(env, msg) {
  const how = mailer(env);
  let detail = '';
  try {
    let r = null;
    if (how === 'resend') {
      r = await fetch('https://api.resend.com/emails', {
        method: 'POST',
        headers: { Authorization: `Bearer ${env.RESEND_API_KEY}`, 'Content-Type': 'application/json', 'User-Agent': UA },
        body: JSON.stringify({ from: env.BOLETIN_FROM, to: [msg.to], subject: msg.subject, html: msg.html, text: msg.text }),
        signal: AbortSignal.timeout(MAIL_TIMEOUT_MS),
      });
    } else if (how === 'webhook') {
      if (/\/webhook-test\//.test(env.BOLETIN_MAIL_WEBHOOK)) console.error('boletin: BOLETIN_MAIL_WEBHOOK usa /webhook-test/, que solo responde mientras n8n escucha una prueba: usar la URL de producción (/webhook/).');
      r = await fetch(env.BOLETIN_MAIL_WEBHOOK, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Enso-Secret': env.BOLETIN_MAIL_WEBHOOK_SECRET, 'User-Agent': UA },
        // Asunto y HTML en base64: el cortafuegos delante de n8n rechaza (403 de nginx) los pedidos cuyo cuerpo
        // lleva HTML (<!doctype>, <meta>, <style>…), aunque venga como texto JSON, y también los de más de 8 KB
        // (por eso no va el texto plano, que n8n no usa). n8n/nodes/boletin-confirmar.js lo decodifica.
        body: JSON.stringify({ to: msg.to, enc: 'base64', subject_b64: b64(msg.subject), html_b64: b64(msg.html) }),
        signal: AbortSignal.timeout(MAIL_TIMEOUT_MS),
      });
    }
    if (r && r.ok && how === 'webhook') {
      // «Responder» contesta 202 {"ok":true} solo si Gmail aceptó el correo. Algunas versiones de n8n contestan 200
      // vacío cuando el flujo falla antes de «Responder»: eso no es un envío.
      const text = await r.text().catch(() => '');
      let j = null;
      try { j = JSON.parse(text); } catch { /* no es JSON */ }
      if (r.status === 202 || (j && j.ok === true)) return { ok: true, detail: '' }; // 202 solo lo pone «Responder»
      detail = `boletin: no se pudo mandar el correo de confirmación por webhook: n8n contestó HTTP ${r.status} sin confirmar el envío (${text.replace(/\s+/g, ' ').slice(0, 120) || 'vacío'}). El flujo «correo de confirmación» falló antes de «Responder»: ver su ejecución en n8n.`;
      console.error(detail);
      return { ok: false, detail };
    }
    if (r && r.ok) return { ok: true, detail: '' };
    detail = r ? await mailFailure(how, r) : 'boletin: no hay vía de correo configurada.';
  } catch (e) {
    detail = `boletin: no se pudo mandar el correo de confirmación por ${how}: ${String((e && e.message) || e).slice(0, 200)} (¿la dirección de BOLETIN_MAIL_WEBHOOK es correcta y pública, y responde en ${MAIL_TIMEOUT_MS / 1000} s?)`;
  }
  console.error(detail);
  return { ok: false, detail };
}

// ------------------------------------------------------------------------------------------------- topes
async function bump(db, day, k, max) {
  const r = await db.prepare(`INSERT INTO boletin_limits (day, k, n) VALUES (?1, ?2, 1)
    ON CONFLICT(day, k) DO UPDATE SET n = n + 1 RETURNING n`).bind(day, k).first();
  return (r?.n ?? 1) <= max;
}

// ------------------------------------------------------------------------------------------------- vigencia
/** Fecha antes de la cual una suscripción sin confirmar ya venció (la promesa del correo: «se borra en 7 días»). */
const pendingCutoff = (now = Date.now()) => new Date(now - PENDING_DAYS * 864e5).toISOString();
const expired = (row) => row.status === 'pendiente' && String(row.created_at || '') < pendingCutoff();
/** Borra lo vencido: suscripciones sin confirmar de más de 7 días y topes (con el hash de la conexión) de días
 * pasados. Corre en cada suscripción y en cada lectura de la lista (n8n la lee cada hora), así el plazo que promete
 * el correo se cumple aunque nadie más se suscriba. */
async function purge(db) {
  await db.batch([
    db.prepare("DELETE FROM boletin_subs WHERE status = 'pendiente' AND created_at < ?").bind(pendingCutoff()),
    db.prepare('DELETE FROM boletin_limits WHERE day < ?').bind(today()),
  ]);
}

// ------------------------------------------------------------------------------------------------- rutas
async function subscribe(request, env, url, db) {
  if (!sameOrigin(request, url)) return fail(403, 'Origen no permitido.');
  const b = await readJson(request);
  if (!b) return fail(400, 'Solicitud no válida.');
  const done = json({ ok: true, message: 'Si la dirección es válida, le llegó un correo para confirmar.' }, 202);
  // Trampas para programas: un campo oculto lleno o un formulario llenado en menos de 1,5 s. Se responde igual que a una
  // persona, para no enseñarle al programa qué lo delató.
  if (b.sitio_web || !(Number(b.ms) >= MIN_MS)) return done;
  const email = normEmail(b.email);
  if (!email) return fail(422, 'Revise el correo: debe tener la forma nombre@dominio.pe.');
  if (b.acepto !== true) return fail(422, 'Para suscribirse hay que aceptar el uso del correo para este boletín.');
  const freq = cleanFreq(b.frecuencia);
  if (!freq) return fail(422, FREQ_ERR);
  const day = today();
  const conn = await sha256(`${day}:${request.headers.get('CF-Connecting-IP') || ''}:${env.BOLETIN_SECRET}`);
  await purge(db);
  if (!(await bump(db, day, `c:${conn}`, PER_CONN))) return fail(429, 'Demasiados intentos desde esta conexión. Inténtelo mañana.');
  const deps = cleanDeps(b.deps).join(',');
  const pending = await upsertPending(db, email, freq, deps);
  if (!pending) return done;
  const row = await reserveAddressMail(db, pending.id, day);
  if (!row) return done;
  if (!(await bump(db, day, 'enviados', Number(env.BOLETIN_DAILY_CAP) || DAILY_CAP))) return fail(503, 'Hoy ya se mandaron muchos correos de confirmación. Inténtelo mañana.');
  const base = site(env, url);
  const msg = row.status === 'activa'
    ? shortMail({ title: 'Ya está suscrito', lead: 'Alguien (quizá usted) pidió suscribir esta dirección al boletín, y ya lo estaba. No cambió nada. Si quiere cambiar la frecuencia o los departamentos, use este enlace.', button: 'Ver mis preferencias', href: `${base}#/boletin?preferencias=${await token(env, 'preferencias', row.id, email)}`, note: 'Si no fue usted, ignore este correo.' })
    : shortMail({ title: 'Confirme su suscripción', lead: 'Recibimos un pedido para mandar el Boletín de eventos El Niño a esta dirección. Para empezar a recibirlo, confírmelo.', button: 'Confirmar mi suscripción', href: `${base}#/boletin?confirmar=${await token(env, 'confirmar', row.id, email)}`, note: `Si no lo pidió, ignore este correo: no recibirá nada y la dirección se borra en ${PENDING_DAYS} días.` });
  const { ok } = await sendMail(env, { to: email, subject: row.status === 'activa' ? 'Ya está suscrito al Boletín El Niño · Perú' : 'Confirme su suscripción al Boletín El Niño · Perú', ...msg });
  if (!ok) return fail(502, 'No se pudo mandar el correo de confirmación. Inténtelo de nuevo en unos minutos.');
  return done;
}

/** La fila de esta dirección, creada si no existe. Dos pedidos a la vez para la misma dirección nueva (doble clic,
 * dos pestañas) chocaban en el UNIQUE del correo y el segundo respondía 500: ahora el UPSERT es atómico y solo
 * actualiza una fila pendiente. Una suscripción pendiente que se vuelve a pedir renueva su plazo de 7 días (el
 * correo nuevo lo promete) y el consentimiento; una activa no cambia (nadie puede cambiar las preferencias de otro
 * con solo saber su correo). */
async function upsertPending(db, email, freq, deps) {
  const t = nowIso();
  const row = await db.prepare(`INSERT INTO boletin_subs (id, email, status, freq, deps, consent, created_at, updated_at, mail_day, mail_n)
    VALUES (?, ?, 'pendiente', ?, ?, ?, ?, ?, ?, 0)
    ON CONFLICT(email) DO UPDATE SET freq = excluded.freq, deps = excluded.deps, consent = excluded.consent,
      created_at = excluded.created_at, updated_at = excluded.updated_at
    WHERE boletin_subs.status = 'pendiente' RETURNING *`).bind(randomId(), email, freq, deps, `${CONSENT} · ${t}`, t, t, today()).first();
  return row || db.prepare('SELECT * FROM boletin_subs WHERE email = ?').bind(email).first();
}

/** Reserva atómica antes de Gmail/n8n: un timeout puede haber enviado el correo. No devolver el cupo en ese caso.
 * La reserva fallida o el tope global alcanzado no produce un correo. Un pedido atrasado no reinicia el día nuevo. */
async function reserveAddressMail(db, id, day) {
  return db.prepare(`UPDATE boletin_subs
    SET mail_n = CASE WHEN mail_day = ?1 THEN mail_n + 1 ELSE 1 END, mail_day = ?1
    WHERE id = ?2 AND (mail_day IS NULL OR mail_day < ?1 OR (mail_day = ?1 AND mail_n < ?3))
    RETURNING *`).bind(day, id, PER_ADDRESS).first();
}

async function confirm(request, env, url, db) {
  if (!sameOrigin(request, url)) return fail(403, 'Origen no permitido.');
  const b = await readJson(request);
  const row = b && (await fromToken(env, db, 'confirmar', b.t));
  // Vencida aunque la limpieza no haya pasado todavía: el correo dijo «se borra en 7 días».
  if (!row || expired(row)) return fail(404, 'El enlace no es válido o venció. Vuelva a suscribirse.');
  if (row.status !== 'activa') {
    const t = nowIso();
    await db.prepare("UPDATE boletin_subs SET status = 'activa', confirmed_at = ?, updated_at = ? WHERE id = ?").bind(t, t, row.id).run();
  }
  return json({ ok: true });
}

/** La misma frase para una clave dañada, de otro uso, ya usada o de una suscripción anterior: no dice cuál es, sirve en
 * todas y nunca da por hecho algo que no pasó. */
const NOT_REMOVED = 'Este enlace ya no tiene una suscripción que borrar: ya se borró, es de una suscripción anterior o está incompleto. Si le siguen llegando boletines, use «Darse de baja» del último que recibió.';

async function unsubscribe(request, env, url, db) {
  const ct = (request.headers.get('Content-Type') || '').toLowerCase();
  let t = url.searchParams.get('t');
  let uses = ['baja'];
  if (ct.startsWith('application/json')) {
    // Desde la página: mismo origen. Sirve también la clave de preferencias, porque esa página ofrece «Borrar mis datos
    // y darme de baja».
    if (!sameOrigin(request, url)) return fail(403, 'Origen no permitido.');
    t = (await readJson(request))?.t;
    uses = ['baja', 'preferencias'];
  } else {
    // RFC 8058: el programa de correo manda «List-Unsubscribe=One-Click» por POST, desde su servidor.
    const body = (await request.text()).slice(0, 200);
    if (!/(^|&)List-Unsubscribe=One-Click(&|$)/.test(body)) return fail(400, 'Falta List-Unsubscribe=One-Click.');
  }
  const row = await fromToken(env, db, uses, t);
  if (!row) return fail(404, NOT_REMOVED);
  await db.prepare('DELETE FROM boletin_subs WHERE id = ?').bind(row.id).run();
  return json({ ok: true });
}

async function showPrefs(env, url, db) {
  const row = await fromToken(env, db, 'preferencias', url.searchParams.get('t'));
  if (!row || row.status !== 'activa') return fail(404, 'No se encontró una suscripción activa con este enlace.');
  return json({ ok: true, email: mask(row.email), frecuencia: row.freq, deps: row.deps ? row.deps.split(',') : [], since: row.confirmed_at });
}

async function savePrefs(request, env, url, db) {
  if (!sameOrigin(request, url)) return fail(403, 'Origen no permitido.');
  const b = await readJson(request);
  const row = b && (await fromToken(env, db, 'preferencias', b.t));
  if (!row || row.status !== 'activa') return fail(404, 'No se encontró una suscripción activa con este enlace.');
  const freq = cleanFreq(b.frecuencia);
  if (!freq) return fail(422, FREQ_ERR);
  const { meta } = await db.prepare('UPDATE boletin_subs SET freq = ?, deps = ?, updated_at = ? WHERE id = ?').bind(freq, cleanDeps(b.deps).join(','), nowIso(), row.id).run();
  if (!meta.changes) return fail(404, 'Esa suscripción se borró mientras se guardaba.'); // desde otra pestaña
  return json({ ok: true });
}

const prefs = (request, env, url, db, method) => (method === 'GET' ? showPrefs(env, url, db) : savePrefs(request, env, url, db));

async function list(request, env, url, db) {
  // «Bearer <token>» o el token solo (en la credencial de n8n es fácil olvidar «Bearer »), sin espacios de más.
  const auth = (request.headers.get('Authorization') || '').trim().replace(/^bearer\s+/i, '');
  const want = String(env.BOLETIN_LIST_TOKEN || '').trim();
  if (want.length < 24 || !same(auth, want)) return fail(401, 'No autorizado.');
  if (!enabled(env)) return fail(503, offMsg(env));
  await purge(db);
  const { results } = await db.prepare("SELECT id, email, freq, deps FROM boletin_subs WHERE status = 'activa' ORDER BY confirmed_at").all();
  const base = site(env, url);
  const api = `${url.origin}/api/boletin/baja`;
  const subs = [];
  for (const r of results) {
    const baja = await token(env, 'baja', r.id, r.email);
    subs.push({
      id: r.id, email: r.email, frecuencia: r.freq, deps: r.deps ? r.deps.split(',') : [],
      baja: `${base}#/boletin?baja=${baja}`, bajaPost: `${api}?t=${baja}`,
      preferencias: `${base}#/boletin?preferencias=${await token(env, 'preferencias', r.id, r.email)}`,
    });
  }
  return json({ ok: true, count: subs.length, subs });
}

// ------------------------------------------------------------------------------------------------- diagnóstico
async function hex12(text) {
  const d = new Uint8Array(await crypto.subtle.digest('SHA-256', enc.encode(text)));
  return [...d].slice(0, 6).map((b) => b.toString(16).padStart(2, '0')).join('');
}

/** Huella y forma de un secreto: nunca el valor. Avisa de lo que suele romperlo al pegarlo (espacios, saltos de línea,
 * comillas). */
async function shape(v) {
  if (v === undefined || v === null || v === '') return { set: false };
  const t = String(v);
  const issues = [];
  if (/^\s|\s$/.test(t)) issues.push('tiene espacios o saltos de línea al principio o al final');
  if (/^["'`]|["'`]$/.test(t)) issues.push('empieza o termina con comillas');
  if (/^Bearer\s/i.test(t)) issues.push('empieza con «Bearer »: aquí va solo el valor');
  return { set: true, length: t.length, sha256_12: await hex12(t), issues };
}

/** Qué contesta el webhook de n8n a un pedido vacío: 404 = flujo sin publicar o ruta mala; 401/403 = secreto; 500 = el
 * flujo corrió (el pedido vacío lo hace fallar a propósito, sin mandar nada). */
async function probe(urlStr, secret) {
  try {
    const headers = { 'Content-Type': 'application/json', 'User-Agent': UA };
    if (secret !== null) headers['X-Enso-Secret'] = secret;
    const r = await fetch(urlStr, { method: 'POST', headers, body: JSON.stringify({ diagnostico: true }), signal: AbortSignal.timeout(MAIL_TIMEOUT_MS) });
    return { status: r.status, body: (await r.text().catch(() => '')).replace(/\s+/g, ' ').slice(0, 300) };
  } catch (e) {
    return { status: 0, body: String((e && e.message) || e).slice(0, 300) };
  }
}

async function diagnose(request, env, url, db) {
  if (!sameOrigin(request, url)) return fail(403, 'Solo desde la página del boletín.');
  const b = await readJson(request);
  const want = String(env.BOLETIN_LIST_TOKEN || '').trim();
  if (!b || want.length < 24 || typeof b.clave !== 'string' || !same(b.clave.trim(), want.trim())) return fail(401, 'Clave incorrecta: es el valor de BOLETIN_LIST_TOKEN.');
  const out = {
    ok: true,
    mailer: mailer(env) || 'ninguna',
    base: Boolean(env.GEO_DB),
    faltan: missing(env),
    secrets: {
      BOLETIN_SECRET: { ...(await shape(env.BOLETIN_SECRET)), min: 32 },
      BOLETIN_LIST_TOKEN: { ...(await shape(env.BOLETIN_LIST_TOKEN)), min: 24, n8n_header_value_sha256_12: await hex12(`Bearer ${want}`) },
      BOLETIN_MAIL_WEBHOOK: { set: Boolean(env.BOLETIN_MAIL_WEBHOOK), length: String(env.BOLETIN_MAIL_WEBHOOK || '').length, sha256_12: '', issues: [] },
      BOLETIN_MAIL_WEBHOOK_SECRET: await shape(env.BOLETIN_MAIL_WEBHOOK_SECRET),
      RESEND_API_KEY: await shape(env.RESEND_API_KEY),
    },
  };
  const hook = String(env.BOLETIN_MAIL_WEBHOOK || '').trim();
  if (hook) {
    const w = { url: hook, issues: [] };
    if (!/^https:\/\//.test(hook)) w.issues.push('no empieza con https://');
    if (/\/webhook-test\//.test(hook)) w.issues.push('es la Test URL (/webhook-test/): usar la Production URL (/webhook/)');
    if (!/\/webhook\/enso-boletin-confirmar\/?$/.test(hook)) w.issues.push('no termina en /webhook/enso-boletin-confirmar');
    if (hook !== String(env.BOLETIN_MAIL_WEBHOOK)) w.issues.push('tiene espacios o saltos de línea');
    w.sin_secreto = await probe(hook, null);
    w.secreto_falso = await probe(hook, 'no-es-el-secreto');
    w.con_secreto = await probe(hook, env.BOLETIN_MAIL_WEBHOOK_SECRET || '');
    const s = w.con_secreto.status;
    const proxy = (p) => p.status === 403 && /<html/i.test(p.body) && !/authorization/i.test(p.body);
    w.verdict = [w.sin_secreto, w.secreto_falso, w.con_secreto].every(proxy) ? 'Un servidor delante de n8n (nginx, cortafuegos) corta el pedido con su propia página 403 antes de que llegue a n8n: revise sus reglas contra robots o por país o IP (los pedidos salen de Cloudflare).'
      : s === 404 ? 'n8n no tiene ese webhook: el flujo «correo de confirmación» no está publicado, o la ruta no es la de su disparador.'
      : s === 401 || s === 403 ? 'n8n rechaza el secreto: el valor de la credencial «Header Auth» del disparador (nombre X-Enso-Secret) no es igual a BOLETIN_MAIL_WEBHOOK_SECRET. Compare las huellas.'
        : s === 0 ? 'No se pudo llegar a n8n: la dirección está mal o n8n no es accesible desde internet.'
          : s >= 500 && [401, 403].includes(w.secreto_falso.status) ? 'Bien: n8n acepta el secreto y corre el flujo (este pedido vacío falla a propósito, sin mandar nada). Si el correo no sale, el problema está en el nodo Gmail: pruebe con «Mandar un correo de prueba».'
            : s >= 500 ? 'n8n corre el flujo, pero también lo corre con un secreto falso: el disparador no tiene la credencial «Header Auth» elegida.'
              : `Respuesta inesperada (HTTP ${s}).`;
    out.webhook = w;
  }
  const [to] = typeof b.enviar_a === 'string' ? [b.enviar_a.trim().toLowerCase()] : [];
  if (to) {
    if (!EMAIL_RE.test(to)) return fail(422, 'La dirección de prueba no es válida.');
    if (!enabled(env)) return fail(503, offMsg(env));
    const msg = shortMail({ title: 'Prueba del boletín', lead: 'Este es un correo de prueba del diagnóstico de la suscripción. Si le llegó, la vía de correo funciona.', button: 'Ir al boletín', href: `${site(env, url)}#/boletin`, note: 'Lo pidió quien administra el sitio desde el diagnóstico.' });
    // Un correo de verdad: cuenta en el mismo tope diario que los de confirmación.
    if (!(await bump(db, today(), 'enviados', Number(env.BOLETIN_DAILY_CAP) || DAILY_CAP))) return fail(503, 'Hoy ya se mandaron muchos correos. Inténtelo mañana.');
    const r = await sendMail(env, { to, subject: 'Prueba del Boletín El Niño · Perú', ...msg });
    out.prueba = { sent: r.ok, detail: r.detail.slice(0, 500) };
  }
  return json(out, 200, { 'Cache-Control': 'no-store' });
}

export async function handle(request, env) {
  const url = new URL(request.url);
  const path = url.pathname.replace(/^\/api\/boletin\/?/, '').replace(/\/$/, '');
  const method = request.method;
  const routes = { estado: ['GET'], suscribir: ['POST'], confirmar: ['POST'], baja: ['POST'], preferencias: ['GET', 'POST'], lista: ['GET'], diagnostico: ['POST'] };
  if (!routes[path]) return fail(404, 'No existe.');
  if (!routes[path].includes(method)) return fail(405, 'Método no permitido.', { Allow: routes[path].join(', ') });
  if (path === 'estado') return json({ ok: true, enabled: enabled(env) }, 200, { 'Cache-Control': 'public, max-age=300' });
  // La lista y el diagnóstico piden BOLETIN_LIST_TOKEN y responden aunque falte algo, para decir qué falta.
  if (!enabled(env) && path !== 'lista' && path !== 'diagnostico') return fail(503, 'La suscripción por correo todavía no está habilitada.');
  const len = Number(request.headers.get('Content-Length') || 0);
  if (len > MAX_BODY) return fail(413, 'Solicitud demasiado grande.');
  const db = env.GEO_DB;
  try {
    if (db) await ensureSchema(db);
    if (path === 'suscribir') return await subscribe(request, env, url, db);
    if (path === 'confirmar') return await confirm(request, env, url, db);
    if (path === 'baja') return await unsubscribe(request, env, url, db);
    if (path === 'preferencias') return await prefs(request, env, url, db, method);
    if (path === 'diagnostico') return await diagnose(request, env, url, db);
    return await list(request, env, url, db);
  } catch (e) {
    console.error('boletin-subs', e && e.message);
    return fail(500, 'Error del servidor. Inténtelo de nuevo en un momento.');
  }
}
