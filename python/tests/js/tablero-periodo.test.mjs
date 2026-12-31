// Los números del Tablero en un periodo: cuánto suman o promedian desde el 1 de noviembre, en cuatro semanas o en una, cuánto cambió y de qué color van.
// Las cifras del dengue son las de la sala del CDC del 28 de diciembre de 2026; las sumas están hechas a mano, no con el código que se prueba.
import assert from 'node:assert/strict';
import test from 'node:test';
import { afuera } from '../../../public/assets/js/tablero/modelo1.js';
import { cincoTemas } from '../../../public/assets/js/tablero/temas.js';
import { conSemaforo } from '../../../public/assets/js/tablero/semaforo.js';
import { esCorte } from '../../../public/assets/js/tablero/gravedad.js';
import { cortesDe } from '../../../public/assets/js/tablero/cortes-periodo.js';
import { conPeriodo, numeroEn } from '../../../public/assets/js/tablero/periodo-temas.js';
import { enSuPeriodo } from '../../../public/assets/js/tablero/periodo-filas.js';
import { medidaDe } from '../../../public/assets/js/tablero/medidas.js';
import { hechosEn, PERIODOS, tramoDe, tramoEn } from '../../../public/assets/js/tablero/periodo.js';
import { crecimiento, desdeInicio, reciente, serieDe, sinPerdidas, sumaSeries } from '../../../public/assets/js/tablero/serie.js';

const AHORA = Date.parse('2026-12-29T17:00:00Z');
const PAIS = { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' };
const fila = (id, dimension, unidad, valor, mas = {}) => ({ id: `${id}:PE`, dimension, nombre: id, unidad, fuente: 'f', ambito: PAIS, valor, denominador: null, nivel: null, datosHasta: '2026-12-29T13:00:00Z', estado: 'vigente', motivo: null, anterior: null, enlace: null, ...mas });
const DENGUE = { desde: '2026-10-11', dias: 7, valores: [5585, 6679, 7653, 9784, 11491, 13415, 16062, 19378, 21590, 21620, 7510], incompletos: 2, haceUnAno: [215, 222, 202, 205, 288, 300, 336, 298, 304, 376, 325] };
const dengue = (serie = DENGUE) => fila('dengue-se', 'salud', 'personas', serie.valores[9], { serie, nombre: 'Casos de dengue de la SE 50, del 13/12 al 19/12' });
const dias = (n, v) => Array.from({ length: n }, (_, k) => (typeof v === 'function' ? v(k) : v));
const agua = (nuevos, valor = 26) => fila('agua-cortes', 'agua', 'cortes', valor, { acumula: { nuevos } });
/** De sus filas sale la población del CDC: sin ella no hay casos por habitante, y sin eso no hay color. */
const POBLACION = fila('dengue-casos', 'salud', 'personas', 207064, { denominador: 34644046 });
const filasDe = (...suyos) => deDocumento([...suyos, POBLACION]);
const deDocumento = (indicadores) => afuera({ interno: null, prospectiva: null, externo: { generadoEn: '2026-12-29T16:55:00Z', fuentes: [{ id: 'f', clase: 'reporte', institucion: 'CDC', producto: 'x', url: 'https://x.pe/', maxAtrasoHoras: 9600 }], indicadores } }, AHORA);
/** El número ``id`` en cada periodo: {temporada, mes, semana, hoy}. */
function enCada(id, ...indicadores) {
  const filas = filasDe(...indicadores), temas = conSemaforo(cincoTemas(filas), filas);
  return Object.fromEntries(PERIODOS.map((p) => [p.id, conPeriodo(temas, filas, p.id).flatMap((t) => [...t.numeros, ...t.despues]).find((x) => x.id === id)]));
}

test('el dengue suma sus semanas desde el 1 de noviembre, y cambia solo con las completas', () => {
  const { temporada, mes, semana } = enCada('dengue', dengue());
  assert.equal(temporada.grande, '120.850'); // 9784+11491+13415+16062+19378+21590 completas, y 21620+7510 que pueden subir
  assert.match(temporada.velocidad, /^\+89\.989 \(\+5199 %\) vs\. 2025, al 12 dic$/); // 91720 contra 1731: lo que puede subir no entra
  assert.equal(temporada.acumulado, '1 nov–26 dic; parcial');
  assert.equal(mes.grande, '70.445'); // 13415+16062+19378+21590
  assert.equal(mes.velocidad, '+34.838 (+98 %) vs. 4 sem. antes'); // antes, 6679+7653+9784+11491 = 35607
  assert.equal(semana.grande, '21.590');
  assert.equal(semana.velocidad, '+2212 (+11 %) vs. sem. antes');
});

/** Dos semanas de noviembre que la sala dejó de mostrar a medio completar, como le pasará en enero a las del 13 y del 20 de diciembre. */
const conPerdidas = (perdidas) => ({ ...DENGUE, valores: DENGUE.valores.map((v, k) => (k === 5 || k === 6 ? null : v)), perdidas });
const SON = ['2026-11-15', '2026-11-22'];

test('sin las semanas perdidas hay total desde noviembre, dice cuáles faltan y se compara sin ellas', () => {
  const { temporada, mes } = enCada('dengue', dengue(conPerdidas(SON)));
  assert.equal(temporada.grande, '91.373'); // 120850 − 13415 − 16062
  assert.equal(temporada.acumulado, '1 nov–26 dic; parcial; sin contar 15–28 nov');
  assert.match(temporada.velocidad, /^\+61\.148 \(\+5584 %\) vs\. 2025, al 12 dic$/); // 62243 contra 1731 − 300 − 336 = 1095
  assert.match(temporada.semaforo.dice, /sin contar 15–28 nov/);
  assert.equal(mes.soloHoy, true, 'un mes sin dos de sus semanas ya no es un mes');
  assert.equal(enCada('dengue', dengue(conPerdidas([SON[0]]))).temporada.soloHoy, true, 'la otra falta y nadie dijo por qué');
});

test('el ritmo se divide entre las semanas que se contaron, y dos huecos separados se nombran aparte', () => {
  const lee = (serie) => tramoDe(serieDe({ serie: true }, dengue(serie)), 'temporada');
  assert.equal(lee(conPerdidas(SON)).semanas, 4);
  assert.equal(lee(DENGUE).nota, undefined);
  const sueltas = { ...DENGUE, valores: DENGUE.valores.map((v, k) => (k === 4 || k === 6 ? null : v)), perdidas: ['2026-11-08', '2026-11-22'] };
  assert.equal(lee(sueltas).nota, 'sin contar 8–14 nov ni 22–28 nov');
  assert.equal(lee({ ...DENGUE, perdidas: SON }).valor, 120850, 'una semana con número cuenta, aunque la lista la nombre');
});

test('las muertes y los hospitalizados también dicen qué semanas no cuentan', () => {
  const muertes = fila('dengue-muertes', 'salud', 'personas', 300, { serie: { ...conPerdidas(SON), valores: [1, 1, 1, 9, 9, null, null, 9, 9, 9, 9] } });
  assert.match(enCada('dengue', dengue(), muertes).temporada.fallecidos.resto, /^sin contar 15–28 nov; incluye/);
  const hospital = fila('dengue-hospital-se', 'salud', 'personas', 90, { serie: conPerdidas(SON) }), filas = filasDe(dengue(), hospital);
  assert.match(enSuPeriodo(filas.flatMap((f) => f.lista).filter((i) => i.familia === 'dengue-hospital-se'), filas, 'temporada'), /^91\.373 en total, 1 nov–26 dic; sin contar 15–28 nov; \+61\.148/);
});

test('dos departamentos con perdidas distintas se suman sin ninguna de las dos, y un hueco por pocos casos no se perdona', () => {
  const con = (k, mas) => serieDe({ serie: true }, dengue({ ...DENGUE, valores: DENGUE.valores.map((v, n) => (n === k || n === mas ? null : 10)), perdidas: [SON[k - 5]] }));
  const junta = sumaSeries([con(5), con(6)]);
  assert.deepEqual(junta.perdidas, SON);
  assert.equal(tramoDe(junta, 'temporada').valor, 120); // 6 semanas de 2 × 10
  assert.ok(tramoDe(sumaSeries([con(5), con(6, 7)]), 'temporada').falta, 'la del 29 de noviembre tuvo menos de 5 y nadie la perdió');
  assert.equal(sinPerdidas(junta, '2026-11-01').corta.haceUnAno.length, 9);
  for (const mide of [(s) => reciente(s, 4), (s) => crecimiento(s, 2), desdeInicio]) assert.ok(mide(junta).falta, 'sin decir cuáles faltan, no hay número');
});

test('el color sigue al periodo que se mira', () => {
  const { temporada, mes, semana } = enCada('dengue', dengue());
  assert.deepEqual([temporada, mes, semana].map((x) => x.semaforo.color), ['rojo', 'rojo', 'ambar']);
  const quieto = enCada('dengue', dengue({ ...DENGUE, valores: dias(11, 300) }));
  assert.deepEqual([quieto.temporada, quieto.mes, quieto.semana].map((x) => x.semaforo.color), ['verde', 'verde', 'verde']);
});

test('«Hoy» deja cada número como estaba, y volver de un periodo no pierde nada', () => {
  const filas = filasDe(dengue(), agua({ desde: '2026-11-01', dias: 1, valores: dias(58, 40) })), antes = conSemaforo(cincoTemas(filas), filas);
  const ida = conPeriodo(antes, filas, 'temporada'), vuelta = conPeriodo(ida, filas, 'hoy');
  const estaban = new Set(antes.flatMap((t) => [...t.numeros, ...t.despues]).map((x) => x.id)); // las muertes solo tienen corte por periodo
  const dice = (l) => l.flatMap((t) => [...t.numeros, ...t.despues]).filter((x) => estaban.has(x.id)).map((x) => [x.id, x.grande, x.extra, x.velocidad, x.semaforo?.color]);
  assert.deepEqual(dice(vuelta), dice(antes));
  assert.notDeepEqual(dice(ida), dice(vuelta));
});

test('un corte de agua cuenta el día en que empezó, y se compara con las mismas semanas del año pasado', () => {
  const serie = { desde: '2026-11-01', dias: 1, valores: dias(58, (k) => (k < 51 ? 40 : 20)), haceUnAno: dias(58, 30) };
  const { temporada, semana, hoy } = enCada('agua', agua(serie));
  assert.equal(temporada.grande, '2180'); // 51 × 40 + 7 × 20
  assert.equal(temporada.velocidad, '+440 (+25 %) vs. 2025'); // 58 × 30 = 1740
  assert.equal(semana.grande, '140');
  assert.equal(semana.velocidad, '−140 (−50 %) vs. sem. antes');
  assert.equal(hoy.grande, '26');
  assert.match(temporada.largo, /26 en curso hoy/); // lo de hoy sigue a un toque
});

test('con historia más corta que el periodo se dice desde cuándo hay, y no se inventa un cambio', () => {
  const { temporada, mes, semana } = enCada('agua', agua({ desde: '2026-12-10', dias: 1, valores: dias(19, 10) }));
  assert.equal(temporada.grande, '190');
  assert.match(temporada.extra, /desde 10 dic/);
  assert.equal(temporada.cambio, null);
  assert.match(mes.extra, /desde 10 dic/);
  assert.equal(semana.extra, ''); // la semana sí está entera
});

test('el día sin dato de una fuente no cuenta como cero', () => {
  const con = tramoDe(serieDe({ serie: true }, { serie: { desde: '2026-11-01', dias: 1, valores: dias(58, (k) => (k === 55 ? null : 10)), incompletos: 0 }, datosHasta: '2026-12-29T13:00:00Z' }), 'semana');
  assert.ok(con.falta || con.valor < 70, 'una semana con un hueco no puede dar los 70 de una entera');
  assert.ok(con.falta || con.valor === 60);
});

test('sin la cuenta de hechos distintos, el número queda como hoy y no suma los abiertos de cada día', () => {
  const { temporada, hoy } = enCada('agua', fila('agua-cortes', 'agua', 'cortes', 26, { serie: { desde: '2026-11-01', dias: 1, valores: dias(58, 26), incompletos: 0 } }));
  assert.equal(temporada.grande, hoy.grande);
  assert.equal(temporada.soloHoy, true);
  assert.ok(hechosEn({}, 'nuevos', 'mes').falta);
});

test('en «Indicadores», la fila dice el total del periodo; con «Hoy» no dice nada', () => {
  const filas = filasDe(dengue()), lista = filas.flatMap((f) => f.lista).filter((i) => i.familia === 'dengue-se');
  assert.match(enSuPeriodo(lista, filas, 'temporada'), /^120\.850 en total, 1 nov–26 dic; \+89\.989 \(\+5199 %\) vs\. 2025/);
  assert.equal(enSuPeriodo(lista, filas, 'hoy'), '');
});

test('todos los cortes de cada periodo se entienden: uno mal escrito dejaría sin color a su número', () => {
  for (const { id } of PERIODOS) for (const c of cortesDe(id)) assert.ok(esCorte(c), `${id}: ${c.medida}`);
});

const luz = (nuevos) => fila('luz-cortes', 'transporte', 'cortes', 9, { acumula: { nuevos } });
const SEMANA_DE_LUZ = { desde: '2026-11-28', dias: 1, valores: dias(31, (k) => (k === 28 ? 85 : 20)) }; // el día 28 es el 26 de diciembre: 20 de siempre y 65 de una falla
test('65 registros de una sola falla cuentan en el total, y el cambio se mide sin ellos', () => {
  const { semana } = enCada('luz', luz({ ...SEMANA_DE_LUZ, juntos: [{ dia: '2026-12-26', cuantos: 65 }] }));
  assert.equal(semana.grande, '205'); // 6 × 20 + 85
  assert.equal(semana.velocidad, '0 (0 %) vs. sem. antes, sin la falla del 26 dic'); // 140 contra 140
  assert.match(semana.extra, /65 de una falla/);
  assert.match(semana.largo, /65 son de una sola falla, 26 dic/, 'qué día fue lo dice su ventana');
  assert.match(semana.que, /registros/);
  const sinDecirlo = enCada('luz', luz(SEMANA_DE_LUZ)).semana;
  assert.equal(sinDecirlo.velocidad, '+65 (+46 %) vs. sem. antes');
});

test('una falla de la semana de antes tampoco hace parecer que ahora mejora', () => {
  const { semana } = enCada('luz', luz({ ...SEMANA_DE_LUZ, valores: dias(31, (k) => (k === 20 ? 85 : 20)), juntos: [{ dia: '2026-12-18', cuantos: 65 }] }));
  assert.equal(semana.grande, '140');
  assert.equal(semana.velocidad, '0 (0 %) vs. sem. antes, sin la falla del 18 dic');
  assert.doesNotMatch(`${semana.extra} ${semana.largo}`, /una( sola)? falla/);
});

test('una tabla que se quedó atrás dice hasta qué día cuenta, y con un mes de atraso ya no da un total', () => {
  const quieta = { desde: '2026-11-01', dias: 1, valores: dias(54, 30), atraso: 4 };
  const { semana } = enCada('agua', agua(quieta));
  assert.equal(semana.grande, '210');
  assert.match(semana.extra, /hasta 24 dic/);
  assert.match(semana.largo, /su tabla se quedó en el 24 dic/);
  assert.ok(hechosEn({ acumula: { nuevos: { ...quieta, valores: dias(20, 30), atraso: 38 } } }, 'nuevos', 'semana').falta);
  assert.doesNotMatch(enCada('agua', agua({ ...quieta, valores: dias(58, 30), atraso: undefined })).semana.extra, /hasta/);
});

test('los alimentos no toman el color de hoy en un periodo, y los demás sin corte sí', () => {
  const hoy = [{ medida: 'mercado-total-cambio' }, { medida: 'agua-usuarios' }];
  for (const p of ['temporada', 'mes']) assert.deepEqual(cortesDe(p, hoy).filter((c) => c.deHoy).map((c) => c.medida), ['agua-usuarios']);
  const semana = cortesDe('semana', hoy).find((c) => c.medida === 'mercado-total-cambio');
  assert.equal(semana.hoy, null);
});

test('en un renglón, el cambio dice que no cuenta la falla', () => {
  const { semana, temporada } = enCada('luz', luz({ ...SEMANA_DE_LUZ, valores: dias(31, (k) => (k === 28 ? 95 : 20)), juntos: [{ dia: '2026-12-26', cuantos: 65 }] }));
  assert.equal(semana.breve, '+7 % sin contar 65 de una falla'); // 150 contra 140
  assert.equal(temporada.breve, 'desde 28 nov · 65 de una falla');
  assert.equal(semana.sinFalla, '+7 % vs. sem. antes sin 65 de una falla', 'en la tarjeta también dice con qué se compara');
});

test('en la sala, de qué periodo es lo que no lo lleva en su nombre va una vez', async () => {
  const { deQueFecha } = await import('../../../public/assets/js/tablero/temas-vista.js');
  const dice = (numeros) => String(deQueFecha(numeros)).match(/tb-cuando">([^<]*)/)?.[1] ?? '', t = { desde: '2026-11-01', periodo: 'temporada' };
  const casos = (id) => ({ id, que: `casos de ${id}`, lejos: id, grande: '10', hay: true, boletin: true, tramo: t, extra: '' }), camas = { id: 'uviclin', hay: true, tramo: { ...t, promedio: true } };
  assert.equal(dice([casos('dengue')]), '', 'el dengue ya lo dice');
  assert.equal(dice([casos('dengue'), casos('diarrea')]), 'Diarrea: desde el 1 de noviembre');
  assert.equal(dice([{ id: 'camas', hay: true }, camas]), 'Libres para dengue: promedio desde el 1 de noviembre', 'las ocupadas son de ahora');
});

test('un porcentaje cambia en puntos, y a un dato por semana le faltan semanas', async () => {
  const { cambioDe } = await import('../../../public/assets/js/tablero/periodo-temas.js'), { conCuantos } = await import('../../../public/assets/js/tablero/serie.js');
  const cambio = cambioDe({ tipo: 'porcentaje' }, { previo: { ahora: 73, antes: 75, valor: -2.67 } }, PERIODOS[2]);
  assert.deepEqual([cambio.pct, cambio.unidad, cambio.texto], [-2, ' puntos', '−2 puntos vs. sem. antes']);
  assert.equal(conCuantos({ con: 7, de: 8, dias: 7 }), ', con dato en 7 de 8 semanas');
  assert.equal(conCuantos({ con: 6, de: 7, dias: 1 }), ', con dato en 6 de 7 días');
});

test('un cambio de uno dice «punto», y uno de 1,4 dice «puntos»', async () => {
  const { cambioDe } = await import('../../../public/assets/js/tablero/periodo-temas.js');
  const dice = (ahora) => cambioDe({ tipo: 'porcentaje' }, { previo: { ahora, antes: 75, valor: 1 } }, PERIODOS[2]).texto;
  assert.deepEqual([76, 74, 76.4, 75].map(dice), ['+1 punto vs. sem. antes', '−1 punto vs. sem. antes', '+1,4 puntos vs. sem. antes', '0 puntos vs. sem. antes']);
});

test('la cifra que ya viene calculada de un periodo sale tal cual, con su nota, sin sumar la serie ni inventar un cambio', () => {
  const semana = { valor: 9, desde: '2026-12-22', hasta: '2026-12-28', minimo: true, nota: 'sin confirmar' }, mes = { valor: 16, desde: '2026-12-10', hasta: '2026-12-28' };
  const ayuda = fila('ayuda-alimentos', 'alimentos', 'lugares', 17, { periodos: { semana, mes }, serie: { desde: '2026-11-01', dias: 1, valores: dias(58, 5), incompletos: 0 } });
  const filas = filasDe(ayuda), lista = filas.flatMap((f) => f.lista).filter((i) => i.familia === 'ayuda-alimentos');
  assert.equal(enSuPeriodo(lista, filas, 'semana'), 'al menos 9 lugares distintos, 22–28 dic; sin confirmar');
  assert.equal(enSuPeriodo(lista, filas, 'mes'), '16 lugares distintos, 10–28 dic');
  assert.equal(enSuPeriodo(lista, filas, 'temporada'), '', 'sin la cifra del periodo no se da la de otro');
  const medida = medidaDe('ayuda-alimentos');
  assert.deepEqual(['semana', 'mes'].map((p) => tramoEn(medida, ayuda, filas, p).parcial), [false, true]);
});

test('en la tarjeta, la cifra ya calculada dice que es un mínimo y su nota, y deja de decir «en 30 días»', () => {
  const ayuda = fila('ayuda-alimentos', 'alimentos', 'lugares', 17, { periodos: { semana: { valor: 9, desde: '2026-12-22', hasta: '2026-12-28', minimo: true, nota: 'sin confirmar' } } });
  const hoy = { id: 'ayuda-alimentos', elegido: true, que: medidaDe('ayuda-alimentos').que, grande: '17', hay: true }, filas = filasDe(ayuda), x = numeroEn(hoy, filas, 'semana');
  assert.deepEqual([x.grande, x.que, x.extra, x.velocidad, x.cambio], ['9', 'lugares con alimentos para los afectados, entregados o anunciados, al menos', 'sin confirmar', '', null]);
  assert.equal(numeroEn(hoy, filas, 'mes').grande, '17', 'sin la del mes queda la última lectura');
});

test('la lluvia cuenta sus días en rojo y sus avisos, deja al lado lo de hoy y no cambia su color oficial', () => {
  const cuenta = (valores) => ({ desde: '2026-11-01', dias: 1, valores });
  const rojos = dias(58, (k) => Number(k >= 14)), nuevos = dias(58, (k) => Number(k % 2 === 0)); // 44 días en rojo y 29 avisos
  const provincia = { ...fila('aviso-lluvia', 'lluvia', 'nivel', 3, { nivel: 'rojo' }), id: 'aviso-lluvia:2001', ambito: { nivel: 'provincia', codigo: '2001', nombre: 'Piura' } };
  const suyas = [provincia, fila('avisos-lluvia', 'lluvia', 'avisos', 4, { acumula: { nuevos: cuenta(nuevos), rojos: cuenta(rojos) } })];
  const { temporada, mes, hoy } = enCada('lluvia', ...suyas);
  assert.deepEqual([temporada.grande, temporada.que, temporada.extra], ['44', 'días con aviso de lluvia rojo del SENAMHI', `${hoy.grande} con aviso naranja o rojo hoy`]);
  assert.equal(mes.grande, '28');
  assert.deepEqual([hoy.certeza, mes.certeza], ['aviso', 'ocurre'], 'los días que ya pasaron no son una proyección');
  const filas = filasDe(...suyas), temas = conSemaforo(cincoTemas(filas), filas), color = (p) => conPeriodo(temas, filas, p).find((t) => t.numeros.some((x) => x.id === 'lluvia')).color.rango;
  assert.deepEqual(['temporada', 'mes', 'semana'].map(color), Array(3).fill(color('hoy')));
  assert.match(enSuPeriodo(filas.flatMap((f) => f.lista).filter((i) => i.familia === 'avisos-lluvia'), filas, 'temporada'), /^44 días con aviso de lluvia rojo.*; 29 avisos de lluvia que empezaron, 1 nov–28 dic/);
  assert.equal(enCada('lluvia', provincia).temporada.soloHoy, true, 'sin la fila nueva queda como hoy');
});

test('uno solo va en singular, un solo día no es un rango y unas fechas al revés no se usan', () => {
  const con = (semana) => { const f = filasDe(fila('ayuda-alimentos', 'alimentos', 'lugares', 17, { periodos: { semana } })); return enSuPeriodo(f.flatMap((x) => x.lista).filter((i) => i.familia === 'ayuda-alimentos'), f, 'semana'); };
  assert.equal(con({ valor: 1, desde: '2026-12-29', hasta: '2026-12-29' }), '1 lugar distinto, 29 dic');
  assert.equal(con({ valor: 2, desde: '2026-12-29', hasta: '2026-12-23' }), '');
  const lluvia = (n) => numeroEn({ id: 'lluvia', que: 'x', grande: '3', hay: true }, filasDe(fila('avisos-lluvia', 'lluvia', 'avisos', 4, { acumula: { rojos: { desde: '2026-11-01', dias: 1, valores: dias(58, (k) => Number(k >= 58 - n)) } } })), 'semana');
  assert.deepEqual([lluvia(1).grande, lluvia(1).que, lluvia(1).corto], ['1', 'día con aviso de lluvia rojo del SENAMHI', 'día con aviso rojo']);
  assert.deepEqual([lluvia(2).grande, lluvia(2).que], ['2', 'días con aviso de lluvia rojo del SENAMHI']);
  assert.equal(enCada('agua', agua({ desde: '2026-11-01', dias: 1, valores: dias(58, (k) => Number(k === 57)) })).semana.que, 'corte de agua nuevo');
});

test('lo que hay que saber de un número no se pierde al mirar un periodo: qué empresa calla, qué departamento no tiene UCI libre y dónde están las camas con dengue', async () => {
  const en = (codigo, nombre, i) => ({ ...i, id: `${i.id.split(':')[0]}:${codigo}`, ambito: { nivel: 'departamento', codigo, nombre } });
  const diaria = (v) => ({ serie: { desde: '2026-11-01', dias: 1, valores: dias(59, v), incompletos: 0, haceUnAno: dias(59, v) } });
  const de = filasDe(agua({ desde: '2026-11-01', dias: 1, valores: dias(59, 3), haceUnAno: dias(59, 3) }),
    en('20', 'Piura', fila('agua-cortes', 'agua', 'cortes', null, { estado: 'sin_dato', motivo: 'EPS UNA no anota cortes desde el 11/12: no se sabe si hay' })),
    fila('camas-disponibles', 'salud', 'camas', 90, { denominador: 100, ...diaria(90) }), en('23', 'Tacna', fila('camas-disponibles', 'salud', 'camas', 9, { denominador: 189 })), en('23', 'Tacna', fila('camas-uci-disponibles', 'salud', 'camas', 0, { denominador: 6 })),
    fila('camas-dengue-ocupadas', 'salud', 'camas', 50, diaria(50)), fila('camas-uviclin-libres', 'salud', 'camas', 10, { denominador: 30 }));
  const temas = conPeriodo(cincoTemas(de), de, 'temporada'), x = (tema, id) => temas.find((t) => t.id === tema).despues.concat(temas.find((t) => t.id === tema).numeros).find((y) => y.id === id);
  const [corte, camas, dengues] = [x('servicios', 'agua'), x('sanitario', 'camas'), x('sanitario', 'camas-dengue')];
  assert.ok([corte, dengues].every((y) => y.tramo) && !camas.tramo, 'las camas ocupadas son siempre las de ahora');
  assert.match(corte.largo, /Piura: EPS UNA no anota cortes desde el 11\/12/);
  assert.match(camas.largo, /Ahora, sin UCI libre en esos hospitales: Tacna/);
  assert.match(dengues.largo, /ahora, 20 en las unidades solo para dengue y 30 en otros servicios/);
});

test('en un periodo, las camas dicen qué parte estuvo libre en promedio; sin cuántas había cada día, no', () => {
  const con = (mas) => { const f = filasDe(...['camas-uviclin-libres'].map((id) => fila(id, 'salud', 'camas', 30, { denominador: 100, serie: { desde: '2026-11-01', dias: 1, valores: dias(59, (k) => (k % 2 ? 20 : 40)), incompletos: 0, ...mas } }))); return conPeriodo(cincoTemas(f), f, 'semana').find((t) => t.id === 'sanitario').despues[0].extra; };
  assert.deepEqual(con({ totales: dias(59, 200) }), '15 %, prom.', 'cuatro días de 20 % y tres de 10 %: 15,7 %');
  assert.deepEqual(con({}), 'prom.');
});

test('una falla que empezó antes de medianoche es una sola, y dos fallas seguidas siguen siendo dos', () => {
  const con = (juntos) => enCada('luz', luz({ desde: '2026-11-28', dias: 1, valores: dias(31, (k) => 20 + (juntos.find((j) => j.dia === `2026-12-${String(k - 2).padStart(2, '0')}`)?.cuantos || 0)), juntos })).semana;
  const una = con([{ dia: '2026-12-25', cuantos: 1 }, { dia: '2026-12-26', cuantos: 65 }]);
  assert.match(una.extra, /^66 de una falla$/);
  assert.match(una.largo, /66 son de una sola falla, 26 dic/);
  assert.equal(una.breve, '0 % sin contar 66 de una falla', 'la resta sigue siendo por día: quedan 140 contra 140');
  assert.match(una.velocidad, /, sin la falla del 26 dic$/);
  assert.match(con([{ dia: '2026-12-25', cuantos: 12 }, { dia: '2026-12-26', cuantos: 11 }]).largo, /23 son de una sola falla, 25 dic/);
  assert.match(con([{ dia: '2026-12-25', cuantos: 30 }, { dia: '2026-12-26', cuantos: 65 }]).breve, /95 de 2 fallas/);
  assert.match(con([{ dia: '2026-12-23', cuantos: 40 }, { dia: '2026-12-26', cuantos: 65 }]).breve, /105 de 2 fallas/);
});
