// GET tormentas: se lee sin cuenta, da solo ese documento y se guarda un minuto en la caché del centro de datos.
import assert from 'node:assert/strict';
import { afterEach, beforeEach, describe, it } from 'node:test';

import { ejemplo, entorno, filas, hace, ingestar, ORIGEN, pedir } from './tablero_ayuda.mjs';

let env;
beforeEach(async () => { env = await entorno(); });
afterEach(() => { delete globalThis.caches; });

const doc = (generadoEn, extra = {}) => ({ ...ejemplo('tormentas'), demo: false, generadoEn, ...extra });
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

  it('sin cuenta no se lee nada más, y esta ruta nunca da otro documento', async () => {
    for (const tipo of ['externo', 'prospectiva']) await ingestar(env, tipo, { ...ejemplo(tipo), generadoEn: hace(0) });
    assert.equal(await leer(), null, 'hay dos documentos guardados, pero ninguno es de tormentas');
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

  it('guarda solo la última tormenta y no toca los otros documentos', async () => {
    await ingestar(env, 'externo', { ...ejemplo('externo'), generadoEn: hace(5) });
    for (const h of [3, 2, 1]) assert.equal((await ingestar(env, 'tormentas', doc(hace(h)))).status, 201);
    assert.deepEqual(filas(env, 'SELECT tipo, COUNT(*) AS n FROM publicaciones GROUP BY tipo ORDER BY tipo'), [{ tipo: 'externo', n: 1 }, { tipo: 'tormentas', n: 1 }]);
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
