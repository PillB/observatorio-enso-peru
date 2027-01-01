// «Cuánto tarda en volver»: cada vara mide los meses que trae su renglón, dice desde cuándo se cuentan, y la que nadie volvió a mirar no termina como la que volvió. Las cifras son inventadas.
import test from 'node:test';
import assert from 'node:assert/strict';

const de = (m) => import(new URL(`../../../public/assets/js/tablero/cadenas/${m}.js`, import.meta.url));
const [{ cuanto, loQueSigue, losAnos, pagina, prepara, titular }, { QUIETO }] = await Promise.all(['vuelta', 'dura'].map(de));
const HOY = '2027-01-01', fuentes = [{ quien: 'Un servicio, Cuadro 3, en Un diario', fecha: '2026-07-05', url: 'https://example.org/a', cita: 'x' }];
const renglon = (id, que, estado, meses, mas = {}) => ({ id, que, dice: `Bajó 9 % (${id}).`, estado, ...(meses ? { meses, desde: 'golpe' } : {}), evento: '2017', lugar: 'Perú', fuentes, ...mas });
const L = [
  renglon('a', 'La cosecha de algo', 'volvio', 12), renglon('b', 'Las ventas', 'volvio', 30), renglon('c', 'El empleo', 'sigue', 24, { desde: 'empieza', evento: 'Un El Niño fuerte' }),
  renglon('d', 'Los fletes', 'sigue', 36, { lugar: 'El norte' }), renglon('e', 'El espacio del canal', 'no-vuelve'),
];
const pieza = (renglones = L, mas = {}) => ({ vuelta: [{ firma: 'x', vence: { fecha: '2027-04-30', que: 'x' }, renglones, ...mas }] }), hace = (l) => prepara(pieza(l), HOY);
const limpio = (x) => String(x).replace(/<[^>]+>/g, '').replace(/ \(se abre en otra pestaña\)/g, '').replace(/[\s\u00a0]+/g, ' ').trim();
const ver = ({ l = L, ancha = true, quieto = false, dura = {} } = {}) => String(pagina({ vuelta: hace(l), dura: { ...QUIETO, ...dura } }, { ancha, quieto }));
/** Cada renglón: hasta dónde llega su vara, cómo termina y lo que lleva escrito en el dibujo. */
const varas = (h) => [...h.matchAll(/<li class="vue-fila">[\s\S]*?<h4>([^<]*)<\/h4>[\s\S]*?(<svg class="vue-vara"[\s\S]*?)<p class="vue-dice">/g)].map(([, que, svg]) => [que, svg.includes('vue-de-largo') ? null : Number(svg.match(/<rect class="vue-mal" x="0"[^>]* width="([\d.]+)%"/)[1]), svg.includes('vue-volvio') ? 'volvió' : svg.includes('fill-opacity') ? 'se deshace' : 'de largo', [...svg.matchAll(/<text[^>]*>([^<]*)</g)].map(([, t]) => t)]);

test('cada vara mide sus meses con la misma regla, dice desde cuándo se cuentan y cómo terminó', () => {
  assert.equal(losAnos(hace()), 4); // un año de más: ahí va lo que dice la vara de tres
  assert.deepEqual(varas(ver()), [
    ['La cosecha de algo', 25, 'volvió', ['desde el golpe', 'volvió en un año']], ['Las ventas', 62.5, 'volvió', ['desde el golpe', 'volvió en 30 meses']],
    ['El empleo', 50, 'se deshace', ['desde que El Niño empieza', 'a los dos años seguía así']], ['Los fletes', 75, 'se deshace', ['desde el golpe', 'a los tres años seguía así']], ['El espacio del canal', null, 'de largo', ['no vuelve']]]);
  assert.deepEqual([...ver().match(/vue-eje[\s\S]*?<\/svg>/)[0].matchAll(/x="([\d.]+)%"[^>]*>([^<]*)</g)].map(([, x, t]) => [Number(x), t]), [[25, '1 año'], [50, '2 años'], [75, '3 años']]);
  assert.doesNotMatch(ver().match(/vue-eje[\s\S]*?<\/svg>/)[0], /20\d\d/); // sin fechas: no es un pronóstico
  assert.deepEqual([12, 24, 30, 72].map(cuanto), ['un año', 'dos años', '30 meses', '72 meses']);
});

test('lo que volvió dos veces, una pronto y otra tarde, va seguido, cada vez con su año; lo demás queda en su orden', () => {
  const l = [renglon('x', 'La pesca, casi toda para harina', 'volvio', 12, { evento: '2023' }), renglon('y', 'La fruta', 'volvio', 12), renglon('z', 'La miel', 'volvio', 12), renglon('w', 'La pesca para harina', 'volvio', 48, { evento: '2014 a 2017' }), renglon('v', 'La pesca', 'sigue', 12), renglon('u', 'La sal', 'sigue', 12), renglon('t', 'La cal', 'no-vuelve')];
  assert.equal(hace(l).l.map((r) => r.id).join(''), 'yzxwuvt'); assert.deepEqual(varas(ver({ l })).slice(2, 4).map(([que, ancho]) => [que, ancho]), [['La pesca, casi toda para harina', 20], ['La pesca para harina', 80]]);
  assert.match(ver({ l }), /La pesca, casi toda para harina<\/h4><small>2023<[\s\S]*La pesca para harina<\/h4><small>2014 a 2017</);
});

test('lo que volvió dice que son toneladas, si todo lo son: no dice que volviera el trabajo', () => {
  const titulos = (l) => [...ver({ l }).matchAll(/<h3>([^<]*)</g)].map(([, t]) => t), t = (x) => ({ ...x, dice: 'Bajó a 3 toneladas.' });
  assert.deepEqual([titulos([t(L[0]), t(L[1]), t(L[2])]), titulos([t(L[0]), L[1]])], [['Volvió, en toneladas', 'Seguía así la última vez que se miró'], ['Volvió']]);
});

test('en un teléfono, y para quien escucha, lo que dice la vara va en palabras', () => {
  const dicho = (h, clase) => [...h.matchAll(new RegExp(`<span class="${clase}">([^<]*)<`, 'g'))].map(([, t]) => t).filter((t) => /\.$/.test(t)), TODO = ['Volvió en un año, desde el golpe.', 'Volvió en 30 meses, desde el golpe.', 'A los dos años seguía así, desde que El Niño empieza.', 'A los tres años seguía así, desde el golpe.', 'No vuelve.'];
  assert.deepEqual([dicho(ver(), 'visually-hidden'), dicho(ver({ ancha: false }), 'vue-cuanto'), varas(ver({ ancha: false })).flatMap(([, , , t]) => t)], [TODO, TODO, []]);
});

test('lo primero que se lee no deja creer que en un año vuelve todo: cuánto tardó lo más rápido y lo que más, y debajo, lo que seguía así y lo que no vuelve', () => {
  const solo = (...ids) => hace(L.filter((r) => ids.includes(r.id))), dice = (...ids) => limpio(titular(solo(...ids)));
  assert.deepEqual([dice('a', 'b', 'c', 'd', 'e'), dice('a'), dice('c')], ['Después de otros El Niño, lo que más rápido volvió tardó un año. Las ventas llegaron a tardar 30 meses.', 'Después de otros El Niño, lo que más rápido volvió tardó un año.', 'Después de otros El Niño, nada de esto había vuelto.']);
  assert.equal(limpio(titular(hace([renglon('x', 'La pesca', 'volvio', 12), renglon('y', 'La pesca de algo para harina', 'volvio', 48)]))), 'Después de otros El Niño, lo que más rápido volvió tardó un año. La pesca de algo llegó a tardar cuatro.');
  const PRECIOS = renglon('precios', 'Los precios', 'sigue', 36), HOGARES = renglon('hogares', 'El ingreso', 'sigue', 36), POECHOS = renglon('poechos', 'El espacio', 'no-vuelve'), dos = (...l) => loQueSigue(hace(l));
  assert.equal(dos(...L, PRECIOS, HOGARES, POECHOS), 'A los tres años, los precios seguían más altos que sin El Niño y los hogares pobres que se inundaron seguían ganando menos. El espacio que perdió el reservorio Poechos no vuelve.');
  assert.deepEqual([dos({ ...PRECIOS, meses: 24 }, HOGARES), dos({ ...PRECIOS, meses: 12 }), dos({ ...PRECIOS, meses: 12 }, HOGARES)], ['A los dos años, los precios seguían más altos que sin El Niño. A los tres, los hogares pobres que se inundaron seguían ganando menos.', 'A los 12 meses, los precios seguían más altos que sin El Niño.', 'A los 12 meses, los precios seguían más altos que sin El Niño. A los tres años, los hogares pobres que se inundaron seguían ganando menos.']); // cada cosa con sus años
  assert.deepEqual([dos(...L), dos({ ...L[3], meses: 60 }, PRECIOS), dos({ ...PRECIOS, estado: 'volvio' }), dos({ ...POECHOS, estado: 'sigue', meses: 36 })], ['', 'A los tres años, los precios seguían más altos que sin El Niño.', '', '']); // el que no tiene sus palabras, o ya no está como ellas dicen, no entra
  assert.match(ver({ l: [...L, PRECIOS] }), /<p class="cad-segunda" data-desde="1">A los tres años/); assert.doesNotMatch(ver(), /cad-segunda/);
});

test('van en tres grupos, en el orden en que vienen; el grupo vacío no sale, y de cada uno se ve en qué El Niño, dónde y quién lo dice', () => {
  const grupos = (h) => [...h.matchAll(/<section class="vue-grupo"><h3>([^<]*)</g)].map(([, t]) => t); assert.deepEqual([grupos(ver()), grupos(ver({ l: L.slice(0, 2) }))], [['Volvió', 'Seguía así la última vez que se miró', 'No vuelve'], ['Volvió']]);
  const h = ver(); assert.deepEqual([...h.matchAll(/<\/h4><small>([^<]*)</g)].map(([, t]) => t), ['2017', '2017', 'Un El Niño fuerte', '2017, El norte', '2017']);
  const [uno] = h.match(/<p class="vue-dice">[\s\S]*?<\/p>/); assert.equal(limpio(uno), 'Bajó 9 % (a). Un servicio, en Un diario, 5 jul 2026'); assert.match(uno, /<span data-desde="2">Bajó 9\u00a0%/); // la frase explica; quién lo dice se queda
});

test('al contar año por año lo que no ha llegado va tapado, y sin movimiento no hay botón', () => {
  const tapa = (dura) => [...ver({ dura }).matchAll(/class="vue-velo" x="([\d.]+)%"/g)].map(([, x]) => Number(x)); assert.deepEqual([tapa({}), tapa({ hasta: 6, corre: true })], [[], [50, 50, 50, 50, 50]]);
  const boton = (x) => limpio(ver(x).match(/<button[\s\S]*?<\/button>/)?.[0] ?? ''); assert.deepEqual([boton(), boton({ dura: { hasta: 6, corre: true } }), boton({ quieto: true })], ['▶ Ver año por año', 'Ver todo', '']);
});

test('sin firma, vencida o sin la pieza no hay nada que mostrar', () => {
  assert.deepEqual([pieza(L, { firma: null }), {}, { vuelta: [] }].map((d) => prepara(d, HOY)), [null, null, null]);
  assert.deepEqual(['2027-04-30', '2027-05-01'].map((d) => Boolean(prepara(pieza(), d))), [true, false]);
});
