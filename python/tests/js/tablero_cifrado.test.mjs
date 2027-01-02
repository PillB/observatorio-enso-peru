// Los indicadores cifrados: qué queda en la base, qué pasa sin la llave o con un valor cambiado, y cómo se cifra lo que ya estaba.
// Las cifras, los textos y las llaves son inventados.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { beforeEach, describe, it } from 'node:test';

import { bytesDeLlave, huellaDe, nuevaLlave } from '../../../public/admin/tablero-llave.js';
import { conDirectos, conCifras, sinCifras } from '../../../public/assets/js/tablero/directos.js';
import { entorno, entrar, filas, guardar, hace, lote, pedir } from './tablero_ayuda.mjs';

const { run: vigila } = createRequire(import.meta.url)('../../../.github/scripts/tablero-vigila.cjs');
// 32 bytes 00…1f y 20…3f. Sus huellas se calcularon aparte: printf 'tablero-cifrado/1:' seguido de los bytes | sha256sum | cut -c1-12
const A = 'tablero1_AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8', B = 'tablero1_ICEiIyQlJicoKSorLC0uLzAxMjM0NTY3ODk6Ozw9Pj8';
const HA = '4384db0c4667', HB = '1190161139b2';
const ID = 'indicador:locales-cerrados';
const uno = (cambios = {}) => ({ tema: 'infraestructura', nombre: 'Locales cerrados', valor: 987654, unidad: 'locales', sentido: 'peor', comentario: 'Comentario reservado', visible: true, nota: '', corte: hace(0), ...cambios });
const SECRETO = /987654|Comentario reservado|Locales cerrados/;

let env, admin, mira;
const con = (llave) => { env = { ...env, TABLERO_CIFRADO: llave }; };
const pon = (cambios, rev = 0, clave = 'locales-cerrados') => guardar(env, admin, 'indicador', uno(cambios), rev, { clave, demo: false });
const lee = async (ruta) => { const r = await pedir(env, ruta, { cookie: admin }); return { status: r.status, ...(await r.json()) }; };
const llega = async () => (await (await pedir(env, 'estado', { cookie: mira })).json()).indicadores;
const cifra = async (huella) => { const r = await pedir(env, 'cifrado', { method: 'POST', cookie: admin, body: { huella } }); return { status: r.status, ...(await r.json()) }; };
/** Todo lo que hay en la base, tabla por tabla, como lo daría un respaldo. */
const respaldo = () => JSON.stringify(filas(env, "SELECT name FROM sqlite_master WHERE type = 'table'").map(({ name }) => filas(env, `SELECT * FROM "${name}"`)));
beforeEach(async () => { env = await entorno({}, { TABLERO_CIFRADO: A }); admin = await entrar(env, 'admin'); mira = await entrar(env, 'lectura'); });

describe('la llave', () => {
  it('su huella es la calculada aparte, y una cortada o retocada no es una llave', async () => {
    assert.deepEqual([...bytesDeLlave(A)], Array.from({ length: 32 }, (_, i) => i));
    assert.deepEqual([await huellaDe(bytesDeLlave(A)), await huellaDe(bytesDeLlave(` ${B}\n`))], [HA, HB]);
    for (const mala of ['', null, A.slice(0, -1), `${A}A`, A.replace('tablero1_', ''), A.replace(/8$/, '9'), `${A} ${B}`]) assert.equal(bytesDeLlave(mala), null, String(mala));
  });

  it('dos nuevas no se repiten y se pueden leer', () => {
    const dos = [nuevaLlave(), nuevaLlave()];
    assert.notEqual(dos[0], dos[1]);
    assert.ok(dos.every((x) => bytesDeLlave(x).length === 32 && x.length === 52));
  });
});

describe('lo guardado', () => {
  it('un respaldo de la base no dice el valor, el nombre ni el comentario, y el tablero sí', async () => {
    assert.equal((await pon()).status, 201);
    assert.doesNotMatch(respaldo(), SECRETO);
    assert.match(respaldo(), /locales-cerrados/, 'el id sí queda a la vista: está dicho en docs/tablero/cifrado.md');
    const { indicadores: [x] } = await llega();
    assert.deepEqual([x.valor, x.nombre, x.unidad, x.comentario], [987654, 'Locales cerrados', 'locales', 'Comentario reservado']);
  });

  it('sin la llave sí se leería: la prueba de arriba mira donde debe', async () => {
    con('');
    await pon();
    assert.match(respaldo(), SECRETO);
  });

  it('el mismo valor dos veces no se parece, y una cifra larga ocupa lo mismo que una corta', async () => {
    await pon({ valor: 1, corte: hace(3) });
    await pon({ valor: 1, corte: hace(2) }, 1);
    await pon({ valor: 123456789, corte: hace(1) }, 2);
    const cuerpos = filas(env, 'SELECT cuerpo FROM registros ORDER BY rev').map((f) => JSON.parse(f.cuerpo));
    assert.equal(new Set(cuerpos.map((c) => c.n)).size, 3);
    assert.equal(new Set(cuerpos.map((c) => c.c)).size, 3);
    assert.equal(new Set(cuerpos.map((c) => c.c.length)).size, 1);
  });

  it('reintentar, chocar, corregir, el historial y el CSV van como sin cifrar', async () => {
    const igual = { corte: hace(5), valor: 31415926 };
    assert.equal((await pon(igual)).status, 201);
    assert.equal((await (await pon(igual)).json()).repetido, true);
    const choque = await pon({ valor: 7 }, 0);
    assert.equal(choque.status, 409);
    assert.equal((await choque.json()).vigente.valor, 31415926);
    await pon({ valor: 27182818, corte: hace(1) }, 1);
    assert.deepEqual((await lee(`historial?id=${ID}`)).revisiones.map((r) => r.valor), [27182818, 31415926]);
    assert.deepEqual((await llega()).indicadores[0].serie.map((p) => p.valor), [31415926, 27182818]);
    assert.match(await (await pedir(env, 'exportar?tipo=indicador', { cookie: admin })).text(), /27182818/);
    assert.doesNotMatch(respaldo(), /31415926|27182818/);
  });

  it('solo se cifran los indicadores: los demás tipos quedan como estaban', async () => {
    const r = await guardar(env, admin, 'medida', { nota: 'Medida de prueba' }, 0, { clave: 'm1' });
    assert.ok([201, 400].includes(r.status));
    assert.equal(filas(env, "SELECT COUNT(*) AS n FROM registros WHERE tipo <> 'indicador' AND cuerpo LIKE '{\"cif\"%'")[0].n, 0);
  });
});

describe('cuando algo falla', () => {
  const CASOS = [['borrada', '', new RegExp(`Falta la llave ${HA}`)], ['otra', B, new RegExp(`Falta la llave ${HA}`)], ['cortada', A.slice(0, 40), /mal escrita en Cloudflare/]];
  for (const [nombre, llave, dice] of CASOS) {
    it(`con la llave ${nombre}, no sale ni se guarda nada, se dice por qué, y al reponerla todo vuelve`, async () => {
      await pon();
      con(llave);
      const doc = await llega();
      assert.deepEqual([doc.indicadores, doc.ilegibles], [[], 1]);
      const lista = await lee('registros?tipo=indicador');
      assert.deepEqual([lista.status, lista.registros], [200, []]);
      assert.match(lista.ilegibles[0].dice, dice);
      for (const r of [await pon({ valor: 5 }, 1), await pon({ valor: 5 }, 0, 'otro-indicador'), await lote(env, admin, 'indicador', [{ clave: 'x1', expectedRev: 0, registro: uno() }], { demo: false })]) {
        assert.equal(r.status, 503);
        assert.match((await r.json()).error, dice);
      }
      assert.equal(filas(env, 'SELECT COUNT(*) AS n FROM registros')[0].n, 1);
      assert.match((await lee(`historial?id=${ID}`)).error, dice);
      assert.equal((await lee('salud')).indicadoresLegibles, false);
      con(A);
      assert.equal((await llega()).indicadores[0].valor, 987654);
      assert.equal((await lee('salud')).indicadoresLegibles, true);
    });
  }

  it('el resto del tablero sigue aunque falte la llave', async () => {
    await pon();
    con('');
    const r = await pedir(env, 'estado', { cookie: mira }), e = await r.json();
    assert.equal(r.status, 200);
    assert.ok(e.interno && e.acceso);
  });

  it('una llave mal escrita antes de cifrar nada tampoco deja guardar sin cifrar', async () => {
    con('cualquier cosa');
    assert.equal((await pon()).status, 503);
    assert.equal(filas(env, 'SELECT COUNT(*) AS n FROM registros')[0].n, 0);
  });

  it('con todo dañado y sin llave, tampoco se guarda sin cifrar', async () => {
    await pon();
    env.TABLERO_DB.sqlite.exec(`UPDATE vigentes SET cuerpo = '{"cif":1,"k":'`);
    con('');
    assert.equal((await pon({ valor: 5 }, 0, 'otro-indicador')).status, 503);
  });

  const cambio = { 'una letra': (c) => ({ ...c, c: (c.c[0] === 'A' ? 'B' : 'A') + c.c.slice(1) }), 'el número de un solo uso': (c) => ({ ...c, n: 'AAAAAAAAAAAAAAAA' }), 'la versión': (c) => ({ ...c, cif: 2 }), 'sin cifrado': ({ c, ...x }) => x, 'hasta que no es JSON': () => null };
  for (const [que, f] of Object.entries(cambio)) {
    it(`cambiar ${que} en la base: ese indicador no se muestra y los demás sí`, async () => {
      await pon();
      await pon({ nombre: 'Otro', valor: 12 }, 0, 'otro-indicador');
      const roto = f(JSON.parse(filas(env, 'SELECT cuerpo FROM vigentes WHERE id = ?', ID)[0].cuerpo)), c = roto ? JSON.stringify(roto) : '{"cif":1,"k":';
      env.TABLERO_DB.sqlite.prepare('UPDATE vigentes SET cuerpo = ? WHERE id = ?').run(c, ID);
      const doc = await llega();
      assert.deepEqual([doc.indicadores.map((x) => x.valor), doc.ilegibles], [[12], 1]);
      assert.match((await lee('registros?tipo=indicador')).ilegibles[0].dice, /dañado o alguien lo cambió en la base: indicador:locales-cerrados, revisión 1/);
      assert.equal((await pon({ nombre: 'Otro', valor: 13 }, 1, 'otro-indicador')).status, 201, 'uno dañado no impide guardar otro');
      assert.equal((await pon({ valor: 5 }, 1)).status, 503);
      for (const ruta of ['cifrado', 'salud']) assert.equal((await lee(ruta)).status, 200, ruta);
    });
  }

  it('un valor bueno puesto en otra fila, otra hora u otra revisión no se lee', async () => {
    await pon({ valor: 1, corte: hace(5) });
    await pon({ valor: 2 }, 1);
    assert.equal((await llega()).indicadores[0].valor, 2); // ya abiertos: la memoria no puede tapar el cambio
    for (const sql of ["UPDATE vigentes SET corte = '2026-01-01T00:00:00Z'", 'UPDATE vigentes SET cuerpo = (SELECT cuerpo FROM registros WHERE rev = 1)', "UPDATE vigentes SET autor = 'otra'", 'UPDATE vigentes SET rev = 9']) {
      env.TABLERO_DB.sqlite.exec('SAVEPOINT x');
      env.TABLERO_DB.sqlite.exec(sql);
      assert.deepEqual([(await llega()).indicadores, (await llega()).ilegibles], [[], 1], sql);
      env.TABLERO_DB.sqlite.exec('ROLLBACK TO x');
    }
  });
});

describe('cifrar lo que ya estaba', () => {
  const sinCifrar = async (n) => { con(''); for (let i = 0; i < n; i++) assert.equal((await pon({ valor: 1000 + i, corte: hace(n - i) }, i)).status, 201); con(A); };

  it('pide la copia de la llave que usa el sitio, y solo a quien administra', async () => {
    await sinCifrar(1);
    assert.match((await cifra(HB)).error, /no es la llave que usa el sitio/);
    assert.match((await cifra(undefined)).error, /no es la llave/);
    const otra = await entrar(env, 'seguimiento');
    for (const method of ['GET', 'POST']) assert.equal((await pedir(env, 'cifrado', { method, cookie: otra, ...(method === 'POST' ? { body: { huella: HA } } : {}) })).status, 403);
    assert.match(respaldo(), /1000/);
    con('');
    assert.match((await cifra(HA)).error, /Todavía no hay una llave/);
  });

  it('deja los mismos valores, no toca lo demás y repone el candado del historial', async () => {
    await sinCifrar(3);
    await pon({ valor: 1500, corte: hace(0) }, 3); // uno ya cifrado en medio
    const antes = { lista: await lee('registros?tipo=indicador'), historial: (await lee(`historial?id=${ID}`)).revisiones, serie: (await llega()).indicadores };
    const fijo = 'SELECT n, demo, tipo, id, rev, corte, autor, confirmaciones, guardado_en FROM registros ORDER BY n', meta = filas(env, fijo);
    assert.deepEqual((({ total, sinCifrar: s, cerrado }) => [total, s, cerrado])(await lee('cifrado')), [4, 3, false]);
    assert.match(respaldo(), /valor.*Locales cerrados|Locales cerrados.*valor/);
    const r = await cifra(HA);
    assert.deepEqual([r.status, r.hechas, r.sinCifrar, r.cerrado], [200, 3, 0, true]);
    assert.doesNotMatch(respaldo(), /valor|Locales cerrados/);
    assert.deepEqual({ lista: (await lee('registros?tipo=indicador')).registros, historial: (await lee(`historial?id=${ID}`)).revisiones, serie: (await llega()).indicadores }, { ...antes, lista: antes.lista.registros });
    assert.deepEqual(filas(env, fijo), meta);
    assert.throws(() => env.TABLERO_DB.sqlite.exec("UPDATE registros SET autor = 'otro'"), /solo se agrega/);
    assert.equal((await cifra(HA)).hechas, 0, 'repetir no cambia nada');
  });

  it('va por tandas de 100, y una a medias se puede seguir', async () => {
    await sinCifrar(130);
    const primera = await cifra(HA);
    assert.deepEqual([primera.hechas, primera.sinCifrar, primera.cerrado], [100, 30, false]);
    assert.equal((await llega()).indicadores[0].valor, 1129, 'a medias se lee todo');
    const segunda = await cifra(HA);
    assert.deepEqual([segunda.hechas, segunda.sinCifrar, segunda.cerrado], [30, 0, true]);
  });

  it('si la base falla a la mitad, no cambia nada y el candado sigue puesto', async () => {
    await sinCifrar(2);
    const antes = filas(env, 'SELECT cuerpo FROM registros'), { batch } = env.TABLERO_DB;
    env.TABLERO_DB.batch = function (l) { return batch.call(this, l.some((s) => /^DROP TRIGGER/.test(s.sql)) ? [...l, this.prepare('INSERT INTO no_existe VALUES (1)')] : l); };
    assert.equal((await cifra(HA)).status, 503);
    env.TABLERO_DB.batch = batch;
    assert.deepEqual(filas(env, 'SELECT cuerpo FROM registros'), antes);
    assert.throws(() => env.TABLERO_DB.sqlite.exec("UPDATE registros SET autor = 'otro'"), /solo se agrega/);
  });

  it('después, la base rechaza un indicador sin cifrar, como lo haría una versión anterior del sitio', async () => {
    await sinCifrar(1);
    await cifra(HA);
    const fila = "(0, 'indicador', 'indicador:x', 1, '2026-12-31T00:00:00Z', 'admin', 0, '{\"valor\":1}', '2026-12-31T00:00:00Z')";
    for (const tabla of ['registros', 'vigentes']) assert.throws(() => env.TABLERO_DB.sqlite.exec(`INSERT INTO ${tabla} (demo, tipo, id, rev, corte, autor, confirmaciones, cuerpo, guardado_en) VALUES ${fila}`), /indicador sin cifrar/, tabla);
    assert.equal((await pon({ valor: 5 }, 1)).status, 201);
  });

  it('con una llave nueva delante de la anterior se lee todo, y se puede pasar lo de antes a la nueva', async () => {
    await pon({ valor: 31, corte: hace(2) });
    con(`${B} ${A}`);
    await pon({ valor: 32 }, 1);
    assert.deepEqual((await llega()).indicadores[0].serie.map((p) => p.valor), [31, 32]);
    assert.deepEqual((({ llave, conOtra, sinCifrar: s }) => [llave, conOtra, s])(await lee('cifrado')), [HB, 1, 0]);
    assert.equal((await cifra(HB)).conOtra, 0);
    con(B);
    assert.deepEqual((await llega()).indicadores[0].serie.map((p) => p.valor), [31, 32]);
  });
});

describe('las conexiones', () => {
  const entra = (tlsClientKeyExchangeGroup) => pedir(env, 'login', { method: 'POST', body: { username: 'lectura', password: 'clave-1' }, cf: { tlsClientKeyExchangeGroup } });
  it('se cuentan por tipo, sin decir quién, y solo los ingresos que entraron', async () => {
    for (const g of ['X25519MLKEM768', 'X25519MLKEM768', 'X25519', '<b>raro', undefined]) assert.equal((await entra(g)).status, 200);
    await pedir(env, 'login', { method: 'POST', body: { username: 'lectura', password: 'mala' }, cf: { tlsClientKeyExchangeGroup: 'P-256' } });
    assert.deepEqual((await lee('cifrado')).conexiones, [{ grupo: 'sin dato', n: 3 }, { grupo: 'X25519MLKEM768', n: 2 }, { grupo: 'X25519', n: 1 }, { grupo: 'otro', n: 1 }]); // «sin dato»: también los dos ingresos de antes de cada prueba
    assert.deepEqual(Object.keys(filas(env, 'SELECT * FROM conexiones')[0]), ['dia', 'grupo', 'n']);
  });

  it('si la cuenta falla, la persona entra igual', async () => {
    const { batch } = env.TABLERO_DB;
    env.TABLERO_DB.batch = function (l) { if (l.some((s) => /conexiones/.test(s.sql))) throw new Error('sin cupo'); return batch.call(this, l); };
    assert.equal((await entra('X25519')).status, 200);
  });
});

describe('quien mira se entera', () => {
  const bloque = (id) => ({ id, titulo: id, nada: true, hay: false });
  const doc = (ilegibles, indicadores = []) => ({ indicadores, ...(ilegibles ? { ilegibles } : {}) });

  it('el tablero dice que hay indicadores que no se pueden leer, y no «sin datos»', () => {
    const con2 = conDirectos([bloque('entorno'), bloque('continuidad')], doc(2));
    assert.equal(conCifras(con2).length, 0);
    assert.match(sinCifras(con2).toString(), /Hay 2 indicadores guardados que no se pueden leer.*Avise a quien administra/);
    assert.doesNotMatch(sinCifras(con2).toString(), /Sin datos/);
    const unoBien = { id: 'indicador:x', tema: 'entorno', nombre: 'X', valor: 3, unidad: null, corte: hace(1), serie: [] };
    assert.match(sinCifras(conDirectos([bloque('entorno'), bloque('continuidad')], doc(1, [unoBien]))).toString(), /Hay un indicador guardado que no se puede leer/);
    assert.match(sinCifras(conDirectos([bloque('entorno'), bloque('continuidad')], doc(0, [unoBien]))).toString(), /Sin datos todavía: continuidad/);
  });

  it('la vigilancia abre una incidencia sin decir cuál llave, y la cierra al reponerla', async () => {
    const issues = [], rest = { issues: {
      listForRepo: async () => ({ data: issues.filter((i) => !i.state) }), createComment: async () => {},
      create: async (i) => issues.push({ number: issues.length + 1, title: i.title, body: i.body }), update: async ({ issue_number: n, state }) => { issues[n - 1].state = state; } } };
    const vigilar = (indicadoresLegibles, ok = true) => vigila({ github: { rest }, context: { repo: {} }, core: { info() {} }, env: { SITE_URL: 'https://t.test' }, ahora: Date.parse('2026-12-31T12:00:00Z'),
      fetch: async (u) => (ok && /salud$/.test(u) ? Response.json({ configurado: true, horasDesdeExterno: 0.1, indicadoresLegibles }) : new Response('', { status: 500 })) });
    for (const x of [null, undefined, true]) await vigilar(x);
    assert.equal(issues.length, 0);
    await vigilar(false);
    const suya = issues.find((i) => /indicadores-llave/.test(i.body));
    assert.match(suya.body, /Lo cifrado no se borró/);
    await vigilar(null, false);
    assert.equal(suya.state, undefined, 'sin poder preguntar no se cierra');
    await vigilar(true);
    assert.equal(suya.state, 'closed');
  });
});

// Necesita Python: lo corre test_tablero_descifra.py, que exige que esta prueba haya pasado.
if (process.env.PYTHON_TABLERO) it('el lector de respaldos, que no comparte código con el sitio, lee lo mismo', async () => {
  await pon({ valor: 41.5, comentario: 'Ñandú «2» \\ "x"', corte: hace(3) });
  con(`${B} ${A}`);
  await pon({ valor: 0, comentario: null }, 1);
  const sql = ['registros', 'vigentes'].flatMap((t) => [filas(env, 'SELECT sql FROM sqlite_master WHERE name = ?', t)[0].sql, ...filas(env, `SELECT * FROM ${t}`).map((f) => `INSERT INTO ${t} (${Object.keys(f)}) VALUES (${Object.values(f).map((v) => (typeof v === 'number' ? v : `'${v.replaceAll("'", "''")}'`))})`)]).join(';\n');
  const sale = JSON.parse(execFileSync(process.env.PYTHON_TABLERO, ['-c', 'import sys,json; from tools.tablero_descifra import descifra; print(json.dumps(descifra(sys.stdin.read(), sys.argv[1])))', `${B} ${A}`], { input: `${sql};`, encoding: 'utf8' }));
  assert.deepEqual(sale[0].map((r) => [r.revision, r.valor, r.comentario]), [[1, 41.5, 'Ñandú «2» \\ "x"'], [2, 0, null]]);
  assert.deepEqual(sale[1], []);
});
