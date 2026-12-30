// La API de los reportes de problemas (functions/_lib/qa*.js) con dos D1 de mentira: la del tablero, de donde sale la sesión, y la suya.
// Lo que se espera está escrito aquí a mano, desde docs/qa-reportes.md; las personas son inventadas.
import assert from 'node:assert/strict';
import { beforeEach, afterEach, describe, it } from 'node:test';

import { alaHora } from '../../../functions/_lib/qa-avisos.js';
import { handle } from '../../../functions/_lib/qa.js';
import { COOKIE } from '../../../functions/_lib/tablero.js';
import { FakeD1 } from './fake-d1.mjs';
import { ejemplo, entorno, entrar, hace, ingestar, ORIGEN } from './tablero_ayuda.mjs';

const CUENTAS = { prueba: ['probador'], prueba2: ['probador'], supervisa: ['supervisor'], jefa: ['admin'], jefadentro: ['admin', 'lectura', 'seguimiento'] };
const REPORTE = {
  creado: '2026-12-30T04:00:00.000Z', categoria: 'dato', gravedad: 'molesta', titulo: 'El río dice otra cifra', paso: 'Abrí Noticias y no coincide', esperado: '', pasos: '',
  contexto: { vista: 'noticias', filtros: { tab: 'peru' }, lugar: '', sitio: 'A', publicada: '2026-12-29T12:00:00Z', codigo: 'cb1754cb', equipo: 'Chrome en Windows', ventana: { ancho: 1366, alto: 768 }, elemento: '' },
};
const uuid = (n) => `${String(n).padStart(8, '0')}-0000-4000-8000-000000000000`;
const JPEG = Uint8Array.from([0xff, 0xd8, 0xff, 0xe0, 1, 2, 3, 4]);

let env, galletas, correos, falla;
const real = globalThis.fetch;
beforeEach(async () => {
  env = await entorno(CUENTAS, {
    QA_DB: new FakeD1(), QA_SECRETO: 'z'.repeat(40), QA_PUBLICO: 'si', QA_AVISOS: 'uno@prueba.example, dos@prueba.example',
    BOLETIN_MAIL_WEBHOOK: 'https://n8n.example/webhook/x', BOLETIN_MAIL_WEBHOOK_SECRET: 's', SITE_URL: `${ORIGEN}/`,
  });
  galletas = {};
  for (const u of Object.keys(CUENTAS)) galletas[u] = await entrar(env, u);
  correos = [];
  falla = false;
  globalThis.fetch = async (url, init) => {
    if (falla) return new Response('no', { status: 500 });
    correos.push(JSON.parse(init.body));
    return new Response('{"ok":true}', { status: 202 });
  };
});
afterEach(() => { globalThis.fetch = real; });

const COMUN = { ip: '203.0.113.9', headers: {}, origen: ORIGEN, sitio: ORIGEN };
/** `crudo`: una imagen. `body`: un objeto, que va como JSON. Sin ninguno, es una lectura. `muestra`: la cuenta que la página dice tener; null, ninguna. */
function qa(ruta, opciones = {}) {
  const { quien, body, crudo, ip, headers, origen, sitio, muestra } = { ...COMUN, muestra: opciones.quien, ...opciones };
  const envio = crudo ?? (body && JSON.stringify(body));
  const h = { 'CF-Connecting-IP': ip, Origin: origen, 'Content-Type': crudo ? 'image/jpeg' : 'application/json', ...(muestra && { 'X-Tablero-Usuario': muestra }), ...headers };
  if (quien) h.Cookie = `${COOKIE}=${galletas[quien]}`;
  return handle(new Request(`${sitio}/api/qa/${ruta}`, { method: envio ? 'POST' : 'GET', headers: h, body: envio }), env);
}
let serie = 0;
const nuevo = (cambios = {}) => ({ ...REPORTE, id: uuid(++serie), titulo: `Reporte ${serie}`, ...cambios });
async function enviar(quien, cambios, extra) {
  const r = await qa('reportes', { quien, body: nuevo(cambios), ...extra });
  assert.equal(r.status, 201, await r.clone().text());
  return (await r.json()).n;
}
const lee = async (quien, ruta) => (await qa(ruta, { quien })).json();
const paso = async (quien, n, a, mas = {}) => {
  const { rev } = await lee('jefa', `reportes/${n}`);
  return qa(`reportes/${n}/estado`, { quien, body: { rev, a, ...mas } });
};
const base = (sql, ...x) => env.QA_DB.sqlite.prepare(sql).all(...x).map((f) => ({ ...f }));
const pone = (sql, ...x) => env.QA_DB.sqlite.prepare(sql).run(...x);
const numeros = async (quien, consulta = '') => (await lee(quien, `reportes${consulta}`)).reportes.map((r) => r.n).sort((a, b) => a - b);

describe('encender y apagar', () => {
  it('sin base, sin secreto o con uno corto no recibe nada y lo dice', async () => {
    for (const quita of [{ QA_DB: undefined }, { QA_SECRETO: undefined }, { QA_SECRETO: 'corto' }]) {
      const e = env;
      env = { ...e, ...quita };
      assert.deepEqual(await (await qa('estado')).json(), { activo: false, publico: false, cuenta: null });
      assert.equal((await qa('reportes', { body: nuevo() })).status, 503);
      env = e;
    }
  });

  it('el público reporta solo si se enciende aparte; quien prueba, siempre', async () => {
    for (const v of [undefined, 'no', 'true']) {
      env.QA_PUBLICO = v;
      assert.equal((await qa('reportes', { body: nuevo() })).status, 401);
    }
    await enviar('prueba');
    assert.deepEqual((await (await qa('estado', { quien: 'prueba' })).json()), { activo: true, publico: false, cuenta: { usuario: 'prueba', clasifica: false, administra: false, capturas: true } });
  });

  it('una cuenta del tablero sin estos papeles no lee nada, y si reporta su usuario no queda', async () => {
    galletas.lectura = await entrar(env, 'lectura');
    for (const ruta of ['reportes', 'conteos', 'descargar?forma=csv']) assert.equal((await qa(ruta, { quien: 'lectura' })).status, 403, ruta);
    const n = await enviar('lectura', {}, { muestra: null }); // a esta cuenta la página no la nombra
    assert.equal(base('SELECT cuenta FROM reportes WHERE n = ?', n)[0].cuenta, null);
  });

  it('desde otro sitio, desde un despliegue viejo o con otra cuenta en la página no se guarda', async () => {
    assert.equal((await qa('reportes', { body: nuevo(), origen: 'https://otro.example' })).status, 403);
    assert.equal((await qa('reportes', { body: nuevo(), sitio: 'https://abc123.enso-peru.pages.dev', origen: 'https://abc123.enso-peru.pages.dev' })).status, 403);
    assert.equal((await qa('reportes', { quien: 'prueba', body: nuevo(), headers: { 'X-Tablero-Usuario': 'prueba2' } })).status, 409);
    // La página creía tener sesión y ya venció: no se envía como del público sin avisar.
    assert.equal((await qa('reportes', { body: nuevo(), headers: { 'X-Tablero-Usuario': 'prueba' } })).status, 401);
    await qa('conteos', { quien: 'jefa' });
    assert.equal(base('SELECT COUNT(*) AS n FROM reportes')[0].n, 0);
  });

  it('si la página envía como del público y en otra pestaña entró una cuenta, sale como del público', async () => {
    const r = nuevo({ gravedad: 'dano' });
    const manda = (mas) => qa('reportes', { body: r, muestra: null, ...mas });
    assert.equal((await manda({ quien: 'prueba' })).status, 201);
    assert.equal((await manda()).status, 200, 'el mismo reporte, ya sin esa sesión: no hay otro');
    const [f, ...otros] = base('SELECT * FROM reportes');
    assert.deepEqual([f.cuenta, otros.length], [null, 0]);
    for (const t of ['reportes', 'reporte_hechos', 'avisos', 'topes']) assert.ok(!JSON.stringify(base(`SELECT * FROM ${t}`)).includes('prueba'), t);
    assert.deepEqual(base("SELECT clave FROM avisos WHERE clave LIKE 'dano:%'"), []);
    assert.deepEqual(await numeros('prueba'), [], 'esa cuenta no lo recibe como suyo');
    env.QA_PUBLICO = undefined;
    assert.equal((await qa('reportes', { quien: 'prueba', muestra: null, body: nuevo() })).status, 401, 'cerrado al público, tampoco entra por la sesión de otro');
  });

  it('lo del público no pasa por Access aunque haya una sesión abierta; lo de la cuenta sí', async () => {
    Object.assign(env, { TABLERO_ACCESS_EQUIPO: 'equipo', TABLERO_ACCESS_AUD: 'aud' });
    assert.equal((await qa('reportes', { quien: 'prueba', muestra: null, body: nuevo() })).status, 201);
    assert.equal((await qa('reportes', { quien: 'prueba', body: nuevo() })).status, 403);
  });
});

describe('recibir', () => {
  it('guarda solo lo de la lista: ni la dirección, ni un campo de más, ni una IP en ninguna tabla', async () => {
    await enviar(null, { correo: 'x@y.example', url: 'https://sitio/#/boletin?baja=SECRETO', contexto: { ...REPORTE.contexto, filtros: { tab: 'peru', baja: 'SECRETO' } } }, { ip: '198.51.100.77' });
    const todo = ['reportes', 'reporte_hechos', 'topes', 'avisos'].map((t) => JSON.stringify(base(`SELECT * FROM ${t}`))).join('');
    for (const no of ['SECRETO', 'x@y.example', '198.51.100']) assert.ok(!todo.includes(no), no);
    assert.ok(todo.includes('"n":1'));
  });

  it('enviar otra vez lo mismo no duplica; el mismo número con otro contenido se rechaza y no pisa', async () => {
    const r = nuevo();
    const [a, b] = [await qa('reportes', { quien: 'prueba', body: r }), await qa('reportes', { quien: 'prueba', body: r })];
    assert.deepEqual([a.status, b.status], [201, 200]);
    assert.equal((await a.json()).n, (await b.json()).n);
    assert.equal((await qa('reportes', { quien: 'prueba', body: { ...r, titulo: 'Otra cosa' } })).status, 409);
    assert.equal((await lee('prueba', 'reportes')).reportes[0].titulo, r.titulo);
    // El número de otra persona no dice nada de lo suyo: es otro reporte.
    assert.equal((await qa('reportes', { quien: 'prueba2', body: { ...r, titulo: 'Mío' } })).status, 201);
  });

  it('le falta algo, es enorme o lo llenó un programa: no se guarda', async () => {
    for (const x of [{ titulo: '' }, { categoria: 'inventada' }, { gravedad: 'x' }, { id: 'uno' }]) assert.equal((await qa('reportes', { quien: 'prueba', body: nuevo(x) })).status, 400);
    assert.equal((await qa('reportes', { quien: 'prueba', body: nuevo({ sobra: 'x'.repeat(50000) }) })).status, 413);
    assert.equal((await qa('reportes', { body: nuevo({ sitio_web: 'http://x' }) })).status, 201);
    await qa('conteos', { quien: 'jefa' });
    assert.equal(base('SELECT COUNT(*) AS n FROM reportes')[0].n, 0);
  });

  it('los textos al máximo, con tildes, entran', async () => {
    const n = await enviar('prueba', { paso: 'ñ'.repeat(4000), esperado: 'á'.repeat(2000), pasos: '水'.repeat(2000) });
    assert.equal((await lee('prueba', `reportes/${n}`)).pasos.length, 2000);
  });
});

describe('topes', () => {
  it('cinco al día por conexión y treinta por red, sin tocar los de las cuentas', async () => {
    for (let i = 0; i < 5; i++) await enviar(null);
    assert.equal((await qa('reportes', { body: nuevo() })).status, 429);
    for (let h = 1; h <= 5; h++) for (let i = 0; i < 5; i++) await enviar(null, {}, { ip: `203.0.113.${100 + h}` });
    assert.equal((await qa('reportes', { body: nuevo(), ip: '203.0.113.200' })).status, 429, 'la red ya envió 30');
    await enviar(null, {}, { ip: '198.51.100.1' });
    await enviar('prueba');
  });

  it('150 al día para todo el público; ese día las cuentas siguen enviando', async () => {
    await enviar(null, {}, { ip: '10.0.0.1' });
    pone("UPDATE topes SET n = 149 WHERE k = 'publico'");
    await enviar(null, {}, { ip: '10.1.0.1' });
    assert.equal((await qa('reportes', { body: nuevo(), ip: '10.2.0.1' })).status, 429);
    await enviar('prueba');
  });

  it('una cuenta: 20 por hora y 60 al día', async () => {
    for (let i = 0; i < 20; i++) await enviar('prueba');
    assert.equal((await qa('reportes', { quien: 'prueba', body: nuevo() })).status, 429);
    await enviar('prueba2');
    pone("UPDATE topes SET n = 60 WHERE k = 'cuenta:prueba2' AND length(periodo) = 10");
    assert.equal((await qa('reportes', { quien: 'prueba2', body: nuevo() })).status, 429);
  });

  it('el hash de la conexión cambia cada día y se borra al siguiente', async () => {
    await enviar(null);
    assert.equal(base("SELECT COUNT(*) AS n FROM topes WHERE k LIKE 'c:%'")[0].n, 1);
    pone("UPDATE topes SET periodo = '2026-01-01'");
    await alaHora(env);
    assert.equal(base('SELECT COUNT(*) AS n FROM topes')[0].n, 0);
  });
});

describe('quién ve qué', () => {
  it('uno del público no llega a quien prueba hasta que alguien lo acepta', async () => {
    const mio = await enviar('prueba'), publico = await enviar(null, { titulo: 'Escrito por un desconocido' });
    const no = async (quien) => {
      assert.deepEqual(await numeros(quien), [mio]);
      assert.deepEqual(await numeros(quien, '?q=desconocido'), []);
      assert.equal((await qa(`reportes/${publico}`, { quien })).status, 404);
      assert.equal((await lee(quien, 'conteos')).estados.nuevo, 1);
    };
    await no('prueba2');
    assert.deepEqual(await numeros('supervisa'), [mio, publico]);
    // Cerrarlo sin aceptarlo tampoco lo muestra.
    assert.equal((await paso('supervisa', publico, 'cerrado', { motivo: 'no_pasa', porque: 'No se repite' })).status, 200);
    await no('prueba2');
    await paso('supervisa', publico, 'aceptado', { porque: 'Sí pasa' });
    assert.deepEqual(await numeros('prueba2'), [mio, publico]);
  });

  it('uno del Tablero interno no existe para quien no ve esa pantalla, aunque administre', async () => {
    const publico = await enviar('prueba'), interno = await enviar('prueba', { titulo: 'Agencia cerrada en la pantalla' });
    pone("UPDATE reportes SET pantalla = 'detalle' WHERE n = ?", interno);
    await paso('jefadentro', publico, 'cerrado', { motivo: 'duplicado', duplicadoDe: interno }).then((r) => assert.equal(r.status, 200));
    pone('INSERT INTO reporte_imagenes VALUES (?, 0, ?, 3, ?)', interno, 'image/jpeg', JPEG);
    assert.deepEqual(await numeros('jefadentro'), [publico, interno]);
    for (const quien of ['jefa', 'supervisa', 'prueba']) {
      assert.deepEqual(await numeros(quien), [publico], quien);
      assert.deepEqual(await numeros(quien, '?q=agencia'), [], quien);
      for (const ruta of [`reportes/${interno}`, `reportes/${interno}/imagenes/0`]) assert.equal((await qa(ruta, { quien })).status, 404, `${quien} ${ruta}`);
      assert.equal((await lee(quien, 'conteos')).estados.nuevo, 0, quien);
      assert.deepEqual((await lee(quien, `reportes/${publico}`)).duplicadoDe, { oculto: true }, quien);
    }
    for (const forma of ['csv', 'json']) {
      assert.ok(!(await (await qa(`descargar?forma=${forma}`, { quien: 'jefa' })).text()).includes('Agencia'));
      assert.ok((await (await qa(`descargar?forma=${forma}`, { quien: 'jefadentro' })).text()).includes('Agencia'));
    }
    const otro = await enviar('prueba');
    assert.equal((await paso('jefa', otro, 'cerrado', { motivo: 'duplicado', duplicadoDe: interno })).status, 400);
    for (const ruta of ['estado', 'nota', 'borra']) assert.equal((await qa(`reportes/${interno}/${ruta}`, { quien: 'jefa', body: { rev: 1, a: 'aceptado', nota: 'x' } })).status, 404, ruta);
  });

  it('a quien prueba no le llega el usuario de nadie, ni una nota, en ninguna respuesta', async () => {
    const n = await enviar('prueba2');
    await paso('supervisa', n, 'aceptado');
    const { rev } = await lee('jefa', `reportes/${n}`);
    await qa(`reportes/${n}/nota`, { quien: 'supervisa', body: { rev, nota: 'NOTA INTERNA' } });
    for (const ruta of ['reportes', `reportes/${n}`, 'conteos']) {
      const t = await (await qa(ruta, { quien: 'prueba' })).text();
      for (const no of ['prueba2', 'supervisa', 'NOTA']) assert.ok(!t.includes(no), `${ruta} ${no}`);
    }
    const suyo = await lee('jefa', `reportes/${n}`);
    assert.equal(suyo.cuenta, 'prueba2');
    assert.deepEqual(suyo.hechos.map((h) => [h.que, h.quien]), [['estado', 'supervisa'], ['nota', 'supervisa']]);
    assert.equal((await lee('prueba2', `reportes/${n}`)).mio, true);
  });

  it('quien prueba no clasifica ni descarga, y quitar el papel vale enseguida', async () => {
    const n = await enviar('prueba');
    assert.equal((await qa(`reportes/${n}/estado`, { quien: 'prueba', body: { rev: 1, a: 'aceptado' } })).status, 403);
    assert.equal((await qa('descargar?forma=csv', { quien: 'prueba' })).status, 403);
    assert.equal((await qa('reportes')).status, 401);
    env.TABLERO_USERS = JSON.stringify({ ...JSON.parse(env.TABLERO_USERS), supervisa: { ...JSON.parse(env.TABLERO_USERS).supervisa, roles: ['canales'] } });
    assert.equal((await qa('reportes', { quien: 'supervisa' })).status, 403);
  });
});

describe('capturas', () => {
  const pon = (quien, n, i = 0, crudo = JPEG) => qa(`reportes/${n}/imagenes/${i}`, { quien, crudo });

  it('una imagen de verdad entra y la ven quien la envió y quien clasifica', async () => {
    const n = await enviar('prueba');
    assert.deepEqual([(await pon('prueba', n)).status, (await pon('prueba', n)).status], [201, 200]);
    for (const quien of ['prueba', 'supervisa']) {
      const r = await qa(`reportes/${n}/imagenes/0`, { quien });
      assert.deepEqual(new Uint8Array(await r.arrayBuffer()), JPEG);
      assert.equal(r.headers.get('Content-Type'), 'image/jpeg', 'un solo tipo');
      assert.equal(r.headers.get('X-Content-Type-Options'), 'nosniff');
      assert.match(r.headers.get('Content-Security-Policy'), /default-src 'none'/);
    }
    assert.equal((await qa(`reportes/${n}/imagenes/0`, { quien: 'prueba2' })).status, 404);
    assert.deepEqual((await lee('prueba2', `reportes/${n}`)).imagenes, []);
  });

  it('lo que no es imagen, pesa de más, es la tercera, pisa otra o va a un reporte ajeno se rechaza', async () => {
    const n = await enviar('prueba');
    await pon('prueba', n);
    assert.equal((await pon('prueba', n, 1, new TextEncoder().encode('<svg onload=alert(1)>'))).status, 415);
    assert.equal((await pon('prueba', n, 1, new Uint8Array(300 * 1024 + 1).fill(0xff))).status, 413);
    assert.equal((await pon('prueba', n, 2)).status, 404);
    assert.equal((await pon('prueba', n, 0, Uint8Array.from([...JPEG, 9]))).status, 409);
    assert.equal((await pon('prueba2', n, 1)).status, 404);
    assert.equal(base('SELECT COUNT(*) AS n FROM reporte_imagenes')[0].n, 1);
  });

  it('el público no manda capturas, y con el lugar lleno el texto igual queda', async () => {
    const publico = await enviar(null), n = await enviar('prueba');
    assert.equal((await qa(`reportes/${publico}/imagenes/0`, { crudo: JPEG })).status, 401);
    assert.equal((await pon('prueba', publico)).status, 404);
    pone('INSERT INTO reporte_imagenes VALUES (999, 0, ?, 200000000, ?)', 'image/jpeg', JPEG);
    assert.equal((await pon('prueba', n)).status, 507);
    assert.equal((await qa(`reportes/${n}`, { quien: 'prueba' })).status, 200);
  });
});

describe('clasificar', () => {
  // Copiada a mano de la tabla de docs/qa-reportes.md: de cada estado, a cuáles se puede ir.
  const PASOS = { nuevo: ['aceptado', 'cerrado'], aceptado: ['en_curso', 'por_probar', 'cerrado'], en_curso: ['por_probar', 'cerrado'], por_probar: ['en_curso', 'cerrado'], cerrado: ['aceptado'] };
  const CON = { aceptado: { porque: 'x' }, cerrado: { motivo: 'no_pasa', porque: 'x' }, por_probar: { arreglo: { tipo: 'sitio', hora: '2026-12-29T12:00:00Z' } } };

  it('de cada estado se pasa solo a los de la tabla', async () => {
    for (const de of Object.keys(PASOS)) {
      for (const a of [...Object.keys(PASOS), 'inventado']) {
        const n = await enviar('supervisa');
        pone('UPDATE reportes SET estado = ? WHERE n = ?', de, n);
        pone('DELETE FROM topes');
        assert.equal((await paso('supervisa', n, a, CON[a])).status, PASOS[de].includes(a) ? 200 : 400, `${de} a ${a}`);
      }
    }
  });

  it('de dos personas a la vez entra una, y la otra recibe cómo quedó', async () => {
    const n = await enviar('prueba');
    const [a, b] = await Promise.all(['supervisa', 'jefa'].map((quien) => qa(`reportes/${n}/estado`, { quien, body: { rev: 1, a: 'aceptado' } })));
    assert.deepEqual([a.status, b.status].sort(), [200, 409]);
    assert.equal((await (a.status === 409 ? a : b).json()).reporte.estado, 'aceptado');
    assert.equal(base("SELECT COUNT(*) AS n FROM reporte_hechos WHERE que = 'estado'")[0].n, 1);
  });

  it('cerrar pide un motivo; como arreglado, haber pasado por «por probar»', async () => {
    const n = await enviar('prueba');
    for (const x of [{}, { motivo: 'no_pasa' }, { motivo: 'arreglado', porque: 'ya' }, { motivo: 'inventado', porque: 'x' }, { motivo: 'duplicado', duplicadoDe: n }, { motivo: 'duplicado', duplicadoDe: 999 }]) {
      assert.equal((await paso('jefa', n, 'cerrado', x)).status, 400, JSON.stringify(x));
    }
  });

  it('un duplicado no apunta a otro duplicado, ni al revés', async () => {
    const [a, b, d] = [await enviar('prueba'), await enviar('prueba'), await enviar('prueba')];
    assert.equal((await paso('jefa', a, 'cerrado', { motivo: 'duplicado', duplicadoDe: b })).status, 200);
    assert.equal((await paso('jefa', d, 'cerrado', { motivo: 'duplicado', duplicadoDe: a })).status, 400);
    assert.equal((await paso('jefa', b, 'cerrado', { motivo: 'duplicado', duplicadoDe: d })).status, 400);
    assert.deepEqual((await lee('prueba', `reportes/${a}`)).duplicadoDe.n, b);
  });

  it('«por probar» pide desde qué hora se ve el arreglo; reabrir lo quita', async () => {
    const n = await enviar('prueba');
    await paso('jefa', n, 'aceptado');
    const manana = hace(-24);
    for (const arreglo of [undefined, { tipo: 'sitio' }, { tipo: 'sitio', hora: 'ayer' }, { tipo: 'sitio', hora: manana }, { tipo: 'dato', hora: hace(1) }, { tipo: 'otro', hora: hace(1) }]) {
      assert.equal((await paso('jefa', n, 'por_probar', { arreglo })).status, 400, JSON.stringify(arreglo));
    }
    assert.equal((await paso('jefa', n, 'por_probar', { arreglo: { tipo: 'dato', hora: hace(1), que: 'Río Piura' } })).status, 200);
    assert.equal((await lee('prueba', `reportes/${n}`)).arreglo.que, 'Río Piura');
    await paso('jefa', n, 'cerrado', { motivo: 'no_se_hara', porque: 'x' });
    assert.equal((await paso('jefa', n, 'aceptado')).status, 400, 'reabrir pide un porqué');
    await paso('jefa', n, 'aceptado', { porque: 'Volvió' });
    const r = await lee('jefa', `reportes/${n}`);
    assert.deepEqual([r.arreglo, r.cerradoEn, r.motivo], [null, null, null]);
  });

  it('una captura borrada no vuelve, ni si el borrado llega mientras la imagen sube', async () => {
    const borra = (n) => qa(`reportes/${n}/borra`, { quien: 'supervisa', body: { rev: 1 } });
    const sube = (n, crudo = JPEG) => qa(`reportes/${n}/imagenes/0`, { quien: 'prueba', crudo });
    const n = await enviar('prueba');
    assert.equal((await sube(n)).status, 201);
    assert.equal((await borra(n)).status, 200);
    const r = await sube(n);
    assert.equal(r.status, 410);
    assert.match((await r.json()).error, /borró/);
    const m = await enviar('prueba');
    let borrado;
    const lenta = new ReadableStream({ async pull(c) { borrado = await borra(m); c.enqueue(JPEG); c.close(); } }, { highWaterMark: 0 });
    const pedido = new Request(`${ORIGEN}/api/qa/reportes/${m}/imagenes/0`, { method: 'POST', duplex: 'half', body: lenta, headers: { Origin: ORIGEN, 'Content-Type': 'image/jpeg', 'X-Tablero-Usuario': 'prueba', Cookie: `${COOKIE}=${galletas.prueba}` } });
    assert.equal((await handle(pedido, env)).status, 410);
    assert.equal(borrado.status, 200);
    assert.deepEqual(base('SELECT reporte FROM reporte_imagenes'), []);
    assert.deepEqual(base("SELECT reporte FROM reporte_hechos WHERE que = 'captura'"), [{ reporte: n }], 'solo la que entró antes de borrar');
  });

  it('borrar el texto se lleva también la captura; lo hecho no se puede reescribir', async () => {
    const n = await enviar('prueba', { paso: 'Mi DNI es 12345678' });
    await qa(`reportes/${n}/imagenes/0`, { quien: 'prueba', crudo: JPEG });
    assert.equal((await qa(`reportes/${n}/borra`, { quien: 'supervisa', body: { rev: 1 } })).status, 200);
    assert.ok(!JSON.stringify(base('SELECT * FROM reportes')).includes('12345678'));
    assert.equal(base('SELECT COUNT(*) AS n FROM reporte_imagenes')[0].n, 0);
    assert.equal((await lee('prueba', `reportes/${n}`)).borrado, true);
    assert.throws(() => pone("UPDATE reporte_hechos SET quien = 'otro'"), /no se cambia/);
  });
});

describe('volver a probar', () => {
  const ARREGLO = '2026-12-29T12:00:00Z', ANTES = '2026-12-29T11:59:00Z', DESPUES = '2026-12-29T13:00:00Z';
  /** Uno en «por probar», enviado por `quien`. */
  async function porProbar(quien = 'prueba', arreglo = { tipo: 'sitio', hora: ARREGLO }) {
    const n = await enviar(quien);
    assert.equal((await paso('jefa', n, 'aceptado')).status, 200);
    assert.equal((await paso('jefa', n, 'por_probar', { arreglo })).status, 200);
    return n;
  }
  const vueltaDe = (n) => JSON.parse(base("SELECT detalle FROM reporte_hechos WHERE reporte = ? AND json_extract(detalle, '$.arreglo') IS NOT NULL ORDER BY h DESC LIMIT 1", n)[0]?.detalle ?? '{"arreglo":{}}').arreglo.vuelta;
  const prueba = (quien, n, mas = {}) => qa(`reportes/${n}/prueba`, { quien, body: { vuelta: vueltaDe(n), resultado: 'arreglado', publicada: DESPUES, ...mas } });
  const cierra = async (quien, n, mas = {}) => (await paso(quien, n, 'cerrado', { motivo: 'arreglado', ...mas })).status;

  it('de reportar a cerrar con dos personas: una reporta y prueba, la otra arregla y cierra', async () => {
    const n = await porProbar();
    assert.equal(await cierra('supervisa', n), 400, 'nadie probó');
    assert.equal((await (await prueba('prueba', n)).json()).vale, true);
    assert.equal(await cierra('supervisa', n), 200);
    const r = await lee('prueba', `reportes/${n}`);
    assert.deepEqual([r.estado, r.motivo], ['cerrado', 'arreglado']);
  });

  it('una prueba viendo algo anterior al arreglo se guarda, lo dice y no sirve para cerrar', async () => {
    const n = await porProbar();
    assert.equal((await (await prueba('prueba', n, { publicada: ANTES })).json()).vale, false);
    assert.equal(await cierra('supervisa', n), 400);
    assert.equal((await lee('jefa', `reportes/${n}`)).hechos.at(-1).que, 'prueba');
    assert.equal((await (await prueba('prueba', n, { publicada: ARREGLO })).json()).vale, true, 'la misma hora sí');
    assert.equal(await cierra('supervisa', n), 200);
  });

  it('el arreglo de un dato se mide con la hora del dato, no con la publicación, y se cierra sin código nuevo', async () => {
    const n = await porProbar('prueba', { tipo: 'dato', hora: ARREGLO, que: 'Río Piura' });
    assert.equal((await prueba('prueba', n)).status, 400, 'falta la hora del dato');
    assert.equal((await (await prueba('prueba', n, { dato: ANTES })).json()).vale, false);
    assert.equal((await (await prueba('prueba', n, { dato: DESPUES, publicada: ANTES })).json()).vale, true);
    assert.equal(await cierra('supervisa', n), 200);
  });

  it('la última que vale manda: «todavía pasa» impide cerrar, «no pude» no cuenta', async () => {
    const n = await porProbar();
    await prueba('prueba', n);
    await prueba('prueba2', n, { resultado: 'pasa' });
    assert.equal(await cierra('supervisa', n), 400);
    await prueba('prueba2', n, { resultado: 'pasa', publicada: ANTES });
    await prueba('prueba', n);
    await prueba('prueba2', n, { resultado: 'no_pude' });
    assert.equal(await cierra('supervisa', n), 200);
  });

  it('no cierra quien lo envió ni quien hizo la única prueba; quien administra puede, diciendo por qué', async () => {
    const suyo = await porProbar('supervisa');
    await prueba('prueba', suyo);
    assert.equal(await cierra('supervisa', suyo), 400);
    assert.equal(await cierra('supervisa', suyo, { solo: true, porque: 'x' }), 400, 'no administra');
    const n = await porProbar();
    await prueba('jefa', n);
    for (const mas of [{}, { solo: true }, { porque: 'x' }]) assert.equal(await cierra('jefa', n, mas), 400, JSON.stringify(mas));
    assert.equal(await cierra('jefa', n, { solo: true, porque: 'No hay otra persona hoy' }), 200);
    assert.equal((await lee('jefa', `reportes/${n}`)).hechos.at(-1).detalle.solo, true);
    const otro = await porProbar();
    await prueba('jefa', otro);
    await prueba('prueba', otro);
    assert.equal(await cierra('jefa', otro), 200, 'la suya no es la única');
  });

  it('volver a «en curso» o reabrir deja sin efecto las pruebas de antes', async () => {
    const n = await porProbar();
    await prueba('prueba', n);
    await paso('jefa', n, 'en_curso');
    await paso('jefa', n, 'por_probar', { arreglo: { tipo: 'sitio', hora: ARREGLO } });
    assert.equal(await cierra('supervisa', n), 400);
    await prueba('prueba', n);
    assert.equal(await cierra('supervisa', n), 200);
    await paso('jefa', n, 'aceptado', { porque: 'Volvió' });
    await paso('jefa', n, 'por_probar', { arreglo: { tipo: 'sitio', hora: ARREGLO } });
    assert.equal(await cierra('supervisa', n), 400);
  });

  it('lo que se probó antes de un arreglo nuevo no entra en su vuelta; una nota de otra persona no estorba', async () => {
    const n = await porProbar();
    const { arreglo: { vuelta } } = await lee('prueba', `reportes/${n}`);
    await paso('jefa', n, 'en_curso');
    await paso('jefa', n, 'por_probar', { arreglo: { tipo: 'sitio', hora: ARREGLO } });
    assert.equal((await prueba('prueba', n, { vuelta })).status, 409);
    assert.equal((await prueba('prueba', n, { vuelta: undefined })).status, 409);
    assert.equal(await cierra('supervisa', n), 400);
    const { arreglo, rev } = await lee('prueba', `reportes/${n}`);
    assert.equal((await qa(`reportes/${n}/nota`, { quien: 'jefa', body: { rev, nota: 'x' } })).status, 200);
    assert.equal((await prueba('prueba', n, { vuelta: arreglo.vuelta })).status, 201);
  });

  it('un «todavía pasa» que llega mientras alguien cierra lo impide', async () => {
    const n = await porProbar();
    await prueba('prueba', n);
    const { rev } = await lee('jefa', `reportes/${n}`);
    const lote = env.QA_DB.batch.bind(env.QA_DB);
    env.QA_DB.batch = async (l) => { env.QA_DB.batch = lote; await prueba('prueba2', n, { resultado: 'pasa' }); return lote(l); };
    assert.equal((await qa(`reportes/${n}/estado`, { quien: 'supervisa', body: { rev, a: 'cerrado', motivo: 'arreglado' } })).status, 409);
    assert.equal((await lee('jefa', `reportes/${n}`)).estado, 'por_probar');
  });

  it('si lo cierran mientras alguien prueba, la prueba queda en la historia y no mueve el plazo', async () => {
    const n = await porProbar();
    await paso('jefa', n, 'cerrado', { motivo: 'no_pasa', porque: 'x' });
    const antes = base('SELECT rev, cerrado_en, abierto_en FROM reportes WHERE n = ?', n);
    assert.equal((await prueba('prueba', n)).status, 201);
    assert.deepEqual(base('SELECT rev, cerrado_en, abierto_en FROM reportes WHERE n = ?', n), antes);
    assert.equal((await lee('jefa', `reportes/${n}`)).hechos.at(-1).que, 'prueba');
    assert.equal((await prueba('prueba', await enviar('prueba'))).status, 409, 'uno que nadie arregló no se prueba');
  });

  it('la cola es lo que falta que pruebe esta cuenta', async () => {
    const [a, b] = [await porProbar(), await porProbar()];
    await enviar('prueba');
    const cola = async (quien) => (await lee(quien, 'reportes?cola=1')).reportes.map((r) => r.n).sort();
    assert.deepEqual(await cola('prueba'), [a, b]);
    await prueba('prueba', a, { publicada: ANTES });
    assert.deepEqual(await cola('prueba'), [a, b], 'la que no vale no lo saca');
    await prueba('prueba', a);
    assert.deepEqual(await cola('prueba'), [b]);
    assert.deepEqual(await cola('prueba2'), [a, b]);
    assert.equal((await lee('prueba', 'conteos')).cola, 1);
  });

  it('a quien prueba no le llega de quién es otra prueba ni su nota; no se prueba sin papel ni lo que no se ve', async () => {
    const n = await porProbar();
    await prueba('prueba2', n, { nota: 'Lo vio Fulana' });
    const suyo = JSON.stringify(await lee('prueba', `reportes/${n}`));
    assert.ok(!suyo.includes('prueba2') && !suyo.includes('Fulana'), suyo);
    assert.match(JSON.stringify(await lee('prueba2', `reportes/${n}`)), /Fulana/);
    assert.equal((await prueba('jefa', n, { resultado: 'inventado' })).status, 400);
    assert.equal((await prueba('jefa', n, { publicada: hace(-24) })).status, 400, 'una hora que no llegó');
    pone("UPDATE reportes SET pantalla = 'canales' WHERE n = ?", n);
    assert.equal((await prueba('prueba', n)).status, 404);
  });

  it('sesenta pruebas al día por cuenta', async () => {
    const n = await porProbar();
    for (let i = 0; i < 60; i++) assert.equal((await prueba('prueba', n)).status, 201);
    assert.equal((await prueba('prueba', n)).status, 429);
    assert.equal((await prueba('prueba2', n)).status, 201);
  });

  it('avisa de los que se borrarán sin que nadie los cierre', async () => {
    const [a] = [await enviar('prueba'), await enviar('prueba')];
    pone('UPDATE reportes SET abierto_en = ? WHERE n = ?', hace(24 * 151), a);
    assert.equal((await lee('supervisa', 'conteos')).porVencer, 1);
    assert.equal((await lee('prueba', 'conteos')).porVencer, null);
  });
});

describe('listas y descargas', () => {
  it('primero lo que puede hacer daño, al final lo repetido y lo que trae enlaces', async () => {
    const enlaces = await enviar('prueba', { paso: 'https://a.example y www.b.example' });
    const uno = await enviar('prueba', { titulo: 'Igual' }), igual = await enviar('prueba2', { titulo: '  IGUAL ' });
    const dano = await enviar('prueba', { gravedad: 'dano' }), ultimo = await enviar('prueba');
    assert.deepEqual((await lee('jefa', 'reportes')).reportes.map((r) => r.n), [dano, ultimo, uno, igual, enlaces]);
  });

  it('filtra por estado y por texto, y sigue de a 50', async () => {
    const n = await enviar('prueba', { titulo: 'Dice "50%" en Ñaña' });
    assert.deepEqual(await numeros('jefa', `?q=${encodeURIComponent('"50%"')}`), [n]);
    assert.deepEqual(await numeros('jefa', '?estado=cerrado'), []);
    assert.deepEqual(await numeros('jefa', '?estado=inventado'), []);
    for (let i = 0; i < 50; i++) { await enviar('prueba'); pone('DELETE FROM topes'); }
    const p1 = await lee('jefa', 'reportes'), p2 = await lee('jefa', `reportes?desde=${p1.sigue}`);
    assert.deepEqual([p1.reportes.length, p1.sigue, p2.reportes.length, p2.sigue], [50, 50, 1, null]);
  });

  it('el CSV no trae fórmulas ni capturas, y queda anotado quién lo bajó', async () => {
    await enviar(null, { titulo: '=HYPERLINK("http://x")', paso: '+1', esperado: '@a' });
    const r = await qa('descargar?forma=csv', { quien: 'supervisa' }), t = await r.text();
    assert.match(r.headers.get('Content-Disposition'), /attachment; filename="reportes.csv"/);
    assert.ok(t.includes(`"'=HYPERLINK(""http://x"")"`) && t.includes("'+1") && t.includes("'@a"), t);
    assert.equal((await qa('descargar?forma=exe', { quien: 'supervisa' })).status, 400);
    assert.deepEqual(base("SELECT quien, detalle FROM reporte_hechos WHERE que = 'descarga'"), [{ quien: 'supervisa', detalle: '{"forma":"csv","cuantos":1}' }]);
  });
});

describe('correos', () => {
  const claves = () => base('SELECT clave FROM avisos ORDER BY clave').map((x) => x.clave);
  const envejece = (n, horas) => pone('UPDATE reportes SET recibido = ?, abierto_en = ? WHERE n = ?', hace(horas), hace(horas), n);
  const manda = async (quien, extra) => (await (await qa('reportes', { quien, body: nuevo({ gravedad: 'dano', titulo: 'TITULO SECRETO' }), ...extra })).json());

  it('uno que puede hacer daño avisa enseguida a cada dirección, sin nada de lo que escribió', async () => {
    assert.equal((await manda('prueba')).aviso, true);
    assert.deepEqual(correos.map((c) => [c.to, c.tipo]), [['uno@prueba.example', 'reporte-dano'], ['dos@prueba.example', 'reporte-dano']]);
    const html = Buffer.from(correos[0].html_b64, 'base64').toString();
    assert.ok(html.includes(`${ORIGEN}/admin/reportes.html`) && !html.includes('SECRETO'));
    await enviar('prueba');
    assert.equal(correos.length, 2, 'los demás no mandan correo');
  });

  it('si el correo falla el reporte queda, se dice que no salió y la vuelta de cada hora lo reintenta', async () => {
    falla = true;
    const r = await manda('prueba');
    assert.equal(r.aviso, false);
    falla = false;
    await alaHora(env);
    assert.equal(correos.length, 0, 'recién se intentó');
    pone('UPDATE avisos SET tomado = ?', hace(1));
    await alaHora(env);
    await alaHora(env);
    assert.equal(correos.length, 2, 'una sola vez, a dos direcciones');
  });

  it('sin direcciones lo dice, y no gasta los intentos', async () => {
    env.QA_AVISOS = '';
    assert.equal((await manda('prueba')).aviso, false);
    assert.equal(base('SELECT intentos FROM avisos')[0].intentos, 0);
  });

  it('si nadie lo mueve de «nuevo», otra vez a las 4 y a las 8 horas, y nunca una cuarta', async () => {
    const { n } = await manda('prueba');
    for (const [horas, esperados] of [[3.9, 1], [4.1, 2], [4.2, 2], [8.1, 3], [30, 3]]) {
      envejece(n, horas);
      await alaHora(env);
      assert.equal(claves().filter((c) => c.startsWith(`dano:${n}:`)).length, esperados, `${horas} h`);
    }
    const { n: movido } = await manda('prueba');
    await paso('jefa', movido, 'aceptado');
    envejece(movido, 5);
    await alaHora(env);
    assert.equal(claves().filter((c) => c.startsWith(`dano:${movido}:`)).length, 1);
  });

  it('cincuenta graves del público más viejos no tapan el segundo aviso de una cuenta', async () => {
    const { n } = await manda('prueba');
    envejece(n, 5);
    for (let i = 0; i < 50; i++) pone("INSERT INTO reportes (n, id, rev, recibido, abierto_en, estado, dudoso, categoria, gravedad, cuerpo, huella) VALUES (?, ?, 1, ?, ?, 'nuevo', 0, 'dato', 'dano', '{}', ?)", -1 - i, uuid(9000 + i), hace(6), hace(6), `h${i}`);
    await alaHora(env);
    assert.ok(claves().includes(`dano:${n}:1`));
  });

  it('un reporte olvidado no vuelve a pedir correo cuando sus avisos ya se borraron', async () => {
    const { n } = await manda('prueba');
    pone('DELETE FROM avisos');
    envejece(n, 24 * 31);
    await alaHora(env);
    assert.deepEqual(claves(), []);
  });

  it('los correos pendientes salen a la vez: uno lento no hace esperar a los demás', async () => {
    env.QA_AVISOS = 'uno@prueba.example';
    falla = true;
    for (let i = 0; i < 3; i++) await manda('prueba');
    pone('UPDATE avisos SET tomado = NULL');
    let abiertos = 0, suelta;
    const todos = new Promise((ok) => { suelta = ok; });
    globalThis.fetch = async () => {
      if (++abiertos === 3) suelta();
      const juntos = await Promise.race([todos.then(() => true), new Promise((ok) => { setTimeout(ok, 500, false); })]);
      return new Response(juntos ? '{"ok":true}' : 'no', { status: juntos ? 202 : 500 });
    };
    await alaHora(env);
    assert.equal(base('SELECT COUNT(*) AS c FROM avisos WHERE enviado IS NOT NULL')[0].c, 3);
  });

  it('los del público: uno por hora y seis al día, y no gastan los de las cuentas', async () => {
    assert.equal((await manda(null, { ip: '10.0.0.1' })).aviso, true);
    assert.equal((await manda(null, { ip: '10.0.0.2' })).aviso, 'despues', 'ese correo salió antes que este reporte');
    assert.equal(claves().length, 1);
    const hoy = new Date().toISOString().slice(0, 10);
    pone('DELETE FROM avisos');
    for (let i = 0; i < 6; i++) pone("INSERT INTO avisos (clave, tipo, pedido, enviado) VALUES (?, 'reporte-dano', ?, ?)", `dano-publico:antes${i}`, `${hoy}T00:00:0${i}Z`, `${hoy}T00:00:0${i}Z`);
    assert.equal((await manda(null, { ip: '10.0.0.3' })).aviso, 'manana');
    await alaHora(env);
    assert.equal(claves().length, 6);
    assert.equal((await manda('prueba')).aviso, true);
  });

  it('uno del público sin mirar en 24 horas: un correo al día', async () => {
    const n = await enviar(null);
    envejece(n, 23);
    await alaHora(env);
    assert.deepEqual(claves(), []);
    envejece(n, 25);
    await alaHora(env);
    await alaHora(env);
    assert.deepEqual(claves(), [`espera:${new Date().toISOString().slice(0, 10)}`]);
    assert.deepEqual(correos.map((c) => c.tipo), ['reporte-espera', 'reporte-espera']);
  });

  it('el robot de cada hora del tablero mueve todo esto, y si falla igual guarda lo suyo', async () => {
    const n = await enviar(null);
    envejece(n, 25);
    const doc = () => ({ ...ejemplo('externo'), generadoEn: hace(0), demo: true });
    assert.equal((await ingestar(env, 'externo', doc())).ok, true);
    assert.equal(correos.length, 2);
    env.QA_DB = { prepare() { throw new Error('caída'); }, batch() { throw new Error('caída'); } };
    assert.equal((await ingestar(env, 'externo', { ...doc(), generadoEn: hace(-0.001) })).ok, true);
  });
});

describe('borrar por antigüedad', () => {
  const DIA = 24;
  async function conEdad({ cerrado = null, abierto }) {
    const n = await enviar('prueba');
    pone('DELETE FROM topes');
    pone('INSERT INTO reporte_imagenes VALUES (?, 0, ?, 8, ?)', n, 'image/jpeg', JPEG);
    pone('UPDATE reportes SET abierto_en = ?, cerrado_en = ?, estado = ? WHERE n = ?', hace(abierto * DIA), cerrado === null ? null : hace(cerrado * DIA), cerrado === null ? 'aceptado' : 'cerrado', n);
    return n;
  }
  // [días desde que se abrió, días desde el cierre o null, ¿queda la captura?, ¿queda el texto?]
  const CASOS = [[29, null, 1, 1], [31, null, 0, 1], [179, null, 0, 1], [181, null, 0, 0], [40, 6, 1, 1], [40, 8, 0, 1], [300, 89, 0, 1], [300, 91, 0, 0]];

  it('capturas a los 7 días del cierre y texto a los 90; si nadie lo cierra, a los 30 y 180', async () => {
    const hechos = [];
    for (const [abierto, cerrado, captura, texto] of CASOS) hechos.push([await conEdad({ abierto, cerrado }), captura, texto, `${abierto}/${cerrado}`]);
    await alaHora(env);
    for (const [n, captura, texto, que] of hechos) {
      assert.equal(base('SELECT COUNT(*) AS n FROM reporte_imagenes WHERE reporte = ?', n)[0].n, captura, `captura ${que}`);
      assert.equal(base('SELECT COUNT(*) AS n FROM reportes WHERE n = ?', n)[0].n, texto, `texto ${que}`);
    }
  });

  it('una nota no alarga el plazo; reabrir sí lo empieza de nuevo', async () => {
    const n = await conEdad({ abierto: 100, cerrado: 91 });
    const { rev } = await lee('jefa', `reportes/${n}`);
    await qa(`reportes/${n}/nota`, { quien: 'jefa', body: { rev, nota: 'x' } });
    const otro = await conEdad({ abierto: 300, cerrado: 80 });
    await paso('jefa', otro, 'aceptado', { porque: 'Volvió' });
    await alaHora(env);
    assert.deepEqual(base('SELECT n FROM reportes'), [{ n: otro }]);
    assert.equal(base('SELECT COUNT(*) AS n FROM reporte_hechos WHERE reporte = ?', n)[0].n, 0);
  });
});
