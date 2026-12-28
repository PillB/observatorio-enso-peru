// GET publico: sin cuenta, solo lo que mandó el robot y pasó la lista. Se prueba con documentos que traen de más a propósito.
import assert from 'node:assert/strict';
import { beforeEach, describe, it } from 'node:test';
import { TOKEN_TORMENTAS, ejemplo, entorno, filas, hace, ingestar, pedir } from './tablero_ayuda.mjs';

let env;
beforeEach(async () => { env = await entorno({}, { TABLERO_MODO: 'real' }); });

const PE = { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' };
const ficha = (id, clase = 'reporte') => ({ id, institucion: 'I', producto: 'p', url: 'https://x.pe/', licencia: 'l', clase, estado: 'ok', leidoEn: null, datosHasta: null, maxAtrasoHoras: 24, censo: null, detalle: null });
const dato = (fuente, nombre) => ({ id: `${fuente}:PE`, dimension: 'agua', nombre, valor: 1, unidad: 'cortes', denominador: null, nivel: null, ambito: PE, fuente, datosHasta: null, estado: 'vigente', motivo: null, anterior: null, enlace: null });
const parte = (mas = {}) => ({ schema: 'tablero-publico/1', demo: false, generadoEn: hace(1), corte: hace(2),
  fuentes: [ficha('sunass-cortes'), ficha('mtc-vias')], indicadores: [dato('sunass-cortes', 'cortes'), dato('mtc-vias', 'vías')], ...mas });
const manda = async (doc) => (await ingestar(env, 'publico', doc)).status;
const lee = async (ruta = 'publico') => (await pedir(env, ruta)).text();

describe('publico', () => {
  it('entrega sin cuenta, letra por letra, lo último que mandó el robot', async () => {
    const texto = JSON.stringify(parte(), null, 1);
    assert.equal((await ingestar(env, 'publico', null, { texto })).status, 201);
    assert.equal(await lee(), texto);
  });

  for (const [que, doc] of [
    ['una fuente que no está en la lista', parte({ fuentes: [ficha('banco-interno')], indicadores: [dato('banco-interno', 'SECRETO')] })],
    ['lo anotado a mano, aunque su fuente figure', parte({ fuentes: [ficha('mtc-vias', 'manual')], indicadores: [dato('mtc-vias', 'SECRETO')] })],
    ['un dato cuya fuente no viene', parte({ indicadores: [dato('sunass-cortes', 'x'), dato('banco-interno', 'SECRETO')] })],
    ['un campo de más en el documento', parte({ registros: ['SECRETO'] })],
    ['un campo de más en una fuente', parte({ fuentes: [{ ...ficha('sunass-cortes'), usuario: 'SECRETO' }, ficha('mtc-vias')] })],
    ['un campo de más en un dato', parte({ indicadores: [{ ...dato('sunass-cortes', 'x'), nota: 'SECRETO' }] })],
  ]) {
    it(`rechaza ${que}, y sigue lo anterior`, async () => {
      assert.equal(await manda(parte({ generadoEn: hace(2) })), 201);
      const antes = await lee();
      assert.equal(await manda(doc), 400);
      assert.equal(await lee(), antes);
    });
  }

  it('el documento completo no la cambia: con solo él, no hay nada que mostrar', async () => {
    assert.equal((await ingestar(env, 'externo', { ...ejemplo('externo'), demo: false, generadoEn: hace(1) })).status, 201);
    assert.equal(await lee(), 'null');
  });

  it('sin documento dice null; los parámetros no abren nada más', async () => {
    assert.equal(await lee(), 'null');
    await manda(parte());
    const limpio = await lee();
    for (const ruta of ['publico?tipo=interno', 'publico?tipo=externo', 'publico?demo=1']) assert.equal(await lee(ruta), limpio, ruta);
    assert.equal((await pedir(env, 'publico/interno')).status, 401);
    assert.notEqual((await pedir(env, 'publico', { method: 'POST', body: parte() })).status, 200);
  });

  it('solo se guarda la última, y el token de las tormentas no la abre', async () => {
    await manda(parte({ generadoEn: hace(2) }));
    await manda(parte());
    assert.deepEqual(filas(env, "SELECT COUNT(*) AS n FROM publicaciones WHERE tipo = 'publico'"), [{ n: 1 }]);
    assert.equal((await ingestar(env, 'publico', parte({ generadoEn: hace(0) }), { token: TOKEN_TORMENTAS })).status, 401);
  });

  it('a quien ya lo tiene no se lo manda otra vez', async () => {
    await manda(parte());
    const etiqueta = (await pedir(env, 'publico')).headers.get('ETag');
    assert.equal((await pedir(env, 'publico', { headers: { 'If-None-Match': etiqueta } })).status, 304);
  });
});
