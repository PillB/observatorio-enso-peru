// «Cuánto texto» lleva cada número: qué se quita y qué no se puede quitar. Sin navegador: node --test python/tests/js/tablero-texto.test.mjs
import assert from 'node:assert/strict';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const { conTexto, textoDe, variacionDe } = await import(new URL('texto-nivel.js', JS));
const { tarjeta } = await import(new URL('temas-vista.js', JS));
const { mismaVista, deshace } = await import(new URL('deshacer.js', JS));
const P = await import(new URL('preferencias.js', JS));

const AHORA = Date.parse('2027-01-04T12:10:00Z'), HOY = '2027-01-04T12:00:00Z';
const color = { rango: 3, chip: 'r3', palabra: 'Rojo', equipo: true, mandan: [], cuentan: [], tapados: [], parcial: false };
const dep = (n) => ({ color: 'ambar', en: { rojo: Array.from({ length: n }, (_, k) => `D${k}`), ambar: [], verde: [], nada: [] } });
const X = (mas) => ({ id: 'x', que: 'cortes de agua nuevos', certeza: 'ocurre', grande: '258', hay: true, viejo: false, extra: '', hora: HOY, quien: 'SUNASS', ...mas });
const de = (numeros, texto) => String(tarjeta({ id: 'servicios', titulo: 'Servicios', numeros, despues: [], mas: [], color }, AHORA, { texto })).replace(/<small class="tb-comparado">.*?<\/small>|<p class="tb-solo-sala.*?<\/p>/g, '').replace(/<span class="(visually-hidden|tb-lejos)">.*?<\/span>/g, '').replace(/<[^>]+>/g, ' ').replace(/&nbsp;|\u00a0/g, ' ').replace(/\s+/g, ' ');

test('en lo esencial quedan la cifra, su título y su variación en %, y nada más', () => {
  const x = X({ extra: '21 en curso hoy', velocidad: '−62 (−19 %) vs. sem. antes' });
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
    [{ aparte: { corto: 'sin dato de Piura (hay notas oficiales)', largo: '' } }, /sin dato de.*Piura/], [{ aparte: { corto: 'sin UCI libre: Loreto', largo: '' } }, /sin UCI libre: Loreto/],
  ];
  for (const n of [1, 2, 3, 4]) for (const [mas, dice] of casos) assert.match(de([X(mas)], n), dice, `en el nivel ${n}: ${JSON.stringify(mas)}`);
});

test('una enfermedad: solo su % en lo esencial, los fallecidos desde lo breve y la segunda comparación en lo completo', () => {
  const x = X({ boletin: true, variacion: { semana: 11.4, noviembre: 121, hasta: '2026-12-12' }, tramo: { hasta: '2026-12-12' }, acumulado: '6–12 dic', deSemana: true, semaforo: dep(9), fallecidos: { grande: '64', texto: 'fallecidos', anio: 'en la semana', hora: HOY } });
  const ve = [1, 2, 3].map((n) => de([x], n));
  assert.match(ve[0], /\+11 % en 1 sem al 12 dic/);
  assert.equal(ve[0].match(/12 dic/g).length, 1, 'la fecha, una vez');
  assert.equal(ve[0].match(/9 dep\./g).length, 1, 'los departamentos en rojo, una vez: arriba o al pie');
  assert.deepEqual(ve.map((h) => [/64 fallecidos/.test(h), /\+121 %/.test(h)]), [[false, false], [true, false], [true, true]]);
});

test('la variación sale de lo que la cifra ya traía, y sin con qué comparar no se inventa', () => {
  const v = (mas) => variacionDe(X(mas), AHORA);
  assert.equal(v({ velocidad: 'subió 39 % en 2 sem al 12 dic' }), '+39 % en 2 sem al 12 dic');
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
