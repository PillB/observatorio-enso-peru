// Documentos de los robots (`tablero-externo/1`, `tablero-publico/1`, `tablero-prospectiva/1`, `tablero-tormentas/1`, `tablero-radar/1` y
// `tablero-alimentos-nube/1`): se
// guardan tal cual, sin interpretarlos.
//
// El robot manda `Authorization: Bearer <token>` y `X-Tablero-Sha256` con el sha256 del cuerpo. El token solo sirve para
// agregar un documento más nuevo: no lee nada, ni borra, ni toca lo que cargan las áreas. Hay cuatro, y cada uno abre solo lo suyo:
// las tormentas se calculan en la computadora de una persona, y lo que se pierda ahí no puede alcanzar para nada más. El del respaldo
// está en un servidor ajeno: es aparte para poder anularlo sin parar a los otros. El de Google Cloud (nube/tablero), por lo mismo.

import { admiteEjemplo, enLima, ES_DE_TORMENTAS, horaValida, horaZ, modo, ultimoDocumento } from './tablero-base.js';
import { fallaDeForma } from './tablero-forma.js';
import { fail, json, nowIso, sameSecret, sha256 } from './sesion.js';

export const MAX_DOCUMENTO = 1536 * 1024; // una fila de D1 admite 2 MB
const TOKEN_MIN = 32;
const ADELANTO_MS = 2 * 60e3;
// Con 7 días completos y un corte diario para siempre, la base gratuita (500 MB) se llenaba en unos cinco meses: cada documento pesa
// 1,1 MB y no 100 kB (docs/tablero/interno.md, «Cuánto ocupa»). Ninguna pantalla lee un documento que no sea el último.
const DIAS_COMPLETOS = 2;
/** Desde el 31 de diciembre de 2026 el externo llega cada 15 minutos: 12 horas de esos ocupan lo mismo que los 2 días de uno por hora. */
const DIAS_COMPLETOS_EXTERNO = 0.5;
const DIAS_CORTES = 60;
const CORTE_LIMA = '07:00:00';
const SALUD_DIAS = 90;

/** Los que abren cada tipo de documento. El primero es el de siempre. */
const TOKENS = { externo: ['TABLERO_INGESTA_TOKEN', 'TABLERO_NUBE_TOKEN'], publico: ['TABLERO_INGESTA_TOKEN', 'TABLERO_NUBE_TOKEN'], alimentos: ['TABLERO_INGESTA_TOKEN', 'TABLERO_NUBE_TOKEN'],
  tormentas: ['TABLERO_TORMENTAS_TOKEN', 'TABLERO_TORMENTAS_RESPALDO_TOKEN'], radar: ['TABLERO_TORMENTAS_TOKEN'] };
const nombresDe = (tipo) => TOKENS[tipo] || ['TABLERO_INGESTA_TOKEN'];
/** Los que están puestos. Uno demasiado corto no vale. */
const tokensDe = (env, tipo) => nombresDe(tipo).map((n) => String(env[n] || '')).filter((t) => t.length >= TOKEN_MIN);

/** El externo llega entero (/1) o sin los campos vacíos (/2). `tablero-alimentos/N` ya es el nombre de precios.json. */
const ESPERADOS = { externo: ['tablero-externo/1', 'tablero-externo/2'], alimentos: ['tablero-alimentos-nube/1'] };
const esperados = (tipo) => ESPERADOS[tipo] ?? [`tablero-${tipo}/1`];
export const tokenListo = (env) => tokensDe(env, 'externo').length > 0;

/** Lee el cuerpo sin pasar de 1,5 MB, aunque la cabecera mienta sobre el largo. null si se pasa. */
async function leerHasta(request, max) {
  if (Number(request.headers.get('Content-Length') || 0) > max || !request.body) return request.body ? null : new Uint8Array();
  const partes = [];
  let total = 0;
  for await (const p of request.body) {
    total += p.length;
    if (total > max) return null;
    partes.push(p);
  }
  const todo = new Uint8Array(total);
  let en = 0;
  for (const p of partes) {
    todo.set(p, en);
    en += p.length;
  }
  return todo;
}

/** El documento leído, o la respuesta de error. */
function abrir(bytes, tipo, env) {
  let doc;
  try {
    doc = JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(bytes));
  } catch {
    return { no: fail(400, 'El cuerpo no es JSON en UTF-8.') };
  }
  if (!esperados(tipo).includes(doc?.schema)) return { no: fail(400, `Se espera un documento ${esperados(tipo).join(' o ')}.`) };
  if (!horaValida(doc.generadoEn)) return { no: fail(400, 'generadoEn debe ser una hora UTC con segundos y Z.') };
  // Sin este tope, un reloj adelantado (o quien robe el token) bloquearía todos los documentos siguientes.
  if (Date.parse(doc.generadoEn) - Date.now() > ADELANTO_MS) return { no: fail(400, 'generadoEn está en el futuro.') };
  if (typeof doc.demo !== 'boolean') return { no: fail(400, 'El documento debe decir demo: true o demo: false.') };
  if (doc.demo && !admiteEjemplo(env, tipo)) return { no: fail(409, `El tablero está en modo ${modo(env)}: no acepta un documento ${tipo} de ejemplo.`) };
  const falla = fallaDeForma(tipo, doc);
  return falla ? { no: fail(400, `El documento no tiene la forma del contrato. ${falla}`) } : { doc };
}

/** Pasados 2 días (el externo, 12 horas) queda un documento por día, hasta los 60: el primero desde las 07:00 de Lima, que ya trae el corte de las 07:00 («cómo
 * amaneció»), o, si después no llegó ninguno, el último de la madrugada. El más nuevo no se borra nunca, por viejo que sea. */
const LIMPIEZA = `DELETE FROM publicaciones WHERE demo = ?1 AND tipo = ?2 AND generado_en <= ?3 AND n NOT IN (
  SELECT n FROM publicaciones WHERE demo = ?1 AND tipo = ?2 AND generado_en = (SELECT MAX(generado_en) FROM publicaciones WHERE demo = ?1 AND tipo = ?2)
  UNION SELECT n FROM (SELECT n, ROW_NUMBER() OVER (PARTITION BY dia_lima ORDER BY hora_lima < ?4,
    CASE WHEN hora_lima < ?4 THEN hora_lima END DESC, hora_lima) AS puesto
    FROM publicaciones WHERE demo = ?1 AND tipo = ?2 AND generado_en > ?5) WHERE puesto = 1)`;

/** De las tormentas y del radar solo sirve la última: sale una cada 15 minutos y lo pasado se guarda, para comprobarlo, en la computadora que
 * las calcula. De la parte pública, también: lo pasado ya está en el documento externo. De los alimentos también: cada archivo trae su propia historia. */
const SOLO_LA_ULTIMA = new Set([...ES_DE_TORMENTAS, 'publico', 'alimentos']);
const soloLaUltima = (db, demo, tipo, doc) => db.prepare('DELETE FROM publicaciones WHERE demo = ? AND tipo = ? AND generado_en < ?').bind(demo, tipo, doc.generadoEn);

const haceDias = (dias) => horaZ(Date.now() - dias * 24 * 3600e3);
export const limpiarPublicaciones = (db, demo, tipo) => db.prepare(LIMPIEZA)
  .bind(demo, tipo, haceDias(tipo === 'externo' ? DIAS_COMPLETOS_EXTERNO : DIAS_COMPLETOS), CORTE_LIMA, haceDias(DIAS_CORTES));

/** Lo que ocupa la base después de guardar, en MB. Va en la respuesta al robot, que tiene el token; `salud` es pública y no lo dice.
 * null: D1 no lo informó, que no es lo mismo que poco. */
function ocupa(resultados) {
  const bytes = resultados.at(-1)?.meta?.size_after;
  return Number.isFinite(bytes) ? Math.round(bytes / 1e5) / 10 : null;
}

/**
 * La salud del personal se borra a los 90 días de la hora del dato (`corte`), no de cuándo se cargó. Si lo vigente venció,
 * se va el registro entero: una revisión anterior que quedara ocuparía el número 1 y el departamento no podría reportar.
 */
export function borrarSaludVieja(db) {
  const limite = horaZ(Date.now() - SALUD_DIAS * 24 * 3600e3);
  return [db.prepare(`DELETE FROM registros_salud WHERE corte < ?1 OR EXISTS (SELECT 1 FROM vigentes v
    WHERE v.demo = registros_salud.demo AND v.tipo = 'salud_personal' AND v.id = registros_salud.id AND v.corte < ?1)`).bind(limite),
    db.prepare("DELETE FROM vigentes WHERE tipo = 'salud_personal' AND corte < ?").bind(limite)];
}

/** Compara con todos aunque el primero coincida: lo que tarda no dice cuál es. */
async function autorizado(request, tokens) {
  const m = (request.headers.get('Authorization') || '').match(/^Bearer (.+)$/);
  return (await Promise.all(tokens.map((t) => sameSecret(m ? m[1] : '', t)))).includes(true);
}

const ultima = (db, env, tipo) => ultimoDocumento(db, env, tipo, 'generado_en, sha256');

/** Respuesta según lo ya guardado: null si el documento es más nuevo. */
function yaGuardado(u, doc, hash) {
  if (!u || doc.generadoEn > u.generado_en) return null;
  if (u.sha256 === hash) return json({ ok: true, repetido: true, generadoEn: u.generado_en });
  return json({ error: 'Ya hay un documento igual de nuevo o más nuevo.', generadoEn: u.generado_en }, 409);
}

/** Lee y comprueba el envío antes de tocar la base: {tipo, doc, hash, bytes} o {no}. */
export async function recibir(request, env, tipo) {
  const tokens = tokensDe(env, tipo);
  if (!tokens.length) return { no: fail(503, `La ingesta no está configurada (${nombresDe(tipo)[0]}).`) };
  if (!await autorizado(request, tokens)) return { no: fail(401, 'No autorizado.') };
  const bytes = await leerHasta(request, MAX_DOCUMENTO);
  if (!bytes) return { no: fail(413, 'El documento pasa de 1,5 MB.') };
  const hash = await sha256(bytes);
  if ((request.headers.get('X-Tablero-Sha256') || '').toLowerCase() !== hash) return { no: fail(400, 'El sha256 no coincide con el cuerpo.') };
  return { tipo, hash, texto: bytes, ...abrir(bytes, tipo, env) };
}

export async function guardarDocumento(db, env, { tipo, doc, hash, texto }) {
  const demo = Number(doc.demo);
  const antes = yaGuardado(await ultima(db, env, tipo), doc, hash);
  if (antes) return antes;
  const { dia, hora } = enLima(doc.generadoEn);
  let hecho;
  try {
    hecho = await db.batch([
      db.prepare(`INSERT INTO publicaciones (demo, tipo, generado_en, dia_lima, hora_lima, sha256, cuerpo, recibido_en)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)`).bind(demo, tipo, doc.generadoEn, dia, hora, hash, new TextDecoder().decode(texto), nowIso()),
      ...(SOLO_LA_ULTIMA.has(tipo) ? [soloLaUltima(db, demo, tipo, doc)]
        : [limpiarPublicaciones(db, 0, tipo), limpiarPublicaciones(db, 1, tipo), ...borrarSaludVieja(db)]), // no hay un reloj en Pages: lo mueve el robot de cada hora
    ]);
  } catch (e) {
    if (!/UNIQUE|constraint/i.test(String(e?.message))) throw e;
    return yaGuardado(await ultima(db, env, tipo), doc, hash);
  }
  return json({ ok: true, generadoEn: doc.generadoEn, baseMB: ocupa(hecho) }, 201);
}
