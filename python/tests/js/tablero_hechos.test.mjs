// Los hechos externos que anota el equipo, en el servidor: quién los escribe, en qué parte de la base quedan, quién los lee y qué no sale.
import assert from 'node:assert/strict';
import { beforeEach, describe, it } from 'node:test';

import { HECHOS_MAX } from '../../../functions/_lib/tablero-hechos.js';
import { conSedes, deTipo, editable, ejemplo, entorno, entrar, filas, guardar, hace, ingestar, pedir, ROLES } from './tablero_ayuda.mjs';

const TIPO = 'registro_externo';
const NOMENCLATOR = { departments: { 20: 'Piura' }, provinces: { 2001: 'Piura' }, districts: { 200101: 'Piura', 200601: 'Sullana', 140101: 'Chiclayo' } };
const conLugares = { ASSETS: { fetch: async () => new Response(JSON.stringify(NOMENCLATOR)) } };
const hecho = (x = {}) => ({ ...editable(deTipo(TIPO)[0]), inicio: hace(3), vigenteHasta: hace(-20), ...x });
const anota = (env, cookie, r, clave = 'h1', { rev = 0, demo = false } = {}) => guardar(env, cookie, TIPO, r, rev, { clave, demo });
const lee = async (env, ruta, cookie) => { const r = await pedir(env, ruta, { cookie }); return { status: r.status, etag: r.headers.get('ETag'), data: r.status === 304 ? null : await r.json() }; };

const VISTO = { hecho: 'Se vio agua en la calle', fuenteClase: 'campo', danos: null, rango: null };

/** Entra con una cuenta de la consola que ve una pantalla y nada interno. */
async function soloAfuera(env) {
  const cuenta = { nombre: 'Persona de Prueba', correo: 'afuera@prueba.example', roles: [], pantallas: ['amanecio'], interno: false, desde: null, vence: null };
  const { invitacion } = await (await pedir(env, 'cuentas', { method: 'POST', cookie: await entrar(env, 'admin'), body: { accion: 'crear', usuario: 'afuera', expectedRev: 0, cuenta } })).json();
  const { clave } = await (await pedir(env, 'invitacion', { method: 'POST', body: { token: invitacion.enlace.split('#')[1], crear: true } })).json();
  return entrar(env, 'afuera', clave);
}

describe('hechos externos de verdad en un sitio que sigue en demostración', () => {
  let env, quien, jefa;
  beforeEach(async () => {
    env = await entorno({}, { TABLERO_HECHOS: 'real', ...conLugares });
    [quien, jefa] = [await entrar(env, 'seguimiento'), await entrar(env, 'lectura')];
  });

  it('lo anotado llega a las pantallas aparte de lo interno, sin quién lo escribió ni su nota', async () => {
    const r = await anota(env, quien, hecho({ nota: 'para el equipo' }));
    assert.equal(r.status, 201);
    const { hechos, interno } = (await lee(env, 'estado', jefa)).data;
    assert.deepEqual([hechos.schema, hechos.total, hechos.hechos.length], ['tablero-hechos/1', 1, 1]);
    assert.deepEqual([hechos.hechos[0].id, hechos.hechos[0].danos.viviendasAfectadas], [`${TIPO}:h1`, 12]);
    assert.doesNotMatch(JSON.stringify(hechos), /seguimiento|para el equipo|"autor"|"nota"/);
    assert.deepEqual(interno.registros, [], 'no va dos veces');
    assert.equal(interno.demo, true, 'lo interno sigue siendo de demostración');
  });

  it('sin la decisión de quien administra el sitio, nada real entra', async () => {
    for (const valor of [undefined, '', 'si', 'Real', 'true']) {
      env.TABLERO_HECHOS = valor;
      const r = await anota(env, quien, hecho());
      assert.equal(r.status, 409, String(valor));
      assert.match((await r.json()).error, /modo demostración/);
    }
    assert.deepEqual(filas(env, 'SELECT id FROM registros'), []);
  });

  it('abrir los hechos no abre nada más: una agencia real se sigue rechazando', async () => {
    const r = await guardar(env, await entrar(env, 'gestion_riesgo'), 'sede', editable(deTipo('sede')[0]), 0, { demo: false });
    assert.equal(r.status, 409);
  });

  it('un ejemplo y un hecho de verdad con la misma clave no se tocan', async () => {
    assert.equal((await anota(env, quien, hecho({ hecho: 'Un ejemplo inventado' }), 'h1', { demo: true })).status, 201);
    assert.equal((await anota(env, quien, hecho())).status, 201);
    assert.deepEqual(filas(env, 'SELECT demo, rev FROM registros ORDER BY demo'), [{ demo: 0, rev: 1 }, { demo: 1, rev: 1 }]);
    const lista = async (mas) => (await lee(env, `registros?tipo=${TIPO}${mas}`, quien)).data;
    assert.deepEqual([(await lista('')).registros[0].hecho, (await lista('')).demo], [hecho().hecho, false]);
    assert.deepEqual([(await lista('&demo=1')).registros[0].hecho, (await lista('&demo=1')).demo], ['Un ejemplo inventado', true]);
    const { hechos, interno } = (await lee(env, 'estado', jefa)).data;
    assert.deepEqual([hechos.hechos.map((x) => x.hecho), interno.registros.map((x) => x.hecho)], [[hecho().hecho], ['Un ejemplo inventado']]);
    assert.equal((await lee(env, `historial?id=${TIPO}:h1`, quien)).data.revisiones[0].hecho, hecho().hecho);
  });

  it('solo escriben quienes tienen ese permiso, y leer lo oficial para comparar también lo pide', async () => {
    await ingestar(env, 'externo', { ...ejemplo('externo'), generadoEn: hace(0) });
    for (const rol of ROLES) {
      const c = await entrar(env, rol), puede = ['seguimiento', 'gestion_riesgo', 'externo'].includes(rol);
      assert.equal((await anota(env, c, hecho(), `de-${rol}`.replace('_', '-'))).status, puede ? 201 : 403, rol);
      assert.equal((await lee(env, 'externo', c)).status, puede ? 200 : 403, rol);
    }
    assert.equal((await pedir(env, 'externo')).status, 401);
    assert.equal((await anota(env, null, hecho())).status, 401);
  });

  it('quien solo anota lo externo no llega a nada interno: ni por estado, ni por listas, historial, CSV o mensajes de error', async () => {
    const g = await conSedes(env);
    const [sede] = deTipo('sede'), solo = await entrar(env, 'externo'), respuestas = [];
    await guardar(env, g, 'inspeccion', editable(deTipo('inspeccion')[0]), 0);
    assert.equal((await anota(env, solo, hecho())).status, 201);
    const rutas = ['estado', 'ayer', 'config', 'cuentas', ...['sede', 'inspeccion', 'medida', 'continuidad', 'salud_personal'].flatMap((t) => [`registros?tipo=${t}`, `exportar?tipo=${t}`, `historial?id=${t}:${sede.sede}`]),
      `registros?tipo=${TIPO}`, `registros?tipo=${TIPO}&demo=1`, `historial?id=${TIPO}:h1`, `exportar?tipo=${TIPO}`, 'externo', 'me'];
    for (const ruta of rutas) { const r = await pedir(env, ruta, { cookie: solo }); respuestas.push([ruta, r.status, await r.text()]); }
    respuestas.push(['choque', ...await (async (r) => [r.status, await r.text()])(await anota(env, solo, hecho({ hecho: 'Otro texto' })))]);
    respuestas.push(['sede', ...await (async (r) => [r.status, await r.text()])(await guardar(env, solo, 'sede', editable(sede), 0))]);
    assert.deepEqual(respuestas.filter(([, s]) => s === 200).map(([r]) => r), [`registros?tipo=${TIPO}`, `registros?tipo=${TIPO}&demo=1`, `historial?id=${TIPO}:h1`, `exportar?tipo=${TIPO}`, 'externo', 'me']);
    for (const [ruta, , cuerpo] of respuestas) assert.ok(!cuerpo.includes(sede.nombre) && !cuerpo.includes('DEMO-0'), ruta);
  });

  it('a una cuenta que ve las pantallas sin lo interno le llegan los hechos y nada más de adentro', async () => {
    await conSedes(env);
    await anota(env, quien, hecho());
    const { hechos, interno } = (await lee(env, 'estado', await soloAfuera(env))).data;
    assert.deepEqual([hechos.total, interno], [1, null]);
  });

  it('a las pantallas salen estos campos y ninguno más, aunque la base guarde otro', async () => {
    await anota(env, quien, hecho());
    env.TABLERO_DB.sqlite.exec("UPDATE vigentes SET cuerpo = json_set(cuerpo, '$.telefonoDelArea', 'x', '$.nota', 'reservada')");
    const [h] = (await lee(env, 'estado', jefa)).data.hechos.hechos;
    assert.deepEqual(Object.keys(h).sort(), ['ambito', 'confirmacion', 'corte', 'danos', 'detalle', 'dimension', 'enlace', 'fuente', 'fuenteClase', 'hecho', 'id', 'inicio', 'rango', 'referencia', 'situacion', 'unidad', 'valor', 'vigenteHasta']);
  });

  describe('la nota y el autor son del área que escribe', () => {
    const NOTA = 'nota reservada del área';
    let otro, propio;
    beforeEach(async () => {
      [otro, propio] = [await entrar(env, 'gestion_riesgo'), await entrar(env, 'externo')];
      await anota(env, propio, hecho({ nota: NOTA }));
    });
    const RUTAS = [`registros?tipo=${TIPO}`, `historial?id=${TIPO}:h1`, `exportar?tipo=${TIPO}`];
    for (const ruta of RUTAS) {
      it(`por ${ruta.split('?')[0]}`, async () => {
        const de = async (c) => { const r = await pedir(env, ruta, { cookie: c }); return [r.status, await r.text()]; };
        const [estado, ajeno] = await de(otro);
        assert.equal(estado, 200);
        assert.ok(ajeno.includes(hecho().hecho), 'el hecho sí se ve');
        assert.doesNotMatch(ajeno, /nota reservada|"autor":"/);
        for (const c of [propio, quien]) assert.match((await de(c))[1], /nota reservada/);
      });
    }

    it('tampoco por el choque entre dos personas ni al repetir lo guardado', async () => {
      const choque = await anota(env, otro, hecho({ hecho: 'Otra versión del hecho' }));
      const texto = await choque.text();
      assert.equal(choque.status, 409);
      assert.ok(texto.includes(hecho().hecho));
      assert.doesNotMatch(texto, /nota reservada|"autor":"/);
      const igual = await anota(env, otro, hecho({ nota: NOTA }), 'h1', { rev: 1 });
      assert.equal(igual.status, 200);
      assert.equal((await igual.json()).registro.autor, null);
    });

    it('si otra cuenta lo edita, la nota de antes queda en el historial y esa cuenta sigue sin verla', async () => {
      assert.equal((await anota(env, otro, hecho({ hecho: 'Texto corregido' }), 'h1', { rev: 1 })).status, 201);
      assert.doesNotMatch(await (await pedir(env, RUTAS[1], { cookie: otro })).text(), /nota reservada/);
      assert.match(await (await pedir(env, RUTAS[1], { cookie: quien })).text(), /nota reservada/);
    });
  });

  it('lo que vio el equipo no se guarda de verdad mientras lo interno siga en demostración; un ejemplo sí', async () => {
    for (const ruta of ['registros', 'registros/lote']) {
      const fila = { expectedRev: 0, clave: 'h1', registro: hecho(VISTO) };
      const r = await pedir(env, ruta, { method: 'POST', cookie: quien, body: { tipo: TIPO, demo: false, ...(ruta === 'registros' ? fila : { filas: [fila] }) } });
      const { fallas } = await r.json();
      assert.deepEqual([r.status, fallas.map((f) => f.campo)], [400, ['fuenteClase']], ruta);
      assert.match(fallas[0].mensaje, /sigue en demostración/);
    }
    assert.deepEqual(filas(env, 'SELECT id FROM registros'), []);
    assert.equal((await anota(env, quien, hecho(VISTO), 'h1', { demo: true })).status, 201);
    const conDanos = await anota(env, quien, hecho({ ...VISTO, danos: hecho().danos }), 'h2', { demo: true });
    assert.deepEqual((await conDanos.json()).fallas.map((f) => f.campo), ['danos']);
  });

  it('lo que vio el equipo va solo a quien ve lo interno y a quien lo escribió', async () => {
    const [propio, otro, afuera] = [await entrar(env, 'externo'), await entrar(env, 'gestion_riesgo'), await soloAfuera(env)];
    env.TABLERO_MODO = 'real';
    const visto = hecho(VISTO);
    assert.equal((await anota(env, propio, visto)).status, 201);
    const total = async (c) => (await lee(env, 'estado', c)).data.hechos;
    assert.deepEqual([(await total(jefa)).total, (await total(afuera)).total, (await total(afuera)).hechos], [1, 0, []]);
    for (const ruta of [`registros?tipo=${TIPO}`, `historial?id=${TIPO}:h1`, `exportar?tipo=${TIPO}`]) {
      const texto = async (c) => (await pedir(env, ruta, { cookie: c })).text();
      assert.doesNotMatch(await texto(otro), /agua en la calle/, ruta);
      if (ruta.startsWith('registros')) assert.deepEqual((await lee(env, ruta, otro)).data.confirmaciones, {});
      for (const c of [propio, quien]) assert.match(await texto(c), /agua en la calle/, ruta);
    }
    for (const rev of [0, 1]) {
      const r = await anota(env, otro, hecho(), 'h1', { rev });
      const { error, ...resto } = await r.json();
      assert.deepEqual([r.status, resto], [409, {}]);
      assert.match(error, /acceso a lo interno/);
    }
  });

  it('con más de 200 cambios, los que una cuenta no puede ver no salen ni cortan su historial', async () => {
    const otro = await entrar(env, 'gestion_riesgo');
    env.TABLERO_MODO = 'real';
    assert.equal((await anota(env, quien, hecho({ hecho: 'Llovió' }))).status, 201);
    const pone = (de, a, cuerpo) => env.TABLERO_DB.sqlite.prepare(`WITH RECURSIVE k(i) AS (SELECT ${de} UNION ALL SELECT i + 1 FROM k WHERE i < ${a})
      INSERT INTO registros (demo, tipo, id, rev, corte, autor, confirmaciones, cuerpo, guardado_en)
      SELECT demo, tipo, id, i, corte, autor, 0, json_patch(cuerpo, ?), guardado_en FROM registros, k WHERE rev = 1`).run(JSON.stringify(cuerpo));
    pone(2, 201, VISTO); // la 201 a la 2: una parte entera reservada, con otra detrás
    const parte = async (antes) => (await lee(env, `historial?id=${TIPO}:h1&antes=${antes}`, otro)).data;
    const [una, dos] = [await parte(0), await parte(2)];
    assert.deepEqual([una.revisiones, una.anterior.rev, una.sigue], [[], 1, 2]);
    assert.deepEqual([dos.revisiones.map((x) => x.rev), dos.anterior, dos.sigue], [[1], null, null]);
    pone(202, 202, { hecho: 'Sigue la lluvia' }); // ahora la que viene después de la última es una reservada
    const tres = await parte(0);
    assert.deepEqual([tres.revisiones.map((x) => x.rev), tres.anterior, tres.sigue], [[202], null, 3]);
    assert.doesNotMatch(JSON.stringify([una, dos, tres]), /agua en la calle/);
  });

  describe('un código de agencia no entra en ningún texto que lean las pantallas', () => {
    const { sede } = deTipo('sede')[0]; // con letras, guion y cifras
    let interna, externa;
    beforeEach(async () => {
      await conSedes(env);
      for (const codigo of ['PIURA', '0120']) env.TABLERO_DB.sqlite.exec(`INSERT INTO vigentes SELECT demo, tipo, 'sede:${codigo}', rev, corte, autor, confirmaciones, cuerpo, guardado_en FROM vigentes WHERE id = 'sede:${sede}'`);
      [interna, externa] = [quien, await entrar(env, 'externo')];
    });
    let n = 0;
    /** [estado, campos con falla, mensaje] de anotar ese cambio. */
    const prueba = async (c, x) => { n += 1; const r = await anota(env, c, hecho(x), `s${n}`), d = await r.json(); return [r.status, (d.fallas || []).map((f) => f.campo), d.fallas?.[0].mensaje]; };

    it('después de «agencia» o una palabra así, cualquier código con cifras, escrito como sea', async () => {
      const malos = ['La agencia 0120 cerró', 'Agencia Nº 0120', 'agencia N.º 0120', 'Agencia N° 0120', 'agencia Nro. 0120', 'Agencia número 0120', 'AGENCIA 0120', 'Cajero 0120 sin luz', 'sede con daños: almacén 0120',
        'Cerraron las agencias 0119, 0121 y 0500', 'la oficina AB‑01', 'la oficina AB–01', 'la agencia\u00a00120', 'la agen\u00adcia 0120', 'agencia ０１２０', 'Llovió. La agencia 0120 cerró'];
      for (const c of [interna, externa]) for (const m of malos) assert.deepEqual((await prueba(c, { detalle: m })).slice(0, 2), [400, ['detalle']], m);
      for (const [x, campo] of [[{ hecho: 'Cerró la agencia 0120' }, 'hecho'], [{ fuente: 'Agencia 0120' }, 'fuente'], [{ valor: 2, unidad: 'agencia 0120' }, 'unidad'], [{ ambito: { nivel: 'punto', codigo: 'P1', nombre: 'Agencia 0120' } }, 'ambito.nombre']]) assert.deepEqual((await prueba(externa, x)).slice(0, 2), [400, [campo]]);
    });

    it('a quien no ve lo interno se le contesta igual si el código existe o no', async () => {
      const con = async (c) => { const out = []; for (const t of [`La agencia ${c} cerró`, `Se inundó ${c}, sin luz`, `Cajero ${c}`]) out.push(await prueba(externa, { hecho: t })); return out; };
      assert.deepEqual(await con(sede), await con('DEMO-9999'));
      assert.deepEqual(await con('0120'), await con('7777'));
      assert.deepEqual(await con('PIURA'), await con('TACNA'));
    });

    it('a quien ve lo interno se le suma el catálogo, sin decir cuál es el código', async () => {
      for (const m of [`Se inundó ${sede}, sin luz`, `cerca de ${sede.toLowerCase()}.`, `cerca de ${sede.replace('-', '‑')}`, `cerca de ${sede.replace(/[A-Z0-9]/g, (x) => String.fromCodePoint(x.codePointAt(0) + 0xFEE0))}`, 'La agencia PIURA cerró']) {
        const [estado, campos, mensaje] = await prueba(interna, { detalle: m });
        assert.deepEqual([estado, campos], [400, ['detalle']], m);
        assert.ok(!mensaje.toUpperCase().includes(sede));
      }
      assert.equal((await prueba(interna, { detalle: 'Se inundó DEMO-9999' }))[0], 201);
    });

    it('lo que no nombra una agencia entra', async () => {
      const buenos = ['120 viviendas en Piura', 'La RN-1A en el km 45', 'PIURA y Sullana, 0120 casas', 'Cerró la agencia. 120 viviendas sin luz', 'Cerró la agencia y 120 viviendas quedaron sin luz', 'Cerraron 3 agencias en Piura', 'La sede del municipio, a 2 km'];
      for (const c of [interna, externa]) for (const b of buenos) assert.equal((await prueba(c, { detalle: b }))[0], 201, b);
    });
  });

  it('con hechos de verdad hay que decir si es de verdad: sin «demo» no se guarda nada', async () => {
    for (const demo of [undefined, null, 0, 'false']) {
      for (const ruta of ['registros', 'registros/lote']) {
        const fila = { expectedRev: 0, clave: 'h1', registro: hecho() };
        const body = { tipo: TIPO, demo, ...(ruta === 'registros' ? fila : { filas: [fila] }) };
        const r = await pedir(env, ruta, { method: 'POST', cookie: quien, body });
        assert.equal(r.status, 409, `${ruta} ${demo}`);
        assert.match((await r.json()).error, /demo: false/);
      }
    }
    assert.deepEqual(filas(env, 'SELECT id FROM registros'), []);
  });

  it('lo oficial va tal cual llegó, con 304 si no cambió, y null si nunca llegó', async () => {
    assert.equal((await lee(env, 'externo', quien)).data, null);
    const doc = { ...ejemplo('externo'), generadoEn: hace(0) };
    await ingestar(env, 'externo', doc);
    const { data, etag } = await lee(env, 'externo', quien);
    assert.deepEqual(data, doc);
    assert.equal((await pedir(env, 'externo', { cookie: quien, headers: { 'If-None-Match': etag } })).status, 304);
  });

  it('anular lo saca de las pantallas y no del historial; y la etiqueta cambia', async () => {
    await anota(env, quien, hecho());
    const antes = await lee(env, 'estado', jefa);
    assert.equal((await pedir(env, 'estado', { cookie: jefa, headers: { 'If-None-Match': antes.etag } })).status, 304);
    const sinMotivo = await anota(env, quien, hecho({ situacion: 'anulado' }), 'h1', { rev: 1 });
    assert.deepEqual((await sinMotivo.json()).fallas.map((f) => f.campo), ['nota']);
    assert.equal((await anota(env, quien, hecho({ situacion: 'anulado', nota: 'Era de otro año' }), 'h1', { rev: 1 })).status, 201);
    const despues = await lee(env, 'estado', jefa);
    assert.notEqual(despues.etag, antes.etag);
    assert.deepEqual([despues.data.hechos.total, despues.data.hechos.hechos], [0, []]);
    assert.deepEqual((await lee(env, `historial?id=${TIPO}:h1`, quien)).data.revisiones.map((x) => x.situacion), ['anulado', 'en_curso']);
  });

  it('un código que no existe en el INEI no entra; si la lista no carga, el hecho no se pierde', async () => {
    const en = (nivel, codigo) => hecho({ ambito: { nivel, codigo, nombre: 'X' } });
    for (const [nivel, codigo] of [['distrito', '209999'], ['provincia', '2099'], ['departamento', '26']]) {
      const r = await anota(env, quien, en(nivel, codigo));
      assert.deepEqual([r.status, (await r.json()).fallas.map((f) => f.campo)], [400, ['ambito.codigo']], codigo);
    }
    for (const [i, x] of [['departamento', '20'], ['provincia', '2001'], ['distrito', '200101'], ['nacional', 'PE'], ['estacion', 'E1']].entries()) assert.equal((await anota(env, quien, en(...x), `l${i}`)).status, 201, x.join());
    const sin = await entorno({}, { TABLERO_HECHOS: 'real', ASSETS: { fetch: async () => { throw new Error('caído'); } } });
    assert.equal((await anota(sin, await entrar(sin, 'seguimiento'), en('distrito', '209999'))).status, 201);
  });

  it('lo que no cuadra dice en qué campo y no se guarda', async () => {
    const casos = [
      [{ valor: 3, unidad: null }, 'unidad'], [{ fuenteClase: 'otra', rango: null }, 'danos'], [{ fuente: 'x'.repeat(201) }, 'fuente'], [{ valor: 1, unidad: 'x'.repeat(41) }, 'unidad'], [{ inicio: hace(-1) }, 'inicio'], [{ danos: Object.fromEntries(Object.keys(hecho().danos).map((k) => [k, null])) }, 'danos'],
      [{ rango: 3, fuenteClase: 'medio' }, 'rango'], [{ rango: 3, confirmacion: 'por_confirmar' }, 'rango'], [{ referencia: '45678912' }, 'referencia'],
      [{ detalle: 'Llamar al 987 654 321' }, 'detalle'], [{ dimension: 'otra' }, 'dimension'], [{ danos: { ...hecho().danos, fallecidos: -1 } }, 'danos.fallecidos'],
    ];
    for (const [x, campo] of casos) {
      const r = await anota(env, quien, hecho(x));
      assert.deepEqual([r.status, (await r.json()).fallas.map((f) => f.campo)], [400, [campo]], JSON.stringify(x));
    }
    assert.deepEqual(filas(env, 'SELECT id FROM registros'), []);
  });

  it('una pestaña abierta desde antes no pierde lo escrito, y lo que no dijo queda por confirmar', async () => {
    const { detalle, inicio, situacion, danos, fuenteClase, confirmacion, referencia, ...viejo } = hecho({ rango: null });
    assert.equal((await anota(env, quien, viejo)).status, 201);
    const [h] = (await lee(env, 'estado', jefa)).data.hechos.hechos;
    assert.deepEqual([h.situacion, h.confirmacion, h.fuenteClase, h.danos], ['en_curso', 'por_confirmar', 'otra', null]);
  });

  it('una pestaña abierta desde antes no borra los campos que no conoce', async () => {
    const nuevos = ['detalle', 'inicio', 'situacion', 'danos', 'fuenteClase', 'confirmacion', 'referencia'];
    const sin = (r) => Object.fromEntries(Object.entries(r).filter(([k]) => !nuevos.includes(k)));
    await anota(env, quien, hecho({ situacion: 'anulado', nota: 'Era de otro año' }));
    const r = await anota(env, quien, sin(hecho({ hecho: 'Otro texto del hecho' })), 'h1', { rev: 1 });
    assert.equal(r.status, 409);
    assert.match((await r.json()).error, /recargue la página/);
    const [queda] = (await lee(env, `registros?tipo=${TIPO}`, quien)).data.registros;
    assert.deepEqual([queda.rev, queda.situacion, queda.detalle], [1, 'anulado', hecho().detalle]);
    // Lo guardado antes de los campos nuevos sí se puede seguir editando desde esa pestaña, y repetir un envío no choca.
    const viejo = sin(hecho({ rango: null }));
    assert.equal((await anota(env, quien, viejo, 'h2')).status, 201);
    assert.equal((await anota(env, quien, viejo, 'h2')).status, 200);
    env.TABLERO_DB.sqlite.exec(`UPDATE vigentes SET cuerpo = json_remove(cuerpo, ${nuevos.map((k) => `'$.${k}'`).join()}) WHERE id = '${TIPO}:h2'`);
    assert.equal((await anota(env, quien, { ...viejo, hecho: 'Texto corregido del hecho' }, 'h2', { rev: 1 })).status, 201);
    // A medias no es de antes: falta un campo y se dice cuál.
    const { situacion, ...medias } = hecho();
    assert.deepEqual((await (await anota(env, quien, medias, 'h3')).json()).fallas.map((f) => f.campo), ['situacion']);
  });

  it('con más hechos de los que viajan, van los más nuevos y se dice cuántos hay', async () => {
    await anota(env, quien, hecho(), 'viejo');
    const { sqlite } = env.TABLERO_DB;
    const pone = sqlite.prepare(`INSERT INTO vigentes SELECT demo, tipo, '${TIPO}:n' || ?, rev, ?, autor, confirmaciones, cuerpo, guardado_en FROM vigentes WHERE id = '${TIPO}:viejo'`);
    for (let i = 0; i < HECHOS_MAX; i += 1) pone.run(i, hace(-1));
    const { hechos } = (await lee(env, 'estado', jefa)).data;
    assert.deepEqual([hechos.total, hechos.hechos.length, hechos.hechos.some((h) => h.id === `${TIPO}:viejo`)], [HECHOS_MAX + 1, HECHOS_MAX, false]);
  });

  it('lo vencido se ve dos días más y después no', async () => {
    await anota(env, quien, hecho());
    const { sqlite } = env.TABLERO_DB;
    const vence = (h) => sqlite.prepare("UPDATE vigentes SET cuerpo = json_set(cuerpo, '$.vigenteHasta', ?)").run(hace(h));
    vence(47);
    assert.equal((await lee(env, 'estado', jefa)).data.hechos.total, 1);
    vence(49);
    assert.equal((await lee(env, 'estado', jefa)).data.hechos.total, 0);
  });
});

it('con todo en datos reales, los hechos van en su pieza y no dentro de lo interno', async () => {
  const env = await entorno({}, { TABLERO_MODO: 'real', ...conLugares });
  assert.equal((await anota(env, await entrar(env, 'seguimiento'), hecho())).status, 201);
  const { hechos, interno } = (await lee(env, 'estado', await entrar(env, 'lectura'))).data;
  assert.deepEqual([hechos.total, interno.registros.length], [1, 0]);
  assert.equal((await anota(env, await entrar(env, 'seguimiento'), hecho(), 'x', { demo: true })).status, 409);
});
