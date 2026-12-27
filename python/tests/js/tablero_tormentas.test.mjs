// GET tormentas: se lee sin cuenta, da solo ese documento y se guarda un minuto en la caché del centro de datos.
import assert from 'node:assert/strict';
import { afterEach, beforeEach, describe, it } from 'node:test';
import contrato from '../../../docs/tablero/contrato/tormentas.schema.json' with { type: 'json' };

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
    assert.equal((await ingestar(env, 'externo', { ...ejemplo('externo'), demo: false, generadoEn: hace(1) })).status, 409, 'los otros siguen el modo del tablero');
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

it('un documento nuevo incompleto o con campos fuera del contrato no sustituye el anterior', async () => {
  const anterior = doc(hace(1));
  assert.equal((await ingestar(env, 'tormentas', anterior)).status, 201);
  const nuevo = () => doc(hace(0.5));
  const incompletos = [
    (d) => { delete d.ambiente; },
    (d) => { delete d.capitales; },
    (d) => { delete d.modelo; },
    (d) => { d.ventanas = d.ventanas.slice(0, 1); },
    (d) => { d.ventanas[1].ventana = d.ventanas[0].ventana; },
    (d) => { d.ventanas[0].malla.datos = 'AAE='; },
    (d) => { d.ventanas[0].hasta = d.ventanas[1].hasta; },
    (d) => { d.ventanas[2].malla.norte += 1; },
    (d) => { d.campoAjeno = 'texto sintético'; },
    (d) => { d.distritos[0].campoAjeno = 'texto sintético'; },
  ];
  for (const cambia of incompletos) {
    const roto = nuevo();
    cambia(roto);
    const r = await ingestar(env, 'tormentas', roto);
    assert.equal(r.status, 400, cambia.toString());
    assert.doesNotMatch(await r.text(), /campoAjeno|texto sintético/, 'el error no refleja campos ajenos ni valores');
    assert.deepEqual(await leer(), anterior, 'conserva el último documento válido');
  }
  assert.equal((await ingestar(env, 'tormentas', nuevo())).status, 201);
});


it('cada palabra del esquema del robot está cubierta expresamente por el validador de entrada', () => {
  const admitidas = new Set([
    '$schema', '$id', 'title', 'description', '$defs', '$ref', 'type', 'required', 'properties',
    'additionalProperties', 'propertyNames', 'minProperties', 'maxProperties', 'items', 'prefixItems',
    'minItems', 'maxItems', 'minimum', 'maximum', 'exclusiveMinimum', 'minLength', 'pattern',
    'const', 'enum', 'oneOf', 'contentEncoding',
  ]);
  function revisaPalabras(s) {
    for (const k of Object.keys(s)) assert.ok(admitidas.has(k), 'palabra nueva sin validador: ' + k);
    if (s.$ref) assert.ok(s.$ref.startsWith('#/$defs/') && Object.hasOwn(contrato.$defs, s.$ref.split('/').at(-1)));
    if (s.propertyNames) assert.deepEqual(Object.keys(s.propertyNames), ['pattern']);
    if (s.contentEncoding) assert.equal(s.contentEncoding, 'base64');
  }
  function revisa(s) {
    if (!s || typeof s !== 'object') return;
    revisaPalabras(s);
    for (const k of ['$defs', 'properties']) Object.values(s[k] ?? {}).forEach(revisa);
    for (const k of ['items', 'additionalProperties', 'propertyNames']) revisa(s[k]);
    for (const k of ['prefixItems', 'oneOf']) (s[k] ?? []).forEach(revisa);
  }
  revisa(contrato);
});
