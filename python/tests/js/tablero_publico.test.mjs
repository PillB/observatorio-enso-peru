// GET publico: sin cuenta, solo las fuentes de la lista. Se prueba con un documento que trae de más a propósito.
import assert from 'node:assert/strict';
import { beforeEach, describe, it } from 'node:test';
import { ejemplo, entorno, hace, ingestar, pedir } from './tablero_ayuda.mjs';
import { partePublica } from '../../../functions/_lib/tablero-publico.js';

let env;
beforeEach(async () => { env = await entorno({}, { TABLERO_MODO: 'real' }); });

const PE = { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' };
const ficha = (id, clase = 'reporte') => ({ id, institucion: 'I', producto: 'p', url: 'https://x.pe/', licencia: 'l', clase, estado: 'ok', leidoEn: null, datosHasta: null, maxAtrasoHoras: 24, censo: null, detalle: null });
const dato = (fuente, nombre) => ({ id: `${fuente}:PE`, dimension: 'agua', nombre, valor: 1, unidad: 'cortes', denominador: null, nivel: null, ambito: PE, fuente, datosHasta: null, estado: 'vigente', motivo: null, anterior: null, enlace: null });
const mezcla = () => ({ ...ejemplo('externo'), demo: false, generadoEn: hace(1),
  fuentes: [ficha('sunass-cortes'), ficha('mtc-vias', 'manual'), ficha('banco-interno'), ficha('senamhi-aviso')],
  indicadores: [dato('sunass-cortes', 'público'), dato('mtc-vias', 'ANOTADO-A-MANO'), dato('banco-interno', 'INTERNO'), dato('senamhi-aviso', 'OTRO-TEMA'), dato('sin-ficha', 'HUERFANO')] });

describe('publico', () => {
  it('entrega solo las fuentes de la lista: ni lo interno, ni lo anotado a mano, ni una fuente nueva', async () => {
    assert.equal((await ingestar(env, 'externo', mezcla())).status, 201);
    const r = await pedir(env, 'publico'), texto = await r.text();
    assert.equal(r.status, 200);
    assert.deepEqual(JSON.parse(texto).indicadores.map((i) => i.nombre), ['público']);
    assert.deepEqual(JSON.parse(texto).fuentes.map((f) => f.id), ['sunass-cortes']);
    assert.doesNotMatch(texto, /INTERNO|MANO|OTRO-TEMA|HUERFANO|banco/);
  });

  it('un campo que no está en el contrato no sale, tampoco dentro de una fuente pública', () => {
    const doc = mezcla();
    Object.assign(doc, { registros: ['SECRETO'] });
    Object.assign(doc.fuentes[0], { usuario: 'SECRETO' });
    Object.assign(doc.indicadores[0], { nota: 'SECRETO' });
    assert.doesNotMatch(JSON.stringify(partePublica(doc)), /SECRETO/);
  });

  it('sin documento dice null; los parámetros no abren nada más', async () => {
    assert.equal(await (await pedir(env, 'publico')).json(), null);
    await ingestar(env, 'externo', mezcla());
    const limpio = await (await pedir(env, 'publico')).text();
    for (const ruta of ['publico?tipo=interno', 'publico?fuente=banco-interno', 'publico?demo=1']) assert.equal(await (await pedir(env, ruta)).text(), limpio, ruta);
    assert.equal((await pedir(env, 'publico/interno')).status, 401);
    assert.notEqual((await pedir(env, 'publico', { method: 'POST', body: mezcla() })).status, 200);
  });

  it('a quien ya lo tiene no se lo manda otra vez', async () => {
    await ingestar(env, 'externo', mezcla());
    const etiqueta = (await pedir(env, 'publico')).headers.get('ETag');
    assert.equal((await pedir(env, 'publico', { headers: { 'If-None-Match': etiqueta } })).status, 304);
  });
});
