// Cómo se calcula el color de un tema cuando la persona elige el método y los pesos. Los resultados están hechos a mano.
// Sin navegador: node --test python/tests/js/tablero-nivel-pesos.test.mjs
import assert from 'node:assert/strict';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const { cuantosMandan, explicaNivel, loTapado, nivelTema } = await import(new URL('nivel-tema.js', JS));
const P2 = await import(new URL('preferencias.js', JS)), { conMetodo, conPeso, DE_SIEMPRE, esDeSiempre, original, revisa } = P2;

const R = 3, A = 2, V = 0;
const x = (id, rango, mas = {}) => ({ id, titulo: id, corto: id, rango, oficial: false, motivo: rango === null ? 'dato' : '', dice: '', corte: '', hora: null, quien: '', ...mas });
const SIN = { rango: null, chip: 'sin_dato', palabra: 'Sin dato' };
const color = (l, como) => nivelTema(l, SIN, como).rango;
const con = (metodo, pesos = {}) => ({ metodo, pesos });
const varios = (...rangos) => rangos.map((r, k) => x(`n${k}`, r));

test('sin elegir nada, manda el peor, y es lo mismo que elegir «peor» sin pesos', () => {
  const l = varios(V, V, V, R);
  assert.equal(color(l), 3);
  assert.deepEqual(nivelTema(l, SIN), nivelTema(l, SIN, con('peor')));
});

test('los tres métodos dan lo que sale a mano', () => {
  // promedio: (2+0+0+0)/4 = 0,5 → amarillo; (2+1)/2 = 1,5 → rojo; (1+0)/2 = 0,5 → amarillo; (2+0)/2 = 1 → ámbar
  for (const [rangos, peor, medio, promedio] of [[[R, V, V, V], 3, 0, 1], [[R, A], 3, 3, 3], [[A, V], 2, 2, 1], [[R, V], 3, 3, 2], [[R, A, V], 3, 2, 2], [[R, R, V], 3, 3, 2], [[V, V], 0, 0, 0], [[A, A, A, V], 2, 2, 2]]) { // el último: 3 ÷ 4 = 0,75, justo entre amarillo y ámbar
    assert.deepEqual(['peor', 'medio', 'promedio'].map((m) => color(varios(...rangos), con(m))), [peor, medio, promedio], rangos.join());
  }
});

test('una fracción mueve el promedio y el del medio, y no el peor', () => {
  const l = varios(R, V, V), p = { n1: 0.25, n2: 0.25 }; // 2 ÷ 1,5 = 1,33 → ámbar; el rojo lleva 1 de 1,5
  assert.deepEqual(['peor', 'medio', 'promedio'].map((m) => color(l, con(m, p))), [3, 3, 2]);
  assert.equal(color(varios(R, V), con('peor', { n0: 0.25 })), 3);
});

test('ningún método da un color peor que el peor de los que cuentan ni mejor que el mejor', () => {
  const W = [0.25, 0.5, 0.75, 1], C = [0, 1, 2, 3];
  for (const a of C) for (const b of C) for (const c of C) for (const w of W) for (const m of ['peor', 'medio', 'promedio']) {
    const r = color(varios(a, b, c), con(m, { n0: w }));
    assert.ok(r <= Math.max(a, b, c) && r >= Math.min(a, b, c), `${m} ${[a, b, c, w]} dio ${r}`);
  }
});

test('lo de una institución no se baja con el método ni con un peso de 0', () => {
  const l = [x('aviso', R, { oficial: true }), ...varios(V, V, V)];
  for (const m of ['peor', 'medio', 'promedio']) {
    const c = nivelTema(l, SIN, con(m, { aviso: 0 }));
    assert.deepEqual([c.rango, c.equipo, c.mandan.map((y) => y.id)], [3, false, ['aviso']], m);
  }
});

test('un rojo que no cuenta o queda promediado se dice, aunque el tema salga verde', () => {
  const quitado = nivelTema(varios(R, V), SIN, con('peor', { n0: 0 })), promediado = nivelTema(varios(R, R, V, V, V, V), SIN, con('promedio'));
  assert.deepEqual([quitado.palabra, loTapado(quitado)], ['Verde', '1 en rojo no se refleja']);
  assert.equal(loTapado(promediado), '2 en rojo no se reflejan');
  assert.equal(loTapado(nivelTema(varios(R, V), SIN)), '');
  const dice = JSON.stringify(explicaNivel('Tema', quitado, () => ''));
  assert.match(dice, /No cuentan: usted les puso 0.*N0 \(rojo\)/);
});

test('si se quita todo lo que tiene color, no se afirma nada', () => {
  assert.equal(nivelTema(varios(R), { rango: 0, chip: 'r0', palabra: 'Sin aviso' }, con('peor', { n0: 0 })).palabra, 'Sin color');
});

test('sin dato no es verde: no entra en el promedio, impide decir «Verde», y si falta más de la mitad del peso manda el peor', () => {
  assert.equal(color([x('a', R), x('b', null)], con('promedio')), 3); // 2 ÷ 1, no 2 ÷ 2
  assert.equal(nivelTema([x('a', V), x('b', null)], SIN, con('promedio')).palabra !== 'Verde', true);
  const c = nivelTema([x('a', R), x('b', V), x('c', null), x('d', null), x('e', null)], SIN, con('promedio'));
  assert.deepEqual([c.rango, c.uso], [3, 'peor']);
  assert.match(JSON.stringify(explicaNivel('Tema', c, () => '')), /Falta el dato de más de la mitad del peso/);
});

test('la cuenta del promedio se muestra entera y se puede rehacer', () => {
  const c = nivelTema(varios(R, A), SIN, con('promedio', { n1: 0.5 })), { lineas } = explicaNivel('Tema', c, () => '');
  assert.deepEqual(lineas.find(([q]) => q === 'La cuenta'), ['La cuenta', '(2 + 1 × 0,5) ÷ 1,5 ≈ 1,67']);
  assert.equal(cuantosMandan(c).cuantos, 'promedio 1,67');
});

test('lo elegido se guarda, se lee igual, y volver a lo de siempre no deja rastro', () => {
  const p = conPeso(conMetodo(DE_SIEMPRE, 'servicios', 'promedio'), 'servicios', 'agua', 0.5);
  assert.deepEqual(revisa(JSON.parse(JSON.stringify(p))).niveles, { servicios: { metodo: 'promedio', pesos: { agua: 0.5 } } });
  assert.equal(esDeSiempre(p), false);
  assert.ok(esDeSiempre(conMetodo(conPeso(p, 'servicios', 'agua', 1), 'servicios', 'peor')));
  assert.ok(esDeSiempre(original(p)));
});

test('un cálculo guardado que no se entiende vuelve al peor de todos y no se lleva los demás', () => {
  const bueno = { metodo: 'medio', pesos: {} };
  for (const malo of [{ metodo: 'constructor', pesos: {} }, { metodo: 'promedio', pesos: { agua: -1 } }, { metodo: 'promedio', pesos: { agua: '1' } }, { metodo: 'promedio' }, null, 7]) {
    assert.deepEqual(revisa({ ...DE_SIEMPRE, niveles: { servicios: malo, sanitario: bueno, otro: bueno } }).niveles, { sanitario: bueno }, JSON.stringify(malo));
  }
});

const { componentesDe } = await import(new URL('color-tema.js', JS));
test('una regla del equipo sobre el nivel de una institución: con peso 0 se va la regla y queda la institución', () => {
  const fila = { id: 'combustible', titulo: 'Energía', propio: true, chip: 'r3', texto: 'emergencia', lista: [], hora: null, peores: [], oficial: { chip: 'r2', texto: 'aviso', de: { institucion: 'Una' }, peores: [] } };
  const son = componentesDe({ filas: [fila], numeros: [], despues: [] });
  assert.deepEqual(son.map((c) => [c.rango, c.oficial]), [[3, false], [2, true]]);
  const c = nivelTema(son, SIN, con('peor', { combustible: 0 }));
  assert.deepEqual([c.rango, c.equipo, loTapado(c)], [2, false, '1 en rojo no se refleja']);
});

test('lo tapado se cuenta entero: el peor color y cuántos más', () => {
  assert.equal(loTapado(nivelTema(varios(R, A, A, A, V), SIN, con('peor', { n0: 0, n1: 0, n2: 0, n3: 0 }))), '1 en rojo y 3 más no se reflejan');
});

test('si la persona les puso 0 a todos, la explicación no dice que nadie fijó un corte', () => {
  const [[, dice]] = explicaNivel('Tema', nivelTema(varios(R, V), SIN, con('peor', { n0: 0, n1: 0 })), () => '', 0).lineas;
  assert.match(dice, /Usted les puso 0/);
  assert.doesNotMatch(dice, /Nadie fija/);
});

test('al borrar una fórmula se va su peso: la próxima toma su id y no lo hereda', () => {
  const { conFormula, sinFormula } = P2, F = { formula: 'contar', medida: 'agua-cortes', donde: [], op: 'min', limite: 1 };
  const { pref, id } = conFormula(DE_SIEMPRE, F), sin = sinFormula(conPeso(conPeso(pref, 'servicios', id, 0), 'servicios', 'agua', 0.5), id);
  assert.deepEqual(sin.niveles, { servicios: { metodo: 'peor', pesos: { agua: 0.5 } } });
  assert.deepEqual(sinFormula(conPeso(pref, 'servicios', id, 0), id).niveles, {});
});

test('con un dato sin llegar, el promedio dice que el color podría cambiar, también en rojo; con el peor de todos, solo que podría subir', () => {
  const c = (id, rango, mas) => ({ id, titulo: id, corto: id, rango, oficial: false, motivo: rango === null ? 'dato' : '', dice: '', corte: '', quien: '', ...mas }), base = { rango: null, chip: 'conteo', palabra: 'Sin color' };
  const dice = (l, como) => { const x = nivelTema(l, base, como); return [x.palabra, /podría [^.]*/.exec(explicaNivel('T', x, () => '', 0).lineas[0][1])?.[0] ?? '']; };
  const promedio = { metodo: 'promedio' };
  assert.deepEqual(dice([c('a', 3), c('b', null)], promedio), ['Rojo', 'podría cambiar']);
  assert.deepEqual(dice([c('a', 3), c('b', null)]), ['Rojo', '']);
  assert.deepEqual(dice([c('a', 2), c('b', null)]), ['Ámbar', 'podría ser más alto']);
  assert.deepEqual(dice([c('a', 3, { oficial: true }), c('x', 0), c('b', null)], promedio), ['Rojo', ''], 'el rojo de una institución no baja');
  assert.deepEqual([dice([c('a', 2, { parcial: true }), c('b', 0)]), dice([c('a', 3), c('b', 3), c('d', 2, { parcial: true })], promedio)], [['Ámbar', 'podría ser más alto'], ['Rojo', '']], 'uno que podría ser rojo no baja un promedio');
  assert.deepEqual(dice([c('a', 2), c('b', null)], { ...promedio, pesos: { b: 0 } }), ['Ámbar', ''], 'lo que pesa 0 no puede cambiarlo');
});

test('los precios de alimentos pesan juntos como un indicador: seis en rojo no tapan lo demás, y que falten los seis no cambia el método', () => {
  const precios = (rango, n = 6) => ['papa', 'precio-cebolla', 'precio-limon', 'precio-tomate', 'precio-zanahoria', 'precio-pollo'].slice(0, n).map((id) => x(id, rango)), resto = [x('agua', V), x('transporte', V), x('combustible', V)];
  // (2 + 0 + 0 + 0) ÷ 4 = 0,5 → amarillo; uno por uno sería 12 ÷ 9 = 1,33 → ámbar
  assert.equal(color([...resto, ...precios(R)], con('promedio')), 1);
  assert.equal(color([...resto, ...precios(R)], con('peor')), 3);
  const sin = nivelTema([x('agua', R), x('transporte', V), x('combustible', V), ...precios(null)], SIN, con('promedio'));
  assert.deepEqual([sin.uso, sin.rango], ['promedio', 1]); // 2 ÷ 3 = 0,67, más cerca de 0,5 que de 1
  // quitar cinco deja al sexto con el peso entero
  const uno = Object.fromEntries(precios(R).slice(1).map((p) => [p.id, 0]));
  assert.equal(color([...resto, ...precios(R)], con('promedio', uno)), 1);
  assert.equal(nivelTema([...resto, ...precios(R)], SIN, con('promedio', uno)).puntos, 0.5);
});

test('un empate exacto con pesos en sextos o en fracciones da el peor de los dos', () => {
  const precios = (rango) => ['papa', 'precio-cebolla', 'precio-limon', 'precio-tomate', 'precio-zanahoria', 'precio-pollo'].map((id) => x(id, rango));
  assert.equal(color([...precios(R), x('agua', V)], con('medio')), 3, 'seis sextos en rojo contra uno en verde');
  assert.equal(color([...precios(A), x('agua', V)], con('medio')), 2);
  // tres precios, cada uno con su peso entre tres: (2 × 1 + 1 × 0,5 + 0,5 × 0,25) ÷ 1,75 = 1,5
  assert.equal(color([x('papa', R), x('precio-cebolla', A), x('precio-limon', 1)], con('promedio', { 'precio-cebolla': 0.5, 'precio-limon': 0.25 })), 3);
  const mitad = nivelTema([...precios(null), x('agua', V)], SIN, con('promedio'));
  assert.equal(mitad.uso, 'promedio', 'falta justo la mitad, y no más de la mitad');
});

test('lo que no cuenta y además no tiene dato se dice', () => {
  const c = nivelTema([x('agua', null), x('luz', V)], SIN, con('peor', { agua: 0 }));
  assert.match(JSON.stringify(explicaNivel('Tema', c, () => '')), /usted les puso 0.*Agua \(sin dato\)/);
});

test('si se deja una parte de lo guardado porque no se entiende, se avisa', () => {
  const con1 = (mas) => P2.lee(() => ({ getItem: () => JSON.stringify({ ...DE_SIEMPRE, ...mas }) }));
  const bien = { servicios: { metodo: 'promedio', pesos: { agua: 0.5 } } };
  assert.equal(con1({ niveles: bien, anchos: { afuera: 50, mapa: 30, adentro: 20 } }).aviso, '');
  assert.equal(con1({ niveles: { ...bien, sanitario: { metodo: 'promedio', pesos: { dengue: 0.1 } } } }).aviso, P2.EN_PARTE);
  assert.deepEqual(con1({ niveles: { ...bien, sanitario: 7 } }).valor.niveles, bien, 'lo que se entiende queda');
  assert.equal(con1({ anchos: { afuera: 'x' } }).aviso, P2.EN_PARTE);
  assert.equal(con1({ niveles: { servicios: { metodo: 'peor', pesos: {} } } }).aviso, '', 'lo de siempre escrito entero no es una pérdida');
});

test('la cuenta escrita se puede rehacer también con los precios, que se reparten un peso', () => {
  const precios = [R, R, R, V, V, V].map((rango, k) => x(['papa', 'precio-cebolla', 'precio-limon', 'precio-tomate', 'precio-zanahoria', 'precio-pollo'][k], rango));
  const de = (como) => explicaNivel('Tema', nivelTema([...precios, x('agua', V)], SIN, como), () => '').lineas.find(([q]) => q === 'La cuenta')[1];
  assert.equal(de(con('promedio')), '((2 + 2 + 2 + 0 + 0 + 0) ÷ 6 + 0) ÷ 2 = 0,5');
});

test('un verde con un rojo tapado no dice que ningún indicador llega a su corte', () => {
  const c = nivelTema(varios(R, V, V, V, V), SIN, con('promedio', { n0: 0.25 })), dice = JSON.stringify(explicaNivel('Tema', c, () => ''));
  assert.equal(c.palabra, 'Verde');
  assert.doesNotMatch(dice, /Ningún indicador llega/);
  assert.match(dice, /hay indicadores en alerta/);
});

test('una fórmula nueva no hereda el peso 0 de otra que ya no está, y un método que no es texto no pasa', () => {
  const pesos = { f1: 0, agua: 0.5 };
  assert.deepEqual(revisa({ ...DE_SIEMPRE, niveles: { servicios: { metodo: 'medio', pesos } } }).niveles.servicios.pesos, { agua: 0.5 });
  assert.deepEqual(revisa({ ...DE_SIEMPRE, niveles: { servicios: { metodo: ['medio'], pesos: {} } } }).niveles, {});
});

test('rehacer la cuenta escrita da el mismo color, con cualquier peso de los precios', () => {
  const aMano = (texto) => Function(`return ${texto.split(/ [=≈] /)[0].replace(/,/g, '.').replace(/×/g, '*').replace(/÷/g, '/')}`)();
  const deColor = (p) => (p >= 1.5 - 1e-9 ? 3 : p >= 0.75 - 1e-9 ? 2 : p >= 0.25 - 1e-9 ? 1 : 0), W = [0.25, 0.5, 0.75, 1];
  for (const a of W) for (const b of W) for (const c of W) for (const otro of W) for (const r of [V, 1, A, R]) {
    const son = nivelTema([x('papa', V), x('precio-limon', R), x('precio-pollo', V), x('agua', r)], SIN, con('promedio', { papa: a, 'precio-limon': b, 'precio-pollo': c, agua: otro }));
    const cuenta = explicaNivel('Tema', son, () => '').lineas.find(([q]) => q === 'La cuenta')[1];
    assert.equal(deColor(aMano(cuenta)), son.rango, `${cuenta} y el tema va ${son.palabra}`);
  }
  // papa 0,25, limón 0,75 en rojo, pollo 1: (2 × 0,75) ÷ 2 = 0,75 → ámbar; con el divisor redondeado a 0,67 salía amarillo
  const c = nivelTema([x('papa', V), x('precio-limon', R), x('precio-pollo', V)], SIN, con('promedio', { papa: 0.25, 'precio-limon': 0.75 }));
  assert.equal(explicaNivel('Tema', c, () => '').lineas.find(([q]) => q === 'La cuenta')[1], '((2 × 0,75 + 0 × 0,25 + 0) ÷ 3) ÷ ((0,75 + 0,25 + 1) ÷ 3) = 0,75');
});

test('un peso que se deja porque su fórmula ya no está también se avisa', () => {
  const guardado = { ...DE_SIEMPRE, niveles: { servicios: { metodo: 'medio', pesos: { f1: 0 } } } };
  const leido = P2.lee(() => ({ getItem: () => JSON.stringify(guardado) }));
  assert.deepEqual([leido.valor.niveles.servicios.pesos, leido.aviso], [{}, P2.EN_PARTE]);
});

const { resumenMapa } = await import(new URL('temas-vista.js', JS));
test('la tira angosta del mapa dice cuántos departamentos tienen dato si no son todos', () => {
  const uno = { falta: false, activos: ['servicios'], finos: new Map(), deptos: new Map([['20', { temas: [], faltan: [], rojos: 0, tramo: 0, valor: 0 }]]) };
  assert.deepEqual(resumenMapa({ capas: { coinciden: uno } }).map((y) => y.texto).slice(0, 2), ['0 dep. en alerta', '1 de 25 dep. con dato']);
});

test('un indicador con regla del equipo y nivel de una institución se cuenta una vez y se explica en dos renglones', () => {
  const fila = { id: 'agua', titulo: 'Agua', propio: true, chip: 'r3', texto: 'cortes', lista: [], hora: null, peores: [], oficial: { chip: 'r1', texto: 'aviso', de: { institucion: 'Una' }, peores: [] } };
  const c = nivelTema(componentesDe({ filas: [fila], numeros: [], despues: [] }), SIN);
  assert.equal(cuantosMandan(c).cuantos, '1 de 1');
  const dice = explicaNivel('Tema', c, () => '');
  assert.equal(dice.titulo, 'Tema: rojo');
  assert.deepEqual(dice.lineas.map(([q]) => q).filter((q) => /Agua/.test(q)), ['Manda: Agua, criterio del Tablero', 'Agua, nivel de la institución']);
  const sin = explicaNivel('Tema', nivelTema(componentesDe({ filas: [fila], numeros: [], despues: [] }), SIN, con('peor', { agua: 0 })), () => '');
  assert.match(JSON.stringify(sin), /usted les puso 0.*Agua, criterio del Tablero \(rojo\)/);
});
