// Lo que la página hace mientras pasa el tiempo: esperar a un servidor colgado, decir la edad de lo que se ve, salir de
// verdad y redibujar sin molestar. Sin navegador: node --test python/tests/js/tablero-vivo.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const { conPlazo, ESPERA, Tarda } = await import(new URL('espera.js', JS));
const { consultor } = await import(new URL('consulta.js', JS));
const { deAyer } = await import(new URL('ayer.js', JS));
const { avances } = await import(new URL('avances.js', JS));
const { avisos } = await import(new URL('avisos.js', JS));
const { pantalla2 } = await import(new URL('pantalla2.js', JS));
const { A_LA_VISTA, ABANDONO, ENTRAN, otros, paraSala, RECUERDO, sala } = await import(new URL('sala.js', JS));
const { salida } = await import(new URL('salida.js', JS));
const { pintor } = await import(new URL('redibujo.js', JS));
const { afuera } = await import(new URL('modelo1.js', JS));
const { esDe } = await import(new URL('tiempo.js', JS));

const ejemplo = (n) => JSON.parse(readFileSync(new URL(`../../../docs/tablero/contrato/ejemplos/${n}.json`, import.meta.url), 'utf8'));
const DOCS = { externo: ejemplo('externo'), interno: ejemplo('interno'), prospectiva: ejemplo('prospectiva') };
const AHORA = Date.parse('2027-01-04T12:10:00Z'); // lunes 4, 07:10 en Lima
const MIN = 60e3, H = 60 * MIN;
const vacia = () => new Promise(setImmediate);
const COLGADO = () => new Promise(() => {});

/** Un reloj que solo avanza cuando se le pide y corre lo que toca, en orden. */
function relojDePrueba(t = AHORA) {
  const turnos = new Map();
  let id = 0;
  const pon = (f, ms, cada) => { turnos.set(++id, { f, cuando: t + ms, cada }); return id; };
  const quita = (k) => { turnos.delete(k); };
  async function avanza(ms) {
    await vacia(); // primero, lo que ya venía en camino
    const fin = t + ms;
    for (;;) {
      const [k, x] = [...turnos].filter(([, y]) => y.cuando <= fin).sort((a, b) => a[1].cuando - b[1].cuando)[0] || [];
      if (!x) break;
      t = x.cuando;
      if (x.cada) x.cuando += x.cada; else turnos.delete(k);
      x.f();
      await vacia();
    }
    t = fin;
  }
  return { ahora: () => t, avanza, setTimeout: (f, ms) => pon(f, ms), setInterval: (f, ms) => pon(f, ms, ms), clearTimeout: quita, clearInterval: quita };
}

const bien = (docs = DOCS) => new Response(JSON.stringify(docs), { headers: { ETag: '"a"' } });

// --- T1: un servidor que se cuelga ---------------------------------------------------------------------------------

test('un pedido colgado se corta a su plazo, también si llegó la respuesta y no su cuerpo', async () => {
  for (const hace of [COLGADO, async () => (await Promise.resolve({ json: COLGADO })).json()]) {
    const reloj = relojDePrueba();
    let senal = null, fin = null;
    conPlazo((s) => { senal = s; return hace(); }, { reloj }).catch((x) => { fin = x; });
    await reloj.avanza(ESPERA - 1);
    assert.deepEqual([fin, senal.aborted], [null, false]);
    await reloj.avanza(1);
    assert.ok(fin instanceof Tarda);
    assert.equal(senal.aborted, true, 'el pedido se suelta: el navegador admite pocos a la vez');
  }
  assert.ok(ESPERA >= 15e3 && ESPERA <= 20e3);
});

/** Un consultor con todo a mano. ``dibujos``: a qué hora se avisó. */
function mesa(responde, mas = {}) {
  const reloj = relojDePrueba(), s = { responde, pedidos: 0, visible: true, dibujos: [] };
  const c = consultor({ pide: (...a) => { s.pedidos += 1; return s.responde(...a); }, visible: () => s.visible, avisa: () => s.dibujos.push(reloj.ahora()), ahora: reloj.ahora, reloj, ...mas });
  return { reloj, s, c };
}

test('colgado: se dice como cualquier falla, conserva lo que había y vuelve a pedir cada minuto', async () => {
  const { reloj, s, c } = mesa(async () => bien());
  await c.consulta();
  c.empieza();
  s.responde = COLGADO;
  await reloj.avanza(MIN + ESPERA);
  assert.equal(c.estado().fallo, 'El servidor no responde');
  assert.deepEqual([c.estado().docs, c.estado().vista], [DOCS, AHORA]);
  assert.equal(s.pedidos, 2);
  await reloj.avanza(3 * MIN);
  assert.equal(s.pedidos, 5);
  s.responde = async () => bien();
  await reloj.avanza(MIN);
  assert.equal(c.estado().fallo, null);
});

test('una respuesta que llega después de su plazo no reemplaza a la que vino luego', async () => {
  const { reloj, s, c } = mesa(async () => bien());
  await c.consulta();
  let tarde = null;
  s.responde = () => new Promise((ok) => { tarde = () => ok(bien({ ...DOCS, externo: { ...DOCS.externo, corte: '2000-01-01T00:00:00Z' } })); });
  c.empieza();
  await reloj.avanza(MIN + ESPERA);
  tarde();
  await vacia();
  assert.equal(c.estado().docs.externo.corte, DOCS.externo.corte);
  assert.equal(c.estado().fallo, 'El servidor no responde');
});

test('salir con una consulta colgada no deja trabada la del que ingresa después', async () => {
  const { reloj, s, c } = mesa(COLGADO);
  c.consulta();
  c.olvida();
  s.responde = async () => bien();
  await c.consulta();
  await reloj.avanza(ESPERA); // vence la primera
  assert.deepEqual([c.estado().sesion, c.estado().fallo], [true, null]);
});

test('lo de ayer y las líneas propias tampoco esperan para siempre', { timeout: 5000 }, async () => {
  let pedidos = 0, t = 0;
  const senales = [];
  const a = deAyer({ pide: (s) => { pedidos += 1; senales.push(s); return COLGADO(); }, avisa() {}, ahora: () => t, espera: 5 });
  await a.sigue(true);
  assert.deepEqual([a.doc(), senales[0].aborted], [null, true]);
  t += 5 * MIN;
  await a.sigue(true);
  assert.equal(pedidos, 2);
  const lista = [{ id: 'uno', titulo: 'uno', documento: 'uno.json', minutos: 60, carga: COLGADO }, { id: 'dos', titulo: 'dos', documento: 'dos.json', minutos: 60, carga: async () => ({ tarjeta: (d) => ({ texto: d ? 'hay' : 'Sin dato', hay: false }) }) }];
  const p = avances({ lista, pide: COLGADO, avisa() {}, registra() {}, espera: 5 });
  await p.sigue(true);
  assert.deepEqual(p.lineas(null, 0).map((x) => x.texto), ['No se pudo leer: no cargó su módulo', 'Sin dato']);
});

// --- T2: la edad de lo que se ve -----------------------------------------------------------------------------------

test('el minuto se cuenta desde el último pedido: quien ingresa o vuelve a la pestaña no espera hasta dos', async () => {
  const { reloj, s, c } = mesa(async () => bien());
  c.empieza();
  await reloj.avanza(30e3); // escribe su clave
  await c.consulta();
  await reloj.avanza(MIN);
  assert.equal(s.pedidos, 2, 'al minuto de ingresar');
  s.visible = false;
  await reloj.avanza(2.5 * MIN);
  s.visible = true;
  await c.vuelve();
  assert.equal(s.pedidos, 3, 'al volver a mirar');
  await reloj.avanza(MIN);
  assert.equal(s.pedidos, 4, 'al minuto de volver');
  await reloj.avanza(3 * MIN);
  assert.equal(s.pedidos, 7, 'un solo turno: nunca más de uno por minuto');
});

test('cada minuto se avisa para redibujar: con el servidor colgado, sin sesión, y no si nadie mira', async () => {
  const { reloj, s, c } = mesa(async () => bien());
  await c.consulta();
  c.empieza();
  s.responde = COLGADO;
  s.dibujos.length = 0;
  await reloj.avanza(10 * MIN);
  const minutos = () => new Set(s.dibujos.map((t) => Math.floor((t - AHORA) / MIN))).size;
  assert.ok(minutos() >= 10, `${minutos()}`);
  s.responde = async () => new Response('{}', { status: 401 });
  await reloj.avanza(MIN);
  assert.equal(c.estado().sesion, false);
  const { pedidos } = s;
  s.dibujos.length = 0;
  await reloj.avanza(10 * MIN);
  assert.deepEqual([s.dibujos.length, s.pedidos], [10, pedidos], 'sin sesión no se pregunta, pero la hora corre');
  s.visible = false;
  await reloj.avanza(5 * MIN);
  assert.equal(s.dibujos.length, 10);
  s.visible = true;
  c.vuelve();
  assert.equal(s.dibujos.length, 11, 'al volver a mirar se pone al día en el acto');
});

test('la lluvia de hace más de 3 horas pasa sola a «Atrasado», sin que llegue nada', () => {
  const docs = { externo: structuredClone(DOCS.externo), interno: null, prospectiva: null };
  for (const f of docs.externo.fuentes) if (f.id.startsWith('senamhi')) f.maxAtrasoHoras = 3;
  const desde = Date.parse('2027-01-04T12:00:00Z');
  const lluvia = (t) => afuera(docs, t).find((f) => f.id === 'lluvia').palabra;
  assert.deepEqual([lluvia(desde + 3 * H), lluvia(desde + 3 * H + MIN)], ['Rojo', 'Atrasado']);
});

const ESTADO = { fallo: null, sesion: true, raros: [], porque: null, vista: AHORA };
test('que la proyección dejó de llegar se avisa a la misma hora en que sus modelos pasan a atrasados', () => {
  const t = Date.parse('2027-01-04T12:10:00Z'), de = (horas) => avisos(ESTADO, { prospectiva: { generadoEn: new Date(t - horas * 3600e3).toISOString() } }, t).filter((x) => x.startsWith('La proyección es de')).length;
  assert.deepEqual([de(24), de(24 + 1 / 3600)], [0, 1]);
});

test('los avisos dicen de cuándo es lo que se ve y hace cuánto no llega nada', () => {
  const dice = (mas, t) => avisos({ ...ESTADO, ...mas }, {}, t);
  assert.deepEqual(dice({}, AHORA + 30 * H), []);
  assert.deepEqual(dice({ fallo: 'El servidor no responde' }, AHORA + 59 * MIN), ['El servidor no responde. Lo que ve es de las 07:10. Se vuelve a intentar cada minuto.']);
  assert.deepEqual(dice({ fallo: 'El servidor respondió 500' }, AHORA + H), ['El servidor respondió 500. Lo que ve es de las 07:10. No llega nada nuevo desde hace 1 h. Se vuelve a intentar cada minuto.']);
  assert.match(dice({ sesion: false, porque: 'vencida' }, AHORA + 26 * H)[0], /^La sesión venció: .* No llega nada nuevo desde hace 26 h\.$/);
});

test('«lo que ve es» de hoy, de ayer o de otro día', () => {
  const t = Date.parse('2027-01-05T06:00:00Z'); // 01:00 del 5 en Lima
  assert.deepEqual(['2027-01-05T05:21:00Z', '2027-01-04T12:10:00Z', '2027-01-02T12:00:00Z'].map((x) => esDe(x, t)), ['de las 00:21', 'de ayer a las 07:10', 'del 2 ene']);
});

// --- T19: salir ----------------------------------------------------------------------------------------------------

const MARCA = 'salida-pendiente-tablero';
function almacenDePrueba() {
  const m = new Map();
  return { getItem: (k) => m.get(k) ?? null, setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k) };
}
function puerta(responde, almacen = almacenDePrueba(), mas = {}) {
  const reloj = relojDePrueba(), s = { responde, pedidos: 0, dicho: [] };
  const p = salida({ pide: (signal) => { s.pedidos += 1; return s.responde(signal); }, dice: (x) => s.dicho.push(x), almacen: () => almacen, reloj, ...mas });
  return { reloj, s, p, almacen };
}
const da = (status, cuerpo = {}) => async () => new Response(JSON.stringify(cuerpo), { status });

test('la marca de salida es la misma de las consolas', () => {
  const consola = readFileSync(new URL('../../../public/admin/salida.js', import.meta.url), 'utf8');
  assert.match(consola, /`salida-pendiente-\$\{sesion\}`/);
  assert.match(readFileSync(new URL('../../../public/admin/tablero.js', import.meta.url), 'utf8'), /sesion: 'tablero'/);
});

for (const [caso, responde] of [['503', da(503)], ['sin red', async () => { throw new TypeError('red'); }], ['colgado', COLGADO], ['409 de otra cosa', da(409)]]) {
  test(`salir con el servidor en falla (${caso}): lo dice, lo recuerda e insiste solo hasta que se cierre`, async () => {
    const { reloj, s, p, almacen } = puerta(responde);
    p.sale();
    assert.deepEqual([s.dicho, almacen.getItem(MARCA)], [['cerrando'], '1'], 'la marca va antes que la respuesta');
    await reloj.avanza(ESPERA);
    assert.equal(s.dicho.at(-1), 'pendiente');
    assert.equal(p.pendiente(), true);
    s.responde = da(200);
    await reloj.avanza(MIN);
    assert.equal(s.dicho.at(-1), 'cerrada');
    assert.deepEqual([p.pendiente(), almacen.getItem(MARCA)], [false, null]);
    const { pedidos } = s;
    await reloj.avanza(5 * MIN);
    assert.equal(s.pedidos, pedidos, 'cerrada, ya no insiste');
  });
}

for (const [caso, responde] of [['200', da(200)], ['401', da(401)], ['409 de otra cuenta', da(409, { otraCuenta: true })]]) {
  test(`salir queda cerrado a la primera con ${caso}`, async () => {
    const { s, p } = puerta(responde);
    await p.sale();
    assert.deepEqual([s.dicho, s.pedidos, p.pendiente()], [['cerrando', 'cerrada'], 1, false]);
  });
}

test('quien ingresa después no pierde su sesión por la salida anterior', async () => {
  const { reloj, s, p, almacen } = puerta(da(503));
  await p.sale();
  let senal = null;
  s.responde = (x) => { senal = x; return COLGADO(); };
  await reloj.avanza(MIN);
  p.suelta(); // empieza a ingresar
  assert.equal(senal.aborted, true);
  p.entro();
  const { pedidos } = s, dicho = [...s.dicho];
  await reloj.avanza(5 * MIN);
  assert.deepEqual([s.pedidos, almacen.getItem(MARCA)], [pedidos, null]);
  assert.deepEqual(s.dicho, dicho, 'el cierre soltado ya no dice nada');
});

test('mientras alguien ingresa, y si otra pestaña ya resolvió la salida, no se manda ningún cierre', async () => {
  let ingresa = false;
  const { reloj, s, p, almacen } = puerta(da(503), almacenDePrueba(), { ocupado: () => ingresa });
  await p.sale();
  ingresa = true;
  await reloj.avanza(2 * MIN);
  assert.equal(s.pedidos, 1);
  ingresa = false;
  almacen.removeItem(MARCA); // la consola, en otra pestaña, ingresó o cerró
  await reloj.avanza(3 * MIN);
  assert.deepEqual([s.pedidos, s.dicho.at(-1)], [1, 'cerrada']);
});

test('con el almacenamiento bloqueado igual insiste', async () => {
  const roto = { getItem() { throw new Error('bloqueado'); }, setItem() { throw new Error('bloqueado'); }, removeItem() { throw new Error('bloqueado'); } };
  const { reloj, s, p } = puerta(da(503), roto);
  await p.sale();
  s.responde = da(200);
  await reloj.avanza(MIN);
  assert.deepEqual([s.pedidos, s.dicho.at(-1)], [2, 'cerrada']);
});

// --- T15: modo sala ------------------------------------------------------------------------------------------------

/** Un televisor de mentira: clases de la página, pantalla completa y eventos. ``almacen``: lo que recuerda el navegador. */
function televisor(almacen = almacenDePrueba()) {
  const reloj = relojDePrueba(), clases = new Set(), oyentes = {}, loc = { hash: '#/' };
  const doc = {
    fullscreenElement: null, querySelector: () => null, addEventListener: (t, f) => { oyentes[t] = f; }, exitFullscreen() { doc.fullscreenElement = null; oyentes.fullscreenchange(); },
    documentElement: { classList: { toggle: (c, si) => (si ? clases.add(c) : clases.delete(c)) }, requestFullscreen: async () => { doc.fullscreenElement = doc.documentElement; oyentes.fullscreenchange(); } },
  };
  let dibujos = 0;
  const s = sala({ redibuja: () => { dibujos += 1; }, expira: () => null, pantalla: () => (loc.hash === '#/viene' ? 2 : 1), loc, doc, reloj, hora: reloj.ahora, almacen: () => almacen });
  return { s, doc, reloj, clases, loc, ocurre: (t, ev = {}) => oyentes[t](ev), dibujos: () => dibujos };
}

test('salir de pantalla completa con Escape termina el modo sala; sin permiso para ella, sigue en la ventana', () => {
  const tv = televisor();
  tv.s.cambia();
  assert.deepEqual([tv.s.activo(), [...tv.clases]], [true, ['tb-sala']]);
  tv.doc.exitFullscreen();
  assert.deepEqual([tv.s.activo(), [...tv.clases]], [false, []]);
  const sin = televisor();
  sin.doc.documentElement.requestFullscreen = async () => { throw new Error('no'); };
  sin.s.cambia();
  sin.ocurre('fullscreenchange'); // la de otro elemento, por ejemplo
  assert.equal(sin.s.activo(), true);
  sin.s.cambia();
  assert.equal(sin.s.activo(), false);
});

test('los controles se guardan a los 4 segundos y vuelven solo si el mouse cambió de lugar o se tocó una tecla', async () => {
  const { s, reloj, clases, ocurre } = televisor();
  ocurre('mousemove', { screenX: 1, screenY: 1 });
  await reloj.avanza(MIN);
  assert.equal(clases.has('tb-quieta'), false, 'fuera de la sala no se esconde nada');
  s.cambia();
  await reloj.avanza(A_LA_VISTA - 1);
  assert.equal(clases.has('tb-quieta'), false);
  await reloj.avanza(1);
  assert.equal(clases.has('tb-quieta'), true);
  ocurre('mousemove', { screenX: 1, screenY: 1 }); // la pantalla cambió debajo de un mouse quieto
  assert.equal(clases.has('tb-quieta'), true);
  ocurre('mousemove', { screenX: 2, screenY: 1 });
  assert.equal(clases.has('tb-quieta'), false);
  await reloj.avanza(A_LA_VISTA);
  ocurre('keydown');
  assert.equal(clases.has('tb-quieta'), false);
  s.cambia();
  await reloj.avanza(MIN);
  assert.equal(clases.size, 0, 'al salir no queda nada escondido');
});

test('en la sala van menos filas, primero las de más nivel, y se dice qué quedó fuera', () => {
  const f = (id, chip, antes = null) => ({ id, chip, antes, lista: [] });
  const v = { filas: [f('impacto', 'sin_dato'), f('lluvia', 'r1'), f('agua', 'conteo'), f('rios', 'atrasado', { rango: 3 }), f('quebradas', 'r2'), f('transporte', 'r3'), f('salud', 'conteo'), f('social', 'conteo')], contraste: { lineas: [1, 2, 3], noCuadran: 3 }, tabla: Array(8).fill(0), zonas: Array(8).fill(0), medidas: [1, 2, 3] };
  const p = paraSala(v);
  assert.deepEqual(p.filas.map((x) => x.id), ['transporte', 'quebradas', 'lluvia', 'rios', 'agua']);
  assert.equal(p.otros, 'Otros 3 temas: 1 sin dato');
  assert.deepEqual([p.contraste.caben, p.caben, p.contraste.lineas.length, v.filas[1].id], [ENTRAN.tarjetas, { tabla: ENTRAN.lluvia, zonas: ENTRAN.zonas, medidas: ENTRAN.medidas }, 3, 'lluvia']);
  const rojo = paraSala({ ...v, filas: ['a', 'b', 'c', 'd', 'e', 'g', 'h', 'i'].map((id, k) => f(id, k === 7 ? 'r2' : 'r3')) });
  assert.equal(rojo.otros, 'Otros 3 temas: 2 en rojo, 1 en naranja');
  assert.equal(paraSala({ ...v, filas: v.filas.slice(0, 5) }).otros, '');
});

test('lo que quedó fuera de la sala no pasa por tranquilo si calla o no tiene dato', () => {
  const f = (chip, antes = null) => ({ chip, antes, lista: [] });
  assert.equal(otros([f('r1'), f('atrasado', { rango: 3 }), f('atrasado'), f('sin_dato'), f('sin_dato')]), 'Otros 5 temas: 1 en amarillo, 1 sin actualizar desde rojo, 1 sin actualizar, 2 sin dato');
  assert.equal(otros([f('r0'), f('conteo')]), 'Otros 2 temas: ninguno en aviso');
  assert.equal(otros([f('sin_dato')]), 'Otro tema: 1 sin dato');
});

test('un estado oficial sin color que no entró en la sala se nombra: ninguna cuenta de niveles lo ve', () => {
  const f = (chip, antes = null) => ({ titulo: 'Otra', chip, antes, lista: [] });
  const enfen = (estado, cambios) => ({ titulo: 'ENFEN', chip: estado === 'vigente' ? 'conteo' : 'atrasado', antes: null, lista: [{ estado, rango: null, nivel: { rango: null, texto: 'Alerta de El Niño Costero' } }], ...cambios });
  assert.equal(otros([f('conteo'), enfen('vigente'), f('sin_dato'), f('sin_dato')]), 'ENFEN: Alerta de El Niño Costero. Otros 3 temas: 2 sin dato');
  assert.equal(otros([f('sin_dato'), enfen('atrasado')]), 'ENFEN: Alerta de El Niño Costero, sin actualizar. Otro tema: 1 sin dato', 'viejo se dice, y no se cuenta otra vez entre los que callan');
  assert.equal(otros([enfen('vigente')]), 'ENFEN: Alerta de El Niño Costero');
  assert.equal(otros([{ ...enfen('vigente'), lista: ['vigente', 'atrasado'].flatMap((x) => enfen(x).lista) }]), 'ENFEN: Alerta de El Niño Costero. ENFEN: Alerta de El Niño Costero, sin actualizar', 'de un tema con dos estados se dicen los dos');
  // Si a ese tema otra fuente le da un nivel, o le falta una, eso se cuenta además de nombrar el estado.
  for (const [cambios, dice] of [[{ chip: 'r2' }, '1 en naranja'], [{ chip: 'atrasado', antes: { rango: 3 } }, '1 sin actualizar desde rojo'], [{ chip: 'sin_dato' }, '1 sin dato']])
    assert.equal(otros([enfen('vigente', cambios)]), `ENFEN: Alerta de El Niño Costero. Otro tema: ${dice}`);
  // Un nivel con su color o un número sin nivel no son estados sin color.
  assert.equal(otros([{ ...f('r1'), lista: [{ estado: 'vigente', rango: 1, nivel: { rango: 1, texto: 'Aviso amarillo' } }, { estado: 'vigente', rango: null, nivel: null }] }]), 'Otro tema: 1 en amarillo');
});

test('en la sala, «Lo que viene» dice de cuántas zonas y medidas son las que muestra', () => {
  const zona = (k) => ({ codigo: `${k}`, nombre: `Zona ${k}`, dias: [], semana: null, viene: '', expuesto: '', capacidad: '', recuperar: '' });
  const medida = (k) => ({ titulo: `Medida ${k}`, estado: 'en_curso', plazo: 'corto', area: 'seguridad', vence: '2027-01-03', vencida: k === 3 });
  const v = { filas: [], contraste: {}, tabla: Array.from({ length: 24 }, (_, k) => zona(k)), dias: [], zonas: Array.from({ length: 23 }, (_, k) => zona(k)), modelos: [], medidas: [1, 2, 3].map(medida), senales: [], avances: [], corrida: null, demo: {}, hayInterno: true };
  const cuenta = (x) => ['data-tabla>Ver las 24 zonas', 'data-zonas>Ver las 23 zonas', 'Ver las 3<', '<li>', 'data-zona='].map((s) => String(pantalla2(x, AHORA)).split(s).length - 1);
  assert.deepEqual(cuenta(v), [1, 1, 0, 3, 6 + 3]);
  assert.deepEqual(cuenta(paraSala(v)), [1, 1, 1, ENTRAN.medidas, ENTRAN.lluvia + ENTRAN.zonas]);
});

test('una pausa se dice en la cabecera, y lo que alguien dejó en pausa o abierto se suelta a los 15 minutos sin uso', async () => {
  const { s, doc, reloj, loc, ocurre } = televisor();
  const ventana = { close() { doc.querySelector = () => null; } };
  s.cambia();
  s.pausa();
  assert.match(s.avisos(reloj.ahora())[0], /^En pausa desde las 07:10: no cambia de pantalla\. Sigue sola tras 15 minutos sin uso\.$/);
  doc.querySelector = () => ventana;
  await reloj.avanza(ABANDONO - MIN);
  assert.deepEqual([s.pausado(), loc.hash], [true, '#/']);
  ocurre('keydown'); // hay alguien: se cuenta de nuevo
  await reloj.avanza(ABANDONO - MIN);
  assert.deepEqual([s.pausado(), doc.querySelector(), loc.hash], [true, ventana, '#/']);
  await reloj.avanza(MIN);
  assert.deepEqual([s.pausado(), doc.querySelector(), s.avisos(reloj.ahora())], [false, null, []]);
});

test('un televisor que se recarga vuelve a la sala y gira; quien salió de ella no, ni con el almacenamiento bloqueado', async () => {
  const almacen = almacenDePrueba();
  televisor(almacen).s.cambia();
  const otra = televisor(almacen);
  otra.s.sigue(true);
  assert.deepEqual([otra.s.activo(), otra.clases.has('tb-sala'), otra.doc.fullscreenElement], [true, true, null]);
  await otra.reloj.avanza(MIN / 2);
  assert.equal(otra.loc.hash, '#/viene');
  otra.s.cambia();
  assert.equal(almacen.getItem(RECUERDO), null);
  const tercera = televisor(almacen);
  tercera.s.sigue(true);
  assert.equal(tercera.s.activo(), false);
  const falla = () => { throw new Error('bloqueado'); };
  const rota = televisor({ getItem: falla, setItem: falla, removeItem: falla });
  rota.s.sigue(true);
  assert.equal(rota.s.activo(), false);
  rota.s.cambia();
  assert.equal(rota.s.activo(), true);
});

test('en el ingreso y en lo público la sala espera: no cambia de página, no esconde nada y sigue al volver', async () => {
  const almacen = almacenDePrueba();
  almacen.setItem(RECUERDO, '1');
  const { s, reloj, loc, clases } = televisor(almacen);
  loc.hash = '#/publico/tormentas';
  s.sigue(false);
  await reloj.avanza(MIN);
  assert.deepEqual([loc.hash, [...clases], s.activo()], ['#/publico/tormentas', [], false]);
  loc.hash = '#/';
  s.sigue(true); // ingresó
  await reloj.avanza(A_LA_VISTA);
  assert.deepEqual([s.activo(), [...clases]], [true, ['tb-sala', 'tb-quieta']]);
  s.pausa();
  s.sigue(true); // cada dibujo lo repite
  assert.equal(s.pausado(), true);
  s.pausa();
  s.sigue(false); // salió, o venció la sesión
  await reloj.avanza(MIN / 2); // un solo turno: con dos, volvería a la misma
  assert.deepEqual([loc.hash, [...clases]], ['#/', []]);
  s.sigue(true);
  await reloj.avanza(MIN / 2);
  assert.deepEqual([loc.hash, clases.has('tb-sala')], ['#/viene', true]);
  s.cambia();
  s.sigue(false);
  s.sigue(true);
  assert.equal(s.activo(), false, 'quien salió de la sala no vuelve a ella');
});

// --- T7: redibujar -------------------------------------------------------------------------------------------------

/** Lo mínimo de un documento para probar el redibujo: nodos con hijos, atributos y foco. */
class Nodo {
  constructor(nombre, atributos = {}, ...hijos) {
    Object.assign(this, { nodeName: nombre, nodeType: nombre === '#text' ? 3 : 1, nodeValue: null, padre: null, childNodes: [], attributes: Object.entries(atributos).map(([name, value]) => ({ name, value })) });
    this.append(...hijos);
  }

  hasAttribute(n) { return this.attributes.some((a) => a.name === n); }
  getAttribute(n) { return this.attributes.find((a) => a.name === n)?.value ?? null; }
  removeAttribute(n) { this.attributes = this.attributes.filter((a) => a.name !== n); }
  setAttribute(n, value) { this.removeAttribute(n); this.attributes.push({ name: n, value }); }
  append(...l) { for (const h of l) { h.remove(); h.padre = this; this.childNodes.push(h); } }
  remove() { if (this.padre) this.padre.childNodes = this.padre.childNodes.filter((x) => x !== this); this.padre = null; }
  replaceWith(n) { n.remove(); const l = this.padre.childNodes; l[l.indexOf(this)] = n; n.padre = this.padre; this.padre = null; }
  replaceChildren() { for (const h of [...this.childNodes]) h.remove(); }
  todo() { return [this, ...this.childNodes.flatMap((h) => h.todo())]; }
  contains(n) { return this.todo().includes(n); }
  texto() { return this.nodeType === 3 ? this.nodeValue : this.childNodes.map((h) => h.texto()).join(''); }
  isEqualNode(o) { return JSON.stringify(this.forma()) === JSON.stringify(o.forma()); }
  forma() { return [this.nodeName, this.nodeValue, [...this.attributes].sort((a, b) => a.name.localeCompare(b.name)), this.childNodes.map((h) => h.forma())]; }
  querySelector(sel) { const [, n, v] = /^\[([\w-]+)="(.*)"\]$/.exec(sel); return this.todo().find((x) => x.nodeType === 1 && x.getAttribute(n) === v) || null; }
  focus() { let n = this; while (n.padre) n = n.padre; n.doc.activeElement = this; }
}
const t = (texto) => Object.assign(new Nodo('#text'), { nodeValue: texto });
globalThis.CSS ??= { escape: (x) => x };

/** Una pantalla con una lista de botones y un detalle plegado. */
function hoja(tema, temas, texto) {
  return [new Nodo('DIV', { 'data-pantalla': '3' },
    new Nodo('NAV', {}, ...temas.map((x) => new Nodo('A', { href: `#/detalle/${x}`, ...(x === tema ? { 'aria-current': 'page' } : {}) }, t(x)))),
    new Nodo('SECTION', { 'data-tema': tema }, new Nodo('H2', {}, t(tema)), new Nodo('DETAILS', {}, new Nodo('SUMMARY', {}, t(texto)))))];
}
/** La página de mentira: ``pinta(nodos)`` como si fueran el HTML de la plantilla. */
function pagina() {
  const raiz = new Nodo('MAIN'), doc = { activeElement: null, createElement: () => ({ set innerHTML(k) { this.content = new Nodo('#frag', {}, ...armados.get(k)); } }) };
  const armados = new Map(), p = pintor(raiz, doc);
  raiz.doc = doc;
  const pinta = (clave, nodos) => { armados.set(clave, nodos); return p.pinta(clave); };
  return { raiz, doc, p, pinta, de: (nombre) => raiz.todo().find((n) => n.nodeName === nombre) };
}

test('el mismo HTML no toca la página, y uno que cambia un texto conserva los elementos, lo abierto y el foco', () => {
  const { raiz, doc, pinta, de } = pagina();
  assert.equal(pinta('a', hoja('lluvia', ['lluvia', 'rios'], '20 lugares')), true);
  assert.equal(pinta('a', []), false);
  const abierto = de('DETAILS'), enlace = de('A');
  abierto.setAttribute('open', '');
  abierto.scrollLeft = 80;
  enlace.focus();
  pinta('b', hoja('lluvia', ['lluvia', 'rios'], '21 lugares'));
  assert.equal(raiz.texto(), 'lluviarioslluvia21 lugares');
  assert.ok(de('DETAILS') === abierto && abierto.hasAttribute('open') && abierto.scrollLeft === 80);
  assert.ok(doc.activeElement === enlace && raiz.contains(enlace));
});

test('al elegir otro tema el enlace sigue con el foco y el tema nuevo sale plegado', () => {
  const { raiz, doc, pinta, de } = pagina();
  pinta('a', hoja('lluvia', ['lluvia', 'rios'], '20 lugares'));
  de('DETAILS').setAttribute('open', '');
  const rios = raiz.querySelector('[href="#/detalle/rios"]');
  rios.focus();
  pinta('b', hoja('rios', ['lluvia', 'rios'], '3 lugares'));
  assert.ok(doc.activeElement === rios && raiz.contains(rios));
  assert.deepEqual([rios.getAttribute('aria-current'), raiz.querySelector('[href="#/detalle/lluvia"]').getAttribute('aria-current')], ['page', null]);
  assert.equal(de('DETAILS').hasAttribute('open'), false);
});

test('si el elemento con foco cambió de lugar, el foco lo sigue; lo que sobra se quita', () => {
  const { raiz, doc, pinta } = pagina();
  const boton = (x) => new Nodo('BUTTON', { 'data-zona': x }, t(x));
  pinta('a', [boton('20'), boton('24'), boton('14')]);
  raiz.querySelector('[data-zona="24"]').focus();
  pinta('b', [boton('24'), boton('20')]);
  assert.deepEqual([raiz.texto(), doc.activeElement.getAttribute('data-zona'), raiz.contains(doc.activeElement)], ['2420', '24', true]);
});
