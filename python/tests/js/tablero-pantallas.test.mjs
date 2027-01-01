// Lo que dicen las dos pantallas y la consulta de cada minuto, sin navegador: node --test python/tests/js/tablero-pantallas.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

import { deDocs } from './tablero_vista.mjs';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const { aceptar, consultor, vacio } = await import(new URL('consulta.js', JS));
const { deAyer } = await import(new URL('ayer.js', JS));
const { agencias, enSuZona, peligros } = await import(new URL('modelo3.js', JS));
const { adentro, afuera, alertasRojas, conAyer, fuentesAlDia, personas, titular } = await import(new URL('modelo1.js', JS));
const { comprobado, corridaDe, lluvia, medidas, proximo, semana, senales, zonas } = await import(new URL('modelo2.js', JS));
const { contrastar } = await import(new URL('contraste.js', JS));
const { ms } = await import(new URL('tiempo.js', JS));
const { sala } = await import(new URL('sala.js', JS));
const { detalleDimension, detalleGrupo, pantalla1 } = await import(new URL('pantalla1.js', JS));
const { detalleVerificacion, detalleZona } = await import(new URL('pantalla2.js', JS));
const { corregida } = await import(new URL('acierto.js', JS));

const ejemplo = (n) => JSON.parse(readFileSync(new URL(`../../../docs/tablero/contrato/ejemplos/${n}.json`, import.meta.url), 'utf8'));
const DOCS = { externo: ejemplo('externo'), interno: ejemplo('interno'), prospectiva: ejemplo('prospectiva') };
const copia = () => structuredClone(DOCS);
const AHORA = Date.parse('2027-01-04T12:10:00Z');
const MIN = 60e3, H = 3600e3;

// --- Consulta: 3.0.3 y 3.7.3 ---------------------------------------------------------------------------------------

/** Un consultor con reloj y servidor de mentira. ``avanza`` mueve el reloj minuto a minuto y dispara el turno. */
function armado({ expira } = {}) {
  const s = { t: AHORA, visible: true, pedidos: [], turno: null, responde: () => bien() };
  const reloj = { setInterval: (f) => { s.turno = f; return 1; }, clearInterval: () => { s.turno = null; }, setTimeout() {}, clearTimeout() {} };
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
    assert.deepEqual([e.docs, e.ultima, e.sesion], [{ ...DOCS, hechos: null, indicadores: null }, AHORA, true]);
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

test('un documento de una versión que no se conoce no reemplaza al anterior y se avisa cuál', () => {
  const nuevo = { ...copia(), externo: { schema: 'tablero-externo/3' }, prospectiva: null };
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
const EN_CALMA = Array.from({ length: 25 }, (_, k) => [String(k + 1).padStart(2, '0'), `D${k + 1}`, 'departamento', 0]);
const LUGARES = [
  ['solo una provincia', [PIURA, TALARA], 'Rojo', 'Talara (Piura)'],
  ['el departamento sale rojo por una provincia', [['20', 'Piura', 'departamento', 3], TALARA, ['2001', 'Piura', 'provincia', 1]], 'Rojo', 'Talara (Piura)'],
  ['dos de tres provincias', [['20', 'Piura', 'departamento', 3], TALARA, ['2001', 'Piura', 'provincia', 3], ['2002', 'Ayabaca', 'provincia', 1]], 'Rojo', 'Piura (2 de 3 provincias)'],
  ['todas', [['20', 'Piura', 'departamento', 3], TALARA, ['2001', 'Piura', 'provincia', 3]], 'Rojo', 'Piura'],
  ['nadie en aviso', EN_CALMA, 'Sin aviso', 'Ninguna zona con aviso'],
  ['nadie en aviso, y no vino Piura', EN_CALMA.filter(([codigo]) => codigo !== '20'), 'Incompleto', 'Falta: el aviso de lluvia en 1 departamento (SENAMHI)'],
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

const frase = (d) => titular(afuera(d, AHORA));
test('el titular dice qué parte está en rojo y no afirma calma sin datos', () => {
  assert.equal(frase({ ...conAvisos(PIURA, TALARA), interno: null }), 'Rojo en Talara (Piura) por lluvia');
  assert.match(frase({ externo: null, interno: null, prospectiva: null }), /^Faltan datos para decir/);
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
  assert.match(detalleDimension({ lista, texto: '' }, AHORA).toString(), /Ver los otros 25 datos: 20 en rojo, 5 sin dato</);
});

test('lo plegado cuenta como rojo lo mismo que se pinta de rojo', () => {
  const lista = Array.from({ length: 41 }, (_, k) => ({ ...structuredClone(PLANTILLA), id: `corte-imprevisto:${k}`, familia: 'corte-imprevisto', rango: null, nivel: null, estado: 'vigente' }));
  assert.match(detalleDimension({ id: 'agua', lista, texto: '' }, AHORA).toString(), /Ver un dato más: 1 en rojo</);
});

test('las notas y nombres con código adentro salen escapados', () => {
  const X = '<img src=x onerror=alert(1)>', d = copia();
  for (const s of d.interno.registros) if (s.tipo === 'sede') s.nombre = X;
  for (const i of d.externo.indicadores) i.ambito.nombre = X;
  const linea = { resultado: 'no_cuadra', titulo: X, accion: X, incluye: [1], evidencias: [{ lado: 'Frente interno', texto: X, fuente: X, hora: null }] };
  const html = [pantalla1(deDocs(d, AHORA), AHORA), detalleGrupo([linea], AHORA)].join('');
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
  assert.equal(z.expuesto, 'Junto a ríos en rojo, el mié 6: 10 de 709 centros de salud y 44 de 1783 km de vía');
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

/** Un indicador nacional de Salud. ``valor`` nulo: un hueco. */
const deSalud = (familia, valor, extra) => ({ ...structuredClone(PLANTILLA), id: `${familia}:PE`, dimension: 'salud', fuente: 'cdc', ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, denominador: null, nivel: null, anterior: null, valor, ...(valor === null && { estado: 'sin_dato', motivo: 'muy pocos casos', datosHasta: null }), ...extra });

function conSalud(indicadores, ahora = AHORA) {
  return fila(conDocs((d) => {
    const base = d.externo.fuentes[0];
    d.externo.fuentes = [{ ...base, id: 'cdc', clase: 'reporte', maxAtrasoHoras: 900 }, { ...base, id: 'minsa', clase: 'reporte', maxAtrasoHoras: 72 }];
    d.externo.indicadores = indicadores;
    d.interno = null;
  }), 'salud', ahora);
}

/** La fila de Salud del documento del robot: dengue y muertes por toda causa, cada una con su fuente. */
function filaSalud({ dengue = 6, muertes = 20, mes = 'noviembre', ahora = AHORA, ...mas } = {}) {
  return conSalud([
    ...(dengue === null ? [] : [deSalud('dengue-se', 20849), deSalud('dengue-cambio', dengue)]),
    ...(muertes === null ? [] : [deSalud('defunciones-cambio', muertes, { fuente: 'minsa', unidad: '%', nombre: `Muertes por toda causa en ${mes} frente a ${mes} de 2025 (16.256 contra 13.530), causa del cambio no establecida`, datosHasta: '2027-01-04T04:59:59Z', ...mas })]),
  ], ahora);
}

test('salud: junto al dengue, las muertes por toda causa del último mes cerrado', () => {
  assert.equal(filaSalud().texto, 'Dengue: 20.849 casos en una semana, 6 % más (vs semana anterior); muertes por toda causa en noviembre: 20 % más que hace un año');
  assert.match(filaSalud({ muertes: -4, dengue: 0 }).texto, /en una semana, igual que la anterior; muertes por toda causa en noviembre: 4 % menos que hace un año$/);
  assert.match(filaSalud({ muertes: 0 }).texto, /muertes por toda causa en noviembre: igual que hace un año$/);
  assert.equal(filaSalud().chip, 'conteo', 'un porcentaje de muertes no pone color');
  assert.equal(filaSalud().hora, PLANTILLA.datosHasta, 'la hora de la fila es la del dengue');
});

test('salud: sin las muertes, o con su dato vencido o sin mes, la frase del dengue queda entera', () => {
  const sola = /^Dengue: 20.849 casos en una semana, 6 % más que la semana anterior$/;
  for (const [caso, mas] of [['no llegaron', { muertes: null }], ['sin dato', { valor: null, estado: 'sin_dato', motivo: 'no cuadra' }], ['atrasadas', { estado: 'atrasado', motivo: 'El archivo solo llega hasta el 23/12' }], ['otro nombre', { nombre: 'Defunciones del mes' }]]) assert.match(filaSalud(mas).texto, sola, caso);
  const vence = Date.parse('2027-01-07T04:59:59Z');
  assert.match(filaSalud({ ahora: vence }).texto, /hace un año$/, '72 horas justas');
  assert.match(filaSalud({ ahora: vence + 1000 }).texto, sola, 'un segundo después');
});

test('salud: si no se puede comparar la semana, el dengue muestra los casos que sí tiene', () => {
  const anio = deSalud('dengue-casos', 194106, { nombre: 'Casos de dengue de 2026, hasta la SE 50', datosHasta: '2027-01-02T00:00:00Z' });
  const semana = deSalud('dengue-se', 20849), sinSemana = deSalud('dengue-se', null), sinCambio = deSalud('dengue-cambio', null);
  const muertes = deSalud('defunciones-cambio', 20, { fuente: 'minsa', nombre: 'Muertes por toda causa en noviembre frente a noviembre de 2025' });
  const dichas = 'muertes por toda causa en noviembre: 20 % más que hace un año';
  assert.equal(conSalud([anio, semana, sinCambio, muertes]).texto, `Dengue: 20.849 casos en una semana; ${dichas}`);
  assert.equal(conSalud([anio, semana, sinCambio]).texto, 'Dengue: 20.849 casos en una semana', 'también sin las muertes');
  const delAnio = conSalud([anio, sinSemana, sinCambio, muertes]);
  assert.equal(delAnio.texto, `Dengue: 194.106 casos en 2026, hasta la SE 50; ${dichas}`);
  assert.equal(delAnio.hora, '2027-01-02T00:00:00Z', 'la hora es la de la cifra que se ve');
  assert.equal(conSalud([deSalud('dengue-casos', null), sinSemana, sinCambio, muertes]).texto, `Dengue: sin dato al día; ${dichas}`);
});

test('salud: si falta el dengue, las muertes no ocupan su lugar en silencio', () => {
  assert.equal(filaSalud({ dengue: null }).texto, 'Dengue: sin dato al día; muertes por toda causa en noviembre: 20 % más que hace un año');
  assert.equal(filaSalud({ dengue: null }).hora, '2027-01-04T04:59:59Z');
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

test('un estado oficial sin color que dejó de llegar dice cuál era, y no solo que está atrasado', () => {
  const e = { ...structuredClone(PLANTILLA), id: 'enfen-estado:PE', dimension: 'enfen', nombre: 'Alerta de El Niño Costero (comunicado N.° 22-2026)', ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, valor: null, denominador: null, unidad: 'estado', anterior: null, estado: 'atrasado', motivo: 'El último comunicado leído tiene más de 20 días', nivel: { rango: null, texto: 'Alerta de El Niño Costero', escala: 'ENFEN', original: 'Alerta de El Niño Costero' } };
  const fila = afuera(conDocs((d) => { d.externo.indicadores = [e]; }), AHORA).find((f) => f.id === 'enfen');
  assert.deepEqual([fila.chip, fila.texto, fila.hora], ['atrasado', 'Decía: Alerta de El Niño Costero', e.datosHasta]);
});

test('una medida vence al terminar su día en Lima', () => {
  const m = DOCS.interno.registros.find((r) => r.tipo === 'medida');
  const con = (t) => medidas({ registros: [{ ...m, vence: '2027-01-04', estado: 'pendiente' }] }, Date.parse(t))[0].vencida;
  assert.deepEqual([con('2027-01-05T04:59:59Z'), con('2027-01-05T05:00:00Z')], [false, true]);
});

test('señales: el embalse más vacío, con su porcentaje; el de un modelo no se dice', () => {
  const con = (clase, ...lista) => {
    const d = { ...copia(), interno: null };
    d.externo.fuentes.push({ ...d.externo.fuentes[0], id: 'prueba', clase });
    d.externo.indicadores = lista.map(([id, nombre, lugar, valor, unidad = '%', rango = null]) => ({ ...structuredClone(PLANTILLA), id, fuente: 'prueba', dimension: 'agua', nombre, unidad, valor, nivel: rango === null ? null : { ...PLANTILLA.nivel, rango }, ambito: { nivel: 'punto', codigo: lugar, nombre: lugar } }));
    return senales(d, AHORA).find((s) => s.titulo === 'Ambientales').texto;
  };
  const cortes = ['agua-cortes:PE', 'Cortes de agua en curso', 'Perú', 5, 'cortes'];
  const lagunas = ['embalse:L', 'Llenado del embalse', 'Lagunas (Lima)', 50.1], poechos = ['embalse:P', 'Llenado del embalse', 'Poechos (Piura)', 12.22];
  assert.equal(con('observado', cortes, lagunas, poechos), 'Embalse Poechos (Piura): lleno al 12,2 %');
  assert.equal(con('observado', cortes), 'Cortes de agua en curso: 5 cortes (Perú)');
  assert.equal(con('observado', poechos, ['aviso-x:1', 'Aviso de agua', 'Tumbes', 2, 'nivel', 2]), 'Aviso de agua (Tumbes)');
  assert.doesNotMatch(con('modelo', ['sequia:1', '% de sequía', 'Tumbes', 40]), /%|40/);
});

test('una corrida de hace dos días se dice vieja', () => {
  const de = (t) => corridaDe(DOCS.prospectiva, 'ecmwf-ens', t).vieja;
  assert.deepEqual([de(AHORA), de(AHORA + 48 * H)], [false, true]);
});

test('sin proyección vigente no se inventa un próximo', () => {
  assert.equal(proximo({ externo: null, interno: null, prospectiva: null }, AHORA), null);
  assert.equal(proximo(DOCS, AHORA + 30 * 24 * H), null);
});

/** El titular con esos porcentajes de más de 20 y de más de 50 mm en todas las zonas. */
function titularCon(veinte, cincuenta) {
  const d = copia();
  for (const x of d.prospectiva.pronosticos.filter((q) => q.peligro === 'lluvia'))
    for (const q of x.probabilidades) if (q.evento.includes('20')) q.p = veinte; else if (q.evento.includes('50')) q.p = cincuenta;
  return proximo(d, AHORA);
}

test('desde 40 % de pasar de 50 mm se dice que el modelo suele dar de más; con menos o con el de 20, que ya va corregido, no', () => {
  const dicho = (x) => ['titular', 'texto'].map((k) => x[k].endsWith('; el modelo suele dar de más'));
  assert.deepEqual([[0.9, 0.4], [0.9, 0.39], [0.9, 0]].map(([a, b]) => { const x = titularCon(a, b); return [x.mm, x.p, ...dicho(x)]; }), [[50, 0.4, true, true], [50, 0.39, false, false], [20, 0.9, false, false]]);
});

// --- Modo sala: 3.7.1 ----------------------------------------------------------------------------------------------

test('doce horas en la sala: avisa desde 15 minutos antes, y la pausa detiene el cambio', () => {
  const doc = { querySelector: () => null, addEventListener() {}, documentElement: { classList: { toggle() {} } } }, loc = { hash: '#/' };
  let gira = null;
  const s = sala({ redibuja() {}, expira: () => AHORA + 12 * H, pantalla: () => (loc.hash === '#/viene' ? 2 : 1), loc, doc, reloj: { setInterval: (f) => { gira = f; }, clearInterval() {}, setTimeout() {}, clearTimeout() {} } });
  s.cambia();
  gira();
  assert.equal(loc.hash, '#/viene');
  s.pausa();
  gira();
  assert.equal(loc.hash, '#/viene');
  assert.match(s.avisos(AHORA)[0], /^En pausa desde las \d\d:\d\d: no cambia de pantalla/);
  s.pausa();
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

test('los derrumbes y deslizamientos salen de las vías que cortaron, y sin reporte no se dice que no haya', () => {
  const tramo = (id, causa, familia = 'tramo') => ({ id: `${familia}:${id}`, dimension: 'transporte', nombre: `Panamericana Sur, km 10+000, ${familia === 'tramo' ? 'cerrada' : 'paso restringido'} por ${causa}`, unidad: 'tramo', fuente: 'mtc-vias',
    ambito: { nivel: 'departamento', codigo: '15', nombre: 'Lima' }, valor: null, denominador: null, nivel: null, datosHasta: '2027-01-04T12:00:00Z', estado: 'vigente', motivo: null, anterior: null, enlace: null });
  const con = (...tramos) => {
    const d = copia();
    d.externo.fuentes.push({ ...d.externo.fuentes[0], id: 'mtc-vias', maxAtrasoHoras: 36 });
    const pais = { ...tramo('PE', ''), id: 'vias:PE', ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, valor: 1, denominador: 9 };
    d.externo.indicadores = [...d.externo.indicadores.filter((i) => !/^(tramo|via-|vias:PE)/.test(i.id)), pais, ...tramos];
    const l = deHoy(d);
    return (id) => l.find((x) => x.id === id).ahora;
  };
  const hay = con(tramo(1, 'derrumbe'), tramo(2, 'derrumbe', 'via-limitada'), tramo(3, 'derrumbe', 'via-demora'), tramo(4, 'huaico'), tramo(5, 'vuelco'));
  assert.deepEqual([hay('derrumbes').palabra, hay('derrumbes').texto], ['Conteo', 'Tramos de vías nacionales afectados por esta causa: 3; cerrados: 1 (MTC)']);
  assert.match(hay('deslizamientos').texto, /^Ninguna vía nacional cerrada/);
  assert.equal(hay('deslizamientos').palabra, 'Sin dato', 'ninguna vía cortada no es «sin peligro»');
  assert.match(con()('derrumbes').texto, /sin la lista de tramos/, 'el total llegó y los tramos no');
  const sin = copia();
  sin.externo.indicadores = sin.externo.indicadores.filter((i) => !i.id.startsWith('vias:'));
  assert.match(deHoy(sin).find((x) => x.id === 'derrumbes').ahora.texto, /^No llegó el reporte de vías/);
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

test('la probabilidad corregida se dice corregida, con lo que dio el modelo; sin corregir, que suele dar de más', () => {
  const q = (mm, p, mas) => ({ evento: `lluvia24h>${mm}mm`, p, pVecindad: p, ...mas });
  const doc = (veinte) => ({ pronosticos: [{ peligro: 'dengue', probabilidades: [] }, { peligro: 'lluvia', probabilidades: [veinte, q(50, 0.3)] }] });
  assert.deepEqual([doc(q(20, 0.46, { pModelo: 0.94 })), doc(q(20, 0.94)), doc(q(20, 0.01, { pModelo: 0 })), { pronosticos: [{ peligro: 'dengue' }] }, null].map(corregida), [true, false, true, false, false]);
  const con = String(detalleVerificacion([], true)), sin = String(detalleVerificacion([], false));
  assert.match(con, /En las de 50 y 100 mm, un 27 % quiere decir.*va corregida/s);
  assert.doesNotMatch(con, /sin corregir/);
  assert.match(sin, /<p>Un 27 % quiere decir.*va hoy sin corregir, y el modelo suele dar de más/s);
  const zona = (veinte) => String(detalleZona({ dias: [{ x: { probabilidades: [veinte, q(50, 0.3)], lectura: 'x' } }] }, [{ en: 0, dia: '2026-12-29' }]));
  assert.match(zona({ ...q(20, 0.46, { pModelo: 0.94 }), pVecindad: 0.48 }), /46 % de más de 20 mm \(hasta 48 % a unos 30 km; el modelo dio 94 %\)/);
  assert.match(zona(q(20, 0.46, { pModelo: 0.94 })), /46 % de más de 20 mm \(el modelo dio 94 %\)<.*30 % de más de 50 mm</s);
  assert.match(zona(q(20, 0.94)), /94 % de más de 20 mm</);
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
  assert.match(dice, /52 datos: 52 atrasados \(2 estaban en rojo\)</);
  assert.match(dice, /data-id="aviso-lluvia:1100"[\s\S]*aviso-lluvia:1000"/, 'lo que estaba en rojo se ve de entrada');
});

const RIO = { rango: 0, nombre: 'Umbral del río', estado: 'vigente' }, CALLA = { rango: 3, nombre: 'Aviso de lluvia', estado: 'atrasado' };
test('afuera de una sede: con el aviso sin leer, un nivel bajo es «Incompleto» y uno alto se afirma', () => {
  const dice = (peor, falta) => { const x = enSuZona(peor, falta); return [x.chip, x.palabra, x.texto]; };
  assert.deepEqual(dice(RIO, CALLA), ['sin_dato', 'Incompleto', 'Sin aviso por umbral del río; sin dato: aviso de lluvia, que estaba en rojo']);
  assert.deepEqual(dice({ ...RIO, rango: 2 }, CALLA).slice(0, 2), ['r2', 'Naranja']);
  assert.deepEqual(dice(RIO, null), ['r0', 'Sin aviso', 'Umbral del río']);
  assert.deepEqual(dice({ ...RIO, rango: 1 }, CALLA), ['r1', 'Amarillo', 'Umbral del río; sin dato: aviso de lluvia, que estaba en rojo'], 'un amarillo confirmado conserva su color, como en «Frente externo»');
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

test('entorno: con sedes sin revisar, las agencias sin acceso son un mínimo y «0 agencias» dice en cuántas se miró', () => {
  const con = (...accesos) => {
    const d = conCorte('2027-01-04T12:00:00Z'), modelo = d.registros.find((r) => r.tipo === 'entorno'), sedes = d.registros.filter((r) => r.tipo === 'sede' && r.activa);
    d.registros = d.registros.filter((r) => r.tipo !== 'entorno').concat(accesos.map((acceso, k) => ({ ...modelo, id: `entorno:${k}`, sede: sedes[k].sede, acceso })));
    return adentro(d, AHORA).find((b) => b.id === 'entorno');
  };
  assert.equal(con('isla').grande, 'al menos 1 agencia');
  assert.equal(con('isla', 'libre', 'libre').grande, '1 agencia');
  assert.equal(con('isla').texto, 'no se puede abrir por inaccesibilidad de la zona');
  assert.deepEqual([con('libre', 'libre').grande, con('libre', 'libre').texto], ['0 agencias', 'sin poder abrir por el acceso, en las 2 sedes revisadas']);
  assert.equal(con('libre').texto, 'sin poder abrir por el acceso, en la única sede revisada');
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
  assert.equal(fila(d, 'quebradas').cifra, '42 distritos con aviso en todo el Perú', 'sin nada a mano, la cuenta del país dice que lo es');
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

test('sin ningún aviso de quebradas leído, ninguna sede sale «Sin aviso»; y lo que calla va antes que lo que venció', () => {
  const d = conAvisos(['20', 'Piura', 'departamento', 0]), sede = DOCS.interno.registros.find((r) => r.tipo === 'sede' && r.activa);
  d.interno.registros = [{ ...sede, ubigeo: '200101' }];
  const suya = () => agencias(d, AHORA)[0].afuera;
  assert.equal(suya().palabra, 'Sin aviso');
  const pais = { ...d.externo.indicadores[0], id: 'quebradas-distritos:PE', dimension: 'quebradas', nivel: null, valor: null, estado: 'sin_dato', motivo: 'no llegó', ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' } };
  d.externo.indicadores.push(pais);
  assert.deepEqual([suya().palabra, suya().texto], ['Incompleto', 'Sin aviso por aviso meteorológico vigente; sin dato: aviso de quebradas']);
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
  assert.equal(enSuZona(RIO, suyo).texto, 'Sin aviso por umbral del río; aviso de quebradas del 18 dic: ya venció');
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

// --- Lo de afuera de verdad con lo interno de ejemplo ---------------------------------------------------------------

/** Los tres documentos con lo de los robots de verdad y lo interno inventado, como está el sitio. */
const mixtos = () => { const d = copia(); d.externo.demo = false; d.prospectiva.demo = false; return d; };
const todoReal = () => { const d = mixtos(); d.interno.demo = false; return d; };

test('un hecho inventado no entra entre los avisos de verdad, ni llena el hueco si no hay ninguno', () => {
  const hecho = DOCS.interno.registros.find((r) => r.tipo === 'registro_externo');
  const esta = (docs) => afuera(docs, AHORA).some((f) => f.lista.some((i) => i.id === hecho.id));
  assert.deepEqual([mixtos(), { ...mixtos(), externo: null }, copia(), todoReal()].map(esta), [false, false, true, true]);
});

test('las agencias inventadas no ordenan los avisos ni las zonas, y su configuración no resalta lluvia', () => {
  const orden = (d) => {
    const provincia = (codigo) => ({ ...structuredClone(PLANTILLA), id: `aviso-lluvia:${codigo}`, ambito: { nivel: 'provincia', codigo, nombre: codigo } });
    d.externo.indicadores = [provincia('0401'), provincia('2001')]; // Piura (20) tiene agencias de ejemplo; Arequipa (04), no
    return afuera(d, AHORA).find((f) => f.id === 'lluvia').lista.map((i) => i.ambito.codigo);
  };
  assert.deepEqual([orden(mixtos()), orden(todoReal())], [['0401', '2001'], ['2001', '0401']]);

  const perdidas = (d) => zonas(d, AHORA).reduce((n, z) => n + z.perdida, 0);
  assert.equal(perdidas(mixtos()), 0);
  assert.ok(perdidas(todoReal()) > 0);

  const resaltadas = (d) => {
    d.interno.configuracion.reglas['P.accion'] = 0.0001;
    return lluvia(d, AHORA).flatMap((z) => z.dias).filter((c) => c?.actua).length;
  };
  assert.ok(resaltadas(todoReal()) > resaltadas(mixtos()));
});

test('el titular habla de lo de afuera y no de lo que no cuadra, que va en «Por verificar»', () => {
  assert.ok(contrastar(todoReal(), AHORA).noCuadran > 0);
  assert.doesNotMatch(titular(afuera(todoReal(), AHORA)), /cuadra|compar|contradice/);
});

test('un aviso de quebradas en muchos distritos nombra departamentos, también si llegó resumido por provincia', () => {
  const aviso = DOCS.externo.indicadores.find((i) => i.id === 'aviso-lluvia:20');
  const dice = (lugares, mas = []) => {
    const d = copia();
    d.interno.demo = false; d.externo.demo = false;
    d.interno.registros = [...d.interno.registros.filter((r) => r.tipo !== 'registro_externo'), ...mas];
    d.externo.indicadores = lugares.map(([codigo, rango]) => ({
      ...aviso, id: `aviso-quebradas:${codigo}`, dimension: 'quebradas', nivel: { ...aviso.nivel, rango },
      ambito: { nivel: codigo.length === 4 ? 'provincia' : 'distrito', codigo, nombre: `Lugar ${codigo}` },
    }));
    return afuera(d, AHORA).find((f) => f.id === 'quebradas').texto;
  };
  const AVISO = 'Aviso de posible huaico en ';
  const distritos = ['040101', '040102', '040501', '060101', '060201', '200101'].map((c) => [c, 3]);
  assert.equal(dice(distritos), `${AVISO}Piura, Arequipa y 1 departamento más`, 'primero donde hay sedes propias');
  assert.equal(dice([['0401', 3], ['0405', 3], ['0406', 1], ['060101', 3]]), `${AVISO}Arequipa y Cajamarca`);
  assert.equal(dice([['0401', 3], ['040501', 3]]), `${AVISO}Arequipa`, 'no «Lugar 0401 (Arequipa)»: hay otra provincia en ese nivel');
  const huaico = { ...DOCS.interno.registros.find((r) => r.tipo === 'registro_externo'), id: 'registro_externo:h', dimension: 'quebradas', hecho: 'Huaico', rango: 3,
    vigenteHasta: '2027-01-09T00:00:00Z', ambito: { nivel: 'distrito', codigo: '150118', nombre: 'Lurigancho' } };
  assert.equal(dice([['040101', 1]], [huaico]), 'Lurigancho (Lima)');
  assert.equal(dice([['040101', 3]], [huaico]), 'Registrado en Lurigancho (Lima); aviso de posible huaico en Arequipa', 'un aviso y un huaico que ya bajó no van en la misma lista');
  const varios = ['150118', '150103', '150106'].map((codigo) => ({ ...huaico, id: `registro_externo:${codigo}`, ambito: { nivel: 'distrito', codigo, nombre: `D${codigo}` } }));
  assert.match(dice([['040101', 3]], varios), /^Registrado en .+ y 1 lugar más; aviso /, 'tres distritos de Lima no son departamentos');
});

test('el aviso de quebradas no se lee como un huaico: ni en la fila, ni en la cinta, ni en su detalle; el titular sigue corto', () => {
  const d = copia(), aviso = d.externo.indicadores.find((i) => i.id === 'aviso-lluvia:20');
  d.interno.registros = d.interno.registros.filter((r) => r.tipo !== 'registro_externo');
  d.externo.indicadores = [{ ...aviso, id: 'aviso-quebradas:200101', dimension: 'quebradas', nivel: { ...aviso.nivel, rango: 3 } }];
  const filas = afuera(d, AHORA), f = filas.find((x) => x.id === 'quebradas');
  assert.equal(f.texto, 'Aviso de posible huaico en Piura');
  assert.equal(f.grupo, 'riesgo');
  const tarde = structuredClone(d);
  tarde.externo.indicadores[0].estado = 'atrasado';
  assert.equal(afuera(tarde, AHORA).find((x) => x.id === 'quebradas').texto, 'El aviso estaba en rojo en Piura');
  assert.ok(alertasRojas(filas).find((a) => a.tema === 'quebradas').texto.startsWith(f.texto));
  assert.match(titular(filas, TODO_CUADRA), /^Rojo en Piura por quebradas/);
  const detalle = String(detalleDimension(f, AHORA));
  assert.match(detalle, /no un huaico confirmado/);
  assert.deepEqual([...detalle.matchAll(/Nivel (\d):<\/strong> ([^<,.]+)/g)].map((m) => [m[1], m[2].split(' ').at(-1)]), [['4', 'extrema'], ['3', 'fuerte'], ['2', 'moderada'], ['1', 'aviso']]);
  assert.doesNotMatch(String(detalleDimension(filas.find((x) => x.id === 'lluvia'), AHORA)), /Qué significa cada nivel/);
});

test('con dos secciones plegadas y todos los temas en verde, la tira angosta también lo dice', async () => {
  const { DISPOSICION } = await import(new URL('../../../public/assets/js/tablero/paneles.js', import.meta.url));
  const v = deDocs(copia(), AHORA), verde = (t) => ({ ...t, color: { ...t.color, rango: 0, chip: 'r0', palabra: 'Verde', equipo: true, mandan: [], tapados: [] } });
  const html = String(pantalla1({ ...v, temas: v.temas.map(verde), sueltas: [], disposicion: { ...DISPOSICION, pliega: true, plegadas: ['afuera', 'mapa'] } }, AHORA));
  const tira = /data-seccion="afuera".*?<span class="tb-peor">(.*?)<\/header>/s.exec(html)?.[1] || '';
  assert.match(tira.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' '), /Verde: 5 temas/);
});
