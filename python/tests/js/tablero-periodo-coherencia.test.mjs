// Todos los números en todos los periodos, los de las tarjetas y los de Personalizar: lo que dice la cifra, lo que suma su lista y las fechas que dan no se pueden
// contradecir. Recorre el día entero del 30 de diciembre de 2026 (producción, solo país y departamentos) y después lo estropea como lo estropearía una fuente.
// Sin navegador: node --test python/tests/js/tablero-periodo-coherencia.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { gunzipSync } from 'node:zlib';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url), trae = (f) => import(new URL(f, JS));
const { afuera } = await trae('modelo1.js');
const { mesDe } = await trae('cifras.js');
const { MEDIDAS, medidaDe } = await trae('medidas.js');
const { listo } = await trae('formulas.js');
const { conColorEn, conPeriodo } = await trae('periodo-temas.js');
const { conSemaforo } = await trae('semaforo.js');
const { cincoTemas } = await trae('temas.js');

const DIA = JSON.parse(gunzipSync(readFileSync(new URL('../fixtures/tablero/periodo/dia-con-periodos-20261230.json.gz', import.meta.url))));
const AHORA = Date.parse('2026-12-30T17:25:00Z'), LARGOS = ['temporada', 'mes', 'semana'], TODOS = [...LARGOS, 'hoy'];

/** Todos los números, cada uno en los cuatro periodos: [{nombre, en: {temporada, mes, semana, hoy}}]. */
function todos(doc) {
  const filas = afuera({ externo: doc, interno: null, prospectiva: null }, AHORA), temas = conSemaforo(cincoTemas(filas), filas);
  const tarjetas = Object.fromEntries(TODOS.map((p) => [p, conPeriodo(temas, filas, p).flatMap((t) => [...t.numeros, ...t.despues])]));
  return [
    ...tarjetas.hoy.map(({ id }) => ({ nombre: `tarjeta ${id}`, en: Object.fromEntries(TODOS.map((p) => [p, tarjetas[p].find((x) => x.id === id)])) })),
    ...MEDIDAS.map((m) => listo(m, filas)).filter((x) => x.hay).map((x) => ({ nombre: `elegido ${x.id}`, en: Object.fromEntries(TODOS.map((p) => [p, conColorEn(x, filas, p)])) })),
  ];
}
const cuenta = (x) => x?.tramo && !x.tramo.promedio && Number.isFinite(x.tramo.valor);
const diasDe = ({ desde, hasta }) => (Date.parse(hasta) - Date.parse(desde)) / 864e5 + 1;
const dentro = (chico, grande) => chico.desde >= grande.desde && chico.hasta <= grande.hasta;

const REVISA = {
  'un periodo no cuenta más que otro que lo contiene': ({ en }) => [['mes', 'temporada'], ['semana', 'mes'], ['semana', 'temporada']]
    .filter(([a, b]) => cuenta(en[a]) && cuenta(en[b]) && dentro(en[a].tramo, en[b].tramo) && en[a].tramo.valor > en[b].tramo.valor).map(([a, b]) => `${a} ${en[a].grande} > ${b} ${en[b].grande}`),
  'un mes son cuatro semanas y una semana, siete días': ({ en }) => [['mes', 28], ['semana', 7]].filter(([p, dias]) => en[p]?.tramo && diasDe(en[p].tramo) > dias).map(([p]) => `${p}: ${en[p].tramo.desde} a ${en[p].tramo.hasta}`),
  // Los cortes de luz de dos departamentos van en los dos, y su nota lo dice.
  'los departamentos no suman más que el país': ({ en }) => LARGOS.filter((p) => cuenta(en[p]) && en[p].donde?.reparte && en[p].donde.que && !en[p].donde.rotulo && !/dos departamentos/.test(en[p].donde.nota))
    .filter((p) => en[p].donde.lugares.filter((l) => l.codigo.length === 2).reduce((a, l) => a + l.valor, 0) > en[p].tramo.valor).map((p) => `${p}: ${en[p].grande}`),
  // «Suma lo del 1 nov al 19 dic» sobre una lista que llega al 12.
  'la nota dice las fechas que trae la lista': ({ en }) => LARGOS.filter((p) => en[p]?.donde?.nota?.startsWith('Suma lo del'))
    .filter((p) => en[p].donde.lugares.length && !en[p].donde.nota.split('.')[0].endsWith(finDe(en[p].donde.lugares))).map((p) => `${p}: ${en[p].donde.nota}`),
  'lo que no cambia con el periodo dice de cuándo es': ({ en }) => LARGOS.filter((p) => en[p]?.hay && !en[p].tramo && !en[p].deAhora)
    .filter((p) => !/\d+ (?:días|horas|h)\b|desde|año|semana|\d{4}|del? \d|\ba [a-z]+bre\b/.test(`${en[p].que} ${en[p].extra} ${en[p].acumulado || ''} ${en[p].enSemana || ''}`)).map((p) => `${p}: ${en[p].grande} ${en[p].que}, «${en[p].extra}»`),
  'ningún texto trae un dato roto': ({ en }) => TODOS.filter((p) => en[p] && /undefined|NaN|null|\[object|Infinity/.test(['grande', 'que', 'extra', 'largo', 'breve', 'acumulado'].map((k) => en[p][k]).concat(en[p].donde?.nota, en[p].donde?.vacio).filter((v) => v !== undefined && v !== null).join(' '))).map((p) => `${p}: ${en[p].largo}`),
  'ningún número desaparece al cambiar de periodo': ({ en }) => TODOS.filter((p) => !en[p] || (en.hoy.hay && !en[p].hay)).map((p) => `${p}: falta`),
};
/** «… , 1 nov–12 dic» → «12 dic»: el último día que dice cada lugar. */
const finDe = (lugares) => lugares.map((l) => /[–\s]?(\d+ [a-z]{3})(?:,|$)/.exec(l.que.slice(l.que.indexOf(', ')))?.[1]).sort((a, b) => a.length - b.length || a.localeCompare(b)).at(-1);
const males = (doc) => todos(doc).flatMap((x) => Object.entries(REVISA).flatMap(([regla, f]) => f(x).map((m) => `${regla}: ${x.nombre}, ${m}`)));

test('ningún número del 30 de diciembre se contradice en ningún periodo, ni en su tarjeta ni elegido', () => {
  const son = todos(DIA);
  assert.ok(son.filter((x) => LARGOS.some((p) => cuenta(x.en[p]))).length >= 30, 'casi ninguno cambia con el periodo: el día no llegó entero y esta prueba no prueba nada');
  assert.deepEqual(males(DIA), []);
});

test('la misma cuenta dice lo mismo en la tarjeta y elegida en Personalizar', () => {
  const son = new Map(todos(DIA).map((x) => [x.nombre, x.en]));
  const mal = ['dengue', 'leptospirosis', 'diarreas', 'neumonias', 'respiratorias'].flatMap((id) => LARGOS.map((p) => [id, p, son.get(`tarjeta ${id}`)?.[p], son.get(`elegido ${id}-se`)?.[p]]))
    .filter(([, , a, b]) => a?.tramo && b && a.grande !== b.grande).map(([id, p, a, b]) => `${id}, ${p}: ${a.grande} y ${b.grande}`);
  assert.deepEqual(mal, []);
  assert.equal(son.get('elegido diarreas-se').temporada.grande, '232.904', 'nueve semanas de la historia y la que va, 13–19 dic: 201 285 + 31 619');
});

test('un reporte mensual dice su mes, porque el selector no lo cambia', () => {
  const de = (id) => listo(medidaDe(id), afuera({ externo: DIA, interno: null, prospectiva: null }, AHORA)).extra;
  assert.deepEqual([de('conflictos'), de('conflictos-activos'), de('precios-anual')], ['noviembre de 2026', 'de 183; noviembre de 2026', 'a noviembre']);
  assert.deepEqual(['Dengue, SE 50', 'Protestas, en noviembre hubo 3', 'Alza, noviembre'].map(mesDe), ['', '', 'noviembre']);
});

test('lo que dice de más una nota: ninguna fija una fecha que la cifra ya trae', () => {
  const notas = todos(DIA).flatMap(({ nombre, en }) => TODOS.map((p) => [`${nombre}, ${p}`, en[p]?.donde?.nota || '']));
  assert.deepEqual(notas.filter(([, n]) => /\bdesde el \d+\/\d+|no toda la temporada/.test(n)), []);
  assert.deepEqual(MEDIDAS.filter((m) => /\d+\/\d+/.test(m.nota || '')).map((m) => m.id), [], 'una fecha escrita en el código se vence sola');
});

// --- Una fuente que cambia ---------------------------------------------------------------------------------------------------

/** Azar que se repite: con la misma semilla, el mismo día estropeado. */
const azar = (s) => () => { s = (s * 1664525 + 1013904223) % 4294967296; return s / 4294967296; };
const sin = (i, k) => { const { [k]: _, ...queda } = i; return queda; };
const recorta = (c, n) => ({ ...c, valores: c.valores.slice(0, -n), ...(c.deptos && { deptos: { ...c.deptos, son: Object.fromEntries(Object.entries(c.deptos.son).map(([k, v]) => [k, v.slice(0, -n)])) } }) });
/** Lo que ya hizo alguna fuente, o puede hacer sin avisar: dejar de mandar la historia, los departamentos o el periodo; atrasarse; dejar huecos. */
const ESTROPEA = {
  'sin su historia': (i) => sin(sin(i, 'serie'), 'acumula'),
  'sin lo de cada periodo': (i) => sin(i, 'periodos'),
  'la historia se quedó dos cortes atrás': (i) => (i.serie ? { ...i, serie: recorta(i.serie, 2) } : i),
  'los hechos se quedaron atrás': (i) => (i.acumula ? { ...i, acumula: Object.fromEntries(Object.entries(i.acumula).map(([k, c]) => [k, { ...recorta(c, 3), atraso: (c.atraso || 0) + 3 }])) } : i),
  'los hechos ya no traen su departamento': (i) => (i.acumula ? { ...i, acumula: Object.fromEntries(Object.entries(i.acumula).map(([k, c]) => [k, sin(c, 'deptos')])) } : i),
  'un hueco en la historia': (i) => (i.serie ? { ...i, serie: { ...i.serie, valores: i.serie.valores.map((v, k) => (k === i.serie.valores.length - 3 ? null : v)) } } : i),
  'sin valor': (i) => ({ ...i, valor: null, estado: 'sin_dato', motivo: 'la fuente no respondió' }),
};
for (const [nombre, f] of Object.entries(ESTROPEA)) {
  test(`si una fuente cambia (${nombre}), los números siguen sin contradecirse`, () => {
    for (let semilla = 1; semilla <= 4; semilla += 1) {
      const al = azar(semilla), parte = semilla / 4; // de la cuarta parte de las filas a todas
      const doc = { ...DIA, indicadores: DIA.indicadores.map((i) => (al() < parte ? f(i) : i)) };
      assert.deepEqual(males(doc), [], `semilla ${semilla}`);
    }
  });
}
