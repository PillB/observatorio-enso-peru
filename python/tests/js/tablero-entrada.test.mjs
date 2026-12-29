// Lo que no puede ser cierto no entra en la pantalla, y lo que falta nunca parece calma. Sin navegador: node --test python/tests/js/tablero-entrada.test.mjs
import assert from 'node:assert/strict';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url), trae = (m) => import(new URL(m, JS));
const { queEntran } = await trae('entrada.js'), { afuera, sinRojos, alertasRojas } = await trae('modelo1.js'), { cincoTemas } = await trae('temas.js'), { conSemaforo } = await trae('semaforo.js');
const HOY = '2026-12-29T15:00:00Z', AHORA = Date.parse(HOY), NIVELES = { 2: 'departamento', 4: 'provincia' };
const fila = (id, valor, rango, mas = {}) => { const codigo = id.split(':')[1]; return { id, dimension: 'lluvia', nombre: id, unidad: 'nivel', fuente: 'senamhi-avisos', valor, denominador: null, anterior: null, enlace: null, motivo: null, estado: 'vigente', datosHasta: HOY,
  ambito: { nivel: codigo === 'PE' ? 'nacional' : NIVELES[codigo.length], codigo, nombre: `L${codigo}` }, nivel: rango === null ? null : { rango, texto: 'x', escala: 'x', original: rango }, ...mas }; };
const lluvia = (codigo, rango, mas) => fila(`aviso-lluvia:${codigo}`, rango + 1, rango, mas), CALMA = Array.from({ length: 25 }, (_, k) => lluvia(String(k + 1).padStart(2, '0'), 0));
const FUENTE = { id: 'senamhi-avisos', institucion: 'SENAMHI', producto: 'avisos', url: 'https://x', clase: 'aviso', estado: 'ok', maxAtrasoHoras: 38, datosHasta: HOY };
const doc = (indicadores, fuente = {}) => ({ externo: { generadoEn: HOY, fuentes: [{ ...FUENTE, ...fuente }], indicadores }, interno: null, prospectiva: null });
const entra = (...l) => queEntran(doc(l).externo), ve = (l, fuente) => { const d = doc(l, fuente), filas = afuera(d, AHORA), [, t] = conSemaforo(cincoTemas(filas), filas); return { filas, color: t.color, tarjeta: t.numeros.find((x) => x.id === 'lluvia'), cinta: sinRojos(filas, d.externo, AHORA).rotulo, rojas: alertasRojas(filas) }; };

test('una cifra imposible queda sin dato y con su motivo; una rara pero posible, pasa', () => {
  const de = (id, valor, mas) => { const [x] = entra(fila(id, valor, null, { unidad: 'tramos', ...mas })); return x.valor; };
  assert.deepEqual([de('vias:PE', -1), de('vias:PE', 20, { denominador: 2 }), de('vias:PE', 'abc'), de('mercado-total-cambio:15', -150, { unidad: '%' })], [null, null, null, null]);
  assert.deepEqual([de('vias:PE', 0), de('vias:PE', 2, { denominador: 2 }), de('mercado-total-cambio:15', -100), de('dengue-cambio:PE', 640, { unidad: '%' }), de('temperatura:PE', -4, { unidad: '°C' })], [0, 2, -100, 640, -4]);
  const [mala] = entra(fila('vias:PE', -1, 3));
  assert.deepEqual([mala.estado, mala.nivel, /no puede ser/.test(mala.motivo)], ['sin_dato', null, true], 'tampoco pinta');
});

test('una fecha que no se entiende o es de pasado mañana no da color ni tumba la página; la de un cierre de esta noche, sí vale', () => {
  const de = (datosHasta) => { const [x] = entra(lluvia('20', 3, { datosHasta })); return [x.estado, x.nivel?.rango ?? null]; };
  assert.deepEqual([de('??'), de('2026-12-31T15:00:00Z'), de('2026-02-30T12:00:00Z'), de(null), de('2026-12-29T23:00:00Z')], [...Array(4).fill(['sin_dato', null]), ['vigente', 3]]);
  assert.doesNotThrow(() => ve([lluvia('20', 3, { datosHasta: '??' })]));
});

test('una fila repetida cuenta una vez y queda la peor, llegue en el orden que llegue', () => {
  const son = [lluvia('2007', 3), lluvia('2007', 3), lluvia('20', 3), lluvia('20', 0)];
  for (const l of [son, [...son].reverse()]) {
    const queda = entra(...l);
    assert.deepEqual([queda.length, queda.find((x) => x.id === 'aviso-lluvia:20').nivel.rango], [2, 3]);
  }
  assert.equal(ve(son).tarjeta.grande, '1');
  const [nueva] = entra(lluvia('20', 3, { datosHasta: '2026-12-29T11:30:00Z' }), lluvia('20', 3, { datosHasta: '2026-12-29T07:00:00-05:00', valor: 9 }));
  assert.equal(nueva.valor, 9, 'las 7:00 de Lima son las 12:00 UTC: es la más reciente aunque su texto sea menor');
});

test('un código de departamento que no existe se sigue viendo en rojo, sin un nombre inventado', () => {
  const { filas } = ve([lluvia('99', 3)]), f = filas.find((x) => x.id === 'lluvia');
  assert.equal(f.chip, 'r3');
  assert.match(f.texto, /un lugar sin identificar/);
  assert.doesNotMatch(f.texto, /L99/);
});

test('si de la lluvia no llegaron todos los departamentos, los demás en calma no dan verde', () => {
  const palabra = ({ filas }) => filas.find((x) => x.id === 'lluvia').palabra, cortado = ve(CALMA.filter((x) => x.ambito.codigo !== '20'));
  assert.deepEqual([palabra(ve(CALMA)), palabra(cortado)], ['Sin aviso', 'Incompleto']);
  assert.match(ve(CALMA).cinta, /^Sin avisos/);
  const otro = [...CALMA.slice(0, 24), lluvia('99', 0)], sola = [lluvia('2001', 0)];
  for (const l of [otro, sola]) assert.deepEqual([palabra(ve(l)), ve(l).tarjeta.extra], ['Incompleto', 'ninguna de las que llegaron']);
  assert.match(cortado.cinta, /^No se sabe si hay rojos/);
  assert.equal(ve([...CALMA.slice(0, 3), lluvia('20', 3)]).color.palabra, 'Rojo', 'lo rojo que sí llegó se queda');
});

test('la fuente de avisos cayó y no dejó ni una fila: la cinta no dice que no hay rojos', () => {
  const otra = fila('dengue-casos:PE', 5, null, { dimension: 'salud', fuente: 'x' });
  assert.match(ve([otra], { estado: 'error' }).cinta, /^No se sabe si hay rojos/);
});

test('si el departamento está en rojo y su provincia no llegó, la tarjeta no dice «0, ninguna zona»', () => {
  const { tarjeta } = ve([...CALMA.filter((x) => x.ambito.codigo !== '20'), lluvia('20', 3), lluvia('2001', 0)]);
  assert.deepEqual([tarjeta.grande, tarjeta.extra, tarjeta.que.split(' ')[0]], ['1', '1 en rojo', 'departamentos']);
  const callada = ve([lluvia('15', 0), lluvia('1501', 0), lluvia('2007', 3, { datosHasta: '2026-12-25T10:00:00Z' })]).tarjeta;
  assert.deepEqual([callada.grande, callada.extra], ['0', 'ninguna de las que llegaron']);
});
