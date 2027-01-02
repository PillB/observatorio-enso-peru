// «Del mayorista al puesto», sin navegador: node --test python/tests/js/tablero-cadenas-puesto.test.mjs
// Las cifras están escritas a mano y son inventadas. Lo esperado se sacó con lápiz, no corriendo el código.
import { readdirSync, readFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import test from 'node:test';

const de = (m) => import(new URL(`../../../public/assets/js/tablero/cadenas/${m}.js`, import.meta.url));
const [{ aperturas, deGolpe, enDia, entre, escala, hasta, porSol, prepara }, dice, { filas, franja, lineas, marcas, partes, puntas, tabla, visitas }, { aLos, elegido, juega, momento, MUEVE, pagina, QUIETO }] = await Promise.all(['puesto-modelo', 'puesto-dice', 'puesto-vistas', 'puesto'].map(de));

const DIAS = ['2026-12-02', '2026-12-04', '2026-12-28', '2026-12-30'];
/** Un alimento que en el puesto costó ``puesto`` y al por mayor ``mayor`` en esos cuatro días. Lo usual en el puesto es 2. */
const nodos = (id, puesto, mayor, mas = {}) => [
  { id: `precio-${id}`, reciente: { variedad: `${id} al por mayor` } },
  { id: `consumo-${id}`, maxDias: 14, fuente: { institucion: 'Una', url: 'https://ejemplo.pe' }, normal: { como: 'mediana' }, hoy: { valor: 1, fecha: '2026-12-27' }, serie: [], visitas: { variedad: id, puesto: DIAS.map((f, k) => [f, puesto[k]]), mayor: DIAS.map((f, k) => [f, mayor[k]]) },
    reciente: { fecha: DIAS[3], valor: puesto[3], indice: puesto[3], variedad: `${id} de puesto`, antes: { fecha: DIAS[0], valor: puesto[0] }, normal: { valor: 2 } }, ...mas }];
const PRONOSTICO = { nodo: 'consumo-limon', publicable: true, corte: '2026-12-27', acierto: { cobertura80: 81 }, semanas: [{ fecha: '2027-01-06', p10: 7, p50: 8, p90: 9, base: 8 }, { fecha: '2027-01-13', p10: 5, p50: 7, p90: 10, base: 8 }] };
const ENLACES = [['alza', 1.06, 0.88], ['baja', 1.12, 0.97]].map(([sentido, valor, pronto]) => ({ de: 'precio-cinco', a: 'consumo-cinco', sentido, efecto: { valor }, curva: [{ semana: 0, valor: 0.1 }, { semana: 1, valor: pronto }] }));
/** Limón: puesto +3 y mayorista +4, casi todo entre las dos últimas. Papa: +1 y +1, de a pocos. Zanahoria: baja 2 en el puesto y 0,50 al por mayor. */
const doc = (pronosticos = []) => ({ enlaces: ENLACES, pronosticos, nodos: [...nodos('papa', [4, 4.4, 4.7, 5], [2, 2.5, 2.5, 3]), ...nodos('limon', [5, 5.1, 5.5, 8], [1, 1.5, 1.6, 5]), ...nodos('zanahoria', [7, 6.5, 5.5, 5], [3, 3, 2, 2.5])] });
const SON = [{ id: 'papa', nombre: 'Papa' }, { id: 'limon', nombre: 'Limón' }, { id: 'zanahoria', nombre: 'Zanahoria' }, { id: 'tomate', nombre: 'Tomate' }];
const suyo = (d) => (n) => d.pronosticos.find((p) => p.nodo === n.id && p.publicable) ?? null;
const con = (d) => prepara(d, SON, suyo(d)), listo = (pron) => con(doc(pron)), limonDe = (p) => p.l.find((a) => a.id === 'limon');
const sinMarcas = (x) => String(x).replace(/<[^>]+>/g, ' ').replace(/[\s\u00a0]+/g, ' ');

// --- La cuenta ------------------------------------------------------------------------------------------------------------

test('van los que tienen precio en el puesto, del que más subió ahí al que más bajó', () => {
  const p = listo();
  assert.deepEqual(p.l.map((a) => [a.id, a.cambiopuesto, a.cambiomayor]), [['limon', 3, 4], ['papa', 1, 1], ['zanahoria', -2, -0.5]]);
  assert.deepEqual(p.fechas, DIAS);
  assert.equal(con({ ...doc(), nodos: [] }), null);
});

test('un precio vale una semana: más viejo, ese día no se sabe; y uno de después no cuenta', () => {
  const l = [['2026-12-01', 3], ['2026-12-05', null], ['2026-12-10', 9]];
  assert.deepEqual(['2026-11-30', '2026-12-01', '2026-12-08', '2026-12-09', '2026-12-10'].map((f) => hasta(l, f)), [null, 3, 3, null, 9]);
});

test('sin precio en una punta, su cambio no se sabe, y el de la otra sí', () => {
  const a = limonDe(listo()), sin = { ...a, visitas: { ...a.visitas, mayor: [] } };
  assert.deepEqual(enDia(sin, DIAS[3]), { mayor: null, puesto: 3 });
  assert.match(dice.segunda(a, enDia(sin, DIAS[3]), DIAS[3], true), /^En cuatro semanas subió S\/\u00a03,00 en el puesto y al por mayor, s\/d\.$/);
  assert.match(sinMarcas(filas({ l: [sin], fechas: DIAS }, { ...momento(estado()), cifras: (x) => enDia(x, DIAS[3]), dibujo: (x) => enDia(x, DIAS[3]) }, { k: 10, altos: [40], ceros: [35] })), /al por mayor s\/d/);
});

test('entre dos visitas el dibujo va por el medio', () => {
  const a = limonDe(listo()), x = entre(a, DIAS, 2.5);
  assert.deepEqual([x.mayor, x.puesto].map((v) => Math.round(v * 100) / 100), [2.3, 1.75]); // de 0,6 a 4 y de 0,5 a 3
  assert.deepEqual(entre(a, DIAS, 3), { mayor: 4, puesto: 3 });
});

test('un sol mide lo mismo en todas las filas, y las filas caben', () => {
  const p = listo([PRONOSTICO]), { k, altos, ceros } = escala(p, { cabe: 1000, fila: 38, grueso: 80 });
  assert.equal(k, 20); // el más ancho cambió 4 soles
  assert.deepEqual(altos, [110, 38, 50]); // limón: sube 3 y su franja, 2 más; zanahoria: baja 2
  assert.deepEqual(ceros, [105, 29, 5]); // el cero va abajo en lo que solo subió y arriba en lo que solo bajó
  const chica = escala(p, { cabe: 160, fila: 38, grueso: 80 });
  assert.ok(chica.k < 20 && chica.altos.reduce((s, x) => s + x, 0) <= 160, JSON.stringify(chica));
  const pasado = con({ ...doc(), nodos: nodos('papa', [4, 9, 4, 4], [2, 2, 2, 2]) });
  assert.equal(escala(pasado, { cabe: 500, fila: 38, grueso: 80 }).altos[0], 90); // lo más ancho fue a la mitad del camino
});

test('se dice cuándo pasó solo si la mitad o más fue entre dos visitas', () => {
  const p = listo(), [limon, papa, zanahoria] = p.l;
  assert.deepEqual(deGolpe(limon), { de: DIAS[2], a: DIAS[3], cambio: 2.5 });
  assert.equal(dice.cuando(limon), 'Entre el 28 y el 30 dic subió S/\u00a02,50 en el puesto.');
  assert.equal(dice.cuando(papa), '');
  assert.match(dice.cuando(zanahoria), /Entre el 4 y el 28 dic bajó S\/\u00a01,00/);
  const mes = { ...limon, visitas: { puesto: [['2026-11-30', 5], ['2026-12-02', 8]] }, desde: '2026-11-30', hasta: '2026-12-02', cambiopuesto: 3 };
  assert.match(dice.cuando(mes), /^Entre el 30 nov y el 2 dic subió/);
  const poco = con({ ...doc(), nodos: nodos('papa', [4, 4.2, 4.2, 4.2], [2, 2, 2, 2]) }).l[0];
  assert.equal(deGolpe(poco), null); // veinte céntimos no son noticia
});

// --- Las frases -----------------------------------------------------------------------------------------------------------

test('el titular dice cuánto cuesta hoy y contra lo usual; en otra visita, lo que costaba ese día', () => {
  const a = limonDe(listo());
  assert.deepEqual(dice.titular(a, DIAS[3], true), ['S/\u00a08,00 el kilo', 'unas 4 veces lo usual en esta época']);
  assert.deepEqual(dice.titular(a, DIAS[1], false), ['El 4 dic, S/\u00a05,10 el kilo', '']);
});

test('lo que cambió cada punta: juntas si fue para el mismo lado, cada una con su verbo si no', () => {
  const a = { desde: DIAS[0] }, f = (puesto, mayor, alFinal = true) => dice.segunda(a, { puesto, mayor }, DIAS[1], alFinal).replaceAll('\u00a0', ' ');
  assert.equal(f(3, 4), 'En cuatro semanas subió S/ 3,00 en el puesto y S/ 4,00 al por mayor.');
  assert.equal(f(-2.4, -0.77), 'En cuatro semanas bajó S/ 2,40 en el puesto y S/ 0,77 al por mayor.');
  assert.equal(f(0.5, -0.2), 'En cuatro semanas subió S/ 0,50 en el puesto y bajó S/ 0,20 al por mayor.');
  assert.equal(f(0.004, 0.69), 'En cuatro semanas no cambió en el puesto y subió S/ 0,69 al por mayor.');
  assert.equal(dice.segunda(a, { puesto: 0, mayor: 0 }, DIAS[0], false), ''); // el primer día nada ha cambiado
  assert.equal(f(1, 1, false), 'Desde el 2 dic subió S/ 1,00 en el puesto y S/ 1,00 al por mayor.');
  assert.deepEqual([3.4, -0.77, 0, 0.004, null].map(dice.conSigno), ['+3,40', '−0,77', '0,00', '0,00', 's/d']);
});

test('cada fila dice lo usual en soles: así se comparan los cinco, y lo que bajó y sigue caro se entiende', () => {
  const fila = (id, l) => sinMarcas(String(pagina(estado({ puesto: con({ ...doc(), nodos: nodos(id, l, [2, 2, 2, 2]) }), alimento: id }), PAGINA)).match(/<button[^>]*data-alimento.*?<\/button>/s)[0]);
  assert.match(fila('papa', [7, 7, 7, 5]), /S\/ 5,00 bajó 2,00 lo usual, S\/ 2,00/);
  assert.match(fila('papa', [4, 4, 4, 5]), /S\/ 5,00 subió 1,00 lo usual, S\/ 2,00/);
  assert.match(fila('papa', [4, 4, 4, 4]), /S\/ 4,00 no cambió/);
});

test('lo que suele pasar va en la ventana de la tabla: junto a un alimento se leía como lo que le va a pasar', () => {
  const h = String(pagina(estado(), PAGINA)), [pantalla, ventana] = h.split('<details');
  assert.doesNotMatch(pantalla, /En el promedio/); assert.match(ventana, /En el promedio de los cinco alimentos, cuando/);
});

test('de un pronóstico con semanas ya vistas, la franja solo sigue con las que vienen', () => {
  const r = { fecha: '2027-01-12', indice: 3 }, semanas = ['2027-01-10', '2027-01-17', '2027-01-24'].map((fecha) => ({ fecha, p10: 2, p50: 3, p90: 5 }));
  assert.deepEqual(aperturas({ pronostico: { semanas }, r }).map((s) => s.fecha), ['2027-01-17', '2027-01-24']);
});

test('las flechas dicen a qué día llevan; la que no lleva a ninguno está apagada', () => {
  const de = (k) => [...String(pagina(estado({ va: k === null ? QUIETO : { k, abre: 0, corre: false } }), PAGINA)).matchAll(/data-visita="(-?1)"[^>]*?(aria-disabled="true")?\s*>([^<]*)</g)].map((m) => [m[1], Boolean(m[2]), m[3]]);
  assert.deepEqual(de(null), [['-1', false, '‹ 28 dic'], ['1', true, '›']]);
  assert.deepEqual(de(1), [['-1', false, '‹ 2 dic'], ['1', false, '28 dic ›']]);
  assert.deepEqual(de(0), [['-1', true, '‹'], ['1', false, '4 dic ›']]);
});

test('lo que suele pasar es del promedio de los cinco, y sale de lo medido', () => {
  const f = (l) => dice.enPromedio(l).replaceAll('\u00a0', ' ');
  assert.equal(f(ENLACES), 'En el promedio de los cinco alimentos, cuando el mayorista cambia S/ 1, el puesto suele cambiar cerca de S/ 1,10, casi todo en la primera semana.');
  const otro = structuredClone(ENLACES); otro[1].efecto.valor = 0.6; otro[0].curva[1].valor = 0.5;
  assert.equal(f(otro), 'En el promedio de los cinco alimentos, cuando el mayorista sube S/ 1, el puesto suele subir cerca de S/ 1,10; cuando el mayorista baja S/ 1, el puesto suele bajar cerca de S/ 0,60.');
  assert.equal(f([ENLACES[1]]), 'En el promedio de los cinco alimentos, cuando el mayorista baja S/ 1, el puesto suele bajar cerca de S/ 1,10, casi todo en la primera semana.');
  assert.equal(f([]), '');
  assert.deepEqual(porSol(ENLACES), { alza: { valor: 1.06, pronto: true }, baja: { valor: 1.12, pronto: true } });
});

// --- El dibujo ------------------------------------------------------------------------------------------------------------

test('el tubo es tan grueso en cada punta como cambió ahí el kilo; si una subió y la otra bajó, son dos', () => {
  const [uno, ...mas] = partes({ mayor: 4, puesto: 3 }, 10);
  assert.deepEqual([uno.clase, mas.length], ['pue-sube', 0]);
  assert.match(uno.d, /^M0 0V-40\.0C.* 100 -30\.0V0Z$/); // lo que subió, del cero hacia arriba
  const [baja] = partes({ mayor: -1, puesto: -2 }, 10); assert.equal(baja.clase, 'pue-baja'); assert.match(baja.d, /^M0 0V10\.0C.* 100 20\.0V0Z$/); // lo que bajó, hacia abajo
  assert.deepEqual(partes({ mayor: 0, puesto: -2 }, 10).map((x) => x.clase), ['pue-baja']);
  const dos = partes({ mayor: 1, puesto: -2 }, 10);
  assert.deepEqual(dos.map((x) => x.clase), ['pue-sube', 'pue-baja']);
  assert.match(dos[0].d, /^M0 0V-10\.0C.* 50 -?0\.0V0Z$/);
  assert.match(dos[1].d, /^M50 0V-?0\.0C.* 100 20\.0V0Z$/);
});

test('la franja de lo que viene sale de donde quedó el precio en el puesto, con la misma escala del tubo', () => {
  const a = limonDe(listo([PRONOSTICO]));
  assert.deepEqual(aperturas(a), [{ fecha: '2027-01-06', abajo: -1, medio: 0, arriba: 1 }, { fecha: '2027-01-13', abajo: -3, medio: -1, arriba: 2 }]);
  assert.equal(franja(a, 10).banda, 'M0 -30.0L50.0 -40.0L100.0 -50.0L100.0 0.0L50.0 -20.0Z'); // el 6 está a la mitad del 30 al 13
  assert.equal(franja(a, 10, 0.5).banda, 'M0 -30.0L50.0 -35.0L100.0 -40.0L100.0 -15.0L50.0 -25.0Z');
});

test('los precios de las puntas no se pisan ni salen de su fila', () => {
  assert.deepEqual(puntas(20, 90, 110), [20, 90]);
  const [a, b] = puntas(28, 32, 60); assert.ok(b - a >= 15 && Math.abs((a + b) / 2 - 30) < 0.01, `${a} ${b}`);
  const [c, d] = puntas(-5, 12, 38); assert.ok(c >= 7 && d <= 38 && d - c >= 15, `${c} ${d}`);
  const [e, f] = puntas(60, 99, 90); assert.ok(f <= 90 - 7 && f - e >= 15, `${e} ${f}`);
});

test('las marcas del eje son redondas, pocas y con el cero', () => {
  assert.deepEqual(marcas(-0.6, 4.1), [0, 2, 4]);
  assert.deepEqual(marcas(-1.4, 2.4), [-1, 0, 1, 2]);
  assert.deepEqual(marcas(-0.15, 0.32), [0, 0.2]);
});

const estado = (mas = {}, pron) => ({ caja: { isConnected: true }, alimento: 'limon', puesto: listo(pron), va: QUIETO, turno: null, ...mas });
const PAGINA = { cabe: 400, fila: 38, grueso: 90, quieto: false, ahora: Date.parse('2027-01-01T12:00:00Z') };
test('las dos líneas salen del mismo cero, y lo de después de la visita que se lee va tenue', () => {
  const e = estado({ va: { k: 1, abre: 0, corre: false } }), h = String(lineas(elegido(e), momento(e)));
  const d = [...h.matchAll(/class="(pue-l-\w+)(?: cad-luego)?" d="([^"]+)"/g)].map((m) => m[2]), y = (x, k) => x.split(/[ML]/).slice(1)[k].split(' ')[1];
  assert.equal(y(d[0], 0), y(d[2], 0)); // las dos empiezan en la misma altura
  assert.deepEqual([d[0], d[1], d[2], d[3]].map((x) => x.split(/[ML]/).length - 1), [4, 2, 4, 2]);
  assert.equal(h.match(/pue-bola cad-luego/g).length, 2);
});

test('la página: cada fila dice sus dos cambios, y el elegido manda en el titular', () => {
  const t = sinMarcas(pagina(estado({}, [PRONOSTICO]), PAGINA));
  for (const parte of [/2–30 dic/, /¿Cuánto cuesta el limón en los puestos de Lima\?/, /S\/ 8,00 el kilo, unas 4 veces lo usual en esta época\./, /Limón al por mayor \+4,00 \. En el puesto, S\/ 8,00 subió 3,00/, /Zanahoria al por mayor −0,50 \. En el puesto, S\/ 5,00 bajó 2,00/, /El 13 ene, entre S\/ 5,00 y S\/ 10,00/, /limon de puesto limon al por mayor/]) assert.match(t, parte);
  assert.doesNotMatch(t, /NaN|undefined|null|Infinity/);
  assert.match(String(pagina(estado(), PAGINA)), /data-alimento="limon" aria-pressed="true"/);
  assert.match(sinMarcas(pagina(estado({ alimento: 'papa' }), PAGINA)), /¿Cuánto cuesta la papa en los puestos de Lima\?/);
});

test('qué quiere decir el grosor se lee antes que los tubos', () => {
  const h = String(pagina(estado({}, [PRONOSTICO]), PAGINA)), clave = h.indexOf('Más grueso, cambió más el precio del kilo');
  assert.ok(clave > 0 && clave < h.indexOf('pue-filas'), `${clave}`); assert.match(sinMarcas(h), /lo más probable hasta el 13 ene/); assert.doesNotMatch(h, /\bcae\b/);
});

test('sin pronósticos no hay columna; con alguno, el sitio de los otros va en blanco y no con lo de otros años', () => {
  const sin = String(pagina(estado(), PAGINA)), uno = String(pagina(estado({}, [PRONOSTICO]), PAGINA));
  assert.match(sin, /pue-sin-viene/); assert.doesNotMatch(sin, /hasta el 13 ene|en enero:/);
  // Lo que costó ese mes otros años, en esa columna, se leía como el pronóstico de ese alimento: 4 de 6 lectores y después 4 de 4. Ya va «lo usual» bajo el precio.
  const lleno = estado({}, [PRONOSTICO]); for (const a of lleno.puesto.l) a.r = { ...a.r, normal: { valor: 2, anos: [2021, 2025] }, usualesQueVienen: [['2027-01-03', 2]] };
  assert.doesNotMatch(String(pagina(lleno, PAGINA)).split('<details')[0], /en enero/);
  assert.doesNotMatch(uno, /pue-sin-viene/); assert.equal(uno.match(/pue-banda/g).length, 1);
  const [pantalla, ventana] = uno.split('<details'); assert.doesNotMatch(pantalla, /de cada 10/); assert.match(ventana, /el precio queda ahí 7 u 8 de cada 10 veces/); assert.doesNotMatch(sin, /de cada 10/); // «¿veces de qué?»
  const subiendo = (cobertura80) => String(pagina(estado({}, [{ ...PRONOSTICO, acierto: { ...PRONOSTICO.acierto, subiendo: { cobertura80 } } }]), PAGINA)).match(/queda ahí (.+?) de cada 10/)[1]; assert.deepEqual([71, 78, null].map(subiendo), ['7', '8', '7 u 8']); // si ya viene subiendo, su rango acierta menos
  assert.doesNotMatch(String(pagina(estado({}, [{ ...PRONOSTICO, publicable: false }]), PAGINA)), /pue-banda/);
  assert.doesNotMatch(String(pagina(estado({ va: { k: 1, abre: 0, corre: false } }, [PRONOSTICO]), PAGINA)), /pue-banda/); // de un día de antes no sale
});

test('si el rango no es de la misma variedad que el precio, sus puntas no van en soles', () => {
  const d = doc([PRONOSTICO]); d.nodos.find((n) => n.id === 'consumo-limon').reciente.indice = 7.5;
  const p = con(d), t = sinMarcas(pagina(estado({ puesto: p }), PAGINA));
  assert.doesNotMatch(t, /S\/ 10,00|El 13 ene, entre/);
  assert.equal(aperturas(limonDe(p))[1].abajo, -2.5); // contra el mismo índice del que sale el rango
});

test('un precio viejo dice hace cuántos días es', () => {
  const viejo = sinMarcas(pagina(estado(), { ...PAGINA, ahora: Date.parse('2027-01-20T12:00:00Z') }));
  assert.match(viejo, /2–30 dic hace 21 días/); assert.match(viejo, /¿Cuánto costaba el limón en los puestos de Lima\?/);
  assert.doesNotMatch(sinMarcas(pagina(estado(), PAGINA)), /hace \d+ días/);
});

test('un alimento cuya última visita es de antes lleva su fecha en la fila', () => {
  const d = doc(), n = d.nodos.find((x) => x.id === 'consumo-papa'); n.visitas.puesto.pop(); n.reciente = { ...n.reciente, fecha: DIAS[2], valor: 4.7, indice: 4.7 };
  assert.match(sinMarcas(pagina(estado({ puesto: con(d) }), PAGINA)), /Papa al por mayor \+1,00 \. En el puesto, S\/ 4,70 subió 0,70 lo usual, S\/ 2,00 al 28 dic/);
});

test('sin dato en una punta no hay tubo, que se leería como que ahí no cambió, ni franja desde un precio que no se sabe', () => {
  const fila = (toca) => { const d = doc([PRONOSTICO]); toca(d.nodos.find((x) => x.id === 'consumo-limon').visitas); return String(pagina(estado({ puesto: con(d) }), PAGINA)).match(/<button[^>]*data-alimento="limon".*?<\/button>/s)[0]; };
  const sinMayor = fila((v) => { v.mayor = v.mayor.slice(1); }), sinPuesto = fila((v) => { v.puesto = [['2026-11-20', 5]]; }), todo = fila(() => {});
  assert.deepEqual([todo, sinMayor, sinPuesto].map((h) => ['pue-hueco', 'pue-sube', 'pue-banda', 'pue-aro'].map((c) => h.split(`class="${c}"`).length - 1)), [[0, 1, 1, 2], [1, 0, 1, 1], [1, 0, 0, 1]]);
  assert.match(sinMarcas(sinMayor), /al por mayor s\/d \. En el puesto, S\/ 8,00 subió 3,00/);
  assert.match(sinMarcas(sinPuesto), /En el puesto, s\/d (?!s\/d)/); // una vez basta
});

test('las tablas traen todo: cada alimento y cada visita, y lo que no hay es s/d', () => {
  const p = listo(), a = limonDe(p);
  assert.match(sinMarcas(tabla(p)), /Limón S\/ 8,00 30 dic S\/ 5,00 \+3,00 \+4,00 limon de puesto limon al por mayor/);
  const v = sinMarcas(visitas({ ...a, visitas: { ...a.visitas, mayor: a.visitas.mayor.slice(1) } }));
  const salta = { ...a, visitas: { ...a.visitas, mayor: [['2026-12-02', 1], ['2026-12-27', 1.3], ['2026-12-30', 5]] } };
  assert.match(sinMarcas(visitas(salta)), /4 dic S\/ 5,10 S\/ 1,00 \(2 dic\) 28 dic S\/ 5,50 S\/ 1,30 \(27 dic\) 30 dic S\/ 8,00 S\/ 5,00 /); // ese día no hubo: el último, con su fecha
  assert.match(v, /2 dic S\/ 5,00 s\/d 4 dic S\/ 5,10 S\/ 1,50 28 dic S\/ 5,50 S\/ 1,60 30 dic S\/ 8,00 S\/ 5,00/);
});

// --- Las cuatro semanas ---------------------------------------------------------------------------------------------------

test('primero pasan los días y después se abre la franja, en menos de cinco segundos', () => {
  assert.deepEqual(aLos(0, 12), { k: 0, abre: 0, corre: true });
  assert.deepEqual(aLos(2000, 12), { k: 6, abre: 0, corre: true });
  assert.deepEqual(aLos(4400, 12), { k: 12, abre: 0.5, corre: true });
  assert.equal(aLos(4999, 12), QUIETO);
  assert.equal(QUIETO.corre, false);
});

test('se cuenta hasta el final, se para al tocar lo mismo, y otra cuenta no deja corriendo la anterior', () => {
  const e = estado(), cola = [], pinto = []; const pinta = () => pinto.push(momento(e).i), corre = (hora) => cola.splice(0).forEach((f) => f(hora));
  juega(e, pinta, (f) => cola.push(f));
  assert.equal(momento(e).i, 0);
  corre(100); corre(2100); assert.equal(momento(e).i, 1); // a la mitad de tres tramos va por 1,5
  juega(e, pinta, (f) => cola.push(f)); assert.equal(cola.length, 2);
  corre(3000); assert.equal(cola.length, 1); // la de antes se acabó sola
  corre(9000); assert.deepEqual([cola.length, e.va, momento(e).alFinal], [0, QUIETO, true]);
  juega(e, pinta, (f) => cola.push(f)); MUEVE.corre(e, pinta); assert.equal(e.va, QUIETO);
  corre(1); assert.equal(cola.length, 0);
  juega(e, pinta, (f) => cola.push(f)); e.caja.isConnected = false; const van = pinto.length; corre(5); assert.deepEqual([cola.length, pinto.length], [0, van]);
});

test('las flechas van de visita en visita, sin pasarse, y en la última vuelve lo de hoy', () => {
  const e = estado(), toca = (q) => { MUEVE[q](e, () => {}); return momento(e).i; };
  assert.deepEqual([toca('1'), toca('-1'), toca('-1'), toca('-1'), toca('-1')], [3, 2, 1, 0, 0]);
  assert.deepEqual([e.va.abre, toca('1'), toca('1'), toca('1'), e.va], [0, 1, 2, 3, QUIETO]);
});

test('quien pidió que nada se mueva pasa los días con las flechas, y no ve un botón que no haría nada', () => {
  const quieta = String(pagina(estado(), { ...PAGINA, quieto: true }));
  assert.doesNotMatch(quieta, /data-visita="corre"/);
  assert.match(quieta, /data-visita="-1"/);
  assert.match(String(pagina(estado(), PAGINA)), /data-visita="corre"[^>]*>▶ Ver cómo pasó</);
  assert.match(String(pagina(estado({ va: { k: 1.2, abre: 0, corre: true } }), PAGINA)), /data-visita="corre"[^>]*>Parar</); // el mismo botón: así no se pierde el foco
});

test('mientras corre no se habla encima: lo que se oye cambia al llegar', () => {
  const e = estado(), oye = () => String(pagina(e, PAGINA)).match(/role="status"[^>]*>([^<]*)</)[1];
  const hoy = oye(); assert.match(hoy, /^2–30 dic\. Limón\. S\/\u00a08,00 el kilo, unas 4 veces/);
  e.va = { k: 1.4, abre: 0, corre: true }; assert.equal(oye(), hoy);
  e.va = { k: 1, abre: 0, corre: false }; assert.doesNotMatch(String(pagina(e, PAGINA)), /Entre el 28/); assert.match(oye(), /^2–4 dic\. Limón\. El 4 dic, S\/\u00a05,10 el kilo\. Desde el 2 dic subió S\/\u00a00,10 en el puesto y S\/\u00a00,50 al por mayor\./);
});

// --- Lo que no va en la pantalla ------------------------------------------------------------------------------------------

test('ningún texto resta un precio de otro, ni dice cuánto falta pasar, ni por qué, ni cómo se hizo', () => {
  const donde = new URL('../../../public/assets/js/tablero/cadenas/', import.meta.url);
  for (const f of readdirSync(donde).filter((x) => x.startsWith('puesto'))) {
    const s = readFileSync(new URL(f, donde), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|\s)\/\/.*$/gm, '');
    assert.deepEqual([f, s.match(/todav[ií]a|\baún\b|falta|ganancia|margen|debido|porque\b|a causa|validaci|pendiente|medido|la prueba|\.frase\b|\.motivo\b/gi)], [f, null]);
    for (const [p] of s.matchAll(/<(?:p|small)\b(?![^>]*(?:data-desde|cad-dice))[^>]*>/g)) assert.ok(/^<small/.test(p), `${f}: ${p} sin data-desde`);
  }
});
