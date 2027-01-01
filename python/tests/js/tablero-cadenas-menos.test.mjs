// «Cuando llega menos» y lo que pasó detrás de otros cierres por protesta: las frases firmadas, sobre el documento de hoy.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const de = (m) => import(new URL(`../../../public/assets/js/tablero/cadenas/${m}.js`, import.meta.url));
const lee = (ruta) => JSON.parse(readFileSync(new URL(`../../../${ruta}`, import.meta.url), 'utf8'));
const [{ cuandoMenos }, { avisoDe }, { conDocumento, pagina }] = await Promise.all(['menos', 'origen-vistas', 'pantalla'].map(de));
const PARTES = 'python/enso/data/cadenas/partes/', { menosLlega: MENOS } = lee(`${PARTES}menos-llega.json`), { bloqueos: BLOQUEOS } = lee(`${PARTES}bloqueos.json`), HOY = lee('public/assets/tablero/cadenas/cadenas.json');
const sinMarcas = (x) => String(x).replace(/<(svg)[\s\S]*?<\/\1>/g, ' ').replace(/<[^>]+>/g, ' ').replace(/[\s\u00a0]+/g, ' ');
const ver = (id = 'zanahoria', cambios = [-8, -3], x = MENOS) => String(cuandoMenos(x, id, cambios));

// --- Cuando llega menos ---------------------------------------------------------------------------------------------------------

test('las dos frases van juntas y tal cual, con su fuente y sus años; junto al limón, nada', () => {
  assert.ok(sinMarcas(ver()).includes(`${MENOS.frase} ${MENOS.vuelve.frase} MIDAGRI`)); assert.match(sinMarcas(ver()), /de 2019 a 2025\./);
  assert.deepEqual([ver('limon'), ver('papa', [-8, -3], null)], ['', '']);
});
test('la línea que baja es de una falta de una sola semana: al lado de uno que sigue corto, o del que no se sabe, no se dibuja', () => {
  const hay = (...c) => /men-dibujo/.test(ver('papa', c));
  assert.deepEqual([hay(-9.9, -9.9), hay(-10, 0), hay(0, -10), hay(null, 0), hay(0, null), hay(30, 30)], [true, false, false, false, false, true]);
  assert.match(sinMarcas(ver('papa', [-18, -27])), /ya no se nota/); // las frases, sí
});
test('el título dice de quiénes es la cuenta, para que no se lea como el precio del que se mira; la raya y la franja llevan nombre solo si hay dibujo', () => {
  const clave = (...c) => /el precio de antes de la falta.*margen del promedio/.test(sinMarcas(ver('papa', c)));
  assert.match(ver('papa', [0, 0], { ...MENOS, verduras: 31 }), /<h3>Otras 31 verduras: cuando llega menos<\/h3>/);
  assert.deepEqual([clave(0, 0), clave(-18, 0)], [true, false]);
});
test('cada escalón está a la altura de lo medido, el cero es el precio de antes y ningún número suelto se escribe', () => {
  const s = ver(), base = Number(s.match(/men-base" d="M0 ([\d.]+)H/)[1]), y = [...s.match(/men-precio" d="M0 [\d.]+H\d+([^"]+)"/)[1].matchAll(/V([\d.-]+)/g)].map((m) => Number(m[1]));
  const px = (base - y[0]) / MENOS.semanas[0].valor; assert.ok(px > 5);
  MENOS.semanas.forEach(({ valor }, k) => assert.ok(Math.abs(base - y[k] - px * valor) < 0.2, `${k}`));
  const franjas = [...s.matchAll(/men-rango" x="(\d+)" y="([\d.]+)" width="\d+" height="([\d.]+)"/g)].map((m) => [Number(m[2]), Number(m[3])]);
  MENOS.semanas.forEach(({ rango: [a, b] }, k) => assert.ok(Math.abs(base - px * b - franjas[k][0]) < 0.2 && Math.abs(px * (b - a) - franjas[k][1]) < 0.2, `${k}`));
  assert.deepEqual([...s.matchAll(/<text[^>]*>([^<]*)</g)].map((m) => m[1]), ['el precio', 'llega menos', '1 sem.', '2', '3', '4']);
});
test('en la página sale mirando hoy, y no en una semana de atrás', () => {
  const e = (mas) => Object.assign(conDocumento({ caja: { isConnected: true }, n: 4, meta: null, vista: 'origen' }, { ...HOY, menosLlega: MENOS }, Date.parse(HOY.generado)), { paso: -1, pasos: [], puesta: '', ...mas });
  const con = (id, atras = 0) => { const x = e({ alimento: id }), a = x.son.find((y) => y.id === id); return /cuando llega menos/.test(String(pagina({ ...x, i: a.origen.semanas.length - 1 - atras }))); };
  assert.deepEqual([con('tomate'), con('tomate', 1), con('limon')], [true, false, false]);
});

test('en la página, el dibujo depende de lo que llegó de ese alimento en la última semana y en las cuatro', () => {
  const con = (...partes) => { // qué parte de lo usual llegó en cada una de las cuatro últimas semanas
    const d = { ...structuredClone(HOY), menosLlega: MENOS, pronosticos: [] }, o = d.origenes.find((x) => x.nodo === 'abasto-tomate');
    for (const z of [...o.departamentos, ...(o.provincias ?? [])]) partes.forEach((v, k) => { const i = o.semanas.length - 4 + k; z.usual[i] = 100; z.serie[i] = 100 * v; });
    const e = conDocumento({ caja: { isConnected: true }, n: 4, meta: null, vista: 'origen', alimento: 'tomate' }, d, Date.parse(d.generado));
    return /men-dibujo/.test(String(pagina({ ...e, alimento: 'tomate', i: o.semanas.length - 1, paso: -1, pasos: [], puesta: '' })));
  };
  assert.deepEqual([con(1, 1, 1, 1), con(1, 1, 1, 0.8), con(0.7, 0.7, 0.9, 1)], [true, false, false]); // la tercera ya llega como siempre, pero en las cuatro faltó 17 %
});

// --- Un cierre por protesta -----------------------------------------------------------------------------------------------------

const cerrada = (mas) => ({ fecha: '2026-12-31', cierres: [{ via: 'PE-1S', lugar: '0403', km: '709', desde: '2026-12-25', que: 'protesta', ...mas }], origenes: [{ lugar: '0401', nombre: 'Arequipa', parte: 20, ahora: 20, desvio: 'abierto', cortes: [] }], nombres: ['Arequipa'], suele: 20, manda: 20, deAhora: false, parte: 20, sinOtra: 0 });
const aviso = (mas, { viejo = false, bloqueos = BLOQUEOS } = {}) => sinMarcas(avisoDe({ [viejo ? 'vencidos' : 'cortes']: cerrada(mas), nombre: 'Papa', nodo: { sueltos: [], hoy: { fecha: '2026-12-27' } } }, false, { bloqueos }));
test('detrás de un cierre por protesta van las dos frases dentro del aviso; si el reporte no lo dice, ninguna y no se niega', () => {
  const [{ dias, semanas }] = BLOQUEOS, las2 = `${dias.frase} ${semanas.frase}`, cuantas = (t) => [t.includes(dias.frase) || t.includes(semanas.frase), /desde el 25 dic, por una protesta \(MTC/.test(t), (t.match(/protesta/gi) ?? []).length];
  assert.ok(aviso({ protesta: true }).includes(las2));
  assert.deepEqual([aviso({ que: 'huaico' }), aviso({ que: 'huaico', protesta: false }), aviso({ que: 'huaico', protesta: true }, { bloqueos: [] }), aviso({ que: 'huaico', protesta: true }, { viejo: true })].map(cuantas), [[false, false, 0], [false, false, 0], [false, true, 1], [false, true, 1]]);
});
test('en la página, el aviso de una protesta trae lo que pasó en otras', () => {
  const d = structuredClone(HOY), c = d.caminos.find((x) => x.nodo === 'abasto-cebolla'), o = c.origenes.find((x) => x.lugar !== 'otros');
  Object.assign(c, { fecha: d.generado.slice(0, 10) }); Object.assign(o, { parte: 75, ahora: 80, desvio: 'abierto', cortes: [{ via: 'PE-1S', lugar: '0403', km: '709', desde: '2026-12-25', que: 'bloqueo por protesta', protesta: true }] });
  const e = conDocumento({ caja: { isConnected: true }, n: 4, meta: null, vista: 'origen', alimento: 'cebolla' }, { ...d, bloqueos: BLOQUEOS }, Date.parse(d.generado)), a = e.son.find((x) => x.id === 'cebolla');
  assert.ok(sinMarcas(pagina({ ...e, alimento: 'cebolla', i: a.origen.semanas.length - 1, paso: -1, pasos: [], puesta: '' })).includes(BLOQUEOS[0].semanas.frase));
});
