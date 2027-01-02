// Los totales del frente interno que se escriben directamente: lo que se guarda, quién lo recibe y cómo se ve. Todas las cifras son inventadas.
import assert from 'node:assert/strict';
import { beforeEach, describe, it, mock } from 'node:test';

import { DIA, HORA } from '../../../public/assets/js/tablero/tiempo.js';
import { enTandas, fallasDe, horaDe, leerVarios, opcionesDe, registroDe } from '../../../public/admin/tablero-indicadores-datos.js';
import { sinInventado } from '../../../public/assets/js/tablero/afuera.js';
import { aceptar, consultor, vacio } from '../../../public/assets/js/tablero/consulta.js';
import { cambioDe, conDirectos, tablaDirectos } from '../../../public/assets/js/tablero/directos.js';
import { adentro } from '../../../public/assets/js/tablero/modelo1.js';
import { pantalla1 } from '../../../public/assets/js/tablero/pantalla1.js';
import { suyos } from '../../../public/assets/js/tablero/acceso.js';
import { ejemplo, entorno, entrar, filas, guardar, hace, lote, pedir } from './tablero_ayuda.mjs';
import { deDocs } from './tablero_vista.mjs';

const ID = 'indicador:locales-cerrados', CLAVE = 'locales-cerrados';
const minuto = (iso) => iso.replace(/\d\dZ$/, '00Z');
const uno = (cambios = {}) => ({ tema: 'infraestructura', nombre: 'Locales cerrados', valor: 41, unidad: null, sentido: 'peor', comentario: null, visible: true, nota: '', corte: hace(0), ...cambios });

let env, admin;
const pon = (cambios, rev = 0, { cookie = admin, clave = CLAVE, demo = false } = {}) => guardar(env, cookie, 'indicador', uno(cambios), rev, { clave, demo });
const estado = async (cookie, headers) => pedir(env, 'estado', { cookie, headers });
const llega = async (cookie) => (await (await estado(cookie)).json()).indicadores;
const valores = (x) => x.serie.map((p) => p.valor);
beforeEach(async () => { env = await entorno(); admin = await entrar(env, 'admin'); });

describe('guardar un total', () => {
  it('en demostración se guarda como verdad, y como ejemplo no se admite', async () => {
    assert.equal((await pon({}, 0, { demo: true })).status, 409);
    assert.equal(filas(env, 'SELECT COUNT(*) AS n FROM registros')[0].n, 0);
    assert.equal((await pon()).status, 201);
    assert.deepEqual(filas(env, 'SELECT demo, id, rev FROM vigentes'), [{ demo: 0, id: ID, rev: 1 }]);
    const { interno, indicadores } = await (await estado(await entrar(env, 'lectura'))).json();
    assert.equal(interno.demo, true);
    assert.ok(!interno.registros.some((r) => r.tipo === 'indicador'));
    assert.equal(indicadores.indicadores[0].valor, 41);
  });

  it('un valor pasado que faltaba entra en su lugar y no cambia el último', async () => {
    const lee = await entrar(env, 'lectura');
    await pon({ valor: 41, corte: hace(1) });
    const r = await pon({ valor: 17, corte: hace(50), comentario: 'Faltaba' }, 1);
    assert.equal(r.status, 201);
    const [x] = (await llega(lee)).indicadores;
    assert.deepEqual([x.valor, x.corte, x.comentario], [41, minuto(hace(1)), null]);
    assert.deepEqual(x.serie.map((p) => [p.valor, p.comentario]), [[17, 'Faltaba'], [41, null]]);
  });

  it('el mismo número a otra hora es otro valor; a la misma hora corrige; sin número lo quita', async () => {
    const lee = await entrar(env, 'lectura'), antes = hace(30), despues = hace(2);
    await pon({ valor: 41, corte: antes });
    await pon({ valor: 41, corte: despues }, 1);
    assert.deepEqual(valores((await llega(lee)).indicadores[0]), [41, 41]);
    await pon({ valor: 43, corte: despues }, 2);
    assert.deepEqual(valores((await llega(lee)).indicadores[0]), [41, 43]);
    await pon({ valor: null, corte: despues }, 3);
    const [x] = (await llega(lee)).indicadores;
    assert.deepEqual([x.valor, x.corte, valores(x)], [41, minuto(antes), [41]]);
  });

  it('lo corregido con una hora de pocos minutos antes no vuelve a salir al día siguiente', async () => {
    const lee = await entrar(env, 'lectura');
    await pon({ valor: 50, corte: hace(24) });
    await pon({ valor: 40, corte: hace(24 + 3 / 60) }, 1);
    assert.deepEqual(valores((await llega(lee)).indicadores[0]), [40]);
    await pon({ valor: 44, corte: hace(0) }, 2);
    assert.deepEqual(valores((await llega(lee)).indicadores[0]), [40, 44]);
  });

  it('el último valor sigue vigente un año después', async () => {
    await pon({ valor: 41 });
    mock.timers.enable({ apis: ['Date'], now: Date.now() + 365 * DIA });
    try {
      assert.equal((await llega(await entrar(env, 'lectura'))).indicadores[0].valor, 41);
    } finally { mock.timers.reset(); }
  });

  it('no pisa lo que otra persona guardó, ni admite una fecha futura o una nota', async () => {
    await pon();
    assert.equal((await pon({ valor: 5 }, 0)).status, 409);
    assert.equal((await pon({ corte: hace(-3) }, 1)).status, 400);
    assert.equal((await pon({ nota: 'escondida' }, 1)).status, 400);
    assert.equal(filas(env, 'SELECT COUNT(*) AS n FROM registros')[0].n, 1);
  });

  it('un valor nuevo cambia la etiqueta de la respuesta: nadie se queda con el anterior', async () => {
    const lee = await entrar(env, 'lectura');
    await pon({ corte: hace(2) });
    const etag = (await estado(lee)).headers.get('ETag');
    assert.equal((await estado(lee, { 'If-None-Match': etag })).status, 304);
    await pon({ valor: 42 }, 1);
    assert.equal((await estado(lee, { 'If-None-Match': etag })).status, 200);
  });

  // Las horas van puestas a mano (UTC; Lima es UTC−5) y directo en la base: la consola no deja escribir muchas a la vez.
  async function conHistoria(cortes) {
    await pon({ valor: 0, corte: cortes[0] });
    const { cuerpo, autor } = filas(env, 'SELECT cuerpo, autor FROM registros')[0], base = JSON.parse(cuerpo);
    const lleva = (valor) => JSON.stringify({ ...base, valor });
    cortes.slice(1).forEach((corte, i) => env.TABLERO_DB.sqlite.prepare(`INSERT INTO registros (demo, tipo, id, rev, corte, autor, confirmaciones, cuerpo, guardado_en)
      VALUES (0, 'indicador', ?, ?, ?, ?, 0, ?, 'x')`).run(ID, i + 2, corte, autor, lleva(i + 1)));
    env.TABLERO_DB.sqlite.prepare('UPDATE vigentes SET rev = ?, corte = ?, cuerpo = ?').run(cortes.length, cortes.at(-1), lleva(cortes.length - 1));
    return (await llega(await entrar(env, 'lectura'))).indicadores[0];
  }
  const DIAS = Array.from({ length: 15 }, (_, d) => `2026-12-${String(d + 10).padStart(2, '0')}`);

  it('con cinco valores al día durante dos semanas se compara con la semana anterior, a la misma hora', async () => {
    // 10 al 24 de diciembre, a las 8, 10, 12, 14 y 16 h de Lima; el último día, solo hasta las 12: 14 × 5 + 3 valores, del 0 al 72.
    const x = await conHistoria(DIAS.flatMap((d, i) => ['13', '15', '17', '19', '21'].slice(0, i === 14 ? 3 : 5).map((h) => `${d}T${h}:00:00Z`)));
    assert.equal(x.valor, 72);
    assert.equal(cambioDe(x, '2026-12-24T17:30:00Z').contra, 'vs semana anterior');
    // El 17 a las 12 h es el día 7, tercer valor: 7 × 5 + 2 = 37. El último de ese día, el 39, es de menos de una semana antes.
    assert.ok(valores(x).includes(37));
    assert.equal(cambioDe(x, '2026-12-24T17:30:00Z').texto, '+95 %'); // (72 − 37) / 37
    assert.deepEqual(valores(x).slice(-8), [65, 66, 67, 68, 69, 70, 71, 72]);
    assert.deepEqual(valores(x).slice(0, 7), [4, 9, 14, 19, 24, 29, 34]);
  });

  it('con ocho al día también, y nunca se abren más de 30', async () => {
    const x = await conHistoria(DIAS.flatMap((d) => Array.from({ length: 8 }, (_, h) => `${d}T${13 + h}:00:00Z`)));
    assert.equal(x.valor, 119);
    assert.ok(valores(x).includes(119 - 7 * 8));
    assert.equal(x.serie.length, 8 + 14); // los 8 de hoy y el último de cada uno de los otros 14 días, que incluye el de hace una semana
    assert.ok(x.serie.length <= 30);
  });

  it('de un valor al día se leen los últimos 30', async () => {
    const x = await conHistoria(Array.from({ length: 33 }, (_, d) => new Date(Date.UTC(2026, 10, 20 + d, 15)).toISOString().replace('.000', '')));
    assert.deepEqual([x.valor, x.serie.length, x.serie[0].valor], [32, 30, 3]);
  });

  it('un valor corregido minutos antes no vuelve a salir como el último de su día', async () => {
    const x = await conHistoria(['2026-12-10T15:03:00Z', '2026-12-10T15:00:00Z', ...DIAS.slice(1).map((d) => `${d}T15:00:00Z`)]);
    assert.deepEqual(valores(x).slice(0, 2), [1, 2]);
  });
});

describe('quién los recibe', () => {
  /** Una cuenta con esas pantallas, hecha por la consola. */
  async function cuenta(usuario, cambios) {
    const cuerpo = { nombre: 'Persona de Prueba', correo: `${usuario}@prueba.example`, roles: [], pantallas: ['amanecio'], interno: true, desde: null, vence: null, ...cambios };
    const r = await pedir(env, 'cuentas', { method: 'POST', cookie: admin, body: { accion: 'crear', usuario, expectedRev: 0, cuenta: cuerpo } });
    const { invitacion } = await r.json();
    const { clave } = await (await pedir(env, 'invitacion', { method: 'POST', body: { token: invitacion.enlace.split('#')[1], crear: true } })).json();
    return entrar(env, usuario, clave);
  }
  const RUTAS = ['registros?tipo=indicador', 'exportar?tipo=indicador', `historial?id=${ID}`];
  const SECRETO = /Locales cerrados|locales-cerrados|987654/;
  beforeEach(async () => { await pon({ valor: 987654, comentario: 'Locales cerrados de prueba' }); });

  it('sin cuenta, ninguna ruta los da ni los guarda', async () => {
    for (const ruta of ['estado', 'ayer', ...RUTAS]) assert.equal((await pedir(env, ruta)).status, 401, ruta);
    assert.equal((await pon({}, 1, { cookie: undefined })).status, 201); // `undefined` toma la de admin: prueba que el pedido estaba bien armado
    assert.equal((await guardar(env, undefined, 'indicador', uno({ corte: hace(0) }), 2, { clave: CLAVE, demo: false })).status, 401);
    for (const ruta of ['publico', 'salud', 'tormentas', 'radar']) assert.doesNotMatch(await (await pedir(env, ruta)).text(), SECRETO, ruta);
  });

  it('una cuenta sin el frente interno, o con solo «Lo que viene», no recibe nada', async () => {
    for (const [usuario, cambios] of [['afuera', { interno: false }], ['viene', { pantallas: ['viene'] }]]) {
      const cookie = await cuenta(usuario, cambios), r = await estado(cookie), texto = await r.text();
      assert.equal(r.status, 200);
      assert.equal(JSON.parse(texto).indicadores, null, usuario);
      assert.doesNotMatch(texto, SECRETO, usuario);
      for (const ruta of RUTAS) { const x = await pedir(env, ruta, { cookie }); assert.equal(x.status, 403, `${usuario} ${ruta}`); assert.doesNotMatch(await x.text(), SECRETO); }
      assert.equal((await pon({}, 1, { cookie })).status, 403, usuario);
      assert.doesNotMatch(await (await pedir(env, 'ayer', { cookie })).text(), SECRETO, usuario);
    }
    assert.equal((await llega(await cuenta('dentro', {}))).indicadores[0].valor, 987654);
  });

  it('las cuentas que cargan otra cosa no los leen ni los escriben', async () => {
    for (const rol of ['canales', 'mantenimiento', 'personas', 'seguridad', 'gestion_riesgo', 'externo', 'pedir_datos']) {
      const cookie = await entrar(env, rol);
      for (const ruta of RUTAS) assert.equal((await pedir(env, ruta, { cookie })).status, 403, `${rol} ${ruta}`);
      assert.equal((await pon({}, 1, { cookie })).status, 403, rol);
    }
  });

  it('la pantalla no dice quién lo escribió, y uno quitado del tablero no llega', async () => {
    const lee = await entrar(env, 'lectura');
    assert.doesNotMatch(JSON.stringify(await llega(lee)), /autor|"admin"/);
    await pon({ visible: false, valor: 987654 }, 1);
    assert.deepEqual((await llega(lee)).indicadores, []);
  });
});

// --- La página --------------------------------------------------------------------------------------------------------------

const AHORA = Date.parse('2027-01-04T15:00:00Z');
const antes = (dias) => new Date(AHORA - dias * DIA).toISOString().replace('.000', '');
const punto = (dias, valor, comentario = null) => ({ corte: antes(dias), valor, comentario });
const conSerie = (serie, mas = {}) => ({ id: ID, tema: 'infraestructura', nombre: 'Locales cerrados', unidad: null, sentido: 'peor', ...serie.at(-1), serie, ...mas });
const DOC = (...indicadores) => ({ schema: 'tablero-indicadores/1', generadoEn: antes(0), indicadores });
const plano = (x) => x.toString().replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').replace(/ ([.,)])/g, '$1');

describe('lo que se ve', () => {
  const cambio = (serie, mas) => { const c = cambioDe(conSerie(serie, mas), AHORA); return c && [c.flecha, c.texto, c.contra, c.tono]; };

  it('el cambio dice contra qué se compara', () => {
    assert.deepEqual(cambio([punto(8, 40), punto(1, 50), punto(0, 60)]), ['▲', '+50 %', 'vs semana anterior', 'peor']);
    assert.deepEqual(cambio([punto(3, 40), punto(0, 30)]), ['▼', '−25 %', 'vs 1 ene', 'mejor']);
    assert.deepEqual(cambio([punto(20, 40), punto(0, 30)]), ['▼', '−25 %', 'vs 15 dic 2026', 'mejor']);
    assert.deepEqual(cambio([punto(7, 0), punto(0, 5)]), ['▲', 'De 0 a 5', 'vs semana anterior', 'peor']);
    assert.deepEqual(cambio([punto(7, 5), punto(0, 5)]), ['=', 'Igual', 'vs semana anterior', '']);
    assert.deepEqual(cambio([punto(7, 4), punto(0, 5)], { sentido: 'mejor' }), ['▲', '+25 %', 'vs semana anterior', 'mejor']);
    assert.equal(cambio([punto(0, 5)]), null);
  });

  const interno = { ...ejemplo('interno'), demo: true }, externo = { ...ejemplo('externo'), demo: false };
  const docsCon = (...x) => sinInventado({ externo, interno, indicadores: DOC(...x) });
  const pinta = (docs) => plano(pantalla1({ ...deDocs(docs, AHORA), bloques: conDirectos(adentro(docs.interno, AHORA), docs.indicadores) }, AHORA));

  it('junto a lo de verdad no queda nada inventado: ni registros, ni vencidos, ni su rótulo', () => {
    assert.ok(interno.registros.length > 5);
    const docs = docsCon(conSerie([punto(0, 41)]));
    assert.deepEqual([docs.interno.demo, docs.interno.registros, docs.interno.faltantes], [false, [], []]);
    const de = (x) => sinInventado(x).interno;
    assert.equal(de({ externo, interno, indicadores: null }), interno, 'sin los indicadores de verdad queda como estaba');
    assert.equal(de({ externo: { ...externo, demo: true }, interno, indicadores: DOC() }), interno, 'si todo es una muestra, se queda');
    assert.equal(de({ externo, interno: { ...interno, demo: false }, indicadores: DOC() }).registros, interno.registros, 'lo interno de verdad no se toca');
  });

  it('cada indicador sale con su número, su fecha, su cambio y su comentario, y los temas vacíos en una línea', () => {
    const texto = pinta(docsCon(conSerie([punto(8, 40), punto(2, 60, 'Dos en <Piura>')]), conSerie([punto(0, 0)], { id: 'indicador:x', nombre: 'Agencias en remoto', tema: 'continuidad' })));
    assert.match(texto, /Infraestructura 2 ene 60 Locales cerrados ▲ \+50 % \(vs 27 dic 2026\) Dos en &lt;Piura&gt;/);
    assert.match(texto, /Agencias 10:00 0 Agencias en remoto/);
    assert.match(texto, /Sin datos todavía: Salud del personal, Equipo de seguridad, Entorno\./);
  });

  it('un valor de hace un año sigue a la vista, con su año', () => {
    const texto = pinta(docsCon(conSerie([punto(400, 41)])));
    assert.match(texto, /41 Locales cerrados/);
    assert.doesNotMatch(texto, /vencido/i);
    assert.match(plano(tablaDirectos([conSerie([punto(400, 41)])], AHORA)), /30 nov 2025, 10:00 41/);
  });

  it('sin ningún indicador, los bloques dicen que no hay dato', () => {
    const texto = pinta(docsCon());
    assert.equal(texto.match(/Sin dato Nadie registró este bloque/g).length, 5);
  });
});

describe('la memoria de la página', () => {
  it('un documento de otra versión no se interpreta, y quien no tiene lo interno no lo conserva', () => {
    const doc = DOC(conSerie([punto(0, 41)]));
    assert.equal(aceptar(vacio(), { indicadores: doc }).docs.indicadores.indicadores[0].valor, 41);
    assert.deepEqual(aceptar(vacio(), { indicadores: { ...doc, schema: 'tablero-indicadores/9' } }).raros, ['indicadores']);
    const TODAS = ['amanecio', 'viene', 'detalle', 'indicadores'];
    assert.equal(suyos({ indicadores: doc }, { pantallas: TODAS, interno: false }).indicadores, null);
    assert.equal(suyos({ indicadores: doc }, { pantallas: TODAS, interno: true }).indicadores, doc);
  });

  it('al vencer la sesión se borran, aunque sea lo único interno que había', async () => {
    let visto = null, codigo = 200;
    const c = consultor({ pide: async () => new Response(JSON.stringify({ indicadores: DOC(conSerie([punto(0, 41)])) }), { status: codigo }), visible: () => true, avisa: (e) => { visto = e; } });
    await c.consulta();
    assert.equal(visto.docs.indicadores.indicadores.length, 1);
    codigo = 401;
    await c.consulta();
    assert.equal(visto.docs.indicadores, null);
  });

  it('sin red también se borran a la hora en que vence la sesión', async () => {
    let t = AHORA, visto = null, cae = false;
    const c = consultor({ pide: async () => { if (cae) throw new TypeError('sin red'); return new Response(JSON.stringify({ indicadores: DOC(conSerie([punto(0, 41)])) })); }, visible: () => true, avisa: (e) => { visto = e; }, ahora: () => t, expira: () => AHORA + HORA });
    await c.consulta();
    cae = true; t += 2 * HORA;
    await c.consulta();
    assert.equal(visto.docs.indicadores, null);
  });
});

// --- La consola -------------------------------------------------------------------------------------------------------------

describe('lo que arma la consola', () => {
  const guardado = { tipo: 'indicador', id: ID, rev: 3, ...uno({ nombre: 'Locales cerrados', sentido: 'mejor', corte: antes(1) }) };
  it('la séptima columna dice si subir empeora o mejora; vacía, queda como estaba', () => {
    const filas = leerVarios('Entorno; Uno más; 1\nEntorno; Dos más; 1; ; ; ; Mejora\nEntorno; Tres más; 1; ; ; ; neutro\nEntorno; Cuatro más; 1; ; ; ; sube', { registros: [], ahora: hace(0), claveNueva: () => 'k-prueba-123456' });
    assert.deepEqual(filas.map((f) => f.registro.sentido), ['peor', 'mejor', 'neutro', 'peor']);
    assert.deepEqual(filas.map((f) => f.fallas.map((x) => x.campo)), [[], [], [], ['sentido']]);
  });
  const lee = (texto, registros = [guardado]) => { let n = 0; return leerVarios(texto, { registros, ahora: antes(0), claveNueva: () => `nueva-${++n}` }); };

  it('cada tema ofrece los suyos, también los que aún no tienen valor', () => {
    const son = opcionesDe('infraestructura', [guardado]);
    assert.deepEqual(son.map((o) => [o.clave, Boolean(o.vigente)]).sort(), [['locales-afectados-operativos', false], ['locales-cerrados', true]]);
    assert.deepEqual(opcionesDe('equipo_seguridad', [guardado]), []);
  });

  it('sin valor no se guarda, y cero sí es un valor', () => {
    const con = (valor) => fallasDe(registroDe({ tema: 'infraestructura', nombre: 'Locales cerrados', valor, unidad: '', corte: antes(0), comentario: '' }), antes(0)).map((f) => f.campo);
    assert.deepEqual([con(''), con('0'), con('1,5'), con('muchos')], [['valor'], [], [], ['valor']]);
  });

  it('una fecha se lee en hora de Lima, y la que no existe se marca', () => {
    assert.equal(horaDe('3/1/2027 14:30', antes(0)), '2027-01-03T19:30:00Z');
    assert.equal(horaDe('2027-01-03 14:30', antes(0)), '2027-01-03T19:30:00Z');
    assert.equal(horaDe('', antes(0)), antes(0));
    assert.equal(horaDe('31/2/2027 10:00', antes(0)), '31/2/2027 10:00');
    const [f] = lee('Infraestructura; Locales cerrados; 3; ; ayer');
    assert.deepEqual(f.fallas.map((x) => x.campo), ['corte']);
  });

  it('varios pegados: reconoce los que existen, crea uno solo para dos filas iguales y señala lo que no entiende', () => {
    const son = lee('Tema; Indicador; Valor; Unidad; Fecha y hora; Comentario\ninfraestructura; locales CERRADOS; 7; ; 3/1/2027 14:30; Dos zonas\nEntorno; Vías cortadas; 2\nEntorno; vias cortadas; 3; ; 2/1/2027 08:00\nOtro tema; Algo; 1');
    assert.deepEqual(son.map((f) => f.clave), ['locales-cerrados', 'nueva-1', 'nueva-1', undefined]);
    assert.deepEqual([son[0].registro.valor, son[0].registro.comentario, son[0].registro.sentido, son[0].crea], [7, 'Dos zonas', 'mejor', false]);
    assert.deepEqual(son.map((f) => f.fallas.map((x) => x.campo)), [[], [], [], ['tema']]);
    assert.deepEqual(enTandas(son.slice(0, 3)).map((t) => t.map((f) => f.registro.valor)), [[3, 7], [2]]);
  });

  it('lo que arma para pegar, la API lo guarda', async () => {
    const son = leerVarios('Infraestructura; Locales cerrados; 7\nEntorno; Vías cortadas; 2; km', { registros: [], ahora: hace(0), claveNueva: () => 'k-prueba-123456' });
    const r = await lote(env, admin, 'indicador', son.map((f) => ({ clave: f.clave, expectedRev: 0, registro: f.registro })), { demo: false });
    assert.equal(r.status, 201, await r.clone().text());
    assert.deepEqual((await llega(await entrar(env, 'lectura'))).indicadores.map((x) => [x.nombre, x.valor, x.unidad]).sort(), [['Locales cerrados', 7, null], ['Vías cortadas', 2, 'km']]);
  });
});
