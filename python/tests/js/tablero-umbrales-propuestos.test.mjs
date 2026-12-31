// Los umbrales propuestos: la cuenta (docs/tablero/umbrales), la flecha y la ventana del Tablero, y el bloque que se pone en la página de los expertos.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { gunzipSync } from 'node:zlib';
import { alcanzan, cambios, deHistoria, par, percentil, porAzar } from '../../../docs/tablero/umbrales/calcula.mjs';
import { completa, conHuecos, hastaLaFecha, todo, umbralesDe } from '../../../docs/tablero/umbrales/genera.mjs';
import { conUmbrales, fichasDe } from '../../../docs/tablero/umbrales/pon-umbrales.mjs';
import { datosDe, loQuePide } from '../../../docs/tablero/umbrales/saca-datos.mjs';
import { afuera } from '../../../public/assets/js/tablero/modelo1.js';
import { MEDIDAS } from '../../../public/assets/js/tablero/medidas.js';
import { cincoTemas } from '../../../public/assets/js/tablero/temas.js';
import { UMBRALES } from '../../../public/assets/js/tablero/umbrales-datos.js';
import { SUSTENTO } from '../../../public/assets/js/tablero/umbrales-sustento.js';
import { cuantoCambio, gradoDe, gradoDelTema, nivelDeHoy, plazoDe } from '../../../public/assets/js/tablero/umbrales.js';
import { conEnlaces, detalleUmbrales, porPlazo, traeSustento } from '../../../public/assets/js/tablero/umbrales-vista.js';

const DIR = new URL('../../../docs/tablero/umbrales/', import.meta.url), lee = (r) => readFileSync(new URL(r, DIR), 'utf8');
/** La página real del 30 de diciembre, sin capturas, evidencias ni departamentos, y con las últimas 60 lecturas de cada serie. */
const PAGINA = gunzipSync(readFileSync(new URL('../fixtures/tablero/umbrales/pagina.html.gz', import.meta.url))).toString();
const PROPUESTOS = JSON.parse(lee('umbrales.json')), texto = (h) => String(h).replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');

// --- La cuenta
test('el percentil interpola entre dos datos y el de uno solo es ese', () => {
  assert.deepEqual([percentil([4, 1, 3, 2], 0.75), percentil([1, 2, 3, 4, 5], 0.95), percentil([7], 0.95)], [3.25, 4.8, 7]);
});

test('un cambio de semana usa semanas enteras y el de un año, el mismo día de 52 semanas antes', () => {
  const dias = { cada: 'dia', modo: 'suma', sube: true, puntos: false, minimo: 0 };
  assert.deepEqual(cambios({ ...dias, valores: [...Array(7).fill(10), ...Array(7).fill(15)] }, 'semana'), [50], 'solo caben dos semanas enteras');
  const valores = Array(371).fill(10).fill(12, 364);
  assert.deepEqual(cambios({ ...dias, valores }, 'ano').map(Math.round), [20]);
  assert.deepEqual(cambios({ ...dias, valores, cada: 'semana' }, 'dia'), [], 'un dato semanal no tiene cambio de un día');
});

test('lo que baja cuenta en positivo si bajar es lo malo; sin dato antes, con cero o bajo el mínimo no hay porcentaje', () => {
  const s = { cada: 'semana', modo: 'suma', sube: false, puntos: false, minimo: 5 };
  assert.deepEqual(cambios({ ...s, valores: [100, 80] }, 'semana').map(Math.round), [20]);
  for (const valores of [[0, 80], [null, 80], [4, 80]]) assert.deepEqual(cambios({ ...s, valores }, 'semana'), [], String(valores));
  assert.deepEqual(cambios({ ...s, sube: true, puntos: true, valores: [-1, 2] }, 'semana'), [3], 'en puntos se puede salir de un negativo');
});

test('el par se redondea al paso más cercano, respeta el piso y el tope, y el alto siempre supera al medio', () => {
  assert.deepEqual(par(12.8, 33.7), [15, 30]);
  assert.deepEqual(par(0.4, 2), [5, 10], 'el piso');
  assert.deepEqual(par(279, 1030), [50, 100], 'el tope: duplicarse siempre es alto');
  assert.deepEqual(par(20, 20), [20, 25], 'iguales: el alto pasa al siguiente');
  assert.deepEqual(par(-0.16, 0.44, { puntos: true }), [0.02, 0.5], 'en puntos no hay tope, y nunca menos que cero');
});

test('con 19 comparaciones no hay percentil y con 20 sí', () => {
  const de = (n) => deHistoria({ cada: 'semana', modo: 'suma', sube: true, puntos: false, minimo: 0, valores: Array.from({ length: n + 1 }, (_, k) => 100 + k) }, 'semana');
  assert.equal(de(19), null);
  assert.equal(de(20).n, 20);
});

test('por azar, una cuenta chica pide un cambio más grande que una grande', () => {
  assert.deepEqual(porAzar(15).corte, [50, 75]); // 1,28 × √(2 ÷ 15) = 46,7 % y 1,96 × √(2 ÷ 15) = 71,6 %
  assert.deepEqual(porAzar(124).corte, [15, 25]);
  assert.equal(alcanzan([1, 2, 3, 4], 3, true), 50);
  assert.equal(alcanzan([1, 2, 3, 4], 3, false), 75, 'si lo malo es bajar, cuentan los de ese número o menos');
});

test('el hueco entre dos temporadas de lluvia no es un cambio de una semana', () => {
  const s = conHuecos({ fechas: ['2026-04-19', '2026-04-26', '2026-05-17'], valores: [1, 2, 9] }, 7);
  assert.deepEqual(s.valores, [1, 2, null, null, 9]);
});

test('un total del año se compara con otros años hasta la misma semana, y no con el año en curso', () => {
  const semanas = (ano, n, v) => Array.from({ length: n }, (_, k) => [new Date(Date.UTC(ano, 0, 4 + 7 * k)).toISOString().slice(0, 10), v]);
  assert.deepEqual(hastaLaFecha([...semanas(2024, 52, 10), ...semanas(2025, 40, 5), ...semanas(2026, 52, 99)]).map((x) => x[1]), [520], '2025 está incompleto y 2026 es el que se juzga');
});

test('a un plazo sin historia le toca el más cercano, primero uno más largo', () => {
  assert.deepEqual(completa({ semana: [1, 2], ano: [3, 4] }), { dia: [1, 2], semana: [1, 2], mes: [3, 4], ano: [3, 4] });
  assert.deepEqual(completa({ dia: [1, 2] }).ano, [1, 2]);
});

// --- Lo que se propone
test('lo escrito en los tres archivos es lo que sale de la cuenta', async () => {
  for (const [ruta, dice] of Object.entries(await todo())) assert.ok(lee(ruta) === dice, `${ruta} no es lo que sale de genera.mjs`);
});

test('ningún indicador de la página ni del Tablero queda sin umbral ni sin sustento', () => {
  assert.deepEqual(Object.keys(PROPUESTOS), fichasDe(PAGINA));
  const con = MEDIDAS.filter((m) => !m.sinLector).map((m) => m.id);
  assert.deepEqual([Object.keys(UMBRALES).sort(), Object.keys(SUSTENTO).sort()], [[...con].sort(), [...con].sort()]);
  assert.throws(() => umbralesDe([{ id: 'uno-nuevo', puntos: [] }], {}), /sin umbral propuesto: uno-nuevo/);
});

test('el alto siempre es peor que el medio, en el nivel y en cada plazo, y cada sustento dice sus números', () => {
  const cifra = (x) => new Intl.NumberFormat('es-PE', { useGrouping: false, maximumFractionDigits: 3 }).format(Math.abs(x)).replace('.', ',');
  for (const [id, u] of Object.entries(PROPUESTOS)) {
    const [m, a] = u.nivel, pie = u.pieCambio.replaceAll('\u00a0', '');
    assert.ok(u.peor === 'sube' ? a > m : a < m, `${id}: nivel ${m} y ${a}`);
    assert.ok(u.pieNivel.length > 60 && !/undefined|NaN|null/.test(u.pieNivel + u.pieCambio), id);
    for (const [plazo, [medio, alto]] of Object.entries(u.cambio || {})) {
      assert.ok(medio > 0 && alto > medio, `${id}, ${plazo}`);
      for (const x of [medio, alto]) assert.ok(pie.includes(cifra(x)), `${id}: su sustento no dice ${x}`);
    }
  }
});

test('un umbral oficial o publicado enlaza su fuente, y el que sale de la historia dice con cuántos datos', () => {
  for (const [id, u] of Object.entries(PROPUESTOS)) {
    if (['oficial', 'publicada'].includes(u.base) && id !== 'icen' && id !== 'nino12-semana') assert.match(u.pieNivel, /\]\(https:\/\//, id);
    if (u.base === 'historia') assert.match(u.pieNivel, /En [\d\u00a0]+ (días|semanas|meses|años) \(/, id);
  }
});

// --- La flecha
const antes = (valor, ayer) => ({ delta: valor - ayer, i: { valor, datosHasta: '2027-01-04T12:00:00Z', anterior: { valor: ayer, datosHasta: '2027-01-03T12:00:00Z' } }, subirEsPeor: true });
const grado = (id, cambio, tono = 'peor', mas = {}) => gradoDe({ id, cambio, ...mas }, tono).grado;

test('la flecha va en gris, ámbar o rojo según el corte de ese indicador, justo desde el corte', () => {
  assert.deepEqual(UMBRALES['agua-cortes'].cambio[0], [25, 75], 'los cortes con que se escribió esta prueba');
  assert.deepEqual([124, 125, 174, 175].map((v) => grado('agua', antes(v, 100))), ['gris', 'ambar', 'ambar', 'roja']);
});

test('lo que mejora va en verde, y lo que queda igual en gris, por grande que sea', () => {
  assert.deepEqual([grado('agua', antes(10, 100), 'mejor'), grado('agua', antes(100, 100), 'igual'), grado('uci-disponibles', { ...antes(120, 100), subirEsPeor: false }, 'mejor')], ['verde', 'gris', 'verde']);
});

test('indica la magnitud del corte en porcentaje, y no cuenta la estabilidad como empeoramiento de un tema', () => {
  assert.match(gradoDe({ id: 'agua', cambio: antes(125, 100) }, 'peor').dice, /magnitud para el umbral: 25 %/);
  assert.equal(gradoDelTema({ mandan: [{ id: 'uci-disponibles', cambio: { ...antes(20, 20), subirEsPeor: false } }] }), 'ambar');
});


test('cada plazo tiene su corte: el mismo 30 % es bajo en un día y medio en una semana', () => {
  const c = (frente) => ({ delta: 20, unidad: ' %', frente });
  assert.equal(grado('agua', c('la semana anterior')), 'ambar'); // 10 y 30
  assert.equal(grado('agua', c('ayer')), 'gris'); // 25 y 75
  assert.deepEqual([plazoDe({ cambio: c('x'), tramo: { periodo: 'temporada' } }), plazoDe({ cambio: c('x'), tramo: { periodo: 'mes' } }), plazoDe({ cambio: c('x'), variacion: {}, tramo: { periodo: 'mes' } })], ['ano', 'mes', 'semana'], 'una enfermedad compara siempre semanas');
  const i = (dia) => ({ cambio: { i: { datosHasta: '2027-01-31T12:00:00Z', anterior: { datosHasta: `${dia}T12:00:00Z` } } } });
  assert.deepEqual(['2027-01-30', '2027-01-24', '2026-12-31', '2026-01-31'].map((d) => plazoDe(i(d))), ['dia', 'semana', 'mes', 'ano']);
});

test('con pocos antes se compara contra el mínimo, y desde cero no da un porcentaje infinito', () => {
  const u = { puntos: false, minimo: 5 };
  assert.deepEqual([cuantoCambio(antes(2, 1), u), cuantoCambio(antes(4, 0), u), cuantoCambio(antes(20, 10), u)], [20, 80, 100]);
  assert.equal(cuantoCambio(antes(3, 0), { puntos: false, minimo: 0 }), Infinity);
  assert.equal(cuantoCambio(antes(88, 85), { puntos: true, minimo: 0 }), 3, 'un porcentaje cambia en puntos');
});

test('un número sin umbral propio usa la regla general: la mitad es medio y el doble, alto', () => {
  assert.deepEqual([14, 15, 20].map((v) => grado('no-existe', antes(v, 10))), ['gris', 'ambar', 'roja']);
});

test('la flecha de un tema lleva el color de lo más serio que lo manda, y ámbar si no se sabe cuánto cambió', () => {
  const agua = (v) => ({ id: 'agua', cambio: antes(v, 100) });
  assert.deepEqual([[agua(110)], [agua(110), agua(180)], [agua(110), { id: 'x', cambio: null }], [{ id: 'x', cambio: null }], [{ id: 'agua', cambio: antes(10, 100) }]].map((mandan) => gradoDelTema({ mandan })), ['gris', 'roja', 'gris', 'ambar', 'ambar'], 'el que mejora no cuenta');
});

// --- La ventana
const fila = (id, familia, i) => [{ id, lista: [{ familia, estado: 'vigente', ambito: { nivel: 'pais', codigo: 'PE' }, valor: 0, ...i }] }];
test('la ventana dice los tres niveles, dónde está hoy y que nadie los aprobó', () => {
  const dice = texto(detalleUmbrales({ id: 'conflictos-activos' }, fila('social', 'conflictos-activos', { valor: 166 })));
  assert.match(dice, /el equipo todavía no los aprueba/);
  assert.match(dice, /Nivel, en un mes Bajo menos de 164 Medio de 164 a menos de 168 Alto 168 o más/);
  assert.match(dice, /Ahora 166: nivel medio/);
  assert.equal(String(detalleUmbrales({ id: 'f1' }, [])), '', 'una fórmula propia no tiene umbral');
});

test('el nivel de hoy cambia justo en su corte, se da vuelta si lo malo es bajar y calla si el corte mira otra cosa', () => {
  const de = (id, familia, valor) => nivelDeHoy({ id }, fila(id === 'mercado-total' ? 'alimentos' : 'social', familia, { valor, ...(id === 'mercado-total' && { ambito: { nivel: 'departamento', codigo: '15' } }) }))?.nivel;
  const [m, a] = UMBRALES['conflictos-activos'].nivel, [mm, ma] = UMBRALES['mercado-total'].nivel;
  assert.deepEqual([m - 1, m, a - 1, a].map((v) => de('conflictos-activos', 'conflictos-activos', v)), ['bajo', 'medio', 'medio', 'alto']);
  assert.deepEqual([mm + 1, mm, ma].map((v) => de('mercado-total', 'mercado-total', v)), ['bajo', 'medio', 'alto']);
  assert.equal(nivelDeHoy({ id: 'dengue' }, fila('salud', 'dengue-se', { valor: 9e5 })), null, 'el dengue mira la tasa de 2 semanas, no este número');
  assert.equal(nivelDeHoy({ id: 'fallecidos-lluvias' }, fila('impacto', 'fallecidos-lluvias', { valor: 90 })), null, 'el corte es de lo nuevo de una semana, y este es un total');
});

test('los plazos con el mismo corte van en un renglón', () => {
  assert.deepEqual(porPlazo({ puntos: false, cambio: [[1, 2], [1, 2], [3, 4], [1, 2]] }), [['En un día; en una semana; frente al año pasado', 'medio desde 1 %, alto desde 2 %'], ['En un mes', 'medio desde 3 %, alto desde 4 %']]);
  assert.equal(porPlazo({ puntos: true, cambio: Array(4).fill([1, 2]) })[0][0], 'En cualquier plazo');
});

test('en el sustento solo un enlace https se vuelve enlace: lo demás se escapa', () => {
  const de = (t) => conEnlaces(t).map(String).join('');
  assert.equal(de('<b> [a](javascript:x)'), '&lt;b&gt; [a](javascript:x)');
  assert.match(de('ver [SENAMHI & más](https://x.pe/a) hoy'), /^ver <a href="https:\/\/x\.pe\/a"[^>]*>SENAMHI &amp; más<\/a> hoy$/);
});

test('el sustento llega a su sitio; si falla lo dice, y si la ventana ya cambió no escribe', async () => {
  const caja = (sigue) => { const pies = ['0', '1'].map((pie) => ({ dataset: { pie }, innerHTML: '' })), c = { dataset: { sustento: 'a' }, isConnected: sigue, querySelectorAll: () => pies }; return { pies, querySelector: () => c }; };
  const pide = async () => ({ SUSTENTO: { a: ['uno', 'dos'] } }), va = async (v, p) => { await traeSustento(v, p); return v.pies.map((x) => x.innerHTML); };
  assert.deepEqual(await va(caja(true), pide), ['uno', 'dos']);
  assert.match((await va(caja(true), () => Promise.reject(new Error('sin red'))))[0], /No llegó el sustento/);
  assert.deepEqual(await va(caja(false), pide), ['', '']);
});

// --- La página de los expertos
test('el bloque entra una sola vez en la página, con los números de la cuenta y sin tocar los datos', () => {
  const con = conUmbrales(PAGINA), datos = (h) => h.match(/<script>window\.DATOS=.*?<\/script>/s)[0];
  assert.deepEqual(JSON.parse(con.match(/<script>window\.UMBRALES=(.*?)<\/script>/s)[1]), PROPUESTOS);
  assert.equal(datos(con), datos(PAGINA));
  assert.throws(() => conUmbrales(con), /ya tiene los umbrales/);
});

test('de la página solo se sacan las series, y son las que usa la cuenta', () => {
  const [uno] = datosDe('<script>window.DATOS={"kpis":[{"id":"a","puntos":[["2026-01-01",1]],"poblacion":{"PE":9,"20":2},"corte":{"minimo":3,"rojo":[]},"evid":{"p":[]}}]};</script>').map(loQuePide);
  assert.deepEqual(JSON.parse(JSON.stringify(uno)), { id: 'a', puntos: [['2026-01-01', 1]], poblacion: { PE: 9 }, corte: { minimo: 3 } });
  assert.deepEqual(JSON.parse(lee('datos.json')).map((k) => k.id), fichasDe(PAGINA));
});

test('si la página cambió de forma o trae un indicador nuevo, no se escribe nada', () => {
  const html = (id) => `<script>window.DATOS={"kpis":[{"id":"${id}"}]};</script></style>`;
  assert.throws(() => conUmbrales(html('nuevo'), { otro: {} }), /Fichas sin umbral en umbrales.json: nuevo/);
  assert.throws(() => conUmbrales(html('a'), { a: {} }), /La página cambió/);
});

// --- Los números que cuentan lugares, desde el documento que llega y no con el cambio armado a mano
const EXTERNO = JSON.parse(readFileSync(new URL('../../../docs/tablero/contrato/ejemplos/externo.json', import.meta.url), 'utf8')), AHORA = Date.parse('2027-01-04T12:10:00Z');
/** `eran` lugares siguen en naranja, `mas` pasaron de amarillo a naranja y `quietos` siguen en amarillo. En un aviso, el nivel del dato anterior viene en su escala, que empieza en 1. */
function lugares(familia, dimension, clase, { eran, mas, quietos = 0, valor = 2 }) {
  const uno = (k, hoy, antes) => { const codigo = `20${String(k).padStart(4, '0')}`; return { id: `${familia}:${codigo}`, familia, dimension, nombre: familia, unidad: 'nivel', fuente: 'f', ambito: { nivel: 'distrito', codigo, nombre: codigo }, valor, denominador: null, enlace: null, motivo: null, nivel: { rango: hoy, texto: 'x', escala: 'x', original: hoy }, datosHasta: '2027-01-04T12:00:00Z', estado: 'vigente', anterior: { valor: antes + (clase === 'aviso' ? 1 : 0), datosHasta: '2027-01-03T12:00:00Z' } }; };
  return Array.from({ length: eran + mas + quietos }, (_, k) => uno(k + 1, k < eran + mas ? 2 : 1, k < eran ? 2 : 1));
}
const numeroCon = (id, clase, indicadores) => cincoTemas(afuera({ externo: { ...EXTERNO, indicadores, fuentes: [{ ...EXTERNO.fuentes[0], id: 'f', institucion: 'Una', clase, estado: 'ok' }] }, interno: null, prospectiva: null }, AHORA)).flatMap((t) => t.numeros).find((x) => x.id === id);
const flecha = (x) => [x.cambio.delta, gradoDe(x, 'peor').grado];

test('la flecha de ríos compara las estaciones de más con las que ya estaban altas, y no con la lectura de una', () => {
  const con = (valor, eran, mas) => flecha(numeroCon('rios', 'medicion', lugares('rio-estacion', 'rios', 'medicion', { eran, mas, quietos: 20, valor })));
  for (const valor of [0.4, 2730]) assert.deepEqual([con(valor, 4, 3), con(valor, 20, 3), con(valor, 5, 5)], [[3, 'ambar'], [3, 'gris'], [5, 'roja']], `lectura ${valor}`);
});

test('la de quebradas, con los distritos que ya estaban en naranja o rojo, y no con todos los que tienen aviso', () => {
  const con = (eran, mas, quietos) => { const l = lugares('aviso-quebradas', 'quebradas', 'aviso', { eran, mas, quietos }), n = l.length;
    return flecha(numeroCon('quebradas', 'aviso', [{ ...l[0], id: 'quebradas-distritos:PE', familia: 'quebradas-distritos', unidad: 'distritos', ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, valor: n, anterior: { ...l[0].anterior, valor: n } }, ...l])); };
  assert.deepEqual([con(10, 12, 200), con(100, 12, 0), con(0, 2, 5)], [[12, 'roja'], [12, 'gris'], [2, 'gris']], 'de 0 a 2 no es duplicarse: se compara con 5');
});

test('la de lluvia cuenta lugares y no puntos de nivel, y la ventana dice con qué cortes', () => {
  const x = (eran, mas) => { const l = lugares('aviso-lluvia', 'lluvia', 'aviso', { eran, mas }).map((i, k) => { const codigo = `20${String(k + 1).padStart(2, '0')}`; return { ...i, id: `aviso-lluvia:${codigo}`, ambito: { nivel: 'provincia', codigo, nombre: codigo } }; }); return numeroCon('lluvia', 'aviso', l); };
  assert.deepEqual([flecha(x(20, 2)), flecha(x(6, 3)), flecha(x(6, 6))], [[2, 'gris'], [3, 'ambar'], [6, 'roja']]);
  assert.match(gradoDe(x(6, 3), 'peor').dice, /medio desde 50 %, alto desde 100 %/);
  assert.match(texto(detalleUmbrales(x(6, 3), [])), /cuántos lugares más hay en naranja o rojo: medio desde 50 %, alto desde 100 %/);
});

test('un cambio que cae justo en el corte cuenta, aunque la resta deje decimales de más', () => {
  const de = (valor, antes) => gradoDe({ id: 'precios-anual', cambio: { delta: valor - antes, i: { familia: 'precios-anual', valor, datosHasta: '2026-12-30T12:00:00Z', anterior: { valor: antes, datosHasta: '2026-11-30T12:00:00Z' } }, unidad: 'puntos', subirEsPeor: true } }, 'peor').grado;
  assert.ok(2.3 - 2.1 < 0.2);
  assert.deepEqual([de(2.3, 2.1), de(2.29, 2.1)], ['ambar', 'gris']);
});
