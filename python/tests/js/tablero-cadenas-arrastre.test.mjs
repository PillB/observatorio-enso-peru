// «Del mar a la gente»: cada tubo sale de una caja y llega a otra, lo que solo alguien dice se ve más débil que lo medido, y la cadena se arma con las cajas que haya. Las cifras son inventadas.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const de = (m) => import(new URL(`../../../public/assets/js/tablero/cadenas/${m}.js`, import.meta.url));
const [{ alTocarCaja, pagina }, M, D, V, { QUIETO }] = await Promise.all(['arrastre', 'arrastre-modelo', 'arrastre-dice', 'arrastre-vistas', 'dura'].map(de));
const { arrastre: [PIEZA] } = JSON.parse(readFileSync(new URL('../fixtures/cadenas/arrastre.json', import.meta.url), 'utf8')), HOY = '2027-01-01';
const hace = (pieza = PIEZA, hoy = HOY) => M.prepara({ arrastre: [pieza] }, hoy), m = hace();
/** La misma pieza con otra cosa en una caja. */
const con = (id, mas) => ({ ...PIEZA, cajas: PIEZA.cajas.map((c) => (c.id === id ? { ...c, ...mas } : c)) });
const MIDE = { letra: 16, ancha: true, sobra: 0, quieto: true }, FONO = { ...MIDE, ancha: false };
const ver = (caja = null, { mide = MIDE, dura = {}, x = m } = {}) => String(pagina({ arrastre: x, dura: { ...QUIETO, caja, ...dura } }, mide));
const limpio = (x) => String(x).replace(/<[^>]+>/g, '').replace(/ \(se abre en otra pestaña\)/g, '').replace(/[\s\u00a0]+/g, ' ').trim();
const trozo = (h, clase) => limpio(h.match(new RegExp(`<(\\w+)[^>]*class="[^"]*${clase}[^"]*"[^>]*>([\\s\\S]*?)</\\1>`))?.[2] ?? '');
const boton = (h, id) => h.match(new RegExp(`<button[^>]*data-caja="${id}"[\\s\\S]*?</button>`))?.[0] ?? '';
/** Lo que se ve escrito en una caja, sin lo que solo se oye. */
const seLee = (b) => limpio(b.replace(/<span class="visually-hidden">[\s\S]*?<\/span>/, ''));
const mitad = (h, titulo) => limpio(h.match(new RegExp(`<h3>${titulo}</h3>([\\s\\S]*?)</ul>`))?.[1].replace(/<\/li>/g, ' | ') ?? '');
/** Cada tubo del dibujo: su clase, su grosor si lo lleva, y sus puntos. */
const tubos = (h) => [...h.matchAll(/<path class="(arr-tubo[^"]*)" d="([^"]+)"(?: stroke-width="([\d.]+)")?/g)].map(([, clase, d, g]) => ({ clase, d, g: g ? Number(g) : null }));
const cuantos = (h, clase) => tubos(h).filter((t) => t.clase.split(' ').includes(clase)).length;

test('lo primero que se lee es la frase de la economía como se firmó, con los dos años, y después qué se recupera al final', () => {
  const DICE = 'Le quitaría entre 1,1 y 1,9 puntos en 2027, además de 1,0 a 1,2 en 2026. En 1998 le quitó 2,5.', h = ver(null, { x: hace(con('pbi', { dice: DICE })) });
  assert.equal(trozo(h, 'cad-respuesta'), DICE); assert.deepEqual([...h.match(/cad-respuesta[\s\S]*?<\/p>/)[0].matchAll(/<strong>([^<]*)</g)].map(([, x]) => x), ['1,1 y 1,9', '1,0 a 1,2', '2,5']);
  assert.equal(limpio(h).split(DICE).length, 2); // ya se leyó arriba: abajo no se repite
  assert.equal(trozo(ver(), 'cad-segunda'), 'Lo último en recuperarse sería la fruta para exportar, en 2028, según el Instituto de ejemplo.');
  assert.match(limpio(ver().match(/class="arr-otras"[\s\S]*?<\/div>/)[0]), /En 2027, 1,1 lo calcula el Banco de ejemplo; 1,9, Otro banco de ejemplo\./); assert.doesNotMatch(ver(), /arr-quienes/); // su barra las junta en un «de … a …»
  const suPbi = PIEZA.cajas.find((c) => c.id === 'pbi'), SOLES = { dice: 'Son casi 40 000 millones de soles, según un instituto.' }, enSoles = (esperado) => ver(null, { x: hace(con('pbi', { esperado: { ...suPbi.esperado, enSoles: SOLES, ...esperado } })) });
  assert.deepEqual([trozo(enSoles(), 'arr-soles'), enSoles().match(/arr-soles[\s\S]*?<strong>([^<]*)</)[1], trozo(ver(), 'arr-soles'), trozo(enSoles({ vence: { fecha: '2026-12-31' } }), 'arr-soles')], [SOLES.dice, '40\u00a0000 millones de soles', '', '']); // se va con lo que se espera
  const sinLoDeEsteAno = hace({ ...PIEZA, cajas: PIEZA.cajas.map((c) => (c.id === 'pbi' ? { ...c, esperado: undefined } : c)) }); assert.equal(trozo(ver(null, { x: sinLoDeEsteAno }), 'arr-quienes'), 'Lo que ya publicaron un banco y un comité de ejemplo.'); assert.doesNotMatch(ver(null, { x: sinLoDeEsteAno }), /lo calcula|Las cifras/);
 
  assert.equal(trozo(ver(null, { x: hace({ ...PIEZA, quienes: undefined, cajas: PIEZA.cajas.map(({ vuelve, ...c }) => c) }) }), 'cad-segunda'), '');
});

test('con lo esencial, de una caja quedan sus cifras, con qué se une y cuándo mejoraría; las frases que explican vienen desde «Breve»', () => {
  const quita = (h) => limpio(h.match(/<div class="arr-cerca"[\s\S]*?<\/section>/)[0].replace(/<(p|span) data-desde="2">[\s\S]*?<\/\1>/g, '')), DICE = 'La fruta explica algo.', ULTIMO = { ...PIEZA.cajas.find((c) => c.id === 'comida').ultimo, dice: 'Hasta octubre, algo menos.' };
  const h = ver('agroexport', { x: hace(con('agroexport', { dice: DICE, ultimo: ULTIMO, porDuracion: { dice: 'Si dura más, menos.', central: { quien: 'Una casa' }, siDuraMas: { quien: 'Una casa' } } })) }), todo = limpio(h), poco = quita(h), suya = PIEZA.flechas.find((f) => f.de === 'agroexport' || f.a === 'agroexport');
  for (const x of [DICE, ULTIMO.dice, 'Si dura más, menos.', suya.texto]) assert.deepEqual([todo.includes(x), poco.includes(x)], [true, false], x);
  assert.match(poco, /Las cifras: [\s\S]*La fruta para exportar mejoraría en 2028[\s\S]*(De dónde le llega|A dónde lleva)/);
});

test('una cifra de este año se va el día en que su fuente publica la siguiente: la caja queda con lo que pasó, y con menos de seis vivas no hay cadena', () => {
  const [antes, luego] = ['2027-03-18', '2027-03-19'].map((d) => hace(PIEZA, d)); // ese día todavía vale lo del banco: pesca, campo, fábricas y economía
  assert.deepEqual([antes, luego].map((x) => x && Boolean(x.cajas.get('comida').esperado)), [true, null]);
  const AYER = '2026-12-31', solo = hace(con('comida', { ultimo: null, esperado: { ...PIEZA.cajas.find((c) => c.id === 'comida').esperado, vence: { fecha: AYER } } })), campo = boton(ver('comida', { x: solo }), 'comida');
  assert.doesNotMatch(campo, /2027/); assert.match(limpio(campo), /2023 −3,5$/); assert.match(limpio(ver('comida', { x: solo })), /El campo bajó 3,5 % en 2023\./);
  const pbi = hace(con('pbi', { esperado: { ...PIEZA.cajas.find((c) => c.id === 'pbi').esperado, vence: { fecha: AYER } } })), h = ver(null, { x: pbi });
  assert.equal(trozo(h, 'cad-respuesta'), 'En 1998 le quitó 2 puntos.'); assert.deepEqual([cuantos(h, 'arr-medida'), (h.match(/<li><svg viewBox="0 0 100/g) ?? []).length, h.includes('Crecería 4 %')], [0, 2, false]); // sin la cuenta de este año, ni tubos a la medida ni su dibujo
  assert.deepEqual([hace({ ...PIEZA, cajas: PIEZA.cajas.slice(0, 6) }) !== null, hace({ ...PIEZA, cajas: PIEZA.cajas.slice(0, 5) }), M.prepara({}, HOY), M.prepara({ arrastre: [] }, HOY)], [true, null, null, null]);
});

test('la cadena se arma con las cajas que haya: si una se va, se van sus flechas; una que no se conoce también se dibuja', () => {
  const sin = hace({ ...PIEZA, cajas: PIEZA.cajas.filter((c) => c.id !== 'pesca') }); assert.ok(sin.flechas.every((f) => f.de !== 'pesca' && f.a !== 'pesca')); assert.doesNotMatch(ver(null, { x: sin }), /data-caja="pesca"|undefined|NaN/);
  const nueva = hace({ ...PIEZA, cajas: [...PIEZA.cajas, { id: 'luz', columna: 3, nombre: 'Luz', unidad: 'horas', dice: 'Habría menos luz.', antes: { valor: 3, cuando: '1998', quien: 'x', url: 'https://example.org/luz' }, fuentes: [] }], flechas: [...PIEZA.flechas, { de: 'lluvia', a: 'luz', clase: 'medido', texto: 'x', quien: 'x', url: 'https://example.org/luz' }] });
  assert.match(boton(ver(null, { x: nueva }), 'luz'), />Luz</); assert.equal(tubos(ver(null, { x: nueva })).length, tubos(ver()).length + 1);
});

test('lo medido, lo de un estudio, lo que va junto y lo que solo alguien dice se dibujan distinto, y la clave trae solo lo que hay', () => {
  const h = ver(), flechas = m.flechas.filter((f) => f.a !== 'pbi'), de = (c) => flechas.filter((f) => f.clase === c).length;
  assert.deepEqual(['medido', 'estudio', 'lo-dice', 'van-juntos'].map((c) => cuantos(h, `arr-${c}`)), ['medido', 'estudio', 'lo dice', 'van juntos'].map((c) => de(c) + 1)); // una más de cada una: la de la clave, que es la misma línea
  assert.equal((h.match(/class="arr-punta/g) ?? []).length, flechas.length - 1); assert.doesNotMatch(h, /arr-punta[^"]*arr-van-juntos/); // una línea sin punta no dice hacia dónde
  assert.equal(trozo(h, 'arr-clave'), 'con datos o cuenta publicadaun estudiovan juntos, sin decir que uno traiga al otroalguien lo dice, con su nombremás grueso, más le quita a la economíasolo cifras de otros añosno viene de El Niño');
  const sin = ver(null, { x: hace({ ...PIEZA, flechas: PIEZA.flechas.filter((f) => !['estudio', 'cuenta'].includes(f.clase)) }) }); assert.match(trozo(sin, 'arr-clave'), /^con datosvan juntos/);
});

test('los tubos que entran a la economía van a la medida, cada uno con su color, y con los demás sectores suman lo que dice la cuenta', () => {
  for (const mide of [MIDE, FONO]) {
    const l = tubos(ver(null, { mide })).filter((t) => t.clase.includes('arr-medida')), g = Object.fromEntries(l.map((t) => [t.clase.match(/arr-c-(\w+)/)[1], t.g]));
    assert.deepEqual(g, { campo: 12, pesca: 6, fabricas: 9, otros: 6 }); assert.equal(Object.values(g).reduce((a, b) => a + b), 1.1 * 30);
  }
  const sinPesca = tubos(ver(null, { x: hace({ ...PIEZA, cajas: PIEZA.cajas.filter((c) => c.id !== 'pesca') }) })).filter((t) => t.g).map((t) => t.clase.match(/arr-c-(\w+)/)[1]); assert.deepEqual(sinPesca, ['campo', 'fabricas', 'otros']); // el color es el de la caja de donde sale
  assert.match(ver(), />los demás sectores<\/text>/);
  const tomas = ver().match(/class="arr-entradas"[\s\S]*?<\/ol>/)[0]; assert.deepEqual([...tomas.matchAll(/aria-label="([^"]+)"/g)].map(([, x]) => x), ['1998: el campo, 0,2; la pesca, 0,4; las fábricas, 0,9; lo demás, 0,5', '2023: el campo, 0,3; la pesca, 0,1; las fábricas, 0,3; lo demás, 0,4', '2027: el campo, 0,4; la pesca, 0,2; las fábricas, 0,3; lo demás, 0,2']);
  assert.deepEqual([...tomas.matchAll(/<b>([^<]+)<\/b><span>(\d+)( <small>se espera)?/g)].map(([, v, ano, x]) => [v, ano, Boolean(x)]), [['2', '1998', false], ['1,1', '2023', false], ['1,1', '2027', true]]);
});

/** Las cajas y los tubos donde caen: ``avance``, hacia dónde va la cadena; de ``de`` a ``a``, lo que ocupa a lo largo de su columna. */
function enSuSitio(mide) {
  const k = V.medidas(m, mide), { tubos: l, donde } = M.sitios(m, { todo: k.todo, cajaDe: k.cajaDe, paso: k.paso, fondo: mide.ancha ? k.fondo : (k.fondo * 16 * 100) / k.alto });
  return { todo: k.todo, l, cajas: [...m.cajas.keys()].map((id) => { const { avance, medio, mide: q } = donde(id); return { id, avance, de: medio - q / 2, a: medio + q / 2 }; }) };
}
const dentro = (v, { de, a }) => v > de && v < a, cerca = (v, { de, a }) => Math.min(Math.abs(v - de), Math.abs(v - a)) < 0.01;
test('ninguna caja pisa a otra ni se sale del dibujo', () => {
  for (const { todo, cajas } of [MIDE, FONO].map(enSuSitio)) {
    assert.deepEqual(cajas.filter((x) => x.de < -0.01 || x.a > todo + 0.01).map((x) => x.id), []);
    assert.deepEqual(cajas.flatMap((x) => cajas.filter((y) => x.id < y.id && x.avance[0] === y.avance[0] && x.a > y.de && y.a > x.de).map((y) => `${x.id} y ${y.id}`)), []);
  }
});
test('cada tubo sale del borde de una caja y llega al de otra, y ninguno atraviesa una tercera', () => {
  for (const { l, cajas } of [MIDE, FONO].map(enSuSitio)) {
    const caja = (id) => cajas.find((x) => x.id === id), toca = ([x, y]) => cajas.filter((c) => x > c.avance[0] - 0.01 && x < c.avance[1] + 0.01 && dentro(y, c)).map((c) => c.id);
    for (const { f, l: puntos } of l.filter((t) => !t.parado)) { const [p, q] = [puntos[0], puntos.at(-1)]; assert.deepEqual([p[0], q[0], dentro(p[1], caja(f.de)), dentro(q[1], caja(f.a)), puntos.slice(1, -1).flatMap(toca)], [caja(f.de).avance[1], caja(f.a).avance[0], true, true, []], `${f.de} a ${f.a}`); }
    const enMedio = ({ l: [[x, p], [, q]] }) => cajas.filter((c) => x > c.avance[0] && x < c.avance[1] && dentro((c.de + c.a) / 2, { de: Math.min(p, q), a: Math.max(p, q) })).map((c) => c.id);
    const derechos = l.filter((t) => t.parado); assert.deepEqual(derechos.flatMap(enMedio), []); assert.deepEqual(derechos.map(({ f, l: [p, q] }) => [f.de, f.a, cerca(p[1], caja(f.de)) && cerca(q[1], caja(f.a))]), [['agroexport', 'comida', true], ['combustible', 'precios', true]]); // las dos que están en la misma columna, juntas
  }
});

test('los tubos casi no se cruzan: con estas flechas, una sola vez', () => {
  const pasos = enSuSitio(MIDE).l.filter((t) => !t.parado).flatMap(({ l }) => l.slice(1).map((q, i) => [l[i], q]).filter(([p, q]) => q[0] - p[0] < 15)), cruza = ([p, q], [r, s]) => p[0] === r[0] && (p[1] - r[1]) * (q[1] - s[1]) < 0;
  assert.equal(pasos.flatMap((a, i) => pasos.slice(i + 1).filter((b) => cruza(a, b))).length, 1);
});

test('al tocar una caja queda encendido su camino entero, de los dos lados; tocarla otra vez la suelta', () => {
  const lejos = (h) => [...h.matchAll(/arr-caja [^"]*arr-lejos[^"]*" data-caja="(\w+)"/g)].map(([, id]) => id), h = ver('agroexport');
  assert.deepEqual(lejos(ver()), []); assert.deepEqual(lejos(h), ['lluvia', 'pesca', 'salud', 'caminos', 'industria', 'combustible']); assert.match(boton(h, 'agroexport'), /aria-pressed="true"/);
  const enElDibujo = (x) => tubos(x.replace(/<p class="cad-clave arr-clave"[\s\S]*?<\/p>/, '')), vivos = enElDibujo(h).filter((t) => !t.clase.includes('arr-lejos')); assert.equal(vivos.length, 6 + 1); // del mar al calor, a la fruta, al campo, y de ahí al precio, a la pobreza y a la economía, que lleva también lo demás
  assert.ok(tubos(ver('caminos')).filter((t) => t.clase.includes('arr-medida')).every((t) => t.clase.includes('arr-lejos'))); // las carreteras no llegan a esa cuenta
  const e = { dura: { ...QUIETO, caja: null } }; let pintado = 0; const pinta = () => { pintado += 1; }; alTocarCaja(e, 'pesca', pinta); assert.equal(e.dura.caja, 'pesca'); alTocarCaja(e, 'pesca', pinta); assert.deepEqual([e.dura.caja, pintado], [null, 2]);
  assert.equal(ver('no-esta'), ver()); // la dirección de una caja que ya se fue abre la cadena entera
});

test('que el país crezca no quita que pierda: la frase va debajo de lo último contado y se va cuando vence, ella o lo que se espera', () => {
  const pbi = PIEZA.cajas.find((c) => c.id === 'pbi'), HASTA = { valor: 3, unidad: '% en doce meses', mes: '2026-10', que: 'Todo el país', dice: 'Produjo 3 % más.', sinElNino: 'Crece, pero menos.', quien: 'x', url: 'https://example.org/x', vence: '2027-03-31' };
  const de = (ultimo, mas = {}) => limpio(ver('pbi', { x: hace(con('pbi', { ultimo: { ...HASTA, ...ultimo }, ...mas })) })); assert.match(de({}), /Produjo 3 % más\.Crece, pero menos\.La economía mejoraría/);
  assert.match(de({ sinElNino: undefined }), /Produjo 3 % más\.La economía mejoraría/); assert.doesNotMatch(de({ vence: '2026-12-31' }), /Crece, pero/);
  const abierta = de({}, { esperado: { ...pbi.esperado, vence: { fecha: '2026-12-31' } } }); assert.match(abierta, /Produjo 3 % más\./); assert.doesNotMatch(abierta, /Crece, pero/);
});

test('lo que pasó las otras veces va aparte, con su título, lejos de lo que se espera y de cuándo mejoraría; sus casos, en la tabla, y se va solo el día que vence', () => {
  const VEZ = { dice: 'Las dos veces, de 15 a 61 de cada 100 toneladas.', unidad: 'de cada 100 toneladas', casos: [{ cuando: 'abril de 1992', valor: 61 }, { cuando: 'octubre de 1997', valor: 15 }], fuentes: [{ quien: 'El de las veces', url: 'https://example.org/veces' }], vence: { fecha: '2027-05-20' } };
  const de = (fecha, id = 'pesca', puesta = id) => ver(puesta, { x: hace(con(id, { otrasVeces: { ...VEZ, vence: { fecha } } })) }), aparteVan = (h) => h.match(/<div class="arr-veces" data-desde="2"><h3>Otras veces<\/h3>([\s\S]*?)<\/div><\/div>/)?.[1], h = de('2027-05-20');
  const AHORA = ' Ahora el mar ya estuvo cálido de abril a setiembre de 2026 y sigue cálido: si dura hasta marzo, sería la tercera vez.'; assert.equal(limpio(aparteVan(h)), `${VEZ.dice}Pasó en 1992 y 1997.${AHORA}`);
  const sigue = (hoy, m = {}) => limpio(aparteVan(ver('pesca', { x: hace({ ...PIEZA, cajas: PIEZA.cajas.map((c) => ({ ...c, ...(c.esperado ? { esperado: { ...c.esperado, vence: { fecha: '2027-12-31' } } } : {}), ...(c.id === 'pesca' ? { otrasVeces: { ...VEZ, ...m } } : {}) })) }, hoy) }))).slice(VEZ.dice.length); assert.deepEqual(['2027-03-31', '2027-04-01', '2027-05-20'].map((x) => sigue(x)), [`Pasó en 1992 y 1997.${AHORA}`, 'Pasó en 1992 y 1997.', 'Pasó en 1992 y 1997.']); // pasado marzo, «si dura hasta marzo» ya no va
  assert.equal(sigue('2027-01-01', { vence: { fecha: '2027-11-20' }, casos: [{ cuando: 'octubre de 1997 a marzo de 1998', valor: 61 }, { cuando: 'abril a setiembre de 1998', valor: 15 }] }), 'Pasó dos veces entre 1997 y 1998.'); // si vence en otra época, habla de otros meses assert.deepEqual([...h.matchAll(/<strong>(de \d[^<]*)</g)].map(([, x]) => x.replace(/\u00a0/g, ' ')), ['de 15 a 61 de cada 100']);
  assert.match(limpio(h), /La pesca bajaría\.La pesca mejoraría[\s\S]*A dónde lleva[\s\S]*Otras vecesLas dos veces/);
  const enTabla = (x) => [...x.slice(x.indexOf('<details')).matchAll(/otras veces<\/th><th scope="col">([^<]*)<[\s\S]*?<tbody>([\s\S]*?)<\/tbody>[\s\S]*?<p class="tb-nota" data-desde="1">([\s\S]*?)<\/p>/g)].map(([, ...y]) => y.map(limpio));
  const USUAL = 'Lo usual es lo que se pescaba en esos mismos meses cuando el mar no estuvo cálido.', CASOS = ['De cada 100 toneladas', 'Abril de 199261Octubre de 199715'];
  assert.deepEqual([enTabla(h), enTabla(de('2027-05-20', 'comida')), enTabla(ver('pesca'))], [[[...CASOS, `${USUAL} El de las veces.`]], [[...CASOS, 'El de las veces.']], []]); assert.match(h, />Anchoveta, otras veces</); assert.match(de('2027-05-20', 'comida'), />Producción del campo, otras veces</); // lo usual de la pesca no es el de otra caja
  const dicho = (x) => [Boolean(aparteVan(x)), limpio(x).match(/Fuentes: (.*)\.$/)[1]], CUANTAS = Number(dicho(ver('pesca'))[1].match(/, y (\d+) más en la tabla/)[1]), CON = `Banco de ejemplo (BDE); El de las veces, y ${CUANTAS} más en la tabla`;
  assert.deepEqual(['2027-05-20', '2027-01-01', '2026-12-31'].map((x) => dicho(de(x))), [[true, CON], [true, CON], [false, `Banco de ejemplo (BDE), y ${CUANTAS} más en la tabla`]]);
  const otra = (x) => Number(dicho(x)[1].match(/, y (\d+) más/)[1]); assert.equal(otra(de('2027-05-20', 'pesca', 'comida')), otra(ver('comida')) + 1); // desde otra caja, las suyas son de las que hay en la tabla
});

test('de cerca: su frase, cuándo mejoraría y según quién, de dónde le llega y a dónde lleva', () => {
  const pesca = limpio(ver('pesca')); assert.match(pesca, /La pesca bajaría\.La pesca mejoraría en mayo o junio, según las empresas; en la segunda mitad del año, según el Instituto de ejemplo\./);
  const precios = limpio(ver('precios', { x: hace(con('precios', { vuelve: [{ desde: '2027-04', dice: 'desde abril, la inflación de todo', quien: 'Banco Mundial' }] })) })); assert.match(precios, /\.Desde abril, todo subiría más despacio, según el Banco Mundial\./); assert.doesNotMatch(precios, /mejoraría/i); // un precio que «mejora» se leía como que iba a costar menos
  assert.equal(mitad(ver('pesca'), 'A dónde lleva'), 'Fábricas. Según un banco de ejemplo, sin pescado paran las plantas | Economía. Cuando cae la pesca, el país crece menos (cuenta publicada) |'); // ya dice quién al empezar: «(lo dice quien se nombra aquí)» sonaba raro
  assert.equal(mitad(ver('salud'), 'De dónde le llega'), 'Lluvia en el norte y Calor en la ciudad. Después de lluvia y calor hay más dengue (un estudio) |'); // dos tubos, una sola frase
  assert.equal(tubos(ver('salud')).filter((t) => t.clase.includes('arr-estudio') && !t.clase.includes('arr-lejos')).length, 3 + 1); assert.equal(mitad(ver('mar'), 'De dónde le llega'), '');
  const anos = (id) => [...ver(id).match(/class="arr-historia"[\s\S]*?<\/ul>/)[0].matchAll(/<li><span>([^<]+)<\/span><span><svg[\s\S]*?<\/svg>(?:<b>)?([^<]+)</g)].map(([, a, v]) => `${a}: ${v}`);
  assert.deepEqual([anos('pesca'), anos('agroexport'), anos('mar')], [['1983: −0,5', '1998: −0,4', '2027: −0,2'], ['2023: −5', '2024: −10', '2027: −20'], ['1997-98: 5', '2026-27: 9']]);
  assert.match(limpio(ver('agroexport')), /En dólares, 6 % menos; si dura más, 15 % menos\. Lo calcula Consultora de ejemplo\.La fruta para exportar mejoraría en 2028, según el Instituto de ejemplo\./); assert.match(limpio(ver()), /Crecería 4 %; si dura más y el mundo va mal, 1 %\. Lo calcula la Universidad de ejemplo\./); // la frase entera: la cifra sola no dice con qué más cuenta
  assert.doesNotMatch(limpio(ver('mar')), /mejoraría|algún día/i); assert.match(limpio(ver('industria', { x: hace(con('industria', { vuelve: [{ desde: '2027-09', dice: 'en setiembre', quien: 'Instituto' }] })) })), /Las fábricas mejorarían en setiembre/); // El Niño no mejora: termina, y eso lo dice su frase
  const fuel = ver('combustible'); assert.match(boton(fuel, 'combustible'), /arr-afuera/); assert.doesNotMatch(fuel, /NaN|Infinity|undefined|null|<small><\/small>/); assert.match(limpio(fuel), /El diésel subió en 2026\./); // viene de fuera, sin cifra
});

test('lo último que se contó va al lado si está en la misma unidad; si no, aparte y con su unidad; pasada su fecha, se va', () => {
  const caja = (id, x = m) => seLee(boton(ver(null, { x }), id)), sinSuUnidad = (id, x) => caja(id, x).split('. ')[0].replace(m.cajas.get(id).nombre, '').replace(m.cajas.get(id).unidad, '');
  assert.deepEqual(['precios', 'salud', 'combustible', 'comida'].map((id) => sinSuUnidad(id)), ['2027 +8dic 2026 +12,5', 'según Un médico de ejemplo2027 de 1000 a 50002026 1800', 'dic 2026 +20', '2027 de −4 a +1,52023 −3,5']);
  assert.match(limpio(ver('comida')), /Lo último, oct 2026: −7 % contra el mismo mes, papa y arroz de ejemplo\./); assert.match(limpio(ver('comida', { x: hace(con('comida', { ultimo: { ...PIEZA.cajas.find((c) => c.id === 'comida').ultimo, que: 'Todo el país' } })) })), /contra el mismo mes, todo el país\./); assert.doesNotMatch(limpio(ver('precios')), /Lo último, /);
  const feb = hace(PIEZA, '2027-02-02'); assert.equal(sinSuUnidad('precios', feb), '2017 5'); // ya no vale ni lo que se esperaba ni lo último; el día en que vence, sí
  const suya = hace(con('comida', { ultimo: { ...PIEZA.cajas.find((c) => c.id === 'comida').ultimo, dice: 'Hasta octubre, 7 % menos que antes.' } })); assert.match(limpio(ver('comida', { x: suya })), /Hasta octubre, 7 % menos que antes\./); assert.doesNotMatch(limpio(ver('comida', { x: suya })), /Lo último, /); // si trae su frase, va entera
  assert.match(sinSuUnidad('precios', hace(PIEZA, '2027-02-01')), /dic 2026 \+12,5/);
});

test('la caja que solo tiene frase lleva su frase, en el dibujo y al oído, y ninguna cifra suelta', () => {
  const lluvia = boton(ver(), 'lluvia'); assert.equal(limpio(lluvia), 'Lluvia en el nortePodría llover más que en 1998.'); assert.equal(limpio(boton(ver(null, { mide: FONO }), 'lluvia')), 'Lluvia. Podría llover más que en 1998.');
  assert.doesNotMatch(ver('lluvia'), /class="arr-historia"/); assert.match(limpio(ver('lluvia')), /Podría llover más que en 1998\./);
  const ULTIMO = { valor: 90, unidad: 'mm en un solo día', mes: '2026-12', que: 'en un pueblo de ejemplo', quien: 'Un servicio de ejemplo', fecha: '2026-12-28', url: 'https://example.org/ser', vence: '2027-03-31' }, x = hace(con('lluvia', { ultimo: ULTIMO })), h = ver('lluvia', { x }); // lo ya contado va con su mes y sin vara: el récord está en la frase
  assert.equal(limpio(boton(h, 'lluvia')), 'Lluvia en el nortePodría llover más que en 1998.dic 2026 90'); assert.doesNotMatch(boton(h, 'lluvia'), /arr-barra/); assert.equal(limpio(boton(ver('lluvia', { x, mide: FONO }), 'lluvia')), 'Lluvia. Podría llover más que en 1998. dic 2026, 90.');
  assert.match(limpio(h), /Lo último, dic 2026: 90 mm en un solo día, en un pueblo de ejemplo\./); assert.doesNotMatch(h, /class="arr-historia"/);
});

test('la caja que no tiene cifra para este año se ve distinta, y la clave lo dice; la que no viene de El Niño, también', () => {
  const grises = (h) => [...h.matchAll(/<button[^>]*class="arr-caja[^"]*arr-de-otros-anos[^"]*" data-caja="([^"]+)"/g)].map(([, id]) => id), sin = PIEZA.cajas.filter((c) => !c.esperado).map((c) => c.id);
  assert.ok(sin.includes('combustible') && sin.length < 5); assert.deepEqual(grises(ver()).sort(), [...sin].sort());
  const vencida = hace(con('calor', { esperado: { ...PIEZA.cajas.find((c) => c.id === 'calor').esperado, vence: { fecha: '2026-12-31' } } })); assert.deepEqual(grises(ver(null, { x: vencida })).sort(), ['calor', ...sin].sort());
  assert.match(trozo(ver(), 'arr-clave'), /solo cifras de otros años\s*no viene de El Niño$/); assert.equal((ver().match(/arr-afuera/g) ?? []).length, 1);
  const todas = hace({ ...PIEZA, cajas: PIEZA.cajas.filter((c) => c.esperado) }); assert.doesNotMatch(trozo(ver(null, { x: todas }), 'arr-clave'), /otros años|no viene/);
});

test('la pesca, las fábricas y la economía llevan los dos años de este El Niño y el de 1998; con uno solo, el de 1998 parecería peor', () => {
  const filas = (x, id) => [...boton(ver(null, { x }), id).matchAll(/<rect class="(arr-\w+)" width[^>]*><\/svg><i>(\d+)<\/i> (?:<b>)?([^<]+)</g)].map(([, clase, ano, v]) => [ano, v, clase]), partes = PIEZA.cajas.find((c) => c.id === 'pbi').partes.filter((p) => p.ano !== 2026);
  const otro = { ...partes.at(-1), ano: 2026, esperado: true, total: 1.3, pesca: 0.6, fabricas: 0.5 }, x = hace(con('pbi', { partes: [...partes.slice(0, -1), otro, partes.at(-1)] })), sin = hace(con('pbi', { partes }));
  assert.deepEqual(filas(x, 'pbi'), [['2026', '−1,3', 'arr-espera'], ['2027', 'de −1,1 a −1,9', 'arr-espera'], ['1998', '−2', 'arr-antes']]);
  assert.deepEqual(['pesca', 'industria'].map((id) => filas(x, id).slice(0, 1)), [[['2026', '−0,6', 'arr-espera']], [['2026', '−0,5', 'arr-espera']]]); assert.deepEqual(['pesca', 'industria'].map((id) => filas(x, id).length), [3, 3]);
  const empleo = (m) => hace(con('pobreza', { esperado: { ...PIEZA.cajas.find((c) => c.id === 'pobreza').esperado, cuando: '2027', valor: -20000, otroAno: { valor: -81000, cuando: '2026' } }, ...m }));
  assert.deepEqual(filas(empleo(), 'pobreza').slice(0, 2).map(([ano, cifra]) => [ano, cifra].join(' ').replace(/\u00a0/g, ' ')), ['2026 −81 000', '2027 −20 000']);
  const bajo = (m, x = empleo(m)) => boton(ver(null, { x }), 'pobreza').match(/<small[^>]*>[^<]*</g).map((t) => limpio(`${t}/small>`)), de = (quien) => ({ nombre: 'Empleos de algo', unidad: 'empleos, de todo tipo', esperado: { ...PIEZA.cajas.find((c) => c.id === 'pobreza').esperado, quien } });
  assert.deepEqual([bajo(de('Sociedad Nacional de Algo (SNA) y Otra Consultora, en Un Diario')), bajo({ ...de('Instituto'), unidad: 'puntos' }), bajo({ nombre: 'Empleos', unidad: 'empleos', esperado: undefined, antes: PIEZA.cajas.find((c) => c.id === 'pesca').antes })], [['según la Sociedad Nacional de Algo'], ['puntos'], ['empleos']]); // si el nombre ya dice la unidad, va quién lo calcula
  assert.match(boton(ver(null, { x: empleo({ ...de('Instituto'), nombre: 'Empleos' }) }), 'pobreza'), /visually-hidden">\. Empleos, empleos, de todo tipo</); // y la unidad queda para quien escucha
  const suya = hace({ ...PIEZA, cajas: [...x.cajas.values()].map(({ otroAno, ...c }) => (c.id === 'pesca' ? { ...c, esperado: { ...c.esperado, otroAno: { valor: -0.9, cuando: '2026' } } } : c)) }); assert.equal(filas(suya, 'pesca').find(([ano]) => ano === '2026')[1].replace(/\u00a0/g, ' '), '−0,9'); // el que trae su otro año no lo toma de la economía
  const enPct = hace({ ...PIEZA, cajas: [...x.cajas.values()].map((c) => (c.id === 'pesca' ? { ...c, otroAno: undefined, unidad: '%' } : c)) }); assert.deepEqual(filas(enPct, 'pesca').map(([ano]) => ano), ['2027', '1998']); // en otra unidad no va al lado
  for (const id of ['pbi', 'pesca', 'industria']) assert.deepEqual(filas(sin, id).map(([ano]) => ano), ['2027', '1998']);
  const pesca = ver('pesca', { x }); assert.match(limpio(pesca.match(/class="arr-historia"[\s\S]*?<\/ul>/)[0]), /2026−0,6 ?2027/); assert.match(boton(ver('pesca', { x }), 'pesca'), /<small>puntos del PBI<[\s\S]*visually-hidden">\. Pesca: lo que le quita a la economía del país, en puntos</); assert.match(limpio(boton(ver('pesca', { x, mide: FONO }), 'pesca')), /^Pesca\. Pesca: lo que le quita a la economía del país, en puntos; 2026, −0,6; 2027, /);
  assert.match(limpio(pesca), /Las cifras: 2027, 2026, 1998 y 1983, el Banco de ejemplo\./); // y de quién es cada uno
  const vencido = hace(con('pbi', { partes: x.cajas.get('pbi').partes, esperado: { ...PIEZA.cajas.find((c) => c.id === 'pbi').esperado, vence: { fecha: '2026-12-31' } } })); assert.deepEqual(filas(vencido, 'pesca').map(([ano]) => ano), ['2027', '1998']);
});

test('los miles van con espacio y solo desde cinco cifras, como en las frases', () => {
  assert.deepEqual([271279, 20000, 4000, 1234567, -44000, 12.5, 999].map((valor) => D.fue({ valor }).replace(/\u00a0/g, '_')), ['271_279', '20_000', '4000', '1_234_567', '−44_000', '12,5', '999']);
});

test('un rango va siempre entero, también cuando un banco dice que baja y otro que sube', () => {
  const dice = (id) => D.seEspera(m.cajas.get(id)); assert.deepEqual(['salud', 'comida', 'pbi', 'calor', 'pesca'].map(dice), ['de 1000 a 5000', 'de −4 a +1,5', 'de −1,1 a −1,9', 'más de 40', '−0,2']);
  const barras = (id) => [...boton(ver(), id).matchAll(/arr-espera( arr-hasta)?" width="([\d.]+)%"/g)].map(([, , w]) => Number(w)); assert.deepEqual([barras('salud'), barras('comida'), barras('pesca')], [[100, 20], [100, 0], [50, 50]]); // lo seguro, lleno; hasta dónde podría llegar, más claro
});

test('en un teléfono cada caja lleva una palabra, y sus cifras se oyen; con la pantalla ancha, las lleva escritas', () => {
  const fono = boton(ver(null, { mide: FONO }), 'agroexport'); assert.deepEqual([seLee(fono), limpio(fono)], ['Fruta', 'Fruta. Fruta y verdura de ejemplo para vender afuera, % de toneladas contra lo esperado; 2027, −20; 2024, −10']);
  const ancha = boton(ver(), 'agroexport'); assert.deepEqual([seLee(ancha), limpio(ancha).slice(seLee(ancha).length)], ['Fruta para exportar% de toneladas contra lo esperado2027 −202024 −10', '. Fruta y verdura de ejemplo para vender afuera, % de toneladas contra lo esperado']); // lo que va cortado se oye entero
  assert.equal(limpio(boton(ver(), 'comida')).startsWith('Producción del campo%'), true); assert.doesNotMatch(ver(), /<button[^>]*data-caja[^>]*aria-label/); // el nombre entero, si cabe; lo que se oye empieza por lo que se lee
  const LARGA = '% de toneladas contra lo esperado sin El Niño', x = hace(con('agroexport', { unidad: LARGA })), h = ver('agroexport', { x }); // la que no cabe se corta en una palabra, y entera se lee al tocar la caja
  assert.match(limpio(boton(h, 'agroexport')), /^Fruta para exportar% de toneladas2027/); assert.ok(limpio(h).includes(`afuera ${LARGA}`));
});

test('al contar cómo baja, cada columna espera entera antes de que se llenen los tubos, y al final no queda nada tapado', () => {
  const ver2 = (hasta, mide = MIDE) => ver(null, { mide, dura: { hasta, corre: hasta < 12 } }).match(/class="arr-velo"[^>]*><rect ([xy])="([\d.]+)%"/)?.slice(1) ?? null, va = Array.from({ length: 121 }, (_, i) => V.frente(i / 120, 5, 15));
  assert.ok(va.every((v, i) => !i || v >= va[i - 1])); assert.deepEqual([va[0], va.at(-1)], [15, 100]); assert.deepEqual([ver2(0)[0], ver2(0, FONO)[0], ver2(11.9)[0], ver2(12)], ['x', 'y', 'x', null]);
  for (const k of [0, 1, 2, 3, 4]) { const fin = k * (15 + 25 / 4) + 15; assert.ok(va.filter((v) => Math.abs(v - fin) < 1e-9).length >= 10, `columna ${k}`); }
  assert.match(ver(null, { mide: { ...MIDE, quieto: false } }), /▶ Ver paso a paso/); assert.doesNotMatch(ver(), /paso a paso/);
});

test('todo lo dibujado está en la tabla con su fuente, y debajo van las de la caja que se mira y cuántas más hay', () => {
  const [cajas, flechas] = [...ver().matchAll(/<tbody>([\s\S]*?)<\/tbody>/g)].map(([, x]) => x.match(/<tr>[\s\S]*?<\/tr>/g)); assert.deepEqual([cajas.length, flechas.length], [PIEZA.cajas.length, PIEZA.flechas.length]);
  assert.equal(limpio(cajas.find((x) => x.includes('Carreteras'))), 'Carreteras destruidas, kms/d1998: 700. Ministerio de ejemplo'); assert.ok(flechas.every((x, i) => /<a href/.test(x) && x.includes(PIEZA.flechas[i].quien))); assert.match(limpio(flechas.find((x) => x.includes('dengue'))), /^Lluvia en el norte y Calor en la ciudadCasos de dengue/);
  const todas = new Set([...PIEZA.cajas.flatMap((c) => c.fuentes), ...PIEZA.flechas].map((x) => x.url)).size; assert.equal(limpio(ver('salud').match(/Fuentes: [\s\S]*?<\/p>/)[0]), `Fuentes: Un médico de ejemplo; Ministerio de ejemplo, y ${todas - 2} más en la tabla.`);
});

test('una caja de la economía dice qué son sus puntos mientras quite; si algún año sumara, son puntos y nada más', () => {
  const titulo = (id, m = {}) => limpio(ver(id, { x: hace(con(id, m)) }).match(/<div class="arr-otras"><h3>([\s\S]*?)<\/h3>/)[1]), suya = (id) => PIEZA.cajas.find((c) => c.id === id), QUITA = 'a la economía del país, en puntos';
  assert.deepEqual([titulo('pesca'), titulo('industria'), titulo('pbi').split(', según')[0]], [`Pesca: lo que le quita ${QUITA}`, `${suya('industria').nombre}: lo que le quitan ${QUITA}`, `${suya('pbi').nombre} puntos del PBI, por El Niño`]);
  assert.deepEqual([{ esperado: { ...suya('pesca').esperado, valor: 0.1 } }, { antes: { ...suya('pesca').antes, valor: 0.1 } }].map((m) => titulo('pesca', m)), ['Pesca puntos del PBI', 'Pesca puntos del PBI']);
  assert.match(ver(), /<th scope="row">Pesca: lo que le quita a la economía del país, en puntos<\/th>/);
});

test('lo que una caja pesa en la economía va antes de sus barras, y el resto de su frase debajo, sin cambiar una palabra', () => {
  const PESA = 'La pesca es menos de 1 de cada 100 soles de lo que produce el país: por eso le quita 0,1 puntos.', SIGUE = 'En 2026 habría producido 36 % menos.';
  const suyo = (dice) => { const h = ver('pobreza', { x: hace(con('pobreza', { dice })) }), d = h.slice(h.indexOf('class="arr-otras"'), h.indexOf('De dónde le llega')), i = d.indexOf('class="arr-historia"'); assert.ok(i > 0); return [d.slice(d.indexOf('</h3>'), i), d.slice(i)].map((x) => [...x.matchAll(/<p data-desde="2">([^<]*)<\/p>/g)].map(([, t]) => t.replace(/\u00a0/g, ' ')).join('|')); };
  assert.deepEqual([`${PESA} ${SIGUE}`, PESA, SIGUE, `${SIGUE} ${PESA}`].map(suyo), [[PESA, SIGUE], [PESA, ''], ['', SIGUE], ['', `${SIGUE} ${PESA}`]]);
});

test('una cifra con condición va con ella o no va en la caja: la repetían como un hecho', () => {
  const dice = (x) => ({ dice: x, unidad: 'empleos', esperado: { ...PIEZA.cajas.find((c) => c.id === 'pobreza').esperado, cuando: '2027', valor: -20000, otroAno: { valor: -81000, cuando: '2026' } }, otrosEsperado: [], antes: undefined, otrosAntes: [] }), x = (t) => hace(con('pobreza', dice(t)));
  const suyas = (t) => [...boton(ver(null, { x: x(t) }), 'pobreza').matchAll(/<i>(20\d\d)<\/i>([\s\S]*?)<\/span>/g)].map(([, ano, v]) => `${ano} ${limpio(v)}`.replace(/\u00a0/g, ' ')), TARDE = 'Si la pesca de 2027 empieza tarde, 20 000 menos; 81 000 en 2026.';
  assert.deepEqual(['Serían 20 000 menos.', TARDE, 'Si llueve mucho, 20 000 menos.', 'Siembran menos y eso empieza tarde, dicen.', 'Si la cosecha empieza tarde, 20 000 menos.'].map(suyas), [['2026 −81 000', '2027 −20 000'], ['2026 −81 000', '2027 −20 000 si pescan tarde'], ['2026 −81 000'], ['2026 −81 000', '2027 −20 000'], ['2026 −81 000']]); // lo que empieza es la pesca y no otra cosa
  const h = ver('pobreza', { x: x(TARDE) }); assert.match(limpio(h.match(/class="arr-historia"[\s\S]*?<\/ul>/)[0]).replace(/\u00a0/g, ' '), /2027−20 000 si la pesca empieza tarde/); assert.match(limpio(h.slice(h.indexOf('<details'))).replace(/\u00a0/g, ' '), /2027: −20 000 si la pesca empieza tarde\./);
  const otra = ver('pobreza', { x: x('Si llueve mucho, 20 000 menos.') }); assert.doesNotMatch(limpio(otra.match(/class="arr-historia"[\s\S]*?<\/ul>/)[0]), /2027/); assert.match(otra.slice(otra.indexOf('<details')), /<td>Si llueve mucho, 20 000 menos\. </); // sin saber decirla en corto, la cifra se queda en su frase
  assert.match(limpio(boton(ver('pobreza', { x: x(TARDE), mide: FONO }), 'pobreza')).replace(/\u00a0/g, ' '), /2027, −20 000 si la pesca empieza tarde/); // y para quien escucha
});

test('quién lo dice va con su nombre, sin la sigla ni el diario en que salió, y el Banco Central se llama siempre igual', () => {
  assert.deepEqual(['Instituto de ejemplo (IDE), para un diario', 'ENFEN, comunicado 1', 'Banco Mundial, en un diario', 'Universidad de Lima, Observatorio', 'Fresh Fruit', 'BBVA Research, en un diario'].map(D.quienEs), ['el Instituto de ejemplo', 'el ENFEN', 'el Banco Mundial', 'la Universidad de Lima', 'Fresh Fruit', 'BBVA Research']);
  assert.equal(D.quienEs('BCP y Otros, en un diario'), 'el banco BCP y Otros'); // «el BCP» solo se leía como el BCRP
  const ultima = (que) => D.suAno({ mes: '2026-12', unidad: '% en 12 meses', que }); assert.deepEqual([ultima('Comida, en Un Lugar'), ultima('Comida, en un lugar'), ultima('en Un Lugar (Región), del 2 al 3'), ultima()], ['dic 2026, en Un Lugar', 'dic 2026', 'dic 2026', 'dic 2026']); // la de un solo lugar lo lleva con su fecha
  assert.deepEqual(['BCRP, en BBVA Research', 'Banco Central (BCRP), citado por el MEF', 'Banco Central de Reserva (BCRP), producción'].map(D.quienEs), ['el Banco Central', 'el Banco Central', 'el Banco Central']);
  const cifras = (id) => limpio(ver(id).match(/Las cifras: [\s\S]*?<\/p>/)?.[0]); assert.match(cifras('comida'), new RegExp(`2027, ${D.quienEs(PIEZA.cajas.find((c) => c.id === 'comida').otrosEsperado[0].quien)}`)); assert.deepEqual([cifras('salud'), cifras('lluvia')], ['Las cifras: 2027, Un médico de ejemplo; 2026, el Instituto de cifras de ejemplo; 2023, el Ministerio de ejemplo.', 'Las cifras: 2027 y 1998, Un servicio de ejemplo.']);
  assert.match(limpio(ver()), /puntos del PBI, por El Niño, según el Banco de ejemplo/); assert.doesNotMatch(ver(), /Las cifras: /); // la economía lleva el suyo al lado de la unidad
});

test('una cifra de unos meses dice cuáles: con el año solo se leía como de todo el año', () => {
  const de = (cuando, evento) => D.suAno({ cuando, evento, unidad: 'x' });
  assert.deepEqual(['enero y febrero de 2027', 'enero a noviembre de 2023', 'febrero de 1998', 'setiembre de 2026', 'verano de 2027', '2027', '1998, en un pueblo', '2026 y 2027'].map((x) => de(x)), ['ene y feb 2027', 'ene a nov 2023', 'feb 1998', 'set 2026', 'verano 2027', '2027', '1998', '2026-27']);
  const x = hace(con('precios', { esperado: { ...PIEZA.cajas.find((c) => c.id === 'precios').esperado, valor: 7, masDe: true, cuando: 'enero y febrero de 2027' } })); assert.match(seLee(boton(ver(null, { x }), 'precios')), /ene y feb 2027 más de \+7/);
});

test('la pesca va en lo que queda de cada 100, y no como dos caídas: en la caja, en corto; al abrirla y para quien escucha, qué cuenta', () => {
  const U = 'de cada 100 que producía el año antes de El Niño', pesca = PIEZA.cajas.find((c) => c.id === 'pesca'), x = hace(con('pesca', { unidad: U, esperado: { ...pesca.esperado, valor: 74, unidad: U, otroAno: { valor: 64, cuando: '2026' } }, antes: { ...pesca.antes, valor: 90, unidad: U }, otrosAntes: [{ ...pesca.antes, valor: 79, unidad: U, evento: '1982-83', cuando: '1983' }] }));
  const h = ver('pesca', { x }), caja = boton(h, 'pesca'), largos = (t) => [...t.matchAll(/class="arr-(espera|antes)" width="([\d.]+)%"/g)].map(([, que, w]) => [que, Number(w)]), historia = h.match(/<ul class="arr-historia">[\s\S]*?<\/ul>/)[0];
  assert.match(caja, /<small>si antes producía 100<\/small>/); assert.match(caja, /visually-hidden">\. Pesca: cuánto produce, si el año antes de El Niño producía 100</);
  assert.deepEqual(largos(caja), [['espera', 64], ['espera', 74], ['antes', 90]]); assert.deepEqual(largos(historia), [['antes', 79], ['antes', 90], ['espera', 64], ['espera', 74]]); // la barra entera son los 100: con 90 a todo lo ancho, parecería que no faltó nada
  assert.match(limpio(historia), /^1983 ?79 ?1998 ?90 ?2026 ?64 ?2027 ?74$/); assert.match(limpio(h.slice(h.indexOf('<table'))), /Pesca: cuánto produce, si el año antes de El Niño producía 100 ?2027: 74\. [^:]*1998: 90\./);
  assert.match(limpio(h.match(/class="arr-otras"><h3>[\s\S]*?<\/h3>/)[0].slice(18)), /^Pesca: cuánto produce, si el año antes de El Niño producía 100$/); assert.match(limpio(boton(ver('pesca', { x, mide: FONO }), 'pesca')), /2026, 64; 2027, 74; 1998, 90/);
  const deDos = hace(con('pesca', { esperado: { ...pesca.esperado, otroAno: { valor: -0.3, cuando: '2026' } }, otrosEsperado: [{ ...pesca.esperado, valor: -0.4, cuando: '2026', quien: 'Ministerio de ejemplo' }] })); assert.match(limpio(ver('pesca', { x: deDos })), /Las cifras: [^.]*2026, el Ministerio de ejemplo/);
  const sube = hace(con('pesca', { unidad: U, esperado: { ...pesca.esperado, valor: 125, unidad: U }, antes: { ...pesca.antes, valor: 90, unidad: U } })); assert.deepEqual(largos(boton(ver(null, { x: sube }), 'pesca')), [['espera', 100], ['antes', 72]]); // si produjera más que antes, tampoco se sale
});

test('lo que otros calculan del otro año va con ese año: su rango, su barra y de quién es cada cifra', () => {
  const pbi = PIEZA.cajas.find((c) => c.id === 'pbi'), otro = { ...pbi.otrosEsperado[0], valor: -1.3, cuando: '2026', quien: 'Ministerio de ejemplo, en Un diario' }, partes = [{ ano: 2026, total: 0.9, campo: 0.9, esperado: true }, { ano: 2027, total: 1.1, campo: 1.1, esperado: true }], conElOtro = (...mas) => hace(con('pbi', { partes, otrosEsperado: [...pbi.otrosEsperado, ...mas] }));
  const caja = (x) => limpio(boton(ver(null, { x }), 'pbi')).split('. ')[0], x = conElOtro(otro), h = ver('pbi', { x });
  assert.match(caja(x), /2026 de −0,9 a −1,3 ?2027 de −1,1 a −1,9 ?1998 −/); assert.match(caja(conElOtro()), /2026 −0,9 ?2027 de −1,1 a −1,9/); // lo de 2026 no toca el rango de 2027
  const [hasta, lleno] = [...boton(h, 'pbi').matchAll(/class="arr-espera(?: arr-hasta)?" width="([\d.]+)%"/g)].map(([, w]) => Number(w)); assert.ok(hasta > lleno, `${hasta} ${lleno}`);
  assert.match(limpio(h), /En 2026, 0,9 lo calcula [^;.]+; 1,3, el Ministerio de ejemplo\. En 2027, 1,1 lo calcula [^;.]+; 1,9, Otro banco de ejemplo\./); assert.doesNotMatch(limpio(ver('pbi', { x: conElOtro() })), /En 2026, 0,9 lo calcula/);
  assert.match(limpio(boton(ver('pbi', { x, mide: FONO }), 'pbi')), /2026, de −0,9 a −1,3; 2027, de −1,1 a −1,9/);
});

test('los años de las otras veces: dos medios años que comparten uno van juntos, y los demás con su nombre corto', () => {
  const medio = (x) => ({ cuando: x.includes('-') ? `octubre de ${x.split('-')[0]} a marzo de ${x.split('-')[1]}` : `abril a setiembre de ${x}` }), dice = (...l) => D.enQueAnos(l.map(medio)).replace(/\u2060/g, '');
  assert.equal(dice('1992', '1997-1998', '1998', '2015-2016', '2023-2024'), 'en 1992, dos veces entre 1997 y 1998, y en 2015-16 y 2023-24'); // la frase firmada
  assert.deepEqual([dice('1992'), dice('1992', '1997'), dice('1992', '1995', '1997'), dice('1997-1998', '1998'), dice('1997-1998', '1998', '2016')], ['en 1992', 'en 1992 y 1997', 'en 1992, 1995 y 1997', 'dos veces entre 1997 y 1998', 'dos veces entre 1997 y 1998, y en 2016']);
  assert.deepEqual([dice('1997', '1997-1998', '1998-1999'), dice('1997-1998', '1998', '2015-2016', '2016')], ['tres veces entre 1997 y 1999', 'dos veces entre 1997 y 1998, y dos veces entre 2015 y 2016']);
});

test('lo contado en un lugar y unos días lleva los dos, y el campo dice cuántos puntos le quita a la economía, que es lo que mide su línea', () => {
  const pueblo = (que) => D.suAno({ mes: '2026-12', unidad: 'mm en un solo día', que }); assert.deepEqual(['en Un Pueblo (Región), del 27 al 28 de diciembre', 'en Pueblo, del 3 al 4 de enero', 'en un pueblo, del 3 al 4 de enero'].map(pueblo), ['Un Pueblo, 27 al 28 dic', 'Pueblo, 3 al 4 ene', 'dic 2026']);
  const ULTIMO = { valor: 90, unidad: 'mm en un solo día', mes: '2026-12', que: 'en Un Pueblo, del 27 al 28 de diciembre', quien: 'x', url: 'https://example.org/x', vence: '2027-03-31' }; assert.match(limpio(ver('lluvia', { x: hace(con('lluvia', { ultimo: ULTIMO })) })), /Lo último, dic 2026: 90 mm en un solo día, en Un Pueblo, del 27 al 28 de diciembre\./); // de cerca cabe entero, una vez
  const pbi = PIEZA.cajas.find((c) => c.id === 'pbi'), partes = [{ ano: 1998, campo: 0.9 }, { ano: 2026, campo: 0.2, esperado: true }, { ano: 2027, campo: 0.6, esperado: true }].map((p) => ({ total: 1, pesca: 0.1, fabricas: 0.1, otros: 0.1, ...p })), x = hace(con('pbi', { partes })), dice = (caja) => limpio(ver(caja, { x })).match(/Con lo que pierde [^.]*\./)?.[0];
  assert.equal(dice('comida'), `Con lo que pierde el campo, la economía perdería 0,2 puntos en 2026 y 0,6 en 2027, según ${D.quienEs(pbi.esperado.quien)}.`); assert.deepEqual(['pesca', 'pbi', 'agroexport'].map(dice), [undefined, undefined, undefined]); // la pesca ya va en puntos
  const enPct = (frase) => limpio(ver('pesca', { x: hace({ ...PIEZA, cajas: PIEZA.cajas.map((c) => ({ ...c, ...(c.id === 'pbi' ? { partes } : c.id === 'pesca' ? { unidad: '% contra 2025', dice: frase } : {}) })) }) })).match(/la economía perdería 0,1 puntos/g)?.length;
  assert.deepEqual(['Bajaría 26 % contra 2025.', 'Es poca: por eso le quita 0,1 puntos.'].map(enPct), [1, undefined]); // en porcentaje sí los dice, salvo que su frase ya los traiga
});

test('el renglón no separa una cifra de su «%» ni parte un número largo', () => {
  assert.equal(D.entera('Cayó 3 % de 249 952 hectáreas, el 5 1998 y 2027.').replace(/\u00a0/g, '_'), 'Cayó 3_% de 249_952 hectáreas, el 5 1998 y 2027.');
  const DICE = 'Bajó 9 % en 2026.', h = ver('pesca', { x: hace(con('pesca', { dice: DICE })) }); assert.ok(h.includes('Bajó 9\u00a0% en 2026.') && !h.includes(DICE));
});

// --- Cómo se adapta el campo ------------------------------------------------------------------------------------------------

const VENCE = { fecha: '2027-03-31', que: 'x' }, suFuente = (quien, fecha = '2026-07-05') => [{ quien, fecha, url: `https://example.org/${encodeURIComponent(quien)}`, cita: 'x' }];
const HECHOS = [
  { id: 's', grupo: 'haciendo', hace: 'agricultores', clase: 'encuesta', dice: 'En mayo de 2026 pensaban sembrar 44 % menos trigo, y 1,5 % menos en 2025.', caja: 'comida', vence: VENCE, fuentes: suFuente('Un ministerio, Encuesta de ejemplo, en Un diario') },
  { id: 'a', grupo: 'haciendo', hace: 'agricultores', clase: 'lo dice', dice: 'Según su gremio, 30 de ellos cambian.', caja: 'comida', vence: VENCE, fuentes: suFuente('Un gremio') },
  { id: 'b', grupo: 'haciendo', hace: 'empresas', clase: 'lo dice', dice: 'Según su gremio, ya cosecharon.', caja: 'agroexport', vence: { ...VENCE, fecha: '2027-01-05' }, fuentes: suFuente('Un gremio') },
  { id: 'c', grupo: 'cuesta', hace: 'empresas', clase: 'lo dice', dice: 'Según su gremio, cuesta 70 000 dólares por hectárea.', caja: 'agroexport', vence: VENCE, fuentes: suFuente('Un gremio') },
  { id: 'd', grupo: 'otras-veces', hace: 'agricultores', clase: 'lo dice', dice: 'En 1998 salieron 650 mil toneladas.', cuando: '1998', fuentes: [...suFuente('Un banco, cuadro 1', '2000'), { ...suFuente('Un banco, cuadro 2', '1999-02')[0] }, { ...suFuente('Otro nombre', '2000')[0], url: suFuente('Un banco, cuadro 1')[0].url }, ...suFuente('Una agencia', '1999-02')] },
];
const conHechos = (hoy = HOY, mas = {}) => M.prepara({ arrastre: [PIEZA], adaptacion: [{ firma: 'x', hechos: HECHOS, ...mas }] }, hoy);
/** Cada fila de la pantalla: desde qué nivel de texto se lee, su título y lo que dice cada columna. */
const susFilas = (h) => [...h.matchAll(/<div class="adp-fila" data-desde="(\d)"><h3>([^<]*)<\/h3><div>([\s\S]*?)<\/div><div>([\s\S]*?)<\/div><\/div>/g)].map(([, n, titulo, ...lados]) => [n, titulo, ...lados.map(limpio)]);

test('cómo se adapta el campo: agricultores y empresas en su columna, y lo que cuesta cambiar se lee hasta con el mínimo de texto', () => {
  assert.deepEqual(susFilas(ver(null, { x: conHechos() })), [
    ['2', 'Qué están haciendo', 'AgricultoresSegún su gremio, 30 de ellos cambian. Un gremio, 5 jul 2026', 'EmpresasSegún su gremio, ya cosecharon. Un gremio, 5 jul 2026'],
    ['1', 'Lo que cuesta cambiar', '', 'EmpresasSegún su gremio, cuesta 70 000 dólares por hectárea. Un gremio, 5 jul 2026'],
    ['2', 'Lo que pasó otra vez', 'AgricultoresEn 1998 salieron 650 mil toneladas. Un banco, 2000, Un banco, feb 1999; Una agencia, feb 1999', ''], // cada quien una vez; su nombre en la segunda fecha solo se oye
  ]);
  const fuertes = (h) => [...h.slice(h.indexOf('adp-panel')).matchAll(/<strong>([^<]*)</g)].map(([, x]) => x.replace(/\u00a0/g, ' '));
  assert.deepEqual(fuertes(ver(null, { x: conHechos() })), ['44 %', '1,5 %']); // los años no son cifras, y lo que dice un gremio no va tan firme como lo contado
});

test('cuánto se sembró va antes y con su propio título: debajo de «¿Cómo se adapta?» se leía como que sembraron menos por El Niño', () => {
  const siembra = (x, caja = null) => limpio(ver(caja, { x }).match(/<section class="[^"]*adp-siembra" data-desde="2">[\s\S]*?<\/section>/)?.[0]), h = ver(null, { x: conHechos() });
  assert.equal(siembra(conHechos()), '¿Cuánto se sembró?En mayo de 2026 pensaban sembrar 44 % menos trigo, y 1,5 % menos en 2025. Un ministerio, en Un diario, 5 jul 2026'); assert.ok(h.indexOf('¿Cuánto se sembró?') < h.indexOf('¿Cómo se adapta el campo?'));
  assert.match(siembra(conHechos(), 'comida'), /^¿Cuánto se sembró\?Lo que toca al campo/); assert.doesNotMatch(siembra(conHechos(), 'agroexport'), /Lo que toca/);
  const solo = (si) => ver(null, { x: conHechos(HOY, { hechos: HECHOS.filter((x) => (x.id === 's') === si) }) }); assert.deepEqual([solo(true), solo(false)].map((x) => ['¿Cuánto se sembró?', '¿Cómo se adapta el campo?'].map((t) => x.includes(t))), [[true, false], [false, true]]);
  const contado = conHechos(HOY, { hechos: HECHOS.map((x) => (x.id === 'd' ? { ...x, clase: 'medido' } : x)) }); assert.doesNotMatch(siembra(contado), /650/); assert.equal(susFilas(ver(null, { x: contado })).length, 3); // lo contado de otra vez no es lo sembrado ahora
});

test('lo que hacen caduca con la página abierta, lo que pasó otra vez no; sin firma no sale nada', () => {
  const titulos = (x) => susFilas(ver(null, { x })).map(([, t, ...lados]) => [t, ...lados.map(Boolean)]);
  assert.deepEqual(titulos(conHechos('2027-01-05'))[0], ['Qué están haciendo', true, true]); assert.deepEqual(titulos(conHechos('2027-01-06'))[0], ['Qué están haciendo', true, false]);
  const suya = (fecha) => M.prepara({ arrastre: [PIEZA], adaptacion: [{ firma: 'x', hechos: HECHOS.map((h) => (h.vence ? { ...h, vence: { ...VENCE, fecha } } : h)) }] }, HOY);
  assert.deepEqual([titulos(suya('2026-12-31')), titulos(suya(HOY)).length], [[], 3]); // solo con lo de otra vez no se sabe cómo se adaptan hoy
  for (const x of [conHechos(HOY, { firma: null }), conHechos(HOY, { hechos: [] }), m]) assert.doesNotMatch(ver(null, { x }), /adp-panel/);
});

test('al tocar una caja se marca lo que le toca y lo demás se queda; a una que no tiene nada no se le promete', () => {
  const marca = (caja) => { const h = ver(caja, { x: conHechos() }); return [trozo(h, 'adp-marca'), [...h.matchAll(/<li( class="adp-suyo")?>([^<]{0,12})/g)].filter(([, si]) => si).map(([, , t]) => t), susFilas(h).length]; };
  assert.equal(marca('comida')[0], 'Lo que toca al campo'); assert.deepEqual(marca('agroexport'), ['Lo que toca a la fruta para exportar', ['Según su gre', 'Según su gre'], 3]);
  const deTodo = conHechos(HOY, { hechos: HECHOS.map((h) => ({ ...h, caja: 'pbi' })) });
  assert.deepEqual([marca('pesca'), marca(null), trozo(ver(null, { x: deTodo }), 'adp-marca')], [['', [], 3], ['', [], 3], '']); // sin tocar nada se ve la economía, y no es que se haya elegido
});
