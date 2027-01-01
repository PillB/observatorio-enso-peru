// Las cuentas que se manejan desde la consola del tablero: qué ve cada una, cómo entra, cuándo deja de entrar y quién puede
// cambiarla. Todo por la API, con una D1 de mentira. Las personas y los correos son inventados.
import assert from 'node:assert/strict';
import { beforeEach, describe, it } from 'node:test';

import { sha256 } from '../../../functions/_lib/sesion.js';
import { COOKIE, handle } from '../../../functions/_lib/tablero.js';
import { puede, rolesConVista, tiposEnPantallas } from '../../../functions/_lib/tablero-permisos.js';
import { dichoCarga, leeSalud, PANTALLAS as CADA_PANTALLA, PERMISOS, PLANTILLAS } from '../../../public/admin/tablero-accesos.js';
import { conSedes, ejemplo, entorno, entrar, filas, guardar, hace, ingestar, ORIGEN, pedir } from './tablero_ayuda.mjs';

const HORA = 3600e3, DIA = 24 * HORA;
const PANTALLAS = ['amanecio', 'viene', 'detalle', 'indicadores'];
const persona = (cambios = {}) => ({ nombre: 'Persona de Prueba', correo: 'persona@prueba.example', roles: [], pantallas: PANTALLAS, interno: true, desde: null, vence: null, ...cambios });

let env, jefa;
beforeEach(async () => {
  env = await entorno({ jefa: ['admin'] });
  jefa = await entrar(env, 'jefa');
});

const accion = (cookie, que, usuario, expectedRev, cuenta) => pedir(env, 'cuentas', { method: 'POST', cookie, body: { accion: que, usuario, expectedRev, ...(cuenta ? { cuenta } : {}) } });
const lista = async (cookie = jefa) => (await (await pedir(env, 'cuentas', { cookie })).json()).cuentas;
const una = async (usuario) => (await lista()).find((c) => c.usuario === usuario);
const conToken = (enlace, crear) => pedir(env, 'invitacion', { method: 'POST', body: { token: enlace.split('#')[1], ...(crear ? { crear: true } : {}) } });
const estado = (cookie, headers) => pedir(env, 'estado', { cookie, headers });

/** Crea la cuenta, abre su invitación y entra. */
async function alta(usuario, cambios = {}) {
  const r = await accion(jefa, 'crear', usuario, 0, persona({ correo: `${usuario}@prueba.example`, ...cambios }));
  assert.equal(r.status, 201, await r.clone().text());
  const { invitacion } = await r.json();
  const { clave } = await (await conToken(invitacion.enlace, true)).json();
  return { clave, cookie: await entrar(env, usuario, clave), enlace: invitacion.enlace };
}

describe('las cuentas que ya existen', () => {
  // El secreto como está hoy: {"usuario": {"hash", "roles"}}. Lo que respondía antes de que hubiera cuentas en la consola.
  const ANTES = {
    lectura: { roles: ['lectura'], veTablero: true, escribir: [] },
    canales: { roles: ['canales'], veTablero: false, escribir: ['continuidad', 'entorno'] },
    seguimiento: { roles: ['seguimiento', 'externo'], veTablero: true, escribir: ['medida', 'registro_externo', 'indicador'] },
    gestion_riesgo: { roles: ['gestion_riesgo', 'externo'], veTablero: false, escribir: ['sede', 'continuidad', 'entorno', 'inspeccion', 'registro_externo'] },
    admin: { roles: ['admin'], veTablero: false, escribir: ['sede', 'medida', 'indicador'] },
  };

  it('entran con la misma contraseña y ven y cargan lo mismo', async () => {
    for (const [usuario, debe] of Object.entries(ANTES)) {
      const cookie = await entrar(env, usuario);
      const { roles, veTablero, escribir } = await (await pedir(env, 'me', { cookie })).json();
      assert.deepEqual({ roles, veTablero, escribir }, debe, usuario);
      assert.equal((await estado(cookie)).status, debe.veTablero ? 200 : 403, usuario);
    }
  });

  it('al pasar una a la consola conserva la contraseña y los permisos, y se cierran las sesiones que abrió con el secreto', async () => {
    const vieja = await entrar(env, 'lectura');
    const antes = await (await pedir(env, 'me', { cookie: vieja })).json();
    const c = await una('lectura');
    const { roles, pantallas, interno } = c;
    assert.equal((await accion(jefa, 'cambiar', 'lectura', c.rev, persona({ roles, pantallas, interno }))).status, 200);
    assert.equal((await estado(vieja)).status, 401);
    assert.equal(filas(env, "SELECT COUNT(*) AS n FROM sesiones WHERE username = 'lectura'")[0].n, 0);
    const despues = await (await pedir(env, 'me', { cookie: await entrar(env, 'lectura') })).json();
    for (const k of ['roles', 'veTablero', 'pantallas', 'interno', 'leer', 'escribir']) assert.deepEqual(despues[k], antes[k], k);
    assert.equal((await una('lectura')).origen, 'panel');
  });

  it('con el secreto mal pegado siguen entrando las de la consola, y la limpieza no borra ningún nombre', async () => {
    const { clave } = await alta('nueva');
    env.TABLERO_DB.sqlite.exec("INSERT INTO auditoria (at, username, event) VALUES ('2026-12-24T00:00:00Z', 'alguien', 'login-fallido')");
    env.TABLERO_USERS = '{"jefa": ';
    assert.ok(await entrar(env, 'nueva', clave));
    assert.equal(filas(env, "SELECT username FROM auditoria WHERE event = 'login-fallido'")[0].username, 'alguien');
  });
});

describe('cada cuenta ve solo sus pantallas', () => {
  const TIPOS = ['sede', 'continuidad', 'infraestructura', 'salud_personal', 'equipo_seguridad', 'entorno', 'inspeccion', 'medida', 'registro_externo'];
  // Copia a mano de lo que usa cada pantalla. No se importa del código.
  const DE_PANTALLA = { amanecio: TIPOS, detalle: TIPOS, indicadores: TIPOS, viene: ['sede', 'continuidad', 'infraestructura', 'medida', 'registro_externo'] };

  beforeEach(async () => {
    await ingestar(env, 'externo', { ...ejemplo('externo'), generadoEn: hace(0), demo: true });
    await ingestar(env, 'prospectiva', { ...ejemplo('prospectiva'), generadoEn: hace(0), demo: true });
    // Una fila de cada tipo, sin pasar por el formulario: aquí se mide lo que sale, no lo que entra.
    await conSedes(env);
    for (const r of ejemplo('interno').registros.filter((x) => x.tipo !== 'sede')) {
      const con = [r.tipo, r.id, hace(30), JSON.stringify(r), hace(30)];
      for (const tabla of [r.tipo === 'salud_personal' ? 'registros_salud' : 'registros', 'vigentes']) {
        env.TABLERO_DB.sqlite.prepare(`INSERT INTO ${tabla} (demo, tipo, id, rev, corte, autor, confirmaciones, cuerpo, guardado_en) VALUES (1, ?, ?, 1, ?, 'prueba', 0, ?, ?)`).run(...con);
      }
    }
  });

  it('las 30 combinaciones de pantallas y frente interno reciben solo lo suyo', async () => {
    const { cookie } = await alta('mira');
    let rev = 1, vistas = 0;
    const presentes = new Set(filas(env, 'SELECT DISTINCT tipo FROM vigentes').map((f) => f.tipo));
    assert.equal(presentes.size, 9, 'el ejemplo trae los nueve tipos');
    for (let n = 1; n < 32; n++) {
      const pantallas = PANTALLAS.filter((_, i) => n & (1 << i)), interno = n >= 16;
      if (!pantallas.length) continue;
      const cambio = await accion(jefa, 'cambiar', 'mira', rev, persona({ correo: 'mira@prueba.example', pantallas, interno }));
      assert.equal(cambio.status, 200);
      rev += 1;
      const r = await (await estado(cookie)).json();
      const esperados = interno ? [...new Set(pantallas.flatMap((p) => DE_PANTALLA[p]))].sort() : null;
      assert.deepEqual(r.interno && [...new Set(r.interno.registros.map((x) => x.tipo))].sort(), esperados, `${pantallas} ${interno}`);
      assert.ok(!interno || r.interno.faltantes.every((x) => esperados.includes(x.tipo)));
      assert.equal(r.prospectiva !== null, pantallas.includes('viene'));
      assert.ok(r.externo, 'lo externo va siempre');
      assert.deepEqual(r.acceso, { pantallas, interno });
      const deAyer = await pedir(env, 'ayer', { cookie });
      assert.equal(deAyer.status, interno ? 200 : 403);
      if (interno) assert.ok((await deAyer.json()).registros.every((x) => esperados.includes(x.tipo)));
      vistas += 1;
    }
    assert.equal(vistas, 30);
  });

  it('sin el frente interno tampoco lo saca por la consola: ni la lista, ni el historial, ni el CSV', async () => {
    const { cookie } = await alta('afuera', { interno: false });
    for (const tipo of [...TIPOS, 'indicador']) {
      for (const ruta of [`registros?tipo=${tipo}`, `exportar?tipo=${tipo}`, `historial?id=${tipo}:DEMO-01`]) assert.equal((await pedir(env, ruta, { cookie })).status, 403, ruta);
      assert.equal((await guardar(env, cookie, tipo, {})).status, 403, tipo);
    }
  });

  it('quien solo ve «Lo que viene» con lo interno no lee en la consola la salud ni el equipo de seguridad', async () => {
    const { cookie } = await alta('viene', { pantallas: ['viene'] });
    for (const tipo of [...TIPOS, 'indicador']) assert.equal((await pedir(env, `registros?tipo=${tipo}`, { cookie })).status, 403, tipo);
  });

  it('una cuenta que solo carga no ve pantallas; el permiso de lo externo anota afuera y no lee nada interno', async () => {
    const { cookie } = await alta('anota', { roles: ['externo'], pantallas: [], interno: false });
    assert.equal((await estado(cookie)).status, 403);
    const { escribir, leer } = await (await pedir(env, 'me', { cookie })).json();
    assert.deepEqual([escribir, leer], [['registro_externo'], ['registro_externo']]);
  });

  it('quitar el frente interno vale desde la solicitud siguiente, y nunca responde 304', async () => {
    const { cookie } = await alta('mira');
    const primera = await estado(cookie), ETag = primera.headers.get('ETag');
    assert.equal((await estado(cookie, { 'If-None-Match': ETag })).status, 304);
    await accion(jefa, 'cambiar', 'mira', 1, persona({ correo: 'mira@prueba.example', interno: false }));
    const r = await estado(cookie, { 'If-None-Match': ETag });
    assert.equal(r.status, 200);
    assert.equal((await r.json()).interno, null);
    // Otra pantalla con los mismos datos: el documento es igual, pero la página tiene que enterarse.
    await accion(jefa, 'cambiar', 'mira', 2, persona({ correo: 'mira@prueba.example', interno: false, pantallas: ['amanecio'] }));
    const uno = (await estado(cookie)).headers.get('ETag');
    await accion(jefa, 'cambiar', 'mira', 3, persona({ correo: 'mira@prueba.example', interno: false, pantallas: ['detalle'] }));
    assert.equal((await estado(cookie, { 'If-None-Match': uno })).status, 200);
  });
});

describe('la invitación', () => {
  const nueva = async () => (await (await accion(jefa, 'crear', 'nueva', 0, persona())).json()).invitacion.enlace;

  it('abrirla no la gasta; el botón la gasta una vez, y la contraseña sirve para entrar', async () => {
    const enlace = await nueva();
    assert.ok(enlace.startsWith(`${ORIGEN}/admin/acceso.html#`), 'el token va después de «#», que el navegador no envía');
    for (let i = 0; i < 3; i++) assert.equal((await conToken(enlace)).status, 200);
    const { clave, usuario } = await (await conToken(enlace, true)).json();
    assert.match(clave, /^[A-Za-z2-9]{16}$/);
    assert.equal(usuario, 'nueva');
    assert.equal((await conToken(enlace, true)).status, 410);
    assert.ok(await entrar(env, 'nueva', clave));
  });

  it('dos toques a la vez dan una sola contraseña', async () => {
    const enlace = await nueva();
    const r = await Promise.all([1, 2, 3].map(() => conToken(enlace, true)));
    assert.deepEqual(r.map((x) => x.status).sort(), [200, 410, 410]);
    const { clave } = await r.find((x) => x.status === 200).json();
    assert.ok(await entrar(env, 'nueva', clave));
  });

  it('vence a las 72 horas', async (t) => {
    const enlace = await nueva(), ahora = Date.now();
    t.mock.timers.enable({ apis: ['Date'], now: ahora + 72 * HORA - 5000 });
    assert.equal((await conToken(enlace)).status, 200);
    t.mock.timers.setTime(ahora + 72 * HORA + 1000);
    assert.equal((await conToken(enlace, true)).status, 410);
  });

  it('invitar otra vez anula la contraseña, las sesiones y el enlace de antes', async () => {
    const { clave, cookie } = await alta('nueva');
    const segundo = (await (await accion(jefa, 'invitar', 'nueva', 1)).json()).invitacion.enlace;
    assert.equal((await estado(cookie)).status, 401);
    assert.equal(await entrar(env, 'nueva', clave), null);
    const tercero = (await (await accion(jefa, 'invitar', 'nueva', 2)).json()).invitacion.enlace;
    assert.equal((await conToken(segundo)).status, 410);
    assert.equal((await conToken(tercero)).status, 200);
  });

  it('suspender o dar de baja a quien no la abrió la deja sin efecto', async () => {
    for (const [usuario, que] of [['una-s', 'suspender'], ['una-b', 'baja']]) {
      const { invitacion } = await (await accion(jefa, 'crear', usuario, 0, persona({ correo: `${usuario}@prueba.example` }))).json();
      assert.equal((await accion(jefa, que, usuario, 1)).status, 200);
      assert.equal((await conToken(invitacion.enlace, true)).status, 410, que);
    }
  });

  it('desde otro sitio, no', async () => {
    const enlace = await nueva();
    const r = await pedir(env, 'invitacion', { method: 'POST', origen: 'https://otro.example', body: { token: enlace.split('#')[1], crear: true } });
    assert.equal(r.status, 403);
    assert.equal((await conToken(enlace)).status, 200);
  });

  it('en la base no quedan ni el token ni la contraseña, y ninguna respuesta lleva la huella', async () => {
    const { clave, enlace } = await alta('nueva');
    const base = ['cuentas', 'cuentas_historia', 'invitaciones', 'auditoria', 'sesiones'].map((t) => JSON.stringify(filas(env, `SELECT * FROM ${t}`))).join();
    assert.ok(!base.includes(clave) && !base.includes(enlace.split('#')[1]));
    const { hash } = filas(env, "SELECT hash FROM cuentas WHERE usuario = 'nueva'")[0];
    assert.match(hash, /^pbkdf2-sha256\$5000\$/);
    for (const ruta of ['cuentas', 'cuentas/registro', 'cuentas/exportar?que=cuentas', 'cuentas/exportar?que=registro']) {
      const texto = await (await pedir(env, ruta, { cookie: jefa })).text();
      assert.ok(!texto.includes('pbkdf2') && !texto.includes(clave), ruta);
    }
  });
});

describe('acceso por un tiempo', () => {
  const iso = (ms) => new Date(ms).toISOString().replace(/\.\d{3}Z$/, 'Z');

  it('vence en ese segundo: se cierra la sesión abierta y el ingreso dice por qué', async (t) => {
    const fin = Math.ceil(Date.now() / 1000) * 1000 + 2 * HORA;
    const { clave, cookie } = await alta('temporal', { vence: iso(fin) });
    t.mock.timers.enable({ apis: ['Date'], now: fin - 1000 });
    assert.equal((await pedir(env, 'me', { cookie })).status, 200);
    t.mock.timers.setTime(fin);
    assert.equal((await pedir(env, 'me', { cookie })).status, 401);
    const r = await pedir(env, 'login', { method: 'POST', body: { username: 'temporal', password: clave } });
    assert.equal(r.status, 403);
    assert.match((await r.json()).error, /venció el \d\d\/\d\d\/\d{4} a las \d\d:\d\d, hora de Lima/);
    // A quien no sabe la contraseña no se le cuenta que la cuenta existe.
    assert.equal((await pedir(env, 'login', { method: 'POST', body: { username: 'temporal', password: 'otra' } })).status, 401);
  });

  it('acortar el plazo de quien ya está adentro también vale', async (t) => {
    const { cookie } = await alta('temporal');
    const fin = Math.ceil(Date.now() / 1000) * 1000 + HORA;
    assert.equal((await accion(jefa, 'cambiar', 'temporal', 1, persona({ vence: iso(fin) }))).status, 200);
    assert.equal((await pedir(env, 'me', { cookie })).status, 200);
    t.mock.timers.enable({ apis: ['Date'], now: fin });
    assert.equal((await pedir(env, 'me', { cookie })).status, 401);
  });

  it('la cookie no dura más que el acceso', async () => {
    const { clave } = await alta('temporal', { vence: iso(Date.now() + HORA) });
    const r = await pedir(env, 'login', { method: 'POST', body: { username: 'temporal', password: clave } });
    const [, dura] = r.headers.get('Set-Cookie').match(/Max-Age=(\d+)/);
    assert.ok(dura > 3500 && dura <= 3600, dura);
  });

  it('empieza el día que se dijo, y no antes', async (t) => {
    const inicio = Math.ceil(Date.now() / 1000) * 1000 + DIA;
    const { clave, cookie } = await alta('futura', { desde: iso(inicio) });
    assert.equal(cookie, null);
    t.mock.timers.enable({ apis: ['Date'], now: inicio });
    assert.ok(await entrar(env, 'futura', clave));
  });

  it('alargar un acceso vencido lo devuelve con la misma contraseña', async (t) => {
    const fin = Math.ceil(Date.now() / 1000) * 1000 + HORA;
    const { clave } = await alta('temporal', { vence: iso(fin) });
    t.mock.timers.enable({ apis: ['Date'], now: fin + HORA });
    assert.equal(await entrar(env, 'temporal', clave), null);
    jefa = await entrar(env, 'jefa');
    assert.equal((await una('temporal')).situacion, 'vencida');
    assert.equal((await accion(jefa, 'cambiar', 'temporal', 1, persona({ vence: iso(fin + DIA) }))).status, 200);
    assert.ok(await entrar(env, 'temporal', clave));
  });
});

describe('quitar el acceso', () => {
  for (const que of ['suspender', 'baja', 'cerrar-sesiones']) {
    it(`${que} cierra las sesiones abiertas`, async () => {
      const { cookie, clave } = await alta('sale');
      assert.equal((await accion(jefa, que, 'sale', 1)).status, 200);
      assert.equal((await pedir(env, 'me', { cookie })).status, 401);
      assert.equal(Boolean(await entrar(env, 'sale', clave)), que === 'cerrar-sesiones');
      assert.equal(filas(env, "SELECT COUNT(*) AS n FROM sesiones WHERE username = 'sale'")[0].n, que === 'cerrar-sesiones' ? 1 : 0);
    });
  }

  it('reactivar una suspendida devuelve la misma contraseña; una baja pide otra invitación', async () => {
    const { clave } = await alta('vuelve');
    await accion(jefa, 'suspender', 'vuelve', 1);
    await accion(jefa, 'reactivar', 'vuelve', 2);
    assert.ok(await entrar(env, 'vuelve', clave));
    await accion(jefa, 'baja', 'vuelve', 3);
    const r = await (await accion(jefa, 'reactivar', 'vuelve', 4)).json();
    assert.equal(await entrar(env, 'vuelve', clave), null);
    assert.ok(r.invitacion.enlace);
  });

  it('una baja que también está en el secreto no vuelve a entrar por él', async () => {
    const c = await una('lectura');
    await accion(jefa, 'cambiar', 'lectura', 0, persona({ roles: c.roles, pantallas: c.pantallas, interno: c.interno }));
    await accion(jefa, 'baja', 'lectura', 1);
    assert.equal(await entrar(env, 'lectura'), null);
  });

  it('nombre y correo de una baja se borran a los dos años; el usuario y lo que hizo quedan', async (t) => {
    await alta('antigua');
    await accion(jefa, 'baja', 'antigua', 1);
    const limpia = async (ms) => { t.mock.timers.setTime(ms); await entrar(env, 'jefa'); return filas(env, "SELECT nombre, correo FROM cuentas WHERE usuario = 'antigua'")[0]; };
    const ahora = Date.now();
    t.mock.timers.enable({ apis: ['Date'], now: ahora });
    assert.equal((await limpia(ahora + 730 * DIA)).correo, 'antigua@prueba.example');
    assert.deepEqual(await limpia(ahora + 733 * DIA), { nombre: null, correo: null });
    assert.ok(filas(env, "SELECT 1 AS si FROM auditoria WHERE username = 'antigua'").length);
  });
});

describe('quién puede cambiar una cuenta', () => {
  it('solo quien administra: las demás reciben 403 en todas las rutas, y queda anotado', async () => {
    for (const usuario of ['lectura', 'canales', 'seguimiento', 'externo']) {
      const cookie = await entrar(env, usuario);
      for (const ruta of ['cuentas', 'cuentas/registro', 'cuentas/exportar?que=cuentas']) assert.equal((await pedir(env, ruta, { cookie })).status, 403, `${usuario} ${ruta}`);
      assert.equal((await accion(cookie, 'crear', 'intrusa', 0, persona())).status, 403, usuario);
      assert.ok(filas(env, `SELECT 1 AS si FROM auditoria WHERE username = '${usuario}' AND event = 'sin-permiso' AND item_id = 'cuentas'`).length, usuario);
    }
    assert.equal((await pedir(env, 'cuentas')).status, 401);
    assert.equal(await una('intrusa'), undefined);
  });

  it('nadie cambia la suya, y las de rescate no se cambian desde el sitio', async () => {
    const { cookie } = await alta('otra-jefa', { roles: ['admin'] });
    for (const que of ['cambiar', 'suspender', 'baja', 'invitar', 'revisar', 'cerrar-sesiones']) {
      assert.equal((await accion(cookie, que, 'otra-jefa', 1, persona({ roles: ['admin'] }))).status, 403, que);
      assert.equal((await accion(cookie, que, 'jefa', 0, persona())).status, 403, que);
    }
    assert.ok((await una('jefa')).origen === 'rescate');
  });

  it('una fila en la tabla con el nombre de una cuenta de rescate no la reemplaza', async () => {
    await alta('nueva');
    env.TABLERO_DB.sqlite.exec(`INSERT INTO cuentas SELECT 'jefa', 1, 'X', 'x@prueba.example', hash, '{"roles":[],"pantallas":[],"interno":false}', NULL, NULL, 'baja', creada_en, creada_por, cambiada_en, cambiada_por, clave_en, NULL, NULL FROM cuentas WHERE usuario = 'nueva'`);
    assert.equal((await pedir(env, 'cuentas', { cookie: jefa })).status, 200);
    assert.equal((await una('jefa')).situacion, 'activa');
    const otra = await entrar(env, 'jefa');
    assert.equal((await pedir(env, 'cuentas', { cookie: otra })).status, 200, 'y puede entrar de nuevo: el disparador no la toma por una cuenta pasada');
  });

  it('si alguien quitó el disparador para volver atrás, la limpieza de cada hora lo repone', async () => {
    await alta('nueva');
    const hay = () => env.TABLERO_DB.sqlite.prepare("SELECT COUNT(*) AS n FROM sqlite_master WHERE name = 'sesiones_solo_del_panel'").get().n;
    env.TABLERO_DB.sqlite.exec("DROP TRIGGER sesiones_solo_del_panel; DELETE FROM intentos WHERE key = 'limpieza'");
    assert.equal(hay(), 0);
    await entrar(env, 'jefa');
    await new Promise(setImmediate);
    assert.equal(hay(), 1);
  });

  it('en la dirección de un despliegue no se entra, no se abre una invitación ni sirve una sesión; lo público sí se lee', async () => {
    const en = (ruta, init = {}) => handle(new Request(`https://abc12345.enso-peru.pages.dev/api/tablero/${ruta}`, { ...init, headers: { Origin: 'https://abc12345.enso-peru.pages.dev', 'Content-Type': 'application/json', Cookie: `${COOKIE}=${jefa}` } }), env);
    const post = (cuerpo) => ({ method: 'POST', body: JSON.stringify(cuerpo) });
    const estados = await Promise.all([en('login', post({ username: 'jefa', password: 'clave-1' })), en('invitacion', post({ token: 'x' })), en('me'), en('estado'), en('cuentas')]);
    assert.deepEqual(estados.map((r) => r.status), [403, 403, 403, 403, 403]);
    assert.match((await estados[0].json()).error, /use la del sitio: enso-peru\.pages\.dev$/);
    assert.equal((await en('salud')).status, 200);
  });

  it('a los 15 minutos de haber entrado pide otra vez la contraseña; volver a entrar basta y cierra la sesión anterior', async (t) => {
    const ahora = Date.now();
    t.mock.timers.enable({ apis: ['Date'], now: ahora + 14 * 60e3 });
    assert.equal((await accion(jefa, 'crear', 'a-tiempo', 0, persona())).status, 201);
    t.mock.timers.setTime(ahora + 16 * 60e3);
    const r = await accion(jefa, 'crear', 'tarde', 0, persona({ correo: 'tarde@prueba.example' }));
    assert.deepEqual([r.status, (await r.json()).confirmar], [403, true]);
    const login = await pedir(env, 'login', { method: 'POST', cookie: jefa, body: { username: 'jefa', password: 'clave-1' } });
    const otra = login.headers.get('Set-Cookie').match(new RegExp(`${COOKIE}=([^;]+)`))[1];
    assert.equal((await pedir(env, 'me', { cookie: jefa })).status, 401);
    assert.equal((await accion(otra, 'crear', 'tarde', 0, persona({ correo: 'tarde@prueba.example' }))).status, 201);
  });

  it('un cambio pedido desde otro sitio no entra', async () => {
    const r = await pedir(env, 'cuentas', { method: 'POST', cookie: jefa, origen: 'https://otro.example', body: { accion: 'crear', usuario: 'intrusa', expectedRev: 0, cuenta: persona() } });
    assert.equal(r.status, 403);
  });

  it('sin cuentas de rescate, siempre queda alguien que administra sin plazo', async () => {
    const a = await alta('admin-a', { roles: ['admin'] }), b = await alta('admin-b', { roles: ['admin'] });
    env.TABLERO_USERS = '{}';
    assert.equal((await accion(a.cookie, 'suspender', 'admin-b', 1)).status, 200);
    assert.equal((await accion(a.cookie, 'reactivar', 'admin-b', 2)).status, 200);
    // Mientras A le quita el permiso a B (o le pone plazo), B ya se lo quitó a A: el segundo cambio dejaría a nadie.
    const b2 = await entrar(env, 'admin-b', b.clave);
    const vence = new Date(Date.now() + DIA).toISOString().replace(/\.\d{3}Z$/, 'Z');
    const db = env.TABLERO_DB, lote = db.batch.bind(db);
    let revA = 1;
    for (const cambios of [{}, { roles: ['admin'], vence }]) {
      let cruce = null;
      db.batch = async (s) => { db.batch = lote; cruce = await accion(b2, 'cambiar', 'admin-a', revA, persona({ correo: 'admin-a@prueba.example' })); return lote(s); };
      const r = await accion(a.cookie, 'cambiar', 'admin-b', 3, persona({ correo: 'admin-b@prueba.example', ...cambios }));
      assert.deepEqual([cruce.status, r.status], [200, 409]);
      assert.match((await r.json()).error, /sin nadie que lo administre/);
      assert.equal((await accion(b2, 'cambiar', 'admin-a', revA + 1, persona({ correo: 'admin-a@prueba.example', roles: ['admin'] }))).status, 200);
      revA += 2;
    }
  });
});

describe('cambios que se cruzan', () => {
  it('dos personas editan la misma cuenta: entra una, y a la otra se le dice', async () => {
    const { cookie } = await alta('otra-jefa', { roles: ['admin'] });
    await alta('tercera');
    const cambia = (c, nombre) => accion(c, 'cambiar', 'tercera', 1, persona({ nombre, correo: 'tercera@prueba.example' }));
    const r = await Promise.all([cambia(jefa, 'Una'), cambia(cookie, 'Otra')]);
    assert.deepEqual(r.map((x) => x.status).sort(), [200, 409]);
    assert.equal((await una('tercera')).rev, 2);
    assert.equal(filas(env, "SELECT COUNT(*) AS n FROM cuentas_historia WHERE usuario = 'tercera'")[0].n, 2);
  });

  it('editar una cuenta mientras la persona crea su contraseña no se la borra', async () => {
    const { invitacion } = await (await accion(jefa, 'crear', 'nueva', 0, persona())).json();
    const db = env.TABLERO_DB, lote = db.batch.bind(db);
    let clave = null;
    db.batch = async (s) => { db.batch = lote; ({ clave } = await (await conToken(invitacion.enlace, true)).json()); return lote(s); };
    assert.equal((await accion(jefa, 'cambiar', 'nueva', 1, persona({ nombre: 'Otro Nombre' }))).status, 200);
    assert.ok(clave && await entrar(env, 'nueva', clave));
  });

  it('el nombre y el correo son opcionales: cuatro cuentas con uno, otro, los dos o ninguno conviven', async () => {
    const casos = { ninguna: ['', ''], tampoco: [null, undefined], 'solo-nombre': ['Solo Nombre', '  '], 'solo-correo': [' ', 'solo@prueba.example'] };
    for (const [usuario, [nombre, correo]] of Object.entries(casos)) {
      const { cookie, enlace } = await alta(usuario, { nombre, correo });
      assert.equal((await estado(cookie)).status, 200, `${usuario} entra con su invitación`);
      assert.match(enlace, /#/);
    }
    assert.deepEqual(filas(env, 'SELECT usuario, nombre, correo FROM cuentas ORDER BY usuario').map((f) => [f.usuario, f.nombre, f.correo]),
      [['ninguna', null, null], ['solo-correo', null, 'solo@prueba.example'], ['solo-nombre', 'Solo Nombre', null], ['tampoco', null, null]]);
    assert.doesNotMatch(await (await pedir(env, 'cuentas/exportar?que=cuentas', { cookie: jefa })).text(), /null/);
  });

  it('quitarle el nombre y el correo a quien los tenía queda en el registro sin repetirlos', async () => {
    await alta('una-cuenta');
    assert.equal((await accion(jefa, 'cambiar', 'una-cuenta', 1, persona({ nombre: '', correo: '' }))).status, 200);
    const c = await una('una-cuenta');
    assert.deepEqual([c.nombre, c.correo], [null, null]);
    const { eventos } = await (await pedir(env, 'cuentas/registro?evento=cuenta', { cookie: jefa })).json();
    assert.deepEqual(eventos[0].detalle.cambio, ['nombre', 'correo']);
    assert.doesNotMatch(JSON.stringify(eventos), /Persona de Prueba|una-cuenta@/);
    assert.equal((await accion(jefa, 'crear', 'otra-cuenta', 0, persona({ correo: 'una-cuenta@prueba.example' }))).status, 201, 'el correo quitado queda libre');
  });

  it('de una baja con nombre y sin correo, o al revés, también se borra a los dos años', async (t) => {
    const ahora = Date.now();
    await alta('con-nombre', { correo: '' });
    await alta('con-correo', { nombre: '' });
    for (const u of ['con-nombre', 'con-correo']) assert.equal((await accion(jefa, 'baja', u, 1)).status, 200);
    t.mock.timers.enable({ apis: ['Date'], now: ahora + 733 * DIA });
    await entrar(env, 'jefa');
    assert.deepEqual(filas(env, 'SELECT nombre, correo FROM cuentas').map((f) => [f.nombre, f.correo]), [[null, null], [null, null]]);
  });

  it('un correo repetido y un usuario que ya existió se rechazan sin guardar nada', async () => {
    await alta('primera');
    const r = await accion(jefa, 'crear', 'segunda', 0, persona({ correo: ' Primera@Prueba.example ' }));
    assert.deepEqual([r.status, (await r.json()).fallas[0].campo], [400, 'correo']);
    assert.equal(await una('segunda'), undefined);
    await accion(jefa, 'baja', 'primera', 1);
    assert.equal((await accion(jefa, 'crear', 'primera', 0, persona())).status, 400);
    assert.equal((await accion(jefa, 'crear', 'lectura', 0, persona())).status, 400, 'tampoco uno del secreto');
  });

  it('lo mal escrito dice en qué campo está', async () => {
    const casos = [[{ correo: 'sin-arroba' }, 'correo'], [{ nombre: 'x\u202ey' }, 'nombre'], [{ pantallas: [], interno: false }, 'permisos'], [{ pantallas: ['todo'] }, 'permisos'],
      [{ roles: ['superadmin'] }, 'permisos'], [{ interno: 'sí' }, 'permisos'], [{ pantallas: [], roles: ['canales'] }, 'interno'], [{ vence: hace(1) }, 'vence'], [{ vence: '2027-02-31T00:00:00' }, 'vence'],
      [{ desde: hace(-48), vence: hace(-24) }, 'desde']];
    for (const [cambios, campo] of casos) {
      const r = await accion(jefa, 'crear', 'mala', 0, persona(cambios));
      assert.equal(r.status, 400, JSON.stringify(cambios));
      assert.deepEqual((await r.json()).fallas.map((f) => f.campo), [campo], JSON.stringify(cambios));
    }
    for (const usuario of ['Ab', 'con espacio', 'ñandu', "x' OR 1=1", '../a', 7]) assert.equal((await accion(jefa, 'crear', usuario, 0, persona())).status, 400, String(usuario));
    assert.equal((await accion(jefa, 'crear', 'mala', 0)).status, 400);
    assert.equal((await accion(jefa, 'cambiar', 'nadie', 1, persona())).status, 404);
    assert.equal((await accion(jefa, 'constructor', 'nadie', 1, persona())).status, 400);
    assert.equal((await accion(jefa, 'cambiar', 'lectura', undefined, persona())).status, 428);
  });
});

describe('un despliegue anterior, con el secreto de su día y la misma base', () => {
  // Lo que hacía el código de antes: huella del token a secas y el rol sin marca.
  const deAntes = async (token) => env.TABLERO_DB.sqlite.prepare('SELECT username, role FROM sesiones WHERE token_hash = ?').get(await sha256(token));

  it('no reconoce la sesión de una cuenta de la consola, y sí la de una del secreto', async () => {
    const { cookie } = await alta('nueva');
    assert.equal(await deAntes(cookie), undefined);
    assert.equal((await deAntes(jefa)).username, 'jefa');
  });

  it('no puede abrir sesión para una cuenta que ya se maneja desde la consola', async () => {
    const c = await una('lectura');
    await accion(jefa, 'cambiar', 'lectura', 0, persona({ roles: c.roles, pantallas: c.pantallas, interno: c.interno }));
    const abre = (usuario) => env.TABLERO_DB.sqlite.prepare('INSERT INTO sesiones (token_hash, username, role, created_at, expires_at) VALUES (?, ?, ?, ?, ?)')
      .run(`huella-${usuario}`, usuario, 'lectura', hace(0), hace(-12));
    assert.throws(() => abre('lectura'), /se maneja desde la consola/);
    abre('seguimiento');
  });
});

describe('el registro', () => {
  it('cada cambio dice quién, qué había y qué hay, sin repetir el nombre ni el correo', async () => {
    await alta('nueva');
    await accion(jefa, 'cambiar', 'nueva', 1, persona({ nombre: 'Nombre Cambiado', interno: false }));
    const { eventos } = await (await pedir(env, 'cuentas/registro?usuario=nueva&evento=cuenta', { cookie: jefa })).json();
    assert.deepEqual(eventos.map((e) => [e.usuario, e.detalle.accion]), [['jefa', 'cambiar'], ['jefa', 'crear']]);
    assert.deepEqual([eventos[0].detalle.antes.interno, eventos[0].detalle.ahora.interno, eventos[0].detalle.cambio], [true, false, ['nombre', 'correo']]);
    const todo = JSON.stringify([filas(env, 'SELECT * FROM auditoria'), filas(env, 'SELECT * FROM cuentas_historia')]);
    assert.doesNotMatch(todo, /Cambiado|prueba\.example/);
  });

  it('`cuentas_historia` solo se agrega', async () => {
    await alta('nueva');
    assert.throws(() => env.TABLERO_DB.sqlite.exec("UPDATE cuentas_historia SET por = 'otro'"), /solo se agrega/);
    assert.throws(() => env.TABLERO_DB.sqlite.exec('DELETE FROM cuentas_historia'), /solo se agrega/);
  });

  it('ver se anota una vez por sesión, no en cada consulta', async () => {
    const { cookie, clave } = await alta('mira');
    for (let i = 0; i < 4; i++) await estado(cookie);
    const vistas = () => filas(env, "SELECT item_id FROM auditoria WHERE username = 'mira' AND event = 'vio'");
    assert.deepEqual(vistas(), [{ item_id: 'tablero-interno' }]);
    await estado(await entrar(env, 'mira', clave));
    assert.equal(vistas().length, 2);
  });

  it('se lee de a cincuenta, sin saltar ni repetir', async () => {
    const pone = env.TABLERO_DB.sqlite.prepare("INSERT INTO auditoria (at, username, event) VALUES (?, 'relleno', 'prueba')");
    for (let i = 0; i < 120; i++) pone.run(hace(0));
    const ids = [];
    for (let antes = ''; ;) {
      const { eventos, hayMas } = await (await pedir(env, `cuentas/registro?evento=prueba&antes=${antes}`, { cookie: jefa })).json();
      ids.push(...eventos.map((e) => e.id));
      if (!hayMas) break;
      antes = ids.at(-1);
    }
    assert.equal(ids.length, 120);
    assert.equal(new Set(ids).size, 120);
  });

  const rellena = (n) => { env.TABLERO_DB.sqlite.exec(`WITH RECURSIVE k(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM k WHERE i < ${n}) INSERT INTO auditoria (at, username, event) SELECT '2026-12-30T00:00:00Z', 'relleno', 'prueba' FROM k`); };
  const baja = async (mas = '') => {
    const r = await pedir(env, `cuentas/exportar?que=registro&evento=prueba${mas}`, { cookie: jefa });
    const lineas = (await r.text()).trimEnd().split('\r\n').slice(1);
    return { sigue: r.headers.get('X-Tablero-Sigue'), filas: Number(r.headers.get('X-Tablero-Filas')), lineas };
  };

  for (const [n, partes] of [[5000, [5000]], [5001, [5000, 1]], [10001, [5000, 5000, 1]]]) {
    it(`con ${n} eventos, las partes suman ${n} sin repetir ninguno`, async () => {
      rellena(n);
      const ids = [], tamanos = [];
      for (let sigue = ''; sigue !== null;) {
        const p = await baja(`&partes=1${sigue && `&antes=${sigue}`}`);
        assert.equal(p.filas, p.lineas.length);
        ids.push(...p.lineas.map((l) => l.split(',')[0]));
        tamanos.push(p.lineas.length);
        sigue = p.sigue;
      }
      assert.deepEqual(tamanos, partes);
      assert.equal(new Set(ids).size, n);
    });
  }

  it('pedido por su dirección, el archivo dice en la última línea que faltan filas, y solo si faltan', async () => {
    rellena(5000);
    const justo = await baja();
    assert.equal(justo.lineas.length, 5000);
    assert.doesNotMatch(justo.lineas.at(-1), /Faltan/);
    rellena(1);
    const cortado = await baja();
    assert.equal(cortado.lineas.length, 5001);
    assert.match(cortado.lineas.at(-1), /^"Faltan filas: aquí están las 5000 más recientes/);
  });

  it('el CSV no deja que un nombre se vuelva una fórmula, y la descarga queda anotada', async () => {
    await alta('nueva', { nombre: '=HYPERLINK("http://malo.example")' });
    const texto = await (await pedir(env, 'cuentas/exportar?que=cuentas', { cookie: jefa })).text();
    assert.doesNotMatch(texto, /(^|,)"?=HYPERLINK/m);
    assert.match(texto, /HYPERLINK/);
    assert.deepEqual(filas(env, "SELECT username FROM auditoria WHERE event = 'exportar'"), [{ username: 'jefa' }]);
  });

  it('si no se puede anotar que alguien miró, el tablero sale igual y queda dicho', async (t) => {
    const { cookie } = await alta('mira');
    env.TABLERO_DB.sqlite.exec("CREATE TRIGGER lleno BEFORE INSERT ON vistos BEGIN SELECT RAISE(ABORT, 'lleno'); END");
    const dicho = t.mock.method(console, 'error', () => {});
    assert.equal((await estado(cookie)).status, 200);
    assert.equal(dicho.mock.callCount(), 1);
  });
});

describe('desde dónde se entra', () => {
  const CHROME = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36';
  const IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.6 Mobile/15E148 Safari/604.1';
  const LIMA = { country: 'PE', region: 'Lima Province', city: 'Lima', asOrganization: 'Red de Prueba', latitude: '-12.04', longitude: '-77.03', postalCode: '15001' };
  const entraDe = (cf, ua, password = 'clave-1', username = 'lectura') => pedir(env, 'login', { method: 'POST', cf, headers: { 'User-Agent': ua }, body: { username, password } });
  const ingresos = async (usuario = 'lectura') => (await (await pedir(env, `cuentas/ingresos?usuario=${usuario}`, { cookie: jefa })).json()).ingresos;

  it('anota lugar, red y navegador, sin coordenadas, código postal ni el texto del navegador', async () => {
    await entraDe(LIMA, CHROME);
    const [e] = await ingresos();
    assert.deepEqual(e, { en: e.en, evento: 'login', ip: '203.0.113.9', pais: 'PE', region: 'Lima Province', ciudad: 'Lima', red: 'Red de Prueba', equipo: 'Chrome en Windows', nuevo: [] });
    assert.doesNotMatch(JSON.stringify(filas(env, 'SELECT * FROM auditoria')), /12\.04|77\.03|15001|Mozilla/);
  });

  it('avisa de un país o un navegador nuevo, no del primero ni de uno conocido; los fallos no cuentan como conocidos', async () => {
    await entraDe(LIMA, CHROME);
    await entraDe({ ...LIMA, country: 'BR', city: 'Manaus' }, CHROME, 'mal');
    await entraDe(LIMA, IPHONE);
    await entraDe({ ...LIMA, country: 'BR', city: 'Manaus' }, CHROME);
    await entraDe(LIMA, CHROME);
    assert.deepEqual((await ingresos()).reverse().map((e) => [e.evento, e.nuevo]),
      [['login', []], ['login-fallido', []], ['login', ['equipo']], ['login', ['pais']], ['login', []]]);
    const c = await una('lectura');
    assert.deepEqual([c.ingresosMes, c.fallidosMes, c.paisNuevo.pais], [4, 1, 'BR']);
    assert.equal((await una('canales')).ingresosMes, 0);
  });

  it('cada persona ve su ingreso anterior y cuántas veces fallaron desde entonces', async (t) => {
    t.mock.timers.enable({ apis: ['Date'], now: Date.now() });
    const me = async () => (await pedir(env, 'me', { cookie: await entrar(env, 'lectura') })).json();
    assert.equal((await me()).ingresoAnterior, null);
    t.mock.timers.tick(5000);
    await entraDe({ ...LIMA, city: 'Piura' }, IPHONE);
    t.mock.timers.tick(5000);
    await entraDe(LIMA, CHROME, 'mal');
    t.mock.timers.tick(5000);
    const { ingresoAnterior: a } = await me();
    assert.deepEqual([a.ciudad, a.equipo, a.fallidos], ['Piura', 'Safari en iOS', 1]);
  });

  it('al mes se borran el lugar y el navegador con la IP; que entró y a qué hora queda', async (t) => {
    await entraDe(LIMA, CHROME);
    const ahora = Date.now();
    const fila = () => filas(env, "SELECT event, ip, detail FROM auditoria WHERE username = 'lectura'")[0];
    t.mock.timers.enable({ apis: ['Date'], now: ahora + 29 * DIA });
    await entrar(env, 'jefa');
    assert.match(fila().detail, /Lima/);
    t.mock.timers.setTime(ahora + 31 * DIA);
    await entrar(env, 'jefa');
    assert.deepEqual(fila(), { event: 'login', ip: null, detail: null });
    // El detalle de un cambio de cuenta no es de un ingreso: ese queda.
    assert.ok(filas(env, "SELECT 1 AS si FROM auditoria WHERE event = 'login' AND username = 'jefa'").length >= 3);
  });

  it('crear la contraseña anota desde dónde, y se borra al mes como los ingresos', async (t) => {
    const { invitacion } = await (await accion(jefa, 'crear', 'nueva', 0, persona())).json();
    await pedir(env, 'invitacion', { method: 'POST', cf: LIMA, headers: { 'User-Agent': CHROME }, body: { token: invitacion.enlace.split('#')[1], crear: true } });
    const fila = () => filas(env, "SELECT ip, detail FROM auditoria WHERE event = 'clave-creada'")[0];
    assert.match(fila().detail, /"ciudad":"Lima".*Chrome en Windows/);
    t.mock.timers.enable({ apis: ['Date'], now: Date.now() + 31 * DIA });
    await entrar(env, 'jefa');
    assert.deepEqual(fila(), { ip: null, detail: null });
  });

  it('sin lo que agrega Cloudflare, o con un país que no conoce, entra igual', async () => {
    assert.equal((await entraDe(undefined, '')).status, 200);
    assert.equal((await entraDe({ country: 'XX', city: 7 }, 'curl/8.5')).status, 200);
    for (const e of await ingresos()) assert.deepEqual([e.pais, e.ciudad, e.equipo, e.nuevo], [null, null, 'Otro programa', []]);
  });

  it('quien entró desde un solo país no lleva aviso, y la lista trae solo ingresos, no lo que miró', async () => {
    await entraDe(LIMA, CHROME);
    const login = await entraDe(LIMA, `${CHROME} Edg/143.0.0.0`);
    await pedir(env, 'estado', { cookie: login.headers.get('Set-Cookie').match(new RegExp(`${COOKIE}=([^;]+)`))[1] });
    assert.equal(filas(env, "SELECT 1 AS si FROM auditoria WHERE event = 'vio' AND username = 'lectura'").length > 0, true);
    assert.deepEqual((await ingresos()).map((e) => [e.evento, e.equipo]), [['login', 'Edge en Windows'], ['login', 'Chrome en Windows']]);
    assert.equal((await una('lectura')).paisNuevo, null);
  });

  it('un nombre de red larguísimo se corta, y sin decir de qué cuenta se pide el dato', async () => {
    await entraDe({ ...LIMA, asOrganization: 'x'.repeat(5000) }, CHROME);
    assert.equal((await ingresos())[0].red.length, 80);
    assert.equal((await pedir(env, 'cuentas/ingresos', { cookie: jefa })).status, 400);
  });

  it('solo lo ve quien administra', async () => {
    assert.equal((await pedir(env, 'cuentas/ingresos?usuario=jefa', { cookie: await entrar(env, 'lectura') })).status, 403);
  });
});

it('una base de antes, sin las tablas de cuentas, las crea en el primer ingreso y no pierde nada', async () => {
  await conSedes(env);
  for (const t of ['cuentas_historia', 'cuentas_guardia', 'invitaciones', 'vistos']) env.TABLERO_DB.sqlite.exec(`DROP TABLE ${t}`);
  env.TABLERO_DB.sqlite.exec('DROP TRIGGER sesiones_solo_del_panel; DROP TABLE cuentas');
  const cookie = await entrar(env, 'jefa');
  assert.ok(cookie);
  assert.equal((await pedir(env, 'cuentas', { cookie })).status, 200);
  assert.equal(filas(env, 'SELECT COUNT(*) AS n FROM registros')[0].n, 3);
  assert.equal((await handle(new Request(`${ORIGEN}/api/tablero/salud`), env)).status, 200);
});

it('pedir datos nuevos se da con al menos una pantalla, y se dice aparte de lo que carga', async () => {
  const sin = await accion(jefa, 'crear', 'pide', 0, persona({ roles: ['canales', 'pedir_datos'], pantallas: [], interno: false }));
  assert.deepEqual([sin.status, (await sin.json()).fallas.map((f) => f.campo)], [400, ['roles']]);
  const { cookie } = await alta('pide', { roles: ['pedir_datos'], pantallas: ['amanecio'], interno: false });
  const { roles, leer, escribir } = await (await pedir(env, 'me', { cookie })).json();
  assert.deepEqual({ roles, leer, escribir }, { roles: ['pedir_datos'], leer: [], escribir: [] });
  assert.equal(dichoCarga({ roles: ['pedir_datos'] }), 'No carga nada; pide datos nuevos');
  assert.equal(dichoCarga({ roles: ['canales', 'pedir_datos'] }), 'Canales; pide datos nuevos');
  assert.equal(dichoCarga({ roles: ['canales'] }), 'Canales');
});

describe('la salud del personal', () => {
  const subconjuntos = (l) => l.reduce((v, x) => [...v, ...v.map((y) => [...y, x])], [[]]);

  it('la consola avisa justo cuando la cuenta la puede leer de verdad, en todas las combinaciones de permisos', () => {
    for (const roles of subconjuntos(PERMISOS.map((p) => p.id))) {
      for (const pantallas of subconjuntos(CADA_PANTALLA.map((p) => p.id))) {
        for (const interno of [true, false]) {
          const c = { roles, pantallas, interno };
          const real = puede(rolesConVista(c), 'leer', 'salud_personal') || tiposEnPantallas(c).includes('salud_personal');
          assert.equal(leeSalud(c), real, JSON.stringify(c));
        }
      }
    }
  });

  it('de las plantillas, solo «Solo ver, todo» la abre: administrar no, y una cuenta nueva no empieza viéndola', () => {
    assert.deepEqual(PLANTILLAS.filter((p) => leeSalud(p.permisos)).map((p) => p.id), ['ver']);
    assert.equal(leeSalud(PLANTILLAS[0].permisos), false);
  });

  /** La base sigue siendo la misma: lo que cambia es el modo del sitio. */
  const enReal = () => { env = { ...env, TABLERO_MODO: 'real' }; };
  const SIN = { interno: false }, CON = { interno: true };

  it('en demostración la da una sola persona; con datos reales, ninguna, ni al crear ni al cambiar', async () => {
    assert.equal((await accion(jefa, 'crear', 'uno', 0, persona({ ...CON, correo: 'uno@prueba.example' }))).status, 201);
    assert.equal((await accion(jefa, 'crear', 'dos', 0, persona({ ...SIN, correo: 'dos@prueba.example' }))).status, 201);
    enReal();
    const antes = filas(env, 'SELECT * FROM cuentas').length;
    for (const [k, con] of [CON, { ...SIN, roles: ['personas'] }, { ...SIN, roles: ['seguimiento'] }].entries()) {
      const r = await accion(jefa, 'crear', `tres${k}`, 0, persona({ ...con, correo: `tres${k}@prueba.example` }));
      assert.equal(r.status, 403);
      assert.match((await r.json()).error, /segunda persona.*No se guardó nada/);
      assert.equal((await accion(jefa, 'cambiar', 'dos', 1, persona({ ...con, correo: 'dos@prueba.example' }))).status, 403);
    }
    assert.equal(filas(env, 'SELECT * FROM cuentas').length, antes);
    assert.equal((await una('dos')).rev, 1);
    assert.equal((await accion(jefa, 'crear', 'cuatro', 0, persona({ pantallas: ['viene'], ...CON, correo: 'cuatro@prueba.example' }))).status, 201, 'lo interno sin la salud, sí');
  });

  it('con datos reales tampoco se invita ni se reactiva a quien ya la tenía, ni sirve la invitación que quedó pendiente', async () => {
    await alta('uno', CON);
    const pendiente = (await (await accion(jefa, 'crear', 'dos', 0, persona({ ...CON, correo: 'dos@prueba.example' }))).json()).invitacion.enlace;
    await accion(jefa, 'suspender', 'uno', 1);
    enReal();
    assert.equal((await accion(jefa, 'reactivar', 'uno', 2)).status, 403);
    assert.equal((await accion(jefa, 'invitar', 'dos', 1)).status, 403);
    for (const crear of [false, true]) assert.equal((await conToken(pendiente, crear)).status, 403);
    assert.equal((await una('dos')).situacion, 'pendiente');
    assert.equal((await accion(jefa, 'baja', 'uno', 2)).status, 200, 'quitar el acceso siempre se puede');
  });

  it('con datos reales, la cuenta de la consola que ya la leía queda cerrada hasta que se le quita', async () => {
    const { clave, cookie } = await alta('uno', { ...CON, correo: 'uno@prueba.example' });
    const { cookie: otra } = await alta('dos', { ...SIN, correo: 'dos@prueba.example' });
    assert.equal((await estado(cookie)).status, 200);
    enReal();
    assert.equal((await estado(cookie)).status, 401);
    assert.equal((await estado(otra)).status, 200);
    const r = await pedir(env, 'login', { method: 'POST', body: { username: 'uno', password: clave } });
    assert.equal(r.status, 403);
    assert.match((await r.json()).error, /salud del personal.*otra persona/);
    assert.deepEqual([(await una('uno')).cerradaPorSalud, (await una('dos')).cerradaPorSalud], [true, false]);
    assert.equal((await accion(jefa, 'cambiar', 'uno', 1, persona({ ...SIN, correo: 'uno@prueba.example' }))).status, 200);
    const doc = await (await estado(await entrar(env, 'uno', clave))).json();
    assert.deepEqual([doc.interno, doc.acceso.interno], [null, false]);
  });

  it('con datos reales, la del secreto que la lee sigue entrando y no pasa a la consola ni para corregir su nombre', async () => {
    enReal();
    for (const [usuario, roles] of [['lectura', []], ['personas', ['personas']]]) {
      const { pantallas, interno } = await una(usuario);
      const r = await accion(jefa, 'cambiar', usuario, 0, persona({ roles, pantallas, interno, correo: `${usuario}@prueba.example` }));
      assert.equal(r.status, 403, usuario);
      assert.ok(await entrar(env, usuario), 'sigue entrando con el secreto');
    }
    assert.equal(filas(env, 'SELECT * FROM cuentas').length, 0);
  });

  it('con datos reales, a quien ya la lee se le corrige el nombre, se le acorta o se le quita; no se le alarga', async () => {
    const en = (dias) => hace(-24 * dias), con = { ...CON, correo: 'uno@prueba.example' };
    await alta('uno', { ...con, vence: en(5) });
    enReal();
    assert.equal((await accion(jefa, 'cambiar', 'uno', 1, persona({ ...con, vence: en(9) }))).status, 403);
    assert.equal((await accion(jefa, 'cambiar', 'uno', 1, persona({ ...con, vence: null }))).status, 403);
    assert.equal((await accion(jefa, 'cambiar', 'uno', 1, persona({ ...con, nombre: 'Otro Nombre', vence: en(3) }))).status, 200);
    assert.equal((await accion(jefa, 'cambiar', 'uno', 2, persona({ ...con, ...SIN, vence: null }))).status, 200);
    env = { ...env, TABLERO_MODO: 'demo' };
    const luego = { ...CON, correo: 'dos@prueba.example', vence: en(9) };
    await alta('dos', { ...luego, desde: en(5) });
    enReal();
    assert.equal((await accion(jefa, 'cambiar', 'dos', 1, persona({ ...luego, desde: null }))).status, 403, 'adelantar un acceso que no empezó es darlo');
  });
});
