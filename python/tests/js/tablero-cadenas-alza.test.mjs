// El precio que subió de golpe: qué pasó una semana después con otras verduras. Datos de ejemplo; lo esperado se sacó con lápiz, no corriendo el código.
import test from 'node:test';
import assert from 'node:assert/strict';

const de = (m) => import(new URL(`../../../public/assets/js/tablero/cadenas/${m}.js`, import.meta.url));
const [{ dibuja, hilos, mayor, reparte, tabla, titulo, vigente }, { pagina, QUIETO }, { prepara }] = await Promise.all(['alza', 'puesto', 'puesto-modelo'].map(de));

const FRASE = 'En otras 31 verduras, una semana después de un alza de golpe el precio había bajado 10 % o más en 5 de cada 10 casos, y había subido 10 % o más en 2. En una semana cualquiera, había bajado en 2 y había subido en 2.';
const ALZA = { id: 'alza-limon', clase: 'alza', alimento: 'limon', nodo: 'precio-limon', frase: FRASE, salto: { fecha: '2026-12-30', veces: 3.7 }, ahora: { fecha: '2026-12-31', veces: 3.7 }, desde: '2026-12-31', hasta: '2027-01-07',
  despues: { baja: [5, 4, 6], sube: [2, 1, 3] }, cualquiera: { baja: 2, sube: 1 }, cuenta: { casos: 142, verduras: 31, desde: '2019-01-01', hasta: '2025-10-31', hecha: '2027-01-01', mitad: 1.7, asi: 2 } };
const sinMarcas = (x) => String(x).replace(/<[^>]+>/g, ' ').replace(/[\s ]+/g, ' ').trim();

test('vale hasta su último día, y solo para el alimento que subió', () => {
  assert.equal(vigente([ALZA], 'limon', '2027-01-07'), ALZA);
  assert.equal(vigente([ALZA], 'limon', '2027-01-08'), null);
  assert.equal(vigente([ALZA], 'papa', '2027-01-02'), null);
  assert.equal(vigente(undefined, 'limon', '2027-01-02'), null); // un documento sin avisos
});

test('siempre son diez hilos: los que subieron, los que casi no cambiaron y los que bajaron', () => {
  const de10 = (x) => reparte(x).map(([que, n]) => [que, n]);
  assert.deepEqual(de10({ baja: 5, sube: 2 }), [['sube', 2], ['igual', 3], ['baja', 5]]);
  assert.deepEqual(de10({ baja: 6, sube: 4 }), [['sube', 4], ['baja', 6]]); // sin nadie en el medio no queda un grupo vacío
  assert.deepEqual(de10({ baja: 2.4, sube: 2.2 }), [['sube', 2], ['igual', 6], ['baja', 2]]); // no hay medio hilo
  for (const x of [{ baja: 5, sube: 2 }, { baja: 0, sube: 0 }, { baja: 2.5, sube: 2.5 }, { baja: 5.5, sube: 4.5 }]) assert.equal(hilos(reparte(x)).length, 10);
});

test('salen juntos y parejos, y al abrirse los que subieron van arriba y los que bajaron, abajo', () => {
  const l = hilos(reparte({ baja: 5, sube: 2 })), pasos = (k) => l.slice(1).map((h, i) => Math.round((h[k] - l[i][k]) * 10) / 10);
  assert.equal(new Set(pasos('de')).size, 1); // al salir, todos a la misma distancia
  assert.deepEqual(pasos('a').map((p) => p > pasos('de')[0]), [false, true, false, false, true, false, false, false, false]); // al llegar, aire solo entre un grupo y otro
  assert.ok(l[0].a < l[0].de && l[3].a === l[3].de && l[9].a > l[9].de);
  const todos = l.flatMap((h) => [h.de, h.a]);
  assert.ok(Math.min(...todos) >= 0 && Math.max(...todos) + 6.2 <= 100); // ninguno se sale del cuadro
});

test('dice qué alimento subió y cuándo, y que lo que sigue es de otras verduras', () => {
  const t = sinMarcas(dibuja(ALZA, 'Limón'));
  assert.ok(t.startsWith('El limón subió de golpe al por mayor el 30 dic: llegó a 3,7 veces lo usual. El alza del limón es mucho mayor: casi ninguna de las otras llegó a tanto. ¿Qué pasó en otras verduras, de cada 10 veces?'));
  assert.ok(t.includes(FRASE)); // la frase firmada, entera y sin tocar
  assert.match(t, /A la semana de subir 50 % o más 2 subieron 3 casi igual 5 bajaron En una semana cualquiera 1 subió 7 casi igual 2 bajaron/);
  assert.equal(titulo(ALZA, 'Cebolla'), 'La cebolla subió de golpe al por mayor el 30 dic: llegó a 3,7 veces lo usual.');
  assert.equal(titulo(ALZA, 'Limón', { fecha: '2026-12-31', valor: 5.5 }), 'El limón subió de golpe al por mayor el 30 dic: llegó a 3,7 veces lo usual; el 31 dic, S/\u00a05,50 el kilo.');
  assert.equal(titulo(ALZA, 'Cebolla', { fecha: '2026-12-29', valor: 1.5 }), titulo(ALZA, 'Cebolla')); // el de la víspera contradice el alza
  assert.doesNotMatch(t, /va a|bajará|subirá|debería|volver|S\/|\bpor el\b/); // no lo anuncia, no lo explica y no pone soles
});

test('un alza mucho mayor que las que se contaron lo dice, y contra qué', () => {
  const con = (veces, mas = {}) => mayor({ ...ALZA, salto: { ...ALZA.salto, veces }, cuenta: { ...ALZA.cuenta, ...mas } }, 'Limón');
  assert.deepEqual([con(2.5, { asi: 9 }), con(2.4, { asi: 12 })], ['El alza del limón es mucho mayor: la mitad de las otras no pasó de 1,7 veces lo usual.', '']);
  const casi = 'El alza del limón es mucho mayor: casi ninguna de las otras llegó a tanto.';
  assert.deepEqual([0, 1, 7].map((asi) => con(3.7, { asi })), [casi.replace('casi ', ''), casi, casi]); // de 142, hasta 7; con 8 ya no es «casi ninguna»
  assert.match(con(3.7, { asi: 8 }), /la mitad de las otras/);
  assert.equal(con(3.7, { mitad: undefined, asi: undefined }), 'El alza del limón es mucho mayor.'); // un documento de antes
});

test('quien no ve el dibujo oye las mismas cifras, con de cada cuántas son', () => {
  const oye = [...String(dibuja(ALZA, 'Limón')).matchAll(/aria-label="([^"]+)"/g)].map((m) => m[1]);
  assert.deepEqual(oye, ['A la semana de subir 50 % o más, de cada 10: 2 subieron, 3 casi igual, 5 bajaron.', 'En una semana cualquiera, de cada 10: 1 subió, 7 casi igual, 2 bajaron.']);
});

test('cada cifra queda a la altura de sus hilos', () => {
  const [primero] = String(dibuja(ALZA, 'Limón')).split('En una semana cualquiera'), va = Object.fromEntries([...primero.matchAll(/y="([\d.]+)%"[^>]*>([^<]+)</g)].map((m) => [m[2], Number(m[1])]));
  for (const [que, dice] of [['sube', '2 subieron'], ['igual', '3 casi igual'], ['baja', '5 bajaron']]) {
    const suyos = hilos(reparte({ baja: 5, sube: 2 })).filter((h) => h.que === que).map((h) => h.a);
    assert.ok(va[dice] > Math.min(...suyos) && va[dice] < Math.max(...suyos) + 6.2, dice);
  }
});

test('los hilos se abren al final de la cuenta de los días; antes, su sitio va vacío', () => {
  const ancho = (abre) => [...String(dibuja(ALZA, 'Limón', abre)).matchAll(/<rect width="([\d.]+)"/g)].map((m) => Number(m[1]));
  assert.deepEqual([ancho(0), ancho(0.5), ancho(1)], [[0, 0], [50, 50], [100, 100]]);
  assert.match(String(dibuja(ALZA, 'Limón', null)), /class="alz alz-espera"/);
  assert.doesNotMatch(String(dibuja(ALZA, 'Limón', 0.5)), /alz-espera/);
  const ids = [...String(dibuja(ALZA, 'Limón')).matchAll(/id="([^"]+)"/g)].map((m) => m[1]);
  assert.equal(new Set(ids).size, 2); // con el mismo nombre, el segundo dibujo se recortaría con el primero
});

test('la tabla dice cuántos casos son, de cuándo, y el rango de cada cifra', () => {
  const t = sinMarcas(tabla(ALZA));
  assert.match(t, /^Una semana después de 142 alzas de golpe, en Lima: 31 verduras, de ene de 2019 a oct de 2025/);
  assert.match(t, /Después de un alza de golpe 5 \(de 4 a 6\) 2 \(de 1 a 3\) En una semana cualquiera 2 1/);
});

// --- En la vista del puesto -------------------------------------------------------------------------------------------------

const DIAS = ['2026-12-02', '2026-12-28', '2026-12-30'];
const nodos = (id, p, m) => [{ id: `precio-${id}`, reciente: { variedad: id } }, { id: `consumo-${id}`, maxDias: 14, fuente: { institucion: 'Una', url: 'https://ejemplo.pe' }, normal: { como: 'mediana' }, hoy: { valor: 1, fecha: '2026-12-27' }, serie: [],
  visitas: { variedad: id, puesto: DIAS.map((f, k) => [f, p[k]]), mayor: DIAS.map((f, k) => [f, m[k]]) }, reciente: { fecha: DIAS[2], valor: p[2], indice: p[2], variedad: id, antes: { fecha: DIAS[0], valor: p[0] }, normal: { valor: 2 } } }];
const DOC = { enlaces: [], pronosticos: [], nodos: [...nodos('papa', [4, 4.4, 5], [2, 2.5, 3]), ...nodos('limon', [5, 5.1, 8], [1, 1.5, 5])] }, SON = [{ id: 'papa', nombre: 'Papa' }, { id: 'limon', nombre: 'Limón' }];
const PUESTO = prepara(DOC, SON, () => null);
const mira = (mas = {}, ahora = '2027-01-02T12:00:00Z') => String(pagina({ caja: { isConnected: true }, alimento: 'limon', puesto: PUESTO, va: QUIETO, turno: null, alzas: [ALZA], ...mas }, { cabe: 400, fila: 40, grueso: 90, quieto: false, ahora: Date.parse(ahora) }));

test('sale al lado de las líneas del alimento que subió, y en ningún otro', () => {
  const h = mira(), [pantalla, ventana] = h.split('<details');
  assert.match(pantalla, /class="pue-pie pue-con-alza"/);
  assert.ok(pantalla.includes(FRASE) && ventana.includes('142 alzas de golpe'));
  for (const otro of [mira({ alimento: 'papa' }), mira({ alzas: undefined }), mira({}, '2027-01-08T12:00:00Z')]) assert.doesNotMatch(otro, /alz|142|Abajo, qué/); // otro alimento; sin avisos; pasada su semana
});

test('donde los otros tienen lo más probable, el que subió manda a mirar abajo', () => {
  const pron = { corte: '2026-12-27', semanas: [{ fecha: '2027-01-06', p10: 4, p50: 5, p90: 6, base: 5 }] }, puesto = prepara(DOC, SON, (n) => (n.id === 'consumo-papa' ? pron : null));
  const filas = (mas) => Object.fromEntries([...mira({ puesto, ...mas }).matchAll(/<button type="button" class="pue-fila" data-alimento="(\w+)".*?<\/button>/gs)].map((m) => [m[1], m[0].includes('Abajo, qué pasó en otras verduras')]));
  assert.deepEqual(filas(), { limon: true, papa: false });
  assert.deepEqual(filas({ alzas: undefined }), { limon: false, papa: false }); // abajo no hay nada que mirar
  assert.deepEqual(filas({ alimento: 'papa' }), { limon: false, papa: false }); // abajo van las líneas de la papa
  assert.deepEqual(filas({ va: { k: 1, abre: 0, corre: false } }), { limon: false, papa: false }); // ese día no había subido
});

test('la semana del aviso se cuenta con el día de Lima', () => {
  assert.match(mira({}, '2027-01-08T04:30:00Z'), /pue-con-alza/); // en Lima son las 23:30 del 7
  assert.doesNotMatch(mira({}, '2027-01-08T05:30:00Z'), /pue-con-alza/);
});

test('mientras se mira o se cuenta una visita de antes del alza, su sitio queda y no se ve nada', () => {
  assert.match(mira({ va: { k: 1, abre: 0, corre: false } }), /alz-espera/);
  assert.match(mira({ va: { k: 0.5, abre: 0, corre: true } }), /alz-espera/);
  assert.doesNotMatch(mira({ va: { k: 2, abre: 0.4, corre: true } }), /alz-espera/);
});
