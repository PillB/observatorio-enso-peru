// Las frases que resumen una comparación dicen lo que permite su intervalo (historico-lectura.js). Se corre con
// `node --test` (la lanza tests/test_historico.py).
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { it } from 'node:test';

import { VERDICT } from '../../../public/assets/js/historico-evidencia.js';
import * as L from '../../../public/assets/js/historico-lectura.js';
import * as M from '../../../public/assets/js/historico-model.js';
import { plainEvery } from '../../../public/assets/js/zona.js';

const ROOT = new URL('../../../', import.meta.url);
const json = (path) => JSON.parse(readFileSync(new URL(path, ROOT)));
const sum = json('public/assets/historico/resumen.json'), v = sum.validacion;
const recs = M.decode(json('public/assets/historico/eventos.json'));
const years = M.coverageYears(sum.cobertura.homogenea, 0, 0);
const D = { sum, recs, nino: new Set(sum.aniosNino), great: sum.grandesNinos, hom: new Set(sum.cobertura.origenes) };
const nino = (rr, ic) => ({ prueba: [2016, 2025], aniosNinoPrueba: [2016, 2018, 2022, 2023], nino: { departamento: { grupos: [{ clase: 'sin diferencia clara', rrPrueba: 9, rrPruebaIC: [8, 10] }, { clase: 'mayor', rrPrueba: rr, rrPruebaIC: ic }] } } });

it('la ficha corta el relato, pero no la corrección ni lo que cuenta otro reporte', () => {
  const story = 'a'.repeat(400), fix = '[Conciliación del observatorio: error de transcripción: KmVias 350 → 0.35.]';
  const other = 'Otro reporte del COEN cuenta además: km de vías 0.13, heridos 2.', more = 'También da otras cifras: fallecidos 1.';
  assert.deepEqual(L.resumen(`${story} ${other} ${more} ${fix}`), { texto: story, notas: [other, more, fix.slice(1, -1)] });
  assert.deepEqual(L.resumen(`${story}${story} ${other}`), { texto: `${'a'.repeat(420)}…`, notas: [other] });
  assert.deepEqual(L.resumen(`${other} ${story} fin.`), { texto: `${other} ${story}`.slice(0, 420) + '…', notas: [] }); // ya se ve entera
  assert.deepEqual(L.resumen(`Huaico. ${fix}`), { texto: `Huaico. ${fix}`, notas: [] });
  assert.deepEqual(L.resumen('b'.repeat(420)), { texto: 'b'.repeat(420), notas: [] });
  assert.equal(L.resumen(`${story} [Revisión del observatorio: ${'c'.repeat(900)}]`).notas[0].length, 421);
  // Termina justo en el corte: ya se ve entera. Un carácter después, va aparte.
  assert.deepEqual([0, 1].map((n) => L.resumen(`${'d'.repeat(420 - other.length - 1 + n)} ${other}`).notas), [[], [other]]);
  const unread = 'Además, nuestro programa no pudo leer el cuadro de daños de un reporte del COEN: esas cifras no están en esta fila.';
  const marked = 'Un reporte del COEN dice que hubo daños, pero no cuántos.';
  assert.deepEqual(L.resumen(`${story} ${marked} ${unread}`), { texto: story, notas: [marked, unread] });
  assert.deepEqual(L.resumen(''), { texto: '', notas: [] });
});

it('de qué lado queda un intervalo: tocar el valor neutro no es quedar a un lado', () => {
  assert.deepEqual([[1.01, 2], [1, 2], [0.5, 1], [0.5, 0.99], [null, 2], undefined].map((x) => L.side(x)), [1, 0, 0, -1, 0, 0]);
  assert.deepEqual([[0.01, 0.1], [-0.1, 0.1], [-0.2, -0.1]].map((x) => L.side(x, 0)), [1, 0, -1]);
});

it('solo dice que el efecto de El Niño se repitió si el intervalo queda sobre 1', () => {
  assert.match(L.ninoReplica(nino(1.21, [0.92, 1.61])), /no alcanzan para saber si el efecto se repitió .*1,21 veces.*0,92–1,61; como el intervalo incluye 1, ni lo confirma ni lo descarta/);
  assert.match(L.ninoReplica(nino(1.5, [1.1, 2])), /^el efecto se repitió en 2016-2025 \(1,50 veces/);
  assert.match(L.ninoReplica(nino(0.6, [0.4, 0.9])), /ocurrió lo contrario/);
  for (const empty of [nino(null, [null, null]), null]) {
    assert.equal(L.ninoReplica(empty), 'aún no hay datos posteriores para comprobarlo');
    assert.match(L.ninoResumen(empty, []), /^En los .*departamentos donde fue claro, aún no hay datos posteriores para comprobarlo\.$/); // decía «En esos departamentos, .»
  }
});

it('con los datos publicados, el sitio no afirma que el efecto de El Niño se repitió', () => {
  const g = v.nino.departamento.grupos.find((x) => x.clase === 'mayor');
  assert.ok(g.rrPruebaIC[0] < 1 && g.rrPruebaIC[1] > 1, 'si esto cambia, la frase cambia sola: revise la documentación');
  assert.match(L.ninoReplica(v), /no alcanzan para saber/);
  // La razón de 2016-2025 es la de los 8 departamentos, no la de los dos que nombra la frase anterior.
  assert.match(L.ninoResumen(v, v.sensibilidadNino), /solo en Piura y Tumbes\. En los 8 departamentos donde fue claro, los datos de 2016-2025/);
});

it('las tres formas de medir El Niño: nombra en cuáles departamentos coincide cada una', () => {
  const s = L.ninoMetodos(v.sensibilidadNino);
  assert.match(s, /en 8 departamentos \(/);
  assert.match(s, /por grado de ICEN, también en todos/);
  assert.match(s, /con la regla anterior, solo en Piura y Tumbes\.$/);
  const row = (nombre, a, b) => ({ codigo: nombre, nombre, razonIC: [1.2, 3], porGradoICENIC: a, razonReglaAnteriorIC: b });
  assert.match(L.ninoMetodos([row('A', [0.9, 2], [0.9, 2]), { ...row('Perú', [2, 3], [2, 3]), codigo: 'PE' }]), /en 1 departamentos \(A\).*ICEN, en ninguno.*anterior, en ninguno/);
  assert.equal(L.ninoMetodos([]), '');
});

it('el inventario del INGEMMET no se anuncia como mejor para las emergencias graves', () => {
  const s = L.inventario(v);
  assert.match(s, /^Frente a la frecuencia histórica, .*hasta 2015 ordenan los distritos mejor para todas las emergencias \(AUC 0,61 frente a 0,54\)/);
  // Un distrito grande tiene más puntos y más emergencias: con solo la superficie se ordena igual de bien, o mejor.
  assert.match(s, /En ningún caso le ganan a ordenarlos solo por su superficie \(AUC 0,59–0,65\)/);
  assert.deepEqual(v.inventario.pruebas.map(L.inventarioLectura), ['Mejor que la frecuencia; sin diferencia clara con la superficie',
    'Sin diferencia clara con la frecuencia; sin diferencia clara con la superficie', 'Sin diferencia clara con la frecuencia; peor que la superficie',
    'Sin diferencia clara con la frecuencia; peor que la superficie']);
  const tie = s.split('sin diferencia clara')[1];
  assert.match(tie, /con fallecidos o desaparecidos \(AUC 0,61 frente a 0,61\)/);
  assert.match(tie, /con fallecidos o 10 o más viviendas destruidas/);
  const one = (ic) => ({ inventario: { hasta: 2015, pruebas: [{ emergencias: 'todas', aucInventario: 0.6, aucFrecuencia: 0.5, aucSuperficie: 0.5, diferencia: 0.1, diferenciaIC: ic, diferenciaSuperficieIC: ic }] } });
  assert.match(L.inventario(one([-0.2, -0.1])), /^Frente a la frecuencia histórica, .* los distritos peor para todas/);
  assert.doesNotMatch(L.inventario(one([-0.01, 0.2])), /mejor/);
  assert.match(L.inventario(one([0.1, 0.2])), /También le ganan a ordenarlos solo por su superficie para todas las emergencias\.$/);
  assert.equal(L.inventarioLectura(one([0.1, 0.2]).inventario.pruebas[0]), 'Mejor que la frecuencia; mejor que la superficie');
  assert.equal(L.inventarioLectura(one([-0.2, -0.1]).inventario.pruebas[0]), 'Peor que la frecuencia; peor que la superficie');
  assert.equal(L.inventario({}), '');
});

it('la tarjeta de Mi zona solo dice «más» o «menos» si el intervalo lo permite', () => {
  // Providencia (Amazonas), con 2 años con daños, salía como «Unas 7 veces más».
  const card = (razon, ic, conteo = [2, 6, 1, 39]) => L.ninoTarjeta(razon, ic, conteo, [], [1970, 2014]);
  assert.equal(card(6.5, [0.4, 103.9])[0], 'Faltan años para saberlo');
  assert.deepEqual(card(3.555, [2.332, 5.418]), ['Más lugares con daños', 'que en las demás temporadas: 3,6 veces (IC 95 %: 2,3–5,4)']);
  assert.equal(card(0.4, [0.2, 0.8])[0], 'Menos lugares con daños');
  assert.deepEqual(card(null, null, [0, 6, 0, 39]), ['—', 'sin datos suficientes']);
  // Lima (1501): 1,519 con 1,002–2,302 decía «IC 95 %: 1,0–2,3», y luego «1,00–2,30»: los dos parecen incluir 1.
  assert.match(card(1.519, [1.002, 2.302])[1], /IC 95 %: 1,002–2,302\)/);
  assert.match(card(0.6, [0.4, 0.97])[1], /IC 95 %: 0,40–0,97\)/);
  assert.equal(L.rangoRazon([1, 2.3]), '1,0–2,3'); // aquí sí es 1
  assert.equal(L.rangoRazon([null, null]), '—');
});

it('un distrito es un solo lugar: su tarjeta cuenta años con daños, no «más lugares»', () => {
  const piura = { ...D, recs: recs.filter((r) => r.u.startsWith('20')) }, N = sum.nombres;
  const claros = (d, codes) => codes.map((c) => L.ninoCard(d, c, years)[0]).filter((t) => /^(Más|Menos) /.test(t));
  const listas = [claros(piura, Object.keys(N.distrito).filter((c) => c.startsWith('20'))), claros(D, Object.keys(N.departamento))];
  assert.ok(listas.every((l) => l.length >= 5), `con intervalo claro: ${listas.map((l) => l.length)}`);
  assert.deepEqual(listas.map((l) => [...new Set(l.map((t) => t.replace(/^(Más|Menos) /, '')))]), [['años con daños'], ['lugares con daños']]);
  assert.deepEqual(['20', '2001', '200101'].map(L.queCuenta), ['lugares con daños por año', 'lugares con daños por año', 'años con daños']);
});

it('donde el distrito no alcanza, la tarjeta da los conteos y el área mayor donde sí se sabe', () => {
  // Con «Sin diferencia clara» en grande, Piura, Trujillo, Chiclayo y Tumbes parecían lugares donde El Niño no pesa.
  const [title, note] = L.ninoCard(D, '200101', years);
  assert.equal(title, 'Faltan años para saberlo');
  const seasons = (warm) => years.filter((y) => D.nino.has(y) === warm);
  const hit = (ys) => ys.filter((y) => recs.some((r) => r.u === '200101' && r.o === 'desinventar' && r.hy === y)).length;
  assert.ok(note.startsWith(`En las temporadas 1970 a ${years.at(-1)} (de julio a junio), DesInventar registra daños en ${hit(seasons(true))} de 6 con El Niño y en ${hit(seasons(false))} de 39 de las demás.`), note);
  assert.match(note, / En la provincia de Piura hubo más lugares con daños que en las demás temporadas: 3,9 veces \(IC 95 %: 2,1–7,1\)\.$/);
  // Como la razón, los conteos usan solo la fuente homogénea: un registro de prensa de 1983 no es una temporada con daños.
  assert.deepEqual(M.seasonCounts([{ o: 'curado', hy: 1983 }, { o: 'desinventar', hy: 1984 }], [1983, 1984], new Set([1983]), D.hom), [0, 1, 1, 1]);
  // Si la provincia tampoco alcanza, la del departamento; si ninguna, lo dice sin sonar a «no pasa nada».
  const area = (nombre, razon, ic) => ({ nombre, razon, ic });
  const say = (...mayores) => L.ninoTarjeta(1.4, [0.7, 2.9], [5, 6, 20, 39], mayores, [1970, 2014])[1];
  assert.match(say(area('la provincia de A', 1.5, [0.9, 2]), area('el departamento de B', 2, [1.3, 3])), /En el departamento de B hubo más/);
  assert.match(say(area('la provincia de A', 0.5, [0.3, 0.8])), /En la provincia de A hubo menos/);
  assert.match(say(area('la provincia de A', 1.5, [0.9, 2])), /39 de las demás\. No quiere decir que El Niño no influya aquí\.$/);
  assert.equal(L.ninoCard(D, '20', years)[0], 'Más lugares con daños');
  // Caraz tiene temporadas con daños que solo cuenta otra fuente (el SINPAD, el COEN): los conteos son de la homogénea.
  const caraz = (sources) => M.seasonCounts(recs.filter((r) => r.u === '021201'), years, D.nino, sources);
  const [a, b, c, d] = caraz(D.hom);
  assert.notDeepEqual([a, b, c, d], caraz(null), 'elija otro distrito: este ya no distingue las fuentes');
  assert.ok(L.ninoCard(D, '021201', years)[1].includes(` en ${a} de ${b} con El Niño y en ${c} de ${d} de las demás.`));
});

it('sin razón porque un grupo no tiene daños, la tarjeta da los conteos en vez de «sin datos suficientes»', () => {
  // San Pedro de Lloc: con daños en 4 de 6 temporadas con Niño y en ninguna de las demás, de los contrastes más fuertes.
  const [title, note] = L.ninoCard(D, '130701', years);
  assert.equal(title, 'Faltan años para saberlo');
  assert.match(note, /^En las temporadas 1970 a \d{4} \(de julio a junio\), DesInventar registra daños en 4 de 6 con El Niño y en 0 de 39 de las demás\. En la provincia de Pacasmayo hubo más/);
  const none = (mayores) => L.ninoTarjeta(null, [null, null], [0, 6, 0, 39], mayores, [1970, 2014]);
  assert.deepEqual(none([{ nombre: 'la provincia de A', razon: 2, ic: [1.3, 3] }]), ['Faltan datos para saberlo',
    'DesInventar no registra daños aquí en las temporadas 1970 a 2014 (de julio a junio), y puede faltar alguno. En la provincia de A hubo más lugares con daños que en las demás temporadas: 2,0 veces (IC 95 %: 1,3–3,0).']);
  assert.equal(none([{ nombre: 'la provincia de A', razon: 2, ic: [0.9, 3] }])[0], '—');
});

it('la ficha de Memoria no dice que la frecuencia «no cambia» donde faltan años', () => {
  assert.match(L.ninoFrase(D, '200101', years), /^¿Hay más daños aquí con El Niño costero\? Faltan años para saberlo\. En las temporadas 1970 a .* En la provincia de Piura hubo más/);
  assert.equal(L.ninoFrase(D, '20', years), ''); // ahí la razón alcanza, y la ficha la dice con su intervalo
  // Un distrito con un registro solo de enero de 1970 (temporada 1969): «entre 1970 y 2014» decía que no lo había.
  assert.ok(recs.some((r) => r.u === '150402' && r.o === 'desinventar' && r.d.startsWith('1970-01')));
  assert.match(L.ninoFrase(D, '150402', years), /DesInventar no registra daños aquí en las temporadas 1970 a 2014 \(de julio a junio\)/);
});

it('sin razón, la ficha dice por qué en vez de contradecir sus conteos', () => {
  const st = (area, rows = recs) => M.summarize(rows.filter((r) => r.u.startsWith(area)), years, D.nino, D.great, D.hom, area.length);
  assert.equal(st('130701').razonNino, null);
  assert.equal(L.sinRazon(st('130701')), 'Sin razón: solo hay daños en uno de los dos grupos de temporadas');
  assert.equal(L.sinRazon(st('130701'), true), 'No aplica o datos insuficientes'); // con filtros puede faltar por otra causa
  assert.equal(L.sinRazon(st('130701', [])), 'No aplica o datos insuficientes');
});

it('dice cada cuántos años hubo daños con los conteos, no con el retorno redondeado', () => {
  // 31 de 45 (Huamanga, Anta) llegaba redondeado a 1,5 y salía «uno de cada 2».
  const say = (con) => {
    const st = M.summarize(years.slice(0, con).map((hy) => ({ u: '200101', o: 'desinventar', hy, t: 'x', d: '1990-01-01', muertos: 0 })), years, D.nino, [], D.hom, 6);
    return plainEvery(st.aniosConEvento, st.aniosCobertura, years).split(',')[0];
  };
  assert.deepEqual([45, 41, 40, 31, 30, 29, 27, 26, 15, 10, 1].map(say), ['casi todos los años', 'casi todos los años', 'más de dos de cada tres años',
    'más de dos de cada tres años', 'dos de cada tres años', 'casi dos de cada tres años', 'casi dos de cada tres años', 'más o menos uno de cada 2 años',
    'más o menos uno de cada 3 años', 'más o menos uno de cada 5 años', 'más o menos uno de cada 45 años']);
  assert.equal(plainEvery(0, 45, years), `temporadas 1970-${years.at(-1)} (DesInventar)`);
});

it('la probabilidad en 5 años va con su intervalo y con lo que acertó al probarla', () => {
  assert.equal(L.rangoPct([0.9996, 1]), 'más del 99 %'); // decía «entre 100 % y 100 %» en 19 departamentos
  assert.deepEqual([0.995, 0.994, 0.93].map((lo) => L.rangoPct([lo, 1])), ['más del 99 %', 'entre 99 % y 100 %', 'entre 93 % y 100 %']);
  assert.equal(L.rangoPct([0.342, 0.71]), 'entre 34 % y 71 %');
  assert.equal(L.rangoPct([null, null]), '—');
  const base = 'Al probarla con 2000-2014 en 1891 distritos, mejoró poco sobre decir siempre la tasa media (habilidad de Brier: 0,05; 1 sería perfecto)';
  // Cada distrito, con lo que pasó donde la prueba daba lo mismo: abajo se queda corta, y citar solo el 76 % tranquilizaba.
  assert.equal(L.prob5Prueba(v, '200101', 0.91), `${base}, y donde daba 80 % o más (aquí da 91 %, sin contar el intervalo), hubo daños en el 76 % de 339 casos (un distrito en un periodo de 5 años).`);
  assert.equal(L.prob5Prueba(v, '080914', 0), `${base}, y donde daba 0 % (aquí da 0 %, sin contar el intervalo), hubo daños en el 17 % de 1971 casos (un distrito en un periodo de 5 años).`);
  assert.match(L.prob5Prueba(v, '200101', 0.9996), /aquí da más del 99 %/); // decía «100 %»
  for (const area of ['20', '2001']) assert.equal(L.prob5Prueba(v, area, 0.91), `${base}; en provincias y departamentos no se ha probado.`);
  assert.deepEqual([0, 0.001, 0.199, 0.2, 0.4, 0.6, 0.799, 0.8, 1].map(L.tramo), ['0 %', 'hasta 20 %', 'hasta 20 %', '20-40 %', '40-60 %', '60-80 %', '60-80 %', '80 % o más', '80 % o más']);
  const published = v.calibracion.cruda.confiabilidad;
  assert.deepEqual(published.map((b) => L.tramo(b.predicha)), published.map((b) => b.rango)); // los mismos cortes que Python
  assert.equal(L.prob5Prueba({}, '20', 1), '');
});

it('escribe el cero sin signo y sin funciones que un teléfono viejo no tiene', () => {
  assert.deepEqual([-0.003, 0.073, -0.028, -0.005, 1.005, 0.285].map((x) => L.num(x, 2)), ['0,00', '0,07', '-0,03', '-0,01', '1,01', '0,29']);
  // signDisplay: 'negative' lanza un RangeError antes de Chrome 106, Firefox 116 y Safari 15.4, y Memoria quedaba en blanco.
  const dir = new URL('public/assets/js/', ROOT);
  const files = readdirSync(dir, { recursive: true }).filter((f) => f.endsWith('.js'));
  assert.ok(files.length > 30);
  assert.deepEqual(files.filter((f) => /signDisplay:\s*['"]negative/.test(readFileSync(new URL(f, dir), 'utf8').replace(/\/\*[\s\S]*?\*\//g, ''))), []);
});

it('las cifras del veredicto sobre la prevención son las de la validación', () => {
  const m = VERDICT.summary.match(/el (\d+) % de los (\d+) distritos golpeados en 1982-83 y 1997-98 .* también el (\d+) % de los (\d+) que no/);
  const [both, , none] = v.grandesNinos[0].grupos;
  assert.deepEqual(m.slice(1).map(Number), [Math.round(both.conRegistros * 100), both.distritos, Math.round(none.conRegistros * 100), none.distritos]);
});

it('une listas como se habla', () => {
  assert.equal(L.list(['Lima', 'Ica']), 'Lima e Ica');
  assert.equal(L.list(['Piura', 'Tumbes']), 'Piura y Tumbes');
  assert.equal(L.list(['agua', 'hielo']), 'agua y hielo');
  assert.equal(L.list(['x']), 'x');
});
