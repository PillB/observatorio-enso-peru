// De lo interno se ve solo lo más nuevo, con su hora: una versión de antes nunca pasa por la de ahora.
import assert from 'node:assert/strict';
import { afterEach, beforeEach, describe, it, mock } from 'node:test';

import { avisosDe, enHistorial } from '../../../public/admin/tablero-envio.js';
import { boton, campo, enPagina, escribe, hastaVer } from './dom-falso.mjs';
import { conSedes, deTipo, editable, entorno, entrar, filas, guardar, hace, lote, pedir } from './tablero_ayuda.mjs';
import { abreFila, consola, guardados, marca, pasan } from './tablero_navega.mjs';

const { adentro } = await import(new URL('../../../public/assets/js/tablero/modelo1.js', import.meta.url));

// 4 de enero de 2027, en Lima: 07:00, 15:00 y 15:20.
const MANANA = '2027-01-04T12:00:00Z', TARDE = '2027-01-04T20:00:00Z', DESPUES = '2027-01-04T20:20:00Z';
const reporte = (estado, corte, sede = 'DEMO-01') => ({ ...editable(deTipo('continuidad')[0], corte), sede, estado, causas: estado === 'abierta' ? [] : ['agua'] });

describe('en el servidor', () => {
  let env, c;
  const alas = (hora) => mock.timers.setTime(Date.parse(hora));
  const interno = async () => (await (await pedir(env, 'estado', { cookie: await entrar(env, 'lectura') })).json()).interno;
  const seVe = async () => (await interno()).registros.filter((r) => r.tipo === 'continuidad').map((r) => [r.estado, r.corte, r.rev]);
  const historia = () => filas(env, "SELECT rev, corte, cuerpo ->> 'estado' AS estado FROM registros WHERE id = 'continuidad:DEMO-01' ORDER BY rev").map((f) => [f.rev, f.estado, f.corte]);
  const manda = async (...a) => { const r = await guardar(env, c, 'continuidad', ...a); return [r.status, await r.json()]; };

  beforeEach(async () => {
    mock.timers.enable({ apis: ['Date'], now: Date.parse(DESPUES) });
    env = await entorno();
    await conSedes(env);
    c = await entrar(env, 'canales');
  });
  afterEach(() => mock.timers.reset());

  it('el reporte de la mañana escrito después del de la tarde queda en el historial y no lo tapa', async () => {
    await manda(reporte('cerrada', TARDE));
    const [estado, dice] = await manda(reporte('abierta', MANANA), 1);
    assert.deepEqual([estado, dice.soloHistorial, dice.registro.estado, dice.registro.rev], [201, 1, 'abierta', 2], 'se guarda y se dice que no se ve');
    assert.deepEqual(await seVe(), [['cerrada', TARDE, 1]]);
    assert.deepEqual(historia(), [[1, 'cerrada', TARDE], [2, 'abierta', MANANA]]);
  });

  it('si la respuesta se pierde, repetir el envío viejo no agrega otra fila; y el siguiente reporte entra como siempre', async () => {
    await manda(reporte('cerrada', TARDE));
    await manda(reporte('abierta', MANANA), 1);
    const [estado, dice] = await manda(reporte('abierta', MANANA), 1);
    assert.deepEqual([estado, dice.repetido, dice.soloHistorial, dice.registro.rev], [200, true, 1, 2]);
    assert.equal(historia().length, 2);
    // La lista le dio la revisión 1, que es la que se ve: no hay choque con nadie.
    const [bien, nuevo] = await manda(reporte('restringida', DESPUES), 1);
    assert.deepEqual([bien, nuevo.registro.rev, nuevo.soloHistorial], [201, 3, undefined]);
    assert.deepEqual(await seVe(), [['restringida', DESPUES, 3]]);
    const [otra, igual] = await manda(reporte('restringida', DESPUES), 1);
    assert.deepEqual([otra, igual.repetido, historia().length], [200, true, 3], 'repetirlo tampoco choca, aunque la revisión saltó una');
  });

  it('decir lo mismo con una hora de antes tampoco atrasa la hora de lo que se ve', async () => {
    await manda(reporte('cerrada', TARDE));
    const [, dice] = await manda(reporte('cerrada', MANANA), 1);
    assert.equal(dice.soloHistorial, 1);
    assert.deepEqual(await seVe(), [['cerrada', TARDE, 1]]);
  });

  it('con la misma hora vale la última que se guardó; hasta 5 minutos antes es un reloj atrasado y no otro reporte', async () => {
    await manda(reporte('cerrada', TARDE));
    await manda(reporte('abierta', TARDE), 1);
    assert.deepEqual(await seVe(), [['abierta', TARDE, 2]]);
    await manda(reporte('restringida', '2027-01-04T19:55:00Z'), 2);
    assert.deepEqual(await seVe(), [['restringida', '2027-01-04T19:55:00Z', 3]]);
    const [, dice] = await manda(reporte('abierta', '2027-01-04T19:49:59Z'), 3);
    assert.equal(dice.soloHistorial, 1);
    assert.deepEqual(await seVe(), [['restringida', '2027-01-04T19:55:00Z', 3]]);
  });

  it('en un lote, cada fila se compara con la suya; y si una está mal no entra ninguna', async () => {
    await manda(reporte('cerrada', TARDE));
    const van = [{ expectedRev: 1, registro: reporte('abierta', MANANA) }, { expectedRev: 0, registro: reporte('abierta', MANANA, 'DEMO-02') }];
    const mal = [...van, { expectedRev: 0, registro: reporte('abierta', '2027-01-05T12:00:00Z', 'DEMO-03') }]; // una fecha futura
    assert.equal((await lote(env, c, 'continuidad', mal)).status, 400);
    assert.equal(historia().length, 1);
    const r = await (await lote(env, c, 'continuidad', van)).json();
    assert.deepEqual([r.guardadas, r.soloHistorial], [2, 1]);
    assert.deepEqual(await seVe(), [['cerrada', TARDE, 1], ['abierta', MANANA, 1]]);
    assert.equal(filas(env, "SELECT detail ->> 'soloHistorial' AS n FROM auditoria WHERE event = 'registro' ORDER BY id DESC LIMIT 1")[0].n, 1, 'el registro de uso también lo dice');
  });

  it('dos personas a la vez: el reporte viejo que gana la carrera no deja fuera al nuevo', async () => {
    await manda(reporte('cerrada', TARDE));
    const respuestas = await Promise.all([manda(reporte('abierta', MANANA), 1), manda(reporte('restringida', DESPUES), 1)]);
    // Según quién llegue primero, el viejo va al historial o recibe un 409 con lo que ya hay; nunca queda a la vista.
    assert.deepEqual(respuestas[1][0], 201);
    assert.equal((await seVe())[0][0], 'restringida');
  });

  it('corregir hoy lo de ayer cambia el «ayer» y no lo de ahora', async () => {
    alas('2027-01-05T13:00:00Z');
    c = await entrar(env, 'canales');
    await manda(reporte('abierta', MANANA));
    await manda(reporte('cerrada', '2027-01-05T12:00:00Z'), 1);
    await manda(reporte('restringida', MANANA), 2);
    const ayer = await (await pedir(env, 'ayer', { cookie: await entrar(env, 'lectura') })).json();
    assert.deepEqual(ayer.registros.filter((r) => r.tipo === 'continuidad').map((r) => r.estado), ['restringida']);
    assert.equal((await seVe())[0][0], 'cerrada');
  });

  it('en la pantalla: el de la mañana lleva su hora toda la noche, y al vencer dice «Sin dato» y no pasa por el de ahora', async () => {
    alas(MANANA);
    c = await entrar(env, 'canales');
    for (const sede of ['DEMO-01', 'DEMO-02', 'DEMO-03']) await manda(reporte('abierta', MANANA, sede));
    const infra = deTipo('infraestructura')[0];
    await guardar(env, await entrar(env, 'mantenimiento'), 'infraestructura', editable(infra, MANANA));
    const d = await interno();
    const bloque = (id, hora) => { const { grande, texto, hora: dato, nada } = adentro(d, Date.parse(hora)).find((b) => b.id === id); return { grande, texto, dato, nada }; };
    assert.deepEqual([bloque('continuidad', '2027-01-05T00:00:00Z').dato, bloque('continuidad', '2027-01-05T00:00:00Z').nada], [MANANA, false], '19:00 en Lima: vale 12 horas');
    const noche = bloque('continuidad', '2027-01-05T00:00:01Z');
    assert.deepEqual([noche.grande, noche.texto], ['Sin dato', 'Lo último: 3 de 3 agencias atendían, 07:00']);
    // Cambia el día en Lima, no en UTC: a las 23:59 es «07:00» y a las 00:00, «ayer 07:00». La página abierta no pidió nada.
    assert.match(bloque('continuidad', '2027-01-05T04:59:59Z').texto, /, 07:00$/);
    assert.match(bloque('continuidad', '2027-01-05T05:00:00Z').texto, /, ayer 07:00$/);
    assert.equal(bloque('infraestructura', '2027-01-05T04:59:59Z').dato, MANANA, 'infraestructura vale 24 horas: sigue, con su hora');
  });
});

describe('en la consola', () => {
  let deshace = () => {};
  afterEach(() => { deshace(); deshace = () => {}; });
  const enLima = (utc) => new Date(Date.parse(utc) - 5 * 3600e3).toISOString().slice(0, 16);

  it('un dato de antes de lo guardado se avisa, y al guardarlo se dice que quedó solo en el historial', async () => {
    const { env } = await consola('canales');
    const c = await entrar(env, 'canales');
    await guardar(env, c, 'continuidad', { ...reporte('cerrada', hace(1)), clientesImpactados: 900 });
    boton('Agencias: ¿abrieron?').click();
    await hastaVer('Dato de');
    await abreFila('continuidad:DEMO-01', 'Editar');
    marca('Abierta');
    escribe(campo('Hora del dato'), enLima(hace(9)));
    boton('Guardar').click();
    await hastaVer('Ya hay un dato más nuevo, de');
    assert.equal((await guardados(env, 'continuidad', 'canales'))[0].rev, 1, 'todavía no se envió');
    boton('Está bien: guardar así').click();
    await hastaVer('Quedó solo en el historial');
    assert.deepEqual((await guardados(env, 'continuidad', 'canales')).map((r) => [r.estado, r.rev]), [['cerrada', 1]]);
  });

  it('si otra persona guarda algo más nuevo mientras escribe, «Guardar la mía» avisa antes de mandarla al historial', async () => {
    const { env } = await consola('canales', { canales2: ['canales'] });
    await abreFila('continuidad:DEMO-01', 'Llenar');
    marca('Abierta');
    escribe(campo('Hora del dato'), enLima(hace(9)));
    await guardar(env, await entrar(env, 'canales2'), 'continuidad', reporte('cerrada', hace(1)));
    boton('Guardar').click();
    await hastaVer('Otra persona guardó este dato mientras usted escribía');
    boton('Guardar la mía').click();
    await hastaVer('Ya hay un dato más nuevo, de');
  });

  it('un formulario abierto en la mañana y enviado en la tarde pregunta por la hora; uno de media hora, no', async () => {
    const { env } = await consola('canales');
    await abreFila('continuidad:DEMO-01', 'Llenar');
    marca('Abierta');
    deshace = pasan(8 * 60);
    boton('Guardar').click();
    await hastaVer('y se guardará con la hora de ahora');
    assert.deepEqual(await guardados(env, 'continuidad', 'canales'), []);
    boton('Está bien: guardar así').click();
    await hastaVer('Guardado a las');
    deshace();
    await abreFila('continuidad:DEMO-02', 'Llenar');
    marca('Abierta');
    deshace = pasan(30);
    boton('Guardar').click();
    await hastaVer('Guardado a las');
    assert.ok(!enPagina().includes('Mire esto antes de guardar'));
  });

  it('los avisos y el mensaje, con sus límites', () => {
    const ahora = '2027-01-04T20:00:00Z', r = (corte) => reporte('abierta', corte);
    const dice = (corte, mas) => avisosDe('continuidad', r(corte), { ahora, ...mas }).map((x) => x.mensaje);
    assert.deepEqual(dice(MANANA, { antes: '2027-01-04T19:00:00Z' }), ['Ya hay un dato más nuevo, de hoy 14:00. El suyo es de hoy 07:00: quedará solo en el historial y no cambia lo que se ve.']);
    assert.deepEqual(dice(MANANA, { antes: '2027-01-04T12:05:00Z' }), [], 'cinco minutos son del reloj');
    assert.deepEqual(dice(MANANA, { abrio: MANANA }), [], 'la persona puso la hora: no hay nada que preguntar');
    assert.deepEqual([dice(ahora, { abrio: '2027-01-04T19:00:00Z' }).length, dice(ahora, { abrio: '2027-01-04T18:59:59Z' }).length], [0, 1]);
    assert.deepEqual([enHistorial(0, 3), enHistorial(1, 3).slice(0, 34), enHistorial(2, 3).slice(0, 36)], ['', ' 1 de 3 quedó solo en el historial', ' 2 de 3 quedaron solo en el historial'.slice(0, 36)]);
  });
});
