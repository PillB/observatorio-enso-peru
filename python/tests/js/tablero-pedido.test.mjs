// «Pedir datos» en la página: qué se dice de cada respuesta y hasta cuándo se avisa. node --test python/tests/js/tablero-pedido.test.mjs
import assert from 'node:assert/strict';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const { aLas, avisoDe, frases, pedido } = await import(new URL('pedido.js', JS));

const MIN = 60e3;
const T = Date.parse('2027-01-04T12:10:00Z'); // 07:10 en Lima
const z = (min) => new Date(T + min * MIN).toISOString().replace('.000Z', 'Z');
const dicho = (r) => frases(r, T).join(' ');

test('las horas van en hora de Lima, y la de mañana lo dice', () => {
  assert.equal(aLas(z(5), T), 'las 07:15');
  assert.equal(aLas(z(12 * 60), T), 'las 19:10');
  const noche = Date.parse('2027-01-05T03:00:00Z'); // 22:00 del 4
  assert.equal(aLas('2027-01-05T15:00:00Z', noche), 'mañana a las 10:00');
  assert.equal(aLas('2027-01-05T04:59:00Z', noche), 'las 23:59');
});

test('quien espera la de otro o la de siempre sabe cuándo llega y que no perdió su turno', () => {
  for (const estado of ['programada', 'en-curso']) {
    assert.match(dicho({ estado, hacia: z(14), pidio: true }), /hacia las 07:24\..*Su pedido de las 12 horas sigue disponible/);
    assert.doesNotMatch(dicho({ estado, hacia: z(14) }), /sigue disponible/, 'quien solo mira puede no tenerlo');
  }
  assert.match(dicho({ estado: 'programada', hacia: z(14), pidio: true }), /está en cola/);
  assert.match(dicho({ estado: 'en-curso', hacia: z(-1), pidio: true }), /Ya hay una actualización en curso.*en unos minutos/, 'no promete una hora que ya pasó');
  assert.doesNotMatch(dicho({ estado: 'pedida', hacia: z(5), pidio: true }), /sigue disponible/);
});

test('cada espera dice por qué y desde cuándo', () => {
  const de = (motivo) => dicho({ estado: 'espera', motivo, desde: z(20) });
  assert.match(de('persona'), /Ya pidió.*12 horas.*desde las 07:30/);
  assert.match(de('todos'), /media hora.*desde las 07:30/);
  assert.match(de('fallo'), /no salió.*desde las 07:30/);
});

/** Un documento con esas fuentes: true, al día; false, no respondió. */
const doc = (generadoEn, fuentes = [true, true]) => ({ generadoEn, fuentes: fuentes.map((ok) => ({ clase: 'reporte', estado: ok ? 'ok' : 'sin_dato', datosHasta: ok ? z(0) : null, maxAtrasoHoras: 24 })) });

test('llegar no es traer datos: dice cuántas fuentes están al día', () => {
  const con = (...fuentes) => avisoDe({ datosDe: z(-50), hacia: z(5) }, doc(z(4), fuentes), T + 5 * MIN);
  assert.equal(con(true, true), 'Llegaron los datos nuevos: la lectura es de las 07:14.');
  assert.equal(con(true, false, false), 'Llegó la lectura de las 07:14, con 1 de 3 fuentes al día.');
  assert.equal(con(false, false), 'Llegó la lectura de las 07:14, pero ninguna de las 2 fuentes está al día.');
});

test('el aviso de arriba dura hasta que llega el documento, y dice si no llegó', () => {
  const espera = { datosDe: z(-50), hacia: z(5) };
  const a = (min, generado = z(-50)) => avisoDe(espera, doc(generado), T + min * MIN);
  assert.match(a(0), /en camino\. Los datos nuevos deberían llegar hacia las 07:15/);
  assert.match(a(14.9), /en camino.*en unos minutos/);
  assert.match(a(15), /hacia las 07:15 todavía no llegó/);
  assert.equal(a(20), '');
  assert.match(a(6, z(4)), /Llegaron los datos nuevos: la lectura es de las 07:14/);
  assert.equal(a(9, z(4)), '');
  assert.match(avisoDe({ ...espera, datosDe: null }, doc(z(4)), T + 5 * MIN), /Llegaron/, 'el primero de todos');
});

/** Un pedidor con una ventana de mentira: guarda lo último que se escribió en ella. */
function arma(responde, enPantalla = z(-50)) {
  const caja = { innerHTML: '', focos: 0, focus() { this.focos += 1; }, querySelector: () => null }, pedidos = [], turnos = [];
  const p = pedido({ pide: async (m) => { pedidos.push(m); return responde(m); }, abre: (_, c) => { caja.innerHTML = String(c); }, dialogo: { querySelector: () => caja }, hora: () => T, avisa: () => {}, enPantalla: () => enPantalla, temporizador: { setTimeout: (f) => turnos.push(f), clearTimeout: () => { turnos.length = 0; } } });
  return { p, caja, pedidos, turnos };
}
const e = (mas = {}) => ({ sesion: true, acceso: { pideDatos: true }, docs: { externo: { generadoEn: z(-50) } }, ...mas });

test('el botón sale solo con el permiso y con la sesión abierta', () => {
  const { p } = arma();
  assert.match(String(p.boton(e())), /Pedir datos/);
  assert.equal(String(p.boton(e({ acceso: {} }))), '');
  assert.equal(String(p.boton(e({ sesion: false }))), '');
});

test('un doble toque manda un solo pedido, y al salir no queda nada de esa cuenta', async () => {
  const { p, caja, pedidos } = arma(async () => Response.json({ estado: 'pedida', hacia: z(5), desde: null, datosDe: z(-50) }));
  await Promise.all([p.acciones.pide(), p.acciones.pide()]);
  assert.deepEqual(pedidos, ['POST']);
  assert.match(caja.innerHTML, /Pedido hecho/);
  assert.equal(caja.focos, 1, 'el botón ya no está: el foco no puede caer en la nada');
  assert.equal(p.avisos(e()).length, 1);
  p.olvida();
  assert.deepEqual(p.avisos(e()), []);
});

test('lo que no se entiende, un error o la red cortada nunca se dicen como «pedido hecho»', async () => {
  const calla = async (responde) => { const { p, caja } = arma(responde); await p.acciones.pide(); assert.deepEqual(p.avisos(e()), []); return caja.innerHTML; };
  assert.match(await calla(async () => { throw new TypeError('red'); }), /no se sabe si el pedido salió/);
  assert.match(await calla(async () => new Response('<h1>', { status: 502 })), /no se sabe si el pedido salió/);
  assert.match(await calla(async () => Response.json({ estado: 'algo nuevo' })), /no se sabe/);
  assert.match(await calla(async () => Response.json({ error: 'Su cuenta no puede.' }, { status: 403 })), /Su cuenta no puede/);
  assert.match(await calla(async () => Response.json({ estado: 'fallo' })), /No se pudo pedir.*sigue disponible/s);
});

test('una respuesta que llega después de salir no se dibuja', async () => {
  let suelta;
  const { p, caja } = arma(() => new Promise((ok) => { suelta = () => ok(Response.json({ estado: 'pedida', hacia: z(5) })); }));
  const va = p.acciones.pide();
  await new Promise((ok) => { setTimeout(ok); });
  p.olvida();
  caja.innerHTML = 'otra cosa';
  suelta();
  await va;
  assert.equal(caja.innerHTML, 'otra cosa');
  assert.deepEqual(p.avisos(e()), []);
});

test('la hora de «la lectura que se ve» es la de la pantalla, y dice si ya hay una más nueva', async () => {
  const ve = async (enPantalla, datosDe) => { const { p, caja } = arma(async () => Response.json({ estado: 'lista', hacia: null, desde: null, datosDe }), enPantalla); await p.acciones.datos(); return caja.innerHTML; };
  const vieja = await ve(z(-50), z(-2));
  assert.match(vieja, /La lectura que se ve es <b>de las 06:20<\/b>/);
  assert.match(vieja, /una más nueva, de las 07:08/);
  assert.doesNotMatch(await ve(z(-2), z(-2)), /más nueva/);
  assert.doesNotMatch(await ve(null, null), /La lectura que se ve/);
});

test('quien pidió a la vez que otro vuelve a mirar hasta saber si salió, y se entera si falló', async () => {
  const respuestas = [{ estado: 'en-curso', hacia: null }, { estado: 'en-curso', hacia: null }, { estado: 'espera', motivo: 'fallo', desde: z(2) }];
  const { p, caja, pedidos, turnos } = arma(async () => Response.json(respuestas.shift()));
  await p.acciones.pide();
  assert.match(caja.innerHTML, /Comprobando si salió/);
  assert.doesNotMatch(caja.innerHTML, /en curso|deberían llegar/, 'todavía no se sabe');
  assert.equal(turnos.length, 1);
  await turnos.pop()();
  assert.match(caja.innerHTML, /Comprobando si salió/);
  await turnos.pop()();
  assert.match(caja.innerHTML, /no salió\. Se puede volver a pedir desde las 07:12/);
  assert.deepEqual([pedidos, turnos.length, caja.focos], [['POST', 'GET', 'GET'], 0, 1], 'mirar no pide otra vez, ni sigue, ni mueve el foco');
});

test('si salió la del otro, se le dice cuándo llega y que su turno sigue; al salir de la cuenta deja de mirar', async () => {
  const respuestas = [{ estado: 'en-curso', hacia: null }, { estado: 'en-curso', hacia: z(5), datosDe: z(-50) }, { estado: 'en-curso', hacia: null }];
  const { p, caja, turnos } = arma(async () => Response.json(respuestas.shift()));
  await p.acciones.pide();
  await turnos.pop()();
  assert.match(caja.innerHTML, /en curso.*07:15.*sigue disponible/s);
  assert.equal(p.avisos(e()).length, 1);
  await p.acciones.pide();
  assert.equal(turnos.length, 1);
  p.olvida();
  assert.equal(turnos.length, 0);
});

test('si no se sabe si salió, lo dice y dice que cuenta', () => {
  assert.match(dicho({ estado: 'incierta', hacia: null, pidio: true }), /no se sabe si el pedido salió.*Cuenta como su pedido de las 12 horas/);
});

/** Como arma(), con un botón de verdad en la ventana y un reloj que se puede cancelar. */
function conBoton(responde) {
  const vivos = new Map(), pedidos = [];
  let caja = null, n = 0;
  const abre = (_, c) => {
    let texto = String(c), boton = null;
    const lee = () => { boton = texto.includes('data-pide>') ? { textContent: 'Pedir datos nuevos', setAttribute(k, v) { this[k] = v; } } : null; };
    lee();
    caja = { get innerHTML() { return texto; }, set innerHTML(v) { texto = v; lee(); }, focus() {}, querySelector: () => boton, get boton() { return boton; } };
  };
  const p = pedido({ pide: (m) => { pedidos.push(m); return responde(m); }, abre, dialogo: { querySelector: () => caja }, hora: () => T, avisa: () => {}, enPantalla: () => z(-50),
    temporizador: { setTimeout: (f) => { n += 1; vivos.set(n, f); return n; }, clearTimeout: (id) => vivos.delete(id) } });
  return { p, pedidos, vivos, boton: () => caja.boton, texto: () => caja.innerHTML, pon: (x) => { caja.innerHTML = x; } };
}
const LISTA = { estado: 'lista', hacia: null, desde: null, datosDe: z(-50) };

test('cerrar, abrir otra vez y apretar: la consulta programada no se come el pedido', async () => {
  const respuestas = [{ estado: 'en-curso', hacia: null }, LISTA, { estado: 'pedida', hacia: z(5), datosDe: z(-50) }];
  const v = conBoton(async () => Response.json(respuestas.shift()));
  await v.p.acciones.datos();
  assert.equal(v.vivos.size, 1);
  await v.p.acciones.datos();
  assert.equal(v.vivos.size, 0, 'la de antes se cancela');
  await v.p.acciones.pide();
  assert.deepEqual(v.pedidos, ['GET', 'GET', 'POST']);
  assert.match(v.texto(), /Pedido hecho/);
});

test('un toque con otra pregunta en camino no pide y no deja el botón en «Pidiendo…»', async () => {
  let suelta;
  const respuestas = [async () => Response.json(LISTA), () => new Promise((ok) => { suelta = () => ok(Response.json(LISTA)); })];
  const v = conBoton(() => respuestas.shift()());
  await v.p.acciones.datos();
  const pregunta = v.p.acciones.datos(); // todavía sin respuesta
  v.pon('<button data-pide>');
  await v.p.acciones.pide();
  assert.equal(v.boton().textContent, 'Pedir datos nuevos');
  suelta();
  await pregunta;
  assert.deepEqual(v.pedidos, ['GET', 'GET']);
  assert.equal(v.boton().textContent, 'Pedir datos nuevos');
});

test('si la respuesta a un pedido trae el mismo texto, el botón vuelve a servir', async () => {
  const v = conBoton(async () => Response.json(LISTA));
  await v.p.acciones.datos();
  await v.p.acciones.pide();
  assert.deepEqual([v.pedidos, v.boton().textContent], [['GET', 'POST'], 'Pedir datos nuevos']);
});

test('una lectura demorada se cuenta igual arriba y en la ventana', async () => {
  const doc0 = { ...e(), docs: { externo: doc(z(-50)) } };
  const con = async (ultima) => {
    const respuestas = [{ estado: 'en-curso', hacia: z(-1), datosDe: z(-50) }, ultima], v = conBoton(async () => Response.json(respuestas.shift()));
    await v.p.acciones.datos();
    assert.match(v.p.avisos(doc0)[0], /en camino/);
    await v.p.acciones.datos();
    return v;
  };
  const tarde = await con(LISTA);
  assert.match(tarde.texto(), /se esperaba hacia las 07:09 todavía no llegó/);
  assert.deepEqual(tarde.p.avisos(doc0), [], 'arriba ya no dice que viene');
  const llego = await con({ ...LISTA, datosDe: z(-1) });
  assert.doesNotMatch(llego.texto(), /todavía no llegó/);
  assert.equal(llego.p.avisos(doc0).length, 1, 'llegó al servidor y falta que la página la muestre');
});
