// Cifrar lo que ya estaba guardado, cambiar de llave y saber cómo va: GET y POST cifrado, para quien administra.
//
// `registros` no admite cambios (registros_sin_cambios). Cifrar es la única excepción, y va en una transacción: se quita el disparador, se cambian las filas y se
// repone. O pasa todo o no pasa nada, y el disparador nunca queda quitado. Va de a 100 filas por la CPU del plan gratuito: la consola repite hasta acabar.
// Antes de escribir, cada valor cifrado se abre y se compara con el que había.
//
// Cuando no queda nada sin cifrar, otros dos disparadores rechazan un indicador sin cifrar, venga de donde venga.
//
// Si la llave se perdió del todo, se empieza de nuevo con otra: lo que ya no se puede leer pasa a `indicadores_apartados`, sin borrarse, y deja de impedir que
// se guarde. Si la llave aparece, tools/tablero_descifra.py lo lee de un respaldo.
//
// También cuenta con qué cifrado de conexión entra la gente, sin decir quién: hace falta antes de exigir uno poscuántico.

import { enLima, REGISTROS_SIN_BORRADO, REGISTROS_SIN_CAMBIOS } from './tablero-base.js';
import { abrir, diceFalla, estaCifrado, FallaDeCifrado, llavero, sellar } from './tablero-cifrado.js';
import { fail, json, nowIso } from './sesion.js';

const TANDA = 100;
// Por el índice (demo, id, rev): no se recorre el resto del historial.
const DE_INDICADORES = "FROM vigentes v CROSS JOIN registros r ON r.demo = 0 AND r.id = v.id WHERE v.demo = 0 AND v.tipo = 'indicador'";
/** La huella de un valor cifrado, '' si está dañado y null si no está cifrado. Con json_valid: uno dañado haría fallar la consulta entera. */
const huellaDe = (c) => `CASE WHEN ${c} LIKE '{"cif":%' THEN CASE WHEN json_valid(${c}) THEN coalesce(${c} ->> '$.k', '') ELSE '' END END`;
const soloCifrado = (tabla) => `CREATE TRIGGER IF NOT EXISTS ${tabla}_indicador_cifrado BEFORE INSERT ON ${tabla}
     WHEN NEW.tipo = 'indicador' AND NEW.cuerpo NOT LIKE '{"cif":%' BEGIN SELECT RAISE(ABORT, 'indicador sin cifrar'); END`;
const CIERRE = ['registros', 'vigentes'].map(soloCifrado);

// --- Cómo va ---------------------------------------------------------------------------------------------------------

const cuenta = (grupos, si) => grupos.filter(si).reduce((n, g) => n + g.n, 0);

async function llavesDe(env) {
  try {
    const l = await llavero(env);
    return { activa: l.activa?.huella ?? null, hay: new Set(l.porHuella.keys()), problema: null };
  } catch (e) {
    if (!(e instanceof FallaDeCifrado)) throw e;
    return { activa: null, hay: new Set(), problema: diceFalla(e) };
  }
}

/** {llave, problema, total, sinCifrar, danados, conOtra, faltan, cerrado, ilegibles}. `ilegibles`: los dañados y los de llaves que no están. `conOtra`: cifrados con una llave de antes que sigue puesta. `faltan`: huellas de llaves que no están. */
export async function comoVa(db, env) {
  const [{ results: grupos }, { results: cierres }] = await db.batch([
    db.prepare(`SELECT ${huellaDe('r.cuerpo')} AS k, COUNT(*) AS n ${DE_INDICADORES} GROUP BY 1`),
    db.prepare("SELECT name FROM sqlite_master WHERE type = 'trigger' AND name LIKE '%\\_indicador\\_cifrado' ESCAPE '\\'"),
  ]);
  const { activa, hay, problema } = await llavesDe(env);
  return {
    llave: activa, problema, total: cuenta(grupos, () => true), sinCifrar: cuenta(grupos, (g) => g.k === null), danados: cuenta(grupos, (g) => g.k === ''),
    conOtra: cuenta(grupos, (g) => hay.has(g.k) && g.k !== activa), faltan: grupos.map((g) => g.k).filter((k) => k && !hay.has(k)), cerrado: cierres.length === CIERRE.length,
    ilegibles: cuenta(grupos, (g) => g.k !== null && !hay.has(g.k)),
  };
}

/** ¿Están las llaves de todo lo vigente? null si no hay nada cifrado. Es público (GET salud): no dice cuántos hay ni qué llave falta. */
export async function seLeen(db, env) {
  const { results } = await db.prepare(`SELECT DISTINCT ${huellaDe('cuerpo')} AS k FROM vigentes WHERE demo = 0 AND tipo = 'indicador' AND cuerpo LIKE '{"cif":%'`).all();
  if (!results.length) return null;
  const { hay } = await llavesDe(env);
  return results.every((r) => hay.has(r.k));
}

export const verCifrado = async ({ db, env, canal }) => json({ ...await comoVa(db, env), canal: Boolean(canal), conexiones: await conexiones(db) });

// --- Cifrar lo guardado ----------------------------------------------------------------------------------------------

async function pendientes(db, huella) {
  const { results } = await db.prepare(`SELECT r.n, r.id, r.rev, r.corte, r.autor, r.cuerpo ${DE_INDICADORES}
    AND coalesce(${huellaDe('r.cuerpo')}, '-') NOT IN (?1, '') ORDER BY r.n LIMIT ${TANDA}`).bind(huella).all();
  return results;
}

/** Las mismas filas con la llave de ahora, ya comprobadas: lo que se abre es lo que había. */
async function otraVez(env, filas) {
  const claras = await abrir(env, 0, 'indicador', filas), nuevas = await sellar(env, 0, 'indicador', claras), vuelta = await abrir(env, 0, 'indicador', nuevas);
  const mal = nuevas.find((f, i) => !estaCifrado(f.cuerpo) || vuelta[i].cuerpo !== claras[i].cuerpo);
  if (mal) throw new FallaDeCifrado('alterado', `${mal.id}, revisión ${mal.rev}`);
  return nuevas;
}

const cambia = (db, { session, consola, ip }, filas, llave) => {
  const datos = JSON.stringify(filas.map(({ n, id, rev, cuerpo }) => ({ n, id, rev, cuerpo })));
  return db.batch([
    db.prepare('DROP TRIGGER IF EXISTS registros_sin_cambios'),
    db.prepare("UPDATE registros SET cuerpo = (SELECT value ->> 'cuerpo' FROM json_each(?1) WHERE value ->> 'n' = registros.n) WHERE n IN (SELECT value ->> 'n' FROM json_each(?1))").bind(datos),
    db.prepare(`UPDATE vigentes SET cuerpo = (SELECT value ->> 'cuerpo' FROM json_each(?1) WHERE value ->> 'id' = vigentes.id AND value ->> 'rev' = vigentes.rev)
      WHERE demo = 0 AND tipo = 'indicador' AND EXISTS (SELECT 1 FROM json_each(?1) WHERE value ->> 'id' = vigentes.id AND value ->> 'rev' = vigentes.rev)`).bind(datos),
    db.prepare(REGISTROS_SIN_CAMBIOS),
    consola.auditStmt(db, session.username, 'cifrar', ip, null, { filas: filas.length, llave }),
  ]);
};

/** POST cifrado {huella}: la de la copia que la persona guardó, calculada en su navegador. Sin una copia que sirva no se cifra nada. */
export async function cifrarGuardados(c) {
  const { db, env, body } = c, antes = await comoVa(db, env);
  if (body.empezar) return empezarDeNuevo(c, antes);
  if (antes.problema) return fail(503, antes.problema);
  if (!antes.llave) return fail(409, 'Todavía no hay una llave puesta en Cloudflare (TABLERO_CIFRADO). No se cambió nada.');
  if (antes.faltan.length) return fail(409, diceFalla({ clase: 'falta-llave', cual: antes.faltan.join(', ') }));
  if (body.huella !== antes.llave) return fail(409, 'Esa copia no es la llave que usa el sitio. Busque la correcta antes de cifrar. No se cambió nada.');
  const filas = await otraVez(env, await pendientes(db, antes.llave));
  if (filas.length) await cambia(db, c, filas, antes.llave);
  const queda = await comoVa(db, env);
  if (!queda.sinCifrar && !queda.cerrado) await db.batch(CIERRE.map((s) => db.prepare(s)));
  return json({ ...queda, cerrado: !queda.sinCifrar, hechas: filas.length });
}

// --- Empezar de nuevo sin la llave -------------------------------------------------------------------------------------

const APARTADOS = `CREATE TABLE IF NOT EXISTS indicadores_apartados (apartado_en TEXT NOT NULL, n INTEGER NOT NULL, demo INTEGER NOT NULL, tipo TEXT NOT NULL, id TEXT NOT NULL,
  rev INTEGER NOT NULL, corte TEXT NOT NULL, autor TEXT NOT NULL, confirmaciones INTEGER NOT NULL, cuerpo TEXT NOT NULL, guardado_en TEXT NOT NULL)`;
const COLUMNAS = 'demo, tipo, id, rev, corte, autor, confirmaciones, cuerpo, guardado_en';
/** Los de una llave perdida o que ni eso dicen. ?1: las huellas perdidas, en JSON. */
const PERDIDOS = (c) => `demo = 0 AND tipo = 'indicador' AND (${huellaDe(c)} = '' OR ${huellaDe(c)} IN (SELECT value FROM json_each(?1)))`;

/** Todo en una transacción. Si de un indicador queda algo que sí se lee, su valor más nuevo vuelve a ser el vigente. */
const aparta = (db, { session, consola, ip }, antes) => {
  const perdidas = JSON.stringify(antes.faltan);
  return db.batch([
    db.prepare(APARTADOS),
    db.prepare(`INSERT INTO indicadores_apartados (apartado_en, n, ${COLUMNAS}) SELECT ?2, n, ${COLUMNAS} FROM registros WHERE ${PERDIDOS('cuerpo')}`).bind(perdidas, nowIso()),
    db.prepare('DROP TRIGGER IF EXISTS registros_sin_borrado'),
    db.prepare(`DELETE FROM registros WHERE ${PERDIDOS('cuerpo')}`).bind(perdidas),
    db.prepare(REGISTROS_SIN_BORRADO),
    db.prepare(`DELETE FROM vigentes WHERE ${PERDIDOS('cuerpo')}`).bind(perdidas),
    db.prepare(`INSERT INTO vigentes (${COLUMNAS}) SELECT ${COLUMNAS} FROM registros r WHERE demo = 0 AND tipo = 'indicador'
      AND NOT EXISTS (SELECT 1 FROM vigentes v WHERE v.demo = 0 AND v.tipo = 'indicador' AND v.id = r.id)
      AND n = (SELECT x.n FROM registros x WHERE x.demo = 0 AND x.id = r.id ORDER BY x.corte DESC, x.rev DESC LIMIT 1)`),
    consola.auditStmt(db, session.username, 'cifrar', ip, null, { apartados: antes.ilegibles, perdidas: antes.faltan, llave: antes.llave }),
  ]);
};

/** POST cifrado {empezar: true, huella, faltan}: `huella` es la de la copia de la llave nueva; `faltan`, lo que la persona vio que se perdía. */
async function empezarDeNuevo(c, antes) {
  const { db, env, body } = c, igual = (a, b) => Array.isArray(a) && [...a].sort().join() === [...b].sort().join();
  if (antes.problema) return fail(503, antes.problema);
  if (!antes.ilegibles) return fail(409, 'Todo lo guardado se puede leer: no hace falta empezar de nuevo. No se cambió nada.');
  if (!antes.llave) return fail(409, 'Primero ponga la llave nueva en Cloudflare (TABLERO_CIFRADO) y espere a que se publique. No se cambió nada.');
  if (body.huella !== antes.llave) return fail(409, 'Esa copia no es la llave nueva que usa el sitio. No se cambió nada.');
  if (!igual(body.faltan, antes.faltan)) return fail(409, 'Cambió qué llaves faltan desde que abrió esta página. Recárguela y revise. No se cambió nada.');
  await aparta(db, c, antes);
  return json({ ...await comoVa(db, env), apartados: antes.ilegibles });
}

// --- Con qué conexión se entra ---------------------------------------------------------------------------------------

export const POSCUANTICO = 'X25519MLKEM768';
const CONOCIDOS = new Set([POSCUANTICO, 'X25519', 'P-256', 'P-384', 'P-521', 'UNK', 'NONE']);
const DIAS = 30;
/** El intercambio de llaves que negoció el navegador con Cloudflare (`request.cf`); «sin dato» si no lo dice. */
export const grupoDe = (request) => {
  const g = request.cf?.tlsClientKeyExchangeGroup;
  return g ? (CONOCIDOS.has(g) ? g : 'otro') : 'sin dato';
};

const TABLA = 'CREATE TABLE IF NOT EXISTS conexiones (dia TEXT NOT NULL, grupo TEXT NOT NULL, n INTEGER NOT NULL, PRIMARY KEY (dia, grupo)) WITHOUT ROWID';
/** Suma uno por ingreso. Es una cuenta: si falla, nadie se queda sin entrar. */
export async function cuentaConexion(db, request) {
  try {
    await db.batch([db.prepare(TABLA), db.prepare('INSERT INTO conexiones (dia, grupo, n) VALUES (?, ?, 1) ON CONFLICT (dia, grupo) DO UPDATE SET n = n + 1').bind(enLima(nowIso()).dia, grupoDe(request))]);
  } catch (e) {
    console.error('tablero', 'conexiones', String(e?.name || 'Error'));
  }
}

async function conexiones(db) {
  const desde = enLima(new Date(Date.now() - DIAS * 864e5).toISOString()).dia;
  const [, { results }] = await db.batch([db.prepare(TABLA), db.prepare('SELECT grupo, SUM(n) AS n FROM conexiones WHERE dia > ? GROUP BY grupo ORDER BY n DESC, grupo').bind(desde)]);
  return results;
}
