// «Pedir datos»: una persona con ese permiso pide que se lean ahora las fuentes de afuera (docs/tablero/pedir-datos.md).
//
// Aquí se decide si puede. Quien pide la corrida a GitHub es el reloj de Cloudflare (cloudflare/reloj-tablero), por el vínculo de
// servicio RELOJ: tiene el permiso de GitHub, sabe si ya hay una lectura en camino y cuándo toca la de siempre. Sin el vínculo, el
// botón no sale.
//
// Las reglas están una sola vez, en `situacion`. Dos pedidos a la vez leen lo mismo, así que ninguno actúa sin reservar antes: la
// reserva entra solo si nadie agregó una fila desde que se leyó (comparar y cambiar, en una sola sentencia de D1). El que pierde
// vuelve a leer y encuentra la reserva del otro.

import { horaZ, ultimoDocumento } from './tablero-base.js';
import { pideDatos } from './tablero-permisos.js';
import { fail, json } from './sesion.js';

const MINUTO = 60e3, HORA = 60 * MINUTO;
/** Cada cuenta, una vez en 12 horas; entre todas, una cada media hora. */
export const POR_PERSONA = 12 * HORA;
export const ENTRE_TODOS = 30 * MINUTO;
/** Si GitHub no respondió, nadie gastó su turno; esta pausa evita insistirle sin parar. */
const TRAS_FALLO = 2 * MINUTO;
/** Una reserva sin respuesta: el servidor se cortó a la mitad. */
const RESERVA = MINUTO;
/** Con más que esto, una lectura ya no va a llegar: el trabajo de tablero.yml se corta a los 10 minutos, y 3 de su turno. */
const LECTURA = 15 * MINUTO;

const conectado = (env) => typeof env.RELOJ?.fetch === 'function';
export const seOfrece = (u, env) => pideDatos(u) && conectado(env);

const hora = (ms) => (ms ? horaZ(ms) : null);
/** Las que ocuparon una corrida, o pudieron ocuparla. Una reserva gasta el turno, y solo se devuelve si se sabe que el pedido no salió: si no,
 * cortar la conexión a tiempo, o una respuesta perdida, darían pedidos sin tope. */
const CORRIO = ['pedida', 'reservada'];

/** Lo que espera un documento que todavía no llegó: {estado, hacia}, o null. */
function enCamino(filas, leido, ahora) {
  const f = filas.find((x) => x.estado !== 'fallo' && ahora < x.hasta && leido <= x.antes);
  return f ? { estado: f.estado === 'programada' ? 'programada' : 'en-curso', hacia: f.hacia } : null;
}

/** Las pausas que todavía rigen, la más larga primero: [motivo, desde cuándo se puede otra vez]. */
function pausas(filas, usuario, ahora) {
  const de = (motivo, cumple, dura) => { const f = filas.find(cumple); return [motivo, f ? f.en + dura : 0]; };
  return [
    de('persona', (f) => CORRIO.includes(f.estado) && f.usuario === usuario, POR_PERSONA),
    de('todos', (f) => CORRIO.includes(f.estado), ENTRE_TODOS),
    de('fallo', (f) => f.estado === 'fallo', TRAS_FALLO),
  ].filter(([, desde]) => desde > ahora).sort((a, b) => b[1] - a[1]);
}

/** Qué puede hacer ahora esa cuenta. `filas`, de la más nueva a la más vieja; `leido`, la hora del último documento. */
export function situacion(filas, leido, usuario, ahora) {
  const camino = enCamino(filas, leido, ahora);
  if (camino) return camino;
  const [pausa] = pausas(filas, usuario, ahora);
  return pausa ? { estado: 'espera', motivo: pausa[0], desde: pausa[1] } : { estado: 'lista' };
}

async function lee({ db, env, session }) {
  const [{ results: filas }, doc] = await Promise.all([
    db.prepare('SELECT n, usuario, en, estado, hacia, hasta, antes FROM actualizaciones ORDER BY n DESC').all(),
    ultimoDocumento(db, env, 'externo', 'generado_en'),
  ]);
  const leido = doc ? Date.parse(doc.generado_en) : 0, ahora = Date.now();
  return { ...situacion(filas, leido, session.username, ahora), leido, ahora, visto: filas[0]?.n ?? 0 };
}

/** Lo que sale hacia la página. No dice qué otra cuenta pidió. */
const dice = ({ estado, motivo, hacia, desde, leido }) => json({ estado, ...(motivo ? { motivo } : {}), hacia: hora(hacia), desde: hora(desde), datosDe: hora(leido) });

/** El número de la reserva, o null si otro pedido entró primero. */
async function reserva({ db, session }, { visto, ahora, leido }) {
  const { meta } = await db.prepare(`INSERT INTO actualizaciones (usuario, en, estado, hasta, antes) SELECT ?1, ?2, 'reservada', ?3, ?4
    WHERE COALESCE((SELECT MAX(n) FROM actualizaciones), 0) = ?5`).bind(session.username, ahora, ahora + RESERVA, leido, visto).run();
  return meta.changes ? meta.last_row_id : null;
}

const FALLO = { estado: 'fallo', hacia: null };
/** Pudo haber salido: la reserva queda como está, y cuenta para los dos topes. */
const INCIERTA = { estado: 'incierta', hacia: null };
const seEntiende = (x) => ['apagado', 'fallo', 'incierta'].includes(x?.estado) || (['pedida', 'programada', 'en-curso'].includes(x?.estado) && Number.isFinite(x.hacia));

/** Lo que hizo el reloj. Un 4xx suyo es que no llegó a pedir; lo que no se entienda, que no se sabe. */
async function alReloj(env, leido) {
  try {
    const r = await env.RELOJ.fetch('https://reloj/actualiza', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ leido }) });
    if (r.status >= 400 && r.status < 500) return FALLO;
    const x = await r.json();
    return seEntiende(x) ? x : INCIERTA;
  } catch (e) {
    console.error('tablero', 'reloj', String(e?.name || 'Error'));
    return INCIERTA;
  }
}

/** Hasta cuándo vale cada respuesta sin volver a preguntar a GitHub. */
const HASTA = {
  pedida: (ahora) => ahora + LECTURA,
  programada: (_, hacia) => hacia,
  'en-curso': (ahora, hacia) => Math.max(hacia, ahora + TRAS_FALLO),
};

const conPermiso = (f) => (c) => {
  if (!pideDatos(c.session)) return fail(403, 'Su cuenta no puede pedir datos nuevos. Pida ese permiso a quien administra el tablero.');
  return conectado(c.env) ? f(c) : fail(503, 'Pedir datos nuevos todavía no está encendido en este sitio.');
};

export const verActualizacion = conPermiso(async (c) => dice(await lee(c)));

export const pedirActualizacion = conPermiso(async (c) => {
  const { db, env, session, consola, ip } = c;
  const antes = await lee(c);
  if (antes.estado !== 'lista') return dice(antes);
  const n = await reserva(c, antes);
  if (n === null) return dice(await lee(c));
  const r = await alReloj(env, antes.leido), ahora = Date.now();
  // «Apagado» se guarda como un fallo: tampoco gastó el turno de nadie.
  const estado = HASTA[r.estado] ? r.estado : 'fallo';
  const resuelve = db.prepare('UPDATE actualizaciones SET estado = ?, hacia = ?, hasta = ? WHERE n = ?').bind(estado, r.hacia ?? null, HASTA[r.estado]?.(ahora, r.hacia) ?? ahora, n);
  await db.batch([...(r.estado === 'incierta' ? [] : [resuelve]), consola.auditStmt(db, session.username, 'pide-datos', ip, r.estado)]);
  return dice({ ...r, leido: antes.leido });
});
