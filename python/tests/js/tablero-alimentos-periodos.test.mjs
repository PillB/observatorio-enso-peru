// «Alimentos» en cuatro periodos, sus indicadores y las fórmulas que cada persona arma. Las cuentas esperadas están hechas a mano sobre un documento chico;
// lo publicado se recorre entero para ver que ningún periodo escriba algo sin sentido.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const PUBLICO = new URL('../../../public/', import.meta.url), JS = new URL('assets/js/tablero/', PUBLICO);
const { corteDe, dice, enPeriodo, quePeriodo, revisaPeriodos } = await import(new URL('publico/alimentos-periodos.js', JS));
const { calculaDe, DE_SIEMPRE_G, listos, revisaFormulaDe, revisaGenerales } = await import(new URL('publico/alimentos-indicadores.js', JS));
const { borradorNuevo, conCampoDe, conLugarDe, deBorradorDe, mandosDeAlimentos, queFaltaDe } = await import(new URL('publico/alimentos-armador.js', JS));
const { elegidosDe, mandosSuyos } = await import(new URL('mandos-suyos.js', JS));
const { departamento, secciones } = await import(new URL('publico/alimentos-vistas.js', JS));
const { estaSemana, fichaDeAlimento, titular } = await import(new URL('publico/alimentos-ficha.js', JS));
const { generales, notaDeNumero } = await import(new URL('publico/alimentos-generales.js', JS));
const { clave, enConjunto, vistas } = await import(new URL('publico/alimentos-modelo.js', JS));
const { nota } = await import(new URL('publico/alimentos-notas.js', JS));
const { COLUMNAS } = await import(new URL('publico/alimentos-tabla.js', JS));
const { revisa, revisaMapa } = await import(new URL('publico/alimentos-documento.js', JS));
const { VACIA } = await import(new URL('pantallas-suyas.js', JS));

const lee = (ruta) => JSON.parse(readFileSync(new URL(ruta, PUBLICO), 'utf8')), de = (n) => lee(`assets/tablero/alimentos/${n}.json`);
const BASE = revisa(de('precios')), PER = revisaPeriodos(de('periodos')), EXTRA = revisaGenerales(de('generales')), PAIS = revisaMapa(lee('assets/peru-map.json'));
const HOY = Date.parse('2026-12-30T15:00:00Z'), CORTES = ['mes', 'temporada', 'semanas4', 'semana', 'hoy'];
const plano = (h) => String(h).replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();
const copia = (x, cambia) => { const y = structuredClone(x); cambia(y); return y; };
const e = (corte, suya = {}) => ({ doc: { ...enPeriodo(BASE, PER, corte), cosechas: EXTRA.riesgo }, base: BASE, elegida: '', marcado: '', depto: '15', ficha: '', orden: 'precio', ahora: HOY, geo: { pais: PAIS, falla: '' },
  per: { es: PER, falla: '' }, extra: { es: EXTRA, falla: '' }, suya: { ...VACIA, periodo: corte === 'semanas4' ? 'mes' : corte, ...suya } });
const tresDe = (x) => secciones(x, (lista, todas) => ({ son: todas, pie: '' }));

// Dos departamentos y tres alimentos. En una semana: la papa sube de 2 a 3 en Lima y de 4 a 5 en Piura; el arroz no se mueve; el pollo solo está en Lima y baja de 10 a 9.
const fila = (precio, mes, anual = null) => [precio, mes, anual];
const P = { ahora: ['2026-12-22', '2026-12-28'], antes: ['2026-12-15', '2026-12-21'], lima: { ahora: ['2026-12-23', '2026-12-29'], antes: ['2026-12-16', '2026-12-22'] },
  alimentos: { Papa: { precio: 4, cambio: 37.5, anual: 10, suben: 2, bajan: 0, de: 2 }, Arroz: { precio: 5, cambio: 0, anual: -2, suben: 0, bajan: 0, de: 2 }, Pollo: { precio: 9, cambio: -10, anual: null, suben: 0, bajan: 1, de: 1 } },
  mayorista: { Papa: { precio: 1.5, cambio: 50, antes: 1, anual: 20 } }, ingreso: { Papa: { toneladas: 900, cambio: -10, anual: -5 }, Arroz: { toneladas: 100, cambio: 100, anual: 0 } },
  departamentos: { 15: { Papa: fila(3, 50, 10), Arroz: fila(5, 0, -2), Pollo: fila(9, -10) }, 20: { Papa: fila(5, 25, 30), Arroz: fila(5, 0, -4) } }, ciudades: {}, criticas: [] };
const CHICO = { ...BASE, departamentos: BASE.departamentos.filter((d) => ['15', '20'].includes(d.codigo)).map((d) => ({ ...d, conjunto: { ...d.conjunto, kilos: d.codigo === '15' ? { Papa: 12, Arroz: 24 } : { Papa: 12, Arroz: 12, Pollo: 12 } } })),
  alimentos: ['Papa', 'Arroz', 'Pollo'].map((n) => ({ ...BASE.alimentos.find((x) => x.n === n), n })) };
const EN_SEMANA = enPeriodo(CHICO, { ...PER, hasta: { 15: '2026-12-28', 20: '2026-12-28' }, periodos: { ...PER.periodos, semana: P } }, 'semana');
const formula = (x) => revisaFormulaDe({ id: 'f1', donde: [], ...x }, EN_SEMANA), da = (x) => calculaDe(EN_SEMANA, formula(x));

test('el último mes es el de precios.json, cifra por cifra, y los otros traen las suyas con las mismas piezas', () => {
  const mes = enPeriodo(BASE, PER, 'mes');
  assert.equal(mes.departamentos, BASE.departamentos);
  assert.equal(mes.criticas, BASE.criticas);
  const delMes = ({ mayor: _, semana: __, ...x }) => x; // la semana se prueba aparte
  assert.deepEqual(mes.alimentos.map(delMes), BASE.alimentos.map(delMes));
  assert.equal(enPeriodo(BASE, null, 'semana'), BASE, 'sin el archivo se ve el último mes, y no una página vacía');
  for (const corte of CORTES.slice(1)) {
    const doc = enPeriodo(BASE, PER, corte), papa = doc.alimentos.find((x) => x.n === 'Papa');
    assert.deepEqual([papa.precio, papa.mes], [PER.periodos[corte].alimentos.Papa.precio, PER.periodos[corte].alimentos.Papa.cambio], corte);
    assert.equal(doc.departamentos.length, BASE.departamentos.length);
  }
});

test('el costo de lo básico en otro periodo: los mismos kilos con los dos precios, a mano', () => {
  const lima = EN_SEMANA.departamentos.find((d) => d.codigo === '15').conjunto;
  // 12 kilos de papa al año a S/ 3 y 24 de arroz a S/ 5: 1 x 3 + 2 x 5 = 13 al mes; antes, 1 x 2 + 2 x 5 = 12
  assert.deepEqual([lima.costo, lima.mas, +lima.cambio.toFixed(4)], [13, 1, 8.3333]);
  assert.deepEqual(lima.empuja, [['Papa', 50, 1]]);
});

test('con menos de cuatro de cada cinco alimentos con precio no se da el costo, y se dice por qué', () => {
  const piura = EN_SEMANA.departamentos.find((d) => d.codigo === '20'); // le falta el pollo: 2 de 3
  assert.equal(piura.conjunto, null);
  assert.match(plano(departamento({ doc: EN_SEMANA, depto: '20', ahora: HOY })), /Sin nivel: faltan precios de sus alimentos básicos en uno de los dos tramos\. No significa que esté estable/);
});

test('cada periodo dice qué días compara; el último mes se puede contar de otra manera', () => {
  assert.equal(quePeriodo(EN_SEMANA), 'Última semana: del 22 dic al 28 dic, frente al 15 dic al 21 dic.');
  assert.match(quePeriodo(enPeriodo(BASE, PER, 'semanas4')), /^Último mes: del /);
  assert.match(quePeriodo(enPeriodo(BASE, PER, 'hoy')), /^Hoy: el último precio de cada ciudad frente al que dio antes/);
  assert.deepEqual([['mes', undefined], ['mes', 'semanas4'], ['semana', 'semanas4'], ['temporada', undefined]].map((x) => corteDe(...x)), ['mes', 'semanas4', 'semana', 'temporada']);
});

test('ningún periodo escribe «undefined» ni «noviembre» donde no toca, en ninguna vista, nota ni columna', () => {
  for (const corte of CORTES) {
    const x = e(corte, { numeros: { columnas: Object.keys(COLUMNAS).slice(0, 7), criticas: ['n-ingreso'], generales: listos(e(corte).doc, EXTRA, HOY).map((y) => y.id).slice(0, 8) } }), textos = [titular(x), generales(x)];
    for (const v of vistas(x.doc)) textos.push(...Object.values(tresDe({ ...x, elegida: v.id })).map((s) => String(s.cuerpo) + JSON.stringify(s.resumen())));
    for (const a of x.doc.alimentos) textos.push(fichaDeAlimento({ ...x, ficha: a.n }), ...['precio', 'lima', 'mayor'].map((q) => JSON.stringify(nota(x.doc, `${q}-${clave(a.n)}`))));
    textos.push(tresDe({ ...x, suya: { ...x.suya, numeros: { columnas: Object.keys(COLUMNAS).slice(5) } } })['ali-alimentos'].cuerpo);
    for (const d of x.doc.departamentos) textos.push(departamento({ ...x, depto: d.codigo }));
    for (const id of ['conjunto', 'riesgo', ...x.doc.criticas.map((c) => c.id)]) if (id !== 'riesgo' || x.doc.riesgo.alimentos.length) textos.push(JSON.stringify(nota(x.doc, id)));
    for (const i of listos(x.doc, EXTRA, HOY)) textos.push(JSON.stringify(notaDeNumero(x, `num-${i.id}`)));
    const todo = textos.map(plano).join('\n');
    assert.doesNotMatch(todo, /undefined|NaN|\[object|null\b/, corte);
    if (['semana', 'hoy'].includes(corte)) assert.doesNotMatch(todo.replaceAll('Por semana desde noviembre', ''), /que en noviembre|frente a nov|en el mes\b/, corte);
  }
});

test('las variaciones críticas y el básico en riesgo siguen el periodo', () => {
  const de4 = enPeriodo(BASE, PER, 'semanas4'), corta = enPeriodo(BASE, PER, 'semana');
  assert.notDeepEqual(de4.criticas.map((c) => c.cambio), BASE.criticas.map((c) => c.cambio));
  assert.ok(de4.riesgo.alimentos.every((x) => x.mes >= 10 && x.ingreso <= -5));
  assert.equal(enPeriodo(BASE, PER, 'hoy').riesgo.alimentos.length, 0, 'con un solo día de ingreso a Lima no se dice que un alimento está en riesgo');
  assert.ok(Math.max(...enConjunto(corta).map(([, x]) => x.cambio)) < Math.max(...enConjunto(de4).map(([, x]) => x.cambio)));
});

test('básico en riesgo, a mano: sube 10 % o más y llega 5 % menos o peor; con un solo día no se dice', () => {
  const con = (corte, cambio) => enPeriodo(CHICO, { ...PER, periodos: { ...PER.periodos, [corte]: copia(P, (x) => { x.ingreso.Papa.cambio = cambio; }) } }, corte).riesgo.alimentos.map((x) => x.alimento);
  assert.deepEqual([con('semana', -10), con('semana', -4), con('hoy', -10)], [['Papa'], [], []]);
});

test('un periodos.json con otra forma o sin un periodo no se usa, y dice qué le falta', () => {
  for (const [cambia, dice_] of [[(x) => { x.schema = 'otro/1'; }, /otro formato/], [(x) => { delete x.periodos.hoy; }, /falta el periodo «hoy»/], [(x) => { x.datosHasta = 'ayer'; }, /hasta qué día llega/],
    [(x) => { x.periodos.semana.departamentos['15'].Papa[0] = 0; }, /«semana» trae una cifra que no se entiende/], [(x) => { x.periodos.semana.departamentos['99'] = {}; }, /«semana» trae una cifra/]]) assert.throws(() => revisaPeriodos(copia(PER, cambia)), dice_);
});

// --- Las fórmulas --------------------------------------------------------------------------------------------------------------------

test('las fórmulas entre alimentos, a mano: 37,5, 0 y −10', () => {
  const con = (cuenta, mas) => da({ dato: 'cambio', alimento: 'todos', cuenta, ...mas });
  assert.equal(con('mediana').grande, '0\u00a0%');
  assert.deepEqual([con('maximo').grande, con('maximo').extra], ['+37,5\u00a0%', 'Papa']);
  assert.deepEqual([con('minimo').grande, con('minimo').extra], ['−10\u00a0%', 'Pollo']);
  assert.equal(con('promedio').grande, '+9,2\u00a0%');
  assert.deepEqual([con('contar', { op: 'min', limite: 10 }).grande, con('contar', { op: 'max', limite: 0 }).grande], ['1', '2']);
  assert.equal(con('parte', { op: 'max', limite: 0 }).grande, '66,7\u00a0%');
});

test('las fórmulas de un alimento comparan departamentos, y se pueden limitar a unos', () => {
  const papa = (cuenta, mas) => da({ dato: 'cambio', alimento: 'papa', cuenta, ...mas });
  assert.deepEqual([papa('maximo').grande, papa('maximo').extra, papa('mediana').grande], ['+50\u00a0%', 'Lima', '+37,5\u00a0%']);
  assert.equal(papa('maximo', { donde: ['20'] }).grande, '+25\u00a0%');
  assert.equal(da({ dato: 'precio', alimento: 'papa', cuenta: 'promedio' }).grande, 'S/\u00a04,00');
  assert.match(papa('contar', { op: 'min', limite: 40 }).que, /departamentos con cambio de precio en la semana de papa de \+40\u00a0% o más/);
});

test('la canasta propia: sus kilos por el precio, y cuánto cambió; donde falta un alimento no se cuenta', () => {
  const canasta = (cuenta, alimentos, kilos, mas) => da({ dato: 'canasta', cuenta, alimentos, kilos, ...mas });
  assert.equal(canasta('costo', ['papa', 'arroz'], [2, 1], { donde: ['15'] }).grande, 'S/\u00a011,00'); // 2 x 3 + 1 x 5
  assert.equal(canasta('sube', ['papa', 'arroz'], [2, 1], { donde: ['15'] }).grande, '+22,2\u00a0%'); // de 9 a 11
  assert.equal(canasta('costo', ['papa', 'pollo'], [1, 1]).extra, 'Lima', 'en Piura no hay pollo: sin él la canasta saldría más barata');
  const nada = canasta('costo', ['pollo'], [1], { donde: ['20'] });
  assert.deepEqual([nada.grande, nada.hay], ['s/d', false]);
});

test('el límite justo cuenta, y la leche de la canasta va por kilo y no por lata', () => {
  assert.equal(da({ dato: 'cambio', alimento: 'todos', cuenta: 'contar', op: 'min', limite: 37.5 }).grande, '1');
  const doc = e('mes').doc, lima = doc.departamentos.find((d) => d.codigo === '15').alimentos.find((x) => x.n === 'Leche').precio;
  const f = revisaFormulaDe({ id: 'f1', dato: 'canasta', cuenta: 'costo', alimentos: ['leche'], kilos: [3.95], donde: ['15'] }, doc);
  assert.equal(calculaDe(doc, f).grande, `S/\u00a0${(10 * lima).toFixed(2).replace('.', ',')}`, '3,95 kilos son diez latas de 395 g');
});

test('una fórmula que no se entiende o que perdió su alimento no se calcula', () => {
  const buena = { dato: 'cambio', alimento: 'papa', cuenta: 'contar', op: 'min', limite: 10 };
  assert.ok(formula(buena));
  for (const mal of [{ cuenta: 'constructor' }, { dato: 'canasta' }, { alimento: 'yuyo' }, { op: 'igual' }, { limite: Infinity }, { limite: 1e6 }, { donde: ['99'] }, { donde: 'todos' }]) assert.equal(formula({ ...buena, ...mal }), null, JSON.stringify(mal));
  const canasta = { dato: 'canasta', cuenta: 'costo', alimentos: ['papa'], kilos: [2] };
  assert.ok(formula(canasta));
  for (const mal of [{ alimentos: [], kilos: [] }, { kilos: [0] }, { kilos: [101] }, { kilos: [1, 2] }, { alimentos: ['yuyo'] }]) assert.equal(formula({ ...canasta, ...mal }), null, JSON.stringify(mal));
});

test('el formulario: cambiar el dato deja una fórmula que se puede hacer, y si falta algo lo dice', () => {
  const campo = (b, c, value, checked) => conCampoDe(b, { dataset: { campo: c }, value, checked });
  let b = borradorNuevo();
  assert.ok(deBorradorDe(EN_SEMANA, b), 'se abre con una que ya da un resultado');
  b = campo(b, 'limite', '');
  assert.deepEqual([deBorradorDe(EN_SEMANA, b), queFaltaDe(b)], [null, 'Escriba el valor.']);
  b = campo(b, 'dato', 'canasta');
  assert.equal(b.cuenta, 'costo');
  for (const n of Object.keys(b.canasta)) b = campo(b, `lleva:${n}`, '', false);
  assert.equal(queFaltaDe(b), 'Marque al menos un alimento.');
  b = campo(campo(b, 'lleva:arroz', '', true), 'kilos:arroz', '2');
  assert.equal(calculaDe(EN_SEMANA, deBorradorDe(EN_SEMANA, conLugarDe(b, '20', true))).grande, 'S/\u00a010,00');
});

// --- Los indicadores -----------------------------------------------------------------------------------------------------------------

test('los generales dicen su fecha, vencen, y sin su archivo quedan los de la página', () => {
  const inflacion = (cuando) => listos(EN_SEMANA, EXTRA, Date.parse(cuando)).find((x) => x.id === 'g-inflacion');
  assert.deepEqual([inflacion('2026-12-30T15:00:00Z').viejo, inflacion('2027-03-01T15:00:00Z').viejo], [false, true]);
  assert.ok(listos(EN_SEMANA, null, HOY).length > 0 && listos(EN_SEMANA, null, HOY).every((x) => !x.fijo));
  assert.throws(() => revisaGenerales(copia(EXTRA, (x) => { x.indicadores[0].valor = null; })), /«inflacion» vino incompleto/);
  assert.throws(() => revisaGenerales(copia(EXTRA, (x) => { x.indicadores[0].url = 'javascript:alert(1)'; })), /incompleto/);
});

test('los de la página, a mano: cuántos suben 10 % y cuánto cambió lo que llega a Lima', () => {
  const de_ = (id) => listos(EN_SEMANA, null, HOY).find((x) => x.id === id);
  assert.deepEqual([de_('n-suben').grande, de_('n-criticos').grande], ['1', '0']);
  assert.equal(de_('n-ingreso').grande, '−4,8\u00a0%'); // 1000 t hoy; antes, 900 / 0,9 + 100 / 2 = 1050
  // Uno que dejó de llegar del todo (−100 %) cuenta con lo que traía; y uno cuyo mercado reporta tarde dice hasta qué día.
  const con = (lima) => listos(copia(EN_SEMANA, (d) => { d.alimentos.find((x) => x.lima).lima = lima; }), null, HOY).find((x) => x.id === 'n-ingreso');
  const cayo = con({ toneladas: 0, antes: 1000, mes: -100, anual: null, origen: [] });
  assert.equal(cayo.hay, true);
  assert.match(cayo.grande, /^−\d/);
  assert.match(JSON.stringify(con({ toneladas: 90, antes: 100, mes: -10, hasta: '2026-12-26', anual: null, origen: [] }).lineas), /Con otro día.*\(26 dic\)/);
  assert.deepEqual([de_('n-mayor').grande, /papa/.test(de_('n-mayor').que)], ['+50\u00a0%', true]);
});

test('todos los indicadores de siempre existen y son de alimentos, no de combustible', () => {
  const son = listos(e('mes').doc, EXTRA, HOY), hay = new Set(son.map((x) => x.id));
  assert.deepEqual(DE_SIEMPRE_G.filter((id) => !hay.has(id)), []);
  assert.equal(hay.size, son.length);
  assert.doesNotMatch(JSON.stringify(son), /combustible|gasolina|GLP|di[eé]sel|gas natural/i);
});

// --- Elegir, armar y borrar, con lo que la ventana hace de verdad -------------------------------------------------------------------------

function ventana() {
  let suya = { ...VACIA };
  const dichos = [], mandos = mandosDeAlimentos(() => ({ doc: EN_SEMANA, extra: EXTRA, ahora: HOY })), pon = (hace, dicho = () => '') => { suya = { ...suya, ...hace(suya) }; dichos.push(dicho()); };
  const foco = { focus() {} }, m = mandosSuyos({ mandos, suya: () => suya, pon, dice: (t) => dichos.push(t), alDia() {}, dialogo: { querySelector: () => foco, querySelectorAll: () => [foco] } });
  return { m, dichos, suya: () => suya, ids: (id) => elegidosDe(mandos.secciones.find((x) => x.id === id), suya).ids };
}
const pone = (v, que, value) => v.m.numero({ dataset: { numero: que }, value });

test('se cambia, se agrega y se quita un indicador; volver al de siempre no deja nada guardado', () => {
  const v = ventana();
  pone(v, 'generales:0', 'g-canasta');
  assert.deepEqual(v.ids('generales'), ['g-canasta', ...DE_SIEMPRE_G.slice(1)]);
  pone(v, 'generales:6', 'g-riesgo-papa');
  assert.equal(v.ids('generales').at(-1), 'g-riesgo-papa');
  pone(v, 'generales:6', '');
  pone(v, 'generales:0', DE_SIEMPRE_G[0]);
  assert.deepEqual(v.suya().numeros, {});
});

test('la última columna no se puede quitar, y una repetida no entra', () => {
  const v = ventana();
  for (let k = 5; k--;) pone(v, 'columnas:0', '');
  assert.equal(v.ids('columnas').length, 1);
  pone(v, 'columnas:1', v.ids('columnas')[0]);
  assert.equal(v.ids('columnas').length, 1);
});

test('cada indicador puesto tiene su botón «Quitar», que quita ese y no otro, y respeta cuántos tienen que quedar', () => {
  const v = ventana(), [uno, dos] = v.ids('generales'), html = () => String(v.m.html(v.suya()));
  assert.ok(html().includes(`data-saca="generales:${dos}"`));
  v.m.saca(`generales:${dos}`);
  assert.deepEqual([v.ids('generales')[0], v.ids('generales').includes(dos), v.ids('generales').length], [uno, false, DE_SIEMPRE_G.length - 1]);
  v.m.saca(`generales:${dos}`);
  assert.equal(v.ids('generales').length, DE_SIEMPRE_G.length - 1, 'el que ya no está no se lleva a su vecino');
  for (const id of v.ids('columnas')) v.m.saca(`columnas:${id}`);
  assert.equal(v.ids('columnas').length, 1);
  assert.match(v.dichos.at(-1), /no se quitó/);
  assert.match(html().split('data-saca="columnas:')[1].split('</button>')[0], /aria-disabled="true"/);
  pone(v, 'criticas:0', 'g-canasta');
  v.m.saca('criticas:g-canasta');
  assert.deepEqual(v.ids('criticas'), [], 'esta sección sí puede quedar sin ninguno');
});

test('una fórmula se arma, se pone en su sección y al borrarla se va de todas', () => {
  const v = ventana();
  v.m.arma('criticas');
  v.m.agrega('criticas');
  const [{ id }] = v.suya().formulas;
  assert.deepEqual(v.ids('criticas'), [id]);
  pone(v, 'generales:6', id);
  assert.match(plano(v.m.html(v.suya())), /Los que armó/);
  v.m.borra(id);
  assert.deepEqual([v.suya().formulas, v.suya().numeros], [[], {}]);
});

test('no se agrega una fórmula a medias, ni más de doce', () => {
  const v = ventana();
  v.m.arma('criticas');
  v.m.campo({ dataset: { campo: 'limite' }, value: '' });
  v.m.agrega('criticas');
  assert.deepEqual([v.suya().formulas.length, v.dichos.at(-1)], [0, 'No se agregó. Escriba el valor.']);
  for (let k = 14; k--;) { v.m.arma('generales'); v.m.agrega('generales'); if (v.suya().formulas.length === 12) break; }
  v.m.arma('criticas');
  v.m.agrega('criticas');
  assert.equal(v.suya().formulas.length, 12);
  assert.match(v.dichos.at(-1), /Ya armó 12 indicadores/);
});

test('otra forma de contar el mes se guarda, y la de siempre no', () => {
  const v = ventana(), metodo = (value) => v.m.metodo({ dataset: { metodo: 'comparacion' }, value });
  metodo('semanas4');
  assert.deepEqual(v.suya().opciones, { comparacion: 'semanas4' });
  metodo('calendario');
  assert.deepEqual(v.suya().opciones, {});
});

test('la semana dice la misma cifra en el cuadro, en la columna y en «Última semana»', () => {
  const mes = e('mes').doc, sem = e('semana').doc;
  for (const x of sem.alimentos) assert.equal(mes.alimentos.find((y) => y.n === x.n).semana?.cambio ?? null, x.mes, x.n);
  // † y * son la nota del mes (pescado, o la serie desde el 18 nov), no la cifra. El que más sube puede ser el bonito.
  const cifraDe = (h) => plano(h).replace(/[†*]/g, '').replace(/\s+/g, ' ').trim();
  const primero = sem.alimentos[0], cifra = cifraDe(COLUMNAS.mes.celda(primero, sem));
  assert.equal(cifraDe(COLUMNAS.semana.celda(mes.alimentos.find((y) => y.n === primero.n), mes)), cifra);
  for (const corte of CORTES) assert.ok(cifraDe(estaSemana(e(corte))).includes(`${primero.n} ${cifra}`), corte);
  assert.match(String(COLUMNAS.semana.celda(mes.alimentos.find((y) => y.n === primero.n), mes)), /ciudades/);
});
test('sin periodos.json el cuadro de la semana sigue con las cifras de la foto', () => {
  const x = BASE.alimentos.filter((y) => y.semana).sort((a, b) => b.semana.cambio - a.semana.cambio)[0];
  assert.ok(plano(estaSemana({ doc: enPeriodo(BASE, null, 'semana') })).includes(`${x.n} ${plano(COLUMNAS.semana.celda(x, BASE))}`));
});
