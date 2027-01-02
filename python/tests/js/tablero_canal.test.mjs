// La segunda capa cifrada entre el navegador y el servidor. El proxy de estas pruebas guarda todo lo que pasa, como uno de empresa que abre HTTPS: se usa el canal.js
// de la página contra el servidor de verdad, y después se busca en lo grabado. Las cifras, los nombres y las llaves son inventados.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { beforeEach, describe, it } from 'node:test';

import { COOKIE } from '../../../functions/_lib/tablero.js';
import { abre, aB64, aClave, acuerda, atadura, CABECERA, CURVA, deB64, sella } from '../../../public/assets/js/tablero/canal-base.js';
import { abrePartes, pide } from '../../../public/assets/js/tablero/canal.js';
import { ml_kem768 } from '../../../public/assets/js/terceros/ml-kem-768.js';
import { conSedes, directo, entorno, hace, ORIGEN } from './tablero_ayuda.mjs';

const LLAVE = 'tablero1_AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8', OTRA = 'tablero1_ICEiIyQlJicoKSorLC0uLzAxMjM0NTY3ODk6Ozw9Pj8';
const PERSONA = { nombre: 'Persona Uno', correo: 'persona1@prueba.example', roles: [], pantallas: ['amanecio'], interno: true, desde: null, vence: null };
const SECRETO = /987654|Comentario reservado|Locales cerrados|clave-1/;
const API = `${ORIGEN}/api/tablero/`;

// --- El navegador y el proxy -----------------------------------------------------------------------------------------

let env, cookie, grabado;
const deHex = (s) => Uint8Array.from(Buffer.from(s, 'hex'));
const texto = async (x) => Buffer.from(await x.arrayBuffer()).toString('latin1');
/** Lo mismo que ve el proxy, y también lo que saldría al deshacer el base64 que traiga. */
const visible = (s) => [s, Buffer.from(s, 'latin1').toString('utf8'), ...(s.match(/[A-Za-z0-9+/=]{24,}/g) ?? []).map((b) => Buffer.from(b, 'base64').toString('utf8'))].join('\n');
const loGrabado = () => grabado.map((g) => visible(Object.values(g).join('\n'))).join('\n');

const elCuerpo = async (r) => (r.body ? texto(r.clone()) : '');
const guardaCookie = (r) => { cookie = r.headers.get('Set-Cookie')?.match(/=([^;]*)/)[1] || cookie; };
/** Una red con un proxy en medio. `mete(ida)` puede contestar en lugar del servidor. */
function red(mete = () => null) {
  globalThis.fetch = async (url, init = {}) => {
    const r = new Request(url, { ...init, headers: { ...init.headers, Origin: ORIGEN, ...(cookie ? { Cookie: `${COOKIE}=${cookie}` } : {}) } });
    const g = { ruta: String(url), metodo: r.method, cabeceras: JSON.stringify(init.headers ?? {}), ida: await elCuerpo(r) };
    grabado.push(g);
    const vuelve = await mete(g) ?? await directo(env, String(url).slice(API.length), { method: r.method, headers: init.headers, cookie, body: r.body ? new Uint8Array(await r.arrayBuffer()) : undefined });
    Object.assign(g, { vuelta: await elCuerpo(vuelve), etiqueta: vuelve.headers.get('ETag') ?? '', estado: vuelve.status });
    guardaCookie(vuelve);
    return vuelve;
  };
}
const manda = (ruta, cuerpo) => pide(API + ruta, cuerpo === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cuerpo) });
const ingresa = (usuario = 'jefa') => manda('login', { username: usuario, password: 'clave-1' });
const uno = (x = {}) => ({ tema: 'infraestructura', nombre: 'Locales cerrados', valor: 987654, unidad: 'locales', sentido: 'peor', comentario: 'Comentario reservado', visible: true, nota: '', corte: hace(0), ...x });
const pon = (x, rev = 0) => manda('registros', { tipo: 'indicador', demo: false, clave: 'locales-cerrados', expectedRev: rev, registro: uno(x) });
const estado = async () => abrePartes(`${API}estado`, await manda('estado'));

beforeEach(async () => {
  globalThis.location = { href: `${ORIGEN}/tablero/` };
  console.warn = () => {}; // en Node no hay IndexedDB: la llave queda en la memoria, como cuando el navegador no deja guardar
  env = await entorno({ jefa: ['admin', 'lectura'] }, { TABLERO_CIFRADO: LLAVE });
  cookie = '';
  grabado = [];
  red();
});

// --- ML-KEM ----------------------------------------------------------------------------------------------------------

describe('ML-KEM-768', () => {
  const nist = JSON.parse(readFileSync(new URL('../fixtures/ml-kem-768-nist.json', import.meta.url), 'utf8'));

  it('es el archivo que se revisó', () => {
    const huella = createHash('sha256').update(readFileSync(new URL('../../../public/assets/js/terceros/ml-kem-768.js', import.meta.url))).digest('hex');
    assert.equal(huella, '6e2255e8ed8d717961f92a404fb72a1a9cb2b3cc75d4fe9d1e1a01d6af9549e2', 'si se actualizó a propósito, cambie la huella aquí');
  });

  for (const t of nist.encapsula) it(`da lo que dice NIST al encapsular, caso ${t.tcId}`, () => {
    const r = ml_kem768.encapsulate(deHex(t.ek), deHex(t.m));
    assert.deepEqual([Buffer.from(r.cipherText).toString('hex').toUpperCase(), Buffer.from(r.sharedSecret).toString('hex').toUpperCase()], [t.c, t.k]);
  });

  for (const t of nist.decapsula) it(`da lo que dice NIST al abrir, caso ${t.tcId}: ${t.reason}`, () => {
    assert.equal(Buffer.from(ml_kem768.decapsulate(deHex(t.c), deHex(t.dk))).toString('hex').toUpperCase(), t.k);
  });
});

// --- Lo que ve un proxy ----------------------------------------------------------------------------------------------

/** Lo que hace una persona en un día: ingresa, carga, corrige, mira, baja el historial y el CSV. */
async function unDia() {
  assert.equal((await ingresa()).status, 200);
  assert.equal((await pon()).status, 201);
  assert.equal((await manda('registros/lote', { tipo: 'indicador', demo: false, filas: [{ expectedRev: 1, clave: 'locales-cerrados', registro: uno({ valor: 9876543 }) }] })).status, 201);
  const choque = await pon({ valor: 5 });
  assert.equal(choque.status, 409);
  assert.equal((await choque.json()).vigente.valor, 9876543);
  assert.equal((await (await manda('registros?tipo=indicador')).json()).registros[0].nombre, 'Locales cerrados');
  assert.equal((await (await manda('historial?id=indicador:locales-cerrados')).json()).revisiones.length, 2);
  assert.match(await (await manda('exportar?tipo=indicador')).text(), /Comentario reservado/);
  const [x] = (await estado()).indicadores.indicadores;
  assert.deepEqual([x.valor, x.comentario], [9876543, 'Comentario reservado']);
}

describe('un proxy que abre HTTPS y guarda todo', () => {
  it('no ve las cifras, los nombres, los comentarios ni la contraseña', async () => {
    await unDia();
    assert.ok(grabado.length >= 9);
    assert.doesNotMatch(loGrabado(), SECRETO);
  });

  it('sin el canal sí los vería: la prueba de arriba mira donde debe', async () => {
    env.TABLERO_CIFRADO = '';
    await unDia();
    for (const s of ['987654', 'Comentario reservado', 'Locales cerrados', 'clave-1']) assert.ok(loGrabado().includes(s), s);
  });

  it('no ve la contraseña de una cuenta nueva ni el enlace que la crea', async () => {
    await ingresa();
    const alta = await (await manda('cuentas', { accion: 'crear', usuario: 'persona1', expectedRev: 0, cuenta: PERSONA })).json();
    const token = JSON.stringify(alta).match(/#([\w-]{43})/)[1];
    assert.equal((await (await manda('invitacion', { token })).json()).usuario, 'persona1');
    const { clave } = await (await manda('invitacion', { token, crear: true })).json();
    assert.equal(clave.length, 16);
    assert.ok(!loGrabado().includes(clave) && !loGrabado().includes(token));
  });

  it('tampoco ve lo que cargan las áreas', async () => {
    await conSedes(env);
    await ingresa();
    const suyo = (await estado()).interno.registros.filter((r) => r.tipo === 'sede').map((r) => r.nombre);
    assert.equal(suyo.length, 3);
    for (const nombre of suyo) assert.ok(!loGrabado().includes(nombre), nombre);
  });

  it('una cifra larga y una corta ocupan lo mismo, al guardar y al mirar', async () => {
    await ingresa();
    const pesa = async (valor, rev) => { grabado = []; await pon({ valor }, rev); await estado(); return grabado.map((g) => [g.ida.length, g.vuelta.length]); };
    assert.deepEqual((await pesa(1, 0))[0], (await pesa(987654321, 1))[0]);
  });

  it('no puede adivinar la cifra probando valores contra la etiqueta', async () => {
    await ingresa();
    await pon();
    await estado();
    const [primera] = grabado.filter((g) => g.etiqueta).map((g) => g.etiqueta);
    await ingresa();
    await estado();
    assert.notEqual(grabado.at(-1).etiqueta, primera, 'con otra llave, lo mismo tiene otra etiqueta');
  });

  it('si nada cambió, el servidor lo sigue diciendo con un 304', async () => {
    await ingresa();
    await pon();
    const { headers } = await manda('estado');
    assert.equal((await pide(`${API}estado`, { headers: { 'If-None-Match': headers.get('ETag') } })).status, 304);
  });
});

// --- Con lo que el proxy guardó --------------------------------------------------------------------------------------

describe('quien copia lo que pasó por el proxy', () => {
  const ver = (headers) => directo(env, 'estado', { cookie, headers });

  it('con la cookie sola no ve nada, ni saludando por su cuenta', async () => {
    await ingresa();
    await pon();
    assert.equal((await ver({})).status, 401);
    const suyas = ml_kem768.keygen(), par = await crypto.subtle.generateKey({ name: 'ECDH', namedCurve: 'P-256' }, true, ['deriveBits']);
    const r = await (await directo(env, 'canal', { method: 'POST', body: { kem: aB64(suyas.publicKey), punto: aB64(new Uint8Array(await crypto.subtle.exportKey('raw', par.publicKey))) } })).json();
    assert.ok(r.boleto);
    assert.equal((await ver({ [CABECERA]: r.boleto })).status, 401, 'ese boleto no es de la sesión copiada');
  });

  it('con la cookie y el boleto recibe solo lo cifrado, y no puede guardar', async () => {
    await ingresa();
    await pon();
    await estado();
    const boleto = JSON.parse(grabado.at(-1).cabeceras)[CABECERA], r = await ver({ [CABECERA]: boleto });
    assert.equal(r.status, 200);
    assert.doesNotMatch(visible(await r.text()), SECRETO);
    const cuerpo = { tipo: 'indicador', demo: false, clave: 'locales-cerrados', expectedRev: 1, registro: uno({ valor: 1 }) };
    for (const headers of [{}, { [CABECERA]: boleto }]) assert.ok([400, 401].includes((await directo(env, 'registros', { method: 'POST', cookie, headers, body: cuerpo })).status));
    assert.equal((await estado()).indicadores.indicadores[0].valor, 987654);
  });

  it('repetir un guardado copiado no cambia nada', async () => {
    await ingresa();
    await pon();
    const g = grabado.at(-1);
    await pon({ valor: 7, corte: hace(0) }, 1);
    const r = await directo(env, 'registros', { method: 'POST', cookie, headers: JSON.parse(g.cabeceras), body: new Uint8Array(Buffer.from(g.ida, 'latin1')) });
    assert.ok([200, 409].includes(r.status), String(r.status));
    assert.equal((await estado()).indicadores.indicadores[0].valor, 7);
  });

  it('un boleto de otra sesión no sirve, aunque sea de la misma persona', async () => {
    await ingresa();
    await estado();
    const viejo = JSON.parse(grabado.at(-1).cabeceras)[CABECERA];
    cookie = '';
    await ingresa();
    assert.equal((await ver({ [CABECERA]: viejo })).status, 401);
  });
});

// --- Cuando algo falla -----------------------------------------------------------------------------------------------

describe('cuando algo falla', () => {
  const noSalio = () => assert.ok(!grabado.some((g) => g.ruta.endsWith('/login')), 'no se mandó el ingreso');

  for (const [que, r] of Object.entries({ 'una página del proxy': () => new Response('<h1>Inicie sesión en la red</h1>'),
    'una respuesta a medias': () => Response.json({ kem: 'AAAA', punto: 'AAAA', boleto: 'x' }) })) {
    it(`con ${que} en el saludo no se manda la contraseña, y se dice`, async () => {
      console.error = () => {};
      red((g) => (g.ruta.endsWith('/canal') ? r() : null));
      await assert.rejects(ingresa(), (e) => e.name === 'FallaDeCanal' && /conexión cifrada/.test(e.message));
      noSalio();
    });
  }

  it('si el servidor no quiere saludar, se dice lo que contestó y no se manda la contraseña', async () => {
    red((g) => (g.ruta.endsWith('/canal') ? Response.json({ error: 'En mantenimiento.' }, { status: 503 }) : null));
    const r = await ingresa();
    assert.deepEqual([r.status, await r.json()], [503, { error: 'En mantenimiento.' }]);
    noSalio();
  });

  it('sin red, falla como cualquier pedido', async () => {
    red(() => { throw new TypeError('fetch failed'); });
    await assert.rejects(ingresa(), TypeError);
  });

  it('con la llave del sitio mal escrita se puede ingresar y ver por qué', async () => {
    console.error = () => {};
    env.TABLERO_CIFRADO = LLAVE.slice(0, 30);
    assert.equal((await ingresa()).status, 200);
    assert.match((await (await manda('cifrado')).json()).problema, /mal escrita/);
  });

  it('al cambiar la llave del sitio: con las dos puestas se sigue, y sin la de antes hay que volver a entrar', async () => {
    await ingresa();
    env.TABLERO_CIFRADO = `${OTRA} ${LLAVE}`;
    assert.equal((await manda('estado')).status, 200);
    env.TABLERO_CIFRADO = OTRA;
    const r = await manda('estado');
    assert.equal(r.status, 401);
    assert.match((await r.json()).error, /Vuelva a entrar/);
    await ingresa();
    assert.equal((await manda('estado')).status, 200);
  });

  it('una sesión abierta antes de tener canal pide entrar otra vez, y salir siempre se puede', async () => {
    env.TABLERO_CIFRADO = '';
    await ingresa();
    env.TABLERO_CIFRADO = LLAVE;
    assert.equal((await manda('me')).status, 401, 'la página no da por buena una sesión que no sirve');
    assert.equal((await manda('logout', {})).status, 200);
  });

  it('una página de antes del canal no ingresa: se le dice que recargue, y no queda una sesión que no sirve', async () => {
    for (const ruta of ['login', 'invitacion']) {
      const r = await directo(env, ruta, { method: 'POST', body: { username: 'jefa', password: 'clave-1', token: 'x' } });
      assert.equal(r.status, 401);
      assert.equal(r.headers.get('Set-Cookie'), null);
      assert.match((await r.json()).error, /^Recargue la página/);
    }
  });

  it('un saludo de hace once minutos ya no sirve para ingresar', async () => {
    const { now } = Date;
    red((g) => { if (g.ruta.endsWith('/login')) Date.now = () => now() + 11 * 60e3; return null; });
    try { assert.equal((await ingresa()).status, 401); } finally { Date.now = now; }
  });

  it('con el canal abierto, lo que llega sin cifrar no se guarda', async () => {
    await ingresa();
    await manda('me');
    const boleto = JSON.parse(grabado.at(-1).cabeceras)[CABECERA];
    const r = await directo(env, 'registros', { method: 'POST', cookie, headers: { [CABECERA]: boleto }, body: { tipo: 'indicador', demo: false, clave: 'locales-cerrados', expectedRev: 0, registro: uno() } });
    assert.equal(r.status, 400);
    assert.deepEqual((await estado()).indicadores.indicadores, []);
  });

  it('apagado con TABLERO_CANAL=no: pide entrar otra vez, y se trabaja solo con HTTPS', async () => {
    await ingresa();
    assert.equal((await (await manda('cifrado')).json()).canal, true);
    env.TABLERO_CANAL = ' No ';
    assert.equal((await pon()).status, 401, 'lo que iba cifrado ya no se abre');
    assert.equal((await ingresa()).status, 200);
    assert.equal((await pon()).status, 201);
    assert.equal((await estado()).indicadores.indicadores[0].valor, 987654);
    assert.equal((await (await manda('cifrado')).json()).canal, false);
    env.TABLERO_CANAL = '';
    assert.equal((await manda('estado')).status, 401);
  });

  it('a quien no ve el frente interno no le cambia nada', async () => {
    env.TABLERO_CIFRADO = '';
    await ingresa('externo');
    env.TABLERO_CIFRADO = LLAVE;
    assert.equal((await manda('me')).status, 200);
  });

  it('un saludo mal armado se rechaza: largos, punto fuera de la curva o llave que no es de ML-KEM', async () => {
    const kem = aB64(ml_kem768.keygen().publicKey), par = await crypto.subtle.generateKey({ name: 'ECDH', namedCurve: 'P-256' }, true, ['deriveBits']);
    const punto = aB64(new Uint8Array(await crypto.subtle.exportKey('raw', par.publicKey))), fuera = aB64(new Uint8Array(65).fill(4));
    const saluda = async (body) => (await directo(env, 'canal', { method: 'POST', body })).status;
    assert.equal(await saluda({ kem, punto }), 200);
    for (const malo of [{}, { kem }, { kem, punto: fuera }, { kem: aB64(new Uint8Array(1184).fill(255)), punto }, { kem: kem.slice(4), punto }, { kem: '%', punto }]) assert.equal(await saluda(malo), 400);
  });
});

describe('la llave del canal', () => {
  it('sale de los dos acuerdos y de todo el saludo: cambia si cambia cualquiera', async () => {
    const par = () => crypto.subtle.generateKey(CURVA, false, ['deriveBits']), [a, b, c] = await Promise.all([par(), par(), par()]);
    const ajena = new Uint8Array(await crypto.subtle.exportKey('raw', b.publicKey)), kem = new Uint8Array(32).fill(1), dicho = [new Uint8Array([1]), new Uint8Array([2])];
    const de = async (x) => aB64(await acuerda({ kem, suya: a.privateKey, ajena, dicho, ...x }));
    const todas = await Promise.all([de({}), de({}), de({ kem: new Uint8Array(32).fill(2) }), de({ suya: c.privateKey }), de({ dicho: [new Uint8Array([1]), new Uint8Array([3])] })]);
    assert.equal(todas[0], todas[1]);
    assert.equal(new Set(todas).size, 4);
  });
});

// --- Los mensajes ----------------------------------------------------------------------------------------------------

describe('un mensaje', () => {
  const url = new URL(`${API}registros?tipo=indicador`), atado = atadura('vuelta', 'GET', url);

  it('no abre si cambia un byte, la ruta, el sentido, el método, la parte o la llave', async () => {
    const llave = crypto.getRandomValues(new Uint8Array(32)), k = await aClave(llave), b = await sella(k, atado, 'ñandú 😀');
    assert.equal(await abre(k, atado, b), 'ñandú 😀');
    const otros = [atadura('ida', 'GET', url), atadura('vuelta', 'POST', url), atadura('vuelta', 'GET', new URL(`${API}registros?tipo=sede`)), atadura('vuelta', 'GET', url, 'interno')];
    for (const otro of otros) await assert.rejects(abre(k, otro, b), { clase: 'no-abre' });
    for (const i of [0, 12, b.length - 1]) { const c = b.slice(); c[i] ^= 1; await assert.rejects(abre(k, atado, c), { clase: 'no-abre' }); }
    await assert.rejects(abre(await aClave(llave.map((x) => x ^ 1)), atado, b), { clase: 'no-abre' });
    await assert.rejects(abre(k, atado, b.subarray(0, 100)), { clase: 'cortado' });
    await assert.rejects(abre(k, atado, null), { clase: 'cortado' });
  });

  it('de cualquier largo vuelve igual, también uno vacío y uno que termina en ceros', async () => {
    const k = await aClave(new Uint8Array(32));
    for (const t of ['', 'x'.repeat(1020), 'x'.repeat(1021), 'a\u0000\u0000', 'ñ'.repeat(200000)]) assert.equal(await abre(k, atado, await sella(k, atado, t)), t);
  });

  it('el base64 de algo largo vuelve igual', () => {
    const b = Uint8Array.from({ length: 100000 }, (_, i) => (i * 7) % 256);
    assert.deepEqual(deB64(aB64(b)), b);
  });
});
