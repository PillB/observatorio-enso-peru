// Electricidad: qué dice la fila, cuándo entra en la cinta y qué se ve en el detalle.
import assert from 'node:assert/strict';
import test from 'node:test';
import { afuera, alertasRojas, sinRojos, titular } from '../../../public/assets/js/tablero/modelo1.js';
import { temaDe } from '../../../public/assets/js/tablero/reciente.js';
import { leeCapas } from '../../../public/assets/js/tablero/capas.js';
import { detalleDimension } from '../../../public/assets/js/tablero/pantalla1.js';

const AHORA = Date.parse('2026-12-28T13:29:00Z');
const PE = { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' };
const dep = (codigo, nombre) => ({ nivel: 'departamento', codigo, nombre });
const base = { dimension: 'transporte', fuente: 'osinergmin-luz', denominador: null, nivel: null, estado: 'vigente', motivo: null, anterior: null, enlace: null };
const cuenta = (familia, valor, donde = PE, mas = {}) => ({ ...base, id: `${familia}:${donde.codigo}`, nombre: 'Cortes de luz', unidad: 'cortes', ambito: donde, valor, datosHasta: '2026-12-28T10:52:00Z', ...mas });
const corte = (id, donde, color) => ({ ...base, id: `luz-${color ? 'sin-retorno' : 'otro'}:${id}`, fuente: 'osinergmin-cortes', nombre: 'Corte imprevisto, Empresa Uno. Zona: Olmos. Sin hora de retorno', unidad: 'usuarios en todo el corte',
  ambito: donde, valor: 56780, datosHasta: '2026-12-28T01:41:00Z', nivel: color && { rango: null, texto: '11 h desde que empezó', escala: 'equipo', original: color } });
const fuente = (id, mas = {}) => ({ id, clase: 'reporte', institucion: 'OSINERGMIN', producto: 'x', url: 'https://x.pe/', maxAtrasoHoras: 24, estado: 'ok', datosHasta: '2026-12-28T10:52:00Z', ...mas });
const docs = (l, mas) => ({ interno: null, prospectiva: null, externo: { generadoEn: '2026-12-28T13:20:00Z', fuentes: [fuente('osinergmin-luz', mas), fuente('osinergmin-cortes', { maxAtrasoHoras: 9600 })], indicadores: l } });
const fila = (...l) => afuera(docs(l), AHORA).find((f) => f.id === 'luz');
const DOS = [cuenta('luz-cortes', 8), cuenta('luz-abiertos', 2, PE)];
const OLMOS = corte('1-14', dep('14', 'Lambayeque'), 'rojo'), JUNIN = corte('2-12', dep('12', 'Junín'), 'naranja');

test('un corte aún sin retorno va en «Crisis activa»; la fila nombra solo los de su color', () => {
  const f = fila(...DOS, OLMOS, JUNIN);
  assert.deepEqual([f.chip, f.grupo, f.texto], ['r3', 'crisis', 'Cortes aún sin retorno en Lambayeque']);
  assert.deepEqual([fila(...DOS, JUNIN).chip, fila(...DOS, JUNIN).grupo], ['r2', 'crisis']);
});

test('la electricidad no se mezcla con transporte ni cambia el titular', () => {
  const filas = afuera(docs([...DOS, OLMOS]), AHORA);
  assert.equal(filas.find((f) => f.id === 'transporte').lista.length, 0);
  assert.equal(JSON.stringify(titular(filas, { sinInterno: true })).includes('Lambayeque'), false);
});

test('un apagón rojo anotado a mano llega al titular; los automáticos, no', () => {
  const mano = { ...base, id: 'apagon:2006', fuente: 'mano', nombre: 'Apagón en Sullana', unidad: 'nivel', ambito: { nivel: 'provincia', codigo: '2006', nombre: 'Sullana' }, valor: 3, datosHasta: '2026-12-28T10:52:00Z', nivel: { rango: 3, texto: 'Rojo', escala: 'INDECI', original: 'rojo' } };
  const d = docs([...DOS, OLMOS, mano]);
  d.externo.fuentes.push({ ...fuente('mano'), clase: 'manual', institucion: 'INDECI' });
  assert.match(titular(afuera(d, AHORA)), /Rojo en Sullana.* por electricidad/);
  assert.doesNotMatch(titular(afuera(docs([...DOS, OLMOS]), AHORA)), /electricidad|Lambayeque/);
});

test('la cinta lleva solo los rojos; uno que toca dos departamentos cuenta una vez', () => {
  const dice = alertasRojas(afuera(docs([...DOS, OLMOS, corte('1-06', dep('06', 'Cajamarca'), 'rojo'), JUNIN]), AHORA));
  assert.match(dice[0].texto, /^1 corte aún sin retorno en rojo: (?:Lambayeque 1, Cajamarca 1|Cajamarca 1, Lambayeque 1)$/);
  assert.equal(dice.some((a) => a.texto.includes('Junín')), false);
  assert.ok(dice.every((a) => a.tema === 'luz' && a.tipoOrigen === 'propio'));
});

test('un corte rojo que toca varios departamentos ocupa un solo lugar en la cinta y no tapa a otro', () => {
  const seis = [['01', 'Amazonas'], ['06', 'Cajamarca'], ['13', 'La Libertad'], ['14', 'Lambayeque'], ['20', 'Piura'], ['24', 'Tumbes']].map(([c, n]) => corte(`1-${c}`, dep(c, n), 'rojo'));
  const otro = { ...corte('2-12', dep('12', 'Junín'), 'rojo'), datosHasta: '2026-12-27T20:00:00Z' };
  const sueltos = alertasRojas(afuera(docs([...DOS, ...seis, otro]), AHORA)).slice(1).map((a) => a.texto);
  assert.equal(sueltos.length, 2);
  assert.match(sueltos[0], /^Amazonas, .* más: Corte imprevisto/);
  assert.match(sueltos[1], /^Junín: /);
});

test('una copia se dice en la fila con su hora, y no se muestra en calma', () => {
  const motivo = 'Copia con datos hasta el 28/12 a las 05:52: OSINERGMIN no se pudo leer', copia = [cuenta('luz-cortes', 8, PE, { estado: 'atrasado', motivo }), cuenta('luz-abiertos', 0, PE, { estado: 'atrasado', motivo })];
  const d = docs(copia, { estado: 'atrasado', detalle: motivo }), filas = afuera(d, AHORA), f = filas.find((x) => x.id === 'luz');
  assert.deepEqual([f.chip, f.texto], ['atrasado', motivo]);
  assert.match(sinRojos(filas, d.externo, AHORA).texto, /^Electricidad: no respondió/);
  assert.equal(fila(...copia, OLMOS).texto, 'Cortes aún sin retorno en Lambayeque; copia con datos hasta el 28/12 a las 05:52: OSINERGMIN no se pudo leer');
});

test('sin ninguno abierto queda en calma, y no se afirma que no hubo cortes', () => {
  const f = fila(cuenta('luz-cortes', 8), cuenta('luz-abiertos', 0), corte('3-10', dep('10', 'Huánuco'), null));
  assert.deepEqual([f.grupo, f.texto], ['calma', '8 cortes de luz en 24 horas; ningún imprevisto de esas 24 horas sigue sin retorno'], 'uno de hace 25 horas y sin hora de retorno va plegado, y la frase no lo niega');
  assert.match(fila(cuenta('luz-cortes', 0), cuenta('luz-abiertos', 0)).texto, /^Las empresas no registraron/);
});

test('si la tabla no existe todavía, la fila dice «sin dato» y la cinta no afirma que no hay rojos', () => {
  const d = docs([cuenta('osinergmin-luz', null, PE, { estado: 'sin_dato', motivo: 'OSINERGMIN: respondió HTTP 404', datosHasta: null })], { estado: 'error', datosHasta: null });
  const filas = afuera(d, AHORA), f = filas.find((x) => x.id === 'luz');
  assert.deepEqual([f.chip, f.grupo], ['sin_dato', 'calma']);
  assert.match(sinRojos(filas, d.externo, AHORA).texto, /^Electricidad: no respondió/);
});

test('el detalle dice de quién es el color, pliega los que ya no piden nada y enlaza a la fuente', () => {
  const dice = detalleDimension(fila(...DOS, corte('3-10', dep('10', 'Huánuco'), null), corte('3-19', dep('19', 'Pasco'), null), OLMOS), AHORA).toString();
  assert.match(dice, /Color del equipo, no oficial\. <span data-desde="3">En rojo, todo corte imprevisto/);
  assert.match(dice, /retorno anunciado que no ha llegado, el color sigue aunque pasen las 24 horas/);
  assert.match(dice, /<summary>1 corte con retorno anotado, programados[\s\S]*Huánuco/);
  assert.doesNotMatch(dice, /<h3>Además/, 'no hay otra vista arriba');
  assert.doesNotMatch(dice, /Perú|8 cortes/, 'las cuentas repetirían la lista');
  assert.match(detalleDimension(fila(...DOS, cuenta('luz-cortes', 3, dep('20', 'Piura'))), AHORA).toString(), /Piura[\s\S]*3 cortes/, 'sin la lista, quedan las cuentas');
  assert.match(dice, /Para mirar[\s\S]*cortes de luz de los últimos 30 días/);
});

test('lo anotado a mano sobre luz entra en Electricidad; un poste caído en la vía sigue en transporte', () => {
  const tema = (nombre) => temaDe({ clase: 'manual', dimension: 'transporte', nombre });
  assert.equal(temaDe({ clase: 'manual', dimension: 'salud', nombre: 'Aumentan las diarreas en Catacaos, sin luz' }), 'enfermedades');
  assert.deepEqual(['Tumbes sin luz desde anoche', 'Apagón en Sullana', 'Corte de energía eléctrica en Ica'].map(tema), ['luz', 'luz', 'luz']);
  assert.deepEqual(['Poste de luz caído bloquea la Panamericana', 'Vía cerrada sin fecha de apertura', 'Huaico bloquea la Carretera Central y deja sin luz a Matucana', 'Puente colapsado en Chosica; la zona sigue sin luz', 'Huaico: Carretera Central cortada y Matucana sin luz', 'Puente cortado en Chosica, sin luz'].map(tema), Array(6).fill('transporte'));
  assert.deepEqual(['Puente Piedra sin luz desde anoche', 'Interrumpida la energía: Puente Piedra sin luz', 'Caída de un poste deja sin luz a Puente Piedra'].map(tema), ['luz', 'luz', 'luz'], 'un distrito no es un puente');
});

test('en el mapa solo da color un corte aún sin retorno: uno programado o con la luz de vuelta se cuenta, sin color', () => {
  const capa = (...l) => leeCapas(afuera(docs(l), AHORA)).luz, { deptos } = capa(...DOS, cuenta('luz-cortes', 1, dep('19', 'Pasco')), cuenta('luz-cortes', 3, dep('12', 'Junín')), OLMOS, JUNIN);
  assert.deepEqual(['19', '12', '14', '01'].map((c) => deptos.get(c).rango), [0, 2, 3, 0]);
  assert.deepEqual(['19', '12', '01'].map((c) => deptos.get(c).dice), ['1 corte registrado en 24 horas', '3 cortes registrados en 24 horas; aún sin retorno, contando anteriores: 1', 'ningún corte registrado en 24 horas']);
});

test('con una copia y un corte abierto, el mapa y el detalle dicen que es una copia', () => {
  const motivo = 'Copia con datos hasta el 28/12 a las 05:52: OSINERGMIN no se pudo leer', vieja = { estado: 'atrasado', motivo };
  const lista = [cuenta('luz-cortes', 8, PE, vieja), cuenta('luz-abiertos', 1, PE, vieja), OLMOS], { luz } = leeCapas(afuera(docs(lista), AHORA));
  assert.deepEqual([luz.atrasada, luz.nota, luz.deptos.has('01'), luz.deptos.get('14').rango], [true, `${motivo}.`, false, 3]);
  assert.match(detalleDimension(fila(...lista), AHORA).toString(), new RegExp(`${motivo}[\\s\\S]*<table`));
  assert.doesNotMatch(detalleDimension(fila(...DOS, OLMOS), AHORA).toString(), /Copia con datos/);
});
