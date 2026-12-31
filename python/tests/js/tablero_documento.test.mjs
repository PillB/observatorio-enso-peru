// El documento `tablero-interno/1`: vencimientos, faltantes, alcance, configuración y umbral de río.
import assert from 'node:assert/strict';
import { afterEach, beforeEach, describe, it, mock } from 'node:test';

import { borrarSaludVieja } from '../../../functions/_lib/tablero-ingesta.js';
import { validarDocumento } from '../../../functions/_lib/tablero-documento.js';
import { CONTEOS, nivelDeRio, suprimir } from '../../../public/admin/tablero-campos.js';
import { conSedes, deTipo, editable, ejemplo, entorno, entrar, filas, guardar, lote, pedir } from './tablero_ayuda.mjs';

const AHORA = '2027-01-04T12:00:00Z';
let env;
beforeEach(async () => {
  mock.timers.enable({ apis: ['Date'], now: Date.parse(AHORA) });
  env = await entorno();
});
afterEach(() => mock.timers.reset());

const interno = async () => (await (await pedir(env, 'estado', { cookie: await entrar(env, 'lectura') })).json()).interno;
const faltan = (d, tipo) => d.faltantes.filter((f) => f.tipo === tipo).map((f) => [f.ambito, f.ultimoCorte]);
const alas = (hora) => mock.timers.setTime(Date.parse(hora));

describe('lo que falta', () => {
  it('con 12 h exactas sigue vigente; con un segundo más, vencido y todavía a la vista', async () => {
    await conSedes(env);
    const c = await entrar(env, 'canales');
    await guardar(env, c, 'continuidad', editable(deTipo('continuidad')[0], AHORA));
    alas('2027-01-05T00:00:00Z');
    assert.deepEqual(faltan(await interno(), 'continuidad'), [['DEMO-02', null], ['DEMO-03', null]]);
    alas('2027-01-05T00:00:01Z');
    const d = await interno();
    assert.deepEqual(faltan(d, 'continuidad'), [['DEMO-01', AHORA], ['DEMO-02', null], ['DEMO-03', null]]);
    assert.equal(d.registros.find((r) => r.id === 'continuidad:DEMO-01').estado, 'abierta');
  });

  it('una sede inactiva no reporta ni aparece; un cajero tampoco reporta por su cuenta', async () => {
    const g = await conSedes(env);
    await guardar(env, g, 'continuidad', editable(deTipo('continuidad')[0]));
    const [uno, , tres] = deTipo('sede');
    await guardar(env, g, 'sede', { ...editable(uno), activa: false }, 1);
    await guardar(env, g, 'sede', { ...editable(tres), clase: 'cajero' }, 1);
    const d = await interno();
    assert.deepEqual(faltan(d, 'continuidad'), [['DEMO-02', null]]);
    assert.deepEqual(faltan(d, 'salud_personal'), [['20', null]]); // solo queda la sede de Sullana, en Piura
    assert.equal(d.registros.some((r) => r.id === 'continuidad:DEMO-01'), false);
    assert.equal(d.registros.some((r) => r.id === 'sede:DEMO-01'), true, 'sigue en el catálogo: DEMO-02 la nombra');
    assert.deepEqual(validarDocumento(d), []);
  });

  it('un equipo reportado cubre a su departamento, pero cada turno vence por separado', async () => {
    await conSedes(env);
    const s = await entrar(env, 'seguridad');
    const dia = editable(deTipo('equipo_seguridad')[0], AHORA);
    await guardar(env, s, 'equipo_seguridad', dia);
    alas('2027-01-04T20:00:00Z');
    await guardar(env, s, 'equipo_seguridad', { ...dia, turno: 'noche', corte: '2027-01-04T20:00:00Z' });
    alas('2027-01-05T02:00:00Z');
    assert.deepEqual(faltan(await interno(), 'equipo_seguridad'), [['14', null], ['20:brigada:dia', AHORA]]);
  });

  it('un hecho externo vencido se ve dos días más; una medida terminada, treinta', async () => {
    const s = await entrar(env, 'seguimiento');
    await conSedes(env);
    const hecho = { ...editable(deTipo('registro_externo')[0], AHORA), vigenteHasta: '2027-01-04T13:00:00Z' };
    assert.equal((await guardar(env, s, 'registro_externo', hecho, 0, { clave: 'h1' })).status, 201);
    assert.equal((await guardar(env, s, 'medida', { ...editable(deTipo('medida')[0], AHORA), estado: 'terminada' }, 0, { clave: 'm1' })).status, 201);
    const ids = async () => (await interno()).registros.map((r) => r.id).filter((x) => !x.startsWith('sede'));
    alas('2027-01-06T13:00:00Z');
    assert.deepEqual(await ids(), ['medida:m1', 'registro_externo:h1']);
    alas('2027-01-06T13:00:01Z');
    assert.deepEqual(await ids(), ['medida:m1']);
    alas('2027-02-03T12:00:01Z');
    assert.deepEqual(await ids(), []);
  });

  it('el área ve en su propia lista lo mismo que el tablero', async () => {
    await conSedes(env);
    const c = await entrar(env, 'canales');
    const r = await (await pedir(env, 'registros?tipo=continuidad', { cookie: c })).json();
    assert.deepEqual(r.faltantes, (await interno()).faltantes.filter((f) => f.tipo === 'continuidad'));
    assert.deepEqual([r.maxHoras, r.puedeEscribir, r.demo], [12, true, true]);
  });
});

describe('confirmar «sin cambios»', () => {
  const confirmar = async (c, rev, hora, extra = {}) => {
    alas(hora);
    return guardar(env, c, 'continuidad', editable(deTipo('continuidad')[0], hora), rev, extra);
  };

  it('renueva la hora; a la cuarta seguida pide revisar campo por campo, y revisarlo reinicia la cuenta', async () => {
    await conSedes(env);
    const c = await entrar(env, 'canales');
    assert.equal((await confirmar(c, 0, '2027-01-04T12:00:00Z')).status, 201);
    for (const [i, h] of ['12:10', '12:20', '12:30'].entries()) {
      const r = await confirmar(c, i + 1, `2027-01-04T${h}:00Z`);
      assert.deepEqual([r.status, (await r.json()).confirmaciones], [201, i + 1]);
    }
    const cuarta = await confirmar(c, 4, '2027-01-04T12:40:00Z');
    assert.equal(cuarta.status, 422);
    assert.deepEqual((await cuarta.json()).revisar, ['continuidad:DEMO-01']);
    assert.equal(filas(env, "SELECT MAX(rev) AS n FROM registros WHERE tipo = 'continuidad'")[0].n, 4);
    const revisada = await confirmar(c, 4, '2027-01-04T12:41:00Z', { revisado: true });
    assert.deepEqual([revisada.status, (await revisada.json()).confirmaciones], [201, 0]);
    assert.equal((await confirmar(c, 5, '2027-01-04T12:50:00Z')).status, 201);
  });

  it('en un lote, una sola fila por revisar detiene el lote', async () => {
    const g = await conSedes(env);
    const reg = (i, h) => editable(deTipo('continuidad')[i], h);
    await lote(env, g, 'continuidad', [0, 1].map((i) => ({ expectedRev: 0, registro: reg(i, AHORA) })));
    for (let n = 1; n <= 3; n += 1) {
      alas(`2027-01-04T12:0${n}:00Z`);
      await guardar(env, g, 'continuidad', reg(0, `2027-01-04T12:0${n}:00Z`), n);
    }
    const r = await lote(env, g, 'continuidad', [{ expectedRev: 4, registro: reg(0, '2027-01-04T12:03:00Z') }, { expectedRev: 1, registro: reg(1, '2027-01-04T12:03:00Z') }]);
    assert.equal(r.status, 422);
    assert.equal(filas(env, "SELECT rev FROM vigentes WHERE id = 'continuidad:DEMO-02'")[0].rev, 1);
  });
});

describe('hora del dato', () => {
  it('hasta 5 minutos adelantada se guarda con la hora del servidor; más, no', async () => {
    await conSedes(env);
    const c = await entrar(env, 'canales');
    assert.equal((await guardar(env, c, 'continuidad', editable(deTipo('continuidad')[0], '2027-01-04T12:05:01Z'))).status, 400);
    const r = await guardar(env, c, 'continuidad', editable(deTipo('continuidad')[0], '2027-01-04T12:05:00Z'));
    assert.deepEqual([r.status, (await r.json()).registro.corte], [201, AHORA]);
    assert.equal((await guardar(env, c, 'continuidad', editable(deTipo('continuidad')[0], '2027-02-30T00:00:00Z'), 1)).status, 400);
  });
});

describe('salud del personal', () => {
  /** `suprimidos` sale de los vacíos cuando hay «menos de 5», como lo arma la consola; se puede dar otra lista. */
  const salud = (cambios) => {
    const r = { ...editable(deTipo('salud_personal')[0], AHORA), ...cambios };
    return { ...r, suprimidos: cambios.suprimidos ?? (r.suprimido ? CONTEOS.filter((k) => r[k] === null) : []) };
  };

  it('un conteo de 1 a 4 no llega a ninguna tabla, ni a la auditoría, ni vuelve en el error', async () => {
    const p = await entrar(env, 'personas');
    for (const n of [1, 4]) {
      const r = await guardar(env, p, 'salud_personal', salud({ internados: n, dotacion: 7777 }));
      assert.equal(r.status, 400);
      const { fallas } = await r.json();
      assert.deepEqual(fallas.map((f) => f.campo), ['internados']);
    }
    const dichos = ['registros', 'registros_salud', 'vigentes', 'auditoria'].flatMap((t) => filas(env, `SELECT * FROM ${t}`));
    assert.doesNotMatch(JSON.stringify(dichos), /7777|internados/);
    assert.equal((await guardar(env, p, 'salud_personal', salud({ enfermos: 5, internados: 0, criticos: 0, suprimido: false }))).status, 201, 'cinco y cero sí');
  });

  it('cada total, uno por uno: 1, 4 y uno más que la dotación se rechazan nombrando el campo', async () => {
    const p = await entrar(env, 'personas');
    const cero = { dotacion: 100, enfermos: 0, internados: 0, criticos: 0, ausentes: 0, viviendasAfectadas: 0, suprimido: false };
    for (const campo of ['enfermos', 'internados', 'criticos', 'ausentes', 'viviendasAfectadas']) {
      for (const n of [1, 4, 101]) {
        const r = await guardar(env, p, 'salud_personal', salud({ ...cero, [campo]: n }));
        assert.deepEqual([r.status, [...new Set((await r.json()).fallas.map((f) => f.campo))]], [400, [campo]], `${campo}: ${n}`);
      }
    }
    assert.equal((await guardar(env, p, 'salud_personal', salud(cero))).status, 201, 'sin el valor malo, se guarda');
  });

  it('un total que abarca a casi todos señala a cada uno: no se guarda, y la ausencia sí', async () => {
    const p = await entrar(env, 'personas');
    const de = (enfermos, dotacion, x = {}) => guardar(env, p, 'salud_personal', salud({ dotacion, enfermos, internados: 0, criticos: 0, ausentes: 0, viviendasAfectadas: 0, suprimido: false, ...x }));
    for (const [n, d] of [[6, 6], [6, 7], [6, 10], [96, 100]]) {
      const r = await de(n, d);
      assert.deepEqual([r.status, (await r.json()).fallas.map((f) => f.campo)], [400, ['enfermos']], `${n} de ${d}`);
    }
    assert.equal(filas(env, 'SELECT COUNT(*) AS n FROM registros_salud')[0].n, 0);
    assert.equal((await de(6, 11)).status, 201, 'quedan 5 sanos');
    assert.equal((await guardar(env, p, 'salud_personal', salud({ dotacion: 6, enfermos: null, internados: 0, criticos: 0, ausentes: 6, viviendasAfectadas: 6, suprimido: false }), 1)).status, 201);
    const vacio = { enfermos: null, internados: null, criticos: null, ausentes: null, viviendasAfectadas: null, suprimido: false };
    for (const [dotacion, x, estado] of [[1, { ...vacio, internados: 0, suprimido: true }, 400], [4, { ...vacio, suprimido: true }, 400], [4, { ...vacio, enfermos: 0 }, 400], [4, vacio, 201]]) {
      const r = await guardar(env, p, 'salud_personal', salud({ dotacion, departamento: '14', ...x }));
      assert.equal(r.status, estado, `equipo de ${dotacion}: ${JSON.stringify(x)}`);
    }
  });

  it('una nota con documento o teléfono se rechaza sin repetirlo; una con cifras de la emergencia no', async () => {
    await conSedes(env);
    const [c, g] = [await entrar(env, 'canales'), await entrar(env, 'gestion_riesgo')];
    const con = (nota) => guardar(env, c, 'continuidad', { ...editable(deTipo('continuidad')[0], AHORA), nota });
    for (const dato of ['00000000', '900000000', '900 000 000', '900-000-000']) {
      const t = await (await con(`avisar al ${dato} hoy`)).text();
      assert.match(t, /"campo":"nota"/);
      assert.ok(!t.includes(dato), t);
    }
    const u = deTipo('sede')[0];
    const r = await guardar(env, g, 'sede', { ...editable(u, AHORA), umbralRio: { ...u.umbralRio, confirmadoPor: 'cel 900000000' } }, 1);
    assert.deepEqual((await r.json()).fallas.map((f) => f.campo), ['umbralRio.confirmadoPor']);
    assert.equal((await con('40 cm de agua el 2026-12-24; 4500 m3/s; 1200000 soles; -8.1234567')).status, 201);
  });

  it('el navegador convierte 1 a 4 en null; 0 y 5 quedan', () => {
    const r = suprimir({ enfermos: 5, internados: 4, criticos: 1, ausentes: 0, viviendasAfectadas: 2, suprimido: false });
    assert.deepEqual(r, { enfermos: 5, internados: null, criticos: null, ausentes: 0, viviendasAfectadas: null, suprimido: true, suprimidos: ['internados', 'criticos', 'viviendasAfectadas'] });
    assert.equal(suprimir({ enfermos: 0, internados: 0, criticos: 0, ausentes: 0, viviendasAfectadas: 0, suprimido: false }).suprimido, false);
  });

  it('un vacío es «no se sabe» aunque otro total sea «menos de 5», y al guardar no se mezclan', async () => {
    const p = await entrar(env, 'personas');
    const r = suprimir(salud({ dotacion: 60, enfermos: null, internados: 3, criticos: 0, ausentes: 7, viviendasAfectadas: 0 }));
    assert.deepEqual([r.enfermos, r.internados, r.suprimidos], [null, null, ['internados']]);
    assert.equal((await guardar(env, p, 'salud_personal', r)).status, 201);
    const [leido] = (await (await pedir(env, 'registros?tipo=salud_personal', { cookie: p })).json()).registros;
    assert.deepEqual(leido.suprimidos, ['internados']);
  });

  it('la lista de «menos de 5» no puede contradecir las cifras ni la marca', async () => {
    const p = await entrar(env, 'personas');
    const base = { dotacion: 60, enfermos: null, internados: 0, criticos: 0, ausentes: 7, viviendasAfectadas: 0 };
    for (const [x, campo] of [[{ suprimido: true, suprimidos: ['enfermos', 'ausentes'] }, 'suprimidos'], [{ suprimido: true, suprimidos: [] }, 'suprimido'], [{ suprimido: false, suprimidos: ['enfermos'] }, 'suprimido']]) {
      const r = await guardar(env, p, 'salud_personal', salud({ ...base, ...x }));
      assert.deepEqual([r.status, (await r.json()).fallas.map((f) => f.campo)], [400, [campo]], JSON.stringify(x));
    }
  });

  it('lo guardado antes de la lista, y quien todavía no la manda, se leen como hasta entonces', async () => {
    const p = await entrar(env, 'personas');
    const { suprimidos, ...viejo } = salud({ dotacion: 60, enfermos: null, internados: 0, criticos: null, ausentes: 7, viviendasAfectadas: 0, suprimido: true });
    assert.equal((await guardar(env, p, 'salud_personal', viejo)).status, 201);
    const lee = async () => (await (await pedir(env, 'registros?tipo=salud_personal', { cookie: p })).json()).registros[0].suprimidos;
    assert.deepEqual(await lee(), ['enfermos', 'criticos']);
    env.TABLERO_DB.sqlite.exec("UPDATE vigentes SET cuerpo = json_remove(cuerpo, '$.suprimidos') WHERE tipo = 'salud_personal'");
    assert.equal(filas(env, "SELECT cuerpo ->> 'suprimidos' AS s FROM vigentes WHERE tipo = 'salud_personal'")[0].s, null);
    assert.deepEqual(await lee(), ['enfermos', 'criticos']);
  });

  it('no admite nota: una frase puede señalar a una persona', async () => {
    const p = await entrar(env, 'personas');
    const r = await guardar(env, p, 'salud_personal', salud({ nota: 'el cajero de Sullana' }));
    assert.deepEqual([r.status, (await r.json()).fallas[0].campo], [400, 'nota']);
  });

  it('va a su propia tabla, la única que se puede borrar', async () => {
    const p = await entrar(env, 'personas');
    await guardar(env, p, 'salud_personal', salud({}));
    assert.deepEqual([filas(env, 'SELECT COUNT(*) AS n FROM registros')[0].n, filas(env, 'SELECT COUNT(*) AS n FROM registros_salud')[0].n], [0, 1]);
  });
});

describe('referencias entre registros', () => {
  it('dos sedes nuevas se respaldan entre sí en un lote; una sede que no existe se señala en su campo', async () => {
    await conSedes(env); // DEMO-01 y DEMO-02 se nombran una a la otra
    const g = await entrar(env, 'gestion_riesgo');
    const r = await guardar(env, g, 'continuidad', { ...editable(deTipo('continuidad')[1], AHORA), atiendeEn: 'DEMO-99' });
    assert.deepEqual((await r.json()).fallas.map((f) => f.campo), ['atiendeEn']);
    const s = await guardar(env, g, 'sede', { ...editable(deTipo('sede')[2], AHORA), respaldo: 'DEMO-03' }, 1);
    assert.deepEqual((await s.json()).fallas.map((f) => f.campo), ['respaldo']);
    const u = await guardar(env, g, 'sede', { ...editable(deTipo('sede')[2], AHORA), ubigeo: '209999' }, 1);
    assert.deepEqual((await u.json()).fallas.map((f) => f.campo), ['ubigeo']);
  });

  it('guardar una sede sin cambios no agrega una fila: el catálogo no vence', async () => {
    const g = await conSedes(env);
    const r = await lote(env, g, 'sede', deTipo('sede').map((s) => ({ expectedRev: 1, registro: editable(s, AHORA) })));
    assert.deepEqual([r.status, (await r.json()).sinCambios], [200, 3]);
    assert.equal(filas(env, 'SELECT COUNT(*) AS n FROM registros')[0].n, 3);
  });
});

describe('configuración', () => {
  const votada = (c) => ({ ...c, maxHoras: { ...c.maxHoras, continuidad: 6 }, peligros: [...c.peligros].reverse().map((p, i) => ({ ...p, orden: i + 1, origen: 'votacion' })) });

  it('nace provisional; la votación cambia el orden que recibe la pantalla y queda en la auditoría con lo anterior', async () => {
    const a = await entrar(env, 'admin');
    const antes = await (await pedir(env, 'config', { cookie: a })).json();
    assert.deepEqual([antes.rev, new Set(antes.config.peligros.map((p) => p.origen))], [0, new Set(['provisional'])]);
    const config = votada(antes.config);
    const r = await pedir(env, 'config', { method: 'POST', cookie: a, body: { expectedRev: 0, config } });
    assert.equal(r.status, 201);
    const d = await interno();
    assert.deepEqual(d.configuracion, config);
    assert.deepEqual([d.configuracion.peligros[0].id, d.configuracion.peligros[0].origen], ['aniegos', 'votacion']);
    const [ev] = filas(env, "SELECT username, detail FROM auditoria WHERE event = 'configuracion'");
    assert.equal(ev.username, 'admin');
    assert.deepEqual(JSON.parse(ev.detail), { antes: antes.config, despues: config });
    assert.deepEqual(validarDocumento(d), []);
  });

  it('sin expectedRev 428, con uno viejo 409, y lo que no cumple el contrato 400', async () => {
    const a = await entrar(env, 'admin');
    const { config } = await (await pedir(env, 'config', { cookie: a })).json();
    const poner = async (body) => (await pedir(env, 'config', { method: 'POST', cookie: a, body })).status;
    assert.equal(await poner({ config }), 428);
    assert.equal(await poner({ expectedRev: 0, config }), 201);
    assert.equal(await poner({ expectedRev: 0, config }), 409);
    const malas = [{ ...config, otro: 1 }, { ...config, maxHoras: { continuidad: 0 } }, { ...config, maxHoras: { rumores: 5 } }, { ...config, peligros: [] },
      { ...config, peligros: [config.peligros[0], config.peligros[0]] }, { ...config, peligros: [{ ...config.peligros[0], origen: 'yo' }] },
      { ...config, reglas: { 'P.accion': '0.2' } }];
    for (const m of malas) assert.equal(await poner({ expectedRev: 1, config: m }), 400, JSON.stringify(m).slice(0, 80));
  });
});

describe('umbral de río', () => {
  const u = { estacion: 'EST-DEMO-1', caudalAlerta: 1300, caudalDesborde: 3800, unidad: 'm3/s', confirmadoPor: null };
  it('sin confirmar es una referencia y no enciende nada; confirmado, sí, desde el valor exacto', () => {
    assert.deepEqual(nivelDeRio(u, 4000), { rango: null, referencia: true });
    const c = { ...u, confirmadoPor: 'Gestión del riesgo' };
    assert.deepEqual([1299, 1300, 3799, 3800].map((q) => nivelDeRio(c, q).rango), [0, 2, 2, 3]);
    assert.deepEqual(nivelDeRio(c, null), { rango: null, referencia: false });
  });

  it('el documento lleva el umbral tal como se guardó: confirmarlo es un cambio con autor', async () => {
    const g = await conSedes(env);
    const sede = editable(deTipo('sede')[0], AHORA);
    assert.equal((await interno()).registros.find((r) => r.id === 'sede:DEMO-01').umbralRio.confirmadoPor, null);
    await guardar(env, g, 'sede', { ...sede, umbralRio: { ...sede.umbralRio, confirmadoPor: 'Gestión del riesgo' } }, 1);
    const s = (await interno()).registros.find((r) => r.id === 'sede:DEMO-01');
    assert.deepEqual([s.umbralRio.confirmadoPor, s.rev, s.autor], ['Gestión del riesgo', 2, 'gestion_riesgo']);
    const mal = await guardar(env, g, 'sede', { ...sede, umbralRio: { ...sede.umbralRio, caudalAlerta: 3800 } }, 2);
    assert.deepEqual((await mal.json()).fallas.map((f) => f.campo), ['umbralRio.caudalDesborde']);
  });
});

describe('el ejemplo del contrato', () => {
  it('entra entero por la API y sale un documento que cumple', async () => {
    alas('2027-01-04T12:06:00Z');
    await conSedes(env);
    const quien = { continuidad: 'canales', infraestructura: 'mantenimiento', salud_personal: 'personas', equipo_seguridad: 'seguridad', entorno: 'seguridad', inspeccion: 'gestion_riesgo', medida: 'seguimiento', registro_externo: 'seguimiento' };
    for (const r of ejemplo('interno').registros.filter((x) => x.tipo !== 'sede')) {
      const res = await guardar(env, await entrar(env, quien[r.tipo]), r.tipo, editable(r, r.corte), 0, { clave: r.id.split(':')[1] });
      assert.equal(res.status, 201, `${r.id}: ${await res.clone().text()}`);
    }
    const d = await interno();
    const orden = (v) => (Array.isArray(v) ? [...v].sort() : v); // las opciones se guardan en el orden de la tabla
    const sinAutor = (rs) => rs.map(({ autor, ...r }) => Object.fromEntries(Object.entries(r).map(([k, v]) => [k, orden(v)]))).sort((a, b) => (a.id < b.id ? -1 : 1));
    // Las sedes se cargaron con la hora de la prueba; todo lo demás sale idéntico.
    assert.deepEqual(sinAutor(d.registros).map((r) => (r.tipo === 'sede' ? { ...r, corte: AHORA } : r)), sinAutor(ejemplo('interno').registros));
    assert.deepEqual(validarDocumento(d), []);
  });
});

describe('ayer: el mismo documento, 24 horas antes', () => {
  const ayer = async (rol = 'lectura', headers = {}) => pedir(env, 'ayer', { cookie: await entrar(env, rol), headers });
  const reporte = (estado, corte) => ({ ...editable(deTipo('continuidad')[0], corte), estado, causas: estado === 'abierta' ? [] : ['agua'] });

  it('da la última revisión que ya valía a esa hora, también si se escribió tarde', async () => {
    await conSedes(env);
    const c = await entrar(env, 'canales');
    await guardar(env, c, 'continuidad', reporte('abierta', '2027-01-03T12:00:00Z'), 0);
    await guardar(env, c, 'continuidad', reporte('cerrada', '2027-01-03T12:00:01Z'), 1);
    let d = await (await ayer()).json();
    const estados = (doc) => doc.registros.filter((r) => r.tipo === 'continuidad').map((r) => [r.estado, r.rev]);
    assert.deepEqual([d.generadoEn, estados(d)], ['2027-01-03T12:00:00Z', [['abierta', 1]]]);
    assert.deepEqual(estados(await interno()), [['cerrada', 2]]);
    // Hoy se corrige lo de ayer: la revisión es nueva, la hora del dato es la de entonces.
    await guardar(env, c, 'continuidad', reporte('restringida', '2027-01-03T11:30:00Z'), 2);
    d = await (await ayer()).json();
    assert.deepEqual(estados(d), [['restringida', 3]]);
    assert.deepEqual(validarDocumento(d), []);
  });

  it('sin reportes de ayer los pide como faltantes: nunca un cero', async () => {
    await conSedes(env);
    await guardar(env, await entrar(env, 'canales'), 'continuidad', reporte('abierta', AHORA));
    const d = await (await ayer()).json();
    assert.equal(d.registros.filter((r) => r.tipo === 'continuidad').length, 0);
    assert.deepEqual(faltan(d, 'continuidad'), [['DEMO-01', null], ['DEMO-02', null], ['DEMO-03', null]]);
  });

  it('trae la salud del personal, que vive en otra tabla', async () => {
    await guardar(env, await entrar(env, 'personas'), 'salud_personal', editable(deTipo('salud_personal')[0], '2027-01-03T10:00:00Z'));
    const d = await (await ayer()).json();
    assert.deepEqual(d.registros.map((r) => [r.tipo, r.enfermos]), [['salud_personal', 14]]);
  });

  it('lo ven los mismos que ven el tablero, y 304 si nada cambió', async () => {
    assert.equal((await pedir(env, 'ayer')).status, 401);
    assert.equal((await ayer('canales')).status, 403);
    await conSedes(env);
    const etag = (await ayer()).headers.get('ETag');
    alas('2027-01-04T12:01:00Z');
    assert.equal((await ayer('lectura', { 'If-None-Match': etag })).status, 304);
    await guardar(env, await entrar(env, 'canales'), 'continuidad', reporte('abierta', '2027-01-03T11:00:00Z'));
    assert.equal((await ayer('lectura', { 'If-None-Match': etag })).status, 200);
  });
});

describe('fallas que encontró la revisión del PR', () => {
  it('una sede cerrada para siempre tampoco se le pide al área que la reportaba', async () => {
    const g = await conSedes(env);
    const c = await entrar(env, 'canales');
    await guardar(env, c, 'continuidad', editable(deTipo('continuidad')[0], '2027-01-03T10:00:00Z'));
    const lista = async () => (await (await pedir(env, 'registros?tipo=continuidad', { cookie: c })).json()).faltantes.map((f) => f.ambito);
    assert.deepEqual(await lista(), ['DEMO-01', 'DEMO-02', 'DEMO-03']);
    await guardar(env, g, 'sede', { ...editable(deTipo('sede')[0], AHORA), activa: false }, 1);
    assert.deepEqual(await lista(), ['DEMO-02', 'DEMO-03']);
  });

  it('después de borrar la salud vieja, el departamento puede volver a reportar', async () => {
    const salud = (corte) => editable(deTipo('salud_personal')[0], corte);
    let p = await entrar(env, 'personas');
    await guardar(env, p, 'salud_personal', salud('2027-01-04T10:04:00Z'));
    await guardar(env, p, 'salud_personal', { ...salud('2027-01-04T10:00:00Z'), enfermos: 15 }, 1); // con una hora anterior por minutos: es la que vale
    alas('2027-04-04T10:02:00Z'); // 90 días y 2 minutos después de la segunda; a la primera le faltan 2 minutos
    await env.TABLERO_DB.batch(borrarSaludVieja(env.TABLERO_DB));
    assert.deepEqual(filas(env, 'SELECT rev FROM registros_salud'), [], 'lo corregido se va con su corrección');
    p = await entrar(env, 'personas');
    assert.equal((await guardar(env, p, 'salud_personal', salud('2027-04-04T10:00:00Z'))).status, 201);
  });
});
