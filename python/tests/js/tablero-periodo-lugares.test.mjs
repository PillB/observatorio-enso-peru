// El mapa, las listas y los rótulos siguen al periodo que se mira. Antes, con «Desde el 1 nov» el mapa de los 2491 cortes de agua mostraba los 21 de hoy, el del
// dengue, siempre su última semana, y los ríos, lo del COEN y las medicinas no cambiaban ni decían por qué. Las sumas están hechas a mano.
import assert from 'node:assert/strict';
import test from 'node:test';
import { leeCapas } from '../../../public/assets/js/tablero/capas.js';
import { porCasos, porHabitante } from '../../../public/assets/js/tablero/capa-casos.js';
import { dondeDe, loDelMapa, porDepartamento } from '../../../public/assets/js/tablero/donde.js';
import { mapaVivo } from '../../../public/assets/js/tablero/mapa-vivo.js';
import { leyendaMapa } from '../../../public/assets/js/tablero/mapa.js';
import { afuera } from '../../../public/assets/js/tablero/modelo1.js';
import { PERIODOS } from '../../../public/assets/js/tablero/periodo.js';
import { conPeriodo } from '../../../public/assets/js/tablero/periodo-temas.js';
import { conSemaforo } from '../../../public/assets/js/tablero/semaforo.js';
import { cincoTemas } from '../../../public/assets/js/tablero/temas.js';
import { listaDe, tarjeta } from '../../../public/assets/js/tablero/temas-vista.js';

const AHORA = Date.parse('2026-12-29T17:00:00Z');
const NOMBRES = { PE: 'Perú', 14: 'Lambayeque', 15: 'Lima', 20: 'Piura', 21: 'Puno', 210309: 'San Gabán' };
const nivelDe = (codigo) => (codigo === 'PE' ? 'nacional' : codigo.length === 2 ? 'departamento' : 'distrito');
const fila = (id, dimension, valor, mas = {}) => {
  const codigo = id.split(':')[1] in NOMBRES ? id.split(':')[1] : 'PE';
  return { id, dimension, nombre: id, unidad: 'u', fuente: 'f', ambito: { nivel: nivelDe(codigo), codigo, nombre: NOMBRES[codigo] }, valor, denominador: null, nivel: null, datosHasta: '2026-12-29T13:00:00Z', estado: 'vigente', motivo: null, enlace: null, anterior: null, ...mas };
};
const lee = (...indicadores) => afuera({ interno: null, prospectiva: null, externo: { generadoEn: '2026-12-29T16:55:00Z', fuentes: [{ id: 'f', clase: 'reporte', institucion: 'Quien', producto: 'x', url: 'https://x.pe/', maxAtrasoHoras: 9600 }], indicadores } }, AHORA);
const losTemas = (filas, periodo) => conPeriodo(conSemaforo(cincoTemas(filas), filas), filas, periodo);
const numeros = (filas, periodo) => losTemas(filas, periodo).flatMap((t) => [...t.numeros, ...t.despues]);
const enCada = (id, filas) => Object.fromEntries(PERIODOS.map((p) => [p.id, numeros(filas, p.id).find((x) => x.id === id)]));
const deptos = (x, filas) => Object.fromEntries(porDepartamento(dondeDe(x, filas).lugares).map((d) => [d.nombre, d.valor]));

/** 57 días de cortes, del 2 de noviembre al 28 de diciembre: uno al día. Por departamento, solo los últimos 28. */
const uno = (n, v = 1) => Array.from({ length: n }, () => v);
const agua = () => lee(fila('agua-cortes:PE', 'agua', 3, { acumula: { nuevos: { desde: '2026-11-02', dias: 1, valores: uno(57), deptos: { desde: '2026-12-01', son: { 15: uno(28), 20: [...uno(26, 0), 2, 1] } } } } }),
  fila('agua-cortes:15', 'agua', 3));

test('el mapa de los cortes de agua reparte los del periodo, y no los de hoy', () => {
  const filas = agua(), { temporada, semana, hoy } = enCada('agua', filas);
  assert.deepEqual(deptos(temporada, filas), { Lima: 28, Piura: 3 });
  assert.deepEqual(deptos(semana, filas), { Lima: 7, Piura: 3 });
  assert.deepEqual(deptos(hoy, filas), { Lima: 3 });
  assert.equal(loDelMapa(temporada), 'cortes de agua nuevos');
  assert.match(temporada.donde.nota, /Por departamento solo se sabe desde el 1 dic/);
  assert.doesNotMatch(semana.donde.nota, /solo se sabe/);
});

test('sin el reparto del periodo, la lista y el mapa dicen que son los de hoy', () => {
  const dias = { desde: '2026-11-01', dias: 1, valores: uno(58, 100), incompletos: 0 };
  const filas = lee(fila('camas-uviclin-libres:PE', 'salud', 40, { denominador: 50, serie: dias }), fila('camas-uviclin-libres:15', 'salud', 40, { denominador: 50 }));
  const { mes, hoy } = enCada('uviclin', filas);
  assert.equal(mes.grande, '100');
  assert.deepEqual(deptos(mes, filas), { Lima: 40 });
  assert.equal(loDelMapa(mes), 'camas libres para dengue, hoy');
  assert.match(String(listaDe(mes, filas, AHORA)), /La lista es la de hoy/);
  assert.equal(loDelMapa(hoy), 'camas libres para dengue');
});

test('las camas del país son las de hoy en cualquier periodo, y su lista va del departamento más lleno al menos', () => {
  const dias = { desde: '2026-11-01', dias: 1, valores: uno(58, 30), totales: uno(58, 50), incompletos: 0 }, cama = (codigo, libres, mas) => fila(`camas-disponibles:${codigo}`, 'salud', libres, { denominador: 50, ...mas });
  const filas = lee(cama('PE', 40, { serie: dias }), cama('15', 40), cama('20', 1), cama('21', 60)), { mes, hoy } = enCada('camas', filas), { lugares, porValor } = dondeDe(mes, filas);
  assert.deepEqual([mes.grande, hoy.grande], ['20 %', '20 %'], 'el promedio del mes sería 40 %');
  assert.deepEqual([loDelMapa(mes), loDelMapa(hoy)], ['camas de hospital ocupadas en el país, hoy', 'camas de hospital ocupadas en el país']);
  assert.deepEqual([porValor, lugares.map((x) => [x.valor, x.que])], [true, [[98, '98 % de camas ocupadas: queda 1 de 50'], [20, '20 % de camas ocupadas: quedan 40 de 50']]], 'más libres que camas no es un dato');
});

const coen = (id, son) => fila(id, 'impacto', son.temporada, { nombre: 'Al menos: x, en reportes del COEN desde el 01/11', periodos: Object.fromEntries(Object.entries({ temporada: '2026-11-01', mes: '2026-12-02', semana: '2026-12-23' }).map(([p, desde]) => [p, { valor: son[p], desde, hasta: '2026-12-29', minimo: true }])) });
const VICTIMAS = () => lee(coen('fallecidos-huaicos:PE', { temporada: 89, mes: 80, semana: 64 }), coen('fallecidos-huaicos:21', { temporada: 64, mes: 64, semana: 64 }), coen('fallecidos-huaicos:210309', { temporada: 64, mes: 64, semana: 64 }),
  coen('fallecidos-huaicos:20', { temporada: 25, mes: 16, semana: 0 }), coen('damnificados-huaicos:PE', { temporada: 495, mes: 489, semana: 0 }));

test('lo del COEN cuenta las emergencias del periodo, con sus daños y sus lugares', () => {
  const filas = VICTIMAS(), { temporada, mes, semana, hoy } = enCada('victimas-huaicos', filas);
  assert.deepEqual([temporada, mes, semana, hoy].map((x) => x.grande), ['89', '80', '64', '89']);
  assert.match(mes.extra, /489 damnificados, al menos; COEN, 2–29 dic/);
  assert.doesNotMatch(semana.extra, /damnificados/);
  assert.deepEqual(deptos(semana, filas), { Puno: 64 });
  assert.deepEqual(deptos(mes, filas), { Puno: 64, Piura: 16 });
  assert.equal(semana.cambio, null, 'lo de ayer no es el periodo anterior');
});

test('si el documento todavía no trae los periodos del COEN, queda su total con su fecha y sin decir «hoy»', () => {
  const x = enCada('victimas-huaicos', lee(fila('fallecidos-huaicos:PE', 'impacto', 89, { nombre: 'Al menos: x, en reportes del COEN desde el 01/11' }))).semana;
  assert.deepEqual([x.grande, x.soloHoy, x.deAhora], ['89', true, false]);
  assert.match(x.extra, /desde el 01\/11/);
});

test('las medicinas cuentan los lugares del periodo y la lista solo trae sus notas', () => {
  const periodo = (valor, desde) => ({ valor, desde, hasta: '2026-12-29' });
  const filas = lee(fila('medicinas:PE', 'salud', 2, { periodos: { temporada: periodo(4, '2026-11-01'), mes: periodo(2, '2026-12-02'), semana: periodo(1, '2026-12-23') } }),
    ...[['1', '15', '2026-12-10'], ['2', '20', '2026-12-26']].map(([n, c, dia]) => ({ ...fila(`medicina-falta:${n}`, 'salud', null, { nombre: `Hospital ${n}: falta de medicinas`, datosHasta: `${dia}T15:00:00Z` }), ambito: { nivel: 'departamento', codigo: c, nombre: NOMBRES[c] } })));
  const { temporada, semana, hoy } = enCada('medicinas', filas);
  assert.deepEqual([temporada.grande, semana.grande, hoy.grande], ['4', '1', '2']);
  assert.deepEqual(deptos(semana, filas), { Piura: 1 });
  assert.match(temporada.donde.nota, /también cuenta las anteriores/);
  assert.doesNotMatch(semana.donde.nota, /también cuenta las anteriores/);
});

test('un departamento que tuvo cero en el periodo no trae la lista de hoy', () => {
  const filas = lee(fila('vias:PE', 'transporte', 5, { acumula: { nuevos: { desde: '2026-12-01', dias: 1, valores: [4, ...uno(27, 0)], deptos: { desde: '2026-12-01', son: { 15: [4, ...uno(27, 0)] } } } } }), fila('vias:15', 'transporte', 5));
  const { semana } = enCada('transporte', filas);
  assert.deepEqual([semana.grande, deptos(semana, filas), dondeDe(semana, filas).vacio], ['0', {}, 'Ninguno en el periodo.']);
});

const RIOS = () => lee(...['a', 'b'].map((x) => fila(`rio-estacion:${x}`, 'rios', 1, { nivel: { rango: 3, texto: 'Rojo', escala: 'e' }, ambito: { nivel: 'punto', codigo: `20:${x}`, nombre: `${x} (Piura)` } })));
test('un número que solo se sabe hoy lo dice en un periodo, y con «Hoy» no', () => {
  const filas = RIOS(), dibuja = (p) => String(tarjeta(losTemas(filas, p).find((t) => t.id === 'inundacion'), AHORA));
  assert.match(dibuja('mes'), /tb-de-hoy" title="[^"]*no cambia con el periodo[^"]*">Hoy<\/abbr>/);
  assert.doesNotMatch(dibuja('hoy'), /tb-de-hoy/);
  assert.match(loDelMapa(enCada('rios', filas).mes), /, hoy$/);
});

// --- Las enfermedades ------------------------------------------------------------------------------------------------------
/** Del 25 de octubre al 26 de diciembre; las dos últimas pueden subir. */
const semanas = (valores) => ({ desde: '2026-10-25', dias: 7, valores, incompletos: 2 });
const LIMA = [9, 100, 100, 100, 100, 100, 300, 30, 30], PIURA = [9, 400, 400, 200, 100, 100, 100, 20, 20], POCOS = [9, 5, 5, null, 5, 5, 5, 5, 5];
const suma = LIMA.map((v, k) => v + PIURA[k] + (POCOS[k] ?? 0));
const DENGUE = () => lee(...Object.entries({ PE: suma, 15: LIMA, 20: PIURA, 14: POCOS }).flatMap(([c, v]) => [fila(`dengue-se:${c}`, 'salud', v[7], { serie: semanas(v), nombre: 'Casos de dengue de la SE 50, del 13/12 al 19/12' }), fila(`dengue-casos:${c}`, 'salud', 9e3, { denominador: 1e6 })]));
const capaDengue = (filas) => leeCapas(filas, ['enfermedades'], () => null).dengue;

test('el mapa de una enfermedad cuenta el periodo: quién tiene más cambia con él', () => {
  const filas = DENGUE(), capa = capaDengue(filas), de = (p) => porCasos(capa, filas, p), casos = (p) => [de(p).deptos.get('15').casos, de(p).deptos.get('20').casos];
  assert.deepEqual(casos('temporada'), [860, 1340]); // 100×5+300+30+30 y 400+400+200+100+100+100+20+20
  assert.deepEqual(casos('mes'), [600, 500]); // las cuatro completas
  assert.deepEqual(casos('semana'), [300, 100]);
  assert.deepEqual(casos('hoy'), [300, 100]);
  assert.match(de('temporada').unidad, /^Casos, 1 nov–26 dic; parcial$/);
  assert.match(de('mes').unidad, /^Casos, 15 nov–12 dic$/);
  assert.match(de('semana').unidad, /^Casos en la semana al 12 dic$/);
  assert.ok(de('temporada').deptos.get('20').lider && de('semana').deptos.get('15').lider);
});

test('un departamento al que le falta una semana queda sin número en el periodo, y no con una suma más baja', () => {
  const filas = DENGUE(), capa = capaDengue(filas);
  assert.equal(porCasos(capa, filas, 'temporada').deptos.get('14').casos, undefined);
  assert.equal(porCasos(capa, filas, 'semana').deptos.get('14').casos, 5);
});

test('por habitante, los tonos de varias semanas son los de una, multiplicados', () => {
  const filas = DENGUE(), capa = capaDengue(filas), mes = porHabitante(capa, filas, 'mes'), semana = porHabitante(capa, filas, 'semana');
  assert.deepEqual(mes.niveles, capa.niveles.map((c) => 4 * c));
  assert.deepEqual(semana.niveles, capa.niveles);
  assert.match(mes.deptos.get('15').dice, /^60 casos por 100 000 habitantes, 15 nov–12 dic \(600 en total\)$/);
  assert.equal(mes.deptos.get('15').tramo, capa.niveles.filter((c) => 60 / 4 >= c).length);
});

test('el mapa vivo se vuelve a leer al cambiar de periodo, aunque los datos sean los mismos', () => {
  const filas = DENGUE(), mapa = mapaVivo({ raiz: () => null, limites: { datos: { distritos: {} }, trae() {} }, avisa() {} });
  mapa.sigue(filas, 'semana');
  mapa.acciones.capa('dengue');
  assert.equal(mapa.sigue(filas, 'semana').capa.deptos.get('20').casos, 100);
  assert.equal(mapa.sigue(filas, 'temporada').capa.deptos.get('20').casos, 1340);
  assert.match(mapa.sigue(filas, 'mes').capas.dengue.unidad, /15 nov–12 dic/);
});

test('el número elegido lleva al mapa sus lugares del periodo', () => {
  const filas = agua(), mapa = mapaVivo({ raiz: () => null, limites: { datos: { distritos: {} }, trae() {} }, avisa() {} });
  const sigue = (p) => mapa.sigue(filas, p, (id) => numeros(filas, p).find((x) => x.id === id));
  sigue('temporada');
  mapa.acciones.kpi('agua');
  const total = (p) => sigue(p).donde.lugares.reduce((a, x) => a + x.valor, 0);
  assert.deepEqual([total('temporada'), total('semana'), total('hoy')], [31, 10, 3]);
});

test('debajo de los pines de un periodo, la leyenda dice que el color es de hoy', () => {
  const filas = agua(), x = enCada('agua', filas).mes, capa = leeCapas(filas, ['servicios'], () => null).agua;
  assert.match(String(leyendaMapa(capa, x, true)), /Color, agua hoy:/);
  assert.match(String(leyendaMapa(capa, x)), /Color, agua:/);
});

const alto = (valor, rojos, desde, deptos, mas = {}) => ({ valor, rojos, desde, hasta: '2027-01-08', deptos, ...mas });
const rios = (altos) => lee(fila('rio-umbral:PE', 'rios', 3, { altos }), fila('rio-estacion:1', 'rios', 2, { ambito: { nivel: 'estacion', codigo: '1', nombre: 'Puente (Piura)' }, nivel: { rango: 2, texto: 'Umbral naranja', escala: 'x', original: 2 } }));

test('los ríos cuentan los que llegaron a naranja en el periodo, desde que se anotan', () => {
  const filas = rios({ temporada: alto(9, 4, '2026-12-30', { 15: 2, 20: 7 }), mes: alto(9, 4, '2026-12-30', { 15: 2, 20: 7 }), semana: alto(6, 1, '2027-01-02', { 20: 6 }, { minimo: true }) });
  const { temporada, semana, hoy } = enCada('rios', filas);
  assert.deepEqual([temporada, semana, hoy].map((x) => x.grande), ['9', '6', '1']);
  assert.deepEqual([temporada.extra, semana.extra], ['4 llegaron a rojo y 5, a naranja; desde 30 dic', 'al menos; 1 llegaron a rojo y 5, a naranja']);
  assert.deepEqual([deptos(temporada, filas), deptos(semana, filas), deptos(hoy, filas)], [{ Piura: 7, Lima: 2 }, { Piura: 6 }, { Piura: 1 }]);
  assert.match(semana.donde.nota, /los anota desde el 30 dic/);
  assert.deepEqual([temporada.deAhora, temporada.soloHoy], [undefined, undefined]);
});

test('si el robot todavía no los anotó, los ríos siguen diciendo «Hoy»', () => {
  assert.equal(enCada('rios', rios(undefined)).semana.deAhora, true);
});

test('un departamento con un desaparecido y ningún fallecido no parece tener menos de 5 fallecidos', () => {
  const uno = { temporada: 1, mes: 1, semana: 1 };
  const filas = lee(coen('fallecidos-huaicos:PE', { temporada: 64, mes: 64, semana: 64 }), coen('fallecidos-huaicos:21', { temporada: 64, mes: 64, semana: 64 }), coen('desaparecidos-huaicos:20', uno), coen('desaparecidos-huaicos:21', uno));
  const van = porDepartamento(dondeDe({ id: 'victimas-huaicos' }, filas).lugares);
  assert.deepEqual(van.map((d) => [d.nombre, d.dice]), [['Puno', '64'], ['Piura', 'solo desap.']]);
});
