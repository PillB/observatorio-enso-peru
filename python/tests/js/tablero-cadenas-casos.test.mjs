// «En la chacra», los próximos meses: qué pasaría con lo que se siembra y con lo que crece, con tres calores que ya se vieron. Datos de ejemplo.
import test from 'node:test';
import assert from 'node:assert/strict';

const de = (m) => import(new URL(`../../../public/assets/js/tablero/cadenas/${m}.js`, import.meta.url));
const [{ enCamino, prepara, suyo }, dice, { cabezas, maquina, traza }, { calendario, calores, clave, tabla }, { alLugar, alTocar, aQuieto, pagina, QUIETO }, { conDocumento }] = await Promise.all(['casos-modelo', 'casos-dice', 'casos-siembras', 'casos-vistas', 'casos', 'pantalla'].map(de));

// --- El ejemplo: 15 °C y 4, 7 y 13 % por grado ------------------------------------------------------------------------------

const NADA = { pct: 0, menos: 0, mas: 0, alMenos: false }, con = (valor, mas = {}) => ({ valor, sobre: Math.round(10 * (valor - 15)) / 10, ...NADA, ...mas });
const siembra = (lugar, nombre, mes, parte, da) => ({ lugar, nombre, parte, siembra: `2027-0${mes}`, cosecha: `2027-${mes + 5}`, desde: `2027-0${mes + 1}-07`, hasta: `2027-0${mes + 2}-11`, usual: da[0].valor, da });
const BARRANCA = [siembra('1502', 'Barranca', 7, 30, [con(13.7), con(14.2), con(15.9, { pct: -6.3, menos: -3.6, mas: -11.7 })]), siembra('1502', 'Barranca', 5, 10, [con(14.5), con(16, { pct: -7, menos: -4, mas: -13 }), con(19, { pct: -28, menos: -16, mas: -52 })])];
const ICA = [siembra('1101', 'Ica', 5, 44, [con(11), con(13), con(15.4, { pct: -2.8, menos: -1.6, mas: -5.2 })]), siembra('1101', 'Ica', 7, 2, [con(10), con(11), con(12)])];
const JUNTAS = [{ lugar: '1101', nombre: 'Ica', parte: 46, da: [NADA, NADA, { pct: -2.7, menos: -1.5, mas: -5, alMenos: false }] }, { lugar: '1502', nombre: 'Barranca', parte: 40, da: [NADA, { pct: -1.8, menos: -1, mas: -3.3, alMenos: false }, { pct: -11.7, menos: -6.7, mas: -21.8, alMenos: false }] }];
const AHORA_ = { desde: '2026-11-30', hasta: '2026-12-27', entonces: [{ desde: '1997-11-30', hasta: '1997-12-27' }, { desde: '1982-11-30', hasta: '1982-12-27' }], lugares: [{ lugar: '1502', nombre: 'Barranca', da: [7, 3.7, 3.6] }] };
const comun = { nombres: ['usual', '1998', '1983'], firma: 'Alguien', fuente: { institucion: 'SENAMHI', url: 'https://ejemplo.pe/n' } };
const regla = (alimento, limite, variable, casos, mas = {}) => ({ regla: `${alimento}-calor`, alimento, etapa: 'cuando florece', variable, limite, unidad: '°C', pierde: null, quePasa: 'Cuajan menos flores.', estudio: { cita: 'Alguien 2020', lugar: 'Lima', url: 'https://ejemplo.pe/1' }, fuente: { institucion: 'Otra', url: 'https://ejemplo.pe/o' }, hasta: '2026-12-27', lugares: [], cosechas: [], casos, ...mas });
const PAPA = (mas = {}) => regla('papa', 15, 'minima', { ...comun, ahora: AHORA_, cosechas: [...ICA, ...BARRANCA], juntas: JUNTAS, ...mas }, { pierde: { pct: -7, menos: -4, mas: -13 } });
const mes = (m, ...da) => ({ mes: `2027-0${m}`, da });
/** Límite 22. Sullana lo pasa siempre; Camaná, un mes más que de costumbre; Ica, dos; Arequipa, nunca, y en marzo no hay cebolla ahí. */
const lugarDe = (lugar, nombre, valores) => ({ lugar, nombre, valores, pasa: [0, 1, 2].map((i) => valores.filter((v) => v.da[i] - 22 > 0.9).map((v) => v.mes)) });
const MESES = [lugarDe('0401', 'Arequipa', [mes(1, 17, 18, 19), mes(2, 17, 18, 19)]), lugarDe('2006', 'Sullana', [mes(1, 25, 26, 26), mes(2, 25, 24, 26), mes(3, 24, 24, 26)]), lugarDe('0402', 'Camaná', [mes(1, 23, 24, 25), mes(2, 23, 24, 24), mes(3, 21, 22.5, 24)]), lugarDe('1101', 'Ica', [mes(1, 23, 24, 26), mes(2, 21, 21, 24), mes(3, 20, 21, 23.5)])];
const CEBOLLA = regla('cebolla', 22, 'media', { ...comun, meses: MESES });
const SON = [{ id: 'papa', nombre: 'Papa' }, { id: 'cebolla', nombre: 'Cebolla' }, { id: 'limon', nombre: 'Limón' }];
const DEPTOS = [['15', 'Lima'], ['11', 'Ica'], ['04', 'Arequipa'], ['20', 'Piura']].map(([lugar, nombre]) => ({ lugar, nombre }));
/** De cada 100 kg de cebolla, 60 de Arequipa, 20 de Camaná, 15 de Ica y 5 de Sullana; de papa, 30 de Barranca, y de Ica no se sabe. Dos semanas, y una sin dato. */
const SEMANAS = ['2026-07-05', '2026-12-27'], entra = (lugar, t) => ({ lugar, serie: [t, null] });
const deLima = (id, l) => ({ nodo: `abasto-${id}`, semanas: SEMANAS, sinLugar: [20, 0], departamentos: DEPTOS.map((d, i) => ({ ...d, serie: [i ? 0 : 180, null] })), provincias: l });
const ORIGENES = [deLima('papa', [entra('1502', 60)]), deLima('cebolla', [entra('0401', 120), entra('0402', 40), entra('1101', 30), entra('2006', 10)])];
const doc = (limites = [PAPA(), CEBOLLA], origenes = ORIGENES) => ({ limites, origenes });
const estado = (alimento, caso = {}, limites) => ({ caja: { isConnected: true }, alimento, proximos: prepara(doc(limites), SON), caso: { ...QUIETO, ...caso }, turno: null });
const suya = (id, limites) => prepara(doc(limites), SON).l.find((f) => f.id === id);
const sinMarcas = (x) => String(x).replace(/<[^>]+>/g, ' ').replace(/[\s\u00a0]+/g, ' ');
const M = { alto: 200, aire: 20, letra: 16, ancha: true }, ver = (alimento, caso, limites) => String(pagina(estado(alimento, caso, limites), M));
const nombres = (f) => f.lugares.map((x) => x.nombre);

// --- Qué se cuenta ----------------------------------------------------------------------------------------------------------

test('van los alimentos que traen los tres calores; sin ninguno, la vista no se ofrece', () => {
  assert.deepEqual(prepara(doc(), SON).l.map((f) => [f.id, f.enSiembras]), [['papa', true], ['cebolla', false]]);
  const sin = { ...CEBOLLA, casos: undefined };
  assert.equal(prepara(doc([sin]), SON), null); assert.equal(prepara({ ...doc(), limites: undefined }, SON), null);
  assert.equal(prepara(doc([PAPA({ cosechas: [] }), { ...CEBOLLA, casos: { ...comun, meses: [] } }]), SON), null); // ya no queda nada que pueda cambiar
  assert.equal(suya('cebolla', [sin, CEBOLLA]).regla, CEBOLLA); // de dos reglas, la que los trae
});

test('primero va donde más cambiaría lo que llega a Lima, y el orden es el mismo con los tres', () => {
  assert.deepEqual(nombres(suya('papa')), ['Barranca', 'Ica']);
  assert.deepEqual(nombres(suya('cebolla')), ['Ica', 'Camaná', 'Arequipa', 'Sullana']); // 2 meses más por 15 kg, 1 por 20, y ninguno: Arequipa manda 60, y Sullana, 5
  const menos = ORIGENES.map((o) => ({ ...o, provincias: o.provincias.map((p) => (p.lugar === '1101' ? entra('1101', 10) : p)) }));
  assert.deepEqual(nombres(prepara(doc(undefined, menos), SON).l[1]).slice(0, 2), ['Camaná', 'Ica']); // con 5 kg, los dos meses más de Ica pesan menos que uno de Camaná
  assert.deepEqual(suya('papa').lugares[0].siembras.map((s) => s.siembra), ['2027-05', '2027-07']);
});

test('cada provincia dice cuánto manda a Lima; la que el documento no nombra manda menos de 2', () => {
  const [barranca, ica] = suya('papa').lugares; assert.deepEqual([barranca, ica].map(dice.manda), ['30 de cada 100\u00a0kg', 'menos de 2']);
  assert.deepEqual([0.4, 1.6].map((manda) => dice.manda({ manda })), ['1 de cada 100\u00a0kg', '2 de cada 100\u00a0kg']);
  assert.match(sinMarcas(ver('papa')), /Manda, de la papa que entró a Lima de julio a diciembre Menos, como en 1998 Menos, como en 1983 Barranca 30 de cada 100 kg , como en 1998, 1 a 3 % menos , como en 1983, 7 a 22 % menos Ica menos de 2 , como en 1998, 0 % menos , como en 1983, 2 a 5 % menos/);
  assert.doesNotMatch(sinMarcas(ver('papa')), /provincias con barra|juntas/); // «30 de cada 100 kg», entre todas, se leía como lo que le faltará a Lima
  assert.equal(prepara({ ...doc(), origenes: [] }, SON).l[0].lugares[0].manda, null); // sin los orígenes no se sabe, y no se rompe
});

/** Como viene en el documento: lo que mezcla valle y sierra lo dice el límite de hoy. */
const conSierra = (r, ...l) => ({ ...r, lugares: l.map((lugar) => ({ lugar, altura: 'costa y sierra' })) });
test('de una provincia que mezcla valle y sierra no se dice que queda como cada año, ni se puede escoger', () => {
  const papa = [conSierra(PAPA(), '1502')], h = ver('papa', {}, papa); // Barranca es la que más perdería
  assert.deepEqual(nombres(suya('papa', papa)), ['Ica', 'Barranca']); assert.match(h, /data-sitio-caso="1101" aria-pressed="true"/); assert.doesNotMatch(h, /data-sitio-caso="1502"/);
  assert.match(sinMarcas(h), /Barranca 30 de cada 100 kg costa y sierra /);
  const valle = [{ ...PAPA(), lugares: [{ lugar: '1502', altura: 'valle' }] }]; assert.match(sinMarcas(ver('papa', {}, valle)), /Barranca 30 de cada 100 kg, solo el valle , como en 1998, 1 a 3 %/); assert.match(ver('papa', {}, valle), /data-sitio-caso="1502" aria-pressed="true"/); // su valle aparte sí dice algo
  const cebolla = [conSierra(CEBOLLA, '1101', '0401')], f = suya('cebolla', cebolla), t = String(calendario(f, '0402', { de: 0, k: 2, t: 1 }, 20)), ica = t.split('<tr').find((x) => x.includes('<b>Ica</b>'));
  assert.deepEqual(nombres(f), ['Camaná', 'Sullana', 'Ica', 'Arequipa']);
  assert.match(sinMarcas(ica), /Ica 15 de cada 100 kg; costa y sierra costa y sierra $/); assert.doesNotMatch(ica, /<button|cas-pasa|más de lo que|<svg/); // ni grados: sin barras, 4 de 4 lectores entendieron que ahí no hay problema de calor
  assert.equal(dice.segunda(f, f.lugares[0], 2), 'Con calor como el de 1983, haría demasiado calor algún mes en las 2 provincias de la costa, que mandan 25 de cada 100\u00a0kg.');
  assert.equal(prepara(doc([conSierra(CEBOLLA, '0401', '2006', '0402', '1101')]), SON), null); // si todas mezclan, no hay de qué hablar
});

test('sin la cifra de todas, el titular habla de una misma siembra en los dos años, aunque en 1998 otra perdiera más', () => {
  const pierde = (v) => con(16, { pct: -v, menos: -v, mas: -v }), una = siembra('1502', 'Barranca', 5, 10, [con(14), pierde(2), pierde(30)]), otra = siembra('1502', 'Barranca', 7, 30, [con(14), pierde(9), pierde(5)]);
  const f = suya('papa', [PAPA({ cosechas: [una, otra], juntas: undefined })]);
  assert.match(dice.titular(f, f.lugares[0]).join(''), /sembrada en mayo rendiría 2\u00a0% menos con noches como las de El Niño de 1998, y 30\u00a0% menos/);
});

test('el titular trae los dos años, toque lo que toque: con uno solo, ese se leía como el que viene', () => {
  const f = suya('papa'), [barranca, ica] = f.lugares;
  assert.equal(dice.titular(f, barranca).join(''), 'En Barranca, región Lima, la hectárea rendiría de 1 a 3\u00a0% menos con noches como las de El Niño de 1998, y de 7 a 22\u00a0% menos con las de El Niño de 1983.');
  assert.equal(dice.titular(f, ica).join(''), 'En la provincia de Ica, la hectárea rendiría como cada año con noches como las de El Niño de 1998, y de 2 a 5\u00a0% menos con las de El Niño de 1983.');
  const suyos = [0, 1, 2].map((k) => ver('papa', { k }).match(/<p class="cad-respuesta"[^>]*>(.*?)<\/p>/s)[1]);
  assert.equal(new Set(suyos).size, 1); assert.deepEqual([...suyos[0].matchAll(/<strong>(.*?)<\/strong>/g)].map((m) => m[1]), ['de 1 a 3\u00a0% menos', 'de 7 a 22\u00a0% menos']);
  assert.equal(dice.pregunta(f, barranca), '¿Cuánto rendiría la papa que se siembra de mayo a julio?');
  assert.equal(dice.pregunta(f, { siembras: [BARRANCA[0]] }), '¿Cuánto rendiría la papa que se siembra en julio?');
});

/** Lo que ya se sembró y se cosechó, con las noches que hubo. */
const yaFue = (lugar, mes, menos, mas, { ano = 2026, completa = true } = {}) => ({ lugar, siembra: `${ano}-${mes}`, completa, pct: menos, menos, mas, alMenos: false });
const conPar = (...cosechas) => { const f = suya('papa', [{ ...PAPA(), cosechas }]); return (k = 0) => dice.antesODespues(f, f.lugares[k]).join(' '); };
test('sembrar en mayo o en julio: las dos frases van siempre juntas, y ninguna aconseja', () => {
  const julio = yaFue('1502', '07', -15, -49), las4 = conPar(yaFue('1502', '05', -15, -48), yaFue('1502', '06', -1, -2), julio, yaFue('1101', '05', 0, 0), yaFue('1101', '07', 0, 0));
  assert.equal(las4(), 'Con noches como las de 1983, una hectárea de Barranca sembrada en mayo rendiría de 16 a 52\u00a0% menos, y una sembrada en julio, de 4 a 12\u00a0% menos. Con las noches que hubo en 2026, las dos habrían rendido de 15 a 49\u00a0% menos.');
  assert.equal(conPar(yaFue('1101', '05', -2, -5), yaFue('1101', '07', -3, -6))(1), ''); // en Ica, julio de 1983 no pierde: sin una de las cuatro no va ninguna
  const distinta = (...x) => conPar(yaFue('1502', '05', ...x), julio)(); // dos puntos ya no son la misma cifra, en ninguna de las dos puntas
  assert.match(distinta(-13, -49), /la de mayo habría rendido de 13 a 49\u00a0% menos, y la de julio, de 15 a 49\u00a0% menos\.$/); assert.match(distinta(-15, -47), /la de mayo habría/); assert.match(distinta(-14, -48), /las dos habrían rendido de 14 a 49/);
  const papa = ver('papa', {}, [{ ...PAPA(), cosechas: [yaFue('1502', '05', -15, -48), julio] }]), suyas = papa.indexOf('class="cas-suyas"');
  assert.ok(suyas > papa.indexOf('class="cas-maquina') && papa.slice(suyas).includes('sembrada en mayo rendiría') && papa.slice(suyas).includes('las dos habrían rendido')); // al pie de los tubos de Barranca, las dos juntas
  assert.equal(papa.slice(suyas).split('</p>')[0].match(/<span>/g).length, 2); // cada una en su renglón
  assert.doesNotMatch(papa.slice(0, suyas), /una hectárea de Barranca/); // y no bajo el titular, que habla de Lima
  assert.doesNotMatch(ver('papa'), /cad-segunda/); // sin las frases no queda un renglón vacío
  assert.doesNotMatch(las4(), /convien|mejor|siembre|debe|esper/);
});

test('si falta una de las cuatro cifras, o son de dos años distintos, no va ninguna de las dos frases', () => {
  const mayo = yaFue('1502', '05', -15, -48), julio = yaFue('1502', '07', -15, -49);
  assert.deepEqual([conPar()(), conPar(mayo)(), conPar(julio)(), conPar(mayo, yaFue('1502', '07', -15, -49, { completa: false }))(), conPar(mayo, yaFue('1502', '07', -15, -49, { ano: 2025 }))(), conPar(mayo, yaFue('1101', '07', -1, -2))()], ['', '', '', '', '', '']);
  assert.match(conPar(yaFue('1502', '05', -2, -3, { ano: 2025 }), yaFue('1502', '07', -2, -3, { ano: 2025 }), mayo, julio)(), /las noches que hubo en 2026, las dos habrían rendido de 15 a 49/); // la última de cada una
  assert.deepEqual([conPar(mayo, yaFue('1502', '07', -0.4, -3))(), conPar(yaFue('1502', '05', -0.4, -3), julio)()], ['', '']); // «hasta 3 %» empieza en 0
});

test('si el documento trae la suma de Lima, esa es la respuesta, y no la hectárea de un solo lugar', () => {
  const lima = (...da) => [PAPA({ abasto: { temporadas: [['2024-10', '2024-12']], lugares: [{ lugar: '1502', pct: [5] }], pct: [23], sinNombrar: [], sinPerder: [] }, lima: { meses: ['2027-10', '2027-11', '2027-12'], da: [null, ...da] } })], dice_ = (...da) => { const f = suya('papa', lima(...da)); return dice.titular(f, f.lugares[0]).join('').replaceAll('\u00a0', ' '); };
  assert.equal(dice_([0, 1], [2, 7]), 'Con noches tan calurosas como las de El Niño de 1983, de cada 100 kg de papa que entran a Lima de octubre a diciembre de 2027, los valles de la costa dejarían de mandar de 2 a 7, solo por el calor. Con las de El Niño de 1998, menos de 1.');
  assert.match(dice_([2, 2], [1, 3]), /dejarían de mandar de 1 a 3, solo por el calor\. Con las de El Niño de 1998, 2\.$/);
  assert.match(dice_(null, [2, 7]), /dejarían de mandar de 2 a 7, solo por el calor\. Con las de El Niño de 1998, ningún lugar rendiría menos\.$/); // null no es un cero
  assert.match(dice_(null, null), /^En Barranca, región Lima, la hectárea rendiría/); assert.match(sinMarcas(ver('papa', {}, lima(null, null))), /¿Cuánto rendiría la papa que se siembra/);
  const h = ver('papa', {}, lima([0, 1], [2, 7])), t = sinMarcas(h); assert.match(t, /¿Cuánta papa dejarían de mandar los valles de la costa de octubre a diciembre de 2027\?/); assert.match(h, /<strong>de 2 a 7<\/strong>.*<strong>menos de 1<\/strong>/);
  assert.match(t, /Papa\. En Barranca, región Lima, la hectárea rendiría de 1 a 3 % menos/); assert.match(sinMarcas(ver('papa', { lugar: '1101' }, lima([0, 1], [2, 7]))), /Papa\. En la provincia de Ica, la hectárea rendiría/); // quien la oye sabe qué cambió al tocar otra provincia
});

test('debajo va lo que esos valles y los demás mandaron la última vez, tal cual lo trae el documento, y de quién es ese dato', () => {
  const FRASE = 'De octubre a diciembre de 2024 esos valles mandaron 40 % menos, y las demás regiones, 29 % más.', lima = (da, paso) => [PAPA({ abasto: { temporadas: [['2024-10', '2024-12']], lugares: [{ lugar: '1502', pct: [5] }], pct: [23], sinNombrar: [], sinPerder: [] }, lima: { meses: ['2027-10', '2027-12'], da, paso } })];
  const SIETE = [null, [0, 1], [2, 7]], segunda_ = (l) => sinMarcas(ver('papa', {}, l).match(/<p class="cad-segunda".*?<\/p>/s)?.[0] ?? '');
  assert.ok(segunda_(lima(SIETE, { frase: FRASE })).includes(FRASE)); assert.equal(segunda_(lima(SIETE)), '');
  const CALOR = 'El calor no lo explica todo.', los2 = ver('papa', {}, lima(SIETE, { frase: FRASE, calor: { frase: CALOR } })); // si cayeron más de lo que quita el calor, va debajo, en su renglón; si no viene, no deja uno vacío
  assert.ok(los2.includes(`<span class="cas-antes">${FRASE}</span> <span class="cas-antes">${CALOR}</span>`)); assert.equal(ver('papa', {}, lima(SIETE, { frase: FRASE })).match(/cas-antes/g).length, 1);
  assert.equal(segunda_(lima([null, null, null], { frase: FRASE })), ''); // «esos valles» son los del titular: sin él no se sabe cuáles
  const pie = (abasto) => sinMarcas(pagina({ ...estado('papa', {}, abasto ? lima(SIETE) : [PAPA()]), son: [{ id: 'papa', nodo: { fuente: { institucion: 'MIDAGRI', url: 'https://ejemplo.pe/m' } } }] }, M)).match(/Fuentes?: .*$/)[0].replaceAll(' (se abre en otra pestaña)', '').trim();
  assert.deepEqual([pie(true), pie(false)], ['Fuentes: SENAMHI ; MIDAGRI .', 'Fuente: SENAMHI .']);
});

test('un rango que empieza en cero, uno que no se abre y uno sin tope', () => {
  const m = (menos, mas, alMenos = false) => dice.menos({ menos, mas, alMenos });
  assert.deepEqual([m(0, 0), m(-0.2, -0.4), m(-0.4, -3.2), m(-2.1, -2.4), m(-60, -100, true)], ['como cada año', 'como cada año', 'hasta 3\u00a0% menos', '2\u00a0% menos', 'al menos 60\u00a0% menos']);
});

test('de los otros alimentos, cuántos meses pasaría su límite en la provincia que se mira y en cuántas provincias', () => {
  const f = suya('cebolla'), [ica, camana, arequipa, sullana] = f.lugares;
  const titular = (pasa) => dice.titular(f, { ...ica, pasa: pasa.map((n) => ['2027-01', '2027-02', '2027-03'].slice(0, n)) }).join('').replaceAll('\u00a0', ' ');
  assert.equal(titular([1, 1, 3]), 'En la provincia de Ica, haría demasiado calor para la cebolla 1 de 3 meses con calor como el de 1998, y 3 con el de 1983.');
  assert.equal(titular([0, 0, 2]), 'En la provincia de Ica, haría demasiado calor para la cebolla 2 de 3 meses con calor como el de 1983, y ninguno con el de 1998.');
  assert.equal(titular([0, 2, 0]), 'En la provincia de Ica, haría demasiado calor para la cebolla 2 de 3 meses con calor como el de 1998, y ninguno con el de 1983.');
  assert.equal(titular([0, 2, 2]), 'En la provincia de Ica, haría demasiado calor para la cebolla 2 de 3 meses, tanto con calor como el de 1998 como con el de 1983.');
  assert.equal(titular([0, 0, 0]), 'En la provincia de Ica, ninguno de 3 meses haría demasiado calor para la cebolla, ni con calor como el de 1998 ni con el de 1983.');
  assert.match(dice.titular(suya('papa'), suya('papa').lugares[0]).join(''), /las de El Niño de 1998.*las de El Niño de 1983/);
  const con_ = (...l) => dice.segunda({ ...f, lugares: l }, ica, 2);
  assert.equal(dice.segunda(f, ica, 2), 'Con calor como el de 1983, haría demasiado calor algún mes en 3 de 4 provincias de la costa, que mandan 40 de cada 100\u00a0kg.');
  assert.equal(con_(ica, camana), 'Con calor como el de 1983, haría demasiado calor algún mes en las 2 provincias de la costa, que mandan 35 de cada 100\u00a0kg.');
  assert.equal(con_(ica, camana, { ...sullana, manda: 64 }), 'Con calor como el de 1983, haría demasiado calor algún mes en las 3 provincias de la costa, que mandan casi todo lo que llega.');
  assert.equal(con_(arequipa), 'Con calor como el de 1983, no haría demasiado calor en ninguna provincia de la costa.');
  assert.equal(dice.pregunta(f, ica), '¿Cuántos meses haría más calor del que le conviene a la cebolla cuando florece?');
});

test('este año va contra las mismas semanas de esos dos: 1983 no se lee como lo peor que puede pasar', () => {
  const f = suya('papa'), de_ = (ahora, x = f.lugares[0]) => dice.esteAnio({ ...f, regla: { ...f.regla, casos: { ahora } } }, x);
  assert.equal(de_(AHORA_), 'En las cuatro semanas al 27 de diciembre, las noches de Barranca estuvieron 7\u00a0°C sobre lo usual; antes del verano de 1998, 3,7, y antes del de 1983, 3,6.');
  const marzo = (da, hasta = '2027-03-14') => ({ ...AHORA_, hasta, entonces: [{ hasta: '1998-03-14' }, { hasta: '1983-03-14' }], lugares: [{ lugar: '1502', da }] });
  assert.match(de_(marzo([-0.4, 3, -0.2])), /^En las cuatro semanas al 14 de marzo, las noches de Barranca estuvieron 0,4\u00a0°C bajo lo usual; en 1998, 3, y en 1983, −0,2\.$/);
  assert.deepEqual([de_(undefined), de_(AHORA_, f.lugares[1])], ['', '']);
  const [arriba, tabla_] = ver('papa').split('<details'); assert.doesNotMatch(arriba, /cuatro semanas/); assert.match(tabla_, /En las cuatro semanas al 27 de diciembre/); // «hoy, 7; entonces, 3,6» arriba hacía apostar a que viene 1983
});

const ANOS = (separan) => [{ lugar: '1502', nombre: 'Barranca', sobre: [], separan }];
test('bajo la respuesta: desde qué mes se distinguieron esos dos años, y qué noches cuentan', () => {
  const f = (casos) => suya('papa', [PAPA(casos)]), de_ = (separan, ahora = AHORA_) => { const x = f({ anos: ANOS(separan), ahora }); return dice.queNoches(x, x.lugares[0]); };
  assert.equal(de_('04'), 'Hasta marzo, 1983 y 1998 iban parecidos, a menos de 1\u00a0°C; se separaron en abril. Para estas siembras cuentan las noches de junio a setiembre.');
  assert.match(de_('03'), /^Hasta febrero, .* se separaron en marzo\./);
  assert.match(de_('01'), /^Hasta diciembre, .* en enero\./);
  assert.equal(de_(null), 'Para estas siembras cuentan las noches de junio a setiembre.'); // ya se distinguían antes: no se dice
  assert.equal(de_(null, { ...AHORA_, hasta: '2027-06-13' }), ''); // sus noches ya empezaron el 7 de junio
  assert.equal(dice.queNoches(suya('cebolla'), suya('cebolla').lugares[0]), '');
  const h = sinMarcas(ver('papa', {}, [PAPA({ anos: ANOS('04') })]));
  assert.ok(h.indexOf('Hasta marzo, 1983') > 0 && h.indexOf('Hasta marzo, 1983') < h.indexOf('Menos, como en 1998')); assert.doesNotMatch(h, /Elija/);
  assert.match(sinMarcas(ver('cebolla')), /Elija un calor\./);
});

const ABASTO = { temporadas: [['2025-09', '2025-10', '2025-11'], ['2026-09', '2026-10', '2026-11']], pct: [40.5, 23.4], lugares: [{ lugar: '1502', nombre: 'Barranca', pct: [8.8, 4.5] }], sinPerder: [], sinNombrar: ['Ica'] };
test('cuánto manda cada provincia es de los meses en que se cosecha, año por año, y va lejos de lo que se pierde', () => {
  const papa = [PAPA({ abasto: ABASTO })], f = suya('papa', papa), h = sinMarcas(ver('papa', {}, papa));
  assert.deepEqual(f.lugares.map((x) => [x.nombre, x.manda, dice.manda(x)]), [['Barranca', 6.65, '5 a 9\u00a0kg'], ['Ica', null, 's/d']]); // la de Ica entra a nombre de otra
  assert.match(h, /Manda, de cada 100 kg de papa que llegan a Lima de set a nov, según el año/);
  assert.match(h, /s\/d/); assert.doesNotMatch(h, /juntas|23 a 41|De las provincias con barra/); // 4 de 4 lectores iban a responder «de 23 a 41» a cuánta papa le faltará a Lima
  const sola = { temporadas: [0.2, 0.9], sinNombre: false }; assert.equal(dice.manda(sola), '1\u00a0kg'); // «0 a 1 kg» no dice nada
  assert.equal(dice.manda({ temporadas: null, sinNombre: false }), ''); // no pierde en ninguno: el documento no dice cuánto manda
});

test('en el calendario, cómo va este año se abre abajo; sin esa cifra no hay nada que abrir', () => {
  const con_ = (da) => ver('cebolla', {}, [PAPA(), { ...CEBOLLA, casos: { ...CEBOLLA.casos, ahora: { ...AHORA_, lugares: da } } }]);
  const h = con_([{ lugar: '1101', nombre: 'Ica', da: [4, 2, 2] }]); assert.match(sinMarcas(h), /Cómo va este año .*en las cuatro semanas al 27 de diciembre/i); assert.doesNotMatch(h, /La tabla/);
  assert.doesNotMatch(con_([]), /<details/);
});

test('el calendario dice de qué calor son sus grados', () => {
  assert.match(sinMarcas(ver('cebolla', { k: 1 })), /Con calor como el de 1998\. Promedio del mes, en °C/);
  assert.match(sinMarcas(ver('cebolla', { k: 0 })), /Con calor usual\. Promedio/);
});

test('cada año dice cuánto más calor fue en el lugar que se mira: lo que aflojó en Lima siguió igual en Sullana', () => {
  const papa = suya('papa'), [barranca, ica] = papa.lugares, cebolla = suya('cebolla'), que = (x, f = papa) => [0, 1, 2].map((i) => dice.queFue(f, x, i));
  assert.deepEqual(que(barranca), ['lo de siempre en esos meses', 'de 0,5 a 1,5\u00a0°C sobre lo usual', 'de 2,2 a 4,5\u00a0°C sobre lo usual']);
  assert.deepEqual(que(ica).slice(1), ['de 1 a 2\u00a0°C sobre lo usual', 'de 2 a 4,4\u00a0°C sobre lo usual']);
  assert.equal(que(cebolla.lugares[0], cebolla)[2], 'de enero a marzo, 3,2\u00a0°C sobre lo usual'); // 3, 3 y 3,5
  const largo = { valores: new Map([[1, 1], [2, 2], [3, 3], [4, 4], [5, 90]].map(([m, v]) => [`2027-0${m}`, [0, v, -v]])) };
  assert.deepEqual(que(largo, cebolla).slice(1), ['de enero a abril, 2,5\u00a0°C sobre lo usual', 'de enero a abril, 2,5\u00a0°C bajo lo usual']); // solo los cuatro que vienen
  const noches = (...l) => dice.queFue(papa, { siembras: l.map((v) => ({ usual: 0, da: [{}, { valor: v }, {}] })) }, 1);
  assert.deepEqual([noches(1, 1), noches(0, 0.9), noches(-0.3, 0.9), noches(-0.5, -0.1), noches(-0.5, -0.5)], ['1\u00a0°C sobre lo usual', 'de 0 a 0,9\u00a0°C sobre lo usual', 'entre −0,3 y +0,9\u00a0°C contra lo usual', 'de 0,1 a 0,5\u00a0°C bajo lo usual', '0,5\u00a0°C bajo lo usual']);
});

test('ninguna frase dice cuál de los tres vendrá', () => {
  for (const id of ['papa', 'cebolla']) for (const k of [0, 1, 2]) assert.doesNotMatch(sinMarcas(ver(id, { k })), /probable|pron[oó]stico|se espera|lo peor|vendrá|será|undefined|NaN|firma|borrador|valida|revis|pendiente|todav[ií]a|modelo|no se sabe/i);
});

// --- El dibujo --------------------------------------------------------------------------------------------------------------

const numeros = (d) => [...d.matchAll(/-?[\d.]+/g)].map(Number);
test('el grueso de cada tubo es lo que se siembra, y van derechos: si subieran, parecería que algo sube', () => {
  const x = suya('papa').lugares[0], de_ = (i, sitio = [0, 100]) => traza(x.siembras, x.siembras.map((s) => s.da[i]), sitio, M), t = de_(2); // 200 menos dos renglones de 20: 160 para 40 hectáreas
  assert.deepEqual(t.salen.map(({ y, g }) => [y, g]), [[20, 40], [80, 120]]);
  assert.deepEqual(t.salen.map(({ seguro, quiza }) => [seguro, quiza].map((v) => Math.round(v * 100) / 100)), [[6.4, 20.8], [4.32, 14.04]]); // 16 y 52 % de 40; 3,6 y 11,7 % de 120
  const d = numeros(t.trazos[0].seguro);
  assert.deepEqual([d.slice(0, 2), d.slice(-2)], [[16, 60], [16, 60]]); // en las noches, nada se ha perdido: nace del borde de abajo
  assert.ok(t.trazos[0].seguro.includes('100 53.6L100 60')); // y termina con 6,4 de los 40
  assert.deepEqual([...new Set(numeros(t.trazos[1].hay).filter((_, i) => i % 2))], [80, 200]); // ni sube ni baja
  const al = numeros(de_(2, [50, 100]).trazos[0].seguro).filter((_, i) => i % 2 === 0); assert.deepEqual([Math.min(...al), Math.max(...al)], [58, 100]); // y el del otro año cabe en su mitad
  assert.equal(de_(0).trazos[0].seguro, ''); // sin pérdida no hay morado
  const sinTope = traza(x.siembras, x.siembras.map(() => ({ menos: -60, mas: -70, alMenos: true })), [0, 100], M); assert.equal(sinTope.salen[0].quiza, 40); // no se sabe hasta dónde: el claro llega al otro borde
});

test('los dos años van a la vez, con el mismo tamaño, y ninguno viene marcado', () => {
  const f = suya('papa'), x = f.lugares[0], h = String(maquina(f, x, M)), t = ver('papa');
  assert.match(sinMarcas(h), /^ mayo 10 de cada 100 ha julio 30 de cada 100 ha 16 °C de 4 a 13 % menos 14,2 °C como cada año 19 °C de 16 a 52 % menos 15,9 °C de 4 a 12 % menos/); // primero los de 1998, luego los de 1983
  assert.match(h, /aria-label="mayo: como en 1998, 16\u00a0°C y de 4 a 13\u00a0% menos; como en 1983, 19\u00a0°C y de 16 a 52\u00a0% menos\. julio: como en 1998/);
  const verdes = [...h.matchAll(/class="cas-hay" d="M([\d.]+) ([\d.]+)[^"]*?L([\d.]+) /g)].map((m) => [1, 2, 3].map((i) => Number(m[i]))); // de dónde a dónde va cada tubo
  assert.deepEqual(verdes.map(([a, y, b]) => [Math.round(b - a), y]), [[38, 20], [38, 80], [38, 20], [38, 80]]); // el mismo largo y a la misma altura
  assert.doesNotMatch(t, /data-caso|aria-pressed="true"[^>]*data-caso|cas-calores/); assert.equal(t.match(/aria-pressed="true"/g).length, 1); // solo la provincia
  const cab = String(cabezas(f, x)); assert.match(sinMarcas(cab), /Barranca Todo lo sembrado de may a jul 40 de cada 100 ha de abr a set Con noches como las de 1998 de 1 a 3 % menos de 0,5 a 1,5 °C sobre lo usual Con noches como las de 1983 de 7 a 22 % menos/);
  assert.equal(cab.match(/<strong>/g).length, 2); assert.doesNotMatch(String(cabezas(f, { ...x, juntas: undefined })), /<strong>|Todo lo sembrado/); // sin la cifra firmada no se dice cuánto dan todas
  assert.doesNotMatch(h + cab, /Noches usuales/i); assert.match(sinMarcas(clave(f)), /el tubo entero es un año normal/);
});

test('en un teléfono, el mes va en el renglón de encima y «de» se guarda', () => {
  const f = suya('papa'), x = f.lugares[0], y = (h, que) => Number(h.match(new RegExp(`y="([\\d.]+)"><tspan class="cas-mes">${que}`))[1]), [ancha, angosta] = [true, false].map((a) => String(maquina(f, x, { ...M, aire: 48, ancha: a })));
  assert.deepEqual([y(ancha, 'mayo') - y(ancha, '16'), y(angosta, 'mayo') - y(angosta, '16')].map((v) => Math.round(v)), [0, -18]); assert.match(angosta, /<tspan class="via-largo">de <\/tspan>4 a 13/);
});

test('el anillo crece con el calor, y es naranja desde que pasa de 15 °C: el tubo ya pierde', () => {
  const f = suya('papa'), x = f.lugares[0], anillos = (lugar) => [...String(maquina(f, lugar, M)).matchAll(/class="(cha-sobre|cas-fresca)" x="[\d.]+" y="[\d.]+" width="([\d.]+)"/g)].map((m) => [m[1], Number(m[2])]);
  assert.deepEqual(anillos(x), [['cha-sobre', 0.7], ['cas-fresca', 0.4], ['cha-sobre', 1.8], ['cha-sobre', 0.7]]); // 1 °C, nada, 4 °C y 0,9 °C
  const apenas = { ...x, siembras: [{ ...x.siembras[0], da: [con(14), con(15.3), con(15)] }] }; assert.deepEqual(anillos(apenas).map(([c]) => c), ['cha-sobre', 'cas-fresca']);
});

test('la barra de cada provincia es la cosecha de un año normal, con sus dos años', () => {
  const h = ver('papa').split('data-sitio-caso="1502"')[1].split('</li>')[0], anchos = [...h.matchAll(/class="(cas-hay|cha-hasta|cha-menos)" x="([\d.]+)%" width="([\d.]+)%"/g)].map((m) => [m[1], Number(m[2]), Number(m[3])]);
  assert.deepEqual(anchos, [['cas-hay', 0, 100], ['cha-hasta', 96.7, 2.3], ['cha-menos', 99, 1], ['cas-hay', 0, 100], ['cha-hasta', 78.2, 15.1], ['cha-menos', 93.3, 6.7]]);
});

test('en el calendario, lo claro es lo que pasa también en un año normal y lo oscuro, lo de más; gris, al borde', () => {
  const f = suya('cebolla'), h = (k) => String(calendario(f, '1101', { de: 0, k, t: 1 }, 20)), fila = (k, nombre) => h(k).split('<tr').find((x) => x.includes(`<b>${nombre}</b>`));
  const altos = (k, nombre) => [...fila(k, nombre).matchAll(/<rect class="([\w -]+)" x="0" y="([\d.]+)" width="100%" height="([\d.]+)"/g)].map((m) => [m[1], Number(m[2]), Number(m[3])]);
  // Lo más alto pasa el límite 4 °C y mide 20: cada grado, 5.
  assert.deepEqual(altos(2, 'Ica').slice(0, 2), [['cha-sobre cha-cada', 15, 5], ['cha-sobre', 0, 15]]); // 26 contra los 23 de siempre
  assert.deepEqual(altos(1, 'Camaná').slice(4), [['cha-hay cha-cada', 20, 0], ['cha-hay', 17.5, 2.5]]); // 22,5: pasa menos de lo que yerra la temperatura
  assert.deepEqual(altos(1, 'Sullana').slice(2, 4), [['cha-sobre cha-cada', 10, 10], ['cha-sobre', 10, 0]]); // un mes de 1998 más fresco que el de siempre no es más alto que él
  const apenas = { ...f, lugares: [{ ...f.lugares[0], valores: new Map([['2027-01', [22.5, 23, 26]]]), pasa: [[], ['2027-01'], ['2027-01']] }] }; // 22,5 no cuenta como demasiado: no va en claro, y el botón dice «ningún mes»
  assert.match(String(calendario({ ...apenas, meses: ['2027-01'] }, '1101', { de: 0, k: 2, t: 1 }, 20)), /cha-cada" x="0" y="20" width="100%" height="0"/);
  assert.match(fila(2, 'Ica'), /<td class="cas-pasa" data-mes="enero">.*?26.*?, más de lo que le conviene/s);
  assert.equal(fila(2, 'Arequipa').match(/casi no hay cultivo en esa etapa/g).length, 1); // no tiene marzo
  assert.match(sinMarcas(clave(f)), /Un espacio vacío es un mes/);
  assert.doesNotMatch(sinMarcas(clave({ ...f, lugares: f.lugares.filter((x) => x.nombre !== 'Arequipa') })), /Un espacio vacío/);
  assert.match(h(2), /<th scope="col" aria-label="enero">e<i/);
});

test('cada botón ya dice su respuesta, y se abre en el último', () => {
  const botones = (h) => [...h.matchAll(/data-caso="(\d)" aria-pressed="(\w+)">(.*?)<\/button>/gs)].map((m) => [m[2], sinMarcas(m[3]).trim()]);
  assert.deepEqual(botones(ver('cebolla'))[2], ['true', 'Como en El Niño de 1983 de enero a marzo, 3,2 °C sobre lo usual 3 meses']);
  assert.deepEqual(botones(String(calores(suya('cebolla'), suya('cebolla').lugares[0], 0))).map(([si, x]) => [si, x.split(' ').slice(-2).join(' ')]), [['true', '1 mes'], ['false', '1 mes'], ['false', '3 meses']]);
  assert.deepEqual(['papa', 'cebolla'].map((id) => /<summary>La tabla/.test(ver(id))), [true, false]); // el calendario ya es una tabla
  assert.match(sinMarcas(tabla(suya('papa'))), /Barranca mayo octubre 7 jun a 11 jul 14,5 °C \(−0,5\), como cada año 16 °C \(\+1\), de 4 a 13 % menos 19 °C \(\+4\), de 16 a 52 % menos/);
});

test('la fuente es la de las noches de esos años, y las barras se reparten el alto entre las provincias que hay', () => {
  assert.match(sinMarcas(ver('papa')), /Fuente: SENAMHI [^,P]/); assert.match(sinMarcas(ver('papa', {}, [PAPA({ fuente: { institucion: 'SENAMHI, PISCOt', url: 'https://ejemplo.pe/n' } })])), /Fuente: SENAMHI [^,P]/); assert.match(sinMarcas(ver('papa', {}, [PAPA({ fuente: undefined })])), /Fuente: Otra/);
  const alto = (todo) => Number(String(pagina(estado('cebolla'), { ...M, alto: todo })).match(/<td[^>]*><svg height="([\d.]+)"/)[1]); // cuatro provincias, y 24 para la cifra de cada una
  assert.deepEqual([alto(200), alto(100), alto(900)], [26, 20, 64]);
});

test('la provincia que se toca cambia el titular y los tubos', () => {
  const h = sinMarcas(ver('papa', { lugar: '1101' }));
  assert.match(h, /En la provincia de Ica, la hectárea rendiría como cada año con noches/); assert.match(h, /Con noches como las de 1983 de 2 a 5 % menos de 2 a 4,4 °C sobre lo usual/); assert.match(h, /mayo 44 de cada 100 ha/);
  assert.match(ver('papa', { lugar: '1101' }), /data-sitio-caso="1101" aria-pressed="true"/); assert.match(ver('papa', { lugar: '9999' }), /data-sitio-caso="1502" aria-pressed="true"/); // una que ya no está: la primera
});

// --- De un calor a otro -----------------------------------------------------------------------------------------------------

test('el dibujo va de un calor a otro en menos de un segundo; las cifras cambian de una vez', () => {
  const e = estado('cebolla'), horas = []; let veces = 0;
  const pinta = () => { veces += 1; }, reloj = (f) => horas.push(f), paso = (ms) => horas.shift()(ms);
  alTocar(e, '0', pinta, { reloj }); assert.equal(horas.length, 1);
  assert.deepEqual([e.caso.de, e.caso.k, e.caso.t], [2, 0, 0]); assert.match(ver('cebolla', e.caso), /Con calor usual/);
  paso(1000); paso(1225); assert.equal(e.caso.t, 0.15625); // arranca despacio: a la cuarta parte de los 900 va por menos
  paso(1450); assert.equal(e.caso.t, 0.5); assert.match(sinMarcas(ver('cebolla', e.caso)), /Con calor usual, haría demasiado calor/);
  paso(1900); assert.deepEqual([e.caso.t, horas.length, veces], [1, 0, 5]);
  assert.equal(enCamino([23, 24, 26], { de: 0, k: 2, t: 0.5 }), 24.5); assert.equal(enCamino([23, 24, 26], { de: 0, k: 2, t: 1 }), 26);
});

test('si la persona pidió que nada se mueva, o toca el que ya está, no hay camino', () => {
  for (const [que, mas] of [['0', { quieto: true }], ['2', {}]]) { const e = estado('papa'); let n = 0; alTocar(e, que, () => { n += 1; }, { ...mas, reloj: () => assert.fail('pidió un cuadro') }); assert.deepEqual([e.caso.k, e.caso.t, n], [Number(que), 1, 1]); }
  const e = estado('papa', { k: 1 }); alLugar(e, '1101', () => {}); assert.deepEqual([e.caso.k, e.caso.lugar], [1, '1101']); // la provincia no cambia el calor
  alTocar(e, '0', () => {}, { quieto: true }); assert.equal(e.caso.lugar, '1101'); // ni el calor, la provincia
  aQuieto(e); assert.equal(e.caso, QUIETO);
});

// --- En la pantalla ---------------------------------------------------------------------------------------------------------

test('la vista se queda donde estaba si el alimento trae los próximos meses; si no, va a otra', () => {
  const semanas = ['2026-12-06', '2026-12-13', '2026-12-20', '2026-12-27'], lugares = [{ lugar: '15', nombre: 'Lima', serie: [1, 1, 1, 1], usual: [1, 1, 1, 1], atras: [] }];
  const completo = (limites) => ({ limites, enlaces: [], avisos: [], pronosticos: [], caminos: [], nodos: ['papa', 'limon'].flatMap((id) => [{ id: `abasto-${id}`, nombre: `${SON.find((a) => a.id === id).nombre}, abasto`, hoy: { valor: 4, fecha: '2026-12-27' }, serie: semanas.map((f) => [f, 4]), maxDias: 14, fuente: { institucion: 'X', url: 'https://ejemplo.pe' } }, { id: `precio-${id}`, nombre: 'Precio', hoy: { valor: 1, fecha: '2026-12-27' }, serie: semanas.map((f) => [f, 1]), normal: { valor: 1 }, usuales: [], maxDias: 14 }]), origenes: ['papa', 'limon'].map((id) => ({ nodo: `abasto-${id}`, semanas, sinLugar: [0, 0, 0, 0], suele: { 4: [-5, 5], 1: [-5, 5] }, atras: [], departamentos: lugares, provincias: [] })) });
  const abre = (alimento, limites) => conDocumento({ n: 4, vista: 'proximos', alimento }, completo(limites), Date.parse('2027-01-01T12:00:00Z')).vista;
  assert.deepEqual([abre('papa', [PAPA()]), abre('limon', [PAPA()]), abre('papa', [])], ['proximos', 'origen', 'origen']);
});
