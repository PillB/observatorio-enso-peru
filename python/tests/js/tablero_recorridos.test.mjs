// Recorridos de la consola del tablero en un navegador de mentira, contra la API de verdad: lo escrito no se pierde sin
// preguntar, y un envío propio nunca se confunde con el de otra persona.
import assert from 'node:assert/strict';
import { afterEach, describe, it } from 'node:test';

import { boton, campo, enPagina, escribe, hasta, hastaVer, hayBoton, seVe } from './dom-falso.mjs';
import { conSedes, entorno, entrar, guardar, hace, lote, pedir } from './tablero_ayuda.mjs';
import { abreFila, carga, consola, guardados, ingresa, llena, marca, pasan, relojAdelantado, tarro } from './tablero_navega.mjs';

const PREGUNTA = 'Tiene cambios sin guardar. ¿Salir igual?';
const enLista = () => hasta(() => document.querySelector('.tc-barra'), 'la lista');
const historial = async (env, id, usuario) => (await (await pedir(env, `historial?id=${id}`, { cookie: await entrar(env, usuario) })).json()).revisiones;
const CIERRE = { sede: 'DEMO-01', estado: 'cerrada', causas: ['agua'], clientesImpactados: 900, cajerosSinServicio: 1, reaperturaEstimada: null, atiendeEn: null, nota: '' };
const abierta = (sede, cambios = {}) => ({ ...CIERRE, sede, estado: 'abierta', causas: [], clientesImpactados: 0, cajerosSinServicio: 0, corte: hace(0), ...cambios });

describe('lo escrito no se pierde sin preguntar', () => {
  it('al cambiar de pestaña pregunta; seguir aquí lo deja como estaba y salir lo borra', async () => {
    await consola('canales');
    await abreFila('continuidad:DEMO-01', 'Llenar');
    llena('Nota', 'Sin luz desde temprano');
    boton('Entorno de la sede').click();
    await hastaVer(PREGUNTA);
    boton('Seguir aquí').click();
    assert.equal(campo('Nota').value, 'Sin luz desde temprano');
    assert.equal(document.querySelector('[data-tipo="continuidad"]').getAttribute('aria-current'), 'true');
    boton('Entorno de la sede').click();
    await hastaVer(PREGUNTA);
    boton('Salir sin guardar').click();
    await hasta(() => document.querySelector('#t-vista h1')?.textContent === 'Entorno de la sede');
    assert.equal(document.querySelector('textarea'), null);
    assert.equal(location.hash, '#entorno');
  });

  it('sin nada escrito no pregunta', async () => {
    await consola('canales');
    await abreFila('continuidad:DEMO-01', 'Llenar');
    boton('Volver sin guardar').click();
    await enLista();
    assert.ok(!enPagina().includes(PREGUNTA));
    boton('Entorno de la sede').click();
    await hasta(() => location.hash === '#entorno', 'la pestaña en la dirección');
  });

  it('«Atrás» vuelve a la lista y no se va de la consola; con algo escrito, pregunta', async () => {
    const { historial: h } = await consola('canales');
    const antes = h.i;
    await abreFila('continuidad:DEMO-01', 'Llenar');
    h.back();
    await enLista();
    await hasta(() => h.i === antes, 'volver a la entrada de la lista');
    await abreFila('continuidad:DEMO-02', 'Llenar');
    llena('Nota', 'algo');
    h.back();
    await hastaVer(PREGUNTA);
    boton('Seguir aquí').click();
    assert.equal(campo('Nota').value, 'algo');
    assert.equal(h.i, antes + 1, 'el formulario sigue siendo una entrada: otro «Atrás» también pregunta');
    h.back();
    await hastaVer(PREGUNTA);
    boton('Salir sin guardar').click();
    await enLista();
    await hasta(() => h.i === antes, 'volver a la entrada de la lista');
    assert.equal(h.salio, undefined);
  });

  it('otro «Atrás» mientras la lista tarda no pregunta de nuevo; si la lista no llega, lo escrito sigue y se vuelve a preguntar', async () => {
    const { historial: h } = await consola('canales');
    await abreFila('continuidad:DEMO-01', 'Llenar');
    llena('Nota', 'algo');
    const deVerdad = globalThis.fetch;
    let corta = null;
    globalThis.fetch = () => new Promise((_, no) => { corta = () => no(new TypeError('sin red')); });
    try {
      h.back();
      await hastaVer(PREGUNTA);
      boton('Salir sin guardar').click();
      await hasta(() => corta, 'el pedido de la lista');
      h.back();
      await new Promise((r) => { setTimeout(r, 20); });
      assert.ok(!enPagina().includes(PREGUNTA));
      corta();
      await hastaVer('Sin conexión');
    } finally {
      globalThis.fetch = deVerdad;
    }
    assert.equal(campo('Nota').value, 'algo');
    h.back();
    await hastaVer(PREGUNTA);
  });

  it('«Adelante» hacia un formulario ya cerrado no hace nada', async () => {
    const { historial: h } = await consola('canales');
    const antes = h.i;
    await abreFila('continuidad:DEMO-01', 'Llenar');
    boton('Volver sin guardar').click();
    await enLista();
    await hasta(() => h.i === antes, 'la entrada de la lista');
    h.forward();
    await new Promise((r) => { setTimeout(r, 20); });
    assert.equal(h.i, antes);
    assert.ok(document.querySelector('.tc-barra'));
  });

  it('al recargar avisa solo mientras hay algo escrito', async () => {
    const { ventana } = await consola('canales');
    assert.equal(ventana.escucha('beforeunload'), false);
    await abreFila('continuidad:DEMO-01', 'Llenar');
    assert.equal(ventana.escucha('beforeunload'), false);
    marca('Abierta');
    assert.equal(ventana.escucha('beforeunload'), true);
    boton('Guardar').click();
    await hastaVer('Guardado a las');
    assert.equal(ventana.escucha('beforeunload'), false);
  });

  it('«Salir» pregunta antes de cerrar la sesión', async () => {
    const { red } = await consola('canales');
    await abreFila('continuidad:DEMO-01', 'Llenar');
    llena('Nota', 'algo');
    boton('Salir').click();
    await hastaVer(PREGUNTA);
    boton('Seguir aquí').click();
    await new Promise((r) => { setTimeout(r, 10); });
    assert.ok(!red.pedidos.some((p) => p.ruta.endsWith('/logout')));
    assert.equal(campo('Nota').value, 'algo');
    boton('Salir').click();
    await hastaVer(PREGUNTA);
    boton('Salir sin guardar').click();
    await hastaVer('Sesión cerrada.');
  });

  it('también en «Pegar desde Excel» y en Configuración, donde ordenar los peligros cuenta como un cambio', async () => {
    await consola('admin');
    boton('Catálogo de sedes').click();
    await hasta(() => hayBoton('Pegar desde Excel'), 'el catálogo');
    boton('Pegar desde Excel').click();
    await hasta(() => document.getElementById('t-pegar'), 'el cuadro para pegar');
    escribe(document.getElementById('t-pegar'), 'Sede;Nombre\nDEMO-01;Otro');
    boton('Volver sin guardar').click();
    await hastaVer(PREGUNTA);
    boton('Salir sin guardar').click();
    await enLista();
    boton('Configuración').click();
    await hastaVer('Orden de los peligros');
    document.querySelector('[data-baja]').click();
    boton('Medidas').click();
    await hastaVer(PREGUNTA);
  });
});

describe('sin red', () => {
  it('cambiar de pestaña o volver a la lista deja el formulario como estaba', async () => {
    const { red } = await consola('canales');
    await abreFila('continuidad:DEMO-01', 'Llenar');
    llena('Nota', 'Escrita sin red');
    red.modo = 'sin';
    boton('Entorno de la sede').click();
    await hastaVer(PREGUNTA);
    boton('Salir sin guardar').click();
    await hastaVer('No se abrió «Entorno de la sede». Sin conexión.');
    assert.equal(campo('Nota').value, 'Escrita sin red');
    assert.equal(document.querySelector('[data-tipo="continuidad"]').getAttribute('aria-current'), 'true');
    boton('Volver sin guardar').click();
    await hastaVer(PREGUNTA);
    boton('Salir sin guardar').click();
    await hasta(() => document.querySelector('#t-vista [role="alert"]').textContent.startsWith('Sin conexión'), 'el aviso junto al botón');
    assert.equal(campo('Nota').value, 'Escrita sin red');
    assert.ok(!enPagina().includes('sigue aquí'), 'eso se dice al guardar, no al pedir una lista');
    boton('Guardar').click();
    await hastaVer('Elija una opción');
    marca('Abierta');
    boton('Guardar').click();
    await hastaVer('Lo que escribió sigue aquí');
  });

  it('si se guardó pero la lista no llega, dice que se guardó', async () => {
    const { red, env } = await consola('canales');
    await abreFila('continuidad:DEMO-01', 'Llenar');
    marca('Abierta');
    const real = globalThis.fetch;
    globalThis.fetch = async (u, init) => { const r = await real(u, init); if (init.method === 'POST') red.modo = 'sin'; return r; };
    boton('Guardar').click();
    await hasta(() => hayBoton('Volver a la lista'), 'el botón para volver');
    assert.match(document.querySelector('#t-vista h1').textContent, /^Guardado a las/);
    assert.equal((await guardados(env, 'continuidad', 'canales')).length, 1);
    red.modo = 'bien';
    boton('Volver a la lista').click();
    await enLista();
  });

  it('al entrar sin que llegue nada hay un botón para intentar otra vez', async () => {
    const { env, red, jarra } = await consola('canales');
    const p = await carga(env, { jarra });
    assert.ok(red);
    const real = globalThis.fetch;
    globalThis.fetch = async (u, init) => { if (String(u).includes('registros')) throw new TypeError('Failed to fetch'); return real(u, init); };
    await hasta(() => hayBoton('Volver a intentar'), 'el botón');
    globalThis.fetch = real;
    boton('Volver a intentar').click();
    await enLista();
    assert.ok(p.doc);
  });
});

describe('un envío propio que llegó sin que volviera la respuesta', () => {
  let deshace = () => {};
  afterEach(() => { deshace(); deshace = () => {}; });

  it('se reconoce al guardar otra vez, sin otra revisión', async () => {
    const { env, red } = await consola('canales');
    await abreFila('continuidad:DEMO-01', 'Llenar');
    marca('Cerrada'); marca('Sin energía');
    red.modo = 'pierde';
    boton('Guardar').click();
    await hastaVer('Sin conexión');
    red.modo = 'bien';
    deshace = pasan(20);
    boton('Guardar').click();
    await hastaVer('Ya estaba guardado');
    assert.equal((await historial(env, 'continuidad:DEMO-01', 'canales')).length, 1);
  });

  it('con «Llenar las que faltan» no choca con ninguna', async () => {
    const { env, red } = await consola('canales');
    boton('Llenar las 3 que faltan').click();
    await hasta(() => document.querySelector('.tc-campos'), 'el formulario');
    marca('Abierta');
    red.modo = 'pierde';
    boton('Guardar').click();
    await hastaVer('Sin conexión');
    red.modo = 'bien';
    boton('Guardar').click();
    await hastaVer('Ya estaba guardado: 3 registros.');
    assert.deepEqual((await guardados(env, 'continuidad', 'canales')).map((r) => r.rev), [1, 1, 1]);
  });

  it('si se corrige antes de reenviar, queda lo corregido y nadie más aparece en el historial', async () => {
    const { env, red } = await consola('canales');
    await abreFila('continuidad:DEMO-01', 'Llenar');
    marca('Cerrada'); marca('Sin energía');
    red.modo = 'pierde';
    boton('Guardar').click();
    await hastaVer('Sin conexión');
    red.modo = 'bien';
    llena('Nota', 'corregida');
    boton('Guardar').click();
    await hastaVer('Guardado a las');
    const [r] = await guardados(env, 'continuidad', 'canales');
    assert.deepEqual([r.nota, r.rev], ['corregida', 2]);
  });

  it('confirmar sin cambios tampoco cuenta dos veces', async () => {
    const { env, red } = await consola('canales');
    await guardar(env, await entrar(env, 'canales'), 'continuidad', abierta('DEMO-01', { corte: hace(20) }));
    boton('Agencias: ¿abrieron?').click();
    await hastaVer('Sin cambios desde la última carga');
    boton('Sin cambios desde la última carga').click();
    red.modo = 'pierde';
    boton('Siguen igual: confirmar').click();
    await hastaVer('Sin conexión');
    red.modo = 'bien';
    deshace = pasan(20);
    boton('Siguen igual: confirmar').click();
    await hastaVer('Confirmado 1 registro');
    assert.equal((await historial(env, 'continuidad:DEMO-01', 'canales')).length, 2);
  });

  it('con el reloj del equipo adelantado, también: una fila, un lote y una confirmación', async () => {
    const { env, red } = await consola('canales', { canales2: ['canales'] });
    await abreFila('continuidad:DEMO-01', 'Llenar');
    marca('Abierta');
    deshace = relojAdelantado(2); // solo el primer envío: el reenvío lleva la misma hora y el servidor tiene otra
    red.modo = 'pierde';
    boton('Guardar').click();
    await hastaVer('Sin conexión');
    red.modo = 'bien';
    deshace();
    boton('Guardar').click();
    await hastaVer('Ya estaba guardado: DEMO-01');
    // En un lote de dos, otra persona cambia una antes del reenvío: solo esa se pregunta, y la otra no se guarda dos veces.
    boton('Llenar las 2 que faltan').click();
    await hasta(() => document.querySelector('.tc-campos'), 'el formulario');
    marca('Abierta');
    deshace = relojAdelantado(2);
    red.modo = 'pierde';
    boton('Guardar').click();
    await hastaVer('Sin conexión');
    red.modo = 'bien';
    deshace();
    assert.equal((await guardar(env, await entrar(env, 'canales2'), 'continuidad', { ...CIERRE, sede: 'DEMO-02', corte: hace(0) }, 1)).status, 201);
    boton('Guardar').click();
    await hastaVer('Otra persona guardó este dato mientras usted escribía');
    boton('Guardar la mía').click();
    await hastaVer('Guardado a las');
    assert.deepEqual((await guardados(env, 'continuidad', 'canales')).map((r) => [r.estado, r.rev]), [['abierta', 1], ['abierta', 3], ['abierta', 1]]);
    boton('Sin cambios desde la última carga').click();
    await hastaVer('¿Sigue todo igual?');
    deshace = relojAdelantado(2);
    red.modo = 'pierde';
    boton('Siguen igual: confirmar').click();
    await hastaVer('Sin conexión');
    red.modo = 'bien';
    deshace();
    boton('Siguen igual: confirmar').click();
    await hastaVer('Ya estaba confirmado.');
  });

  it('el catálogo pegado, igual, con el reloj en hora y adelantado', async () => {
    const { red } = await consola('gestion_riesgo');
    boton('Catálogo de sedes').click();
    await hasta(() => hayBoton('Pegar desde Excel'), 'el catálogo');
    boton('Pegar desde Excel').click();
    await hasta(() => document.getElementById('t-pegar'), 'el cuadro para pegar');
    escribe(document.getElementById('t-pegar'), 'Sede;Clientes por día\nDEMO-01;451');
    red.modo = 'pierde';
    boton('Guardar 1').click();
    await hastaVer('Sin conexión');
    red.modo = 'bien';
    boton('Guardar 1').click();
    await hastaVer('El catálogo ya estaba guardado');
    boton('Pegar desde Excel').click();
    await hasta(() => document.getElementById('t-pegar'), 'el cuadro para pegar');
    escribe(document.getElementById('t-pegar'), 'Sede;Clientes por día\nDEMO-01;452');
    deshace = relojAdelantado(2);
    red.modo = 'pierde';
    boton('Guardar 1').click();
    await hastaVer('Sin conexión');
    red.modo = 'bien';
    deshace();
    boton('Guardar 1').click();
    await hastaVer('El catálogo ya estaba guardado.');
  });
});

describe('choques', () => {
  /** Dos cuentas del mismo rol: `canales` en la página y `canales2` por la API. */
  async function conOtra() {
    const c = await consola('canales', { canales2: ['canales'] });
    return { ...c, otra: await entrar(c.env, 'canales2') };
  }

  it('con otra persona se ve solo lo que cambia; lo demás queda plegado', async () => {
    const { env, otra } = await conOtra();
    await abreFila('continuidad:DEMO-01', 'Llenar');
    assert.equal((await guardar(env, otra, 'continuidad', { ...CIERRE, corte: hace(0) })).status, 201);
    marca('Cerrada'); marca('Agua en el local o sin agua');
    llena('Clientes sin atender', '30'); llena('Cajeros sin servicio', '1');
    boton('Guardar').click();
    await hastaVer('Otra persona guardó este dato mientras usted escribía');
    const [cambia, iguales] = document.querySelectorAll('.tc-caja table').map((t) => t.querySelectorAll('tbody tr').map((tr) => tr.children.map((c) => c.textContent)));
    assert.deepEqual(cambia, [['Clientes sin atender', '900', '30']]);
    assert.ok(iguales.some(([x]) => x === 'Estado') && !seVe(document.querySelector('.tc-caja')).includes('Estado'));
    assert.deepEqual(document.querySelectorAll('.tc-caja tbody tr')[0].children.map((c) => c.dataset.de), ['Dato', 'La guardada', 'La suya']);
    boton('Guardar la mía').click();
    await hastaVer('Guardado a las');
    const [r] = await guardados(env, 'continuidad', 'canales');
    assert.deepEqual([r.clientesImpactados, r.rev, r.autor], [30, 2, 'canales']);
  });

  it('con los mismos valores guardados por otra cuenta sigue siendo un choque', async () => {
    const { env, otra } = await conOtra();
    await abreFila('continuidad:DEMO-01', 'Llenar');
    await guardar(env, otra, 'continuidad', { ...CIERRE, corte: hace(0) });
    marca('Cerrada'); marca('Agua en el local o sin agua'); llena('Clientes sin atender', '900'); llena('Cajeros sin servicio', '1');
    boton('Guardar').click();
    await hastaVer('Las dos dicen lo mismo.');
  });

  it('en un lote chocan solo las de la otra persona, y quedarse con las suyas guarda el resto', async () => {
    const { env, otra } = await conOtra();
    boton('Llenar las 3 que faltan').click();
    await hasta(() => document.querySelector('.tc-campos'), 'el formulario');
    await guardar(env, otra, 'continuidad', { ...CIERRE, corte: hace(0) });
    marca('Abierta');
    boton('Guardar').click();
    await hastaVer('Quedarme con la guardada');
    boton('Quedarme con la guardada').click();
    await hastaVer('2 registros');
    assert.deepEqual((await guardados(env, 'continuidad', 'canales')).map((r) => [r.sede, r.estado, r.rev]), [['DEMO-01', 'cerrada', 1], ['DEMO-02', 'abierta', 1], ['DEMO-03', 'abierta', 1]]);
  });

  it('agregar un departamento que ya tiene registro lo dice y deja abrirlo', async () => {
    const { env } = await consola('personas');
    const agrega = async () => {
      boton('Agregar').click();
      await hasta(() => document.querySelector('.tc-campos'), 'el formulario');
      escribe(campo('Departamento'), '24');
      llena('Dotación', '40');
    };
    await agrega();
    boton('Guardar').click();
    await hastaVer('Guardado a las');
    await agrega();
    llena('Dotación', '55');
    boton('Guardar').click();
    await hastaVer('Tumbes ya tiene un registro de hoy');
    assert.ok(!enPagina().includes('Otra persona'));
    boton('Abrir el guardado').click();
    await hastaVer(PREGUNTA);
    boton('Salir sin guardar').click();
    await hasta(() => campo('Dotación').value === '40', 'lo guardado en el formulario');
    llena('Dotación', '41');
    boton('Guardar').click();
    await hastaVer('Guardado a las');
    const [r] = await guardados(env, 'salud_personal', 'personas');
    assert.deepEqual([r.dotacion, r.rev], [41, 2]);
  });

  it('una sede nueva con un código que ya existe no la reemplaza', async () => {
    const { env } = await consola('gestion_riesgo');
    boton('Catálogo de sedes').click();
    await hasta(() => hayBoton('Agregar una sede'), 'el catálogo');
    boton('Agregar una sede').click();
    await hasta(() => document.querySelector('.tc-campos'), 'el formulario');
    llena('Sede', 'DEMO-01'); llena('Nombre', 'Nueva'); marca('Agencia'); llena('Distrito (UBIGEO)', '200101'); llena('Latitud', '-5,19'); llena('Longitud', '-80,63');
    boton('Guardar').click();
    await hastaVer('Ese código ya existe: DEMO-01');
    assert.ok(!hayBoton('Guardar la mía'));
    assert.notEqual((await guardados(env, 'sede', 'gestion_riesgo'))[0].nombre, 'Nueva');
  });
});

describe('salir', () => {
  it('con la sesión de otra cuenta abierta en el mismo navegador no cierra la ajena, tampoco al recargar', async () => {
    const env = await entorno({ canales2: ['canales'] });
    await conSedes(env);
    const jarra = tarro();
    const { guardado } = await carga(env, { jarra });
    await ingresa('canales');
    // En otra pestaña entra la segunda cuenta: la cookie pasa a ser la suya.
    const r = await pedir(env, 'login', { method: 'POST', body: { username: 'canales2', password: 'clave-1' } });
    jarra.cookie = r.headers.get('Set-Cookie').split(';')[0];
    boton('Salir').click();
    await hastaVer('sigue abierta la de otra cuenta'); // «Sesión cerrada», a secas, dejaba creer que nadie podía entrar
    const sigue = async () => (await (await pedir(env, 'me', { cookie: jarra.cookie.split('=')[1] })).json()).usuario;
    assert.equal(await sigue(), 'canales2');
    await carga(env, { jarra, guardado });
    await hasta(() => document.getElementById('t-quien').textContent === 'canales2', 'la sesión de la segunda');
    assert.equal(await sigue(), 'canales2');
  });

  it('una lista que llega después de salir no se dibuja', async () => {
    await consola('canales');
    const real = globalThis.fetch;
    let suelta;
    globalThis.fetch = async (u, init) => { const r = await real(u, init); if (String(u).includes('entorno')) await new Promise((x) => { suelta = x; }); return r; };
    boton('Entorno de la sede').click();
    await hasta(() => suelta, 'el pedido');
    boton('Salir').click();
    await hastaVer('Sesión cerrada.');
    suelta();
    await new Promise((r) => { setTimeout(r, 20); });
    assert.equal(document.getElementById('t-vista').textContent, '');
  });
});

describe('la mañana del segundo día', () => {
  /** Tres agencias con el dato de ayer: dos abiertas y una cerrada. `veces`: cuántas veces se confirmó cada una. */
  async function deAyer(veces = 0) {
    const env = await entorno();
    await conSedes(env);
    const cookie = await entrar(env, 'canales');
    for (const [i, extra] of [[1, {}], [2, CIERRE], [3, {}]]) {
      const r = abierta(`DEMO-0${i}`, { ...extra, sede: `DEMO-0${i}`, corte: hace(30) });
      for (let v = 0; v <= veces; v += 1) assert.equal((await guardar(env, cookie, 'continuidad', { ...r, corte: hace(30 - v) }, v)).status, 201);
    }
    const p = await carga(env);
    await ingresa('canales');
    return { env, ...p };
  }

  const casilla = (sede) => document.querySelectorAll('.tc-para input').find((x) => x.value === sede);

  it('las que vencieron se llenan juntas, y la que estaba cerrada empieza sin marcar', async () => {
    const { env } = await deAyer();
    boton('Llenar las 3 que vencieron').click();
    await hastaVer('Se guarda lo mismo para 2 de 3');
    assert.match(enPagina(), /Empiezan sin marcar las que la última vez no decían «Abierta»/);
    marca('Abierta');
    casilla('DEMO-02').click();
    boton('Guardar').click();
    await hastaVer('DEMO-02: La última vez decía «Cerrada» y ahora «Abierta».');
    casilla('DEMO-02').click();
    boton('Guardar').click();
    await hastaVer('2 registros');
    assert.deepEqual((await guardados(env, 'continuidad', 'canales')).map((r) => [r.estado, r.rev]), [['abierta', 2], ['cerrada', 1], ['abierta', 2]]);
  });

  it('a la cuarta vez se leen todos los campos y una sola marca los confirma', async () => {
    const { env } = await deAyer(3);
    boton('Sin cambios desde la última carga').click();
    await hastaVer('Se confirmaron 3 veces seguidas: lea cada campo (3)');
    assert.match(enPagina(), /Reapertura estimada: No se sabe/);
    boton('Siguen igual: confirmar').click();
    await hastaVer('piden además «Revisé cada campo y siguen igual»');
    assert.deepEqual((await guardados(env, 'continuidad', 'canales')).map((r) => r.rev), [4, 4, 4]);
    marca('Revisé cada campo y siguen igual');
    boton('Siguen igual: confirmar').click();
    await hastaVer('Confirmados 3 registros');
    const [ultima] = await historial(env, 'continuidad:DEMO-01', 'canales');
    assert.deepEqual([ultima.rev, ultima.confirmaciones], [5, 0], 'revisar empieza la cuenta de nuevo');
  });

  it('si otra persona cambió una, se dice cuál y las demás se confirman', async () => {
    const { env } = await deAyer();
    boton('Sin cambios desde la última carga').click();
    await hastaVer('¿Sigue todo igual?');
    assert.equal((await guardar(env, await entrar(env, 'gestion_riesgo'), 'continuidad', abierta('DEMO-02'), 1)).status, 201);
    boton('Siguen igual: confirmar').click();
    await hastaVer('Otra persona cambió DEMO-02');
    boton('Siguen igual: confirmar').click();
    await hastaVer('Confirmados 2 registros');
    assert.deepEqual((await guardados(env, 'continuidad', 'canales')).map((r) => r.rev), [2, 2, 2]);
  });
});

describe('valores raros', () => {
  it('se enseñan una vez y se pueden guardar así; si se corrigen, se guarda sin preguntar', async () => {
    const { env, red } = await consola('canales');
    await abreFila('continuidad:DEMO-01', 'Llenar');
    marca('Abierta');
    llena('Clientes sin atender', '1200');
    boton('Guardar').click();
    await hastaVer('Mire esto antes de guardar');
    assert.match(enPagina(), /Dice «Abierta» y también 1200 clientes sin atender/);
    assert.equal((await guardados(env, 'continuidad', 'canales')).length, 0);
    llena('Clientes sin atender', '1300');
    boton('Guardar').click();
    await hastaVer('también 1300 clientes');
    boton('Está bien: guardar así').click();
    await hastaVer('Guardado a las');
    // Aceptar un aviso no acepta el siguiente.
    await abreFila('continuidad:DEMO-03', 'Llenar');
    marca('Abierta');
    llena('Clientes sin atender', '7');
    boton('Guardar').click();
    await hastaVer('también 7 clientes');
    red.modo = 'sin';
    boton('Está bien: guardar así').click();
    await hastaVer('Lo que escribió sigue aquí');
    red.modo = 'bien';
    llena('Clientes sin atender', '8');
    boton('Guardar').click();
    await hastaVer('también 8 clientes');
    llena('Clientes sin atender', '0');
    boton('Guardar').click();
    await hastaVer('Guardado a las');
    await abreFila('continuidad:DEMO-02', 'Llenar');
    marca('Abierta');
    llena('Clientes sin atender', '5');
    boton('Guardar').click();
    await hastaVer('Mire esto antes de guardar');
    llena('Clientes sin atender', '0');
    boton('Guardar').click();
    await hastaVer('Guardado a las');
    assert.deepEqual((await guardados(env, 'continuidad', 'canales')).map((r) => r.clientesImpactados), [1300, 0, 0]);
  });
});

/** La consola de canales con quince agencias: cinco en Chiclayo y siete en Piura, además de las tres de siempre. */
async function quinceSedes() {
  const env = await entorno();
  const cookie = await conSedes(env); // DEMO-01 a 03, en otro distrito
  const sedes = Array.from({ length: 12 }, (_, i) => ({ sede: `DEMO-${50 + i}`, nombre: `Local ${i}`, clase: 'agencia', ubigeo: i < 5 ? '140101' : '200101', lat: -5.19, lon: -80.63, clientesDia: null, respaldo: null, activa: true, umbralRio: null, nota: '', corte: hace(0) }));
  assert.equal((await lote(env, cookie, 'sede', sedes.map((registro) => ({ expectedRev: 0, registro })))).status, 201);
  await carga(env);
  await ingresa('canales');
  return env;
}

describe('listas, historial y vista previa', () => {
  it('se busca por distrito y sin acentos, y sin resultados lo dice', async () => {
    const env = await entorno();
    const cookie = await conSedes(env);
    const sedes = Array.from({ length: 12 }, (_, i) => ({ sede: `DEMO-${50 + i}`, nombre: `Local ${i}`, clase: 'agencia', ubigeo: i ? '200101' : '140101', lat: -5.19, lon: -80.63, clientesDia: null, respaldo: null, activa: true, umbralRio: null, nota: '', corte: hace(0) }));
    assert.equal((await lote(env, cookie, 'sede', sedes.map((registro) => ({ expectedRev: 0, registro })))).status, 201);
    await carga(env);
    await ingresa('canales');
    const busca = campo('Buscar por código, nombre o lugar');
    const vistas = () => document.querySelectorAll('.gc-list > li').filter((li) => !li.hidden).map((li) => li.dataset.id);
    escribe(busca, 'CHICLÁYO local');
    assert.deepEqual(vistas(), ['continuidad:DEMO-50']);
    assert.match(enPagina(), /1 de 15/);
    escribe(busca, 'zzz');
    assert.match(enPagina(), /Ninguna fila coincide con «zzz»/);
    boton('Llenar las 15 que faltan').click();
    await hastaVer('Se guarda lo mismo para 15 de 15');
    escribe(campo('Buscar en esta lista'), 'chiclayo local');
    assert.deepEqual(document.querySelectorAll('.tc-para label.tc-opcion').filter((x) => !x.hidden).length, 1);
    boton('Volver sin guardar').click();
    await enLista();
    assert.ok(!enPagina().includes(PREGUNTA), 'buscar no es escribir en el formulario');
  });

  it('al buscar a quién se le guarda, las marcadas que no se ven se cuentan y se pueden dejar fuera', async () => {
    const env = await quinceSedes();
    boton('Llenar las 15 que faltan').click();
    await hastaVer('Se guarda lo mismo para 15 de 15');
    assert.doesNotMatch(enPagina(), /a la vista|que no se ven/, 'sin buscar no hay nada que decir');
    const busca = campo('Buscar en esta lista'), casillas = () => document.querySelectorAll('.tc-para label.tc-opcion');
    const marcadas = () => casillas().map((x) => x.querySelector('input')).filter((x) => x.checked).map((x) => x.value);
    escribe(busca, 'zzz');
    assert.match(enPagina(), /Ninguna coincide con «zzz»\. También se guardará en 15 que no se ven\./);
    escribe(busca, 'chiclayo local');
    assert.match(enPagina(), /5 marcadas a la vista\. También se guardará en 10 que no se ven\./);
    casillas().find((x) => !x.hidden).querySelector('input').click();
    assert.match(enPagina(), /4 marcadas a la vista\. También se guardará en 10 que no se ven\./);
    boton('Dejar solo estas 4').click();
    assert.match(enPagina(), /Se guarda lo mismo para 4 de 15/);
    assert.doesNotMatch(enPagina(), /que no se ven/);
    assert.ok(!hayBoton('Dejar solo estas 4'), 'no queda nada escondido que quitar');
    escribe(busca, '');
    assert.deepEqual([casillas().filter((x) => x.hidden).length, marcadas()], [0, ['DEMO-51', 'DEMO-52', 'DEMO-53', 'DEMO-54']], 'al borrar la búsqueda, las otras 11 se ven sin marcar');
    marca('Abierta');
    boton('Guardar').click();
    await hastaVer('4 registros');
    assert.deepEqual((await guardados(env, 'continuidad', 'canales')).map((r) => r.sede).sort(), ['DEMO-51', 'DEMO-52', 'DEMO-53', 'DEMO-54']);
  });

  it('dejar solo las que se ven es un cambio: al irse sin guardar, pregunta', async () => {
    await quinceSedes();
    boton('Llenar las 15 que faltan').click();
    await hastaVer('Se guarda lo mismo para 15 de 15');
    escribe(campo('Buscar en esta lista'), 'chiclayo local');
    boton('Dejar solo estas 5').click();
    boton('Entorno de la sede').click();
    await hastaVer(PREGUNTA);
  });

  it('el historial dice cuándo se guardó y qué cambió', async () => {
    const { env } = await consola('canales');
    const cookie = await entrar(env, 'canales');
    await guardar(env, cookie, 'continuidad', abierta('DEMO-01', { corte: hace(30) }));
    await guardar(env, cookie, 'continuidad', { ...CIERRE, corte: hace(1) }, 1);
    boton('Agencias: ¿abrieron?').click();
    await hasta(() => hayBoton('Historial'), 'el botón');
    boton('Historial').click();
    await hastaVer('Historial: DEMO-01');
    const [ultima, primera] = document.querySelectorAll('dialog li').map(seVe);
    assert.match(ultima, /^Dato de .* · guardado hoy \d\d:\d\d · canales Cambió: Estado: Abierta → Cerrada/);
    assert.ok(!primera.includes('Cambió'));
  });

  it('las inspecciones no se llenan juntas y su plazo se lee en días', async () => {
    await consola('gestion_riesgo');
    boton('Inspecciones').click();
    await hastaVer('Cada dato vale 30 días.');
    assert.ok(!enPagina().includes('que faltan'));
  });

  it('al pegar cien sedes se ven veinte, con el botón antes de la tabla y el distrito con su nombre', async () => {
    await consola('gestion_riesgo');
    boton('Catálogo de sedes').click();
    await hasta(() => hayBoton('Pegar desde Excel'), 'el catálogo');
    boton('Pegar desde Excel').click();
    await hasta(() => document.getElementById('t-pegar'), 'el cuadro para pegar');
    const filas = Array.from({ length: 100 }, (_, i) => `DEMO-${100 + i}\tLocal ${i}\tagencia\t150118\t-11,94\t-76,70`);
    escribe(document.getElementById('t-pegar'), ['Código\tNombre\tClase\tUbigeo\tLatitud\tLongitud', ...filas].join('\n'));
    const enTabla = () => document.querySelectorAll('[data-linea]').length;
    assert.equal(enTabla(), 20);
    assert.match(enPagina(), /150118 Lurigancho, Lima/);
    const texto = enPagina();
    assert.ok(texto.indexOf('Guardar 100') > 0 && texto.indexOf('Guardar 100') < texto.indexOf('Local 0'));
    boton('Ver todas').click();
    assert.equal(enTabla(), 100);
  });
});
