// «En lugar de la papa»: cuánto cuesta la misma energía con otras comidas, y cuánto llega de ellas. Datos de ejemplo.
import test from 'node:test';
import assert from 'node:assert/strict';

const de = (m) => import(new URL(`../../../public/assets/js/tablero/cadenas/${m}.js`, import.meta.url));
const [{ prepara }, { cuantoHay, miles, precios, raices, recomendado, tabla }, { pagina }, { conDocumento }] = await Promise.all(['sustitutos-modelo', 'sustitutos-vistas', 'sustitutos', 'pantalla'].map(de));

// --- El ejemplo ---------------------------------------------------------------------------------------------------------------

const come = (id, nombre, kilo, bota, energia, toneladas, fecha = '2026-12-31') => ({ id, nombre, kilo, kcal: 100, bota, energia, toneladas, ultimo: { fecha, valor: kilo + 1 } });
/** Lo usual es 1 000; llegaron 800. Las dos raíces trajeron 250 y lo más que trajeron fue 300: para cubrir las 200 que faltan tendrían que traer 450, 80 % más. */
const PAPA = (mas = {}) => ({
  id: 'papa', nodo: 'abasto-papa', evidencia: 'cuenta', firma: 'Alguien', desde: '2026-11-30', hasta: '2026-12-27',
  comidas: [come('papa', 'Papa', 3, 15, 4, 80000), come('camote', 'Camote', 1, 17, 1.28, 15000), come('yuca', 'Yuca', 2, 25, 1.5, 10000), come('platano', 'Plátano bellaco', 2, null, 2, 50000), come('arroz', 'Arroz superior', 2, 0, 0.74, null, '2026-12-29'), come('olluco', 'Olluco', 4, null, 8, 600)],
  falta: { toneladas: 20000, usual: 100000, record: { toneladas: 30000, hasta: '2023-12-24' } },
  recomienda: { institucion: 'INS', fecha: '2026-12-15', comidas: ['camote', 'olluco', 'platano'], url: 'https://ejemplo.pe/ins' },
  fuentes: [{ institucion: 'MIDAGRI', url: 'https://ejemplo.pe/m' }, { institucion: 'FAO', url: 'https://ejemplo.pe/f' }],
  frases: { titular: 'Con yuca o camote, la misma energía cuesta cerca de la tercera parte que con papa, pero no alcanzan para cubrir la que falta.', kilo: 'Alcanzaba para dos de yuca.', energia: 'Cuesta menos.', olluco: 'El olluco cuesta más.', falta: 'El camote y la yuca no alcanzan. Harían falta 80 % más.' }, ...mas,
});
const suyo = (mas) => prepara({ sustitutos: [PAPA(mas)] }).l[0], M = { alto: 300, letra: 16, quieto: false };
const sinMarcas = (x) => String(x).replace(/<[^>]+>/g, ' ').replace(/[\s\u00a0]+/g, ' ');
const ver = (mas, mide = M) => String(pagina({ alimento: 'papa', sustitutos: prepara({ sustitutos: [PAPA(mas)] }) }, mide));

// --- El dibujo ------------------------------------------------------------------------------------------------------------------

const cajas = (h) => [...h.matchAll(/<rect class="(sus-[^"]+)" x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"/g)].map((m) => [m[1], ...m.slice(2).map(Number)]);
test('las dos mitades van en la misma escala: lo que falta mide lo mismo arriba y abajo', () => {
  const h = String(cuantoHay(suyo(), M)), l = cajas(h);
  assert.deepEqual(l.map(([clase, x, , w]) => [clase, x, w]), [['sus-llego', 0, 80], ['sus-falta', 80, 20], ['sus-llego', 0, 15], ['sus-llego sus-otra', 15, 10], ['sus-falta sus-luego', 25, 20]]); // la que falta empieza donde acaba lo que ya traen
  assert.deepEqual([new Set(l.map((c) => c[4])).size, Math.round(l[2][2] + l[2][4])], [1, 252]); // del mismo grueso, y el de abajo deja justo tres renglones para su pie
  const [a, b] = [l[0][2] + l[0][4], l[2][2]], cae = h.match(/class="sus-baja" d="([^"]+)"/)[1], puntos = [...cae.matchAll(/([\d.]+) ([\d.]+)(?=[CLZ]|$)/g)].map((m) => [Number(m[1]), Number(m[2])]);
  const cerca = (x, y) => puntos.some((p) => p[0] === x && Math.abs(p[1] - y) < 0.2); assert.ok([[80, a], [100, a], [25, b], [45, b]].every(([x, y]) => cerca(x, y)), cae); // de borde a borde, sin estrecharse
  assert.match(h, /class="sus-record" d="M30 /);
});

test('si lo que tendrían que traer, o lo más que trajeron, pasa de lo usual, el dibujo entero se achica y nada se sale', () => {
  const ancho = (mas) => Math.max(...cajas(String(cuantoHay(suyo(mas), M))).map(([, x, , w]) => x + w));
  const gordas = PAPA().comidas.map((c) => (c.id === 'camote' ? { ...c, toneladas: 110000 } : c)); assert.equal(Math.round(ancho({ comidas: gordas })), 100);
  const x = suyo({ falta: { ...PAPA().falta, record: { toneladas: 200000, hasta: '2023-12-24' } } }); assert.deepEqual([x.dibujo.record, x.dibujo.llego], [100, 40]);
});

test('cada tubo dice sus toneladas a la centena, como en el resto del Tablero, y quien lo oye, lo mismo', () => {
  assert.deepEqual([miles(2648), miles(590), miles(1234567)], ['2600', '600', '1.234.600']);
  const h = String(cuantoHay(suyo(), M)); assert.match(sinMarcas(h), /Papa llegaron 80\.000 faltan 20\.000 bastaría que llegaran 45\.000 lo más que llegó de los dos en cuatro semanas: 30\.000, dic 2023/);
  assert.match(h.replaceAll('\u00a0', ' '), /aria-label="Papa: llegaron 80\.000 toneladas por semana y faltaron 20\.000\. Llegaron 15\.000 de camote y 10\.000 de yuca: para cubrir lo que falta bastaría que llegaran 45\.000\. Lo más que llegó de los dos en cuatro semanas: 30\.000 por semana, en diciembre de 2023\."/);
  assert.match(h, /<p class="sus-letras" data-desde="1">Papa: llegaron/); // con la letra al doble, en un teléfono, es lo que se lee
  assert.match(sinMarcas(raices(suyo())), /^ ?Ya se consumen: Camote 15\.000 Yuca 10\.000/);
});

test('como alimentan más que la papa, lo que cae se angosta hasta lo que bastaría; sin esa cuenta, caen las mismas toneladas', () => {
  const con = (bastaria) => { const x = suyo({ falta: { ...PAPA().falta, ...(bastaria ? { bastaria } : {}) } }), h = String(cuantoHay(x, M)), luego = cajas(h).at(-1), baja = h.match(/sus-baja" d="M([\d.]+) .*?C[\d.]+ [\d.]+ [\d.]+ [\d.]+ ([\d.]+) [\d.]+L([\d.]+) /).slice(1).map(Number); return [luego[1], luego[3], ...baja, sinMarcas(h).match(/bastaría que llegaran ([\d.]+)/)[1]]; };
  assert.deepEqual([con(40000), con()], [[25, 15, 80, 25, 40, '40.000'], [25, 20, 80, 25, 45, '45.000']]);
  assert.equal(cajas(String(cuantoHay(suyo({ falta: { ...PAPA().falta, bastaria: 125000 } }), M)))[0][3], 64); // si es lo más largo, todo se mide contra eso
});

test('lo que falta cae una sola vez; si la persona pidió que nada se mueva, ya está abajo', () => {
  assert.match(String(cuantoHay(suyo(), M)), /class="sus-hay sus-cae"/); assert.match(String(cuantoHay(suyo(), { ...M, quieto: true })), /class="sus-hay"/);
});

test('las comidas van de la más barata a la más cara por energía, con la que falta resaltada', () => {
  const h = String(precios(suyo())), filas = h.split('<tr class=').slice(1);
  assert.deepEqual(filas.map((f) => sinMarcas(f.replace(/^"[^"]*">/, '')).trim()), ['Arroz superior S/ 0,74', 'Camote S/ 1,28', 'Yuca S/ 1,50', 'Plátano bellaco sin descontar la cáscara S/ 2,00', 'Papa S/ 4,00', 'Olluco sin descontar la cáscara S/ 8,00']);
  assert.deepEqual(filas.map((f) => Number(f.match(/width="([\d.]+)%"/)[1])), [9.3, 16, 18.8, 25, 50, 100]); // todas contra la más cara
  assert.deepEqual(filas.map((f) => f.startsWith('"sus-suya"')), [false, false, false, false, true, false]);
});

// --- Las palabras ------------------------------------------------------------------------------------------------------------------

test('el titular resalta las dos mitades a la vez, y la frase firmada no cambia', () => {
  const t = (titular) => { const h = ver({ frases: { ...PAPA().frases, titular } }).match(/cad-respuesta" data-desde="1">(.*?)<\/p>/)[1]; return [[...h.matchAll(/<strong>(.*?)<\/strong>/g)].map((m) => m[1]), h.replace(/<[^>]+>/g, '')]; };
  const largo = PAPA().frases.titular, corto = largo.replace('cerca de la tercera parte', 'menos de la mitad');
  assert.deepEqual([t(largo), t(corto)], [[['cerca de la tercera parte', 'no alcanzan'], largo], [['menos de la mitad', 'no alcanzan'], corto]]);
});

test('la frase del kilo, la del arroz o la del olluco que dejó de ser cierta no deja un renglón vacío', () => {
  const dos = (kilo, olluco, arroz) => sinMarcas(ver({ frases: { ...PAPA().frases, kilo, olluco, arroz } }).match(/cad-segunda" data-desde="2">(.*?)<\/p>/)?.[1] ?? 'nada');
  assert.deepEqual([dos('A.', 'B.'), dos(null, 'B.'), dos('A.', null), dos(null, null), dos('A.', 'B.', 'Z.')], ['A. B.', 'B.', 'A.', 'nada', 'A. Z. B.']);
});

test('quién lo recomienda y qué día; la página no aconseja', () => {
  const h = recomendado(suyo()); assert.equal(sinMarcas(h).trim().replace(/INS .*? recomendó/, 'INS recomendó'), 'El INS recomendó el 15 de diciembre alternar la papa con camote, olluco y plátano, entre otros.');
  assert.doesNotMatch(sinMarcas(ver()).replace(/recomendó/, ''), /conviene|mejor|compre|debe|recomend|sube|empuja|undefined|NaN|null/i);
});

test('el kilo, que es un promedio, va solo en la tabla; lo que no se sabe va «s/d»', () => {
  const arriba = ver().split('<details')[0]; assert.doesNotMatch(arriba, /S\/\s?3,00/);
  const t = sinMarcas(tabla(suyo())); assert.match(t, /Papa y lo que va en su lugar, del 30 nov al 27 dic/); assert.match(t, /Papa 100 15 % S\/ 3,00 S\/ 4,00 \(31 dic\) S\/ 4,00 80\.000/); assert.match(t, /Arroz superior 100 0 % S\/ 2,00 S\/ 3,00 \(29 dic\) S\/ 0,74 s\/d/); assert.match(t, /Olluco 100 s\/d/);
  assert.match(sinMarcas(ver()), /Fuentes: MIDAGRI .*; FAO/);
});

// --- En la pantalla ------------------------------------------------------------------------------------------------------------------

test('la vista se ofrece solo en el alimento que la trae; en otro, o sin ella, se va a de dónde llega', () => {
  const semanas = ['2026-12-06', '2026-12-13', '2026-12-20', '2026-12-27'], fuente = { institucion: 'X', url: 'https://ejemplo.pe' }, lugares = [{ lugar: '15', nombre: 'Lima', serie: [1, 1, 1, 1], usual: [1, 1, 1, 1], atras: [] }];
  const nodos = ['papa', 'limon'].flatMap((id) => [{ id: `abasto-${id}`, nombre: `${id}, abasto`, hoy: { valor: 4, fecha: '2026-12-27' }, serie: semanas.map((f) => [f, 4]), maxDias: 14, fuente }, { id: `precio-${id}`, nombre: 'Precio', hoy: { valor: 2, fecha: '2026-12-27' }, serie: semanas.map((f) => [f, 2]), usual: null, maxDias: 14, fuente }]);
  const origenes = ['papa', 'limon'].map((id) => ({ nodo: `abasto-${id}`, semanas, sinLugar: [0, 0, 0, 0], atras: [], departamentos: lugares, provincias: [] }));
  const abre = (alimento, sustitutos) => conDocumento({ n: 4, vista: 'sustitutos', alimento }, { nodos, origenes, limites: [], enlaces: [], avisos: [], pronosticos: [], caminos: [], sustitutos }, Date.parse('2027-01-01T12:00:00Z')).vista;
  assert.deepEqual([abre('papa', [PAPA()]), abre('limon', [PAPA()]), abre('papa', []), abre('papa', undefined)], ['sustitutos', 'origen', 'origen', 'origen']);
});
