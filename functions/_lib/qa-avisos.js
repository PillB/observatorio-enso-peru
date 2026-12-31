// Los correos de los reportes: uno que puede hacer daño, y los del público que nadie miró en un día (docs/qa-reportes.md).
//
// Usan el camino del boletín (BOLETIN_MAIL_WEBHOOK, con n8n y Gmail). El correo es siempre el mismo texto, sin nada de lo que
// escribió la persona. Cada pedido se anota antes de mandarlo: si falla queda pendiente, y lo reintenta el robot de cada hora.
// A quién: QA_AVISOS, en Cloudflare, con las direcciones separadas por comas. Nunca en el repositorio.

import { normEmail, sendMail } from './boletin-subs.js';
import { abiertoAlPublico, borraVencidos, configurado } from './qa-base.js';
import { noTable, nowIso } from './sesion.js';

const HORA = 3600e3;
const REPITE = [0, 4, 8]; // horas: al llegar, y dos veces más si sigue en «nuevo»
const PUBLICO_AL_DIA = 6;
const CUENTAS_AL_DIA = 20;
const MAX_INTENTOS = 48;
const POR_VUELTA = 3;
const OTRA_VEZ_MIN = 10; // un envío que se cortó a la mitad se puede volver a tomar

const hace = (ms) => new Date(Date.now() - ms).toISOString().replace(/\.\d{3}Z$/, 'Z');
export const aQuienes = (env) => [...new Set(String(env.QA_AVISOS || '').split(',').map(normEmail).filter(Boolean))].slice(0, 5);
const sitio = (env) => String(env.SITE_URL || 'https://enso-peru.pages.dev/').replace(/\/?$/, '/');

/** Pide un correo, una sola vez por clave y sin pasar `max` de esa clase en el día. */
const pide = (db, clase, resto, tipo, max) => db.prepare(`INSERT INTO avisos (clave, tipo, pedido) SELECT ?1, ?2, ?3
  WHERE (SELECT COUNT(*) FROM avisos WHERE clave LIKE ?4 AND pedido >= ?5) < ?6 ON CONFLICT DO NOTHING`)
  .bind(`${clase}:${resto}`, tipo, nowIso(), `${clase}:%`, `${nowIso().slice(0, 10)}T00:00:00Z`, max);

/** Uno por reporte y por vez, si lo envió una cuenta. Los del público van juntos: uno por hora, para que un bromista no llene el correo. */
const pideDano = (db, f, vez) => (f.cuenta === null ? pide(db, 'dano-publico', nowIso().slice(0, 13), 'reporte-dano', PUBLICO_AL_DIA)
  : pide(db, 'dano', `${f.n}:${vez}`, 'reporte-dano', CUENTAS_AL_DIA));

/** Lo toma quien llega primero: dos vueltas a la vez no mandan el mismo. */
const tomar = (db, clave) => db.prepare(`UPDATE avisos SET tomado = ?1, intentos = intentos + 1
  WHERE clave = ?2 AND enviado IS NULL AND (tomado IS NULL OR tomado < ?3) RETURNING tipo`).bind(nowIso(), clave, hace(OTRA_VEZ_MIN * 60e3)).first();

/** Salió si al menos una dirección lo recibió. Si no, queda pendiente. */
async function manda(env, db, clave) {
  const a = aQuienes(env);
  const suyo = a.length ? await tomar(db, clave) : null;
  if (!suyo) return false;
  const salieron = await Promise.all(a.map((to) => sendMail(env, { to, kind: suyo.tipo, key: '', site: sitio(env) })));
  if (!salieron.some((x) => x.ok)) return false;
  await db.prepare('UPDATE avisos SET enviado = ? WHERE clave = ?').bind(nowIso(), clave).run();
  return true;
}

const ultimo = (db) => db.prepare("SELECT clave, enviado FROM avisos WHERE clave LIKE 'dano-publico:%' ORDER BY pedido DESC LIMIT 1").first();

/** El correo de esta hora ya salió, antes que este reporte: el suyo va en el que sigue, o mañana si ya salieron los de hoy (el día es UTC). */
async function elSiguiente(db) {
  const { n } = await db.prepare("SELECT COUNT(*) AS n FROM avisos WHERE clave LIKE 'dano-publico:%' AND pedido >= ?").bind(`${nowIso().slice(0, 10)}T00:00:00Z`).first();
  return n < PUBLICO_AL_DIA ? 'despues' : 'manana';
}

/**
 * Al llegar un reporte que puede hacer daño: ¿salió el correo? La persona tiene que saberlo, para avisar por otra vía si no. Que falle
 * el correo no pierde el reporte, que ya está guardado.
 */
export async function pideAviso(env, f) {
  try {
    const db = env.QA_DB;
    await pideDano(db, f, 0).run();
    const u = f.cuenta === null ? await ultimo(db) : { clave: `dano:${f.n}:0`, enviado: null };
    if (!u) return false;
    return u.enviado !== null ? await elSiguiente(db) : await manda(env, db, u.clave);
  } catch (e) {
    console.error('qa', 'aviso', String(e?.name || 'Error'));
    return false;
  }
}

/** Los de cuentas que siguen en «nuevo» y ya les toca otro correo. A los 7 días se deja: los avisos se borran a los 30 y volvería a pedirlos. */
async function vuelveAPedir(db) {
  const { results } = await db.prepare(`SELECT n, cuenta, recibido FROM reportes WHERE estado = 'nuevo' AND gravedad = 'dano' AND cuenta IS NOT NULL
    AND recibido <= ? AND recibido > ? ORDER BY n LIMIT 50`).bind(hace(REPITE[1] * HORA), hace(7 * 24 * HORA)).all();
  const edad = (f) => (Date.now() - Date.parse(f.recibido)) / HORA;
  const faltan = results.flatMap((f) => REPITE.map((h, vez) => [h, vez]).filter(([h, vez]) => vez > 0 && edad(f) >= h).map(([, vez]) => pideDano(db, f, vez)));
  if (faltan.length) await db.batch(faltan);
}

/** Los graves del público que llegaron después del último correo: no los nombró ninguno. */
async function gravesDelPublico(db) {
  const u = await db.prepare("SELECT MAX(pedido) AS en FROM avisos WHERE clave LIKE 'dano-publico:%'").first();
  const f = await db.prepare("SELECT n, cuenta FROM reportes WHERE estado = 'nuevo' AND gravedad = 'dano' AND cuenta IS NULL AND recibido > ? LIMIT 1").bind(u?.en ?? '').first();
  if (f) await pideDano(db, f, 0).run();
}

async function losQueEsperan(db) {
  const f = await db.prepare("SELECT 1 AS si FROM reportes WHERE estado = 'nuevo' AND cuenta IS NULL AND recibido <= ? LIMIT 1").bind(hace(24 * HORA)).first();
  if (f) await pide(db, 'espera', nowIso().slice(0, 10), 'reporte-espera', 1).run();
}

/** A la vez: de uno en uno, tres correos lentos tardan lo que el robot espera por su carga, y creería que no se guardó. */
async function reintenta(env, db) {
  const { results } = await db.prepare(`SELECT clave FROM avisos WHERE enviado IS NULL AND intentos < ${MAX_INTENTOS} ORDER BY tipo, pedido LIMIT ${POR_VUELTA}`).all();
  await Promise.all(results.map(({ clave }) => manda(env, db, clave)));
}

/** Cada hora, movido por el robot del tablero: Pages no tiene reloj. Que falle no toca lo que ese robot vino a guardar. */
export async function alaHora(env) {
  if (!configurado(env)) return;
  try {
    const db = env.QA_DB;
    await borraVencidos(db);
    await vuelveAPedir(db);
    await gravesDelPublico(db);
    if (abiertoAlPublico(env)) await losQueEsperan(db);
    await reintenta(env, db);
  } catch (e) {
    if (!noTable(e)) console.error('qa', 'cada hora', String(e?.name || 'Error')); // sin tablas todavía no hay reportes
  }
}
