// Las dos columnas de las tarjetas: el total a la izquierda y, a la derecha, qué parte es de los últimos 2 meses y qué parte de esos 2 meses es de la última
// semana. Las cifras esperadas se sacaron a mano de las series de abajo.
import assert from 'node:assert/strict';
import test from 'node:test';
import { detalleColumnas } from '../../../public/assets/js/tablero/dos-columnas.js';
import { afuera } from '../../../public/assets/js/tablero/modelo1.js';
import { BIMESTRE, PERIODOS } from '../../../public/assets/js/tablero/periodo.js';
import { conPeriodo } from '../../../public/assets/js/tablero/periodo-temas.js';
import { conSemaforo } from '../../../public/assets/js/tablero/semaforo.js';
import { cincoTemas } from '../../../public/assets/js/tablero/temas.js';
import { deQueFecha, tarjeta } from '../../../public/assets/js/tablero/temas-vista.js';

const AHORA = Date.parse('2026-12-29T17:00:00Z');
const fila = (id, dimension, valor, mas = {}) => ({ id: `${id}:PE`, dimension, nombre: id, unidad: 'casos', fuente: 'f', ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, valor, denominador: null, nivel: null, datosHasta: '2026-12-29T13:00:00Z', estado: 'vigente', motivo: null, anterior: null, enlace: null, ...mas });
const temasDe = (periodo, ...indicadores) => {
  const filas = afuera({ interno: null, prospectiva: null, externo: { generadoEn: '2026-12-29T16:55:00Z', fuentes: [{ id: 'f', clase: 'reporte', institucion: 'Una', producto: 'x', url: 'https://x.pe/', maxAtrasoHoras: 9600 }], indicadores } }, AHORA);
  return conPeriodo(conSemaforo(cincoTemas(filas), filas), filas, periodo);
};
const numeroDe = (temas, id) => temas.flatMap((t) => [...t.numeros, ...t.despues]).find((x) => x.id === id);
const derecha = ({ columnas: c }) => c.filas.map((f) => [f.rotulo, f.dice, f.signo, f.grado]);
const texto = (h) => String(h).replace(/<[^>]+>/g, ' ').replace(/[\s\u00a0]+/g, ' ');

// Las 8 últimas semanas suman 120 850: del 1 de noviembre al 26 de diciembre. Las 2 últimas todavía se completan.
const SERIE = { desde: '2026-10-11', dias: 7, valores: [5585, 6679, 7653, 9784, 11491, 13415, 16062, 19378, 21590, 21620, 7510], incompletos: 2 };
const SE = (serie = SERIE) => fila('dengue-se', 'salud', 21620, { serie, nombre: 'Casos de dengue de la SE 50, del 13/12 al 19/12' });
const ANIO = (valor = 207064, nombre = 'Casos de dengue de 2026, hasta el 28/12') => fila('dengue-casos', 'salud', valor, { nombre });
const MUERTES = fila('dengue-muertes', 'salud', 470, { nombre: 'Muertes por dengue de 2026, hasta el 28/12', serie: { ...SERIE, valores: SERIE.valores.map(() => 5) } }); // 40 desde noviembre
const dias = (n, v) => Array.from({ length: n }, (_, k) => v(k));
const AGUA = fila('agua-cortes', 'agua', 9, { acumula: { nuevos: { desde: '2026-11-01', dias: 1, valores: dias(58, (k) => (k > 50 ? 20 : 10)) } } }); // 580 y 70 más en la última semana

test('una enfermedad: el total del año, qué parte es de 2 meses y qué parte de esos 2 meses es de la última semana completa', () => {
  const x = numeroDe(temasDe('temporada', SE(), ANIO(), MUERTES), 'dengue');
  assert.deepEqual([x.columnas.grande, x.columnas.de], ['207.064', 'en 2026, al 28 dic']);
  assert.deepEqual(derecha(x), [['2 meses', '58 %', '▲', 'roja'], ['1 semana', '18 %', '▲', 'gris']]); // 120 850 de 207 064 y 21 590 de 120 850
  assert.match(x.columnas.filas[0].todo, /^2 meses, 1 nov–26 dic: 120\.850, 58 % del total; \+661 % por día frente al resto de 2026/); // 2158 por día y antes 284
  assert.match(x.columnas.filas[1].todo, /^1 semana, 6–12 dic: 21\.590, 18 % de esos 2 meses; \+11 % frente a la semana anterior/);
});

test('recién empezado el año, el total de enero no tapa 2 meses de casos: va el de noviembre, sin color en los 2 meses', () => {
  for (const enero of [3000, 130000]) assert.equal(numeroDe(temasDe('temporada', SE(), ANIO(enero, 'Casos de dengue de 2027, hasta el 05/01')), 'dengue').columnas.grande, '120.850', `${enero}`);
  const x = numeroDe(temasDe('temporada', SE(), ANIO(3000, 'Casos de dengue de 2027, hasta el 05/01')), 'dengue');
  assert.equal(x.columnas.de, '1 nov–26 dic; parcial');
  assert.deepEqual(derecha(x)[0], ['2 meses', '100 %', '', '']);
  assert.match(x.columnas.filas[0].todo, /sin color/);
});

test('sin una de las 8 semanas no se inventa la parte de los 2 meses, y la semana se compara con el total y lo dice', () => {
  const x = numeroDe(temasDe('temporada', SE({ ...SERIE, valores: SERIE.valores.with(4, null), perdidas: ['2026-11-08'] }), ANIO()), 'dengue');
  assert.equal(derecha(x)[0][1], 's/d');
  assert.match(x.columnas.filas[1].todo, /: 21\.590, 10 % del total;/);
});

test('lo que se cuenta por día: su total, la parte de 8 semanas y la de la última, con su color', () => {
  const x = numeroDe(temasDe('temporada', AGUA), 'agua');
  assert.deepEqual([x.columnas.grande, x.columnas.de], ['650', 'desde 1 nov']);
  assert.deepEqual(derecha(x), [['2 meses', '97 %', '', ''], ['1 semana', '22 %', '▲', 'roja']]); // 630 de 650; 140 de 630, y antes 70
});

test('si su historia no llega a 2 meses, dice «s/d» y desde cuándo hay; un total de cero no se parte', () => {
  const luz = (v) => fila('luz-cortes', 'transporte', 9, { acumula: { nuevos: { desde: '2026-11-28', dias: 1, valores: dias(31, () => v) } } });
  const x = numeroDe(temasDe('temporada', luz(20)), 'luz');
  assert.deepEqual(derecha(x).map(([, dice]) => dice), ['s/d', '23 %']); // 140 de 620
  assert.match(x.columnas.filas[0].todo, /Hay datos desde el 28 nov/);
  assert.equal(numeroDe(temasDe('temporada', luz(0)), 'luz').columnas, undefined);
});

test('una parte menor que 1 % va corta en la tarjeta, y entera en la ventana', () => {
  const agua = fila('agua-cortes', 'agua', 9, { acumula: { nuevos: { desde: '2026-11-01', dias: 1, valores: dias(58, (i) => (i < 30 ? 40 : i === 57 ? 1 : 0)) } } });
  const x = numeroDe(temasDe('temporada', agua), 'agua'), semana = x.columnas.filas.at(-1);
  assert.equal(semana.dice, '<\u00a01 %');
  assert.match(semana.todo, /menos de 1 % /);
});

test('al elegir un mes o una semana el total no se mueve: cambia la columna de la derecha', () => {
  const ve = (periodo, id, ...de) => { const x = numeroDe(temasDe(periodo, ...de), id); return [x.grande, x.columnas.grande, x.columnas.de, derecha(x)]; };
  const meses = [['1 mes', '34 %', '▲', 'ambar'], ['1 semana', '31 %', '▲', 'gris']]; // 70 445 de 207 064, y antes 35 607; 21 590 de 70 445
  assert.deepEqual(ve('mes', 'dengue', SE(), ANIO()), ['70.445', '207.064', 'en 2026, al 28 dic', meses]);
  assert.deepEqual(ve('semana', 'dengue', SE(), ANIO()), ['21.590', '207.064', 'en 2026, al 28 dic', [['1 semana', '10 %', '▲', 'gris']]]);
  assert.deepEqual(ve('mes', 'agua', AGUA).slice(0, 2), ['350', '650']);
  assert.deepEqual(ve('mes', 'agua', AGUA)[3].map(([, dice]) => dice), ['54 %', '40 %']); // 350 de 650; 140 de 350
});

test('con menos de un mes de historia, el mes dice «s/d» y la semana se compara con el total', () => {
  const pocos = fila('luz-cortes', 'transporte', 9, { acumula: { nuevos: { desde: '2026-12-09', dias: 1, valores: dias(20, () => 20) } } });
  const x = numeroDe(temasDe('mes', pocos), 'luz');
  assert.deepEqual(derecha(x).map(([, dice]) => dice), ['s/d', '35 %']); // 140 de 400
  assert.match(x.columnas.filas[1].todo, /35 % del total/);
});

test('en «Hoy» no hay columnas, y los 2 meses no son un botón', () => {
  assert.equal(numeroDe(temasDe('hoy', SE(), ANIO(), AGUA), 'dengue').columnas, undefined);
  assert.ok(!PERIODOS.includes(BIMESTRE) && !PERIODOS.some((p) => p.id === BIMESTRE.id));
});

const TRAMO = (valor, desde, mas = {}) => ({ valor, rojos: 5, desde, hasta: '2027-03-01', deptos: { 20: valor }, ...mas });
const RIOS = (altos) => [fila('rio-umbral', 'rios', 3, { altos }), fila('rio-estacion', 'rios', 2, { id: 'rio-estacion:1', ambito: { nivel: 'estacion', codigo: '1', nombre: 'Uno (Piura)' }, nivel: { original: 'rojo', rango: 3, escala: 'x' } })];
test('las estaciones de río altas: cuántas distintas hubo, y qué parte en 2 meses y en la última semana', () => {
  const de = (periodo, mas) => numeroDe(temasDe(periodo, ...RIOS({ temporada: TRAMO(40, '2026-12-30'), mes: TRAMO(24, '2027-02-02', { antes: 12 }), semana: TRAMO(12, '2027-02-23', { antes: 15 }), ...mas })), 'rios');
  const x = de('temporada', { bimestre: TRAMO(30, '2027-01-05') });
  assert.deepEqual([x.columnas.grande, x.columnas.pie], ['40', '5 llegaron a rojo y 35, a naranja; desde 30 dic']);
  assert.deepEqual(derecha(x).map((f) => f.slice(0, 3)), [['2 meses', '75 %', ''], ['1 semana', '40 %', '▼']]); // 30 de 40; 12 de 30, y antes 15
  assert.deepEqual(derecha(de('temporada')).map((f) => f[1]), ['s/d', '30 %'], 'sin 2 meses anotados, la semana va contra el total');
  const mes = de('mes');
  assert.deepEqual([mes.grande, mes.columnas.grande, derecha(mes).map((f) => f.slice(0, 3))], ['24', '40', [['1 mes', '60 %', '▲'], ['1 semana', '50 %', '▼']]]);
  assert.deepEqual(derecha(de('semana')).map((f) => f.slice(0, 2)), [['1 semana', '30 %']]);
});

test('los primeros días que se anotan los ríos no hay semana que comparar', () => {
  const uno = TRAMO(6, '2026-12-30', { hasta: '2027-01-02' }), x = numeroDe(temasDe('temporada', ...RIOS({ temporada: uno, mes: uno, semana: uno })), 'rios');
  assert.deepEqual([x.columnas.grande, derecha(x).map((f) => f[1])], ['6', ['s/d', 's/d']]);
  assert.match(x.columnas.filas[1].todo, /Hay datos desde el 30 dic/);
});

test('la tarjeta escribe el total, las dos partes y las muertes del mismo plazo; a la izquierda no hay porcentaje ni flecha', () => {
  const [t] = temasDe('temporada', SE(), ANIO(), MUERTES), h = String(tarjeta(t, AHORA)), kpi = h.slice(h.indexOf('data-kpi="dengue"'), h.indexOf('data-lista="dengue"')), dicho = texto(kpi);
  assert.match(dicho, /207\.064 .*casos de dengue/);
  assert.match(dicho, /en 2026, al 28 dic ; 470 fallecidos/);
  assert.equal((kpi.match(/class="tb-dos-f"/g) || []).length, 2);
  assert.doesNotMatch(h.slice(h.indexOf('data-lista="dengue"')).split('data-kpi')[0], /tb-giro/);
  assert.match(texto(deQueFecha(t.numeros)), /^ ?Muertes 2026: dengue 470/);
});

test('la ventana dice lo mismo entero: de qué días es cada parte y contra qué se comparó', () => {
  const dice = texto(detalleColumnas(numeroDe(temasDe('temporada', SE(), ANIO()), 'dengue')));
  for (const parte of ['207.064, en 2026, al 28 dic', '1 nov–26 dic: 120.850', '6–12 dic: 21.590', 'frente a la semana anterior']) assert.ok(dice.includes(parte), parte);
  assert.equal(detalleColumnas({}), '');
});

// --- Cuántas emergencias hubo -------------------------------------------------------------------------------------------------------

const EMERGENCIAS = (g, v) => fila(`emergencias-${g}`, 'impacto', v.reduce((a, b) => a + b, 0), { nombre: 'Al menos: emergencias, en reportes del COEN desde el 01/11', acumula: { nuevos: { desde: '2026-11-01', dias: 1, valores: v } } });
const AVISO = (familia, dimension) => fila(familia, dimension, 1, { id: `${familia}:2001`, ambito: { nivel: 'provincia', codigo: '2001', nombre: 'Piura' }, nivel: { original: 'rojo', rango: 3, escala: 'x' } });
test('las inundaciones se cuentan por las emergencias que hubo, y el aviso pasa a la ventana sin dejar de dar su color', () => {
  const con = temasDe('temporada', EMERGENCIAS('lluvias', dias(59, () => 1)), AVISO('aviso-lluvia', 'lluvia')).find((t) => t.id === 'inundacion');
  assert.deepEqual([con.numeros[0].id, con.numeros[0].columnas.grande], ['emergencias-lluvias', '59']);
  assert.deepEqual([con.numeros.some((x) => x.id === 'lluvia'), con.despues.some((x) => x.id === 'lluvia'), con.nivel.rango], [false, true, 3]);
  const sin = temasDe('temporada', AVISO('aviso-lluvia', 'lluvia')).find((t) => t.id === 'inundacion');
  assert.ok(sin.numeros.some((x) => x.id === 'lluvia'), 'sin esa cuenta, el aviso sigue en la tarjeta');
});

test('una emergencia es un mínimo, y la tarjeta lo dice', () => {
  const t = temasDe('temporada', EMERGENCIAS('huaicos', dias(59, () => 2))).find((x) => x.id === 'huaicos');
  assert.match(texto(tarjeta(t, AHORA)), /118 huaicos y deslizamientos.*al menos/);
  assert.match(numeroDe(temasDe('hoy', EMERGENCIAS('huaicos', dias(59, () => 2))), 'emergencias-huaicos').extra, /^al menos; COEN, desde el 01\/11/);
});

test('sin ninguno en los 2 meses, o en el mes, la semana es parte del total y no de un cero', () => {
  const antes = fila('agua-cortes', 'agua', 0, { acumula: { nuevos: { desde: '2026-11-01', dias: 1, valores: dias(58, (k) => (k < 2 ? 50 : 0)) } } });
  for (const periodo of ['temporada', 'mes']) {
    const { columnas } = numeroDe(temasDe(periodo, antes), 'agua');
    assert.deepEqual([columnas.grande, ...columnas.filas.map((f) => f.dice)], ['100', '0 %', '0 %'], periodo);
    assert.match(columnas.filas[1].todo, /: 0, 0 % del total;/, periodo);
  }
  const altos = { temporada: TRAMO(8, '2026-12-01'), bimestre: TRAMO(0, '2027-01-05', { antes: 8 }), mes: TRAMO(0, '2027-02-02', { antes: 0 }), semana: TRAMO(0, '2027-02-23', { antes: 0 }) };
  assert.match(numeroDe(temasDe('temporada', ...RIOS(altos)), 'rios').columnas.filas[1].todo, /: 0, 0 % del total;/);
});

test('con días sin leer, menos ríos altos que antes no es una baja; más que antes sí es un alza, y dice «al menos»', () => {
  const conSemana = (valor) => numeroDe(temasDe('semana', ...RIOS({ temporada: TRAMO(40, '2026-12-01'), semana: TRAMO(valor, '2027-02-23', { antes: 20, minimo: true }) })), 'rios').columnas.filas[0];
  const menos = conSemana(5), mas = conSemana(30);
  assert.deepEqual([menos.signo, menos.grado], ['', '']);
  assert.match(menos.todo, /: al menos 5, .*sin color: faltan días por leer/);
  assert.equal(mas.signo, '▲');
  assert.match(mas.todo, /: al menos 30, .*\+50 %/);
});
