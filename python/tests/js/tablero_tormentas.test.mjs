// GET tormentas: se lee sin cuenta, da solo ese documento y se guarda un minuto en la caché del centro de datos.
import assert from 'node:assert/strict';
import { afterEach, beforeEach, describe, it } from 'node:test';

import { ejemplo, entorno, filas, hace, ingestar, ORIGEN, pedir, TOKEN, TOKEN_TORMENTAS } from './tablero_ayuda.mjs';

let env;
beforeEach(async () => { env = await entorno(); });
afterEach(() => { delete globalThis.caches; });

const despues = (iso, minutos) => new Date(Date.parse(iso) + minutos * 60e3).toISOString().replace('.000Z', 'Z');
const doc = (generadoEn, extra = {}) => ({ ...ejemplo('tormentas'), demo: false, generadoEn, venceEn: despues(generadoEn, 74), ...extra });
/** «demo» guarda externo aparte (demo = 1); «real» lo deja al lado de tormentas (demo = 0): ahí solo el tipo los separa. */
const enLosDosModos = async (prueba) => { for (const modo of ['demo', 'real']) await prueba(await entorno({}, { TABLERO_MODO: modo }), modo === 'demo'); };
const leer = async (ruta = 'tormentas', opciones) => (await pedir(env, ruta, opciones)).json();

/** La caché de Cloudflare: guarda por dirección y no le importa quién pregunta. */
function conCache() {
  const guardado = new Map();
  globalThis.caches = { default: {
    match: async (r) => guardado.get(r.url)?.clone(),
    put: async (r, respuesta) => { guardado.set(r.url, respuesta); },
  } };
  return guardado;
}

describe('tormentas', () => {
  it('sin ningún documento dice null y no un error; con documentos, el último', async () => {
    assert.equal(await leer(), null);
    const nuevo = doc(hace(0.1));
    assert.equal((await ingestar(env, 'tormentas', doc(hace(1)))).status, 201);
    assert.equal((await ingestar(env, 'tormentas', nuevo)).status, 201);
    assert.deepEqual(await leer(), nuevo);
    assert.equal((await ingestar(env, 'tormentas', doc(hace(0.5)))).status, 409, 'uno más viejo no lo reemplaza');
    assert.deepEqual(await leer(), nuevo);
  });

  it('nunca da otro documento, tampoco cuando los otros también son de verdad', () => enLosDosModos(async (sitio, demo) => {
    const pide = async () => (await pedir(sitio, 'tormentas')).json();
    for (const tipo of ['externo', 'prospectiva']) assert.equal((await ingestar(sitio, tipo, { ...ejemplo(tipo), demo, generadoEn: hace(0) })).status, 201, tipo);
    assert.equal(await pide(), null, 'hay dos documentos guardados, pero ninguno es de tormentas');
    await ingestar(sitio, 'tormentas', doc(hace(1)));
    assert.equal((await pide()).schema, 'tablero-tormentas/1', 'aunque los otros sean más nuevos');
  }));

  it('sin cuenta no se lee nada más', async () => {
    await ingestar(env, 'tormentas', doc(hace(1)));
    for (const ruta of ['tormentas?tipo=externo', "tormentas?tipo=externo' OR '1'='1", 'tormentas?demo=0']) {
      assert.equal((await leer(ruta)).schema, 'tablero-tormentas/1', ruta);
    }
    for (const ruta of ['estado', 'ayer', 'registros?tipo=sede', 'historial?id=x', 'exportar?tipo=sede', 'config', 'tormentas/externo', 'externo']) {
      const r = await pedir(env, ruta);
      assert.ok([401, 404].includes(r.status), `${ruta}: ${r.status}`);
    }
    assert.notEqual((await pedir(env, 'tormentas', { method: 'POST', body: doc(hace(0)) })).status, 200);
    assert.equal(filas(env, "SELECT COUNT(*) AS n FROM publicaciones WHERE tipo = 'tormentas'")[0].n, 1);
  });

  it('cada token abre solo lo suyo: con el de tormentas no entra otro documento, ni al revés', async () => {
    const manda = (tipo, token, demo) => ingestar(env, tipo, { ...ejemplo(tipo), ...(tipo === 'tormentas' ? doc(hace(1)) : { demo, generadoEn: hace(1) }) }, { token });
    for (const tipo of ['externo', 'prospectiva']) {
      assert.equal((await manda(tipo, TOKEN_TORMENTAS, true)).status, 401, tipo);
      assert.equal((await manda(tipo, TOKEN, true)).status, 201, tipo);
    }
    assert.equal((await manda('tormentas', TOKEN)).status, 401);
    assert.equal((await manda('tormentas', TOKEN_TORMENTAS)).status, 201);
  });

  it('sin su token las tormentas están cerradas, aunque el otro esté, y lo demás sigue andando', async () => {
    for (const t of [undefined, '', 'x'.repeat(31)]) {
      const sitio = { ...env, TABLERO_TORMENTAS_TOKEN: t };
      const r = await ingestar(sitio, 'tormentas', doc(hace(1)), { token: t || TOKEN });
      assert.equal(r.status, 503);
      assert.match((await r.json()).error, /TABLERO_TORMENTAS_TOKEN/);
      assert.equal((await (await pedir(sitio, 'salud')).json()).configurado, true, 'el tablero no depende de este token');
    }
    assert.equal((await ingestar({ ...env, TABLERO_TORMENTAS_TOKEN: 'x'.repeat(32) }, 'tormentas', doc(hace(1)), { token: 'x'.repeat(32) })).status, 201);
  });

  it('el respaldo tiene su propio token: abre solo las tormentas, y quitarlo no para a los otros ni al revés', async () => {
    const RESPALDO = 'token-de-prueba-para-el-respaldo-0123456789';
    const con = { ...env, TABLERO_TORMENTAS_RESPALDO_TOKEN: RESPALDO };
    const manda = async (sitio, token, horas, tipo = 'tormentas') => (await ingestar(sitio, tipo, doc(hace(horas)), { token })).status; // la clave se mira antes que el documento
    assert.equal(await manda(env, RESPALDO, 9), 401, 'sin ponerlo en Cloudflare no vale');
    assert.equal(await manda({ ...env, TABLERO_TORMENTAS_RESPALDO_TOKEN: 'corto' }, 'corto', 9), 401);
    assert.equal(await manda({ ...env, TABLERO_TORMENTAS_RESPALDO_TOKEN: '' }, '', 9), 401);
    assert.deepEqual([await manda(con, RESPALDO, 8), await manda(con, TOKEN_TORMENTAS, 7), await manda(con, 'x'.repeat(43), 6)], [201, 201, 401]);
    for (const tipo of ['radar', 'externo', 'prospectiva', 'publico']) assert.equal(await manda(con, RESPALDO, 5, tipo), 401, tipo);
    assert.equal(await manda({ ...con, TABLERO_TORMENTAS_TOKEN: '' }, RESPALDO, 4), 201, 'el respaldo no depende del otro');
  });

  it('en la dirección de un despliegue anterior, que guarda los secretos de su día, no entra ningún documento', async () => {
    const d = doc(hace(1)), manda = async (sitio) => (await ingestar(env, 'tormentas', d, { sitio: `https://${sitio}` })).status;
    assert.deepEqual([await manda('abc12345.enso-peru.pages.dev'), await manda('una-rama.enso-peru.pages.dev')], [403, 403]);
    assert.deepEqual([await manda('enso-peru.pages.dev'), await manda('tablero.ejemplo.pe')], [201, 200], 'la del sitio, sea de Cloudflare o propia, sí');
  });

  it('guarda solo la última tormenta y no toca los otros documentos', () => enLosDosModos(async (sitio, demo) => {
    assert.equal((await ingestar(sitio, 'externo', { ...ejemplo('externo'), demo, generadoEn: hace(5) })).status, 201);
    for (const h of [3, 2, 1]) assert.equal((await ingestar(sitio, 'tormentas', doc(hace(h)))).status, 201);
    assert.deepEqual(filas(sitio, 'SELECT tipo, COUNT(*) AS n FROM publicaciones GROUP BY tipo ORDER BY tipo'), [{ tipo: 'externo', n: 1 }, { tipo: 'tormentas', n: 1 }]);
  }));

  it('una proyección que no dice cuándo vence, o que vence muy tarde, no entra', async () => {
    const hecho = hace(1);
    for (const venceEn of [undefined, null, '', 'mañana', '2099-01-01T00:00:00Z', '2026-13-01T00:00:00Z', despues(hecho, 60).replace('Z', ''), hecho, despues(hecho, -1), despues(hecho, 121)]) {
      const r = await ingestar(env, 'tormentas', doc(hecho, { venceEn }));
      assert.equal(r.status, 400, String(venceEn));
      assert.match((await r.json()).error, /venceEn/);
    }
    assert.equal((await ingestar(env, 'tormentas', doc(hecho, { imagen: { hora: 'ayer' } }))).status, 400);
    assert.equal((await ingestar(env, 'tormentas', doc(hecho, { venceEn: despues(hecho, 120) }))).status, 201);
  });

  it('si la caché falla al leer o al guardar, responde desde la base', async () => {
    const nuevo = doc(hace(0.5)), falla = async () => { throw new Error('sin caché'); }, avisos = [], antes = console.warn;
    await ingestar(env, 'tormentas', nuevo);
    console.warn = (x) => avisos.push(x);
    try {
      for (const rota of [{ match: falla, put: async () => {} }, { match: async () => undefined, put: falla }, { match: falla, put: falla }]) {
        globalThis.caches = { default: rota };
        const r = await pedir(env, 'tormentas');
        assert.equal(r.status, 200);
        assert.deepEqual(await r.json(), nuevo);
      }
    } finally { console.warn = antes; }
    assert.equal(avisos.length, 4, 'cada falla queda dicha en el registro');
  });

  it('a quien ya tiene el documento no se lo manda otra vez, y a quien tiene otro sí', async () => {
    await ingestar(env, 'tormentas', doc(hace(1)));
    const etiqueta = (await pedir(env, 'tormentas')).headers.get('ETag');
    for (const tiene of [etiqueta, `W/${etiqueta}`]) { // con W/ vuelve cuando Cloudflare comprimió la respuesta
      const r = await pedir(env, 'tormentas', { headers: { 'If-None-Match': tiene } });
      assert.deepEqual([r.status, await r.text(), r.headers.get('ETag')], [304, '', etiqueta]);
    }
    await ingestar(env, 'tormentas', doc(hace(0.5)));
    assert.equal((await pedir(env, 'tormentas', { headers: { 'If-None-Match': etiqueta } })).status, 200);
  });

  it('es público y siempre de verdad: un ejemplo no entra en ningún modo, y uno real entra aunque lo demás sea demostración', async () => {
    const real = await entorno({}, { TABLERO_MODO: 'real' });
    for (const sitio of [env, real]) {
      assert.equal((await ingestar(sitio, 'tormentas', doc(hace(1), { demo: true }))).status, 409);
      assert.equal(await (await pedir(sitio, 'tormentas')).json(), null);
      assert.equal((await ingestar(sitio, 'tormentas', doc(hace(1)))).status, 201);
      assert.equal((await (await pedir(sitio, 'tormentas')).json()).demo, false);
      assert.equal((await (await pedir(sitio, 'salud')).json()).horasDesdeTormentas, 1);
    }
  });

  it('sin ventanas se rechaza; con la lista de tormentas vacía se acepta: «ninguna» es una respuesta', async () => {
    assert.equal((await ingestar(env, 'tormentas', doc(hace(1), { ventanas: [] }))).status, 400);
    const sin = doc(hace(1));
    delete sin.tormentas;
    assert.equal((await ingestar(env, 'tormentas', sin)).status, 400);
    assert.equal((await ingestar(env, 'tormentas', doc(hace(1), { tormentas: [], tormentasVistas: 0, distritos: [] }))).status, 201);
  });

  it('mil lecturas en un minuto son una consulta a la base, aunque cada una agregue un parámetro distinto', async () => {
    const guardado = conCache();
    await ingestar(env, 'tormentas', doc(hace(1)));
    const primera = await pedir(env, 'tormentas');
    assert.equal(primera.headers.get('Cache-Control'), 'public, max-age=60');
    const texto = await primera.text(), antes = env.TABLERO_DB.trips;
    for (let i = 0; i < 20; i += 1) assert.equal(await (await pedir(env, `tormentas?x=${i}`)).text(), texto);
    assert.equal(env.TABLERO_DB.trips, antes);
    assert.deepEqual([...guardado.keys()], [`${ORIGEN}/api/tablero/tormentas`]);
  });
});

describe('radar', () => {
  const MIN = 60e3, z = (t) => new Date(t).toISOString().replace(/\.\d+Z$/, 'Z');
  /** El ejemplo, con la imagen de cada radar de hace unos minutos. */
  const docRadar = (minutos = 10, cambia = (r) => r) => {
    const imagen = Date.now() - minutos * MIN, radares = ejemplo('radar').radares.map((r) => cambia({ ...r, imagen: z(imagen), venceEn: z(imagen + 135 * MIN) }));
    return { ...ejemplo('radar'), demo: false, generadoEn: z(imagen + 9 * MIN), venceEn: radares[0].venceEn, radares };
  };

  it('se lee sin cuenta y no se mezcla con el de satélite, que llega más nuevo', () => enLosDosModos(async (sitio) => {
    const lee = async (ruta) => (await pedir(sitio, ruta)).json();
    assert.equal(await lee('radar'), null);
    const viejo = docRadar(40), nuevo = docRadar(20), satelite = doc(hace(0.1));
    for (const d of [viejo, nuevo]) assert.equal((await ingestar(sitio, 'radar', d)).status, 201);
    assert.equal((await ingestar(sitio, 'tormentas', satelite)).status, 201);
    assert.deepEqual([await lee('radar'), await lee('tormentas')], [nuevo, satelite]);
    assert.equal(filas(sitio, "SELECT COUNT(*) AS n FROM publicaciones WHERE tipo = 'radar'")[0].n, 1, 'solo el último');
  }));

  it('cada uno tiene su lugar en la caché', async () => {
    const guardado = conCache(), satelite = doc(hace(0.1)), radar = docRadar();
    await ingestar(env, 'tormentas', satelite);
    await ingestar(env, 'radar', radar);
    for (let i = 0; i < 2; i += 1) assert.deepEqual([await leer('radar'), await leer('tormentas')], [radar, satelite]);
    assert.equal(guardado.size, 2);
  });

  it('entra con el token de las tormentas y con ningún otro', async () => {
    assert.equal((await ingestar(env, 'radar', docRadar(), { token: TOKEN })).status, 401);
    assert.equal((await ingestar(env, 'radar', docRadar(), { token: TOKEN_TORMENTAS })).status, 201);
  });

  it('no reemplaza al último bueno con uno de ejemplo, sin radares, sin hora, de otra hora ni que valga más de 2 horas y cuarto', async () => {
    const bueno = docRadar(40), corrido = (horas) => docRadar(10, (r) => ({ ...r, imagen: z(Date.now() + horas * 60 * MIN), venceEn: z(Date.now() + (horas * 60 + 135) * MIN) }));
    assert.equal((await ingestar(env, 'radar', bueno)).status, 201);
    const malos = [[409, { ...docRadar(), demo: true }], [400, { ...docRadar(), radares: [] }], [400, docRadar(10, (r) => ({ ...r, imagen: 'ayer' }))],
      [400, docRadar(10, (r) => ({ ...r, venceEn: z(Date.now() + 126 * MIN) }))], [400, docRadar(10, (r) => ({ ...r, venceEn: r.imagen }))],
      [400, corrido(3)], [400, corrido(-240)], [400, { ...docRadar(), ventanas: undefined }], [400, docRadar(10, (r) => ({ ...r, clave: 'XXX' }))]];
    for (const [codigo, d] of malos) assert.equal((await ingestar(env, 'radar', d)).status, codigo, JSON.stringify(d).slice(-80));
    assert.deepEqual(await leer('radar'), bueno);
  });

  it('con Piura callada recibe lo que solo dice la hora de Lima, y sin una hora que sirva no', async () => {
    const solo = (con = {}) => ({ ...docRadar(), radares: [], sinComprobar: ['LIM'], ultimas: { LIM: z(Date.now() - 10 * MIN) }, ...con });
    const malos = [{ sinComprobar: [] }, { sinComprobar: undefined }, { sinComprobar: ['PIU'] }, { sinComprobar: ['XXX'], ultimas: { XXX: z(Date.now() - 10 * MIN) } },
      { ultimas: {} }, { ultimas: undefined }, { ultimas: { LIM: 'ayer' } }, { ultimas: { LIM: z(Date.now() + 60 * MIN) } }, { radares: undefined }];
    for (const con of malos) assert.equal((await ingestar(env, 'radar', solo(con))).status, 400, JSON.stringify(con));
    assert.equal(await leer('radar'), null);
    const bueno = solo();
    assert.equal((await ingestar(env, 'radar', bueno)).status, 201);
    assert.deepEqual(await leer('radar'), bueno);
  });
});
