// Clasificar un reporte: cambiar su estado, anotar y borrar lo que no debe quedar. Solo quien supervisa o administra.
//
// Cada cambio lleva la revisión que la persona veía. El hecho y el cambio van juntos en un lote, y los dos miran esa revisión: de dos
// personas a la vez entra una, y la otra recibe lo que hay ahora.

import { elReporte } from './qa-base.js';
import { aReporte, noExiste } from './qa-lista.js';
import { comoArreglado } from './qa-pruebas.js';
import { fail, json, nowIso } from './sesion.js';
import { horaValida } from './tablero-base.js';
import { ARREGLOS, IDS_MOTIVOS, sePuede } from '../../public/admin/reportes-estados.js';

const texto = (v, max) => (typeof v === 'string' ? v.trim().slice(0, max) : '');
const chocan = (f, s) => json({ error: 'Otra persona cambió este reporte mientras lo miraba. No se guardó nada: revise cómo quedó.', reporte: aReporte(f, s) }, 409);

/** Guarda `cambios` y su hecho si el reporte sigue en la revisión `f.rev`. `si`: otra condición que debe cumplirse en ese momento.
 * `ademas`: lo que tiene que pasar junto con eso o no pasar. */
async function aplica({ db, session }, f, cambios, que, detalle, si = { sql: '', args: [] }, ademas = []) {
  const campos = Object.keys(cambios);
  const [hecho] = await db.batch([
    db.prepare(`INSERT INTO reporte_hechos (reporte, rev, en, quien, que, detalle) SELECT n, rev + 1, ?, ?, ?, ? FROM reportes WHERE n = ? AND rev = ?${si.sql}`)
      .bind(nowIso(), session.username, que, JSON.stringify(detalle), f.n, f.rev, ...si.args),
    db.prepare(`UPDATE reportes SET rev = rev + 1${campos.map((c) => `, ${c} = ?`).join('')} WHERE n = ? AND rev = ?${si.sql}`)
      .bind(...Object.values(cambios), f.n, f.rev, ...si.args),
    ...ademas,
  ]);
  const ahora = await elReporte(db, session, f.n);
  if (!ahora) return noExiste();
  return hecho.meta.changes ? json(aReporte(ahora, session)) : chocan(ahora, session);
}

/** El reporte que se va a cambiar, o la respuesta que lo impide. */
async function elSuyo({ db, body, session }, n) {
  const f = await elReporte(db, session, n);
  if (!f) return { res: noExiste() };
  return f.rev === body.rev ? { f } : { res: chocan(f, session) };
}

// --- Qué se guarda en cada paso ------------------------------------------------------------------------------------------

const LIBRE = { motivo: null, duplicado_de: null, cerrado_en: null, arreglo: null };
const mal = (dice) => ({ res: fail(400, dice) });

/** Un duplicado apunta a otro reporte que se ve y no es duplicado, y nadie puede apuntar a él: si no, se haría una cadena o una vuelta. */
async function deCual({ db, body, session }, f) {
  const otro = await elReporte(db, session, body.duplicadoDe);
  if (!otro || otro.n === f.n) return mal('Escriba el número de otro reporte que exista.');
  if (otro.duplicado_de !== null) return mal(`El ${otro.n} también es un duplicado. Use el número del reporte original.`);
  const si = { sql: ' AND NOT EXISTS (SELECT 1 FROM reportes x WHERE x.duplicado_de = ?) AND EXISTS (SELECT 1 FROM reportes y WHERE y.n = ? AND y.duplicado_de IS NULL)', args: [f.n, otro.n] };
  if (await db.prepare('SELECT 1 AS si FROM reportes WHERE duplicado_de = ? LIMIT 1').bind(f.n).first()) return mal('Otro reporte ya está marcado como duplicado de este. Cierre aquel, o reábralo primero.');
  return { cambios: { duplicado_de: otro.n }, detalle: { duplicadoDe: otro.n }, si };
}

const CON_SU_REGLA = { duplicado: deCual, arreglado: comoArreglado };

async function cerrar(c, f) {
  const { motivo } = c.body, porque = texto(c.body.porque, 1000);
  if (!IDS_MOTIVOS.includes(motivo)) return mal('Elija por qué se cierra.');
  if (!CON_SU_REGLA[motivo] && !porque) return mal('Escriba por qué se cierra.');
  const d = CON_SU_REGLA[motivo] ? await CON_SU_REGLA[motivo](c, f, porque) : { cambios: {}, detalle: {} };
  return d.res ? d : { cambios: { ...LIBRE, motivo, cerrado_en: nowIso(), ...d.cambios }, detalle: { motivo, porque, ...d.detalle }, si: d.si };
}

/** Desde qué hora se ve el arreglo. Se comparan horas y no códigos: el sitio se vuelve a publicar con el mismo código y datos nuevos. */
function porProbar({ body }, f) {
  const { tipo, hora, que } = body.arreglo || {}, cual = texto(que, 200);
  if (!ARREGLOS.some(([t]) => t === tipo)) return mal('Diga si el arreglo es del sitio o del dato.');
  if (!horaValida(hora) || Date.parse(hora) > Date.now() + 3600e3) return mal('Escriba la hora de la publicación o del dato que ya está bien.');
  if (tipo === 'dato' && !cual) return mal('Diga qué fuente o indicador se corrigió.');
  const arreglo = { vuelta: f.rev + 1, tipo, hora, ...(cual ? { que: cual } : {}) };
  return { cambios: { ...LIBRE, arreglo: JSON.stringify(arreglo) }, detalle: { arreglo } };
}

/** Aceptar también es reabrir: borra el cierre, y las pruebas de antes ya no valen porque el arreglo se quita. El plazo vuelve a empezar. */
function aceptar({ body }, f) {
  const reabre = f.estado === 'cerrado', porque = texto(body.porque, 1000);
  if (reabre && !porque) return mal('Escriba por qué se reabre.');
  return { cambios: { ...LIBRE, aceptado: 1, ...(reabre ? { abierto_en: nowIso() } : {}) }, detalle: { porque } };
}

const PASO = { aceptado: aceptar, en_curso: () => ({ cambios: LIBRE, detalle: {} }), por_probar: porProbar, cerrado: cerrar };

/** POST reportes/<n>/estado {rev, a, …}. */
export async function cambiarEstado(c, n) {
  const { f, res } = await elSuyo(c, n);
  if (res) return res;
  const { a } = c.body;
  if (!sePuede(f.estado, a)) return fail(400, 'Ese paso no se puede dar desde el estado en que está.');
  const p = await PASO[a](c, f);
  return p.res ?? aplica(c, f, { estado: a, ...p.cambios }, 'estado', { de: f.estado, a, ...p.detalle }, p.si);
}

/** POST reportes/<n>/nota {rev, nota}: solo la leen quienes clasifican. */
export async function anotar(c, n) {
  const { f, res } = await elSuyo(c, n);
  if (res) return res;
  const nota = texto(c.body.nota, 2000);
  return nota ? aplica(c, f, {}, 'nota', { nota }) : fail(400, 'Escriba la nota.');
}

// --- Borrar ----------------------------------------------------------------------------------------------------------------

/** POST reportes/<n>/borra {rev}: lo que alguien escribió y no debe quedar (sus datos, un insulto). Se va también la captura. */
export async function borrarTexto(c, n) {
  const { f, res } = await elSuyo(c, n);
  if (res) return res;
  const capturas = c.db.prepare('DELETE FROM reporte_imagenes WHERE reporte = ?1 AND EXISTS (SELECT 1 FROM reportes WHERE n = ?1 AND cuerpo IS NULL)').bind(f.n);
  return aplica(c, f, { cuerpo: null, huella: '' }, 'borra-texto', null, undefined, [capturas]);
}
