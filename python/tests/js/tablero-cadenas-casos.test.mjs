// «En la chacra», los próximos meses: en cuáles haría demasiado calor, con tres calores que ya se vieron. Datos de ejemplo.
import test from 'node:test';
import assert from 'node:assert/strict';

const de = (m) => import(new URL(`../../../public/assets/js/tablero/cadenas/${m}.js`, import.meta.url));
const [{ enCamino, prepara }, dice, { calendario, calores, clave }, { alLugar, alTocar, aQuieto, pagina, QUIETO }, { conDocumento }] = await Promise.all(['casos-modelo', 'casos-dice', 'casos-vistas', 'casos', 'pantalla'].map(de));

// --- El ejemplo ------------------------------------------------------------------------------

const AHORA_ = { desde: '2026-11-30', hasta: '2026-12-27', entonces: [{ desde: '1997-11-30', hasta: '1997-12-27' }, { desde: '1982-11-30', hasta: '1982-12-27' }], lugares: [{ lugar: '1502', nombre: 'Barranca', da: [7, 3.7, 3.6] }] };
const comun = { nombres: ['usual', '1998', '1983'], firma: 'Alguien', fuente: { institucion: 'SENAMHI', url: 'https://ejemplo.pe/n' } };
const regla = (alimento, limite, variable, casos, mas = {}) => ({ regla: `${alimento}-calor`, alimento, etapa: 'cuando florece', variable, limite, unidad: '°C', quePasa: 'Cuajan menos flores.', estudio: { cita: 'Alguien 2020', lugar: 'Lima', url: 'https://ejemplo.pe/1' }, fuente: { institucion: 'Otra', url: 'https://ejemplo.pe/o' }, hasta: '2026-12-27', lugares: [], cosechas: [], casos, ...mas });
const mes = (m, ...da) => ({ mes: `2027-0${m}`, da });
/** Límite 22. Sullana lo pasa siempre; Camaná, un mes más que de costumbre; Ica, dos; Arequipa, nunca, y en marzo no hay cebolla ahí. */
const lugarDe = (lugar, nombre, valores, limite = 22) => ({ lugar, nombre, valores, pasa: [0, 1, 2].map((i) => valores.filter((v) => v.da[i] - limite > 0.9).map((v) => v.mes)) });
const MESES = [lugarDe('0401', 'Arequipa', [mes(1, 17, 18, 19), mes(2, 17, 18, 19)]), lugarDe('2006', 'Sullana', [mes(1, 25, 26, 26), mes(2, 25, 24, 26), mes(3, 24, 24, 26)]), lugarDe('0402', 'Camaná', [mes(1, 23, 24, 25), mes(2, 23, 24, 24), mes(3, 21, 22.5, 24)]), lugarDe('1101', 'Ica', [mes(1, 23, 24, 26), mes(2, 21, 21, 24), mes(3, 20, 21, 23.5)])];
/** De noche, y con 15. Barranca lo pasa un mes como en 1998 y dos como en 1983; Ica, nunca. */
const PAPA = (mas = {}) => regla('papa', 15, 'minima', { ...comun, ahora: AHORA_, meses: [lugarDe('1101', 'Ica', [mes(4, 11, 13, 15.4), mes(5, 10, 11, 12)], 15), lugarDe('1502', 'Barranca', [mes(4, 14.5, 16, 19), mes(5, 13.7, 14.2, 15.9)], 15)], ...mas });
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
const M = { alto: 200 }, ver = (alimento, caso, limites) => String(pagina(estado(alimento, caso, limites), M));
const nombres = (f) => f.lugares.map((x) => x.nombre);

// --- Qué se cuenta ----------------------------------------------------------------------------------------------------------

test('van los alimentos que traen los tres calores; sin ninguno, la vista no se ofrece', () => {
  assert.deepEqual(prepara(doc(), SON).l.map((f) => f.id), ['papa', 'cebolla']);
  const sin = { ...CEBOLLA, casos: undefined };
  assert.equal(prepara(doc([sin]), SON), null); assert.equal(prepara({ ...doc(), limites: undefined }, SON), null);
  assert.equal(prepara(doc([PAPA({ meses: [] }), { ...CEBOLLA, casos: { ...comun, meses: [] } }]), SON), null); // ya no queda nada que pueda cambiar
  assert.equal(prepara(doc([{ ...PAPA(), casos: { ...comun, cosechas: [{ lugar: '1502', nombre: 'Barranca', da: [] }], juntas: [], lima: { da: [null, [0, 1], [2, 7]] } } }]), SON), null); // un documento de antes, con lo que la papa perdería y los kilos: de eso no se dibuja nada
  assert.equal(suya('cebolla', [sin, CEBOLLA]).regla, CEBOLLA); // de dos reglas, la que los trae
});

test('primero va donde más cambia, y el orden es el mismo con los tres', () => {
  assert.deepEqual(nombres(suya('papa')), ['Barranca', 'Ica']);
  assert.deepEqual(nombres(suya('cebolla')), ['Ica', 'Camaná', 'Arequipa', 'Sullana']); // 2 meses más por 15 kg, 1 por 20, y ninguno: Arequipa manda 60, y Sullana, 5
  const menos = ORIGENES.map((o) => ({ ...o, provincias: o.provincias.map((p) => (p.lugar === '1101' ? entra('1101', 10) : p)) }));
  assert.deepEqual(nombres(prepara(doc(undefined, menos), SON).l[1]).slice(0, 2), ['Camaná', 'Ica']); // con 5 kg, los dos meses más de Ica pesan menos que uno de Camaná
});

test('cada provincia dice cuánto manda a Lima; la que el documento no nombra manda menos de 2', () => {
  const [barranca, ica] = suya('papa').lugares; assert.deepEqual([barranca, ica].map(dice.manda), ['30 de cada 100\u00a0kg', 'menos de 2']);
  assert.deepEqual([0.4, 1.6].map((manda) => dice.manda({ manda })), ['1 de cada 100\u00a0kg', '2 de cada 100\u00a0kg']);
  assert.match(sinMarcas(ver('papa')), /Con cada provincia va cuánto manda, de la papa que entró a Lima de julio a diciembre\. Provincia .* Barranca 30 de cada 100 kg 19 .* Ica menos de 2 15,4/);
  assert.equal(prepara({ ...doc(), origenes: [] }, SON).l[0].lugares[0].manda, null); // sin los orígenes no se sabe, y no se rompe
});

/** Como viene en el documento: lo que mezcla valle y sierra lo dice el límite de hoy. */
const conSierra = (r, ...l) => ({ ...r, lugares: l.map((lugar) => ({ lugar, altura: 'costa y sierra' })) });
test('de una provincia que mezcla valle y sierra no se dice que queda como cada año, ni se puede escoger', () => {
  const papa = [conSierra(PAPA(), '1502')], h = ver('papa', {}, papa); // Barranca es la que más cambia
  assert.deepEqual(nombres(suya('papa', papa)), ['Ica', 'Barranca']); assert.match(h, /data-sitio-caso="1101" aria-pressed="true"/); assert.doesNotMatch(h, /data-sitio-caso="1502"/);
  assert.match(sinMarcas(h), /Barranca 30 de cada 100 kg; costa y sierra costa y sierra/);
  const valle = [{ ...PAPA(), lugares: [{ lugar: '1502', altura: 'valle' }] }]; assert.match(sinMarcas(ver('papa', {}, valle)), /Barranca 30 de cada 100 kg; solo el valle 19 /); assert.match(ver('papa', {}, valle), /data-sitio-caso="1502" aria-pressed="true"/); // su valle aparte sí dice algo
  const cebolla = [conSierra(CEBOLLA, '1101', '0401')], f = suya('cebolla', cebolla), t = String(calendario(f, '0402', { de: 0, k: 2, t: 1 }, 20)), ica = t.split('<tr').find((x) => x.includes('<b>Ica</b>'));
  assert.deepEqual(nombres(f), ['Camaná', 'Sullana', 'Ica', 'Arequipa']);
  assert.match(sinMarcas(ica), /Ica 15 de cada 100 kg; costa y sierra costa y sierra $/); assert.doesNotMatch(ica, /<button|cas-pasa|más de lo que|<svg/); // ni grados: sin barras, 4 de 4 lectores entendieron que ahí no hay problema de calor
  assert.equal(dice.segunda(f, f.lugares[0], 2), 'Con calor como el de 1983, haría demasiado calor algún mes en las 2 provincias de la costa, que mandan 25 de cada 100\u00a0kg.');
  assert.equal(prepara(doc([conSierra(CEBOLLA, '0401', '2006', '0402', '1101')]), SON), null); // si todas mezclan, no hay de qué hablar
});

test('cuántos meses pasaría su límite en la provincia que se mira y en cuántas provincias', () => {
  const f = suya('cebolla'), [ica, camana, arequipa, sullana] = f.lugares;
  const titular = (pasa) => dice.titular(f, { ...ica, pasa: pasa.map((n) => ['2027-01', '2027-02', '2027-03'].slice(0, n)) }).join('').replaceAll('\u00a0', ' ');
  assert.equal(titular([1, 1, 3]), 'En la provincia de Ica, haría demasiado calor para la cebolla 1 de 3 meses con calor como el de 1998, y 3 con el de 1983.');
  assert.equal(titular([0, 0, 2]), 'En la provincia de Ica, haría demasiado calor para la cebolla 2 de 3 meses con calor como el de 1983, y ninguno con el de 1998.');
  assert.equal(titular([0, 2, 0]), 'En la provincia de Ica, haría demasiado calor para la cebolla 2 de 3 meses con calor como el de 1998, y ninguno con el de 1983.');
  assert.equal(titular([0, 2, 2]), 'En la provincia de Ica, haría demasiado calor para la cebolla 2 de 3 meses, tanto con calor como el de 1998 como con el de 1983.');
  assert.equal(titular([0, 0, 0]), 'En la provincia de Ica, ninguno de 3 meses haría demasiado calor para la cebolla, ni con calor como el de 1998 ni con el de 1983.');
  const papa = suya('papa'), suyos = [0, 1, 2].map((k) => ver('papa', { k }).match(/<p class="cad-respuesta"[^>]*>(.*?)<\/p>/s)[1]); assert.equal(new Set(suyos).size, 1); // toque lo que toque, los dos años: con uno solo, ese se leía como el que viene
  assert.equal(dice.titular(papa, papa.lugares[0]).join('').replaceAll('\u00a0', ' '), 'En Barranca, región Lima, haría demasiado calor para la papa 1 de 2 meses con noches como las de 1998, y 2 con las de 1983.');
  const con_ = (...l) => dice.segunda({ ...f, lugares: l }, ica, 2);
  assert.equal(dice.segunda(f, ica, 2), 'Con calor como el de 1983, haría demasiado calor algún mes en 3 de 4 provincias de la costa, que mandan 40 de cada 100\u00a0kg.');
  assert.equal(con_(ica, camana), 'Con calor como el de 1983, haría demasiado calor algún mes en las 2 provincias de la costa, que mandan 35 de cada 100\u00a0kg.');
  assert.equal(con_(ica, camana, { ...sullana, manda: 64 }), 'Con calor como el de 1983, haría demasiado calor algún mes en las 3 provincias de la costa, que mandan casi todo lo que llega.');
  assert.equal(con_(arequipa), 'Con calor como el de 1983, no haría demasiado calor en ninguna provincia de la costa.');
  assert.equal(dice.pregunta(f), '¿Cuántos meses haría más calor del que le conviene a la cebolla cuando florece?');
});

test('este año va contra las mismas semanas de esos dos: 1983 no se lee como lo peor que puede pasar', () => {
  const f = suya('papa'), de_ = (ahora, x = f.lugares[0]) => dice.esteAnio({ ...f, regla: { ...f.regla, casos: { ahora } } }, x);
  assert.equal(de_(AHORA_), 'En las cuatro semanas al 27 de diciembre, las noches de Barranca estuvieron 7\u00a0°C sobre lo usual; antes del verano de 1998, 3,7, y antes del de 1983, 3,6.');
  const marzo = (da, hasta = '2027-03-14') => ({ ...AHORA_, hasta, entonces: [{ hasta: '1998-03-14' }, { hasta: '1983-03-14' }], lugares: [{ lugar: '1502', da }] });
  assert.match(de_(marzo([-0.4, 3, -0.2])), /^En las cuatro semanas al 14 de marzo, las noches de Barranca estuvieron 0,4\u00a0°C bajo lo usual; en 1998, 3, y en 1983, −0,2\.$/);
  assert.deepEqual([de_(undefined), de_(AHORA_, f.lugares[1])], ['', '']);
  const [arriba, abajo] = ver('papa').split('<details'); assert.doesNotMatch(arriba, /cuatro semanas/); assert.match(abajo, /En las cuatro semanas al 27 de diciembre/); // «hoy, 7; entonces, 3,6» arriba hacía apostar a que viene 1983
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
  const papa = suya('papa'), cebolla = suya('cebolla'), que = (x, f = papa) => [0, 1, 2].map((i) => dice.queFue(f, x, i));
  assert.deepEqual(que(papa.lugares[0]), ['lo de siempre en esos meses', 'de abril a mayo, 1\u00a0°C sobre lo usual', 'de abril a mayo, 3,4\u00a0°C sobre lo usual']); // 1,5 y 0,5; 4,5 y 2,2
  assert.equal(que(cebolla.lugares[0], cebolla)[2], 'de enero a marzo, 3,2\u00a0°C sobre lo usual'); // 3, 3 y 3,5
  const largo = { valores: new Map([[1, 1], [2, 2], [3, 3], [4, 4], [5, 90]].map(([m, v]) => [`2027-0${m}`, [0, v, -v]])) };
  assert.deepEqual(que(largo, cebolla).slice(1), ['de enero a abril, 2,5\u00a0°C sobre lo usual', 'de enero a abril, 2,5\u00a0°C bajo lo usual']); // solo los cuatro que vienen
});

test('ninguna frase dice cuál de los tres vendrá, ni cuánto se perdería', () => {
  for (const id of ['papa', 'cebolla']) for (const k of [0, 1, 2]) assert.doesNotMatch(sinMarcas(ver(id, { k })), /rendir|% menos|de mandar|probable|pron[oó]stico|se espera|lo peor|vendrá|será|undefined|NaN|firma|borrador|valida|revis|pendiente|todav[ií]a|modelo|no se sabe/i);
});

// --- El dibujo --------------------------------------------------------------------------------------------------------------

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
});

test('la fuente es la de las noches de esos años, y las barras se reparten el alto entre las provincias que hay', () => {
  assert.match(sinMarcas(ver('papa')), /Fuente: SENAMHI [^,P]/); assert.match(sinMarcas(ver('papa', {}, [PAPA({ fuente: { institucion: 'SENAMHI, PISCOt', url: 'https://ejemplo.pe/n' } })])), /Fuente: SENAMHI [^,P]/); assert.match(sinMarcas(ver('papa', {}, [PAPA({ fuente: undefined })])), /Fuente: Otra/);
  const alto = (todo) => Number(String(pagina(estado('cebolla'), { ...M, alto: todo })).match(/<td[^>]*><svg height="([\d.]+)"/)[1]); // cuatro provincias, y 24 para la cifra de cada una
  assert.deepEqual([alto(200), alto(100), alto(900)], [26, 20, 64]);
});

test('la provincia que se toca cambia el titular', () => {
  assert.match(sinMarcas(ver('papa', { lugar: '1101' })), /En la provincia de Ica, ninguno de 2 meses haría demasiado calor para la papa, ni con noches como las de 1998 ni con las de 1983\./);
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
