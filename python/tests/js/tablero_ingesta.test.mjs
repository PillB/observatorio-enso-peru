// Ingesta de los documentos de los robots: token, sha256, orden, tamaño, modo y limpieza.
import assert from 'node:assert/strict';
import { afterEach, beforeEach, describe, it, mock } from 'node:test';

import { deRobot, ejemplo, entorno, entrar, filas, hace, ingestar, pedir, TOKEN } from './tablero_ayuda.mjs';

let env;
beforeEach(async () => { env = await entorno(); });
afterEach(() => mock.timers.reset());

const doc = (generadoEn, extra = {}) => ({ ...deRobot('externo'), generadoEn, ...extra });
const cuantos = () => filas(env, 'SELECT COUNT(*) AS n FROM publicaciones')[0].n;

describe('ingesta', () => {
  it('guarda lo nuevo, repite sin otra fila y rechaza lo más viejo', async () => {
    const nuevo = doc(hace(1));
    assert.equal((await ingestar(env, 'externo', nuevo)).status, 201);
    const otra = await ingestar(env, 'externo', nuevo);
    assert.deepEqual([otra.status, (await otra.json()).repetido], [200, true]);
    assert.equal(cuantos(), 1);
    const viejo = await ingestar(env, 'externo', doc(hace(2)));
    assert.deepEqual([viejo.status, (await viejo.json()).generadoEn], [409, nuevo.generadoEn]);
    assert.equal((await ingestar(env, 'externo', { ...nuevo, corte: hace(5) })).status, 409, 'misma hora, otro contenido');
    assert.equal(cuantos(), 1);
    assert.equal((await ingestar(env, 'externo', doc(hace(0)))).status, 201);
    assert.equal(cuantos(), 2);
  });

  it('cada documento lleva su propia cuenta: una prospectiva vieja entra aunque el externo sea nuevo', async () => {
    await ingestar(env, 'externo', doc(hace(0)));
    assert.equal((await ingestar(env, 'prospectiva', { ...deRobot('prospectiva'), generadoEn: hace(6) })).status, 201);
  });

  it('token errado, ausente o a medias: 401 igual para todos, sin tocar la base', async () => {
    const antes = env.TABLERO_DB.trips;
    const cuerpos = new Set();
    for (const token of ['', 'x', TOKEN.slice(0, -1), `${TOKEN}x`, TOKEN.toUpperCase()]) {
      const r = await ingestar(env, 'externo', doc(hace(1)), { token });
      assert.equal(r.status, 401);
      cuerpos.add(await r.text());
    }
    assert.deepEqual([...cuerpos], ['{"error":"No autorizado."}']);
    assert.equal(env.TABLERO_DB.trips, antes);
  });

  it('sin token configurado, o con uno corto, la ingesta está cerrada', async () => {
    for (const t of [undefined, '', 'corto']) {
      assert.equal((await ingestar({ ...env, TABLERO_INGESTA_TOKEN: t }, 'externo', doc(hace(1)), { token: t || '' })).status, 503);
    }
  });

  it('el token del robot no lee nada ni entra a la consola', async () => {
    for (const ruta of ['estado', 'registros?tipo=sede', 'config', 'me']) {
      assert.equal((await pedir(env, ruta, { headers: { Authorization: `Bearer ${TOKEN}` } })).status, 401, ruta);
    }
    const lee = await pedir(env, 'ingesta/externo', { headers: { Authorization: `Bearer ${TOKEN}` } });
    assert.equal(lee.status, 405);
  });

  it('sha256 que no coincide, JSON roto, otro esquema u hora imposible: 400', async () => {
    const bueno = doc(hace(1));
    assert.equal((await ingestar(env, 'externo', bueno, { hash: '0'.repeat(64) })).status, 400);
    assert.equal((await ingestar(env, 'externo', bueno, { hash: '' })).status, 400);
    assert.equal((await ingestar(env, 'externo', null, { texto: '{"schema":' })).status, 400);
    assert.equal((await ingestar(env, 'externo', null, { texto: 'null' })).status, 400);
    assert.equal((await ingestar(env, 'externo', deRobot('prospectiva'))).status, 400);
    assert.equal((await ingestar(env, 'externo', ejemplo('interno'))).status, 400);
    for (const g of ['2026-13-01T00:00:00Z', '2026-12-24', null, '2026-12-24T10:00:00-05:00']) {
      assert.equal((await ingestar(env, 'externo', doc(g))).status, 400, String(g));
    }
  });

  it('un reloj adelantado bloquea a los siguientes dos minutos como mucho', async () => {
    assert.equal((await ingestar(env, 'externo', doc(hace(-2.5 / 60)))).status, 400);
    assert.equal((await ingestar(env, 'externo', doc(hace(-1.5 / 60)))).status, 201);
  });

  it('un documento que dejaría la pantalla vacía o con un color inventado no reemplaza al bueno', async () => {
    const bueno = doc(hace(1));
    assert.equal((await ingestar(env, 'externo', bueno)).status, 201);
    const [i] = bueno.indicadores;
    const con = (x) => ({ indicadores: [bueno.indicadores[1], { ...i, ...x }] });
    const nivel = (rango) => con({ nivel: { rango, texto: 'x', escala: 'x', original: 'x' } });
    const rotos = [{ fuentes: undefined }, { fuentes: [] }, { fuentes: 'x' }, { fuentes: [{ ...bueno.fuentes[0], estado: 'bien' }] },
      { indicadores: undefined }, { indicadores: [] }, { indicadores: 'x' }, { indicadores: [null] }, con({ estado: 'todo-bien' }),
      nivel(9), nivel(-1), nivel(1.5), nivel('3'), nivel(undefined), con({ nivel: 'rojo' }), con({ nivel: undefined })];
    for (const x of rotos) {
      const r = await ingestar(env, 'externo', { ...bueno, generadoEn: hace(0), ...x });
      assert.equal(r.status, 400, JSON.stringify(x));
      assert.match((await r.json()).error, /^El documento no tiene la forma del contrato\. (fuentes|indicadores)(\[\d\])?: /);
    }
    assert.equal(cuantos(), 1);
    assert.equal((await ingestar(env, 'externo', { ...bueno, generadoEn: hace(0), ...nivel(null) })).status, 201, 'null es «la fuente no da nivel»');
  });

  it('una prospectiva sin corridas no entra; una con todos los modelos caídos sí', async () => {
    const p = { ...deRobot('prospectiva'), generadoEn: hace(1) };
    assert.equal((await ingestar(env, 'prospectiva', { ...p, corridas: [] })).status, 400);
    assert.equal((await ingestar(env, 'prospectiva', { ...p, pronosticos: [{ ...p.pronosticos[0], nivel: { rango: 4 } }] })).status, 400);
    const caidas = p.corridas.map((c) => ({ ...c, estado: 'error' }));
    assert.equal((await ingestar(env, 'prospectiva', { ...p, corridas: caidas, pronosticos: [], expuestos: [] })).status, 201);
  });

  it('1 MB entra y un byte más no, diga lo que diga la cabecera', async () => {
    const base = JSON.stringify(doc(hace(1), { relleno: '' }));
    const de = (n) => base.replace('"relleno":""', `"relleno":"${'x'.repeat(n - Buffer.byteLength(base))}"`);
    assert.equal((await ingestar(env, 'externo', null, { texto: de(1024 * 1024 + 1) })).status, 413);
    assert.equal((await ingestar(env, 'externo', null, { texto: de(1024 * 1024) })).status, 201);
  });

  it('un documento de ejemplo no entra en ningún modo, y uno de verdad entra en los dos', async () => {
    for (const modo of ['demo', 'real']) {
      const sitio = await entorno({}, { TABLERO_MODO: modo });
      for (const tipo of ['externo', 'prospectiva']) {
        const con = (demo) => ingestar(sitio, tipo, { ...deRobot(tipo), generadoEn: hace(1), demo });
        for (const demo of [true, undefined, 'false', 0]) assert.equal((await con(demo)).status, 409, `${modo} ${tipo} ${demo}`);
        assert.equal((await con(false)).status, 201, `${modo} ${tipo}`);
      }
    }
  });

  it('dos envíos distintos con la misma hora a la vez dejan uno', async () => {
    const g = hace(1);
    const r = await Promise.all([ingestar(env, 'externo', doc(g)), ingestar(env, 'externo', doc(g, { corte: hace(5) }))]);
    assert.deepEqual(r.map((x) => x.status).sort(), [201, 409]);
    assert.equal(cuantos(), 1);
  });
});

/** Un documento por hora, al minuto 23, desde `desde` (UTC) y durante `dias` días, con el reloj en cada envío. */
async function publicarPorHora(desde, dias, salta = () => false) {
  mock.timers.enable({ apis: ['Date'], now: Date.parse(desde) });
  for (let h = 0; h < dias * 24; h += 1) {
    const g = new Date(Date.now()).toISOString().replace('.000Z', 'Z');
    if (!salta(g)) assert.equal((await ingestar(env, 'externo', doc(g))).status, 201, g);
    mock.timers.tick(3600e3);
  }
}

describe('limpieza', () => {
  // Medianoche de Lima son las 05:00 UTC: los días del ejemplo empiezan a las 05:23Z.
  it('diez días a 24 documentos por día dejan 7 × 24 más 3 cortes de las 07:00', async () => {
    await publicarPorHora('2027-01-01T05:23:00Z', 10);
    assert.equal(cuantos(), 7 * 24 + 3);
    const cortes = filas(env, "SELECT generado_en FROM publicaciones WHERE dia_lima <= '2027-01-03' ORDER BY n").map((f) => f.generado_en);
    // El corte de las 07:00 de Lima (12:00Z) viene en la corrida de las 07:23 (12:23Z), no en la de las 06:23.
    assert.deepEqual(cortes, ['2027-01-01T12:23:00Z', '2027-01-02T12:23:00Z', '2027-01-03T12:23:00Z']);
  });

  it('si después de las 07:00 no llegó nada, queda el último de la madrugada: ningún día se pierde', async () => {
    await publicarPorHora('2027-01-01T05:23:00Z', 9, (g) => g > '2027-01-01T11' && g < '2027-01-02T05');
    assert.deepEqual(filas(env, "SELECT generado_en FROM publicaciones WHERE dia_lima = '2027-01-01'"), [{ generado_en: '2027-01-01T10:23:00Z' }]);
  });

  it('la llegada del robot borra la IP de los ingresos de hace más de un mes, aunque nadie ingrese', async () => {
    await entrar(env, 'lectura');
    await entrar(env, 'mi-clave-secreta');
    const viejo = new Date(Date.now() - 31 * 864e5).toISOString();
    env.TABLERO_DB.sqlite.exec(`UPDATE auditoria SET at = '${viejo}'`);
    await entrar(env, 'canales', 'mal');
    await ingestar(env, 'externo', doc(hace(0)));
    assert.deepEqual(filas(env, 'SELECT event, username, ip FROM auditoria ORDER BY id').map((f) => [f.event, f.username, Boolean(f.ip)]),
      [['login', 'lectura', false], ['login-fallido', null, false], ['login-fallido', 'canales', true]]);
  });

  it('lo guardado antes con la marca de ejemplo también se reduce a uno por día', async () => {
    await publicarPorHora('2027-01-01T05:23:00Z', 2);
    env.TABLERO_DB.sqlite.exec('UPDATE publicaciones SET demo = 1');
    mock.timers.tick(9 * 24 * 3600e3);
    await ingestar(env, 'externo', doc(hace(0)));
    assert.deepEqual(filas(env, 'SELECT demo, COUNT(*) AS n FROM publicaciones GROUP BY demo'), [{ demo: 0, n: 1 }, { demo: 1, n: 2 }]);
  });

  it('limpiar el externo no toca la prospectiva', async () => {
    mock.timers.enable({ apis: ['Date'], now: Date.parse('2027-01-01T05:23:00Z') });
    for (const g of ['2027-01-01T05:20:00Z', '2027-01-01T05:21:00Z']) await ingestar(env, 'prospectiva', { ...deRobot('prospectiva'), generadoEn: g });
    mock.timers.tick(9 * 24 * 3600e3);
    await ingestar(env, 'externo', doc('2027-01-10T05:00:00Z'));
    assert.equal(filas(env, "SELECT COUNT(*) AS n FROM publicaciones WHERE tipo = 'prospectiva'")[0].n, 2);
  });
});
