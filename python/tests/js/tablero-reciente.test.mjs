// Qué es nuevo, qué es agravante, en qué orden va y qué entra en la cinta de alertas rojas.
import assert from 'node:assert/strict';
import test from 'node:test';
import { afuera, alertasRojas, delGrupo, sinRojos, titular } from '../../../public/assets/js/tablero/modelo1.js';
import { detalleDimension } from '../../../public/assets/js/tablero/pantalla1.js';
import { lugarDe } from '../../../public/assets/js/tablero/cinta.js';
import { cuandoFue } from '../../../public/assets/js/tablero/tiempo.js';
import { agravantes, ordena } from '../../../public/assets/js/tablero/reciente.js';
import { senales } from '../../../public/assets/js/tablero/modelo2.js';

const AHORA = Date.parse('2026-12-25T23:00:00Z');
const PE = { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' };
const dep = (codigo, nombre) => ({ nivel: 'departamento', codigo, nombre });
const LIMA = dep('15', 'Lima'), TUMBES = dep('24', 'Tumbes');
const fuente = (id, clase = 'reporte') => ({ id, clase, institucion: id, producto: id, url: 'https://x.pe/', maxAtrasoHoras: 9600 });
const i = (id, dimension, ambito, valor, datosHasta, mas = {}) => ({ id, dimension, nombre: id, unidad: 'casos', fuente: 'f', ambito, valor, denominador: null, nivel: null, datosHasta, estado: 'vigente', motivo: null, anterior: null, enlace: null, ...mas });
const docs = (...indicadores) => ({ interno: null, prospectiva: null, externo: { generadoEn: '2026-12-25T22:50:00Z', fuentes: [fuente('f'), fuente('a', 'aviso')], indicadores } });
const fila = (d, id, t = AHORA) => afuera(d, t).find((f) => f.id === id);

const OCTUBRE = i('conflictos:PE', 'social', PE, 192, '2026-11-01T04:59:59Z');
const cuenta = (n) => i('protestas:PE', 'social', PE, n, '2026-12-25T20:00:00Z');
const PROTESTA = i('protesta:1', 'social', dep('16', 'Loreto'), null, '2026-12-23T22:00:00Z', { nombre: 'Protesta de docentes' });

test('los conflictos de octubre no salen en «Frente externo»: sale la protesta nueva, y octubre queda como agravante', () => {
  const f = fila(docs(OCTUBRE, cuenta(1), PROTESTA), 'social');
  assert.deepEqual([f.palabra, f.texto, f.hora], ['Otro motivo', 'Protesta de docentes', PROTESTA.datosHasta]);
  assert.deepEqual(agravantes([f], 3).map((x) => x.i.id), ['conflictos:PE']);
});

// Los cuatro primeros son títulos de la Defensoría de noviembre y diciembre de 2026; los demás prueban los bordes.
for (const [grupo, nombre] of [['calma', 'Protesta de docentes por falta de pago en Mariscal Ramón Castilla y Alto Amazonas'], ['calma', 'Supervisa atención de personas heridas y situación de detenidos tras disturbios en Oxapampa'],
  ['calma', 'Supervisa el desarrollo de huelga nacional indefinida convocada por el SINTRAP INPE'], ['calma', 'Se despliega en Huánuco para acompañar la protesta'],
  ['crisis', 'Protesta por falta de agua en Talara'], ['crisis', 'Bloqueo de la Panamericana Norte en Chala'], ['crisis', 'Protesta de damnificados por lluvias en Tumbes'], ['crisis', 'Protesta por escasez de gas en Tacna'],
  ['crisis', 'Saqueo de un mercado en Piura'], ['crisis', 'Protesta por falta de medicinas en Loreto'], ['calma', 'Protesta de comerciantes en Agua Blanca'], ['calma', 'Protesta de vecinos de Puente Piedra por inseguridad']]) {
  test(`«${nombre}» va en ${grupo}`, () => assert.equal(fila(docs(cuenta(1), { ...PROTESTA, nombre }), 'social').grupo, grupo));
}

test('una protesta ligada a la emergencia va antes que otra más nueva de otro motivo', () => {
  const otra = { ...PROTESTA, id: 'protesta:2', nombre: 'Protesta por falta de agua en Talara', datosHasta: '2026-12-21T22:00:00Z' };
  const f = fila(docs(cuenta(2), PROTESTA, otra), 'social');
  assert.deepEqual([f.palabra, f.texto, f.hora], ['Nuevo', 'Protesta por falta de agua en Talara; y 1 nota más en 7 días', otra.datosHasta]);
});

test('en cada detalle se pliega lo que está en cero o sin aviso, y no lo que falta, lo anotado a mano ni un total del país', () => {
  const lluvia = (codigo, nombre, mas) => i(`aviso-lluvia:${codigo}`, 'lluvia', dep(codigo, nombre), null, '2026-12-25T05:00:00Z', { fuente: 'a', ...mas });
  const nivel = (rango) => ({ nivel: { rango, texto: '', escala: '', original: rango } });
  const dice = (d, id) => detalleDimension(fila(d, id), AHORA).toString().split('<details class="tb-resto tb-calma">');
  const [arriba, debajo] = dice(docs(lluvia('20', 'Piura', nivel(2)), lluvia('08', 'Cusco', nivel(0)), lluvia('16', 'Loreto', { estado: 'sin_dato', datosHasta: null, motivo: 'no llegó' })), 'lluvia');
  assert.ok(/Piura/.test(arriba) && /Loreto/.test(arriba) && !/Cusco/.test(arriba));
  assert.match(debajo, /<summary>1 lugar sin alertas ni casos<.*Cusco/s);
  const dengue = (codigo, nombre, valor, unidad = 'casos') => i(`dengue-${unidad}:${codigo}`, 'salud', codigo === 'PE' ? PE : dep(codigo, nombre), valor, '2026-12-25T05:00:00Z', { unidad });
  const [ve, plegado] = dice(docs(dengue('PE', '', 0), dengue('21', 'Puno', 0), dengue('20', 'Piura', 5), dengue('20', 'Piura', 0, '%')), 'salud');
  assert.deepEqual([/Perú/.test(ve), ve.split('Piura').length - 1, /Puno/.test(ve), /Puno/.test(plegado)], [true, 2, false, true]);
  assert.match(dice(docs(lluvia('08', 'Cusco', nivel(0))), 'lluvia')[0], /Ningún lugar con alertas/);
});

test('sin protestas nuevas se dice eso, y no el número de octubre', () => {
  const f = fila(docs(OCTUBRE, cuenta(0)), 'social');
  assert.match(f.texto, /no informó protestas nuevas/);
  assert.equal(f.cifra, '');
});

test('si se contaron protestas y no llegó cuáles son, no se dice que no hubo', () => {
  const f = fila(docs(cuenta(2), PROTESTA), 'social', AHORA + 25 * 3600e3); // el hecho suelto venció y su conteo todavía no
  assert.match(f.texto, /2 notas sobre protestas en 7 días; no llegó el detalle/);
  assert.match(fila(docs(cuenta(1)), 'social').texto, /una nota sobre protestas/);
});

test('si se contaron faltantes o emergencias y no llegó cuáles son, no se dice que no hubo', () => {
  assert.match(fila(docs(notas(2)), 'medicinas').texto, /faltantes en 2 notas en 30 días; no llegó el detalle/);
  assert.match(fila(docs(notas(0)), 'medicinas').texto, /no informó faltantes/);
  assert.match(fila(docs(...GAS), 'combustible', AHORA + 25 * 3600e3).texto, /^No llegó un dato más nuevo: suministro en emergencia en Arequipa y Tacna/);
});

test('un dato del que solo se sabe el día no lleva hora', () => {
  assert.deepEqual(['2026-12-25T05:00:00Z', '2026-12-24T05:00:00Z', '2026-12-20T05:00:00Z', '2026-12-24T06:00:00Z'].map((x) => cuandoFue(x, AHORA)), ['hoy', 'ayer', '20 dic', 'ayer 01:00']);
});

test('la cinta vacía solo dice «sin rojos» si no falta lo que estaba en rojo', () => {
  const dice = (d, t = AHORA) => sinRojos(afuera(d, t), d.externo, t);
  const lluvia = (rango, estado) => i('aviso-lluvia:20', 'lluvia', dep('20', 'Piura'), null, '2026-12-25T05:00:00Z', { fuente: 'a', estado, motivo: 'x', nivel: { rango, texto: '', escala: '', original: rango } });
  const agua = (n, estado) => ({ ...imprevistos('PE', PE, n, 4), estado, motivo: 'x' });
  assert.match(dice(docs(lluvia(0, 'vigente'))).rotulo, /^Sin avisos ni eventos en rojo en los temas del Tablero$/);
  assert.match(dice(docs(lluvia(2, 'atrasado'))).rotulo, /^Sin avisos ni eventos en rojo/);
  assert.match(dice(docs(agua(0, 'atrasado'))).rotulo, /^Sin avisos ni eventos en rojo/);
  const calla = dice(docs(lluvia(3, 'atrasado'), agua(3, 'atrasado')));
  assert.match(calla.rotulo, /^Sin dato nuevo/);
  assert.match(calla.texto, /^(?:Lluvia y Agua|Agua y Lluvia):/);
  assert.match(dice({ interno: null, prospectiva: null, externo: null }).rotulo, /^Sin dato/);
});

test('un hecho en rojo que dejó de llegar también cuenta, aunque su conteo sea cero o no esté; uno que no era rojo, no', () => {
  const calla = (x) => { const d = docs({ ...x, estado: 'atrasado', motivo: 'x' }); return sinRojos(afuera(d, AHORA), d.externo, AHORA).rotulo; };
  assert.match(calla(gas('04', 'Arequipa', '2026-12-24T05:00:00Z')), /^Sin dato nuevo/);
  assert.match(calla(i('tramo:1', 'transporte', LIMA, null, '2026-12-24T05:00:00Z')), /^Sin dato nuevo/);
  assert.match(calla(i('via-demora:1', 'transporte', LIMA, null, '2026-12-24T05:00:00Z')), /^Sin avisos ni eventos en rojo/);
});

test('lo que dejó de llegar se dice aunque la cinta lleve otro rojo', () => {
  const lluvia = i('aviso-lluvia:20', 'lluvia', dep('20', 'Piura'), null, '2026-12-25T05:00:00Z', { fuente: 'a', estado: 'atrasado', motivo: 'x', nivel: { rango: 3, texto: '', escala: '', original: 3 } });
  const falta = (...l) => { const d = docs(...AGUA, ...l), filas = afuera(d, AHORA); return [alertasRojas(filas).every((a) => a.tema === 'agua'), sinRojos(filas, d.externo, AHORA).falta]; };
  assert.deepEqual(falta(lluvia), [true, ['Lluvia']]);
  assert.deepEqual(falta(), [true, undefined]);
});

test('si falló una fuente que puede dar rojo, la cinta no dice que no hay rojos', () => {
  const dice = (id, dimension, estado, clase = 'reporte') => {
    const d = docs(i(`${id}:PE`, dimension, PE, null, null, { fuente: id, estado: 'sin_dato', motivo: 'no respondió' }));
    d.externo.fuentes.push({ ...fuente(id, clase), estado });
    return sinRojos(afuera(d, AHORA), d.externo, AHORA);
  };
  for (const id of ['sunass-cortes', 'mtc-vias']) assert.match(dice(id, id === 'mtc-vias' ? 'transporte' : 'agua', 'error').rotulo, /^No se sabe/);
  assert.match(dice('senamhi-avisos', 'lluvia', 'error', 'aviso').texto, /^Lluvia: no respondió/);
  assert.match(dice('senamhi-avisos', 'lluvia', 'ok', 'aviso').rotulo, /^No se sabe/, 'respondió, pero no dejó ningún nivel: puede haber un rojo');
  assert.match(dice('senamhi-umbrales', 'lluvia', 'ok', 'observado').rotulo, /^Sin avisos/, 'un hueco de una que no da avisos');
  assert.match(dice('inei', 'alimentos', 'error').rotulo, /^Sin avisos/, 'esa fuente no da rojos');
});

test('con los datos vencidos de una fuente que puede dar rojo, la cinta no dice que no hay rojos', () => {
  const dice = (horas, mas = {}) => {
    const d = docs({ ...imprevistos('PE', PE, 0, 4), fuente: 'sunass-cortes', datosHasta: new Date(AHORA - horas * 3600e3).toISOString() });
    d.externo.fuentes.push({ ...fuente('sunass-cortes'), estado: 'ok', maxAtrasoHoras: 24, datosHasta: d.externo.indicadores[0].datosHasta, ...mas });
    return sinRojos(afuera(d, AHORA), d.externo, AHORA).rotulo;
  };
  assert.match(dice(23), /^Sin avisos/);
  assert.match(dice(25), /^No se sabe/);
  assert.match(dice(23, { estado: 'atrasado' }), /^No se sabe/);
});

test('en «Lo que viene», un aviso oficial de quebradas va antes que los cortes imprevistos', () => {
  const aviso = (rango) => i('aviso-quebradas:24', 'quebradas', dep('24', 'Tumbes'), null, '2026-12-25T05:00:00Z', { fuente: 'a', nombre: 'Quebradas', nivel: { rango, texto: '', escala: '', original: rango } });
  const dice = (rango) => senales(docs(imprevistos('PE', PE, 8, 10), aviso(rango)), AHORA).find((s) => s.titulo === 'Ambientales').texto;
  for (const rango of [1, 2, 3]) assert.match(dice(rango), /Tumbes/);
  assert.match(dice(0), /Perú/);
});

test('si solo queda información antigua, la fila lo dice y no la muestra como de hoy', () => {
  const f = fila(docs(OCTUBRE), 'social');
  assert.deepEqual([f.chip, f.palabra, f.lista.length], ['atrasado', 'Antiguo', 0]);
  assert.match(f.texto, /en su detalle/); // «Lo que viene» solo muestra algunos
});

test('si además no respondió la fuente de hoy, la fila dice la falla y no «Antiguo»', () => {
  const caida = i('defensoria-notas:PE', 'social', PE, null, null, { fuente: 'a', estado: 'sin_dato', motivo: 'Defensoría: no respondió' });
  const f = fila(docs(OCTUBRE, caida), 'social');
  assert.notEqual(f.palabra, 'Antiguo');
  assert.match(f.texto, /no respondió/);
});

test('dos rojos juntos llevan la hora del leído hace más tiempo, en la fila y en la cinta', () => {
  const rio = (id, donde, hora) => i(`rio:${id}`, 'rios', donde, 5, hora, { fuente: 'a', nivel: { rango: 3, texto: '', escala: '', original: 3 } });
  const d = docs(rio('20', dep('20', 'Piura'), '2026-12-25T01:00:00Z'), rio('24', TUMBES, '2026-12-25T20:00:00Z'));
  assert.deepEqual([fila(d, 'rios').hora, alertasRojas(afuera(d, AHORA))[0].hora], ['2026-12-25T01:00:00Z', '2026-12-25T01:00:00Z']);
});

test('salud tiene 21 días, como su boletín, y los demás 7; el ENFEN rige hasta su próximo comunicado', () => {
  const hace = (dias) => new Date(AHORA - dias * 86400e3).toISOString();
  const antiguo = (dimension, dias) => fila(docs(i('x:PE', dimension, PE, 5, hace(dias))), dimension).antiguos.length === 1;
  assert.deepEqual([17, 20.9, 21.1].map((dias) => antiguo('salud', dias)), [false, false, true]);
  assert.deepEqual([antiguo('alimentos', 6.9), antiguo('alimentos', 7.1)], [false, true]);
  assert.equal(antiguo('enfen', 19), false);
});

const corte = (n, tipo, donde, hora) => i(`corte-${tipo}:${n}`, 'agua', donde, null, hora, { nombre: `Tipo: ${tipo === 'imprevisto' ? 'imprevista' : 'programada'}. Servicio: agua potable.` });
const imprevistos = (codigo, donde, valor, denominador) => i(`agua-imprevistos:${codigo}`, 'agua', donde, valor, '2026-12-25T22:00:00Z', { denominador, unidad: 'cortes en curso' });
const AGUA = [imprevistos('PE', PE, 3, 4), imprevistos('24', TUMBES, 1, 1), imprevistos('15', LIMA, 2, 3), corte(1, 'imprevisto', LIMA, '2026-12-11T17:00:00Z'), corte(2, 'imprevisto', LIMA, '2026-12-25T20:00:00Z'), corte(3, 'programado', LIMA, '2026-12-25T21:00:00Z'), corte(4, 'imprevisto', TUMBES, '2026-12-21T20:00:00Z')];

test('un corte imprevisto pone el agua en rojo; solo programados, no', () => {
  const f = fila(docs(...AGUA), 'agua');
  assert.deepEqual([f.chip, f.texto, f.cifra], ['r3', 'Cortes imprevistos en Lima y Tumbes', '3 imprevistos de 4 en curso']);
  assert.equal(fila(docs(imprevistos('PE', PE, 1, 26), corte(4, 'imprevisto', TUMBES, '2026-12-21T20:00:00Z')), 'agua').cifra, '1 imprevisto de 26 en curso');
  assert.notEqual(fila(docs(imprevistos('PE', PE, 0, 1), corte(3, 'programado', LIMA, '2026-12-25T21:00:00Z')), 'agua').chip, 'r3');
});

test('el rojo propio no es un aviso oficial: no entra en el titular', () => {
  const t = titular(afuera(docs(...AGUA), AHORA), { sinInterno: true });
  assert.doesNotMatch(t, /Rojo/);
});

const VIAS = [i('vias:PE', 'transporte', PE, 5, '2026-12-25T05:00:00Z'), i('vias:15', 'transporte', LIMA, 5, '2026-12-25T05:00:00Z')];
const nivelEn = (dimension, rango, mas = {}) => i(`aviso-x-${dimension}:24`, dimension, TUMBES, null, '2026-12-25T05:00:00Z', { fuente: 'a', nivel: { rango, texto: '', escala: '', original: String(rango) }, ...mas });
const elTitular = (...l) => titular(afuera(docs(...l), AHORA), { sinInterno: true });

for (const [tema, propios] of [['transporte', VIAS], ['agua', AGUA]]) {
  test(`${tema}: un naranja oficial sigue en el titular y en la fila aunque el tema esté en rojo propio`, () => {
    const aviso = nivelEn(tema, 2), f = fila(docs(...propios, aviso), tema);
    assert.match(elTitular(...propios, aviso), new RegExp(`^Naranja en Tumbes por ${tema}`));
    assert.equal(elTitular(...propios, aviso), elTitular(aviso));
    assert.equal(f.chip, 'r3');
    assert.match(f.texto, /; naranja en Tumbes$/);
  });
  test(`${tema}: el rojo de una fuente que calló sigue en el titular y en la fila`, () => {
    const mudo = nivelEn(tema, 3, { estado: 'atrasado', motivo: 'no llegó' });
    assert.match(elTitular(...propios, mudo), new RegExp(`^Sin dato nuevo de ${tema}: estaba en rojo en Tumbes`));
    assert.match(fila(docs(...propios, mudo), tema).texto, /; estaba en rojo en Tumbes$/);
  });
}

const enDistrito = (codigo, nombre) => ({ nivel: 'distrito', codigo, nombre });
const via = (familia, n, donde, hora) => i(`${familia}:${n}`, 'transporte', donde, null, hora, { nombre: `Vía ${n}, km ${n}, cerrada por huaico` });
const CERRADAS = [via('tramo', 1, enDistrito('040206', 'Ocoña (Arequipa)'), '2026-12-10T05:00:00Z'), via('tramo', 2, enDistrito('150728', 'San Mateo (Lima)'), '2026-12-24T05:00:00Z')];
const LIMITADA = via('via-limitada', 3, enDistrito('200115', 'Castilla (Piura)'), '2026-12-25T05:00:00Z');
const DEMORA = via('via-demora', 4, enDistrito('230101', 'Tacna (Tacna)'), '2026-12-25T06:00:00Z');
const SIN_CERRADAS = i('vias:PE', 'transporte', PE, 0, '2026-12-25T05:00:00Z', { denominador: 2 });

test('una vía cerrada va en rojo con su distrito y departamento, y en la cinta con su kilómetro', () => {
  const d = docs(...VIAS, ...CERRADAS, LIMITADA, DEMORA), f = fila(d, 'transporte');
  assert.deepEqual([f.chip, f.texto, f.grupo], ['r3', 'Vías cerradas en San Mateo (Lima) y Ocoña (Arequipa)', 'crisis']);
  const textos = alertasRojas(afuera(d, AHORA)).map((x) => x.texto);
  assert.ok(textos.includes('Ocoña (Arequipa): Vía 1, km 1, cerrada por huaico'));
  assert.equal(textos.some((x) => /Castilla|Tacna/.test(x)), false);
});

test('sin ninguna cerrada, la restringida da naranja o amarillo, va en riesgo y no entra en la cinta', () => {
  for (const [l, chip, texto] of [[[LIMITADA, DEMORA], 'r2', /Castilla \(Piura\)$/], [[DEMORA], 'r1', /Tacna \(Tacna\)$/]]) {
    const d = docs(SIN_CERRADAS, ...l), f = fila(d, 'transporte');
    assert.deepEqual([f.chip, f.grupo, alertasRojas(afuera(d, AHORA)).length], [chip, 'riesgo', 0]);
    assert.match(f.texto, texto);
    assert.doesNotMatch(elTitular(SIN_CERRADAS, ...l), /Naranja|Amarillo/);
  }
});

test('un nivel oficial más alto que una vía restringida llena la fila, y la vía se dice aparte', () => {
  const f = fila(docs(SIN_CERRADAS, LIMITADA, nivelEn('transporte', 3)), 'transporte');
  assert.deepEqual([f.chip, f.texto, f.tambien], ['r3', 'Tumbes', 'Paso restringido en Castilla (Piura)']);
});

test('con el mismo nivel, el oficial llena la fila y el propio se dice aparte', () => {
  const f = fila(docs(SIN_CERRADAS, LIMITADA, nivelEn('transporte', 2)), 'transporte');
  assert.deepEqual([f.chip, f.texto, f.tambien], ['r2', 'Tumbes', 'Paso restringido en Castilla (Piura)']);
});

test('en el detalle, una provincia o un distrito de cualquier fuente va con su departamento', () => {
  const aviso = (nivel, codigo, nombre) => nivelEn('lluvia', 2, { id: `aviso-lluvia:${codigo}`, ambito: { nivel, codigo, nombre } });
  const f = fila(docs(aviso('provincia', '2007', 'Talara'), aviso('distrito', '200701', 'Pariñas'), aviso('departamento', '20', 'Piura')), 'lluvia');
  const lugares = [...detalleDimension(f, AHORA).toString().matchAll(/<th scope="row">([^<]*)/g)].map((x) => x[1].trim());
  assert.deepEqual(lugares.sort(), ['Pariñas (Piura)', 'Piura', 'Talara (Piura)']);
});

test('en el detalle la cerrada va antes que la restringida; y la restringida de hace más de una semana es agravante', () => {
  const vieja = via('via-demora', 5, LIMA, '2026-12-17T05:00:00Z'), f = fila(docs(...VIAS, DEMORA, LIMITADA, ...CERRADAS, vieja), 'transporte');
  assert.deepEqual(ordena(f.lista, () => 0).slice(0, 4).map((x) => x.id), ['tramo:2', 'tramo:1', 'via-limitada:3', 'via-demora:4']);
  assert.deepEqual(f.antiguos.map((x) => x.id), ['via-demora:5']);
});

test('un nivel anotado a mano también se nombra junto al rojo propio', () => {
  const d = docs(...VIAS);
  d.interno = { registros: [{ tipo: 'registro_externo', id: 'm', dimension: 'transporte', hecho: 'Puente dañado', ambito: TUMBES, valor: null, rango: 2, corte: '2026-12-25T20:00:00Z', vigenteHasta: '2026-12-26T20:00:00Z', fuente: 'MTC', enlace: null }] };
  assert.match(titular(afuera(d, AHORA), { sinInterno: true }), /^Naranja en Tumbes por transporte/);
  assert.match(fila(d, 'transporte').texto, /^Vías nacionales interrumpidas en Lima; naranja en Tumbes$/);
});

const origenes = (d) => alertasRojas(afuera(d, AHORA)).map((x) => `${x.tipoOrigen} ${x.emisor}`);

test('un aviso oficial, un rojo a mano y un corte propio coexisten, cada uno con su origen y sus lugares', () => {
  const rojo = (id, fuente, donde, nombre) => i(id, 'agua', donde, null, '2026-12-25T05:00:00Z', { fuente, nombre, nivel: { rango: 3, texto: '', escala: '', original: 3 } });
  const d = docs(rojo('aviso:20', 'a', dep('20', 'Piura'), 'Aviso'), rojo('mano:24', 'h', TUMBES, 'Planta de agua inundada'), ...AGUA);
  d.externo.fuentes.push(fuente('h', 'manual'));
  const l = alertasRojas(afuera(d, AHORA)), de = (o) => l.filter((x) => x.tipoOrigen === o);
  assert.deepEqual([de('oficial').length, de('manual').length, de('propio').length], [1, 1, 4]);
  assert.deepEqual([de('oficial')[0].emisor, de('manual')[0].emisor, de('propio')[0].emisor], ['a', 'h', 'f']);
  assert.match(de('oficial')[0].texto, /Piura/);
  assert.doesNotMatch(de('oficial')[0].texto, /Tumbes|inundada/);
  assert.match(de('manual')[0].texto, /Tumbes · Planta de agua inundada/);
});

test('un rojo de modelo se ve en la cinta aunque la fila muestre los cortes propios', () => {
  const d = docs(...AGUA, i('m:20', 'agua', dep('20', 'Piura'), null, '2026-12-25T05:00:00Z', { fuente: 'm', nivel: { rango: 3, texto: '', escala: '', original: 3 } }));
  d.externo.fuentes.push(fuente('m', 'modelo'));
  assert.deepEqual(origenes(d), ['modelo m', 'propio f', 'propio f', 'propio f', 'propio f']);
});

test('un rojo que solo prevé un modelo entra en la cinta y se dice que es un modelo', () => {
  const d = docs(nivelEn('rios', 3, { fuente: 'm' }));
  d.externo.fuentes.push(fuente('m', 'modelo'));
  assert.deepEqual(origenes(d), ['modelo m']);
});

test('la cinta trae solo lo rojo: el resumen, cada corte imprevisto de más nuevo a más antiguo, y nunca el programado', () => {
  const l = alertasRojas(afuera(docs(...AGUA, OCTUBRE, cuenta(1), PROTESTA), AHORA));
  assert.equal(l[0].texto, '3 cortes imprevistos en rojo: Lima 2, Tumbes 1');
  assert.deepEqual(l.slice(1).map((x) => x.hora), ['2026-12-25T20:00:00Z', '2026-12-21T20:00:00Z', '2026-12-11T17:00:00Z']);
  assert.equal(l.some((x) => /programada|docentes/.test(x.texto)), false);
});

test('un aviso oficial rojo va primero en la cinta; uno naranja o vencido no entra', () => {
  const aviso = (rango, estado) => i('aviso-lluvia:20', 'lluvia', dep('20', 'Piura'), null, '2026-12-25T05:00:00Z', { fuente: 'a', estado, motivo: 'x', nivel: { rango, texto: '', escala: '', original: rango } });
  const temas = (a) => alertasRojas(afuera(docs(a, ...AGUA), AHORA)).map((x) => x.tema);
  assert.equal(temas(aviso(3, 'vigente'))[0], 'lluvia');
  for (const a of [aviso(2, 'vigente'), aviso(3, 'atrasado')]) assert.equal(temas(a).includes('lluvia'), false);
});

test('si el robot se detiene un día, los hechos sueltos dejan de darse por vigentes', () => {
  assert.equal(alertasRojas(afuera(docs(corte(1, 'imprevisto', LIMA, '2026-12-11T17:00:00Z')), AHORA)).length, 1);
  assert.equal(alertasRojas(afuera(docs(corte(1, 'imprevisto', LIMA, '2026-12-11T17:00:00Z')), AHORA + 25 * 3600e3)).length, 0);
});

test('el detalle va del más nuevo al más antiguo, y lo que no tiene fecha al final', () => {
  const l = afuera(docs(...AGUA), AHORA).find((f) => f.id === 'agua').lista;
  const horas = ordena([...l, { familia: 'x', datosHasta: null }], () => 0).map((x) => x.datosHasta);
  assert.deepEqual(horas.slice(0, 4), ['2026-12-25T21:00:00Z', '2026-12-25T20:00:00Z', '2026-12-21T20:00:00Z', '2026-12-11T17:00:00Z']);
  assert.equal(horas.at(-1), null);
});

// --- Crisis, riesgo y agravantes ---------------------------------------------------------------------------------

const gas = (codigo, nombre, hora, norma = 1) => i(`emergencia-suministro:${norma}-${codigo}`, 'transporte', dep(codigo, nombre), null, hora, { nombre: 'Suministro de gas natural en emergencia, 040', enlace: `https://x.pe/${norma}` });
const declaratorias = (n) => i('combustible:PE', 'transporte', PE, n, '2026-12-25T22:00:00Z');
const GAS = [declaratorias(1), gas('04', 'Arequipa', '2026-12-24T05:00:00Z'), gas('23', 'Tacna', '2026-12-24T05:00:00Z')];
const notas = (n) => i('medicinas:PE', 'salud', PE, n, '2026-12-25T22:00:00Z');
const FALTA = i('medicina-falta:9', 'salud', LIMA, null, '2026-12-17T17:00:00Z', { nombre: 'Hospital: falta de vacunas' });
const precio = (codigo, nombre, v) => i(`precios-anual:${codigo}`, 'alimentos', codigo === 'PE' ? PE : dep(codigo, nombre), v, '2026-12-01T04:59:59Z', { nombre: `Alza de precios en un año, a noviembre, ciudad de ${nombre}` });
const PRECIOS = [precio('PE', 'x', 5.86), precio('17', 'Puerto Maldonado', 9.99), precio('19', 'Cerro de Pasco', 7.66), precio('20', 'Piura', 3.1)];
const DENGUE = [i('dengue-se:PE', 'salud', PE, 20849, '2026-12-20T05:00:00Z'), i('dengue-cambio:PE', 'salud', PE, 8, '2026-12-20T05:00:00Z')];
const lluvia = (rango, clase = 'a') => i('aviso-lluvia:20', 'lluvia', dep('20', 'Piura'), null, '2026-12-25T21:00:00Z', { fuente: clase, nivel: { rango, texto: '', escala: '', original: rango } });
const grupo = (d, g) => delGrupo(afuera(d, AHORA), g).map((f) => f.id);

test('lo que ya ocurre va en crisis, lo que puede agravarse en riesgo, y sin dato no es ninguna de las dos', () => {
  const d = docs(...AGUA, ...VIAS, ...GAS, cuenta(1), { ...PROTESTA, nombre: 'Protesta por falta de agua' }, ...DENGUE, notas(1), FALTA, ...PRECIOS, lluvia(3));
  assert.deepEqual(grupo(d, 'crisis'), ['agua', 'transporte', 'combustible', 'social']);
  assert.deepEqual(grupo(d, 'riesgo'), ['lluvia', 'salud', 'medicinas', 'alimentos']);
  assert.deepEqual(grupo(d, 'calma').sort(), ['enfen', 'enfermedades', 'impacto', 'lagunas', 'luz', 'quebradas', 'rios']);
});

test('un umbral rojo ya superado es crisis; el mismo rojo en un aviso o en un modelo es riesgo', () => {
  const d = docs(lluvia(3, 'o'));
  d.externo.fuentes.push(fuente('o', 'observado'));
  assert.deepEqual([grupo(d, 'crisis'), grupo(docs(lluvia(3)), 'crisis')], [['lluvia'], []]);
});

test('en una misma parte va primero lo más grave aunque sea más viejo, y a igual gravedad lo más reciente', () => {
  const rio = i('rio:24', 'rios', TUMBES, null, '2026-12-25T01:00:00Z', { fuente: 'a', nivel: { rango: 3, texto: '', escala: '', original: 3 } });
  assert.deepEqual(grupo(docs(lluvia(2), rio, notas(1), FALTA), 'riesgo'), ['rios', 'lluvia', 'medicinas']);
  assert.deepEqual(grupo(docs(lluvia(3), rio), 'riesgo'), ['lluvia', 'rios']);
});

test('un rojo que dejó de llegar sigue en riesgo, sobre un naranja que sí llega, y no baja a la línea de «sin dato»', () => {
  const mudo = { ...lluvia(3), estado: 'atrasado', motivo: 'no llegó', datosHasta: '2026-12-22T21:00:00Z' };
  assert.deepEqual(grupo(docs(mudo, nivelEn('rios', 2)), 'riesgo'), ['lluvia', 'rios']);
});

test('la emergencia de gas dice dónde, entra en la cinta y no se mezcla con las vías', () => {
  const d = docs(...GAS, ...VIAS);
  assert.deepEqual([fila(d, 'combustible').chip, fila(d, 'combustible').texto], ['r3', 'Suministro de gas natural en emergencia: Arequipa y Tacna']);
  assert.equal(fila(d, 'transporte').lista.some((x) => /gas/.test(x.nombre)), false);
  assert.equal(alertasRojas(afuera(d, AHORA)).filter((x) => x.tema === 'combustible').length, 1);
});

test('una emergencia de hace más de un mes es agravante, no la crisis de hoy', () => {
  const d = docs(declaratorias(1), i('emergencia-suministro:7-PE', 'transporte', PE, null, '2026-11-13T05:00:00Z', { nombre: 'Suministro de combustibles en emergencia' }));
  const f = fila(d, 'combustible');
  assert.deepEqual([f.grupo, f.texto], ['calma', 'El MINEM no declaró emergencias de suministro nuevas; sigue abierta una anterior']);
  assert.deepEqual(agravantes([f], 3).map((x) => x.i.id), ['emergencia-suministro:7-PE']);
});

test('una emergencia que aún no empieza no da rojo ni pinta el mapa, y no se dice que no hubo ninguna nueva', () => {
  const luz = i('emergencia-anunciada:9-PE', 'transporte', PE, null, '2026-12-25T05:00:00Z', { nombre: 'Suministro de electricidad en emergencia, 034 (rige del 01/01/2027 al 31/05/2027)' });
  const sola = fila(docs(declaratorias(0), luz), 'combustible'), con = docs(declaratorias(2), ...GAS, luz);
  assert.deepEqual([sola.chip, sola.grupo, sola.texto], ['conteo', 'calma', 'La última emergencia de suministro que declaró el MINEM aún no empieza']);
  assert.equal(fila(con, 'combustible').texto, 'Suministro de gas natural en emergencia: Arequipa y Tacna');
  assert.ok(fila(con, 'combustible').lista.some((x) => x.familia === 'emergencia-anunciada'), 'sigue en la lista del tema');
  assert.equal(alertasRojas(afuera(docs(declaratorias(0), luz), AHORA)).length, 0);
});

test('sin notas no se dice que hay medicinas', () => {
  const f = fila(docs(notas(0)), 'medicinas');
  assert.match(f.texto, /no informó faltantes en 30 días; visita unos pocos/);
  assert.equal(f.grupo, 'calma');
});

test('los precios nombran las ciudades que subieron más que el país, y nunca una que subió menos', () => {
  const { texto } = fila(docs(...PRECIOS), 'alimentos');
  assert.match(texto, /Puerto Maldonado \+10 %; Cerro de Pasco \+7,7 %; el país \+5,9 %/);
  assert.doesNotMatch(texto, /Piura/);
});

test('el dengue nombra dónde sube más, sin contar los departamentos con menos de cien casos', () => {
  const en = (c, n, casos, sube) => [i(`dengue-se:${c}`, 'salud', dep(c, n), casos, '2026-12-20T05:00:00Z'), i(`dengue-cambio:${c}`, 'salud', dep(c, n), sube, '2026-12-20T05:00:00Z')];
  const { texto } = fila(docs(...DENGUE, ...en('11', 'Ica', 900, 54), ...en('23', 'Tacna', 6, 200), ...en('20', 'Piura', 5000, -3)), 'salud');
  assert.match(texto, /; sube más en Ica$/);
});

const aMano = (dimension, hecho, ambito = dep('17', 'Madre de Dios'), rango = null) => ({ tipo: 'registro_externo', id: hecho, dimension, hecho, ambito, valor: null, rango, corte: '2026-12-25T20:00:00Z', vigenteHasta: '2026-12-26T20:00:00Z', fuente: 'OSINERGMIN', enlace: null });
const conMano = (d, ...registros) => ({ ...d, interno: { registros } });

test('lo registrado a mano sobre combustible llena su fila, aunque no haya declaratoria', () => {
  const f = fila(conMano(docs(declaratorias(0)), aMano('transporte', 'Grifos sin gasolina en Puerto Maldonado')), 'combustible');
  assert.deepEqual([f.palabra, f.texto, f.grupo], ['Registrado', 'Grifos sin gasolina en Puerto Maldonado, Madre de Dios', 'crisis']);
});

test('lo registrado a mano no le quita el rojo a una emergencia abierta: le suma el lugar', () => {
  const f = fila(conMano(docs(...GAS), aMano('transporte', 'Grifos sin gasolina')), 'combustible');
  assert.deepEqual([f.chip, f.texto], ['r3', 'Suministro de gas natural en emergencia: Arequipa y Tacna; además, Madre de Dios']);
});

test('un hecho a mano en un lugar que la fila ya nombra por otro motivo se dice entero', () => {
  const f = fila(conMano(docs(...GAS), aMano('transporte', 'Grifos sin gasolina', dep('04', 'Arequipa'))), 'combustible');
  assert.match(f.texto, /emergencia: Arequipa y Tacna; además, Grifos sin gasolina, Arequipa$/);
});

test('una emergencia cuya norma no dice el lugar no se da por nacional', () => {
  const sin = { ...gas('PE', 'Perú', '2026-12-24T05:00:00Z'), ambito: PE, nombre: 'Suministro de gas natural en emergencia, 041 (lugar no precisado)' };
  assert.equal(fila(docs(declaratorias(1), sin), 'combustible').texto, 'Suministro de gas natural en emergencia: lugar no precisado');
});

test('un hecho a mano que no habla de combustible ni de medicinas se queda en su tema', () => {
  const d = conMano(docs(), aMano('transporte', 'Puente caído'), aMano('salud', 'Hospital inundado'), aMano('agua', 'Corte por falta de petróleo en la bomba'));
  assert.deepEqual(['combustible', 'medicinas'].map((id) => fila(d, id).lista.length), [0, 0]);
});

for (const [dimension, hecho] of [['impacto', 'Explosión de balón de gas deja 3 muertos'], ['transporte', 'Cisterna de combustible volcada bloquea la Panamericana'],
  ['transporte', 'Camión sin frenos vuelca combustible en la vía'], ['transporte', 'Fuga de gas natural cierra la carretera'], ['impacto', 'Mueren 2 en una cola por gasolina']]) {
  test(`«${hecho}» nombra un combustible y no es desabastecimiento`, () => {
    const d = conMano(docs(), aMano(dimension, hecho));
    assert.deepEqual([fila(d, 'combustible').lista.length, fila(d, dimension).lista.length], [0, 1]);
  });
}

for (const hecho of ['Desabastecimiento de combustible en Iñapari', 'Escasez de balones de gas', 'Largas colas para comprar GLP', 'No hay diésel', 'Falta gasolina', 'Gas natural restringido a la industria', 'Se quedó sin stock de combustible', 'Se agotó la gasolina en Tarapoto', 'El combustible se agotó']) {
  test(`«${hecho}» es de combustible`, () => assert.equal(fila(conMano(docs(), aMano('transporte', hecho)), 'combustible').lista.length, 1));
}

for (const rango of [1, 2, 3]) {
  test(`un nivel ${rango} anotado a mano no borra una emergencia abierta: siguen el rojo, su lugar y la cinta`, () => {
    const d = conMano(docs(...GAS), aMano('transporte', 'Grifos sin gasolina', undefined, rango)), f = fila(d, 'combustible');
    assert.deepEqual([f.chip, f.grupo], ['r3', 'crisis']);
    const dicho = `${f.texto} ${f.tambien || ''}`;
    for (const lugar of ['Arequipa', 'Tacna', 'Madre de Dios']) assert.match(dicho, new RegExp(lugar));
    assert.ok(alertasRojas(afuera(d, AHORA)).some((x) => x.tema === 'combustible' && /Arequipa/.test(x.texto)));
  });
}

test('lo registrado a mano que ya ocurre es crisis con cualquier nivel o sin él; en salud y alimentos, solo si es rojo', () => {
  const parte = (dimension, tema, rango) => fila(conMano(docs(), aMano(dimension, 'Hecho', undefined, rango)), tema).grupo;
  for (const [dimension, tema] of [['transporte', 'transporte'], ['social', 'social'], ['agua', 'agua']]) {
    assert.deepEqual([null, 1, 2, 3, 0].map((r) => parte(dimension, tema, r)), ['crisis', 'crisis', 'crisis', 'crisis', 'calma'], tema);
  }
  for (const tema of ['salud', 'alimentos']) assert.deepEqual([null, 2, 3].map((r) => parte(tema, tema, r)), ['riesgo', 'riesgo', 'crisis'], tema);
});

test('si la fuente del tema no responde, el hecho anotado a mano va en una fila entera y dice qué falta', () => {
  const caida = i('aviso-quebradas:PE', 'quebradas', PE, null, null, { fuente: 'a', estado: 'sin_dato', motivo: 'SENAMHI: no respondió' });
  const f = fila(conMano(docs(caida), aMano('quebradas', 'Huaico en Chosica', dep('15', 'Lima'))), 'quebradas');
  assert.deepEqual([f.palabra, f.grupo], ['Registrado', 'riesgo']);
  assert.match(f.texto, /^Huaico en Chosica, Lima\. SENAMHI: no respondió/);
});

test('una emergencia de suministro que hoy no se pudo leer sigue en crisis, con la fecha de su lectura', () => {
  const tarde = { estado: 'atrasado', motivo: 'La última lectura de sus normas es del 25/12' };
  const f = fila(docs(...GAS.map((x) => ({ ...x, ...tarde }))), 'combustible');
  assert.deepEqual([f.chip, f.grupo], ['atrasado', 'crisis']);
  assert.match(f.texto, /del 25\/12: suministro en emergencia en Arequipa y Tacna/);
});

test('un hecho a mano sin nivel no se pierde detrás de un nivel ni de «sin aviso»', () => {
  const puente = aMano('transporte', 'Puente cerrado');
  assert.match(fila(conMano(docs(nivelEn('transporte', 2)), puente), 'transporte').texto, /Tumbes; además, Madre de Dios$/);
  const f = fila(conMano(docs(nivelEn('transporte', 0)), puente), 'transporte');
  assert.deepEqual([f.texto, f.grupo], ['Puente cerrado, Madre de Dios', 'crisis']);
});

test('dos emergencias a la vez se nombran las dos, en la fila y en la cinta', () => {
  const glp = [['20', 'Piura'], ['24', 'Tumbes'], ['14', 'Lambayeque']].map(([c, n]) => i(`emergencia-suministro:2-${c}`, 'transporte', dep(c, n), null, '2026-12-21T05:00:00Z', { nombre: 'Suministro de GLP en emergencia, 031', enlace: 'https://x.pe/2' }));
  const d = docs(...GAS, ...glp), dice = /gas natural \(Arequipa y Tacna\); GLP \(.+ y 1 lugar más\)/;
  assert.match(fila(d, 'combustible').texto, dice);
  assert.match(alertasRojas(afuera(d, AHORA)).find((x) => x.tema === 'combustible').texto, dice);
});

test('el foco de la cinta sigue a su alerta, o a la única de su tema y origen; entre varias no adivina', () => {
  const corte = (texto, emisor = 'SUNASS') => ({ tema: 'agua', titulo: 'Agua', tipoOrigen: 'propio', emisor, texto, hora: '2026-12-25T20:00:00Z' });
  const [a, b, c] = ['a', 'b', 'c'].map((t) => corte(t)), otro = corte('a', 'MTC');
  assert.equal(lugarDe(b, [a, b, c], [c, b, a]), 1, 'la misma, aunque haya varias y cambie el orden');
  assert.equal(lugarDe(a, [a, otro], [otro, b]), 1, 'la única de su emisor, con otro texto');
  assert.equal(lugarDe(b, [a, b, c], [a, c]), -1, 'terminó y quedan varias');
  assert.equal(lugarDe(b, [a, b], [a]), -1, 'terminó y queda una, que ya estaba');
  assert.equal(lugarDe(a, [a], [b, c]), -1, 'era la única y ahora hay varias');
  assert.equal(lugarDe(a, [a], [otro]), -1, 'ya no está');
});
