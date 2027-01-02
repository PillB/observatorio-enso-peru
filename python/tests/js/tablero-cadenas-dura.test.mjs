// «El Niño en 2027»: lo que se espera va siempre primero y a la vista, y de ningún alimento se dice cuánto faltaría ni cuánto menos rendiría. Las cifras de los alimentos de este archivo son inventadas.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const de = (m) => import(new URL(`../../../public/assets/js/tablero/cadenas/${m}.js`, import.meta.url));
const [{ alTocar, aQuieto, pagina, QUIETO }, M, D, O] = await Promise.all(['dura', 'dura-modelo', 'dura-dice', 'dura-otros'].map(de));
const DOC = JSON.parse(readFileSync(new URL('../fixtures/cadenas/nino-2027.json', import.meta.url), 'utf8')), HOY = '2027-01-01';
const NOMBRES = new Map([['papa', 'Papa'], ['cebolla', 'Cebolla'], ['tomate', 'Tomate'], ['zanahoria', 'Zanahoria'], ['limon', 'Limón']]);
/** Lo sembrado en otros años, con cifras inventadas. */
const SEMBRADO = {
  id: 'papa', titulo: 'Qué se sembró de ejemplo', campanas: '2000-01 a 2024-25', vence: '2027-12-31', fuentes: [{ institucion: 'Siembras de ejemplo', url: 'https://example.org/siembras' }],
  seca: { frase: 'Y en la más seca, mucho menos.', campana: '2022-23', porcentajeDeLluvia: -50, esperado: -3, valor: -8 },
  lluvia: { frase: 'Con poca lluvia, menos.', porcentajeDeLluvia: -40, valor: -5, rango: [-10, -2] }, precio: { frase: 'Con precio, igual.', porcentajeDePrecio: 60, valor: 2, rango: [-1, 5] },
  calor: { frase: 'Con calor, no se ve.', grados: 0.5, papa: { valor: -1, rango: [-4, 1] }, verduras: { valor: 3, rango: [-0.2, 6] } },
};
/** El mismo documento con otra cosa en la tabla del ENFEN. */
const con = (mas, calendario = DOC.calendario) => ({ duracion: [{ ...DOC.duracion[0], ...mas }], calendario });
const hace = (doc = DOC, hoy = HOY) => M.prepara(doc, NOMBRES, hoy), m = hace();
const MIDE = { letra: 13, ancha: true, corta: false, mes: 100, alto: 50, tubos: 90, fila: 17, doble: 33, quieto: true };
const ver = (camino = null, { mide = {}, alimento = 'papa', aceituna = false, dura = {}, doc = DOC } = {}) => String(pagina({ nino: hace(doc), alimento, aceituna, dura: { ...QUIETO, camino, ...dura } }, { ...MIDE, ...mide }));
const limpio = (x) => String(x).replace(/<svg[\s\S]*?<\/svg>\s*<\/svg>/g, ' ').replace(/<[^>]+>/g, '').replace(/[\s\u00a0]+/g, ' ').trim();
const trozo = (h, clase) => limpio(h.match(new RegExp(`<(\\w+)[^>]*class="[^"]*${clase}[^"]*"[^>]*>([\\s\\S]*?)</\\1>`))?.[2] ?? '');
const botones = (h) => [...h.matchAll(/<button type="button" data-dura="([^"]+)" aria-pressed="(\w+)">([\s\S]*?)<\/button>/g)].map(([, id, puesto, x]) => [id, puesto, limpio(x.replace(/<svg[\s\S]*?<\/svg>/g, ' · '))]);
/** Los últimos meses de la tabla con otra posibilidad de seguir fuerte. */
const setiembre = (fuerte) => ({ meses: DOC.duracion[0].meses.map((x) => (x.mes === '2027-09' ? { ...x, fuerte } : x)) });

test('se abre con lo que se espera; el titular dice cuándo termina y las dos posibilidades del último mes de la tabla, y es el mismo con los tres botones', () => {
  const dice = 'Se espera que El Niño termine entre julio y agosto, según el ENFEN. De la zanahoria, la papa, la cebolla y el tomate que se cosechan hasta entonces, se sabe poco todavía. En setiembre, 38 posibilidades de 100 de que siga y 5 de que siga fuerte.';
  assert.deepEqual([null, '1998', '1983', 'largo'].map((c) => trozo(ver(c), 'cad-respuesta')), [dice, dice, dice, dice]);
  assert.match(trozo(ver(null, { doc: con({ meses: DOC.duracion[0].meses.filter((x) => x.mes < '2027-09') }) }), 'cad-respuesta'), /En agosto, 49 posibilidades de 100 de que siga y 9 de que siga fuerte\.$/);
  assert.deepEqual(botones(ver()), [['1998', 'true', 'Lo que se espera: hasta julio o agosto · Con el calor de 1998'], ['1983', 'false', 'Hasta noviembre · Con el calor de 1983'], ['largo', 'false', 'Todo 2027 · Con el calor de 1983 y, desde setiembre, el de 2015']]);
  for (const [, , x] of botones(ver('largo'))) assert.doesNotMatch(x, /posibilidad|de 100|fuerte/); // un número en el botón se lee como la posibilidad del botón
  assert.deepEqual(botones(ver('largo')).map(([, puesto]) => puesto), ['false', 'false', 'true']);
  assert.equal(trozo(ver(), 'cad-semana'), 'ENFEN, 30 dic Próximo comunicado: 15 ene');
});

/** El mismo calendario con la respuesta de las siembras que se pida: cuántas de cada alimento, desde enero, se saben. */
const sabiendo = (cuantas, quita = []) => con({}, DOC.calendario.filter((f) => !quita.includes(f.alimento)).map((f) => ({ ...f, ...(f.siembras && { siembras: f.siembras.map((s) => (Number(s.cosecha.slice(5)) <= (cuantas[f.alimento] ?? 0) && s.da.every((x) => !x) ? { ...s, da: s.da.map(() => ({ pasa: 0 })) } : s)) }) })));
test('de lo que se cosecha hasta entonces se sabe poco: lo dice el titular mientras dos de cada tres casillas no tengan respuesta, y nombra los alimentos', () => {
  const dice = (doc, hoy) => { const x = hace(doc, hoy); return [M.seSabePoco(x), (limpio(D.titular(x)).match(/D[^.]* se cosechan? hasta entonces, se sabe poco todavía\./) ?? [null])[0], String(D.titular(x)).includes('dur-debajo')]; }, sin = ['zanahoria'];
  assert.deepEqual([4, 5].map((cebolla) => dice(sabiendo({ cebolla }, sin))), [[true, 'De la papa, la cebolla y el tomate que se cosechan hasta entonces, se sabe poco todavía.', true], [false, null, false]]); // 16 de 24 y 15 de 24
  assert.deepEqual([5, 6].map((cebolla) => dice(sabiendo({ cebolla }, sin), '2027-02-02')[0]), [true, false]); // enero ya pasó y no se cuenta: 14 de 21 son dos tercios justos
  assert.equal(dice(sabiendo({}, ['papa', 'cebolla', 'zanahoria']))[1], 'Del tomate que se cosecha hasta entonces, se sabe poco todavía.');
  assert.match(String(D.titular(m)), /<strong>se sabe poco todavía<\/strong>/); assert.match(String(D.titular(hace(sabiendo({ cebolla: 8, tomate: 8 })))), /según el ENFEN\. <span class="dur-posible" data-desde="1">En setiembre/);
});

test('cuál es el que se espera lo decide la fecha del ENFEN: si la mueve, la marca se mueve con ella', () => {
  const marca = (mas) => { const x = hace(con(mas)); return [x.base.id, x.base.esperado, botones(ver(null, { doc: con(mas) })).find(([id]) => id === x.base.id)[2].split(' · ')[0]]; };
  assert.deepEqual(marca({}), ['1998', true, 'Lo que se espera: hasta julio o agosto']);
  assert.deepEqual(marca({ termina: ['2027-10', '2027-11'] }), ['1983', true, 'Lo que se espera: hasta octubre o noviembre']);
  assert.deepEqual(marca({ termina: ['2027-04', '2027-05'] }), ['1998', false, 'Lo más parecido a lo que se espera: hasta agosto']); // termina tres meses después: no es ese, y va hasta el suyo
  assert.match(D.siDurara(hace(con({ termina: ['2027-04', '2027-05'] })), hace(con({ termina: ['2027-04', '2027-05'] })).base), /^Con lo más parecido/);
});

test('un comunicado que no pone mes de término: manda el último en que es más probable que siga', () => {
  const x = con({ termina: null }), h = ver(null, { doc: x });
  assert.match(trozo(h, 'cad-respuesta'), /^Lo más probable es que El Niño siga hasta julio, según el ENFEN\. De la zanahoria, [^.]* todavía\. En setiembre, 38 /); assert.match(h, /es más probable que siga</); assert.doesNotMatch(h, /se espera que termine/);
  assert.deepEqual(hace(x).fin, ['2027-07', '2027-07']); assert.equal(botones(h)[0][2], 'Lo que se espera: hasta julio · Con el calor de 1998');
});

test('todo el año se ofrece mientras sea posible, siempre con el mismo nombre: no es un tope de lo que puede pasar', () => {
  const nombres = (v) => botones(ver(null, { doc: con(setiembre(v)) })).map(([, , x]) => x.split(' · ')[0]);
  assert.deepEqual([1, 2, 19, 20, 45].map((v) => nombres(v)[2] ?? 'no está'), ['no está', 'Todo 2027', 'Todo 2027', 'Todo 2027', 'Todo 2027']);
  assert.match(ver('largo', { doc: con(setiembre(1)) }), /data-dura="1998" aria-pressed="true"/); // quien lo miraba vuelve a lo que se espera
});

test('vencida la tabla, o sin ella, la vista no está', () => {
  const vence = con({ vence: '2027-02-02' });
  assert.deepEqual([hace(vence, '2027-02-02') !== null, hace(vence, '2027-02-03'), hace({}), hace(con({ meses: [] }))], [true, null, null, null]);
  for (const quedan of [DOC.calendario.slice(1), DOC.calendario.slice(2)]) { const h = ver('largo', { doc: con({}, quedan) }); assert.equal((h.match(/data-cosecha=/g) ?? []).length, quedan.filter((f) => f.siembras).length); assert.doesNotMatch(h, /undefined|NaN|de papa/); } // un alimento puede salir de la lista por un tiempo
  const solo = ver(null, { doc: con({}, []) }); assert.match(solo, /Se espera que El Niño termine/); assert.doesNotMatch(solo, /undefined|null|Se cosecha/); // sin alimentos queda lo del ENFEN
});

test('lo primero que se lee del alimento es de dónde vendría con más calor del que le conviene: una sola vez, con su nombre y con lo que se espera delante', () => {
  for (const mide of [{}, { ancha: false, corta: true, mes: 27, letra: 11 }]) for (const c of [null, '1983', 'largo']) {
    const h = ver(c, { mide }), dos = trozo(h, 'cad-segunda'); assert.ok(dos.startsWith('Papa. Con lo que se espera, haría más calor del que le conviene en Barranca, '), dos); assert.equal(dos.includes('Si durara'), c !== null);
    assert.equal(h.replace(/<[^>]+>/g, '').replace(/[\s\u00a0]+/g, ' ').split(dos.slice(6)).length, 2, `${c}`); assert.ok(h.indexOf('cad-segunda') < h.indexOf('dur-maquina')); // arriba, y no otra vez al lado de los tubos
  }
  assert.match(trozo(ver(null, { alimento: 'tomate' }), 'cad-segunda'), /^Tomate\. /); assert.match(ver(), /<p class="cad-segunda" data-desde="2">/);
});

/** Lo que traía el documento antes de probarlo con 2023: los kilos que faltarían, lo que rendiría de menos cada mes, un tope y la lluvia del limón. */
const ANTES = con({}, DOC.calendario.map((f) => (f.siembras ? { ...f, lluvia: { caminos: [1, 2, 3].map((v) => Array(12).fill(v * 10)), usual: Array(12).fill(5), mm: 25, fuente: { institucion: 'Lluvia', url: 'https://example.org/l' } },
  lima: { meses: ['2027-09', '2027-12'], da: [[0, 1], [2, 7], [3, 12]], tope: { frase: 'Si se repitiera 2026, de 4 a 15.' } }, siembras: f.siembras.map((s) => ({ ...s, da: s.da.map((x) => x && { ...x, menos: -10, mas: -40 }) })) } : f)));
test('de ningún alimento se dice cuántos kilos faltarían ni cuánto menos rendiría, aunque el documento lo traiga', () => {
  for (const alimento of ['papa', 'cebolla', 'zanahoria', 'limon']) for (const c of [null, '1983', 'largo']) for (const mide of [{}, { ancha: false, corta: true, mes: 27, letra: 11 }]) {
    const h = ver(c, { alimento, mide }); assert.equal(ver(c, { alimento, mide, doc: ANTES }), h, `${alimento} ${c}`);
    assert.doesNotMatch(h.replace(/[\s\u00a0]+/g, ' '), /peor caso|dejarían|faltarían|mandar|rendir|rinde|Solo por el calor|de donde llueve|dur-(menos|quiza|papel|c-menos|llueve)/i, `${alimento} ${c}`);
  }
});

/** Un alimento en el dibujo: lo que dice cada renglón, de arriba abajo, con el mes en que empieza, y cada casilla con cuánto lleva de anaranjado. */
const enMeses = (x, w) => [Math.round(x / 100) + 1, Math.round((Number(x) + Number(w)) / 100)];
const PARTIDO = new Set(['calor en', 'sin calor']);
function renglones(h, id) {
  const li = h.match(new RegExp(`class="dur-quien" data-cosecha="${id}"[\\s\\S]*?</li>`))[0], filas = new Map(), cajas = (clase) => [...li.matchAll(new RegExp(`class="dur-celda ${clase}" x="(\\d+)" y="([\\d.]+)" width="([\\d.]+)"`, 'g'))];
  const texto = [...li.matchAll(/class="dur-cifra" x="([\d.]+)%" y="([\d.]+)"[^>]*>([^<]+)</g)].map(([, ...x]) => x), escritos = texto.flatMap(([x, y, t], i) => (PARTIDO.has(t) ? [[x, (Number(y) + Number(texto[i + 1][1])) / 2, `${t} ${texto[i + 1][2]}`]] : PARTIDO.has(texto[i - 1]?.[2]) ? [] : [[x, y, t]])); // en dos renglones es un solo letrero
  for (const [x, suY, t] of escritos) { const y = Math.round(suY); filas.set(y, [...(filas.get(y) ?? []), [(Number(x) * 12) / 100 + 0.5, t].map((v) => (typeof v === 'number' ? Math.round(v * 2) / 2 : v))]); }
  const parte = (clase) => cajas(clase).map(([, x, y, w]) => [enMeses(x, 0)[0], Number(y), Math.round(Number(w) / 0.94)]);
  return { con: [...li.matchAll(/<span>([^<]+)<\/span>/g)].map(([, t]) => t), filas: [...filas.values()], pasa: parte('dur-pasa'), siempre: parte('dur-siempre'), enteras: cajas('dur-entera').map(([, x, , w]) => enMeses(x, w)),
    rayas: [...li.matchAll(/class="dur-sindato" data-falta="\w+" fill="url\(#([\w-]+)\)" x="([\d.]+)%" y="[\d.]+" width="([\d.]+)%"/g)].map(([, de, x, w]) => [li.includes(`<pattern id="${de}"`), ...enMeses(x * 12, w * 12)]) };
}
test('cada alimento lleva sus cosechas en su mes, lo que se espera arriba y el otro camino debajo; lo que depende del verano va una sola vez', () => {
  const cebolla = renglones(ver('largo'), 'cebolla'); assert.deepEqual([cebolla.con, cebolla.rayas], [['lo que se espera', 'si durara todo 2027'], [[true, 1, 6]]]);
  assert.deepEqual(cebolla.filas, [[[7, 'calor en muy poco'], [8, 'como siempre'], [9, 'calor en muy poco'], [10, 'como siempre'], [11.5, 'sin calor de más']], [[7, 'calor en una parte'], [8, 'calor en una parte'], [9, 'calor en una parte'], [10, 'calor en muy poco'], [11, 'calor en muy poco'], [12, 'calor en una parte']]]);
  const papa = renglones(ver('largo'), 'papa'); assert.deepEqual(papa.filas, [[[1, 'calor en muy poco']], [[9, 'calor en muy poco'], [10, 'calor en muy poco'], [11, 'calor en muy poco'], [12, 'sin calor de más']], [[9, 'calor en una parte'], [10, 'calor en una parte'], [11, 'calor en una parte'], [12, 'calor en una parte']]]); // la de enero ya se decidió: una sola vez, a la mitad del alto; la de enero de 2028 no cabe en este año
  assert.deepEqual(renglones(ver(), 'papa').con, ['calor de más']); // con un solo renglón, su nombre es lo que cuenta
  const gris = (h) => [...h.matchAll(/class="dur-rotulo dur-entre-rayas" x="([\d.]+)%"[^>]*>sin dato</g)].map(([, x]) => Number(x)); assert.deepEqual([...['zanahoria', 'papa', 'cebolla'].map((id) => renglones(ver(), id).rayas), gris(ver())], [[[true, 1, 8]], [[true, 2, 8]], [[true, 1, 6]], [33.3, 37.5]]); // en blanco, o del gris de lo que sí se sabe, se leía como que no pasaba nada
  assert.equal(ver('largo').match(/según el calor de este verano</g).length, 2); // cebolla y tomate
});

test('cada casilla son los 100 kg enteros, y lo anaranjado es la parte que dice el documento: no se lee como lo que va a faltar', () => {
  const zanahoria = renglones(ver(), 'zanahoria'); assert.deepEqual([zanahoria.enteras, zanahoria.pasa.map(([mes, , v]) => [mes, v]), zanahoria.siempre.map(([mes, , v]) => [mes, v])], [[[9, 9], [10, 10], [11, 11], [12, 12]], [[9, 80], [11, 10], [12, 20]], [[10, 6]]]);
  assert.deepEqual(zanahoria.filas.flat().sort(([a], [b]) => a - b), [[9, 'calor en casi todo'], [10, 'como siempre'], [11, 'calor en muy poco'], [12, 'calor en una parte']]);
  assert.deepEqual([...new Set([...ver('largo').matchAll(/class="dur-celda dur-entera" x="\d+" y="[\d.]+" width="([\d.]+)"/g)].map(([, w]) => Number(w) % 100))], [94]); // la casilla entera, también la que junta varios meses
  const dibujo = ver('largo').match(/dur-alimentos[\s\S]*?<\/ul>/)[0]; assert.deepEqual([...dibujo.matchAll(/<text[^>]*>([^<]*\d[^<]*)<\/text>/g)].map(([, t]) => t), []); // las cifras van en la tabla
  const de = (pasa, siempre = 0) => D.enPalabras({ siempre }, { pasa }); assert.deepEqual([100, 99, 75, 74, 60, 59, 40, 39, 15, 14, 1].map((v) => de(v).at(-1)[0]), ['todo', 'casi todo', 'casi todo', 'la mayoría', 'la mayoría', 'la mitad', 'la mitad', 'una parte', 'una parte', 'muy poco', 'muy poco']);
  assert.deepEqual([de(0), de(9, 9), de(9, 8), de(5, 9)], [[['sin calor de más'], ['sin calor', 'de más']], [['como siempre']], [['calor en muy poco'], ['calor en', 'muy poco'], ['muy poco']], [['como siempre']]]);
});

test('los meses seguidos sin calor de más llevan un solo letrero; donde un letrero no cabe, no va', () => {
  const sin = (h, id) => renglones(h, id).filas.flat().filter(([, t]) => t === 'sin calor de más').map(([x]) => x), fono = { mide: { ancha: false, corta: true, mes: 27, letra: 11 } };
  assert.deepEqual([sin(ver(), 'tomate'), sin(ver(), 'cebolla'), sin(ver('largo'), 'cebolla'), sin(ver(), 'papa')], [[10], [11.5], [11.5], [12]]);
  assert.deepEqual([renglones(ver(null, fono), 'tomate').filas, renglones(ver(null, fono), 'cebolla').filas, renglones(ver(null, fono), 'cebolla').pasa.length], [[[[10, 'sin calor de más']]], [], 2]); // en un teléfono queda el dibujo
  const dicho = (h) => [...h.matchAll(/class="dur-dicho" data-desde="1">([^<]*)</g)].map(([, t]) => t); assert.deepEqual(dicho(ver()), []); // ahí las casillas no llevan palabras: se dice debajo
  assert.deepEqual(dicho(ver(null, fono)), ['Calor de más: setiembre, en casi todo; noviembre, en muy poco; diciembre, en una parte.', 'Calor de más: enero, en muy poco; setiembre, en muy poco; octubre, en muy poco; noviembre, en muy poco.', 'Calor de más: julio, en muy poco; setiembre, en muy poco.']); assert.match(dicho(ver('largo', fono))[0], /^Si durara todo 2027, calor de más: setiembre, en todo; octubre, en todo; noviembre, en casi todo; /);
  assert.match(ver(), /aria-label="Tomate, [^"]*diciembre, sin calor de más\./); assert.match(ver(null, fono), /aria-label="Zanahoria, [^"]*setiembre, 80; octubre, 6;/);
});

test('lo que cosechó el país esos años va en la fila de cada alimento, y si hubo menos tierra, se dice', () => {
  const suya = (h, id) => limpio(h.match(new RegExp(`data-cosecha="${id}"[\\s\\S]*?</li>`))[0].match(/class="dur-entonces"[^>]*>([^<]*)</)?.[1] ?? '');
  for (const c of [null, 'largo']) assert.deepEqual(['papa', 'tomate', 'cebolla', 'zanahoria'].map((id) => suya(ver(c), id)), [
    'En 1998 el país cosechó algo más; en 1983, 30 % menos, cuando se cosecharon 28 % menos hectáreas.', 'En 1998 el país cosechó 25 % menos.', 'En 1998 el país cosechó 12 % más; en 1983, 10 % menos.', 'En 1998 el país cosechó 40 % menos; en 1983, 20 % menos.']); // con el año al final, el «menos» se leía como de este año
  assert.equal(D.entonces({ entonces: { anos: [{ ano: '1998', pct: [-20, -5], ha: null }] } }).replace(/\u00a0/g, ' '), 'En 1998 el país cosechó de 5 a 20 % menos.');
  const en1998 = (...pct) => D.entonces({ entonces: { anos: [{ ano: '1998', pct, ha: null }] } }).replace(/\u00a0/g, ' ').match(/^En 1998 el país cosechó (.+)\.$/)[1]; assert.deepEqual([en1998(-9, -1), en1998(5), en1998(2, 10), en1998(-3, 4), en1998(-20)], ['algo menos', '5 % más', 'de 2 a 10 % más', 'de 3 % menos a 4 % más', '20 % menos']); // dos cuentas chicas y para el mismo lado
  assert.equal(suya(ver(null, { doc: con({}, DOC.calendario.map(({ entonces, ...f }) => f)) }), 'papa'), '');
  const fuentes = [...ver().matchAll(/<p class="tb-nota"[\s\S]*$/g)][0][0]; for (const x of ['ENFEN, Informe', 'Fuente de ejemplo', 'Estimado de ejemplo', 'Cosechas de ejemplo', 'Otra fuente']) assert.ok(fuentes.includes(x), x);
});

test('lo que pasa todos los años no se pinta como noticia, y los alimentos van del que más alcanza al que menos', () => {
  const [agosto, setiembre] = [7, 8].map((i) => m.l.find((f) => f.alimento === 'cebolla').cosechas[i]);
  assert.deepEqual([M.deMas(agosto, { pasa: 10 }), M.deMas(agosto, { pasa: 15 }), M.deMas(agosto, { pasa: 4 }), M.deMas(setiembre, { pasa: 10 }), M.deMas(agosto, null)], [0, 5, 0, 10, 0]);
  const { pasa, siempre } = renglones(ver(), 'cebolla'); assert.deepEqual([pasa.map(([mes]) => mes), siempre.map(([mes]) => mes)], [[7, 9], [8, 10]]);
  assert.match(trozo(ver(), 'dur-clave'), /como siempre/); assert.doesNotMatch(trozo(ver(null, { doc: con({}, DOC.calendario.map((f) => ({ ...f, ...(f.siembras && { siembras: f.siembras.map((s) => ({ ...s, siempre: 0 })) }) }))) }), 'dur-clave'), /como siempre/);
  assert.deepEqual(m.l.map((f) => f.nombre), ['Zanahoria', 'Papa', 'Cebolla', 'Tomate']); assert.doesNotMatch(limpio(ver('largo')), /del año/); // con cuánto alcanza se ordenan, pero no se dice: se leería como lo que va a faltar
  const alReves = con({}, DOC.calendario.map((f) => (f.alimento === 'tomate' ? { ...f, siembras: f.siembras.map((s) => ({ ...s, da: s.da.map((x) => x && { pasa: 100 }) })) } : f))); assert.equal(hace(alReves).l[0].nombre, 'Tomate');
  const zanahoriaPoca = con({}, DOC.calendario.map((f) => (f.alimento === 'zanahoria' ? { ...f, siembras: f.siembras.map((s) => ({ ...s, mes: 1 })) } : f))); assert.equal(hace(zanahoriaPoca).l[0].nombre, 'Papa'); // pesa lo que llega ese mes
});

test('dónde haría calor de más: con los nombres de los que más mandan y cuántos más son, y siempre con lo que se espera delante', () => {
  const papa = m.l.find((f) => f.alimento === 'papa'), [a, b, c] = m.caminos, dice = (f, x) => limpio(D.donde(m, f, x));
  assert.equal(dice(papa, a), 'Con lo que se espera, haría más calor del que le conviene en Barranca, en lo que se cosecha de setiembre a noviembre.'); // ni enero, que ya se sembró, ni diciembre, que no pasa
  assert.equal(dice(papa, b), 'Con lo que se espera, haría más calor del que le conviene en Barranca, en lo que se cosecha de setiembre a noviembre. Si durara hasta noviembre, en Barranca y Nazca, en lo que se cosecha de setiembre a diciembre.');
  assert.equal(dice(m.l.find((f) => f.alimento === 'cebolla'), a), 'Con lo que se espera, haría más calor del que le conviene en Sullana, en lo que se cosecha en julio y en setiembre.'); // agosto pasa lo mismo que cada año
  assert.match(dice({ ...papa, lugares: [...papa.lugares, { nombre: 'Lima', manda: 1, pasa: ['largo'] }] }, c), /todo 2027, en Barranca, Nazca, Ica[^.]* y Lima, en lo que se cosecha de setiembre a diciembre\.$/);
  const muchos = (n) => ({ ...papa, lugares: Array.from({ length: n }, (_, i) => ({ nombre: `L${i + 1}`, manda: 9 - i, pasa: ['largo'] })) }); assert.deepEqual([dice(muchos(7), c), dice(muchos(8), c)].map((x) => x.match(/sí: en ([^.]*), en lo que/)[1]), ['L1, L2, L3, L4, L5, L6 y L7', 'L1, L2, L3, L4, L5, L6 y 2 lugares más']);
  assert.deepEqual([a, c].map((x) => dice(m.l.at(-1), x)), ['Con lo que se espera, no haría más calor del que le conviene en lo que se cosecha de agosto a diciembre.', 'Ni con lo que se espera ni si durara todo 2027 haría más calor del que le conviene en lo que se cosecha de agosto a diciembre.']);
  const ica = { ...papa, lugares: papa.lugares.filter((x) => x.nombre === 'Ica') }; assert.equal(dice(ica, c), 'Con lo que se espera, no haría más calor del que le conviene en lo que se cosecha de setiembre a diciembre. Si durara todo 2027, sí: en Ica, en lo que se cosecha de setiembre a diciembre.');
  const tomate = m.l.at(-1), soloElVerano = { ...tomate, cosechas: tomate.cosechas.map((s) => s && { ...s, da: s.da.map(() => null) }) }, sinSaber = con({}, DOC.calendario.map((f) => (f.alimento === 'tomate' ? { ...f, siembras: f.siembras.map((s) => ({ ...s, da: s.da.map(() => null) })) } : f)));
  assert.equal(dice(soloElVerano, a), ''); assert.doesNotMatch(ver(null, { alimento: 'tomate', doc: sinSaber }), /cad-segunda/); // si todo depende de este verano, no se dice que no
});

/** Por dónde va un tubo arriba y abajo: el medio de su boca y el de su salida, en meses. */
const puntas = (d) => { const l = [...d.matchAll(/(-?[\d.]+) (-?[\d.]+)/g)].map(([, x, y]) => [Number(x) / 100, Number(y)]), fin = Math.max(...l.map(([, y]) => y)), medio = (h) => { const x = l.filter(([, y]) => y === h).map(([v]) => v); return (Math.min(...x) + Math.max(...x)) / 2; }; return [medio(0), medio(fin)]; };
const tubos = (h, clase) => [...h.match(/dur-tubos[\s\S]*?<\/svg>/)[0].matchAll(new RegExp(`<path class="${clase}" d="([^"]+)"`, 'g'))].map(([, d]) => d);
test('cada tubo baja de su mes de siembra al de su cosecha, y lo anaranjado crece con el camino', () => {
  const en = tubos(ver(), 'dur-hay').map(puntas), papa = m.l.find((f) => f.alimento === 'papa');
  papa.siembras.forEach((s, i) => { const [a, b] = [s.siembra, s.cosecha].map((ym) => M.enElEje(m, ym) + 0.5); assert.ok(Math.abs(en[i][0] - a) < 0.02 && Math.abs(en[i][1] - b) < 0.02, `${s.siembra}: ${en[i]}`); });
  const abajo = (h, clase = 'dur-pasa') => tubos(h, clase).map((d) => { const l = [...d.matchAll(/(-?[\d.]+) 90/g)].map(([, x]) => Number(x)); return Math.round(Math.max(...l) - Math.min(...l)); });
  assert.deepEqual([abajo(ver()).length, abajo(ver('largo')).length], [4, 6]); // con lo que se espera, las dos últimas no pasan
  // la cosecha de noviembre: un tubo de 3 de 100 kg del año, en un mes en que llegan 10; 25 de cada 100 de ese mes son 2,5 de esos 3, y eso es todo lo que se pinta
  for (const [clase, mide] of [['dur-hay', 64.5], ['dur-pasa', 53.75]]) assert.ok(Math.abs(abajo(ver('largo'), clase)[3] - mide) < 1, `${clase}: ${abajo(ver('largo'), clase)[3]}`);
  assert.ok(abajo(ver('largo'))[3] > abajo(ver())[3] * 5); assert.equal(tubos(ver(null, { alimento: 'tomate' }), 'dur-segun').length, 7);
});

test('a medio pasar de un camino a otro, lo que se mueve va entre los dos y las cifras ya son las del nuevo', () => {
  const fondo = (h) => Number(h.match(/class="dur-dura" x="0" y="0" width="([\d.]+)"/)[1]), medio = ver('largo', { dura: { de: '1998', t: 0.5 } });
  assert.deepEqual([fondo(ver()), fondo(medio), fondo(ver('1983')), fondo(ver('largo'))], [800, 1000, 1100, 1200]);
  assert.deepEqual(renglones(medio, 'papa'), renglones(ver('largo'), 'papa'));
  const mayo = (h) => Number(h.match(/<rect class="dur-celda dur-tibia" fill-opacity="([\d.]+)" x="403"/)[1]); assert.ok(mayo(ver()) < mayo(medio) && mayo(medio) < mayo(ver('largo')), [ver(), medio, ver('largo')].map(mayo).join());
});

test('al contar el año, lo que no ha llegado va tapado y no hay nada tapado al terminar; tocar otra vez lo termina', () => {
  assert.match(ver(null, { dura: { hasta: 6, corre: true } }), /class="dur-luego" x="50%" width="50%"/); assert.doesNotMatch(ver(), /dur-luego/);
  const cuadros = [], e = { caja: { isConnected: true }, dura: QUIETO, turno: null }, vistos = [], antes = globalThis.requestAnimationFrame;
  globalThis.requestAnimationFrame = (f) => cuadros.push(f);
  try {
    const pasa = (hora) => cuadros.shift()(hora), pinta = () => vistos.push([e.dura.camino, e.dura.t, Math.round(e.dura.hasta), e.dura.corre]);
    alTocar(e, 'ano', pinta); [0, 2400, 4800].forEach(pasa); assert.deepEqual([vistos.map((x) => x[2]), cuadros.length, e.dura.corre], [[0, 0, 6, 12], 0, false]);
    alTocar(e, 'ano', pinta); pasa(0); alTocar(e, 'ano', pinta); assert.deepEqual([e.dura.corre, e.dura.hasta], [false, 12]); pasa(4000); assert.equal(cuadros.length, 0);
    alTocar(e, 'largo', pinta); assert.deepEqual([e.dura.camino, e.dura.t], ['largo', 0]); pasa(0); pasa(900); assert.deepEqual([e.dura.t, cuadros.length], [1, 0]);
    alTocar(e, '1983', pinta, { quieto: true }); assert.deepEqual([e.dura, cuadros.length], [{ ...QUIETO, camino: '1983' }, 0]); // sin movimiento va directo
    alTocar(e, 'ano', pinta); aQuieto(e); assert.deepEqual(e.dura, { ...QUIETO, camino: '1983' });
  } finally { globalThis.requestAnimationFrame = antes; }
  assert.deepEqual([true, false].map((quieto) => ver(null, { mide: { quieto } }).includes('Ver el año mes a mes')), [false, true]);
});

test('la tabla se corta en setiembre y lo dice ahí mismo; el calor de cada mes se ve venir del mar al campo', () => {
  assert.match(ver(), /La tabla del ENFEN<\/text><text[^>]*>llega a setiembre</); assert.match(ver(null, { mide: { ancha: false, corta: true } }), />llega a set</);
  assert.match(ver('1983'), /aria-label="abril, \+3,5; mayo, \+4,1; junio, \+4,3/); assert.doesNotMatch(ver('1983'), /aria-label="enero, \+2,9/); assert.match(ver('1983'), /aria-label="abril, \+3; mayo, \+4;/); // sin el verano, que no ha pasado
  for (const c of [null, '1983', 'largo']) assert.ok(trozo(ver(c), 'dur-que-es').endsWith('Hasta marzo, más caliente que en los dos.'), c); // por eso van sin cifra, con cualquier botón
  assert.equal(trozo(ver('largo', { doc: con({}, DOC.calendario.map(({ piso, ...f }) => f)) }), 'dur-que-es'), 'El calor de cada mes, si fuera como en 1983 y, desde setiembre, como en 2015.'); // pasado marzo, el documento ya no la trae
  const rayas = (h, clase) => (h.match(new RegExp(`dur-franja ${clase}"[\\s\\S]*?</svg>`))[0].match(/dur-raya/g) ?? []).length; assert.deepEqual([rayas(ver(), 'dur-cinta'), rayas(ver(), 'dur-eje')], [8, 11]); // después de setiembre va un letrero, sin rayas que lo crucen
  const orilla = (h, clase) => Number(h.match(new RegExp(`dur-franja ${clase}"[\\s\\S]*?class="dur-orilla" d="M\\d+ ([\\d.]+)V`))[1]); assert.deepEqual([orilla(ver(), 'dur-cinta') > MIDE.letra, orilla(ver(), 'dur-eje')], [true, 0]); // las rayas van debajo del letrero, no lo tachan
  const sinMar = con({ caminos: DOC.duracion[0].caminos.map(({ mar, caro, ...c }) => c) }); assert.doesNotMatch(ver(null, { doc: sinMar }), />Mar <|En 1998, |NaN|undefined/);
});

test('lo de otros años va en su propio cuadro, con sus meses y sin las rayas de este: primero el alimento que se mira y después los doce', () => {
  const cuadro = (alimento, x = {}) => ver(null, { alimento, ...x }).match(/<section class="[^"]*dur-otros[\s\S]*?<\/section>/)?.[0] ?? '', precios = (h) => h.match(/dur-lo-caro"><h3>([\s\S]*?)<\/h3>[\s\S]*?aria-label="([^"]*)"/).slice(1).map(limpio), frases = (h) => [...h.match(/dur-lo-caro"[\s\S]*?<\/div>\s*(<p[\s\S]*?)<\/div>/)[1].matchAll(/<p class="dur-frase" data-desde="(\d)">([^<]*)</g)].map(([, n, x]) => [n, limpio(x)]);
  assert.deepEqual(precios(cuadro('papa')), ['En 1998, la papa costó al por mayor en Lima, % más que lo usual', 'enero, +10; febrero, −5; marzo, +45; abril, +60; mayo, +85; junio, +95; julio, +130; agosto, +130; setiembre, +135; octubre, +55; noviembre, 0; diciembre, −10']);
  assert.deepEqual(precios(cuadro('cebolla')), ['En 1998, los precios verduras de ejemplo, % más que lo usual', 'enero, +10; febrero, +15; marzo, +40; abril, +40; mayo, +35; junio, +35; julio, +30; agosto, +35; setiembre, +25; octubre, +15; noviembre, −5; diciembre, 0']); // la cebolla no está en ese cuadro: van todos juntos, y lo dice
  assert.deepEqual([frases(cuadro('papa')), frases(cuadro('cebolla'))], [[['1', 'La papa costó el doble o más de julio a setiembre.'], ['2', 'En 1998, caras. En 2023, no.']], [['2', 'En 1998, caras. En 2023, no.']]]);
  const conCosecha = con({ caminos: DOC.duracion[0].caminos.map((c) => (c.caro ? { ...c, caro: { ...c.caro, cosecha: { alimento: 'papa', dice: 'Se cosechó algo más, pero antes.', fuente: { institucion: 'Cuadro de la cosecha', url: 'https://ejemplo.pe/c' } } } } : c)) }), suya = (a) => ver(null, { alimento: a, doc: conCosecha });
  assert.deepEqual(frases(cuadro('papa', { doc: conCosecha })).map(([n, x]) => [n, x.slice(0, 22)]), [['1', 'La papa costó el doble'], ['2', 'Se cosechó algo más, p'], ['2', 'En 1998, caras. En 202']]); // responde por qué costó el doble
  assert.deepEqual(['papa', 'cebolla'].map((a) => [/Se cosechó algo más/, /Cuadro de la cosecha</].map((x) => x.test(suya(a)))), [[true, true], [false, false]]); // la frase y su fuente, solo con el alimento de la cuenta
  const caro = (...l) => O.loMasCaro({ nombre: 'Cebolla' }, l, 1998).replace(/\u00a0/g, ' '); assert.deepEqual([caro(100, 99, 120, 150), caro(10, 61, 30)], ['La cebolla costó el doble o más en enero y de marzo a abril.', 'La cebolla llegó a costar 60 % más que lo usual, en febrero.']);
  const prende = (h) => [...h.matchAll(/fill-opacity="([\d.]+)"/g)].map(([, v]) => Number(v)); assert.deepEqual([prende(cuadro('papa'))[6], prende(cuadro('papa'))[8], prende(cuadro('cebolla'))[3]], [0.7, 0.7, 0.33]); // del doble para arriba, encendida del todo
  for (const a of ['papa', 'cebolla']) { assert.doesNotMatch(cuadro(a), /dur-orilla|dur-dura|dur-fin|dur-luego/); assert.match(cuadro(a), /dur-eje/); } assert.match(ver(), /Otra fuente de ejemplo</);
  assert.equal(cuadro('papa'), ver('largo').match(/<section class="[^"]*dur-otros[\s\S]*?<\/section>/)[0]); assert.doesNotMatch(ver('largo').split('dur-otros')[0], /En 1998, /);
});

test('lo sembrado en otros años: cada vara dice cuánto cambió qué, las tres frases van juntas, y solo la que no toca el cero va llena', () => {
  const conEso = (x = SEMBRADO) => ({ ...DOC, siembra: [x] }), h = ver(null, { doc: conEso() }), [arriba, tabla] = h.split('<details'), filas = [...h.matchAll(/<li><span class="dur-cuando">((?:(?!<svg)[\s\S])*)<\/span><svg[^>]*><rect class="([\w-]+)" x="([\d.]+)%" y="25%" width="([\d.]+)%"[\s\S]*?cx="([\d.]+)%"[\s\S]*?class="dur-de-a">([^<]*)</g)].map(([, a, clase, x, w, c, t]) => [limpio(a), clase, [x, w, c].map(Number), limpio(t)]);
  assert.deepEqual(filas, [
    ['40 % menos de lluvia papa', 'dur-fue', [0, 40, 25], 'de −10 a −2 %'], ['0,5 °C más de calor papa', 'dur-pudo', [30, 25, 45], 'de −4 a +1 %'],
    ['0,5 °C más de calor cebolla, tomate y zanahoria', 'dur-pudo', [49, 31, 65], 'de 0 a +6 %'], ['Papa 60 % más cara papa', 'dur-pudo', [45, 30, 60], 'de −1 a +5 %']]);
  assert.match(limpio(arriba), /Qué se sembró de ejemplo Lluvia ?Con poca lluvia, menos\. ?Y en la más seca, mucho menos\. ?Calor ?Con calor, no se ve\. ?Precio ?Con precio, igual\./); assert.match(tabla, /class="dur-varas"/); assert.doesNotMatch(arriba, /dur-vara/); // las varas, con la tabla
  assert.equal(h.match(/<div data-desde="2"><h3>Qué se sembró de ejemplo<\/h3>\s*<dl [\s\S]*?<\/dl>/)[0].match(/<dt>/g).length, 3); // con lo esencial no queda ni el título, que solo no dice nada
   assert.match(h, /Campañas 2000-01 a 2024-25\. <a[^>]*>Siembras de ejemplo</);
  // La campaña más seca va bajo la lluvia, en la misma escala: lo que fue, lleno; lo que suele ser con esa lluvia, una marca; y lo que va de una a otra, sin nombre.
  const varas = tabla.match(/<ul class="dur-varas">[\s\S]*?<\/ul>/)[0].split('<li>').slice(1), marca = (c, x) => Number(varas[1].match(new RegExp(`class="${c}" ${x}="([\\d.]+)%"`))[1]);
  assert.match(limpio(varas[1]), /^50\s% menos de lluvia papa, al sembrar, en 2022-23 ?−8\s% suele ser −3$/);
  assert.deepEqual([marca('dur-fue', 'cx'), marca('dur-suele', 'x1'), marca('dur-hueco', 'x1'), varas.length], [10, 35, 10, 5]); assert.ok(ver(null, { doc: conEso({ ...SEMBRADO, seca: { ...SEMBRADO.seca, valor: -20 } }) }).includes('<circle class="dur-fue" cx="0%"')); // si pasa a las demás, la escala es la suya
  const sinNada = con({ caminos: DOC.duracion[0].caminos.map(({ caro, ...c }) => c) }), hay = (x, hoy) => String(pagina({ nino: hace(x, hoy), alimento: 'papa', dura: QUIETO }, MIDE)).includes('dur-sembrado');
  assert.deepEqual([hay(conEso()), hay(conEso({ ...SEMBRADO, vence: HOY })), hay(conEso({ ...SEMBRADO, vence: '2026-12-31' })), ver(null, { doc: sinNada }).includes('dur-otros'), hay({ ...sinNada, siembra: [SEMBRADO] })], [true, true, false, false, true]);
});

test('la aceituna: cada cosecha con el mar del invierno de antes y cuánto fue de lo usual, sin renglón para la que viene, y se va el día que vence', () => {
  const OLIVO = { id: 'x', frase: 'Después de dos inviernos, menos de la mitad.', casos: [{ cuando: 1984, valor: 36, mar: 3.3 }, { cuando: 1998, valor: 44, mar: 3 }], ahora: { invierno: 2026, mar: 3.6 }, vence: '2027-11-30', fuentes: [{ quien: 'Cosechas de ejemplo', url: 'https://example.org/a' }, { quien: 'Mar de ejemplo', url: 'https://example.org/b' }] };
  const conElla = (mas = {}, doc = DOC) => ({ ...doc, aceituna: [{ ...OLIVO, ...mas }] }), h = ver(null, { doc: conElla() }), suya = h.slice(h.indexOf('dur-aceituna'), h.indexOf('<details'));
  assert.deepEqual([...suya.matchAll(/<tr><th scope="row">(\d+)<\/th><td>([\s\S]*?)<\/td>[\s\S]*?ace-usual" width="100%"[\s\S]*?ace-fue" width="(\d+)%"[\s\S]*?<b>(\d+)</g)].map(([, ...x]) => x.map(limpio)), [['1984', '+3,3 en 1983', '36', '36'], ['1998', '+3 en 1997', '44', '44']]); assert.match(suya, />Mar en invierno, grados más que lo usual</); // sin «en invierno» se lee como el año entero; y solo, «3,6 °C» es la temperatura del mar
  assert.match(limpio(suya), /Después de dos inviernos, menos de la mitad\. Cosechas de ejemplo.*; Mar de ejemplo.*\./); assert.doesNotMatch(suya, /202[67]|3,6/); // este invierno solo lo nombra la frase
  const enTabla = (x) => /Aceituna\. Lo usual es el promedio de las tres cosechas anteriores\./.test(limpio(x.slice(x.indexOf('<details')))); assert.deepEqual([enTabla(h), enTabla(ver(null, { doc: DOC }))], [true, false]);
  const solo = con({ caminos: DOC.duracion[0].caminos.map(({ caro, ...c }) => c) }), hay = (x) => ver(null, { doc: x }).includes('dur-aceituna');
  assert.deepEqual([hay(conElla({ vence: HOY })), hay(conElla({ vence: '2026-12-31' })), hay(DOC), hay(conElla({}, solo)), ver(null, { doc: solo }).includes('dur-otros')], [true, false, false, true, false]);
  const enLista = (x) => x.match(/<ul class="dur-alimentos">[\s\S]*?<\/ul>/)[0].split('<li ')[1]; assert.match(limpio(`<li ${enLista(h)}`), /^Aceituna ?Al año siguiente de un invierno con el mar muy cálido, el país cosechó menos de la mitad de lo usual: 1984 y 1998\. El invierno de 2026 fue tan cálido como el mayor de esos\. Ver esas cosechas$/);
  assert.match(enLista(h), /data-baja="aceituna"/); assert.match(h, /dur-aceituna"><div><h3 tabindex="-1">/); assert.doesNotMatch(enLista(h), /<svg|sin dato|data-cosecha/); // ni un mes, ni una casilla vacía: se leería como lo que viene
  assert.deepEqual([conElla({ vence: '2026-12-31' }), DOC].map((x) => ver(null, { doc: x }).includes('data-baja')), [false, false]);
  const cuales = (x) => [...(x.match(/<div class="tb-periodo dur-cuales"[\s\S]*?<\/div>/)?.[0] ?? '').matchAll(/<button type="button" data-(\w+)="(\w+)"(?: aria-pressed="(\w+)")?>([^<]*)/g)].map(([, ...y]) => y.join(' ').trim()), fono = { mide: { ancha: false, corta: true, mes: 27, letra: 11 } };
  const TODOS = ver(null, fono).match(/<ul class="dur-alimentos">[\s\S]*?<\/ul>/)[0].match(/<li /g).length, l = cuales(ver(null, { ...fono, doc: conElla() }));
  assert.deepEqual([l.length, l[0], l.filter((x) => x.includes('true')).length, cuales(ver(null, fono)).length, cuales(h)], [TODOS + 1, 'cosecha aceituna false Aceituna', 1, TODOS, []]); // en un teléfono, antes del dibujo; en una pantalla ancha la lista ya está a la vista
});

const FONO = { mide: { ancha: false, corta: true, mes: 27, letra: 11 } }, AMBOS = { ...DOC, aceituna: [{ id: 'x', frase: 'Después de un invierno, menos.', casos: [{ cuando: 1984, valor: 36, mar: 3.3 }], ahora: { invierno: 2026, mar: 3.6 }, vence: '2027-11-30', fuentes: [{ quien: 'Cosechas', url: 'https://example.org/a' }] }] };
const puestos = (h) => [...h.matchAll(/data-cosecha="(\w+)" aria-pressed="true"/g)].map(([, x]) => x), sigue = (h) => limpio(h.slice(h.indexOf('dur-cuales'), h.indexOf('dur-maquina')).replace(/^[\s\S]*?<\/div>/, '')).replace(/<div.*$/, '').trim(), sinTabla = (h) => h.split('<details')[0];
test('en un teléfono, debajo de los botones va lo del que se escoge: su frase, o el cuadro de la aceituna sin nada de otro alimento', () => {
  const todos = ['aceituna', 'zanahoria', 'papa', 'cebolla', 'tomate', 'limon'], h = ver(null, { ...FONO, doc: AMBOS }); assert.deepEqual([...h.slice(h.indexOf('dur-cuales')).split('</div>')[0].matchAll(/data-cosecha="(\w+)"/g)].map(([, x]) => x), todos);
  for (const [x, dice] of [['cebolla', /^Cebolla\. Con lo que se espera, haría/], ['tomate', /^Tomate\. Con lo que se espera, no haría/], ['papa', /^Papa\. Con lo que se espera, haría/]]) { const g = ver(null, { ...FONO, doc: AMBOS, alimento: x }); assert.match(sigue(g), dice); assert.deepEqual([...new Set(puestos(g))], [x]); }
  assert.doesNotMatch(h, /class="dur-dos dur-aceituna/); assert.match(h, /data-baja="aceituna"/); // su cuadro está en un solo sitio, y su renglón lleva a él
  const olivo = ver(null, { ...FONO, doc: AMBOS, aceituna: true }); assert.match(sigue(olivo), /^La aceituna, después de un invierno con el mar muy cálido ?Después de un invierno, menos\./);
  assert.deepEqual(puestos(olivo), ['aceituna']); assert.doesNotMatch(sinTabla(olivo), /dur-tubo|dur-suyo|dur-alimentos|dur-otros|cad-segunda/); assert.match(olivo, /dur-maquina"><h3 class="dur-titulo">Cuánto duraría El Niño<\/h3>/); assert.match(olivo, /dur-cinta/); assert.doesNotMatch(h, /dur-titulo/); assert.equal(limpio(olivo).split('La aceituna, después de').length, 2);
  assert.match(limpio(olivo.slice(olivo.indexOf('<details'))), /Aceituna\. Lo usual es el promedio/); // qué es «lo usual» no se va con las demás cosechas
  for (const mal of [{ doc: AMBOS, aceituna: true }, { ...FONO, aceituna: true }]) assert.match(ver(null, mal), /dur-alimentos/); // en una pantalla ancha, o si ya venció, siguen los demás
});

test('el limón no tiene siembras en la cuenta: dice lo que se cosechó otros años, sin meses, sin casillas y sin nada de este año', () => {
  const renglon = (h) => h.match(/<li class="dur-alimento dur-sin-meses"><span class="dur-quien">Limón[\s\S]*?<\/li>/)?.[0] ?? '', DICE = 'En 1998 el país cosechó 40 % menos; en 1983, 20 % menos.';
  for (const c of [null, 'largo']) for (const alimento of ['papa', 'limon']) { const x = renglon(ver(c, { alimento })); assert.equal(limpio(x), `Limón${DICE}`); assert.doesNotMatch(x, /<svg|<button|calor|2027/); }
  assert.deepEqual(puestos(ver(null, { alimento: 'limon' })), ['zanahoria']); // en una pantalla ancha no tiene dibujo que abrir: se dibuja el primero, y su renglón está a la vista
  const fono = ver('largo', { ...FONO, alimento: 'limon' }); assert.deepEqual([sigue(fono), puestos(fono)], [`Limón. ${DICE}`, ['limon']]); assert.doesNotMatch(sinTabla(fono), /dur-tubo|dur-suyo|dur-alimentos|dur-otros|dur-clave/); assert.match(fono, /dur-cinta/);
  assert.doesNotMatch(ver().match(/<table>[\s\S]*<\/table>/)[0], /Limón/);
  const suFuente = DOC.calendario.map((f) => (f.alimento === 'limon' ? { ...f, entonces: { ...f.entonces, fuente: { institucion: 'Cosechas del limón', url: 'https://example.org/limon' } } } : f)); for (const mas of [{}, FONO]) assert.match(ver(null, { ...mas, doc: con({}, suFuente) }), /Cosechas del limón</);
  const nada = ver(null, { ...FONO, doc: con({}, DOC.calendario.map((f) => (f.alimento === 'limon' ? { ...f, entonces: undefined } : f))) }); assert.doesNotMatch(nada, /Limón|data-cosecha="limon"/); // sin cosechas que contar no hay renglón ni botón vacío
});

test('cuántos meses seguidos llevaría cálido el mar, al lado de los que más duraron: con la frase firmada entera, y se va si no viene', () => {
  const CALIDO = { meses: 4, hasta: '2026-10', siAcaba: [{ mes: '2027-07', meses: 10 }, { mes: '2027-08', meses: 15 }], siSigue: { mes: '2027-12', meses: 20 }, masLargos: { meses: 12 }, dice: 'Van 4. Si acaba, 10 o 15.', fuente: { institucion: 'Mar de ejemplo', url: 'https://example.org/mar' } };
  const suyo = (mas = {}) => ver(null, { doc: con({ calido: { ...CALIDO, ...mas } }) }).match(/<div class="dur-calido">[\s\S]*?<\/ul><\/div><p[^>]*>[^<]*<\/p>/)?.[0], filas = (h) => [...h.matchAll(/<li><span>([^<]*)<\/span>([\s\S]*?)<b>([^<]*)</g)].map(([, a, svg, n]) => [a, [...svg.matchAll(/class="dur-(\w+)"[^>]*? width="([\d.]+)%"/g)].map(([, c, w]) => `${c} ${w}`).join(', '), n]);
  assert.deepEqual(filas(suyo()), [['Los más largos desde 1950', 'otro 60', '12'], ['Si acaba en julio o agosto', 'seria 75, seria 50, ya 20', '10 o 15'], ['Si llegara a diciembre de 2027', 'seria 100, ya 20', '20']]);
  assert.match(limpio(suyo()), /de cualquier fuerza ?ya van 4, hasta octubre/); assert.match(suyo(), /data-desde="2">Van 4\. Si acaba, 10 o 15\.<\/p>$/); assert.match(ver(null, { doc: con({ calido: CALIDO }) }), /Mar de ejemplo</);
  assert.deepEqual(filas(suyo({ siAcaba: [], siSigue: null })).map(([a]) => a), ['Los más largos desde 1950']); assert.doesNotMatch(ver(), /dur-calido/);
});

test('todo el año no se dice en ninguna parte como lo que va a pasar', () => {
  for (const c of [null, '1983', 'largo']) {
    const t = limpio(ver(c)).replace(/Todo 2027(?= ?Con el calor de 1983 y)/, '').replace(/si durara todo 2027/gi, '');
    assert.doesNotMatch(t, /todo 2027|pronóstico|se prevé|durará|faltarán/i, `${c}`); assert.match(ver(c), /dur-orilla/);
  }
  assert.match(limpio(ver('largo')), /Si durara todo 2027, el calor de cada mes sería como en 1983 y, desde setiembre, como en 2015\./);
});

test('todo lo dibujado está en la tabla y se oye: cada siembra con sus dos meses y los tres caminos', () => {
  const filas = [...ver().match(/<table>[\s\S]*<\/table>/)[0].matchAll(/<tr><td>([\s\S]*?)<\/tr>/g)].map(([, x]) => x.split(/<\/td>\s*(?:<td>)?/).map(limpio).filter(Boolean));
  assert.equal(filas.length, DOC.calendario.reduce((s, f) => s + (f.siembras?.length ?? 0), 0));
  assert.ok(filas.some((x) => x.join('|') === 'agosto|enero de 2028|sin calor de más|sin calor de más|10 de 100 kg'), JSON.stringify(filas.slice(0, 14)));
  assert.ok(filas.some((x) => x[0] === 'setiembre de 2026' && x[2] === 'según el calor del verano de 2027'));
  assert.match(ver(), />Se siembra</); assert.match(ver('largo'), /aria-label="Cebolla, de cada 100\u00a0kg [^"]*Con lo que se espera: enero, según el calor del verano de 2027;[^"]*Si durara todo 2027: /);
});
