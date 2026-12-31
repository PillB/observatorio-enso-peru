// «Lo que viene» en cinco temas: qué cuenta cada número, qué dice el mapa cada día y qué pasa si un pronóstico falta o llega a medias.
// Sin navegador: node --test python/tests/js/tablero-porvenir.test.mjs
import assert from 'node:assert/strict';
import test from 'node:test';

import { deLoQueViene } from './tablero_vista.mjs';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const { DEP_NAMES } = await import(new URL('../lib/departamentos.js', JS));
const { capaPrevista, delDepartamento, enOrdenDe, JUNTOS, leeLoQueViene, PREVISTAS, temasPrevistos } = await import(new URL('porvenir.js', JS));
const { detalleDepto, detallePrevisto, tiraPrevista } = await import(new URL('porvenir-vista.js', JS));
const { pantalla2 } = await import(new URL('pantalla2.js', JS));

const AHORA = Date.parse('2027-01-04T12:10:00Z'); // lunes 4, 07:10 en Lima
const dia = (k) => `2027-01-${String(4 + k).padStart(2, '0')}`;
const lluvia = (codigo, nombre, k, p, p50 = 0) => ({ fuente: 'ecmwf-ens', clase: 'modelo_externo', peligro: 'lluvia', dia: dia(k), ambito: { nivel: 'distrito', codigo, nombre }, nivel: null,
  probabilidades: [{ evento: 'lluvia24h>20mm', p, pVecindad: null }, { evento: 'lluvia24h>50mm', p: p50, pVecindad: null }] });
const modelo = (peligro) => (codigo, k, rango) => ({ fuente: peligro === 'movimiento_masa' ? 'senamhi-silvia' : 'senamhi-sonics', clase: 'modelo_oficial', peligro, dia: dia(k), ambito: { nivel: 'departamento', codigo, nombre: codigo }, nivel: { rango }, probabilidades: [] });
const rio = modelo('inundacion_fluvial'), masa = modelo('movimiento_masa');
const corrida = (fuente, cuando, estado = 'ok') => ({ fuente, corrida: cuando, estado });
const EXTERNO = { indicadores: [], fuentes: [] };
const doc = (pronosticos, mas = {}) => ({ generadoEn: '2027-01-04T12:00:00Z', corridas: [], expuestos: [], verificacion: [], pronosticos, ...mas });
const lee = (prospectiva, dengue = null) => leeLoQueViene({ externo: EXTERNO, interno: null, prospectiva }, dengue, AHORA);
const numero = (leido, id, mas) => temasPrevistos(leido, mas).flatMap((t) => t.numeros).find((x) => x.id === id);
const DENGUE = { periodo: { desde: '2027-01-03', hasta: '2027-01-30' }, entra: { total: 3, codigos: ['200101', '200102', '240101'] }, alto: { total: 9, codigos: ['200101', '150101', '150102', '150103'] } };

test('la ciudad que pasa de 60 % se cuenta una vez, y lo del quinto día no cuenta entre los días cercanos', () => {
  const l = lee(doc([lluvia('200401', 'Chulucanas', 0, 0.61), lluvia('200401', 'Chulucanas', 1, 0.9), lluvia('140101', 'Chiclayo', 3, 0.6), lluvia('130101', 'Trujillo', 3, 0.59), lluvia('240101', 'Tumbes', 4, 0.99)]));
  const x = numero(l, 'ciudades-lluvia');
  assert.equal(x.grande, '2', 'Chulucanas y Chiclayo; Trujillo no llega y lo de Tumbes es el día 4');
  assert.match(x.extra, /^de 3, con 3 de los 4 días hasta el jue 7; la más alta, Chulucanas: 90 % el mar 5$/);
});

test('el mapa toma la ciudad más probable del departamento, y al pedir un día solo ese', () => {
  const l = lee(doc([lluvia('200401', 'Chulucanas', 0, 0.61), lluvia('200101', 'Piura', 1, 0.8), lluvia('140101', 'Chiclayo', 1, 0.3)]));
  const juntos = capaPrevista('lluvia-viene', JUNTOS, l), hoy = capaPrevista('lluvia-viene', dia(0), l);
  assert.deepEqual(enOrdenDe(juntos).map((x) => [x.nombre, x.valor, x.donde]), [['Piura', 80, 'en Piura el mar 5'], ['Lambayeque', 30, 'en Chiclayo el mar 5']]);
  assert.deepEqual(enOrdenDe(hoy).map((x) => [x.nombre, x.donde]), [['Piura', 'en Chulucanas hoy']], 'Lambayeque no tiene dato de hoy: queda «sin dato» y no en cero');
  assert.equal(capaPrevista('lluvia-viene', '2027-02-01', l).pedido, JUNTOS, 'un día que la capa no trae no deja el mapa vacío');
});

test('los días 8 a 14 dan la probabilidad del día más alto y no la suma de la semana', () => {
  const l = lee(doc([lluvia('200401', 'Chulucanas', 1, 0.2), lluvia('200401', 'Chulucanas', 8, 0.4), lluvia('200401', 'Chulucanas', 10, 0.5)]));
  const [x] = enOrdenDe(capaPrevista('lluvia-viene', 'semana', l));
  assert.deepEqual([x.valor, x.donde], [50, 'en Chulucanas, en el día más probable']);
});

test('ríos y deslizamientos: el peor nivel de cada departamento y el primer día en que llega; en verde se dice, y sin dato no se cuenta', () => {
  const l = lee(doc([rio('20', 0, 1), rio('20', 1, 3), rio('20', 2, 3), rio('24', 0, 0), rio('24', 1, 0), rio('13', 5, 3), masa('20', 0, 2), masa('24', 0, 1)]));
  const rios = capaPrevista('rios-viene', JUNTOS, l);
  assert.deepEqual(enOrdenDe(rios).map((x) => [x.nombre, x.rango, x.donde]), [['Piura', 3, 'el mar 5']]);
  assert.equal(rios.deptos.get('24').rango, 0);
  assert.equal(rios.deptos.has('13'), false, 'su rojo es del día 5');
  const temas = temasPrevistos(l), n = numero(l, 'rios-rojo'), d = numero(l, 'deslizamientos');
  assert.deepEqual([n.grande, d.grande], ['1', '1']);
  assert.deepEqual([n.que, n.lejos, d.que], ['departamento con al menos un centro de salud o una vía junto a un río en rojo', 'departamento con ríos en rojo', 'departamento con deslizamientos en naranja o rojo'], 'uno va en singular');
  assert.match(n.extra, /^de 2, /);
  assert.deepEqual(['inundacion', 'huaicos'].map((id) => temas.find((t) => t.id === id).rango), [3, 2]);
});

test('lo expuesto se suma entre departamentos en un mismo día y nunca entre días', () => {
  const e = (codigo, k, cantidad, nivelMinimo = 3) => ({ que: 'establecimientos_salud', dia: dia(k), ambito: { nivel: 'departamento', codigo, nombre: codigo }, cantidad, total: 100, nivelMinimo });
  const l = lee(doc([rio('20', 1, 3)], { expuestos: [e('20', 0, 10), e('24', 0, 5), e('20', 1, 12), e('24', 1, 4), e('20', 1, 90, 2), e('20', -1, 80)] }));
  const x = numero(l, 'centros-salud');
  assert.deepEqual([x.grande, x.extra], ['16', 'el mar 5, el peor día'], '12 y 4; ni los 90 en naranja, ni los 80 de ayer');
  assert.equal(numero(l, 'km-vias').grande, '0', 'el modelo llegó y no lista ninguna vía: es cero');
  assert.equal(numero(lee(doc([masa('20', 0, 2)])), 'km-vias').grande, 's/d', 'sin el modelo de ríos no se sabe');
  assert.equal(numero(lee(doc([], { expuestos: [e('20', 0, 7, 2)] })), 'centros-salud').grande, '0', 'llegó, y ninguno está junto a un río en rojo');
});

test('el dengue: una lista vencida no se muestra, y el departamento sin distritos es cero y no «sin dato»', () => {
  const l = lee(doc([]), DENGUE), capa = capaPrevista('dengue-viene', JUNTOS, l);
  assert.deepEqual([numero(l, 'dengue-brotes').grande, numero(l, 'dengue-alto').grande], ['3', '3']);
  assert.match(numero(l, 'dengue-alto').que, /de los 4 distritos con más casos esperados están en Lima$/);
  assert.deepEqual(['20', '15', '08'].map((c) => capa.deptos.get(c).valor), [2, 0, 0]);
  const vencida = lee(doc([]), { ...DENGUE, periodo: { desde: '2026-12-01', hasta: '2027-01-03' } });
  assert.equal(numero(vencida, 'dengue-brotes').grande, 's/d');
  assert.equal(capaPrevista('dengue-viene', JUNTOS, vencida).falta, true);
});

test('camas casi llenas: solo donde además viene más dengue, y sin la lista de camas no se dice cero', () => {
  const l = lee(doc([]), DENGUE), camas = { falta: false, deptos: new Map([['20', { valor: 85, deHoy: true }], ['24', { valor: 84, deHoy: true }], ['15', { valor: 10, deHoy: true }], ['08', { valor: 100, deHoy: true }]]) };
  const x = numero(l, 'sin-holgura', { camas });
  assert.deepEqual([x.grande, x.extra], ['1', 'Piura · del 3 ene al 30 ene'], 'Tumbes no llega a 85 y en Cusco no se espera dengue');
  assert.equal(numero(l, 'sin-holgura').grande, 's/d');
});

test('camas y dengue: solo cuentan las de hoy y donde se espera dengue; lo que falta se dice', () => {
  const l = lee(doc([]), DENGUE), con = (...d) => { const x = numero(l, 'sin-holgura', { camas: { falta: false, deptos: new Map(d) } }); return [x.grande, x.extra]; };
  const cama = (valor, deHoy = true) => ({ valor, deHoy });
  assert.deepEqual(con(['20', cama(90, false)], ['08', cama(100)]), ['s/d', 'falta la ocupación de Piura, Lima y Tumbes'], 'ni la vencida de Piura ni la de Cusco sirven');
  assert.deepEqual(con(['20', cama(90)], ['24', cama(10)]), ['1', 'al menos: Piura · falta la ocupación de Lima · del 3 ene al 30 ene']);
  assert.deepEqual(con(['24', cama(10)]), ['0', 'de 1 con dato · falta la ocupación de Piura y Lima · del 3 ene al 30 ene']);
});

test('una cama de hace un mes no llega al cruce como si fuera de hoy', async () => {
  const { leeCapas } = await import(new URL('capas.js', JS));
  const cama = (codigo, estado) => ({ familia: 'camas-uviclin-libres', valor: 1, denominador: 10, estado, datosHasta: '2027-01-04T12:00:00Z', ambito: { codigo, nivel: 'departamento', nombre: codigo } });
  const { deptos } = leeCapas([{ id: 'salud', lista: [cama('20', 'atrasado'), cama('24', 'vigente'), { ...cama('08', 'vigente'), valor: 12 }] }]).uviclin;
  assert.equal(deptos.has('08'), false, 'doce libres de diez no es un dato: queda sin dato, y no en verde');
  assert.deepEqual([deptos.get('20').deHoy, deptos.get('24').deHoy, deptos.get('20').valor], [false, true, 90], 'el mapa la sigue mostrando con su fecha');
});

test('los números cercanos no toman el quinto día, y dicen qué días llegaron de verdad', () => {
  const km = (k, cantidad) => ({ que: 'km_vias', dia: dia(k), ambito: { nivel: 'departamento', codigo: '20', nombre: 'Piura' }, nivelMinimo: 3, cantidad });
  const l = lee(doc([rio('20', 0, 0), rio('20', 1, 0), rio('20', 2, 0), rio('20', 3, 0), rio('20', 4, 3)], { expuestos: [km(4, 25)] }));
  assert.deepEqual([numero(l, 'rios-rojo').grande, numero(l, 'km-vias').grande, numero(l, 'km-vias').extra], ['0', '0', 'hasta el jue 7; el vie 8 sube a 25'], 'los 25 km son del viernes: no entran en el número y se dice cuándo son');
  const solo = lee(doc([rio('20', 2, 3)], { expuestos: [km(2, 25)] }));
  assert.match(numero(solo, 'rios-rojo').extra, /, solo el mié 6$/, 'antes decía «hoy»');
  const huecos = lee(doc([rio('20', 0, 0), rio('20', 3, 0)]));
  assert.match(numero(huecos, 'rios-rojo').extra, /con 2 de los 4 días hasta el jue 7/);
  assert.equal(numero(lee(doc([rio('20', 5, 3)], { expuestos: [km(5, 9)] })), 'km-vias').grande, 's/d', 'sin ningún día cercano no hay cero');
});

test('con ríos en rojo y sin la lista de lo expuesto no se dice cero; sin ríos en rojo, sí', () => {
  const x = (nivel) => numero(lee(doc([rio('20', 0, nivel)])), 'km-vias');
  assert.deepEqual([x(3).grande, x(3).extra, x(1).grande], ['s/d', 'No llegó la lista de lo expuesto', '0']);
});

/** El mismo nivel en los 25 departamentos: es lo que publica el modelo cuando llega entero. */
const enTodos = (x) => Object.keys(DEP_NAMES).map((codigo) => ({ ...x, ambito: { nivel: 'departamento', codigo, nombre: codigo } }));

test('un pronóstico a medias no da verde: ni si faltan días, ni si faltan departamentos, ni si es viejo; lo que sí trae se queda', () => {
  const ve = (p, corridas = []) => { const l = lee(doc(p, { corridas })); return [temasPrevistos(l).find((t) => t.id === 'inundacion').rango, numero(l, 'rios-rojo').extra, capaPrevista('rios-viene', JUNTOS, l).deptos.get('20').dice]; };
  const con = (estado, cuando = '2027-01-04T05:00:00Z') => [corrida('senamhi-sonics', cuando, estado)], cero = enTodos(rio('20', 0, 0));
  const [luz, extra, mapa] = ve(cero, con('error'));
  assert.deepEqual([luz, mapa], [null, 'sin peligro en los días leídos']);
  assert.match(extra, /^de 25, solo hoy; solo en los días leídos/);
  assert.equal(ve(cero, con('atrasado', '2027-01-01T05:00:00Z'))[0], null);
  assert.equal(ve(cero.filter((x) => x.ambito.codigo !== '15'))[0], null, 'falta Lima');
  assert.equal(ve([rio('20', 0, 0)])[0], null, 'uno de 25 en verde no es el país en verde');
  assert.equal(ve([...cero, ...enTodos(rio('20', 2, 0))])[0], null, 'falta el día de en medio');
  const entero = [0, 1, 2, 3].flatMap((k) => enTodos(rio('20', k, 0)));
  assert.deepEqual([ve(entero, con('ok'))[0], ve(entero, con('ok'))[2]], [0, 'sin peligro previsto']);
  assert.equal(ve([rio('20', 0, 3)], con('error'))[0], 3, 'un rojo no necesita que llegue lo demás');
});

test('verde pide cada departamento y cada día que ese modelo publica: con una sola celda menos no hay luz, y en el mapa ese departamento va sin dato', async () => {
  const { tinta } = await import(new URL('mapa.js', JS));
  const dias = (hasta, de = rio) => Array.from({ length: hasta + 1 }, (_, k) => enTodos(de('20', k, 0))).flat();
  const ve = (filas, corridas = [corrida('senamhi-sonics', '2027-01-04T05:00:00Z')], tema = 'inundacion', capa = 'rios-viene') => {
    const l = lee(doc(filas, { corridas })), { deptos } = capaPrevista(capa, JUNTOS, l);
    return [temasPrevistos(l).find((t) => t.id === tema).rango, tinta(deptos.get('20')), tinta(deptos.get('24'))];
  };
  const sin = (codigo, k) => dias(3).filter((x) => !(x.ambito.codigo === codigo && x.dia === dia(k)));
  assert.deepEqual(ve(dias(3)), [0, 'tb-z0', 'tb-z0']);
  for (const k of [0, 1, 3]) assert.deepEqual(ve(sin('20', k)), [null, 'tb-zsd', 'tb-z0'], `falta Piura el día ${k}`);
  assert.deepEqual(ve(dias(0)), [null, 'tb-zsd', 'tb-zsd'], 'solo hoy, de un modelo que publica siete días');
  assert.deepEqual(ve(dias(3), []), [null, 'tb-zsd', 'tb-zsd'], 'sin la ficha de su corrida no se sabe de cuándo es');
  assert.deepEqual(ve([...sin('20', 0).filter((x) => x.ambito.codigo !== '24'), rio('24', 1, 2)]), [2, 'tb-zsd', 'tb-z2'], 'lo que sí llegó en naranja no se borra');
  const silvia = [corrida('senamhi-silvia', '2027-01-04T05:00:00Z')];
  assert.deepEqual(ve(dias(2, masa), silvia, 'huaicos', 'masa-viene'), [0, 'tb-z0', 'tb-z0'], 'el de deslizamientos solo publica tres días');
  assert.deepEqual(ve(dias(1, masa), silvia, 'huaicos', 'masa-viene'), [null, 'tb-zsd', 'tb-zsd']);
});

test('con un código que no existe en lugar de Piura, 25 filas no son los 25 departamentos: no hay verde', () => {
  const filas = [0, 1, 2, 3].flatMap((k) => enTodos(rio('20', k, 0))).map((x) => (x.ambito.codigo === '20' ? { ...x, ambito: { ...x.ambito, codigo: '99' } } : x));
  const l = lee(doc(filas, { corridas: [corrida('senamhi-sonics', '2027-01-04T05:00:00Z')] })), capa = capaPrevista('rios-viene', JUNTOS, l);
  assert.deepEqual([temasPrevistos(l).find((t) => t.id === 'inundacion').rango, capa.deptos.size, capa.deptos.has('99'), capa.deptos.has('20')], [null, 24, false, false]);
});

test('al pasar a una capa que no trae el día elegido, el título del mapa lo dice y dice qué días se ven', () => {
  const p = doc([lluvia('200101', 'Piura', 0, 0.7), lluvia('200101', 'Piura', 6, 0.7), masa('20', 0, 2), masa('20', 1, 3)]), docs = { externo: EXTERNO, interno: null, prospectiva: p };
  const nota = (capa, pedido) => />Mapa<[^]*?<span class="tb-nota tb-clave">([^<]*)</.exec(String(pantalla2(deLoQueViene(docs, AHORA, { capa, dia: pedido, dengue: DENGUE }), AHORA)))[1];
  assert.equal(nota('masa-viene', dia(6)), 'Deslizamientos, hasta el mar 5; sin dato del dom 10');
  assert.equal(nota('masa-viene', 'semana'), 'Deslizamientos, hasta el mar 5; sin dato del 12–18 ene');
  assert.deepEqual([nota('lluvia-viene', dia(6)), nota('masa-viene', JUNTOS), nota('masa-viene', dia(1))], ['Lluvia fuerte', 'Deslizamientos', 'Deslizamientos'], 'si lo trae, el botón ya lo dice');
  assert.equal(nota('dengue-viene', dia(6)), 'Dengue', 'el dengue no va por día: lleva su periodo');
  assert.ok(tiraPrevista(capaPrevista('masa-viene', dia(6), lee(p))).some(([, t]) => t === 'sin dato del dom 10'), 'plegado también');
});

test('en un día tranquilo o sin pronóstico, el mapa conserva la entrada a «Riesgo y capacidad por zona»', () => {
  const ve = (p, capa) => String(pantalla2(deLoQueViene({ externo: EXTERNO, interno: null, prospectiva: p }, AHORA, { capa }), AHORA));
  const casos = { 'lluvia en 0 %': [doc([lluvia('200101', 'Piura', 0, 0)]), 'lluvia-viene'], 'sin lluvia': [doc([]), 'lluvia-viene'], 'ríos en verde': [doc(enTodos(rio('20', 0, 0))), 'rios-viene'], 'nada': [null, 'masa-viene'], 'con peligro': [doc([rio('20', 0, 3)]), 'rios-viene'] };
  for (const [que, [p, capa]] of Object.entries(casos)) assert.equal(ve(p, capa).match(/data-zonas/g)?.length, 1, que);
});

test('si una capa no trae ningún día, el título del mapa dice que falta', () => {
  const nota = (p, capa) => />Mapa<[^]*?<span class="tb-nota tb-clave">([^<]*)</.exec(String(pantalla2(deLoQueViene({ externo: EXTERNO, interno: null, prospectiva: p }, AHORA, { capa, dia: dia(1) }), AHORA)))[1];
  assert.equal(nota(doc([rio('20', 1, 3)]), 'masa-viene'), 'Deslizamientos, sin dato');
  assert.equal(nota(doc([]), 'dengue-viene'), 'Dengue, sin dato');
});

test('los días que se esperan de cada modelo son los que lee el recolector', async () => {
  const { readFile } = await import('node:fs/promises');
  const py = await readFile(new URL('../../enso/tablero/pro_senamhi.py', import.meta.url), 'utf8'), [, sonics, silvia] = /DIAS_SONICS, DIAS_SILVIA = (\d+), (\d+)/.exec(py);
  assert.deepEqual([PREVISTAS['rios-viene'].publica, PREVISTAS['masa-viene'].publica], [Number(sonics), Number(silvia)]);
});

test('una fila en naranja no prueba que llegó la lista de lo que está en rojo', () => {
  const e = (codigo, que, cantidad, nivelMinimo) => ({ que, dia: dia(0), ambito: { nivel: 'departamento', codigo, nombre: codigo }, cantidad, total: 100, nivelMinimo });
  const l = lee(doc([rio('20', 0, 3), rio('24', 0, 3)], { expuestos: [e('20', 'establecimientos_salud', 10, 3), e('24', 'km_vias', 4, 2)] }));
  assert.deepEqual(['centros-salud', 'km-vias'].map((id) => [numero(l, id).grande, numero(l, id).extra]), [['10', 'al menos, hoy; falta la lista de Tumbes'], ['s/d', 'No llegó la lista de lo expuesto']]);
});

test('una probabilidad imposible no se muestra ni se cuenta: s/d con su motivo, y la ciudad que sí llegó bien se queda', () => {
  for (const p of [1.2, 6, -1, 'abc', NaN, null]) {
    const x = numero(lee(doc([lluvia('200101', 'Piura', 0, p, p)])), 'ciudades-lluvia');
    assert.deepEqual([x.grande, x.extra], ['s/d', 'Su pronóstico llegó con cifras imposibles'], String(p));
    assert.match(numero(lee(doc([lluvia('200101', 'Piura', 0, p, p), lluvia('140101', 'Chiclayo', 0, 0.7)])), 'ciudades-lluvia').extra, /^de 1, solo hoy; la más alta, Chiclayo: 70 % hoy$/);
  }
  assert.equal(numero(lee(doc([])), 'ciudades-lluvia').extra, 'No llegó su pronóstico');
});

test('un código que no es de ningún departamento no entra al mapa, ni a la lista, ni a la cuenta', () => {
  const l = lee(doc([rio('99', 0, 3), rio('20', 0, 1), lluvia('990101', 'Fantasma', 0, 0.99), lluvia('200101', 'Piura', 0, 0.3)]));
  assert.deepEqual(['rios-viene', 'lluvia-viene'].map((id) => enOrdenDe(capaPrevista(id, JUNTOS, l)).map((x) => x.nombre)), [['Piura'], ['Piura']]);
  assert.deepEqual([numero(l, 'rios-rojo').grande, numero(l, 'ciudades-lluvia').grande], ['0', '0']);
});

test('la luz del tema es la del peor nivel previsto, y «Sin peligro» solo si todo lo es', () => {
  const luzDe = (id, ...p) => temasPrevistos(lee(doc([...[0, 1, 2, 3].flatMap((k) => enTodos({ ...p[0], dia: dia(k) })), ...p.slice(1)], { corridas: ['senamhi-sonics', 'senamhi-silvia'].map((f) => corrida(f, '2027-01-04T05:00:00Z')) }))).find((t) => t.id === id).rango;
  assert.deepEqual([rio('20', 0, 2), rio('20', 0, 1), rio('20', 0, 0)].map((x) => luzDe('inundacion', x)), [2, 1, 0]);
  assert.equal(luzDe('huaicos', masa('20', 0, 1)), 1, 'el número cuenta desde naranja, la luz no');
  assert.match(numero(lee(doc([rio('20', 0, 2), rio('24', 0, 1)])), 'rios-rojo').extra, /; 1 en naranja$/, 'la tarjeta dice de dónde sale su luz');
  assert.equal(luzDe('inundacion', rio('20', 0, 0), lluvia('200401', 'Chulucanas', 0, 0.94)), null, 'ríos en verde y lluvia probable: no es «Sin peligro»');
  assert.equal(luzDe('inundacion', rio('20', 0, 0), lluvia('200401', 'Chulucanas', 0, 0.1)), 0);
});

/** Una ciudad con la probabilidad corregida, como la manda el robot: al lado va la que dio el modelo. */
const corregido = (codigo, nombre, k, p, pModelo) => { const x = lluvia(codigo, nombre, k, p); x.probabilidades[0].pModelo = pModelo; return x; };

test('con la lluvia corregida se cuenta desde 40 % y el nombre lo dice: con el corte de 60 % sería siempre cero', () => {
  const x = numero(lee(doc([corregido('140101', 'Chiclayo', 0, 0.49, 0.94), corregido('200101', 'Piura', 0, 0.4, 0.81), corregido('240101', 'Tumbes', 0, 0.39, 0.8)])), 'ciudades-lluvia');
  assert.deepEqual([x.grande, x.que], ['2', 'ciudades con 40 % o más de lluvia fuerte']);
  assert.equal(numero(lee(doc([lluvia('140101', 'Chiclayo', 0, 0.49)])), 'ciudades-lluvia').que, 'ciudades con lluvia fuerte probable', 'sin corregir, como antes');
});

test('con la lluvia corregida, lo que el modelo daba como probable tampoco deja el tema en verde', () => {
  const verde = [0, 1, 2, 3].flatMap((k) => enTodos({ ...rio('20', 0, 0), dia: dia(k) }));
  const luzDe = (p, pModelo) => temasPrevistos(lee(doc([...verde, corregido('200401', 'Chulucanas', 0, p, pModelo)], { corridas: [corrida('senamhi-sonics', '2027-01-04T05:00:00Z')] }))).find((t) => t.id === 'inundacion').rango;
  assert.deepEqual([luzDe(0.26, 0.6), luzDe(0.2, 0.52), luzDe(0.1, 0.3)], [null, null, 0]);
});

test('la ventana explica el número corregido y no dice que son pronósticos de 51', () => {
  const texto = (x) => { const l = lee(doc([x])), t = temasPrevistos(l).find((y) => y.id === 'inundacion'); return String(detallePrevisto(t, l)); };
  assert.match(texto(corregido('140101', 'Chiclayo', 0, 0.49, 0.94)), /sale corregida con lo que midieron los pluviómetros/);
  assert.doesNotMatch(texto(corregido('140101', 'Chiclayo', 0, 0.49, 0.94)), /48 de los 51/);
  assert.match(texto(lluvia('140101', 'Chiclayo', 0, 0.94)), /48 de los 51/);
});

test('cada día en rojo necesita su lista: si falta alguna, no se dice cero y lo demás es «al menos»', () => {
  const e = (k, cantidad, nivelMinimo = 3) => ({ que: 'km_vias', dia: dia(k), ambito: { nivel: 'departamento', codigo: '20', nombre: '20' }, cantidad, total: 100, nivelMinimo });
  const x = (expuestos, ...rios) => { const y = numero(lee(doc(rios, { expuestos })), 'km-vias'); return [y.grande, y.extra]; };
  assert.deepEqual(x([e(0, 5, 2)], rio('20', 0, 2), rio('20', 1, 3)), ['s/d', 'No llegó la lista de lo expuesto']);
  assert.deepEqual(x([e(0, 5)], rio('20', 0, 3), rio('20', 1, 3)), ['5', 'al menos, hoy; falta la lista del mar 5']);
  assert.deepEqual(x([e(1, 5)], rio('20', 0, 3), rio('20', 1, 3)), ['5', 'al menos, el mar 5; falta la lista de hoy']);
  assert.deepEqual(x([e(0, 5), e(1, 7)], rio('20', 0, 3), rio('20', 1, 3)), ['7', 'el mar 5, el peor día']);
});

test('la lista se busca por departamento y día: con uno en rojo sin ninguna fila, es «al menos» y lo que daría cero es s/d', () => {
  const e = (codigo, que, cantidad, k = 0) => ({ que, dia: dia(k), ambito: { nivel: 'departamento', codigo, nombre: codigo }, cantidad, total: 100, nivelMinimo: 3 });
  const x = (expuestos, ...rios) => ['km-vias', 'centros-salud'].map((id) => { const y = numero(lee(doc(rios, { expuestos })), id); return [y.grande, y.extra]; });
  const dos = [rio('13', 0, 3), rio('14', 0, 3)];
  assert.deepEqual(x([e('13', 'km_vias', 12)], ...dos), [['12', 'al menos, hoy; falta la lista de Lambayeque'], ['s/d', 'No llegó la lista de lo expuesto']]);
  assert.deepEqual(x([e('13', 'km_vias', 12), e('14', 'km_vias', 3)], ...dos), [['15', 'hoy, el peor día'], ['0', 'solo hoy']], 'con alguna fila su lista llegó, y lo que no figura es cero');
  assert.equal(x([e('13', 'km_vias', 12)], dos[0], rio('14', 0, 2))[1][0], '0', 'en naranja no hace falta');
});

test('los tres números del dengue dicen su periodo, de cerca y en la sala: no son de estos cuatro días', () => {
  const lejano = { ...DENGUE, periodo: { desde: '2027-01-10', hasta: '2027-02-06' } };
  const camas = { deptos: new Map([['20', { valor: 90, deHoy: true }]]) };
  for (const con of [camas, { deptos: new Map(['20', '24', '15'].map((c) => [c, { valor: 10, deHoy: true }])) }]) {
    const l = lee(doc([]), lejano), son = temasPrevistos(l, { camas: con }).flatMap((t) => t.numeros).filter((x) => x.capa === 'dengue-viene');
    assert.equal(son.length, 3);
    for (const x of son) { assert.match(x.extra, /del 10 ene al 6 feb/, x.id); assert.match(x.sala, /10 ene–6 feb/, x.id); }
  }
});

test('en la sala, lo expuesto con un día sin su lista también dice «al menos»', () => {
  const e = { que: 'km_vias', dia: dia(0), ambito: { nivel: 'departamento', codigo: '20', nombre: '20' }, cantidad: 5, total: 100, nivelMinimo: 3 };
  assert.match(numero(lee(doc([rio('20', 0, 3), rio('20', 1, 3)], { expuestos: [e] })), 'km-vias').sala, /al menos/);
});

test('si lo único que llegó es del quinto día, el mapa muestra ese día y la tarjeta lo dice: no es «no llegó»', () => {
  const l = lee(doc([rio('20', 5, 3)])), capa = capaPrevista('rios-viene', JUNTOS, l), x = numero(l, 'rios-rojo');
  assert.deepEqual([capa.falta, capa.pedido, capa.periodo, enOrdenDe(capa).map((d) => d.nombre)], [false, dia(5), 'Solo el sáb 9', ['Piura']]);
  assert.deepEqual([x.grande, x.extra], ['s/d', 'Solo llegó desde el sáb 9']);
  const dos = capaPrevista('rios-viene', JUNTOS, lee(doc([rio('20', 5, 3), rio('24', 6, 2)])));
  assert.deepEqual([dos.dias.map(([, t]) => t), dos.pedido], [['sáb 9', 'dom 10'], dia(5)], 'sin botón «Hasta el…»: no hay días cercanos que juntar');
  assert.equal(capaPrevista('rios-viene', JUNTOS, lee(doc([rio('20', 2, 3)]))).periodo, 'Solo el mié 6', 'con un solo día, el mapa dice cuál');
  assert.equal(numero(lee(doc([])), 'rios-rojo').extra, 'No llegó su pronóstico');
});

test('un modelo que llegó a medias, atrasado o viejo lo dice junto a su número y bajo el mapa', () => {
  const con = (estado, cuando) => lee(doc([rio('20', 0, 3), rio('20', 1, 3)], { corridas: [corrida('senamhi-sonics', cuando, estado)] }));
  const dice = (l) => numero(l, 'rios-rojo').extra.split(' · ')[1];
  assert.deepEqual([dice(con('ok', '2027-01-04T00:00:00Z')), dice(con('error', '2027-01-04T00:00:00Z')), dice(con('atrasado', '2027-01-03T12:00:00Z')), dice(con('ok', '2027-01-02T12:00:00Z'))],
    [undefined, 'faltan días del modelo', 'modelo atrasado, del 3 ene', 'modelo del 2 ene']);
  const docs = { externo: EXTERNO, interno: null, prospectiva: doc([rio('20', 0, 3)], { corridas: [corrida('senamhi-sonics', '2027-01-04T00:00:00Z', 'error')] }) };
  assert.match(String(pantalla2(deLoQueViene(docs, AHORA, { capa: 'rios-viene' }), AHORA)), /tb-mapa-pie[^]*faltan días del modelo/);
});

test('sin ningún pronóstico, cada número y cada capa dicen «sin dato» y nada queda en cero ni en blanco', () => {
  for (const p of [null, doc([])]) {
    const l = lee(p), numeros = temasPrevistos(l).flatMap((t) => t.numeros);
    assert.ok(numeros.length >= 6 && numeros.every((x) => x.grande === 's/d' && !x.hay));
    for (const id of Object.keys(PREVISTAS)) {
      const h = String(pantalla2(deLoQueViene({ externo: EXTERNO, interno: null, prospectiva: p }, AHORA, { capa: id }), AHORA));
      assert.match(h, /Sin dato: no llegó este pronóstico/, id);
    }
    assert.deepEqual(delDepartamento('20', l).capas.map((x) => x.v), [null, null, null, null]);
    for (const t of temasPrevistos(l)) assert.doesNotMatch(String(detallePrevisto(t, l)), /undefined|NaN|null/);
  }
});

test('los números señalan una capa que existe, y el que se tocó queda marcado', () => {
  for (const t of temasPrevistos(lee(doc([])))) for (const x of t.numeros) assert.ok(x.capa in PREVISTAS, x.id);
  const docs = { externo: EXTERNO, interno: null, prospectiva: doc([masa('20', 0, 3)]) }, h = String(pantalla2(deLoQueViene(docs, AHORA, { capa: 'masa-viene' }), AHORA));
  assert.match(h, /data-previsto="masa-viene" aria-pressed="true"><b>1<\/b>/);
});

test('una emergencia de suministro sale antes de empezar a regir, y no después', () => {
  const fila = (nombre, familia = 'emergencia-suministro') => [{ lista: [{ familia, estado: 'vigente', nombre }] }], l = lee(doc([]));
  const mas = (nombre) => temasPrevistos(l, { filas: fila(nombre) }).find((t) => t.id === 'servicios').mas;
  assert.deepEqual(mas('Suministro de electricidad en emergencia, 034 (rige del 05/01/2027 al 31/05/2027)'), [{ titulo: 'Suministro de electricidad en emergencia', texto: 'desde el 5 ene' }]);
  assert.deepEqual(mas('Suministro de electricidad en emergencia, 034 (rige del 04/01/2027 al 31/05/2027)'), []);
  assert.equal(temasPrevistos(l, { filas: fila('Suministro de electricidad en emergencia, 034 (rige del 05/01/2027 al 31/05/2027)', 'emergencia-anunciada') }).find((t) => t.id === 'servicios').mas.length, 1);
});

test('la ventana de un departamento dice también el día elegido en el mapa, y las capas que no traen ese día callan', () => {
  const l = lee(doc([rio('20', 0, 0), rio('20', 5, 3), masa('20', 0, 1)])), dice = (dia_) => String(detalleDepto('20', delDepartamento('20', l, dia_), null, () => '')).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
  assert.match(dice(dia(5)), /Sin dato Crecida de ríos sin peligro en los días leídos [^ ]+ 9, elegido en el mapa: Rojo el sáb 9/);
  assert.equal(dice(dia(5)).match(/elegido en el mapa/g).length, 1, 'deslizamientos no trae el sábado');
  assert.doesNotMatch(dice(JUNTOS), /elegido/);
});

test('con la semana elegida, una capa que solo trae un día lejano no lo da por el elegido', () => {
  const l = lee(doc([lluvia('200401', 'Chulucanas', 1, 0.2), lluvia('200401', 'Chulucanas', 8, 0.4), rio('20', 5, 3)])), h = String(detalleDepto('20', delDepartamento('20', l, 'semana'), null, () => ''));
  assert.doesNotMatch(h, /undefined|NaN/);
  assert.equal(h.match(/elegido en el mapa/g).length, 1, 'solo la lluvia trae los días 8 a 14');
});

test('plegado, el mapa previsto dice que faltan días del modelo y nunca queda vacío', () => {
  const a_medias = (rango) => capaPrevista('rios-viene', JUNTOS, lee(doc([rio('20', 0, rango)], { corridas: [corrida('senamhi-sonics', '2027-01-04T06:00:00Z', 'error')] })));
  assert.ok(a_medias(0).tarde, 'la prueba necesita un modelo a medias');
  assert.deepEqual(tiraPrevista(a_medias(0)), [['0', 'departamentos con crecida de ríos en lo que llegó'], ['Ojo', a_medias(0).tarde]]);
  assert.deepEqual(tiraPrevista(a_medias(3)).map(([x]) => x), ['Piura', 'Ojo']);
});
