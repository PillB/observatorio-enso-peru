// Invitaciones: un enlace que sirve una vez para que la persona reciba su contraseña. Quien administra ve el enlace, nunca la
// contraseña (OWASP ASVS 5.0, 6.4.1 y 6.4.6).
//
// El token va después de «#»: el navegador no lo envía al pedir la página, así que no queda en los registros de ningún
// servidor. Abrir la página no lo gasta, porque los correos y los chats abren los enlaces para revisarlos: se gasta al tocar
// el botón. En la base queda solo su huella.

import { checkWrite, clientIp, fail, hashPassword, json, nowIso, sha256 } from './sesion.js';
import { horaZ } from './tablero-base.js';
import { desdeDonde } from './tablero-ingresos.js';
import { saludCerrada, situacion } from './tablero-cuentas.js';

export const INVITACION_HORAS = 72; // alcanza para un fin de semana
const LARGO = 16;
/** Sin las letras que se confunden (0/O, 1/l/I), como python/tools/geo_users.py. 16 al azar son ~92 bits. */
const LETRAS = 'abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789';
const TOKEN_RE = /^[A-Za-z0-9_-]{43}$/;

/** Una contraseña al azar. Se descarta lo que pasa del último múltiplo: con el resto a secas, unas letras saldrían más. */
export function contrasena() {
  const tope = 256 - (256 % LETRAS.length);
  let s = '';
  while (s.length < LARGO) for (const b of crypto.getRandomValues(new Uint8Array(LARGO))) if (b < tope && s.length < LARGO) s += LETRAS[b % LETRAS.length];
  return s;
}

const b64url = (bytes) => btoa(String.fromCharCode(...bytes)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');

/** {stmt, enlace, venceEn}. Una cuenta tiene una sola invitación: la nueva anula la anterior. No dura más que la cuenta. */
export async function nuevaInvitacion(db, url, { usuario, vence }) {
  const token = b64url(crypto.getRandomValues(new Uint8Array(32)));
  const plazo = horaZ(Date.now() + INVITACION_HORAS * 3600e3), venceEn = vence && vence < plazo ? vence : plazo;
  return {
    venceEn, enlace: `${url.origin}/admin/acceso.html#${token}`,
    stmt: db.prepare(`INSERT INTO invitaciones (usuario, token_hash, vence_en) VALUES (?, ?, ?)
      ON CONFLICT (usuario) DO UPDATE SET token_hash = excluded.token_hash, vence_en = excluded.vence_en`).bind(usuario, await sha256(token), venceEn),
  };
}

const YA_NO = 'Esta invitación ya se usó, venció o fue reemplazada por otra. Pida una nueva a quien administra el tablero.';

/** Crea la contraseña y gasta la invitación, todo o nada. Dos toques a la vez: el segundo ya no encuentra la invitación. */
async function gasta({ db, consola, request }, usuario, huella) {
  const clave = contrasena(), ahora = nowIso(), ip = clientIp(request);
  const [r] = await db.batch([
    db.prepare(`UPDATE cuentas SET hash = ?, clave_en = ? WHERE usuario = ? AND estado = 'activa'
      AND EXISTS (SELECT 1 FROM invitaciones i WHERE i.usuario = cuentas.usuario AND i.token_hash = ? AND i.vence_en > ?)`)
      .bind(await hashPassword(clave), ahora, usuario, huella, ahora),
    db.prepare('DELETE FROM invitaciones WHERE usuario = ? AND token_hash = ?').bind(usuario, huella),
  ]);
  if (!r.meta.changes) return fail(410, YA_NO);
  await consola.auditStmt(db, usuario, 'clave-creada', ip, `cuenta:${usuario}`, desdeDonde(request)).run();
  return json({ usuario, clave });
}

/** POST invitacion {token, crear}. Sin `crear` solo dice de quién es. No hay sesión todavía: el token es la llave. */
export async function invitacion({ request, url, env, body, consola }) {
  const no = checkWrite(request, url);
  if (no) return no;
  if (!TOKEN_RE.test(String(body.token || ''))) return fail(400, 'El enlace está incompleto. Cópielo entero, con lo que va después de «#».');
  const db = env.TABLERO_DB, huella = await sha256(body.token);
  const f = await db.prepare('SELECT c.*, i.vence_en FROM invitaciones i JOIN cuentas c ON c.usuario = i.usuario WHERE i.token_hash = ? AND i.vence_en > ?').bind(huella, nowIso()).first();
  if (!f || !['pendiente', 'activa', 'futura'].includes(situacion(f))) return fail(410, YA_NO);
  if (saludCerrada(env, f)) return fail(403, 'Esta cuenta incluye la salud del personal, y con datos reales eso necesita la aprobación de otra persona. Escriba a quien administra el tablero.');
  if (body.crear === true) return gasta({ db, consola, request }, f.usuario, huella);
  return json({ usuario: f.usuario, nombre: f.nombre, venceEn: f.vence_en, desde: f.desde, vence: f.vence });
}
