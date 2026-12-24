// Configuración del tablero: vencimientos, peligros, reglas del contraste y cortes de acción.
//
// Cada cambio es una fila nueva en `configuracion` y deja en la auditoría el valor anterior y el nuevo. Mientras nadie
// guarde una, valen los valores provisionales de abajo.

import { NOMBRES } from '../../public/admin/tablero-campos.js';
import { esDemo } from './tablero-base.js';
import { fail, json, nowIso } from './sesion.js';

const PELIGROS = [['lluvias', 'Lluvias extremas'], ['quebradas', 'Activación de quebradas'], ['huaicos', 'Huaicos'],
  ['deslizamientos', 'Deslizamientos'], ['derrumbes', 'Derrumbes'], ['inundaciones', 'Inundaciones'], ['aniegos', 'Aniegos']];

/** Provisional: nadie lo votó todavía (se dice en `origen`) y los plazos son los del handover. */
export const INICIAL = {
  maxHoras: { continuidad: 12, infraestructura: 24, salud_personal: 24, equipo_seguridad: 12, entorno: 6, inspeccion: 720 },
  peligros: PELIGROS.map(([id, nombre], i) => ({ id, nombre, orden: i + 1, origen: 'provisional' })),
  reglas: { 'C2.radioKm': 10, 'C5.crecimiento': 0.2, 'P.accion': 0.2 },
};

export async function leerConfig(db, demo) {
  const f = await db.prepare('SELECT rev, cuerpo, autor, guardado_en FROM configuracion WHERE demo = ? ORDER BY rev DESC LIMIT 1').bind(demo).first();
  return f ? { rev: f.rev, config: JSON.parse(f.cuerpo), autor: f.autor, guardadoEn: f.guardado_en } : { rev: 0, config: INICIAL, autor: null, guardadoEn: null };
}

const falla = (campo, mensaje) => ({ campo, mensaje });
const esObjeto = (v) => Boolean(v) && typeof v === 'object' && !Array.isArray(v);
const esNumero = (v) => typeof v === 'number' && Number.isFinite(v);
const ID_RE = /^[a-z0-9_-]{1,40}$/;
const REGLA_RE = /^[A-Za-z0-9_.-]{1,40}$/;

function fallasMaxHoras(m) {
  if (!esObjeto(m)) return [falla('maxHoras', 'Faltan los vencimientos.')];
  return Object.entries(m).filter(([t, h]) => !NOMBRES.includes(t) || !esNumero(h) || h <= 0 || h > 8760)
    .map(([t]) => (NOMBRES.includes(t) ? falla(`maxHoras.${t}`, 'Escriba las horas: más de 0 y hasta 8760.') : falla('maxHoras', 'Hay un tipo de registro desconocido.')));
}

const ORIGENES = ['provisional', 'votacion'];
const CLAVES_PELIGRO = ['id', 'nombre', 'orden', 'origen'];
const nombreBien = (n) => typeof n === 'string' && n.trim() !== '' && n.length <= 80;

function peligroBien(p) {
  const claves = esObjeto(p) ? Object.keys(p).sort().join() : '';
  return claves === CLAVES_PELIGRO.join() && ID_RE.test(p.id) && nombreBien(p.nombre) && Number.isInteger(p.orden) && p.orden > 0 && ORIGENES.includes(p.origen);
}

const repite = (lista) => new Set(lista).size !== lista.length;

function fallasPeligros(ps) {
  if (!Array.isArray(ps) || !ps.length || ps.length > 30) return [falla('peligros', 'Indique entre 1 y 30 peligros.')];
  const mal = ps.flatMap((p, i) => (peligroBien(p) ? [] : [falla(`peligros.${i}`, 'Cada peligro lleva id, nombre, orden desde 1 y origen (provisional o votacion).')]));
  if (mal.length) return mal;
  return repite(ps.map((p) => p.id)) || repite(ps.map((p) => p.orden)) ? [falla('peligros', 'Hay un peligro o un orden repetido.')] : [];
}

function fallasReglas(r) {
  if (!esObjeto(r) || Object.keys(r).length > 50) return [falla('reglas', 'Faltan las reglas.')];
  return Object.entries(r).every(([k, v]) => REGLA_RE.test(k) && esNumero(v)) ? [] : [falla('reglas', 'Cada regla lleva un nombre corto y un número.')];
}

export function fallasDeConfig(c) {
  if (!esObjeto(c) || Object.keys(c).sort().join() !== 'maxHoras,peligros,reglas') return [falla('', 'La configuración lleva maxHoras, peligros y reglas, nada más.')];
  return [...fallasMaxHoras(c.maxHoras), ...fallasPeligros(c.peligros), ...fallasReglas(c.reglas)];
}

export async function verConfig({ db, env }) {
  return json(await leerConfig(db, esDemo(env)));
}

export async function guardarConfig({ db, env, session, body, ip, consola }) {
  const demo = esDemo(env);
  if (!Number.isInteger(body.expectedRev)) return fail(428, 'Falta la revisión sobre la que hizo el cambio (expectedRev). Recargue la página.');
  const fallas = fallasDeConfig(body.config);
  if (fallas.length) return json({ error: 'Revise la configuración.', fallas }, 400);
  const antes = await leerConfig(db, demo);
  if (body.expectedRev !== antes.rev) return json({ error: 'Otra persona cambió la configuración. Revise y vuelva a guardar.', vigente: antes }, 409);
  const rev = antes.rev + 1;
  const guardadoEn = nowIso();
  try {
    await db.batch([
      db.prepare('INSERT INTO configuracion (demo, rev, cuerpo, autor, guardado_en) VALUES (?, ?, ?, ?, ?)')
        .bind(demo, rev, JSON.stringify(body.config), session.username, guardadoEn),
      // Aparte del límite de auditStmt (4 000 caracteres): aquí el valor anterior y el nuevo van completos.
      db.prepare('INSERT INTO auditoria (at, username, event, item_id, detail, ip) VALUES (?, ?, ?, ?, ?, ?)')
        .bind(guardadoEn, session.username, 'configuracion', `configuracion:${rev}`, JSON.stringify({ antes: antes.config, despues: body.config }), ip),
      consola.bumpStmt(db, `write:${session.username}`, 3600),
    ]);
  } catch (e) {
    if (!/UNIQUE|constraint/i.test(String(e?.message))) throw e;
    return json({ error: 'Otra persona cambió la configuración al mismo tiempo. Revise y vuelva a guardar.', vigente: await leerConfig(db, demo) }, 409);
  }
  return json({ rev, config: body.config, autor: session.username, guardadoEn }, 201);
}
