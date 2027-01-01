// Ingesta de los documentos de los robots: token, sha256, orden, tamaño, modo y limpieza.
import assert from 'node:assert/strict';
import { afterEach, beforeEach, describe, it, mock } from 'node:test';

import { ultimoDocumento } from '../../../functions/_lib/tablero-base.js';
import { limpiarPublicaciones } from '../../../functions/_lib/tablero-ingesta.js';
import { ejemplo, entorno, entrar, filas, hace, ingestar, pedir, TOKEN } from './tablero_ayuda.mjs';

let env;
beforeEach(async () => { env = await entorno(); });
afterEach(() => mock.timers.reset());

const doc = (generadoEn, extra = {}) => ({ ...ejemplo('externo'), generadoEn, ...extra });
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

  it('el externo entra en su forma corta; los demás no tienen otra', async () => {
    assert.equal((await ingestar(env, 'externo', doc(hace(1), { schema: 'tablero-externo/2' }))).status, 201);
    assert.equal((await ingestar(env, 'externo', doc(hace(0), { schema: 'tablero-externo/3' }))).status, 400);
    assert.equal((await ingestar(env, 'prospectiva', { ...ejemplo('prospectiva'), schema: 'tablero-prospectiva/2' })).status, 400);
  });

  it('cada documento lleva su propia cuenta: una prospectiva vieja entra aunque el externo sea nuevo', async () => {
    await ingestar(env, 'externo', doc(hace(0)));
    assert.equal((await ingestar(env, 'prospectiva', { ...ejemplo('prospectiva'), generadoEn: hace(6) })).status, 201);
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
    assert.equal((await ingestar(env, 'externo', ejemplo('prospectiva'))).status, 400);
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
    const p = { ...ejemplo('prospectiva'), generadoEn: hace(1) };
    assert.equal((await ingestar(env, 'prospectiva', { ...p, corridas: [] })).status, 400);
    assert.equal((await ingestar(env, 'prospectiva', { ...p, pronosticos: [{ ...p.pronosticos[0], nivel: { rango: 4 } }] })).status, 400);
    const caidas = p.corridas.map((c) => ({ ...c, estado: 'error' }));
    assert.equal((await ingestar(env, 'prospectiva', { ...p, corridas: caidas, pronosticos: [], expuestos: [] })).status, 201);
  });

  it('1,5 MB entran y un byte más no, diga lo que diga la cabecera', async () => {
    const base = JSON.stringify(doc(hace(1), { relleno: '' }));
    const de = (n) => base.replace('"relleno":""', `"relleno":"${'x'.repeat(n - Buffer.byteLength(base))}"`);
    assert.equal((await ingestar(env, 'externo', null, { texto: de(1536 * 1024 + 1) })).status, 413);
    assert.equal((await ingestar(env, 'externo', null, { texto: de(1536 * 1024) })).status, 201);
  });

  it('lo de las instituciones entra como verdad también en demostración; un ejemplo, solo en demostración', async () => {
    for (const demo of [undefined, 'true', 'false', 0]) assert.equal((await ingestar(env, 'externo', doc(hace(1), { demo }))).status, 400, String(demo));
    const real = { ...env, TABLERO_MODO: 'real' };
    assert.equal((await ingestar(real, 'externo', doc(hace(1)))).status, 409);
    for (const tipo of ['externo', 'prospectiva']) assert.equal((await ingestar(env, tipo, { ...ejemplo(tipo), demo: false, generadoEn: hace(1) })).status, 201, tipo);
  });

  it('se ve el más nuevo, sea ejemplo o de verdad, y uno viejo no entra por ser del otro grupo', async () => {
    const s = await entrar(env, 'lectura');
    const visto = async (e = env) => (await (await pedir(e, 'estado', { cookie: s })).json()).externo;
    await ingestar(env, 'externo', doc(hace(3)));
    assert.equal((await visto()).demo, true);
    assert.equal((await ingestar(env, 'externo', doc(hace(4), { demo: false }))).status, 409);
    const verdad = hace(2); // una vez: pedir la hora de nuevo al comparar fallaba si entre las dos cambiaba el segundo
    await ingestar(env, 'externo', doc(verdad, { demo: false }));
    assert.deepEqual([(await visto()).demo, (await visto()).generadoEn], [false, verdad]);
    await ingestar(env, 'externo', doc(hace(1)));
    assert.equal((await visto()).demo, true);
    assert.equal((await (await pedir(env, 'salud')).json()).horasDesdeExterno, 1);
    const pedidas = [];
    await ultimoDocumento({ prepare: (sql) => ({ bind: () => ({ first: () => pedidas.push(sql) }) }) }, env, 'externo');
    const plan = env.TABLERO_DB.sqlite.prepare(`EXPLAIN QUERY PLAN ${pedidas[0]}`).all('externo').map((x) => x.detail);
    assert.ok(plan.filter((x) => /SEARCH publicaciones USING INDEX/.test(x)).length === 2 && !plan.some((x) => /SCAN publicaciones/.test(x)), `lee una fila de cada grupo: ${JSON.stringify(plan)}`);
    const real = { ...env, TABLERO_MODO: 'real' };
    assert.equal((await visto(real)).generadoEn, verdad, 'con datos reales, el ejemplo más nuevo no se ve');
    assert.equal((await (await pedir(real, 'salud')).json()).horasDesdeExterno, 2);
  });

  it('dos envíos distintos con la misma hora a la vez dejan uno', async () => {
    const g = hace(1);
    const r = await Promise.all([ingestar(env, 'externo', doc(g)), ingestar(env, 'externo', doc(g, { corte: hace(5) }))]);
    assert.deepEqual(r.map((x) => x.status).sort(), [201, 409]);
    assert.equal(cuantos(), 1);
  });
});

/** Un documento cada `cada` minutos, desde `desde` (UTC) y durante `dias` días, con el reloj en cada envío. */
async function publicarPorHora(desde, dias, salta = () => false, cada = 60) {
  mock.timers.enable({ apis: ['Date'], now: Date.parse(desde) });
  for (let h = 0; h < dias * 24 * 60; h += cada) {
    const g = new Date(Date.now()).toISOString().replace('.000Z', 'Z');
    if (!salta(g)) assert.equal((await ingestar(env, 'externo', doc(g))).status, 201, g);
    mock.timers.tick(cada * 60e3);
  }
}

describe('limpieza', () => {
  // Medianoche de Lima son las 05:00 UTC: los días del ejemplo empiezan a las 05:23Z.
  it('cinco días a uno cada 15 minutos dejan 12 horas enteras y 5 cortes de las 07:00: lo mismo que ocupaban 2 días de uno por hora', async () => {
    await publicarPorHora('2027-01-01T05:23:00Z', 5, undefined, 15);
    assert.equal(cuantos(), 12 * 4 + 5);
    const cortes = filas(env, "SELECT generado_en FROM publicaciones WHERE dia_lima <= '2027-01-03' ORDER BY n").map((f) => f.generado_en);
    // El corte de las 07:00 de Lima (12:00Z) viene en la corrida de las 07:08 (12:08Z), no en la de las 06:53.
    assert.deepEqual(cortes, ['2027-01-01T12:08:00Z', '2027-01-02T12:08:00Z', '2027-01-03T12:08:00Z']);
  });

  it('si después de las 07:00 no llegó nada, queda el último de la madrugada: ningún día se pierde', async () => {
    await publicarPorHora('2027-01-01T05:23:00Z', 9, (g) => g > '2027-01-01T11' && g < '2027-01-02T05');
    assert.deepEqual(filas(env, "SELECT generado_en FROM publicaciones WHERE dia_lima = '2027-01-01'"), [{ generado_en: '2027-01-01T10:23:00Z' }]);
  });

  it('un corte diario se guarda 60 días y ni uno más', async () => {
    mock.timers.enable({ apis: ['Date'], now: Date.parse('2027-01-01T13:00:00Z') });
    for (let d = 0; d < 65; d += 1) {
      const g = new Date(Date.now()).toISOString().replace('.000Z', 'Z');
      assert.equal((await ingestar(env, 'externo', doc(g))).status, 201);
      mock.timers.tick(24 * 3600e3);
    }
    // El último es del 6 de marzo a las 13:00Z. Sesenta días atrás justos es el 5 de enero a esa hora, que ya no entra.
    const quedan = filas(env, 'SELECT generado_en FROM publicaciones ORDER BY generado_en').map((f) => f.generado_en);
    assert.deepEqual([quedan[0], quedan.at(-1), quedan.length], ['2027-01-06T13:00:00Z', '2027-03-06T13:00:00Z', 60]);
  });

  it('tras meses de silencio el último documento sigue ahí: quien entre ve el dato viejo con su hora, no un vacío', async () => {
    mock.timers.enable({ apis: ['Date'], now: Date.parse('2027-01-01T13:00:00Z') });
    await ingestar(env, 'externo', doc('2027-01-01T13:00:00Z'));
    mock.timers.tick(90 * 24 * 3600e3);
    await limpiarPublicaciones(env.TABLERO_DB, 0, 'externo').run();
    await limpiarPublicaciones(env.TABLERO_DB, 1, 'externo').run();
    assert.equal(cuantos(), 1);
  });

  it('al guardar responde cuánto ocupa la base; si D1 no lo dice, null y no cero', async () => {
    const antes = (await (await ingestar(env, 'externo', doc(hace(3)))).json()).baseMB;
    const pesado = { ...doc(hace(2)), corte: 'x'.repeat(1_000_000) };
    const despues = (await (await ingestar(env, 'externo', pesado)).json()).baseMB;
    assert.ok(despues - antes >= 0.9 && despues - antes <= 1.2, `${antes} → ${despues}`);
    env.TABLERO_DB.bytes = () => undefined;
    assert.equal((await (await ingestar(env, 'externo', doc(hace(1)))).json()).baseMB, null);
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

  it('limpiar el externo no toca la prospectiva', async () => {
    mock.timers.enable({ apis: ['Date'], now: Date.parse('2027-01-01T05:23:00Z') });
    for (const g of ['2027-01-01T05:20:00Z', '2027-01-01T05:21:00Z']) await ingestar(env, 'prospectiva', { ...ejemplo('prospectiva'), generadoEn: g });
    mock.timers.tick(9 * 24 * 3600e3);
    await ingestar(env, 'externo', doc('2027-01-10T05:00:00Z'));
    assert.equal(filas(env, "SELECT COUNT(*) AS n FROM publicaciones WHERE tipo = 'prospectiva'")[0].n, 2);
  });
});
