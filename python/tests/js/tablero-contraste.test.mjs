// Motor de contraste del tablero: la tabla de verdad del contrato, la unión geográfica, el orden y los grupos.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

import { afueraDe, distanciaKm, indicadores, rangoPara, tocan } from '../../../public/assets/js/tablero/afuera.js';
import { ACCION, contrastar, ordenar } from '../../../public/assets/js/tablero/contraste.js';
import { evaluar } from '../../../public/assets/js/tablero/reglas.js';

const CONTRATO = new URL('../../../docs/tablero/contrato/', import.meta.url);
const lee = (ruta) => JSON.parse(readFileSync(new URL(ruta, CONTRATO), 'utf8'));
const ejemplo = (n) => lee(`ejemplos/${n}.json`);
const AHORA = Date.parse('2027-01-04T12:10:00Z');
const docs = () => ({ externo: ejemplo('externo'), interno: ejemplo('interno') });
const registro = (d, id) => d.interno.registros.find((r) => r.id === id);
const lineas = (d, ahora = AHORA) => contrastar(d, ahora).lineas;

const { casos } = lee('casos-contraste.json');
test('la tabla de verdad trae sus 20 casos', () => assert.equal(casos.length, 20));
for (const c of casos) test(`${c.id}: ${c.caso}`, () => assert.equal(evaluar(c.regla, c), c.espera));

test('los vencimientos salen de la configuración y se cortan en el borde', () => {
  const caso = (horas) => ({ continuidad: { estado: 'abierta', horas } });
  const config = { maxHoras: { continuidad: 8 } };
  assert.equal(evaluar('R7', caso(8), config), 'cuadra');
  assert.equal(evaluar('R7', caso(8 + 1 / 3600), config), 'falta_dato');
});

// --- Dónde: a quién toca cada indicador ---------------------------------------------------------------------------

const SULLANA = { sede: 'DEMO-09', ubigeo: '200601', lat: -4.9, lon: -80.69, umbralRio: null };
const aviso = (codigo, nivel, rango, extra = {}) => ({
  id: `aviso-lluvia:${codigo}`, familia: 'aviso-lluvia', dimension: 'lluvia', clase: 'aviso', nombre: 'Aviso', estado: 'vigente',
  ambito: { nivel, codigo, nombre: codigo }, rango, valor: null, ...extra,
});

test('una sede de Sullana toma el aviso de su provincia: ni el de Tumbes ni el máximo de Piura', () => {
  const lista = [aviso('20', 'departamento', 3), aviso('2006', 'provincia', 1), aviso('2001', 'provincia', 3), aviso('2401', 'provincia', 2)];
  assert.deepEqual(tocan(SULLANA, lista).map((i) => i.ambito.codigo), ['2006']);
  assert.equal(afueraDe(SULLANA, lista).peor.rango, 1);
  // Sin dato de su provincia vale el del departamento.
  assert.deepEqual(tocan(SULLANA, [lista[0], lista[2]]).map((i) => i.ambito.codigo), ['20']);
});

test('una estación a 9,9 km entra y a 10,1 no', () => {
  // Un grado de latitud son 2π·6371/360 = 111,195 km: 9,9 km son 0,089033° y 10,1 km son 0,090831°.
  const estaciones = { CERCA: [-4.9 + 0.089033, -80.69], LEJOS: [-4.9 - 0.090831, -80.69] };
  assert.ok(Math.abs(distanciaKm(SULLANA, { lat: estaciones.CERCA[0], lon: -80.69 }) - 9.9) < 0.001);
  const rio = (c) => ({ ...aviso(c, 'estacion', 2), id: `caudal:${c}`, familia: 'caudal', dimension: 'rios' });
  assert.deepEqual(tocan(SULLANA, [rio('CERCA'), rio('LEJOS'), rio('SIN-UBICAR')], { estaciones, radio: 10 }).map((i) => i.ambito.codigo), ['CERCA']);
});

test('con la fuente del aviso caída, un nivel bajo de otra fuente no alcanza para decir que está tranquilo', () => {
  const rio = { ...aviso('E1', 'estacion', 0), id: 'caudal:E1', familia: 'caudal', dimension: 'rios' };
  const sede = { ...SULLANA, umbralRio: { estacion: 'E1', confirmadoPor: null } };
  const caido = aviso('20', 'departamento', null, { estado: 'sin_dato' });
  assert.equal(rangoPara(afueraDe(sede, [rio, caido]), 3), null);
  assert.equal(rangoPara(afueraDe(sede, [{ ...rio, rango: 3 }, caido]), 3), 3); // un rojo basta por sí solo
  assert.equal(rangoPara(afueraDe(sede, [rio, aviso('20', 'departamento', 1)]), 3), 1);
});

test('una quebrada o un río en rojo del departamento no enciende una sede, pero sí explica un cierre', () => {
  for (const dimension of ['rios', 'quebradas']) {
    const dep = { ...aviso('20', 'departamento', 3), id: `${dimension}:20`, familia: dimension, dimension };
    assert.equal(afueraDe(SULLANA, [dep]).peor, null, dimension);
    assert.equal(afueraDe(SULLANA, [dep], { amplio: true }).peor.rango, 3, dimension);
    const suyo = { ...dep, ambito: { nivel: 'distrito', codigo: '200601', nombre: 'Sullana' } };
    assert.equal(afueraDe(SULLANA, [suyo]).peor.rango, 3, dimension);
  }
});

test('un modelo no enciende ninguna sede', () => {
  assert.equal(afueraDe(SULLANA, [aviso('2006', 'provincia', 3, { clase: 'modelo' })]).peor, null);
});

test('ENFEN y un nivel nacional no encienden ninguna sede', () => {
  const pais = { ...aviso('PE', 'nacional', 3), dimension: 'enfen' };
  assert.equal(afueraDe(SULLANA, [pais, { ...pais, dimension: 'lluvia' }]).peor, null);
});

test('el umbral de caudal de la sede solo cuenta si alguien lo confirmó', () => {
  const sede = (confirmadoPor) => ({ ...SULLANA, umbralRio: { estacion: 'E1', caudalAlerta: 1300, caudalDesborde: 3800, unidad: 'm3/s', confirmadoPor } });
  const rio = (valor) => [{ ...aviso('E1', 'estacion', 0), dimension: 'rios', unidad: 'm3/s', valor }];
  assert.equal(afueraDe(sede(null), rio(3800)).peor.rango, 0);
  assert.equal(afueraDe(sede('demo'), rio(1299)).peor.rango, 0);
  assert.equal(afueraDe(sede('demo'), rio(1300)).peor.rango, 2);
  assert.equal(afueraDe(sede('demo'), rio(3800)).peor.rango, 3);
  assert.match(afueraDe(sede('demo'), rio(3800)).peor.nivel.texto, /cálculo propio/);
});

test('el caudal del PECHP no trae nivel: solo pesa en la sede que acordó un umbral para ese punto', () => {
  const chira = (extra) => ({ ...aviso('PECHP-SULLANA', 'estacion', null), id: 'caudal:PECHP-SULLANA', familia: 'caudal', dimension: 'rios', clase: 'observado', fuente: 'pechp-chira-piura', unidad: 'm3/s', valor: 2350, ...extra });
  const sede = (confirmadoPor) => ({ ...SULLANA, umbralRio: { estacion: 'PECHP-SULLANA', caudalAlerta: 2350, caudalDesborde: 4000, unidad: 'm3/s', confirmadoPor } });
  const tranquilo = aviso('20', 'departamento', 0), caido = chira({ estado: 'sin_dato', valor: null });
  assert.equal(afueraDe(sede(null), [chira()]).peor, null, 'sin acuerdo no hay color');
  assert.equal(afueraDe(sede('demo'), [chira()]).peor.rango, 2);
  const bajo = afueraDe(sede('demo'), [chira({ valor: 2349 })]).peor;
  assert.deepEqual([bajo.rango, /^Bajo el umbral/.test(bajo.nivel.texto)], [0, true]);
  assert.equal(rangoPara(afueraDe(sede(null), [caido, tranquilo]), 3), 0, 'su falta no apaga lo que dicen las demás');
  assert.equal(rangoPara(afueraDe(sede('demo'), [caido, tranquilo]), 3), null, 'a quien lo acordó sí le falta');
});

test('con el umbral de Poechos se compara lo que suelta, no lo que le entró ni el máximo del día', () => {
  // 29 de diciembre de 2026: soltaba 2 100 m³/s y le habían entrado 2 521,85 de media.
  const sede = { ...SULLANA, umbralRio: { estacion: 'PECHP-POECHOS', caudalAlerta: 2200, caudalDesborde: 2500, unidad: 'm3/s', confirmadoPor: 'demo' } };
  const de = (familia, valor) => ({ ...aviso('PECHP-POECHOS', 'estacion', null), id: `${familia}:PECHP-POECHOS`, familia, dimension: 'rios', clase: 'observado', fuente: 'pechp-chira-piura', unidad: 'm3/s', valor });
  const otros = [de('caudal-entrada', 2521.85), de('caudal-maximo', 2600)];
  assert.equal(afueraDe(sede, [de('caudal', 2100), ...otros]).peor.rango, 0);
  assert.equal(afueraDe(sede, otros).peor, null);
  assert.equal(afueraDe(sede, [de('caudal', 2500), ...otros]).peor.rango, 3);
});

test('un robot detenido no deja nada «vigente»: la vigencia se mide a la hora de la consulta', () => {
  const a = (horas) => indicadores(docs(), Date.parse('2027-01-04T12:00:00Z') + horas * 3600e3).find((i) => i.id === 'aviso-lluvia:20');
  assert.equal(a(24).estado, 'vigente'); // maxAtrasoHoras de la fuente: 24
  assert.equal(a(24.01).estado, 'atrasado');
  assert.ok(a(24.01).motivo);
});

// --- El documento de ejemplo --------------------------------------------------------------------------------------

test('con los ejemplos, lo primero es la agencia abierta a la que no se puede llegar', () => {
  const r = contrastar(docs(), AHORA);
  assert.deepEqual(r.lineas.map((x) => [x.regla, x.resultado, x.titulo]), [
    ['R3', 'no_cuadra', 'Agencia de ejemplo 1'],
    ['R5', 'falta_dato', 'Piura'], // dengue atrasado
    ['R7', 'falta_dato', 'Agencia de ejemplo 3'], // continuidad vencida, llega en «faltantes»
  ]);
  // Cuadran: DEMO-02 cerrada por agua bajo rojo (R2), su respaldo abierto (R4) y lluvia sobre umbral con aviso rojo (R8).
  assert.deepEqual([r.cuadran, r.noCuadran, r.faltan], [3, 1, 2]);
});

test('sin confirmar el entorno, la agencia abierta bajo rojo no cuadra; con acceso libre, sí', () => {
  const d = docs();
  const e = registro(d, 'entorno:DEMO-01');
  d.interno.registros = d.interno.registros.filter((r) => r !== e);
  assert.deepEqual(lineas(d)[0].regla, 'R1');
  assert.match(lineas(d)[0].evidencias[1].texto, /Abierta\. Entorno sin revisar/);
  d.interno.registros.push({ ...e, acceso: 'libre', causas: [] });
  assert.ok(!lineas(d).some((x) => x.titulo === 'Agencia de ejemplo 1'));
});

test('el dengue sube y el personal reporta cero: usa el cambio del robot y, si no viene, la semana anterior', () => {
  const con = (cambia) => {
    const d = docs(), dengue = d.externo.indicadores.find((i) => i.id === 'dengue-se:20');
    Object.assign(dengue, { estado: 'vigente', motivo: null, datosHasta: '2027-01-02T05:00:00Z' });
    Object.assign(registro(d, 'salud_personal:20'), { enfermos: 0, internados: 0, criticos: 0, suprimido: false });
    cambia(d, dengue);
    return contrastar(d, AHORA).lineas.find((x) => x.regla === 'R5')?.resultado ?? 'cuadra';
  };
  const semana = (valor) => ({ valor, datosHasta: '2026-12-26T05:00:00Z' });
  assert.equal(con((d, i) => { i.valor = 162; i.anterior = semana(120); }), 'no_cuadra'); // +35 %
  assert.equal(con((d, i) => { i.valor = 143; i.anterior = semana(120); }), 'cuadra'); // +19,2 %
  assert.equal(con((d, i) => { i.valor = 30; i.anterior = semana(19); }), 'falta_dato'); // menos de 20 casos
  assert.equal(con((d, i) => { d.externo.indicadores.push({ ...i, id: 'dengue-cambio:20', valor: 35, unidad: '%' }); }), 'no_cuadra');
});

test('una sede que nunca reportó falta, no cuadra', () => {
  const d = docs();
  d.interno.registros = d.interno.registros.filter((r) => r.id !== 'continuidad:DEMO-01');
  d.interno.faltantes.push({ tipo: 'continuidad', ambito: 'DEMO-01', ultimoCorte: null, maxHoras: 12 });
  const x = lineas(d).find((l) => l.titulo === 'Agencia de ejemplo 1');
  assert.deepEqual([x.regla, x.resultado], ['R7', 'falta_dato']);
  assert.match(x.evidencias[1].texto, /No hay ningún reporte/);
});

test('sin documento interno no se afirma nada', () => {
  assert.deepEqual(contrastar({ externo: ejemplo('externo'), interno: null }, AHORA), { lineas: [], cuadran: 0, noCuadran: 0, faltan: 0, sinInterno: true });
});

// --- Orden, mensajes y grupos -------------------------------------------------------------------------------------

test('el orden es resultado, nivel, clientes y antigüedad: nunca un producto', () => {
  const x = (titulo, resultado, rango, clientes, horas) => ({ titulo, resultado, rango, clientes, horas });
  const lista = [
    x('falta roja', 'falta_dato', 3, 9000, 9), x('naranja de 2000', 'no_cuadra', 2, 2000, 9), x('roja de 200', 'no_cuadra', 3, 200, 1),
    x('roja de 200, más vieja', 'no_cuadra', 3, 200, 5), x('roja de 900', 'no_cuadra', 3, 900, 1),
  ];
  assert.deepEqual(lista.sort(ordenar).map((l) => l.titulo), ['roja de 900', 'roja de 200, más vieja', 'roja de 200', 'naranja de 2000', 'falta roja']);
});

/** ``n`` agencias nuevas en Piura que nunca reportaron. */
function conMuchas(n) {
  const d = docs();
  const base = registro(d, 'sede:DEMO-02');
  for (let k = 0; k < n; k++) d.interno.registros.push({ ...base, id: `sede:DEMO-9${k}`, sede: `DEMO-9${k}`, nombre: `Agencia 9${k}`, clientesDia: k });
  return d;
}

test('20 agencias de Piura sin reporte son una línea que se abre, no 20', () => {
  const r7 = lineas(conMuchas(20)).filter((x) => x.regla === 'R7' && x.lugar === '20');
  assert.equal(r7.length, 1);
  assert.equal(r7[0].incluye.length, 20);
  assert.match(r7[0].titulo, /^20 /);
  assert.equal(contrastar(conMuchas(20), AHORA).faltan, 22); // agrupar no cambia la cuenta
});

test('dos casos iguales todavía se nombran uno por uno', () => {
  assert.equal(lineas(conMuchas(2)).filter((x) => x.regla === 'R7' && x.lugar === '20').length, 2);
});

test('cada mensaje trae dos evidencias con su fuente, y qué hacer; ninguno culpa a un área', () => {
  const vistas = lineas(conMuchas(1));
  assert.ok(vistas.length >= 4);
  for (const x of vistas) {
    assert.equal(x.evidencias.length, 2, x.regla);
    for (const e of x.evidencias) assert.ok(e.texto && e.fuente && 'hora' in e, `${x.regla}: ${JSON.stringify(e)}`);
    assert.ok(x.accion, x.regla);
  }
  const textos = JSON.stringify([ACCION, vistas]);
  assert.doesNotMatch(textos, /culpa|incumpl|no cumpli|olvid|descuid|negligen|responsable|error de/i);
});
