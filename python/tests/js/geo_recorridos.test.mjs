// Recorridos de la consola de lugares y de la de documentos en un navegador de mentira, contra la API de verdad.
import assert from 'node:assert/strict';
import { beforeEach, describe, it } from 'node:test';

import { handle, hashPassword, resetSchemaCache, resetUbigeoCache } from '../../../functions/_lib/geo-console.js';
import { boton, enPagina, escribe, hasta, hastaVer, hayBoton, pagina, seVe, tecla } from './dom-falso.mjs';
import { FakeD1 } from './fake-d1.mjs';

const ORIGEN = 'https://enso-peru.pages.dev';
const GEO = {
  departments: { '01': 'Amazonas', 10: 'Huánuco', 15: 'Lima', 20: 'Piura' }, provinces: { 1501: 'Lima', 2001: 'Piura' },
  districts: { 100401: 'Miraflores', 150101: 'Lima', 150122: 'Miraflores', 200101: 'Piura', 200104: 'Castilla' },
};
const nota = (i, code) => ({ id: `${i}`.padStart(16, '0'), title: `Nota ${i}`, outlet: 'Diario', region: 'peru', relevance: 'impacto', published: '2026-12-20T12:00:00Z', geo: { country: 'PE', scope: 'local', departments: [code.slice(0, 2)], places: [{ code, name: 'x', level: 'distrito', method: 'medio', confidence: 0.4 }] } });
const NOTAS = { items: [nota(1, '150122'), nota(2, '200101'), nota(3, '150101')] };
const hash = await hashPassword('clave-1');

let env, jarra, falta, veces = 0;
beforeEach(() => {
  resetSchemaCache();
  resetUbigeoCache();
  jarra = { cookie: '' };
  falta = '';
  env = { GEO_DB: new FakeD1(), GEO_USERS: JSON.stringify({ revisor01: { hash, role: 'tester' }, revisor02: { hash, role: 'tester' } }), ASSETS: { fetch: async (u) => new Response(JSON.stringify(new URL(u).pathname.endsWith('/official.json') ? { ids: [] } : GEO)) } };
});

async function atiende(ruta, init) {
  if (falta && ruta.pathname.endsWith(falta)) return new Response('', { status: 503 });
  if (ruta.pathname.endsWith('/items.json')) return new Response(JSON.stringify(NOTAS));
  if (ruta.pathname.endsWith('/ubigeo.json')) return new Response(JSON.stringify(GEO));
  if (ruta.pathname.endsWith('/docs/status')) return new Response(JSON.stringify({ pending: [{ id: 'a', label: 'Informe', since: '2026-12-20' }], used: [], uploads: [], generatedAt: '2026-12-25T21:05:00Z' }));
  const r = await handle(new Request(ruta, { method: init.method, headers: { ...init.headers, Origin: ORIGEN, 'CF-Connecting-IP': '203.0.113.9', Cookie: jarra.cookie }, body: init.body }), env);
  const puesta = r.headers.get('Set-Cookie');
  if (puesta) jarra.cookie = puesta.split(';')[0];
  return r;
}

async function carga(archivo = 'index.html', modulo = 'admin.js', modo = 'bien') {
  const p = pagina(new URL(`../../../public/admin/${archivo}`, import.meta.url), { direccion: `${ORIGEN}/admin/${archivo}`, atiende, modo });
  veces += 1;
  await import(`../../../public/admin/${modulo}?${veces}`);
  return p;
}

async function ingresa(usuario = 'revisor01') {
  await hasta(() => !document.getElementById('login-view').hidden, 'el ingreso');
  document.getElementById('username').value = usuario;
  document.getElementById('password').value = 'clave-1';
  document.getElementById('login-form').requestSubmit(document.querySelector('#login-form button'));
  await hasta(() => document.getElementById('login-view').hidden, `entrar como ${usuario}`);
}

const tarjeta = (i) => document.querySelector(`[data-id="${nota(i, '15').id}"]`);
async function corrige(i) {
  boton('Corregir…', await hasta(() => tarjeta(i), `la nota ${i}`)).click();
  return tarjeta(i).querySelector('.gc-editor');
}
const elige = (editor, dep, prov, dist) => [['dep', dep], ['prov', prov], ['dist', dist]].forEach(([c, v]) => v && escribe(editor.querySelector(`.${c}`), v));
const error = (editor) => seVe(editor.querySelector('.gc-error'));
const enBase = () => env.GEO_DB.sqlite.prepare("SELECT places FROM corrections ORDER BY rowid").all().map((f) => JSON.parse(f.places));
const enviar = (editor) => boton('Guardar corrección', editor).click();
const sinPlazas = (editor) => { for (let b = editor.querySelector('.gc-chosen button'); b; b = editor.querySelector('.gc-chosen button')) b.click(); };

describe('lo elegido sin «Agregar»', () => {
  beforeEach(async () => { await carga(); await ingresa(); });

  it('un lugar agregado por error y quitado con × no vuelve al guardar, aunque siga en las listas', async () => {
    const e = await corrige(1);
    elige(e, '20', '2001', '200104');
    boton('Agregar', e).click();
    e.querySelector('[aria-label^="Quitar Castilla"]').click();
    boton('Agregar', e).click(); // pedirlo otra vez sí lo agrega
    e.querySelector('[aria-label^="Quitar Castilla"]').click();
    enviar(e);
    await hastaVer('Guardado: «Nota 1»');
    assert.deepEqual(enBase(), [['150122']]);
  });

  it('elegirlo otra vez en las listas sí cuenta, y lo que se agregó solo al guardar también se puede quitar', async () => {
    const e = await corrige(1);
    elige(e, '20', '2001', '200104');
    enviar(e);
    await hasta(() => error(e).includes('todavía tiene'), 'la pregunta');
    e.querySelector('[aria-label^="Quitar Castilla"]').click();
    elige(e, '', '', '');
    escribe(e.querySelector('.dist'), '200101');
    enviar(e);
    await hastaVer('Guardado: «Nota 1»');
    assert.deepEqual(enBase(), [['150122', '200101']]);
  });

  it('no guarda los lugares equivocados de antes: lo agrega y pregunta por el que quedaba', async () => {
    const e = await corrige(1);
    elige(e, '20', '2001', '200104');
    enviar(e);
    await hasta(() => error(e).includes('la lista todavía tiene Miraflores (Lima, Lima)'), 'la pregunta');
    assert.deepEqual(enBase(), []);
    e.querySelector('[aria-label^="Quitar Miraflores"]').click();
    enviar(e);
    await hastaVer('Guardado: «Nota 1»');
    assert.deepEqual(enBase(), [['200104']]);
  });

  it('con la lista vacía, o si precisa el que había, se guarda de una vez', async () => {
    const e = await corrige(1);
    sinPlazas(e);
    elige(e, '20');
    enviar(e);
    await hastaVer('Guardado: «Nota 1»');
    assert.deepEqual(enBase(), [['20']]);
  });

  it('Enter en la búsqueda agrega y no envía; con varios o ninguno lo dice', async () => {
    const e = await corrige(2), busca = e.querySelector('.find');
    sinPlazas(e);
    busca.value = 'miraflores';
    tecla(busca, 'Enter');
    assert.match(error(e), /«miraflores» son 2 lugares/);
    boton('Miraflores (Lima, Lima)', e).click();
    assert.equal(seVe(e.querySelector('.gc-chosen')), 'Miraflores (Lima, Lima) ×');
    busca.value = 'Atlántida';
    tecla(busca, 'Enter');
    assert.match(error(e), /No hay ningún lugar que se llame «Atlántida»/);
    enviar(e);
    await new Promise((r) => { setTimeout(r, 20); });
    assert.deepEqual(enBase(), [], 'con algo escrito que no se entiende no se guarda');
    busca.value = 'castilla';
    tecla(busca, 'Enter');
    await new Promise((r) => { setTimeout(r, 20); });
    assert.deepEqual(enBase(), []);
    assert.equal(busca.value, '');
    enviar(e);
    await hastaVer('Guardado: «Nota 2»');
    assert.deepEqual(enBase(), [['150122', '200104']]);
  });

  it('los departamentos salen por orden alfabético en el filtro y en el editor', async () => {
    const e = await corrige(1);
    const nombres = (sel) => sel.options.map((o) => o.textContent).filter((t) => Object.values(GEO.departments).includes(t));
    assert.deepEqual(nombres(document.getElementById('dep-filter')), ['Amazonas', 'Huánuco', 'Lima', 'Piura']);
    assert.deepEqual(nombres(e.querySelector('.dep')), ['Amazonas', 'Huánuco', 'Lima', 'Piura']);
  });
});

/** Otra persona, desde su equipo, marca la nota como que no es del Perú. */
async function corrigeOtra(n) {
  const manda = (ruta, body, cabeceras) => handle(new Request(`${ORIGEN}/api/geo/${ruta}`, { method: 'POST', headers: { Origin: ORIGEN, 'Content-Type': 'application/json', ...cabeceras }, body: JSON.stringify(body) }), env);
  const entra = await manda('login', { username: 'revisor02', password: 'clave-1' }, { 'CF-Connecting-IP': '203.0.113.8' });
  const r = await manda('corrections', { item: nota(n, '15').id, expectedRev: 0, before: {}, action: 'foreign' }, { Cookie: entra.headers.get('Set-Cookie').split(';')[0] });
  assert.equal(r.status, 201);
}

describe('la corrección abierta', () => {
  beforeEach(async () => { await carga(); await ingresa(); });

  it('sigue escrita al filtrar, al cambiar de pestaña y al vencer la sesión con la misma cuenta', async () => {
    const e = await corrige(1);
    e.querySelector('.note').value = 'la nota habla de Castilla';
    e.querySelector('.note').dispatchEvent({ type: 'input', bubbles: true });
    escribe(document.getElementById('dep-filter'), '20');
    await hasta(() => !tarjeta(1), 'el filtro');
    assert.match(enPagina(), /Hay una corrección sin guardar en otra vista/);
    escribe(document.getElementById('dep-filter'), '');
    await hasta(() => tarjeta(1), 'la nota otra vez');
    assert.doesNotMatch(enPagina(), /en otra vista/, 'la corrección ya está a la vista');
    document.getElementById('tab-audit').click();
    document.getElementById('tab-review').click();
    assert.equal(tarjeta(1).querySelector('.note').value, 'la nota habla de Castilla');
    jarra.cookie = '';
    boton('Historial', tarjeta(1)).click();
    await hastaVer('Entre otra vez como revisor01: lo que escribió sigue ahí. Con otra cuenta se borra.');
    await ingresa();
    await hasta(() => !document.getElementById('app-view').hidden, 'la lista');
    assert.equal(tarjeta(1).querySelector('.note').value, 'la nota habla de Castilla');
    enviar(tarjeta(1).querySelector('.gc-editor'));
    await hastaVer('Guardado: «Nota 1»');
  });

  it('con otra cuenta se borra', async () => {
    const e = await corrige(1);
    escribe(e.querySelector('.note'), 'de revisor01');
    jarra.cookie = '';
    enviar(e);
    await hastaVer('Su sesión venció.');
    await ingresa('revisor02');
    await hasta(() => !document.getElementById('app-view').hidden, 'la lista');
    assert.equal(document.querySelector('.gc-editor'), null);
  });

  it('si otra persona la corrige antes, se ve su cambio y no se pierde lo escrito', async () => {
    const e = await corrige(1);
    escribe(e.querySelector('.note'), 'lo mío');
    await corrigeOtra(1);
    enviar(e);
    await hasta(() => seVe(tarjeta(1)).includes('no es del Perú por revisor02'), 'el cambio de la otra persona');
    assert.equal(tarjeta(1).querySelector('.note').value, 'lo mío');
  });

  it('si otra persona la corrigió mientras la sesión estaba vencida, al guardar se avisa y no se pisa', async () => {
    const e = await corrige(1);
    escribe(e.querySelector('.note'), 'lo mío');
    jarra.cookie = '';
    enviar(e);
    await hastaVer('Su sesión venció.');
    await corrigeOtra(1);
    await ingresa();
    await hasta(() => !document.getElementById('app-view').hidden, 'la lista');
    document.getElementById('tab-done').click(); // la nota ya está corregida: su tarjeta pasó de vista, con lo escrito
    enviar(tarjeta(1).querySelector('.gc-editor'));
    await hastaVer('Otra persona');
    assert.doesNotMatch(enPagina(), /Guardado:/);
    assert.equal(enBase().length, 1, 'sigue solo la de la otra persona');
    assert.equal(tarjeta(1).querySelector('.note').value, 'lo mío');
    enviar(tarjeta(1).querySelector('.gc-editor')); // ya lo vio: guardar otra vez sí guarda lo suyo
    await hastaVer('Guardado: «Nota 1»');
    assert.equal(enBase().length, 2);
  });

  it('deshacer una corrección la saca de «Corregidas»', async () => {
    boton('No es del Perú', await hasta(() => tarjeta(1), 'la nota')).click();
    await hasta(() => seVe(document.getElementById('count-done')) === '(1)', 'la cuenta');
    assert.ok(!/\.\./.test(seVe(tarjeta(1).querySelector('.gc-fix'))), 'un solo punto tras la hora');
    boton('Deshacer corrección', tarjeta(1)).click();
    await hasta(() => seVe(document.getElementById('count-done')) === '(0)', 'la cuenta sin la deshecha');
    document.getElementById('tab-done').click();
    assert.match(enPagina(), /No hay notas en esta vista/);
    assert.ok(!enPagina().includes('Guardado:'), 'el aviso de antes no se queda al cambiar de vista');
  });
});

describe('sin red', () => {
  it('un guardado que falla se dice en español y junto a la nota', async () => {
    const { red } = await carga();
    await ingresa();
    await hasta(() => tarjeta(1), 'la nota');
    red.modo = 'sin';
    boton('No es del Perú', tarjeta(1)).click();
    await hasta(() => tarjeta(1).querySelector('.gc-aviso'), 'el aviso en la tarjeta');
    assert.equal(seVe(tarjeta(1).querySelector('.gc-aviso')), 'Sin conexión. Revise la red y vuelva a intentar.');
    assert.equal(boton('No es del Perú', tarjeta(1)).disabled, false);
    boton('Historial', tarjeta(1)).click();
    await new Promise((r) => { setTimeout(r, 20); });
    assert.ok(!enPagina().includes('Failed to fetch'));
  });

  for (const [archivo, modulo] of [['index.html', 'admin.js'], ['documentos.html', 'documentos.js'], ['analitica.html', 'analitica.js']]) {
    it(`${archivo}: no dice que es otro sitio, y se puede intentar otra vez`, async () => {
      const { red } = await carga(archivo, modulo, 'sin');
      await hastaVer('Sin conexión.');
      assert.ok(!enPagina().includes('Cloudflare'));
      red.modo = 'bien';
      boton('Vuelva a intentar').click();
      await hasta(() => !document.getElementById('login-view').hidden, 'el ingreso');
    });
  }
});

describe('si no llega lo primero que se pide', () => {
  for (const [archivo, modulo, que, luego] of [['index.html', 'admin.js', 'items.json', 'Nota 1'], ['index.html', 'admin.js', 'ubigeo.json', 'Nota 1'], ['documentos.html', 'documentos.js', 'status', 'Pendiente desde 20 dic. 2026']]) {
    it(`${archivo} sin ${que}: el encabezado se ve, con un botón para intentar otra vez`, async () => {
      falta = que;
      await carga(archivo, modulo);
      await ingresa();
      await hasta(() => hayBoton('Vuelva a intentar'), 'el botón');
      assert.ok(hayBoton('Salir') && enPagina().includes('revisor01'));
      assert.ok(!enPagina().includes('No hay notas'), 'sin la lista no se sabe si hay notas');
      falta = '';
      boton('Vuelva a intentar').click();
      await hastaVer(luego);
    });
  }
});
