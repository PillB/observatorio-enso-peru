// Qué es nuevo, qué es agravante, en qué orden va y qué entra en la cinta de alertas rojas.
import assert from 'node:assert/strict';
import test from 'node:test';
import { afuera, alertasRojas, sinRojos, titular } from '../../../public/assets/js/tablero/modelo1.js';
import { lugarDe } from '../../../public/assets/js/tablero/cinta.js';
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

test('los conflictos de octubre no salen en «Afuera»: sale la protesta nueva, y octubre queda como agravante', () => {
  const f = fila(docs(OCTUBRE, cuenta(1), PROTESTA), 'social');
  assert.deepEqual([f.palabra, f.texto, f.hora], ['Nuevo', 'Protesta de docentes', PROTESTA.datosHasta]);
  assert.deepEqual(agravantes([f], 3).map((x) => x.i.id), ['conflictos:PE']);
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
  assert.match(dice('senamhi-avisos', 'lluvia', 'ok', 'aviso').rotulo, /^Sin avisos/, 'un hueco de una fuente que sí respondió');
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
  assert.deepEqual([f.chip, f.texto, f.cifra], ['r3', 'Cortes imprevistos en Lima y Tumbes', '3 de 4 cortes en curso']);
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
  assert.equal(l[0].texto, '3 cortes imprevistos en curso: Lima 2, Tumbes 1');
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
