// Lo que dicen las dos pantallas y la consulta de cada minuto, sin navegador: node --test python/tests/js/tablero-pantallas.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const { aceptar, consultor, vacio } = await import(new URL('consulta.js', JS));
const { deAyer } = await import(new URL('ayer.js', JS));
const { agencias, enSuZona, peligros } = await import(new URL('modelo3.js', JS));
const { adentro, afuera, conAyer, fuentesAlDia, personas, titular } = await import(new URL('modelo1.js', JS));
const { comprobado, corridaDe, lluvia, medidas, proximo, semana, senales, zonas } = await import(new URL('modelo2.js', JS));
const { ms } = await import(new URL('tiempo.js', JS));
const { sala } = await import(new URL('sala.js', JS));
const { detalleDimension, pantalla1 } = await import(new URL('pantalla1.js', JS));
const { detalleVerificacion } = await import(new URL('pantalla2.js', JS));

const ejemplo = (n) => JSON.parse(readFileSync(new URL(`../../../docs/tablero/contrato/ejemplos/${n}.json`, import.meta.url), 'utf8'));
const DOCS = { externo: ejemplo('externo'), interno: ejemplo('interno'), prospectiva: ejemplo('prospectiva') };
const copia = () => structuredClone(DOCS);
const AHORA = Date.parse('2027-01-04T12:10:00Z');
const MIN = 60e3, H = 3600e3;

// --- Consulta: 3.0.3 y 3.7.3 ---------------------------------------------------------------------------------------

/** Un consultor con reloj y servidor de mentira. ``avanza`` mueve el reloj minuto a minuto y dispara el turno. */
function armado({ expira } = {}) {
  const s = { t: AHORA, visible: true, pedidos: [], turno: null, responde: () => bien() };
  const reloj = { setInterval: (f) => { s.turno = f; return 1; }, clearInterval: () => { s.turno = null; } };
  const c = consultor({
    pide: async (etag) => { s.pedidos.push(etag); return s.responde(etag); },
    visible: () => s.visible, avisa: () => {}, expira, ahora: () => s.t, reloj,
  });
  const avanza = async (min) => { for (let i = 0; i < min; i++) { s.t += MIN; s.turno?.(); await new Promise(setImmediate); } };
  return { s, c, avanza };
}
const bien = (docs = DOCS) => new Response(JSON.stringify(docs), { headers: { ETag: '"a"' } });
const falla = (status) => new Response('{}', { status });

for (const [caso, llega] of [['con datos', (ok) => ok(bien())], ['sin red', (_, no) => no(new Error('red'))]]) {
  test(`salir con una consulta en camino (${caso}): la respuesta no devuelve lo interno`, async () => {
    const { s, c } = armado();
    await c.consulta();
    let suelta = null;
    s.responde = () => new Promise((ok, no) => { suelta = () => llega(ok, no); });
    const enCamino = c.consulta();
    c.olvida();
    suelta();
    await enCamino;
    const { docs, sesion, fallo } = c.estado();
    assert.deepEqual([docs, sesion, fallo], [vacio(), false, null]);
    s.responde = () => bien();
    await c.consulta();
    assert.equal(c.estado().sesion, true, 'quien vuelve a ingresar sí recibe datos');
  });
}

test('oculta 10 minutos no pide nada; al volver, una sola vez', async () => {
  const { s, c, avanza } = armado();
  await c.consulta();
  c.empieza();
  await avanza(3);
  assert.equal(s.pedidos.length, 4);
  s.visible = false;
  await avanza(10);
  assert.equal(s.pedidos.length, 4);
  s.visible = true;
  await Promise.all([c.vuelve(), c.vuelve()]);
  assert.equal(s.pedidos.length, 5);
});

test('sin sesión no pregunta cada minuto, y sin red en el primer intento vuelve a probar', async () => {
  const { s, c, avanza } = armado();
  c.empieza();
  await avanza(3);
  assert.equal(s.pedidos.length, 0);
  s.responde = () => { throw new Error('red'); };
  await c.consulta();
  await avanza(1);
  assert.equal(s.pedidos.length, 2);
  s.responde = () => falla(401);
  await avanza(5);
  assert.equal(s.pedidos.length, 3);
});

test('manda el ETag y un 304 conserva los documentos', async () => {
  const { s, c } = armado();
  await c.consulta();
  s.responde = () => new Response(null, { status: 304 });
  s.t += MIN;
  await c.consulta();
  assert.deepEqual(s.pedidos, [null, '"a"']);
  assert.equal(c.estado().docs.interno.schema, 'tablero-interno/1');
  assert.equal(c.estado().ultima, AHORA + MIN);
});

for (const [nombre, responde, dice] of [['500', () => falla(500), /500/], ['sin red', () => { throw new Error('red'); }, /conexión/]]) {
  test(`${nombre}: lo dice y conserva los tres documentos con su hora`, async () => {
    const { s, c } = armado();
    await c.consulta();
    s.responde = responde;
    s.t += MIN;
    await c.consulta();
    const e = c.estado();
    assert.match(e.fallo, dice);
    assert.deepEqual([e.docs, e.ultima, e.sesion], [DOCS, AHORA, true]);
  });
}

for (const [status, porque] of [[401, 'vencida'], [403, 'permiso']]) {
  test(`${status}: lo interno sale de la memoria y lo público queda`, async () => {
    const { s, c } = armado();
    await c.consulta();
    s.responde = () => falla(status);
    await c.consulta();
    const { docs, sesion, porque: dicho } = c.estado();
    assert.deepEqual([docs.interno, sesion, dicho], [null, false, porque]);
    assert.ok(docs.externo && docs.prospectiva);
  });
}

test('sin red, lo interno se oculta a la hora en que vence la sesión, no antes', async () => {
  const { s, c, avanza } = armado({ expira: () => AHORA + 30 * MIN });
  await c.consulta();
  c.empieza();
  s.responde = () => { throw new Error('red'); };
  await avanza(29);
  assert.ok(c.estado().docs.interno);
  await avanza(1);
  assert.equal(c.estado().docs.interno, null);
});

test('una pestaña oculta también suelta lo interno al vencer', async () => {
  const { s, c, avanza } = armado({ expira: () => AHORA + 5 * MIN });
  await c.consulta();
  c.empieza();
  s.visible = false;
  await avanza(5);
  assert.equal(c.estado().docs.interno, null);
});

test('un documento de versión 2 no reemplaza al anterior y se avisa cuál', () => {
  const nuevo = { ...copia(), externo: { schema: 'tablero-externo/2' }, prospectiva: null };
  const { docs, raros } = aceptar(DOCS, nuevo);
  assert.deepEqual(raros, ['externo']);
  assert.equal(docs.externo, DOCS.externo);
  assert.equal(docs.prospectiva, DOCS.prospectiva);
  assert.deepEqual(aceptar(vacio(), nuevo).docs.externo, null);
});

// --- Pantalla 1: 3.5 -----------------------------------------------------------------------------------------------

const fila = (docs, id, t = AHORA) => afuera(docs, t).find((f) => f.id === id);
const PLANTILLA = DOCS.externo.indicadores.find((i) => i.id === 'aviso-lluvia:20');
/** Un aviso de lluvia sintético: [código, nombre, nivel, rango, estado]. */
function aviso([codigo, nombre, nivel, rango, estado = 'vigente']) {
  return { ...structuredClone(PLANTILLA), id: `aviso-lluvia:${codigo}`, ambito: { nivel, codigo, nombre }, estado, nivel: rango === null ? null : { ...PLANTILLA.nivel, rango } };
}
const conAvisos = (...lista) => { const d = copia(); d.externo.indicadores = lista.map(aviso); return d; };

const TALARA = ['2007', 'Talara', 'provincia', 3], PIURA = ['20', 'Piura', 'departamento', 1], TUMBES = ['24', 'Tumbes', 'departamento', 1];
const LUGARES = [
  ['solo una provincia', [PIURA, TALARA], 'Rojo', 'Talara (Piura)'],
  ['el departamento sale rojo por una provincia', [['20', 'Piura', 'departamento', 3], TALARA, ['2001', 'Piura', 'provincia', 1]], 'Rojo', 'Talara (Piura)'],
  ['dos de tres provincias', [['20', 'Piura', 'departamento', 3], TALARA, ['2001', 'Piura', 'provincia', 3], ['2002', 'Ayabaca', 'provincia', 1]], 'Rojo', 'Piura (2 de 3 provincias)'],
  ['todas', [['20', 'Piura', 'departamento', 3], TALARA, ['2001', 'Piura', 'provincia', 3]], 'Rojo', 'Piura'],
  ['nadie en aviso', [['20', 'Piura', 'departamento', 0]], 'Sin peligro', 'Ninguna zona con aviso'],
];
for (const [caso, lista, palabra, texto] of LUGARES) {
  test(`dónde: ${caso}`, () => {
    const f = fila(conAvisos(...lista), 'lluvia');
    assert.deepEqual([f.palabra, f.texto], [palabra, texto]);
  });
}

test('un aviso que no se pudo leer se nombra aunque otra zona tenga nivel', () => {
  const f = fila(conAvisos(TUMBES, ['20', 'Piura', 'departamento', null, 'sin_dato']), 'lluvia');
  assert.deepEqual([f.texto, f.falta], ['Tumbes', 'Piura']);
});

test('todo en verde con un aviso sin leer no es «sin peligro»', () => {
  const f = fila(conAvisos(['24', 'Tumbes', 'departamento', 0], ['20', 'Piura', 'departamento', null, 'sin_dato']), 'lluvia');
  assert.deepEqual([f.chip, f.palabra], ['sin_dato', 'Incompleto']);
});

test('una estación de río que calla en rojo no desaparece', () => {
  const d = copia(), rio = d.externo.indicadores.find((i) => i.dimension === 'rios');
  const muda = { ...structuredClone(rio), id: 'rio-estacion:X', ambito: { nivel: 'estacion', codigo: 'X', nombre: 'Puente demo' }, nivel: { ...rio.nivel, rango: 3 }, estado: 'atrasado' };
  d.externo.indicadores.push(muda);
  assert.equal(fila(d, 'rios').falta, 'Puente demo, que estaba en rojo');
});

test('el nivel registrado a mano en un lugar no toma el número de otro', () => {
  const d = copia();
  d.externo.indicadores = [{ ...structuredClone(PLANTILLA), id: 'embalse:X', dimension: 'agua', unidad: '%', valor: 72.5, nivel: null, ambito: { nivel: 'punto', codigo: 'X', nombre: 'Embalse demo (Arequipa)' } }];
  const f = fila(d, 'agua');
  assert.deepEqual([f.palabra, f.cifra], ['Naranja', 'Corte de agua potable en el distrito (ejemplo)']);
});

test('con la fuente del nivel atrasada, un conteo de otra no la tapa', () => {
  const d = conAvisos(['20', 'Piura', 'departamento', 3, 'atrasado']);
  d.externo.indicadores.push({ ...structuredClone(PLANTILLA), id: 'umbral-lluvia:PE', fuente: 'senamhi-umbrales', unidad: 'estaciones', valor: 2, nivel: null, ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' } });
  assert.equal(fila(d, 'lluvia').chip, 'atrasado');
});

test('un robot detenido: a las 48 horas ninguna fila conserva color de una fuente automática', () => {
  const d = { ...copia(), interno: null };
  assert.ok(afuera(d, AHORA).some((f) => /^r\d/.test(f.chip)));
  assert.deepEqual(afuera(d, AHORA + 48 * H).filter((f) => /^r\d/.test(f.chip)).map((f) => f.id), []);
  assert.equal(fuentesAlDia(d.externo, AHORA + 48 * H).bien, 0);
});

test('clientes y cajeros: un hueco nunca es cero', () => {
  const con = (valores) => {
    const d = copia();
    const l = d.interno.registros.filter((r) => r.tipo === 'continuidad');
    l.forEach((r, k) => { r.corte = '2027-01-04T12:00:00Z'; r.clientesImpactados = valores[k] ?? null; });
    return adentro(d.interno, AHORA)[0].extra;
  };
  assert.match(con([]), /impactados: sin dato/);
  assert.match(con([600, null]), /impactados: al menos 600/);
  assert.match(con([0, null]), /impactados: 0 en lo reportado, faltan 2 datos/);
});

test('salud: suprimido se lee «menos de 5» y desconocido, «sin dato»', () => {
  const r = (enfermos, suprimido) => ({ enfermos, suprimido });
  assert.equal(personas([r(null, true)], 'enfermos'), 'menos de 5');
  assert.equal(personas([r(12, false), r(null, true)], 'enfermos'), 'más de 12');
  assert.equal(personas([r(null, false)], 'enfermos'), 'sin dato');
  assert.equal(personas([r(12, false), r(null, false)], 'enfermos'), 'al menos 12');
  assert.equal(personas([r(0, false)], 'enfermos'), '0');
});

const frase = (d, c = { noCuadran: 0, cuadran: 3, faltan: 0 }) => titular(afuera(d, AHORA), c);
test('el titular dice qué parte está en rojo y no afirma calma sin datos', () => {
  assert.equal(frase({ ...conAvisos(PIURA, TALARA), interno: null }), 'Rojo en Talara (Piura) por lluvia; nada se contradice');
  assert.match(frase({ externo: null, interno: null, prospectiva: null }), /^Faltan datos para decir/);
});

test('«nada se contradice» solo si se pudo comparar todo', () => {
  const fin = (noCuadran, cuadran, faltan) => frase(DOCS, { noCuadran, cuadran, faltan }).split('; ').at(-1);
  assert.deepEqual([fin(0, 2, 0), fin(0, 2, 3), fin(0, 0, 1), fin(0, 0, 0), fin(1, 0, 3)],
    ['nada se contradice', '3 comparaciones sin dato', 'una comparación sin dato', 'nada que comparar todavía', 'un dato no cuadra']);
});

test('un total del país que falta se ve de entrada, aunque haya más lugares de los que se muestran', () => {
  const base = { nombre: 'x', valor: 1, unidad: 'casos', nivel: null, rango: null, estado: 'vigente', clase: 'reporte', institucion: 'CDC', datosHasta: null };
  const lista = [
    ...Array.from({ length: 60 }, (_, n) => ({ ...base, id: `d${n}`, ambito: { nivel: 'departamento', nombre: `Dep ${n}` } })),
    { ...base, id: 'pais', valor: null, estado: 'sin_dato', motivo: 'no llegó', ambito: { nivel: 'nacional', nombre: 'Perú' } },
    { ...base, id: 'rojo', rango: 3, nivel: { rango: 3, texto: 'Rojo' }, ambito: { nivel: 'departamento', nombre: 'Tumbes' } },
  ];
  const [deEntrada, plegado] = detalleDimension({ lista, texto: '' }, AHORA).toString().split('<details');
  const ids = [...deEntrada.matchAll(/data-id="(\w+)"/g)].map((m) => m[1]);
  assert.deepEqual([ids[0], ids.includes('pais'), ids.length < lista.length], ['rojo', true, true]);
  assert.doesNotMatch(plegado, /data-id="pais"/);
});

test('lo plegado de un tema dice cuántos hay en cada nivel', () => {
  const lugar = (k, rango, estado = 'vigente') => ({ ...structuredClone(PLANTILLA), id: `aviso-lluvia:${1000 + k}`, ambito: { nivel: 'provincia', codigo: String(1000 + k), nombre: `P${k}` }, rango, estado });
  const lista = [...Array.from({ length: 60 }, (_, k) => lugar(k, 3)), ...Array.from({ length: 5 }, (_, k) => lugar(100 + k, null, 'sin_dato'))];
  assert.match(detalleDimension({ lista, texto: '' }, AHORA).toString(), /Ver los otros 25 lugares: 20 en rojo, 5 sin dato</);
});

test('las notas y nombres con código adentro salen escapados', () => {
  const X = '<img src=x onerror=alert(1)>', d = copia();
  for (const s of d.interno.registros) if (s.tipo === 'sede') s.nombre = X;
  for (const i of d.externo.indicadores) i.ambito.nombre = X;
  const linea = { resultado: 'no_cuadra', titulo: X, accion: X, incluye: [1], evidencias: [{ lado: 'Adentro', texto: X, fuente: X, hora: null }] };
  const html = pantalla1({ filas: afuera(d, AHORA), bloques: adentro(d.interno, AHORA), contraste: { lineas: [linea], cuadran: 0, faltan: 0 }, proximo: null, demo: {} }, AHORA).toString();
  assert.ok(html.includes('&lt;img') && !html.includes('<img'));
});

// --- Pantalla 2: 3.6 -----------------------------------------------------------------------------------------------

const BASE = DOCS.prospectiva.pronosticos.find((x) => x.peligro === 'lluvia');
const pron = (dia, fuerte, extrema, codigo = '20', nombre = 'Piura') => ({
  ...structuredClone(BASE), dia, ambito: { nivel: 'departamento', codigo, nombre },
  probabilidades: [['lluvia24h>20mm', fuerte], ['lluvia24h>50mm', extrema]].map(([evento, p]) => ({ evento, p, pVecindad: null })),
});
const conPron = (...l) => ({ ...copia(), prospectiva: { ...copia().prospectiva, pronosticos: l } });

test('días 8 a 14: un pico el día 11 se dice como semana, nunca como fecha', () => {
  const [z] = lluvia(conPron(pron('2027-01-05', 0.1, 0), pron('2027-01-14', 0.1, 0), pron('2027-01-15', 0.7, 0.3)), AHORA);
  assert.deepEqual(z.semana, { palabra: 'Probable', rango: 'entre 10 y 70 % cada día' });
  assert.doesNotMatch(JSON.stringify(z.semana), /15|vie/);
  assert.equal(z.max, 0.1);
});

test('la semana sin ningún pronóstico no es «poco probable»', () => assert.equal(semana([]), null));

test('un pronóstico de hace dos días no corre los días: ayer ya no se muestra', () => {
  const d = conPron(pron('2027-01-03', 0.9, 0.9), pron('2027-01-05', 0.3, 0.1));
  const [z] = lluvia(d, AHORA);
  assert.deepEqual(z.dias.map((c) => c && c.fuerte), [null, 0.3, null, null, null, null, null, null]);
});

test('27 % de pasar de 50 mm se marca con el corte provisional de 0,2 y 19 % no', () => {
  const [z] = lluvia(conPron(pron('2027-01-05', 0.74, 0.27), pron('2027-01-06', 0.74, 0.19)), AHORA);
  assert.deepEqual(z.dias.slice(1, 3).map((c) => c.actua), [true, false]);
});

test('zonas: manda la probabilidad y, a igual banda, donde falta más capacidad', () => {
  const d = conPron(pron('2027-01-05', 0.7, 0, '14', 'Lambayeque'), pron('2027-01-05', 0.25, 0, '24', 'Tumbes'), pron('2027-01-05', 0.21, 0, '20', 'Piura'));
  d.interno.registros.find((r) => r.tipo === 'continuidad' && r.sede === 'DEMO-01').corte = '2027-01-04T12:00:00Z';
  const orden = zonas(d, AHORA).map((z) => [z.nombre, z.perdida]);
  assert.equal(orden[0][0], 'Lambayeque');
  assert.ok(orden.findIndex(([n]) => n === 'Piura') < orden.findIndex(([n]) => n === 'Tumbes'), JSON.stringify(orden));
});

const conDocs = (cambia) => { const d = copia(); cambia(d); return d; };
const departamento = (codigo, nombre) => ({ nivel: 'departamento', codigo, nombre });

test('dos ciudades del mismo departamento son dos zonas de lluvia y una fila de riesgo, con la ciudad más probable', () => {
  const d = conPron(pron('2027-01-05', 0.3, 0.1, '200101', 'Piura'), pron('2027-01-06', 0.6, 0.2, '200401', 'Chulucanas'));
  assert.deepEqual(lluvia(d, AHORA).map((z) => z.nombre), ['Chulucanas', 'Piura']);
  const filas = zonas(d, AHORA).filter((z) => z.codigo === '20');
  assert.equal(filas.length, 1);
  assert.match(filas[0].viene, /^60 % de más de 20 mm el mié 6 en Chulucanas/);
});

test('lo expuesto es lo del nivel más alto, no lo más numeroso', () => {
  const e = (que, cantidad, total, nivelMinimo, dia) => ({ ambito: departamento('20', 'Piura'), dia, que, cantidad, total, nivelMinimo, fuente: 'senamhi-sonics' });
  const d = conDocs((x) => { x.prospectiva.expuestos = [e('establecimientos_salud', 300, 709, 1, '2027-01-05'), e('establecimientos_salud', 10, 709, 3, '2027-01-06'), e('km_vias', 43.5, 1782.7, 3, '2027-01-06'), e('km_vias', 900, 1782.7, 2, '2027-01-07')]; });
  const [z] = zonas(d, AHORA).filter((x) => x.codigo === '20');
  assert.equal(z.expuesto, 'Junto a ríos en rojo: 10 de 709 centros de salud y 44 de 1783 km de vía');
});

test('lo expuesto distingue «nada», «no llegó» y «ya venció»', () => {
  const rio = DOCS.prospectiva.pronosticos.find((p) => p.fuente === 'senamhi-sonics');
  const lee = (estado, ...dias) => zonas(conDocs((x) => {
    x.prospectiva.expuestos = [];
    x.prospectiva.pronosticos = [pron('2027-01-05', 0.5, 0.1), ...dias.map((dia) => ({ ...rio, dia }))];
    x.prospectiva.corridas.find((c) => c.fuente === 'senamhi-sonics').estado = estado;
  }), AHORA)[0].expuesto;
  assert.deepEqual([lee('ok', '2027-01-04'), lee('error'), lee('ok', '2027-01-03')],
    ['Nada junto a ríos con crecida prevista', 'Sin dato: no llegó el modelo de ríos', 'Sin dato: el pronóstico de ríos ya venció']);
});

test('salud: dice cómo cambió el dengue en la semana y no el total del año', () => {
  const i = (familia, valor) => ({ ...structuredClone(PLANTILLA), id: `${familia}:PE`, dimension: 'salud', clase: 'conteo', ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, unidad: 'personas', denominador: null, nivel: null, anterior: null, valor });
  const fila = (cambia) => afuera(conDocs((d) => { d.externo.indicadores = [i('dengue-casos', 194106), i('dengue-se', 20849), i('dengue-cambio', cambia)]; }), AHORA).find((f) => f.id === 'salud').texto;
  assert.match(fila(8), /^Dengue: 20.?849 casos en una semana, 8 % más que la semana anterior$/);
  assert.match(fila(-8), /8 % menos que/);
  assert.match(fila(0), /igual que la semana anterior$/);
});

test('una vía cortada hoy va antes que las notas de prensa y que los kilómetros que prevé un modelo', () => {
  const d = copia(), pais = { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' };
  for (const clase of ['modelo', 'reporte']) d.externo.fuentes.push({ ...d.externo.fuentes[0], id: `vias-${clase}`, clase });
  d.externo.fuentes.push({ ...d.externo.fuentes[0], id: 'titulares', clase: 'reporte' });
  const via = (id, clase, nombre, valor) => ({ ...structuredClone(PLANTILLA), id, fuente: `vias-${clase}`, dimension: 'transporte', nombre, valor, nivel: null, ambito: pais });
  d.externo.indicadores = [via('vias-crecida:PE', 'modelo', 'Kilómetros con crecida', 634.8), { ...via('titulares-transporte:PE', 'reporte', 'Notas de prensa', 13), fuente: 'titulares' }, via('vias:PE', 'reporte', 'Vías interrumpidas', 6)];
  assert.equal(fila({ ...d, interno: null }, 'transporte').texto, 'Vías nacionales interrumpidas');
});

test('un estado oficial sin número ni color se llama «Estado» y no «Conteo»', () => {
  const e = { ...structuredClone(PLANTILLA), id: 'enfen-estado:PE', dimension: 'enfen', clase: 'aviso', nombre: 'Alerta de El Niño costero', ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, valor: null, denominador: null, unidad: 'nivel', anterior: null, nivel: { rango: null, texto: 'Alerta', escala: 'ENFEN', original: 'Alerta' } };
  const fila = afuera(conDocs((d) => { d.externo.indicadores = [e]; }), AHORA).find((f) => f.id === 'enfen');
  assert.deepEqual([fila.chip, fila.palabra, fila.texto, fila.cifra], ['conteo', 'Estado', 'Alerta de El Niño costero', '']);
});

test('una medida vence al terminar su día en Lima', () => {
  const m = DOCS.interno.registros.find((r) => r.tipo === 'medida');
  const con = (t) => medidas({ registros: [{ ...m, vence: '2027-01-04', estado: 'pendiente' }] }, Date.parse(t))[0].vencida;
  assert.deepEqual([con('2027-01-05T04:59:59Z'), con('2027-01-05T05:00:00Z')], [false, true]);
});

test('las señales sin modelo no llevan ningún porcentaje', () => {
  const d = copia();
  d.externo.indicadores.push({ ...structuredClone(PLANTILLA), id: 'embalse:X', dimension: 'agua', nombre: 'Llenado del embalse', unidad: '%', valor: 12.2 });
  assert.doesNotMatch(JSON.stringify(senales(d, AHORA)), /%/);
});

test('una corrida de hace dos días se dice vieja', () => {
  const de = (t) => corridaDe(DOCS.prospectiva, 'ecmwf-ens', t).vieja;
  assert.deepEqual([de(AHORA), de(AHORA + 48 * H)], [false, true]);
});

test('sin proyección vigente no se inventa un próximo', () => {
  assert.equal(proximo({ externo: null, interno: null, prospectiva: null }, AHORA), null);
  assert.equal(proximo(DOCS, AHORA + 30 * 24 * H), null);
});

// --- Modo sala: 3.7.1 ----------------------------------------------------------------------------------------------

test('doce horas en la sala: avisa desde 15 minutos antes, y la pausa detiene el cambio', () => {
  const doc = { querySelector: () => null, documentElement: { classList: { toggle() {} } } }, loc = { hash: '#/' };
  let gira = null;
  const s = sala({ redibuja() {}, expira: () => AHORA + 12 * H, pantalla: () => (loc.hash === '#/viene' ? 2 : 1), loc, doc, reloj: { setInterval: (f) => { gira = f; }, clearInterval() {} } });
  s.cambia();
  gira();
  assert.equal(loc.hash, '#/viene');
  s.pausa();
  gira();
  assert.equal(loc.hash, '#/viene');
  const minutos = Array.from({ length: 12 * 60 }, (_, m) => m).filter((m) => s.avisos(AHORA + m * MIN).length);
  assert.deepEqual([minutos[0], minutos.length], [12 * 60 - 15, 15]);
});

// --- Lo que se pidió en las reuniones --------------------------------------------------------------------------------

test('primero el departamento con más provincias en rojo, y antes que él los que tienen sedes propias', () => {
  const caj = [['06', 'Cajamarca', 'departamento', 3], ['0601', 'Cajabamba', 'provincia', 3], ['0602', 'Celendín', 'provincia', 1]];
  const lib = [['13', 'La Libertad', 'departamento', 3], ['1301', 'Trujillo', 'provincia', 3], ['1302', 'Pataz', 'provincia', 3], ['1303', 'Otuzco', 'provincia', 1]];
  const piu = [['20', 'Piura', 'departamento', 3], ...['Ayabaca', 'Morropón', 'Paita'].map((x, k) => [`200${k + 2}`, x, 'provincia', 3]), ['2009', 'Sullana', 'provincia', 1]];
  const d = conAvisos(...caj, ...lib, ...piu);
  assert.match(fila({ ...d, interno: null }, 'lluvia').texto, /^Piura \(3 de 4 provincias\), La Libertad \(2 de 3 provincias\) y 1 más$/);
  d.interno.registros = d.interno.registros.filter((r) => r.tipo !== 'sede').concat({ ...DOCS.interno.registros[0], ubigeo: '060101' });
  assert.match(fila(d, 'lluvia').texto, /^Cajabamba \(Cajamarca\), Piura/);
});

test('las fuentes que se registran a mano no cuentan como atrasadas del robot', () => {
  const { externo } = copia();
  const antes = fuentesAlDia(externo, AHORA);
  externo.fuentes.push({ ...externo.fuentes[0], id: 'sutran', clase: 'manual', estado: 'sin_dato', datosHasta: null });
  assert.deepEqual(fuentesAlDia(externo, AHORA), antes);
});

test('agencias: primero la que no atiende, y un reporte vencido no dice que está abierta', () => {
  const de = (t) => agencias(DOCS, t).map((x) => [x.sede, x.estado]);
  assert.deepEqual(de(AHORA), [['DEMO-02', 'cerrada'], ['DEMO-03', null], ['DEMO-01', 'abierta']]);
  assert.deepEqual(de(AHORA + 13 * H).map(([, estado]) => estado), [null, null, null]);
});

test('el bloque de agencias dice cuántas están en zona naranja o roja, sin contar almacenes', () => {
  const con = (...rangos) => adentro(DOCS.interno, AHORA, rangos.map(([clase, rango]) => ({ clase, rango })))[0].extra;
  assert.match(con(['agencia', 3], ['agencia', 2], ['agencia', 1], ['agencia', null], ['almacen', 3]), /^2 en zona naranja o roja\. /);
  assert.doesNotMatch(con(['agencia', 1]), /zona/);
});

const deHoy = (docs, t = AHORA) => peligros({ docs, t, filas: afuera(docs, t), proximo: proximo(docs, t) });

test('los peligros salen en el orden votado y el que nadie mide lo dice', () => {
  const d = copia();
  d.interno.configuracion.peligros.forEach((x) => { x.orden = 8 - x.orden; });
  const l = deHoy(d);
  assert.deepEqual([l[0].id, l[0].ahora.palabra, l.at(-1).id], ['aniegos', 'Sin dato', 'lluvias']);
  assert.match(l[0].ahora.texto, /Ninguna fuente oficial/);
});

test('un entorno sin revisar no se lee como «0 sedes con inundación»', () => {
  const propio = (t) => deHoy(DOCS, t).find((x) => x.id === 'inundaciones').propio;
  assert.deepEqual([propio(AHORA), propio(AHORA + 7 * H)], ['1 de 1 sedes revisadas', 'Sin entorno revisado']);
});

test('ayer: cambia, sigue igual, le faltaban reportes o no hubo', () => {
  const bloque = (d, id) => conAyer(adentro(DOCS.interno, AHORA), d).find((b) => b.id === id).ayer;
  const antes = copia().interno;
  antes.generadoEn = '2027-01-03T12:10:00Z';
  for (const r of antes.registros) r.corte = '2027-01-03T12:00:00Z';
  assert.equal(bloque(antes, 'infraestructura'), 'Igual que ayer');
  antes.registros.find((r) => r.id === 'infraestructura:DEMO-02').dano = 'sin_dano';
  assert.match(bloque(antes, 'infraestructura'), /^Ayer: 0/);
  assert.equal(bloque({ ...antes, registros: antes.registros.filter((r) => r.tipo !== 'infraestructura') }, 'infraestructura'), 'Sin dato de ayer');
  antes.registros.find((r) => r.tipo === 'continuidad').corte = '2027-01-01T12:00:00Z';
  assert.match(bloque(antes, 'continuidad'), /^Ayer: 0 de 3, con 2 reportes vencidos$/);
  const igualDeViejo = conAyer(adentro(antes, ms(antes.generadoEn)), antes).find((b) => b.id === 'continuidad').ayer;
  assert.match(igualDeViejo, /^Ayer: .*vencido/, 'aunque el número sea el mismo, se dice que ayer faltaba un reporte');
  for (const r of antes.registros) r.corte = '2027-01-01T12:00:00Z';
  assert.equal(bloque(antes, 'infraestructura'), 'Sin dato de ayer');
});

test('lo de ayer se pide cada 30 minutos, se borra con la sesión y no vuelve con una respuesta en camino', async () => {
  let t = AHORA, pedidos = 0, suelta = null;
  const a = deAyer({ pide: () => { pedidos += 1; return new Promise((ok) => { suelta = () => ok(bien(DOCS.interno)); }); }, avisa: () => {}, ahora: () => t });
  const llega = async (p) => { suelta(); await p; };
  await llega(a.sigue(true));
  assert.equal(a.doc().schema, 'tablero-interno/1');
  t += 29 * MIN; a.sigue(true);
  assert.equal(pedidos, 1);
  t += MIN;
  const enCamino = a.sigue(true);
  assert.equal(pedidos, 2);
  a.sigue(false);
  assert.equal(a.doc(), null);
  await llega(enCamino);
  assert.equal(a.doc(), null);
});

test('dice que no se sabe cuánto acierta el modelo solo mientras ninguna fila tiene casos suficientes', () => {
  const fila = (casos, brier) => ({ evento: 'pr_24h>50mm', tramo: '1-3', casos, brier, brierClimatologia: 0.1 });
  const texto = (...filas) => String(detalleVerificacion(filas));
  // El panel seguía otra señal, siempre falsa: con 30 casos habría dicho «aún sin comprobar» y el detalle, «está abajo».
  for (const [f, si] of [[fila(30, 0.1), true], [fila(29, 0.1), false], [fila(40, null), false]]) {
    assert.equal(comprobado({ verificacion: [f], pronosticos: [{ calibrado: false }] }), si);
    assert.equal(texto(f).includes('cuánto acertó está abajo'), si);
  }
  assert.equal(comprobado(null), false);
  const nada = /aún no se sabe con qué frecuencia ocurre de verdad/;
  for (const filas of [[], [fila(29, 0.08)], [fila(30, null)]]) assert.match(texto(...filas), nada);
  const medido = texto(fila(12, null), fila(30, 0.08));
  assert.doesNotMatch(medido, nada);
  assert.match(medido, /cuánto acertó está abajo.*0,080 \(sin modelo: 0,100\)/s);
});

// --- Vuelta 1 de personas simuladas: un dato que deja de llegar no puede parecer una mejora ------------------------

/** Lluvia, un río y una quebrada con el rango pedido; ``tarde`` es la dimensión cuya fuente dejó de llegar. */
function conTarde(tarde, rangos) {
  const d = copia();
  d.externo.indicadores = Object.entries(rangos).map(([dimension, rango]) => ({
    ...aviso(['20', 'Piura', 'departamento', rango, dimension === tarde ? 'atrasado' : 'vigente']), id: `prueba-${dimension}:20`, dimension,
  }));
  return { ...d, interno: null };
}
const TODO_CUADRA = { sinInterno: true };

for (const [tarde, titulo] of [['lluvia', 'lluvia'], ['rios', 'ríos y embalses'], ['quebradas', 'quebradas']]) {
  test(`titular: ${titulo} estaba en rojo y dejó de llegar; lo naranja de otra fila no lo reemplaza`, () => {
    const rangos = { lluvia: 2, rios: 2, quebradas: 2, [tarde]: 3 };
    const filas = afuera(conTarde(tarde, rangos), AHORA);
    assert.match(titular(filas, TODO_CUADRA), new RegExp(`^Sin dato nuevo de ${titulo}: estaba en rojo en Piura \\(07:00\\)\\. Confirmado: naranja en Piura por `));
    const f = filas.find((x) => x.id === tarde);
    assert.deepEqual([f.chip, f.texto], ['atrasado', 'Estaba en rojo en Piura']);
  });
}

test('titular: lo que calla y estaba más bajo no se pone primero, pero se nombra', () => {
  const dice = (rangos) => titular(afuera(conTarde('lluvia', rangos), AHORA), TODO_CUADRA);
  assert.equal(dice({ lluvia: 1, rios: 2, quebradas: 0 }), 'Naranja en Piura por ríos y embalses; sin dato de lluvia');
  assert.equal(dice({ lluvia: 0, rios: 0, quebradas: 0 }), 'Faltan datos para decir dónde está peor');
});

test('lo plegado dice cuántos de los atrasados estaban en rojo', () => {
  const lugar = (k, rango) => ({ ...structuredClone(PLANTILLA), id: `aviso-lluvia:${1000 + k}`, ambito: { nivel: 'provincia', codigo: String(1000 + k), nombre: `P${k}` }, rango, estado: 'atrasado' });
  const lista = [...Array.from({ length: 50 }, (_, k) => lugar(k, 1)), ...Array.from({ length: 42 }, (_, k) => lugar(100 + k, 3))];
  const dice = detalleDimension({ lista, texto: '' }, AHORA).toString();
  assert.match(dice, /52 lugares: 52 atrasados \(2 estaban en rojo\)</);
  assert.match(dice, /data-id="aviso-lluvia:1100"[\s\S]*aviso-lluvia:1000"/, 'lo que estaba en rojo se ve de entrada');
});

const RIO = { rango: 0, nombre: 'Umbral del río', estado: 'vigente' }, CALLA = { rango: 3, nombre: 'Aviso de lluvia', estado: 'atrasado' };
test('afuera de una sede: con el aviso sin leer, un nivel bajo es «Incompleto» y uno alto se afirma', () => {
  const dice = (peor, falta) => { const x = enSuZona(peor, falta); return [x.chip, x.palabra, x.texto]; };
  assert.deepEqual(dice(RIO, CALLA), ['sin_dato', 'Incompleto', 'Sin peligro por umbral del río; sin dato: aviso de lluvia, que estaba en rojo']);
  assert.deepEqual(dice({ ...RIO, rango: 2 }, CALLA).slice(0, 2), ['r2', 'Naranja']);
  assert.deepEqual(dice(RIO, null), ['r0', 'Sin peligro', 'Umbral del río']);
  assert.deepEqual(dice({ ...RIO, rango: 1 }, CALLA), ['r1', 'Amarillo', 'Umbral del río; sin dato: aviso de lluvia, que estaba en rojo'], 'un amarillo confirmado conserva su color, como en «Afuera»');
  assert.deepEqual(dice(null, CALLA), ['sin_dato', 'Sin dato', 'sin dato: aviso de lluvia, que estaba en rojo']);
});

test('las agencias cuyo aviso dejó de llegar se cuentan aparte: la cuenta de rojo no baja sola', () => {
  const extra = adentro(DOCS.interno, AHORA, [{ clase: 'agencia', rango: 0, falta: CALLA }, { clase: 'agencia', rango: 3, falta: CALLA }, { clase: 'almacen', rango: 0, falta: CALLA }])[0].extra;
  assert.match(extra, /^1 en zona naranja o roja; 1 con el aviso vencido o sin leer\. /);
});

/** El interno del ejemplo, con ``corte`` igual en todo. */
const conCorte = (corte) => { const d = copia().interno; for (const r of d.registros) if (r.corte) r.corte = corte; return d; };
test('un bloque con todo vencido dice «Sin dato» y lo último que se supo, sin comparar con ayer', () => {
  const d = conCorte('2027-01-04T05:18:00Z');
  const bloques = conAyer(adentro(d, AHORA + 30 * H), conCorte('2027-01-03T12:00:00Z'));
  assert.equal(bloques.length, 5);
  for (const b of bloques) {
    assert.equal(b.grande, 'Sin dato', b.id);
    assert.match(b.texto, /^(Lo último: \d.*, ayer 00:18|Lo último: al menos \d.*, ayer 00:18)$/, b.id);
    assert.equal(b.ayer, '', b.id);
  }
});

test('lo último que se supo es del reporte más nuevo, no del más viejo', () => {
  const d = conCorte('2027-01-02T12:00:00Z');
  const nueva = d.registros.find((r) => r.tipo === 'infraestructura');
  d.registros.push({ ...nueva, id: 'infraestructura:vieja', sede: 'vieja', corte: '2027-01-01T12:00:00Z' });
  assert.match(adentro(d, AHORA).find((b) => b.id === 'infraestructura').texto, /^Lo último: .*, 2 ene$/);
});

test('un bloque vencido cuyo último número tampoco se supo no dice «Lo último: sin dato enfermos»', () => {
  const d = conCorte('2027-01-04T05:18:00Z');
  for (const r of d.registros) if (r.tipo === 'salud_personal') Object.assign(r, { enfermos: null, suprimido: false, suprimidos: [] });
  assert.equal(adentro(d, AHORA + 30 * H).find((b) => b.id === 'salud_personal').texto, 'Ningún reporte vigente');
});

test('entorno: con sedes sin revisar, las islas son un mínimo y «0 islas» dice en cuántas se miró', () => {
  const con = (...accesos) => {
    const d = conCorte('2027-01-04T12:00:00Z'), modelo = d.registros.find((r) => r.tipo === 'entorno'), sedes = d.registros.filter((r) => r.tipo === 'sede' && r.activa);
    d.registros = d.registros.filter((r) => r.tipo !== 'entorno').concat(accesos.map((acceso, k) => ({ ...modelo, id: `entorno:${k}`, sede: sedes[k].sede, acceso })));
    return adentro(d, AHORA).find((b) => b.id === 'entorno');
  };
  assert.equal(con('isla').grande, 'al menos 1 isla');
  assert.equal(con('isla', 'libre', 'libre').grande, '1 isla');
  assert.deepEqual([con('libre', 'libre').grande, con('libre', 'libre').texto], ['0 islas', 'en las 2 sedes revisadas']);
  assert.equal(con('libre').texto, 'en la única sede revisada');
  assert.equal(con('sin_dato').grande, 'Sin dato');
});

test('capacidad: sin ningún reporte vigente es «Sin dato», no «0 de N»', () => {
  const de = (t) => zonas({ ...DOCS, prospectiva: DOCS.prospectiva }, t).map((z) => z.capacidad).filter((x) => /agencia/.test(x) && !/Sin agencias/.test(x));
  assert.ok(de(AHORA).some((x) => /^\d+ de \d+/.test(x)));
  const vencidas = de(AHORA + 13 * H);
  assert.ok(vencidas.length);
  for (const x of vencidas) assert.match(x, /^Sin dato \(\d+ agencias?\)$/);
});

test('un hecho a mano sin cifra muestra lo que se escribió, no el total del país', () => {
  const d = copia();
  d.externo.indicadores = [{ ...structuredClone(PLANTILLA), id: 'vias-crecida:PE', dimension: 'transporte', clase: 'modelo', unidad: 'km', valor: 634.8, nivel: null, ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' } }];
  const hecho = structuredClone(d.interno.registros.find((r) => r.tipo === 'registro_externo'));
  const f = (x) => { d.interno.registros.push({ ...hecho, dimension: 'transporte', valor: null, unidad: null, rango: 3, vigenteHasta: '2027-01-09T00:00:00Z', ...x }); const y = fila(d, 'transporte'); d.interno.registros.pop(); return y.cifra; };
  assert.equal(f({ hecho: 'Vía cortada en la Panamericana Norte' }), 'Vía cortada en la Panamericana Norte');
  assert.equal(f({ hecho: 'Vía cortada', valor: 12, unidad: 'km' }), 'Vía cortada: 12 km');
  assert.equal(f({ hecho: 'x'.repeat(200) }).length, 91);
});

test('un total del país junto al nivel de un lugar dice que es de todo el Perú', () => {
  const d = conAvisos(['20', 'Piura', 'departamento', 3]);
  d.externo.indicadores.push({ ...structuredClone(PLANTILLA), id: 'umbral-lluvia:PE', fuente: 'senamhi-umbrales', unidad: 'estaciones', valor: 2, denominador: 24, nivel: null, ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' } });
  assert.equal(fila(d, 'lluvia').cifra, '2 de 24 estaciones sobre su umbral en todo el Perú');
});

test('un hecho a mano muestra su propia cifra, nunca la cuenta de otro indicador del mismo nivel', () => {
  const d = conAvisos(['20', 'Piura', 'departamento', 3]);
  d.externo.indicadores[0].dimension = 'quebradas';
  d.externo.indicadores.push({ ...d.externo.indicadores[0], id: 'quebradas-distritos:PE', unidad: 'distritos', valor: 42, ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' } });
  assert.equal(fila(d, 'quebradas').cifra, '42 distritos en todo el Perú', 'sin nada a mano, la cuenta del país dice que lo es');
  const hecho = structuredClone(d.interno.registros.find((r) => r.tipo === 'registro_externo'));
  d.interno.registros.push({ ...hecho, dimension: 'quebradas', hecho: 'Huaico en Chosica', valor: 3, unidad: 'fallecidos', rango: 3, vigenteHasta: '2027-01-09T00:00:00Z' });
  assert.deepEqual([fila(d, 'quebradas').cifra, fila(d, 'quebradas').cambio], ['Huaico en Chosica: 3 fallecidos', '']);
});

test('lo que calla lleva la hora y la cifra de su propio nivel, no las de otra fuente atrasada', () => {
  const d = conTarde('rios', { lluvia: 0, rios: 3, quebradas: 0 }), rojo = d.externo.indicadores.find((i) => i.dimension === 'rios');
  Object.assign(rojo, { ambito: { nivel: 'estacion', codigo: 'X', nombre: 'Puente demo' }, valor: 1180, unidad: 'm3/s', denominador: null, datosHasta: '2027-01-03T08:00:00Z' });
  d.externo.indicadores.push({ ...rojo, id: 'rio-umbral:PE', valor: 5, unidad: 'estaciones', denominador: 190, nivel: { ...rojo.nivel, rango: 1 }, ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, datosHasta: '2027-01-04T10:00:00Z' });
  const f = fila(d, 'rios');
  assert.deepEqual([f.texto, f.hora, f.cifra], ['Estaba en rojo en Puente demo', '2027-01-03T08:00:00Z', '1180 m³/s']);
  d.externo.indicadores.push({ ...rojo, id: 'rio-estacion:Y', ambito: { ...rojo.ambito, codigo: 'Y', nombre: 'Puente dos' } });
  assert.equal(fila(d, 'rios').cifra, '', 'con dos lugares, la cifra de uno no es la de los dos');
});

test('titular: lo que calla deja de ir primero a los tres días, y su fila conserva el nivel con su fecha', () => {
  const d = conTarde('lluvia', { lluvia: 3, rios: 2, quebradas: 2 }), rojo = d.externo.indicadores.find((i) => i.dimension === 'lluvia');
  const dice = (horas) => { rojo.datosHasta = new Date(AHORA - horas * H).toISOString(); return titular(afuera(d, AHORA), TODO_CUADRA); };
  assert.match(dice(72), /^Sin dato nuevo de lluvia: estaba en rojo en Piura \(1 ene\)\. /);
  assert.equal(dice(72.1), 'Naranja en Piura por ríos y embalses; sin dato de lluvia');
  assert.deepEqual([fila(d, 'lluvia').texto, fila(d, 'lluvia').hora], ['Estaba en rojo en Piura', rojo.datosHasta]);
});

test('lo que calló hace mucho no tapa a lo que calló hoy, ni en el titular ni en la fila', () => {
  const d = conTarde('rios', { lluvia: 1, rios: 2, quebradas: 0 }), base = d.externo.indicadores.find((i) => i.dimension === 'rios');
  const muda = (nombre, rango, horas) => ({ ...base, id: `rio-estacion:${nombre}`, ambito: { nivel: 'estacion', codigo: nombre, nombre }, nivel: { ...base.nivel, rango }, datosHasta: new Date(AHORA - horas * H).toISOString() });
  const dice = (...l) => { d.externo.indicadores = d.externo.indicadores.filter((i) => i.dimension !== 'rios').concat(l); return [titular(afuera(d, AHORA), TODO_CUADRA).split('.')[0], fila(d, 'rios').texto]; };
  assert.deepEqual(dice(muda('A', 2, 5)), ['Sin dato nuevo de ríos y embalses: estaba en naranja en A (02:10)', 'Estaba en naranja en A']);
  assert.deepEqual(dice(muda('A', 2, 5), muda('B', 3, 80)), ['Sin dato nuevo de ríos y embalses: estaba en naranja en A (02:10)', 'Estaba en naranja en A']);
  assert.deepEqual(dice(muda('A', 3, 5), muda('B', 3, 80)), ['Sin dato nuevo de ríos y embalses: estaba en rojo en A (02:10)', 'Estaba en rojo en A']);
});

test('de varios lugares mudos se dice la hora del más viejo', () => {
  const d = conTarde('rios', { lluvia: 1, rios: 3, quebradas: 0 }), base = d.externo.indicadores.find((i) => i.dimension === 'rios');
  const muda = (nombre, horas) => ({ ...base, id: `rio-estacion:${nombre}`, ambito: { nivel: 'estacion', codigo: nombre, nombre }, datosHasta: new Date(AHORA - horas * H).toISOString() });
  d.externo.indicadores = d.externo.indicadores.filter((i) => i.dimension !== 'rios').concat(muda('A', 5), muda('B', 70));
  assert.match(titular(afuera(d, AHORA), TODO_CUADRA), /estaba en rojo en A y B \(1 ene\)\./);
});

test('sin ningún aviso de quebradas leído, ninguna sede sale «Sin peligro»; y lo que calla va antes que lo que venció', () => {
  const d = conAvisos(['20', 'Piura', 'departamento', 0]), sede = DOCS.interno.registros.find((r) => r.tipo === 'sede' && r.activa);
  d.interno.registros = [{ ...sede, ubigeo: '200101' }];
  const suya = () => agencias(d, AHORA)[0].afuera;
  assert.equal(suya().palabra, 'Sin peligro');
  const pais = { ...d.externo.indicadores[0], id: 'quebradas-distritos:PE', dimension: 'quebradas', nivel: null, valor: null, estado: 'sin_dato', motivo: 'no llegó', ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' } };
  d.externo.indicadores.push(pais);
  assert.deepEqual([suya().palabra, suya().texto], ['Incompleto', 'Sin peligro por aviso meteorológico vigente; sin dato: aviso de quebradas']);
  d.externo.indicadores.pop();
  const plantilla = d.externo.indicadores[0], nivel = (rango) => ({ sistema: 'aviso', original: 'x', texto: 'x', rango });
  d.externo.indicadores.push({ ...plantilla, id: 'aviso-quebradas:200101', dimension: 'quebradas', nombre: 'Aviso de quebradas', nivel: nivel(3), estado: 'atrasado', motivo: 'El último aviso de quebradas publicado ya venció', ambito: { nivel: 'distrito', codigo: '200101', nombre: 'Piura' } },
    { ...plantilla, id: 'otro-aviso:20', nombre: 'Aviso de viento', nivel: nivel(2), estado: 'atrasado' });
  assert.match(suya().texto, /sin dato: aviso de viento, que estaba en naranja$/);
});

test('la hora de una estación muda es la suya: el resumen del país la repite con la hora de la más nueva', () => {
  const d = conTarde('rios', { lluvia: 1, rios: 3, quebradas: 0 }), base = d.externo.indicadores.find((i) => i.dimension === 'rios');
  const resumen = (codigo, nivel, nombre) => ({ ...base, id: `rio-umbral:${codigo}`, ambito: { nivel, codigo, nombre }, datosHasta: '2027-01-04T11:00:00Z' });
  const muda = { ...base, id: 'rio-estacion:X', ambito: { nivel: 'estacion', codigo: 'X', nombre: 'Puente demo' }, datosHasta: '2027-01-02T08:00:00Z' };
  d.externo.indicadores = d.externo.indicadores.filter((i) => i.dimension !== 'rios').concat(resumen('PE', 'nacional', 'Perú'), resumen('20', 'departamento', 'Piura'), muda);
  assert.match(titular(afuera(d, AHORA), TODO_CUADRA), /estaba en rojo en Puente demo \(2 ene\)\./);
  assert.equal(fila(d, 'rios').hora, muda.datosHasta);
  muda.datosHasta = '2027-01-01T11:00:00Z';
  assert.equal(titular(afuera(d, AHORA), TODO_CUADRA), 'Amarillo en Piura por lluvia; sin dato de ríos y embalses', 'pasados tres días, el resumen no la mantiene en el titular');
});

test('un aviso que llegó a su término no es una fuente que calla: la fila lo dice y no va en el titular', () => {
  const robot = readFileSync(new URL('../../enso/tablero/ext_senamhi.py', import.meta.url), 'utf8').match(/TARDE_QUEBRADAS = "(.+)"/)[1];
  const d = conTarde('quebradas', { lluvia: 2, rios: 0, quebradas: 3 });
  d.externo.indicadores.find((i) => i.dimension === 'quebradas').motivo = robot;
  assert.equal(titular(afuera(d, AHORA), TODO_CUADRA), 'Naranja en Piura por lluvia; sin dato de quebradas');
  assert.deepEqual([fila(d, 'quebradas').chip, fila(d, 'quebradas').texto], ['atrasado', 'El último aviso de quebradas publicado ya venció']);
  const suyo = { rango: 2, nombre: 'Aviso de quebradas', estado: 'atrasado', motivo: robot, datosHasta: '2026-12-18T05:00:00Z' };
  assert.equal(enSuZona(RIO, suyo).texto, 'Sin peligro por umbral del río; aviso de quebradas del 18 dic: ya venció');
});

test('un hecho a mano que venció se trata igual en ríos, transporte y agua: dice que venció y no va en el titular', () => {
  const hecho = DOCS.interno.registros.find((r) => r.tipo === 'registro_externo');
  for (const dimension of ['rios', 'transporte', 'agua']) {
    const d = copia();
    d.externo.indicadores = [];
    d.interno.registros = d.interno.registros.filter((r) => r.tipo !== 'registro_externo').concat({ ...hecho, dimension, rango: 3, vigenteHasta: '2027-01-04T10:00:00Z' });
    assert.deepEqual([fila(d, dimension).texto, fila(d, dimension).falta], ['Venció el registro manual', undefined], dimension);
    assert.doesNotMatch(titular(afuera(d, AHORA), TODO_CUADRA), /estaba en/, dimension);
  }
  const d = copia(), sede = d.interno.registros.find((r) => r.tipo === 'sede' && r.activa);
  d.externo.indicadores = [];
  d.interno.registros = [sede, { ...hecho, dimension: 'rios', rango: 3, vigenteHasta: '2027-01-04T10:00:00Z', ambito: { nivel: 'distrito', codigo: sede.ubigeo, nombre: 'Demo' } }];
  assert.equal(agencias(d, AHORA)[0].falta, null, 'en la sede tampoco es un aviso que falte');
});

test('salud: con la lista de suprimidos, un campo vacío que no está en ella es «sin dato»', () => {
  const r = { enfermos: null, criticos: null, suprimido: true, suprimidos: ['enfermos'] };
  assert.deepEqual([personas([r], 'enfermos'), personas([r], 'criticos')], ['menos de 5', 'sin dato']);
});

test('titular: con un rojo confirmado, otro rojo que calla sigue yendo primero', () => {
  const dice = titular(afuera(conTarde('lluvia', { lluvia: 3, rios: 3, quebradas: 0 }), AHORA), TODO_CUADRA);
  assert.equal(dice, 'Sin dato nuevo de lluvia: estaba en rojo en Piura (07:00). Confirmado: rojo en Piura por ríos y embalses');
});

test('agencias: si dos avisos callan se nombra el que estaba más alto, y esa sede va antes que una tranquila', () => {
  const d = copia(), [a, b] = d.interno.registros.filter((r) => r.tipo === 'sede' && r.activa);
  a.ubigeo = '240101'; b.ubigeo = '200101';
  d.interno.registros = [a, b]; // sin reportes: el orden depende solo de lo de afuera
  const sobre = (codigo, rango, estado, familia = 'aviso-lluvia') => ({ ...aviso([codigo, codigo, 'departamento', rango, estado]), id: `${familia}:${codigo}` });
  d.externo.indicadores = [sobre('24', 0, 'vigente'), sobre('20', 1, 'atrasado'), sobre('20', 3, 'atrasado', 'otro-aviso')];
  const l = agencias(d, AHORA);
  assert.deepEqual(l.map((x) => x.sede), [b.sede, a.sede]);
  assert.match(l[0].afuera.texto, /que estaba en rojo$/);
});

test('zonas: una agencia sin dato no cuenta como capacidad perdida', () => {
  const orden = (piura, tumbes) => {
    const d = copia(), sedes = d.interno.registros.filter((r) => r.tipo === 'sede' && r.clase === 'agencia' && r.ubigeo.startsWith('20'));
    const modelo = d.interno.registros.find((r) => r.tipo === 'continuidad');
    d.interno.registros = d.interno.registros.filter((r) => r.tipo !== 'continuidad' && r.tipo !== 'sede').concat(
      ['20', '24'].flatMap((dep) => [0, 1, 2].map((k) => ({ ...sedes[0], id: `sede:${dep}${k}`, sede: `${dep}${k}`, ubigeo: `${dep}0101` }))),
      Object.entries({ 20: piura, 24: tumbes }).flatMap(([dep, l]) => l.map((estado, k) => [`${dep}${k}`, estado])).map(([sede, estado]) => ({ ...modelo, id: `continuidad:${sede}`, sede, estado, corte: '2027-01-04T12:00:00Z' })));
    const p = d.prospectiva.pronosticos.find((x) => x.peligro === 'lluvia');
    d.prospectiva.pronosticos = ['20', '24'].map((codigo) => ({ ...p, ambito: { nivel: 'departamento', codigo, nombre: codigo } }));
    return zonas(d, AHORA).map((z) => z.codigo);
  };
  assert.deepEqual(orden(['abierta'], ['abierta', 'cerrada']), ['24', '20'], 'a igual lluvia, primero donde se sabe que una cerró');
  assert.deepEqual(orden(['cerrada'], ['abierta', 'cerrada', 'cerrada']), ['24', '20'], 'dos cerradas de tres van antes que una cerrada y dos sin dato');
});

// Preferencias: valores literales independientes, incluida la incorporación de una dimensión futura.
test('preferencias guardan exclusiones, no un listado cerrado de temas permitidos', async () => {
  const { leerPreferencias, temaOculto, recuerdaPrioridades } = await import(new URL('preferencias.js', JS));
  const { valor } = leerPreferencias(() => ({getItem: () => '{"v":1,"plegado":true,"ocultos":["alimentos","lluvia"]}'}));
  assert.equal(valor.plegado, true);
  assert.equal(temaOculto({id: 'alimentos', chip: 'conteo', lista: []}, valor), true);
  assert.equal(temaOculto({id: 'medicinas', chip: 'conteo', lista: []}, valor), false);
  assert.equal(temaOculto({id: 'lluvia', chip: 'r3', lista: []}, valor), false);
  assert.equal(temaOculto({id: 'lluvia', chip: 'r2', lista: []}, valor), false);
  assert.equal(temaOculto({id: 'lluvia', chip: 'atrasado', lista: [{rango: 3}]}, valor), false);
  assert.equal(temaOculto({id: 'lluvia', chip: 'sin_dato', lista: [{rango: 2}]}, valor), false);
  // Contrato de filas de #293: una crisis no necesariamente tiene un nivel oficial.
  assert.equal(temaOculto({id: 'alimentos', chip: 'conteo', grupo: 'crisis', lista: []}, valor), false);
  assert.equal(temaOculto({id: 'alimentos', chip: 'conteo', grupo: 'grupo-futuro', lista: []}, valor), false);
  assert.equal(temaOculto({id: 'alimentos', chip: 'conteo', grupo: 'calma', lista: []}, valor), true);
  assert.equal(temaOculto({id: 'lluvia', chip: 'sin_dato', lista: []}, valor), false);
  assert.equal(temaOculto({id: 'alimentos', chip: 'sin_dato', lista: []}, valor), true);
  const prioridades = recuerdaPrioridades([{id: 'alimentos', chip: 'r3', lista: []}], new Set());
  assert.equal(temaOculto({id: 'alimentos', chip: 'sin_dato', lista: []}, valor, prioridades), false);
  assert.deepEqual([...recuerdaPrioridades([{id: 'alimentos', chip: 'sin_dato', lista: []}], prioridades)], ['alimentos']);
});

test('deriva y corrupción de preferencias: se vuelve a mostrar todo, sin adivinar una versión', async () => {
  const { leerPreferencias } = await import(new URL('preferencias.js', JS));
  for (const texto of ['!', 'null', '{"v":2,"plegado":true,"ocultos":["lluvia"]}', '{"v":1,"plegado":"true","ocultos":[]}', '{"v":1,"plegado":true,"ocultos":[null]}']) {
    const { valor, aviso } = leerPreferencias(() => ({getItem: () => texto}));
    assert.deepEqual(valor, {v: 1, plegado: false, ocultos: []});
    assert.match(aviso, /preferencias/);
  }
});

test('almacenamiento bloqueado no rompe la pantalla ni promete guardar', async () => {
  const { leerPreferencias, guardarPreferencias } = await import(new URL('preferencias.js', JS));
  const bloqueado = () => { throw new Error('SecurityError'); };
  assert.deepEqual(leerPreferencias(bloqueado).valor, {v: 1, plegado: false, ocultos: []});
  const valor = {v: 1, plegado: true, ocultos: ['agua']};
  assert.match(guardarPreferencias(bloqueado, valor), /esta visita/);
  let escrito;
  assert.equal(guardarPreferencias(() => ({setItem: (k, v) => { escrito = [k, JSON.parse(v)]; }}), valor), '');
  assert.deepEqual(escrito, ['enso-tablero-preferencias-v1', valor]);
});

// Synthetic rows: group, severity and preference are orthogonal. Every topic remains in the DOM for print.
test('integración: crisis, riesgo y Además conservan las prioridades y ocultan solo las preferencias seguras', () => {
  const fila = (id, grupo, chip = 'conteo', rango = null) => ({
    id, grupo, chip, titulo: id, palabra: chip, texto: `dato ${id}`, lista: rango === null ? [] : [{ rango }],
  });
  const filas = [fila('combustible', 'crisis'), fila('lluvia', 'riesgo', 'r3', 3), fila('medicinas', 'riesgo'),
    fila('alimentos', 'calma'), fila('quebradas', 'calma', 'sin_dato'), fila('social', 'calma'), fila('futuro', 'grupo-futuro')];
  const vieja = { titulo: 'Vías antiguas', i: { nombre: 'Tramo anterior', valor: null } };
  const pref = { plegado: true, ocultos: filas.map((f) => f.id) };
  const vista = { filas, agravantes: [vieja], contraste: { sinInterno: true }, bloques: null, proximo: null, demo: {} };
  const resultado = pantalla1(vista, AHORA, pref, new Set(['social'])).toString();
  assert.match(resultado, /Crisis activa[\s\S]*data-grupo-afuera="crisis"[\s\S]*data-dimension="combustible"[\s\S]*En riesgo[\s\S]*data-grupo-afuera="riesgo"/);
  assert.match(resultado, /Además[\s\S]*data-dimension="alimentos"[\s\S]*Agravantes[\s\S]*Vías antiguas/);
  const ocultos = [...resultado.matchAll(/<li class="tb-tema-oculto"><button[^>]*data-dimension="([^"]+)"/g)].map((m) => m[1]).sort();
  assert.deepEqual(ocultos, ['alimentos', 'medicinas']);
  assert.deepEqual([...resultado.matchAll(/data-dimension="([^"]+)"/g)].map((m) => m[1]).sort(), filas.map((f) => f.id).sort());
  assert.match(resultado, /2 de 7 temas ocultos/);
  assert.match(resultado, /tb-p1-plegada/);
});

// Escenarios sintéticos: selección, desborde y falta real no son el mismo estado.
test('un grupo sin filas visibles explica si ocultó temas o los desplazó a Además', () => {
  const fila = (id, grupo, chip = 'conteo') => ({
    id, grupo, chip, titulo: id, palabra: chip, texto: id, lista: [],
  });
  const vista = (filas) => ({ filas, contraste: { sinInterno: true }, bloques: null, proximo: null, demo: {} });
  const muestra = (filas, ocultos) => pantalla1(vista(filas), AHORA, { plegado: false, ocultos }).toString();
  const nueveCrisis = Array.from({length: 9}, (_, i) => fila('c' + i, 'crisis'));
  const riesgo = fila('medicinas', 'riesgo');
  const oculto = muestra([riesgo], ['medicinas']);
  assert.match(oculto, /data-resumen-grupo="riesgo"[^>]*>1 tema oculto por preferencia/);
  assert.match(oculto, /data-personalizar[^>]*aria-describedby="tb-temas-ocultos"/);
  assert.match(oculto, /id="tb-temas-ocultos">1 de 1 temas oculto/);
  assert.match(oculto, /data-grupo-afuera="riesgo"[^>]*data-visibles="0"/);
  assert.doesNotMatch(oculto, /En riesgo[^]*?Nada en lo que se pudo leer[^]*?data-grupo-afuera="riesgo"/);
  const desplazado = muestra([...nueveCrisis, riesgo], []);
  assert.match(desplazado, /data-resumen-grupo="riesgo"[^>]*>1 tema visible en «Además»/);
  assert.match(desplazado, /tb-grupo-papel">1 tema en «Además»/);
  const mixto = muestra([...nueveCrisis, riesgo, fila('alimentos', 'riesgo')], ['medicinas']);
  assert.match(mixto, /data-resumen-grupo="riesgo"[^>]*>1 tema oculto por preferencia · 1 tema visible en «Además»/);
  const ademas = muestra([fila('alimentos', 'calma')], ['alimentos']);
  assert.match(ademas, /data-resumen-grupo="ademas"[^>]*>1 tema oculto por preferencia/);
  assert.match(ademas, /class="tb-cortas" data-visibles="0"/);
  assert.match(muestra([], []), /En riesgo[^]*?Nada en lo que se pudo leer/);
  assert.doesNotMatch(muestra([], []), /aria-describedby="tb-temas-ocultos"/);
  assert.doesNotMatch(muestra([fila('medicinas', 'riesgo', 'r3')], ['medicinas']), /data-resumen-grupo="riesgo"/);
});
