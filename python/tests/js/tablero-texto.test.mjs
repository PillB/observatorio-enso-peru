// «Cuánto texto» lleva cada número: qué se quita y qué no se puede quitar. Sin navegador: node --test python/tests/js/tablero-texto.test.mjs
import assert from 'node:assert/strict';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const { conTexto, textoDe, variacionDe } = await import(new URL('texto-nivel.js', JS));
const { tarjeta } = await import(new URL('temas-vista.js', JS));
const { mismaVista, deshace } = await import(new URL('deshacer.js', JS));
const { CAPAS } = await import(new URL('capas.js', JS));
const { conNivel } = await import(new URL('filas-explica.js', JS));
const { explicaCifra } = await import(new URL('niveles.js', JS));
const P = await import(new URL('preferencias.js', JS));

const AHORA = Date.parse('2027-01-04T12:10:00Z'), HOY = '2027-01-04T12:00:00Z';
const color = { rango: 3, chip: 'r3', palabra: 'Rojo', equipo: true, mandan: [], cuentan: [], tapados: [], parcial: false };
const dep = (n) => ({ color: 'ambar', en: { rojo: Array.from({ length: n }, (_, k) => `D${k}`), ambar: [], verde: [], nada: [] } });
const X = (mas) => ({ id: 'x', que: 'cortes de agua nuevos', certeza: 'ocurre', grande: '258', hay: true, viejo: false, extra: '', hora: HOY, quien: 'SUNASS', ...mas });
const de = (numeros, texto) => String(tarjeta({ id: 'servicios', titulo: 'Servicios', numeros, despues: [], mas: [], color }, AHORA, { texto })).replace(/<small class="tb-comparado">.*?<\/small>|<p class="tb-solo-sala.*?<\/p>/g, '').replace(/<span class="(visually-hidden|tb-lejos)">.*?<\/span>/g, '').replace(/<[^>]+>/g, ' ').replace(/&nbsp;|\u00a0/g, ' ').replace(/\s+/g, ' ');

test('en lo esencial quedan la cifra, su título y su variación en %, y nada más', () => {
  const x = X({ extra: '21 en curso hoy', velocidad: '−62 (−19 %) vs. sem. antes', aparte: { corto: 'sin dato de Piura', largo: '' } });
  const ve = [1, 2, 3].map((n) => de([x], n));
  for (const h of ve) assert.match(h, /258 cortes de agua nuevos .*−19 %.*vs\. sem\. antes/);
  assert.deepEqual(ve.map((h) => [/−62/.test(h), /07:00/.test(h), /en curso/.test(h)]), [[false, false, false], [true, true, false], [true, true, true]]);
});

test('con el texto de siempre los números son los mismos objetos: nada cambia para quien no toca el control', () => {
  const son = [X({ extra: 'algo' })];
  assert.equal(conTexto(son, 3, AHORA), son);
  assert.equal(de(son, 3), de(son, undefined));
});

test('lo que cambia qué quiere decir la cifra se dice siempre', () => {
  const casos = [
    [{ extra: 'al menos; 16 esta semana' }, /al menos/], [{ extra: 'desde 27 nov; ahora 12' }, /desde 27 nov/], [{ extra: 'prom.; ahora 4826' }, /prom\./], [{ extra: 'puede subir' }, /puede subir/],
    [{ extra: 'COEN, desde el 24/12' }, /desde el 24\/12/], [{ sinFalla: '−4 % sin 65 de una falla', velocidad: '−4 %' }, /sin 65 de una falla/],
    [{ formula: { medida: 'camas' }, extra: 'lo más alto: Loreto' }, /Loreto/], [{ deSemana: true, extra: '6–12 dic' }, /6–12 dic/],
    [{ hay: false, grande: 's/d', extra: 'No llegó su fuente' }, /s\/d.*No llegó su fuente/], [{ viejo: true, extra: 'acumulado', hora: '2026-12-17T02:00:00Z' }, /16 dic/],
    [{ semaforo: dep(9) }, /9 dep\. en rojo/], [{ certeza: 'aviso', deAhora: true }, /Proy\. hoy/],
    [{ extra: 'en 9 dep.; 13 imprevistos', aparte: { corto: 'sin dato de Piura (hay notas oficiales)' } }, /sin dato de Piura \(hay notas oficiales\)/], [{ aparte: { corto: 'sin UCI libre: Loreto' }, velocidad: '−439 (−10 %) vs. 2025' }, /−10 %\)? vs\. 2025 ?; sin UCI libre: Loreto/],
    [{ sinFalla: '−4 % sin 65 de una falla', aparte: { corto: 'sin dato de Tacna' } }, /una falla ?; sin dato de Tacna/],
    [{ extra: '4 en rojo, 2 en naranja, de 131; 1 dejó de medir estando así' }, /4 en rojo, 2 en naranja.*1 dejó de medir estando así/], [{ grande: '0', extra: 'ninguna de las que llegaron' }, /ninguna de las que llegaron/],
    [{ boletin: true, tramo: { hasta: '2026-12-26' }, acumulado: '1 nov–26 dic; parcial', deSemana: true, extra: '' }, /parcial/], [{ boletin: true, desdeNov: '1 nov–26 dic; parcial', acumulado: '1 nov–26 dic; parcial', deSemana: true, extra: '' }, /1 nov–26 dic; parcial/],
    [{ victimas: true, que: 'fallecidos, al menos', corto: 'fallecidos,', extra: '44 desaparecidos, al menos; COEN, desde el 24/12' }, /fallecidos,.*al menos.*desde el 24\/12/],
    [{ extra: '12 llegaron a rojo y 13, a naranja; desde 18 dic' }, /12 llegaron a rojo y 13, a naranja/], [{ extra: '12 rojo, 785 naranja; desde 18 dic' }, /12 rojo, 785 naranja/],
    [{ velocidad: 'subió 39 % vs. 2 sem. antes, al 12 dic', boletin: true, enSemana: '13–19 dic: van 21.620' }, /\+39 %.*vs\. 2 sem\. antes ?, al 12 dic/], [{ boletin: true, extra: '6–12 dic; subió 8 % (vs semana anterior)' }, /\+8 % \(vs semana anterior\)/],
    [{ extra: 'de 216; el SENAMHI cambió su tabla' }, /el SENAMHI cambió su tabla/], // una frase que nadie previó se queda
  ];
  for (const n of [1, 2, 3, 4]) for (const [mas, dice] of casos) assert.match(de([X(mas)], n), dice, `en el nivel ${n}: ${JSON.stringify(mas)}`);
});

test('lo que separa no queda suelto cuando no hay nada delante', () => {
  const agua = X({ personalizado: true, cambio: { delta: -19.4, unidad: ' %', frente: 'la semana anterior', subirEsPeor: true }, aparte: { corto: 'sin dato de Piura' } }), tarde = X({ tramo: { hasta: '2026-12-12' }, extra: '' });
  for (const n of [1, 2, 3, 4]) {
    assert.match(de([agua], n), /cortes de agua nuevos (?!;)\s*sin dato de Piura/, `nivel ${n}`);
    assert.match(de([tarde], n), /cortes de agua nuevos (?!·)\s*al 12 dic/, `nivel ${n}`);
  }
});

test('en un número elegido, el cambio va una vez: al lado de su flecha', () => {
  const x = X({ personalizado: true, velocidad: '−62 (−19 %) vs. sem. antes', cambio: { delta: -19.4, unidad: ' %', frente: 'la semana anterior', subirEsPeor: true } });
  for (const n of [1, 2]) assert.equal(de([x], n).match(/19(?:,4)? %/g).length, 1, `nivel ${n}`);
  assert.match(de([X({ ...x, cambio: null })], 1), /−19 % vs\. sem\. antes/, 'sin flecha, va en el texto');
});

test('en lo esencial y lo breve se va solo otro conteo, de quién es o de qué mes', () => {
  const son = ['de 131', 'en 7 dep.', '22 imprevistos', '15 cerrados hoy', '79 con aviso naranja o rojo hoy', 'ahora 4826', 'promedio; ahora 3', 'Contraloría, 30 días', 'de 192; octubre de 2026', 'a noviembre', 'acumulado'];
  for (const n of [1, 2]) assert.deepEqual(son.filter((extra) => !conTexto([X({ extra })], n, AHORA)[0].extra.replace(/^promedio$/, '')), son, `nivel ${n}`);
  assert.deepEqual(conTexto([X({ extra: '4 en rojo, 2 en naranja, de 131' })], 2, AHORA)[0].extra, '4 en rojo, 2 en naranja');
});

test('una enfermedad: solo su % en lo esencial, los fallecidos desde lo breve y la segunda comparación en lo completo', () => {
  const x = X({ boletin: true, variacion: { semana: 11.4, noviembre: 121, hasta: '2026-12-12' }, tramo: { hasta: '2026-12-12' }, acumulado: '6–12 dic', deSemana: true, semaforo: dep(9), fallecidos: { grande: '64', texto: 'fallecidos', anio: 'en la semana', hora: HOY } });
  const ve = [1, 2, 3].map((n) => de([x], n));
  assert.match(ve[0], /\+11 % vs\. sem\. antes al 12 dic/);
  assert.doesNotMatch(de([X({ boletin: true, acumulado: '110.000 desde nov', deSemana: true })], 1), /110\.000/, 'lo que suma es otra cifra');
  assert.equal(ve[0].match(/12 dic/g).length, 1, 'la fecha, una vez');
  assert.equal(ve[0].match(/9 dep\./g).length, 1, 'los departamentos en rojo, una vez: arriba o al pie');
  assert.deepEqual(ve.map((h) => [/64 fallecidos/.test(h), /\+121 %/.test(h)]), [[false, false], [true, false], [true, true]]);
});

test('la variación sale de lo que la cifra ya traía, y sin con qué comparar no se inventa', () => {
  const v = (mas) => variacionDe(X(mas), AHORA);
  assert.equal(v({ velocidad: 'subió 39 % en 2 sem al 12 dic' }), '+39 % en 2 sem al 12 dic');
  assert.equal(v({ velocidad: '+S/ 1,55 (+121 %) vs. 2025' }), '+121 % vs. 2025');
  assert.equal(v({ velocidad: 'bajó 7 % en 2 sem' }), '−7 % en 2 sem');
  assert.equal(v({ cambio: { delta: -14.9, unidad: ' puntos, de 39,8 % a 24,9 %,', frente: 'el mismo día de la semana anterior', subirEsPeor: false } }), '−14,9 puntos vs. mismo día, sem. antes');
  assert.equal(v({ velocidad: '0 (0 %) vs. sem. antes' }), '0 % vs. sem. antes');
  assert.equal(v({ cambio: { delta: 8, unidad: ' %', frente: 'la semana anterior', subirEsPeor: true } }), '+8 % vs. sem. antes');
  assert.equal(v({ cambio: { delta: -2, frente: 'ayer', subirEsPeor: true } }), '−2 vs. ayer');
  assert.equal(v({ cambio: { delta: 4, frente: 'ayer a otra hora', subirEsPeor: true } }), '', 'contra otra hora del día no se compara');
  assert.equal(v({}), '');
});

test('con detalle va el nombre completo, qué cuenta y la fuente, y nada dos veces', () => {
  const h = de([X({ corto: 'cortes nuevos', extra: '21 en curso hoy', largo: '22–28 dic; 21 en curso hoy; 21 en curso hoy. Es un mínimo.' })], 4);
  assert.match(h, /cortes nuevos.*Cortes de agua nuevos\. 22–28 dic.*Es un mínimo\. Fuente: SUNASS/);
  assert.equal(de([X({ boletin: true, extra: 'x', largo: 'puede subir; puede subir' })], 4).match(/uede subir/g).length, 1);
  assert.match(de([X({ hay: false, grande: 's/d', extra: 'No respondió', motivo: 'no respondió (se agotó el tiempo)' })], 4), /No respondió \(se agotó el tiempo\)/);
});

test('un renglón dice contra qué se compara en los cuatro niveles', () => {
  const x = X({ linea: 'Alimentos', grande: '+38 %', breve: 'en Lima vs. 4 sem. antes', que: 'alimentos que llegan al mercado mayorista de Lima', extra: 'frente a los mismos días de las 4 semanas anteriores', largo: '6949 toneladas; frente a los mismos días de las 4 semanas anteriores' });
  for (const n of [1, 2, 3, 4]) assert.match(de([x], n), n < 3 ? /en Lima vs\. 4 sem\. antes/ : /mercado mayorista de Lima frente a los mismos días/, `nivel ${n}`);
});

test('el dato de un renglón va en breve en los dos primeros niveles, y lo atrasado se sigue diciendo', () => {
  const x = X({ linea: 'Papa', breve: '+76 % en 4 sem', que: 'el kilo de papa', extra: 'por kilo en Lima' });
  assert.deepEqual([1, 2, 3].map((n) => /por kilo en Lima/.test(de([x], n))), [false, false, true]);
  assert.match(String(tarjeta({ id: 's', titulo: 'S', numeros: [{ ...x, tramo: { atraso: 3 } }], despues: [], mas: [], color }, AHORA, { texto: 1 })), /tb-atrasada/);
});

test('el nivel se guarda, uno que no existe es el de siempre, y «Deshacer» y «Volver a la vista original» lo devuelven', () => {
  const uno = P.conTextoDe(P.DE_SIEMPRE, 1);
  assert.deepEqual([P.seVeDeSiempre(uno), P.revisa(uno).texto, P.original(uno).texto], [false, 1, 3]);
  for (const malo of [0, 5, '2', null, undefined, 2.5]) assert.equal(P.revisa({ ...uno, texto: malo }).texto, 3);
  const otra = P.conMarcas(uno, true); // otra pestaña prendió las marcas después
  assert.ok(mismaVista(deshace(otra, [[P.DE_SIEMPRE, uno]]), P.conMarcas(P.DE_SIEMPRE, true)));
  assert.equal(textoDe(99).nivel, 3);
});

test('una explicación se acorta con «Esencial» sin callar quién lo dice, su fecha ni lo que falta, y nunca queda vacía', () => {
  const niveles = (l) => conNivel(l).map(([, , desde]) => desde);
  assert.deepEqual(niveles([['Qué dice', 'x'], ['¿Ya pasa?', 'x'], ['Por qué aparece', 'x'], ['Quién lo dice', 'x'], ['Sustento', 'x'], ['Sin dato', 'x']]), [1, 2, 3, 1, 1, 1]);
  assert.deepEqual(niveles([['Otras ciudades de Piura', 'x'], ['Otros plazos en Lima', 'x'], ['Fuente', 'x']]), [2, 2, 1]);
  assert.deepEqual(niveles([['Cómo leerlo', 'x'], ['Por qué aparece', 'x']]), [1, 3]);
  for (const no of ['Es un criterio del equipo, no un aviso oficial.', 'La suma la hace el equipo, no es un nivel oficial.', 'Lo armó usted. No es un aviso oficial.']) assert.deepEqual(niveles([['Cifra', '3'], ['Ojo', no], ['Ojo', 'x']]), [1, 1, 3], no);
  for (const capa of Object.keys(CAPAS)) assert.ok(niveles(explicaCifra(capa).lineas).includes(1), capa);
});
