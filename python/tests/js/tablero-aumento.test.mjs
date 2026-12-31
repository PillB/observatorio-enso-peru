// Cuánto aumentó el dengue en su tarjeta: el total del año entre dos cortes, y lo de noviembre entre sus dos últimas semanas completas.
// Sin navegador: node --test python/tests/js/tablero-aumento.test.mjs
import assert from 'node:assert/strict';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url), trae = (f) => import(new URL(f, JS));
const { deLaSemana, entreCortes } = await trae('aumento.js'), { afuera } = await trae('modelo1.js'), { cincoTemas } = await trae('temas.js');
const { conSemaforo } = await trae('semaforo.js'), { conPeriodo } = await trae('periodo-temas.js'), { tarjeta, todoLoDicho } = await trae('temas-vista.js');

const AHORA = Date.parse('2026-12-30T17:00:00Z'), corte = (dia) => `${dia}T13:00:00Z`;
const de = (valor, dia) => ({ valor, datosHasta: corte(dia) });
const seVe = (h) => String(h).replace(/<[^>]+>/g, ' ').replace(/[\s\u00a0]+/g, ' ').trim();
const fila = (id, valor, mas = {}) => ({ id: `${id}:PE`, dimension: 'salud', nombre: 'Casos de dengue de 2026, hasta el 30/12', unidad: 'personas', fuente: 'f', ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, valor, denominador: null, anterior: null, nivel: null, datosHasta: corte('2026-12-30'), estado: 'vigente', motivo: null, enlace: null, ...mas });
const ANIO = (mas) => fila('dengue-casos', 216741, mas), ANTES = (mas) => fila('dengue-casos-antes', 211492, { datosHasta: corte('2026-12-29'), ...mas });
/** Como la da el lector el 30 de diciembre: la semana que terminó el 19 cerró hace 11 días y todavía se completa; la última completa es la del 12. */
const CON_SEMANAS = ({ serie, ...mas } = {}) => fila('dengue-se', 21586, { nombre: 'Casos de dengue de la SE 49, del 06/12 al 12/12', serie: { desde: '2026-10-11', dias: 7, valores: [5585, 6679, 7653, 9743, 11309, 13319, 15973, 19292, 21586, 22231, 11592], incompletos: 2, ...serie }, ...mas });
const SEMANAS = CON_SEMANAS();
const pinta = (l, periodo = 'temporada') => {
  const f = afuera({ interno: null, prospectiva: null, externo: { generadoEn: new Date(AHORA - 3e5).toISOString(), fuentes: [{ id: 'f', clase: 'reporte', institucion: 'CDC', producto: 'x', url: 'https://x.pe/', maxAtrasoHoras: 9600 }], indicadores: l } }, AHORA);
  const [t] = conPeriodo(conSemaforo(cincoTemas(f), f), f, periodo), x = (id) => [...t.numeros, ...t.despues].find((n) => n.id === id);
  return { t, x, tarjeta: seVe(tarjeta(t, AHORA)), ventana: (id) => seVe(todoLoDicho(x(id), AHORA)) };
};

test('entre dos cortes: 5249 casos más sobre 211.492 son 2,5 %, y dice que es lo informado', () => {
  const x = entreCortes(de(216741, '2026-12-30'), de(211492, '2026-12-29'));
  assert.deepEqual([x.rumbo, x.pct.toFixed(3), x.corto], ['sube', '2.482', 'desde el 29 dic']);
  assert.equal(x.dice, 'Del corte del 29 dic al del 30 dic, ▲ 2,5 %: 5249 casos más. Es lo que se informó en esos días, no lo que enfermó: muchos son de días anteriores.');
});

test('si el total bajó, no supone por qué; si no se movió, lo dice; si casi no se movió, no dice 0 %', () => {
  const contra = (n) => entreCortes(de(n, '2026-12-30'), de(200000, '2026-12-29'));
  assert.match(contra(199000).dice, /▼ 0,5 %: 1000 casos menos\. El total bajó en la fuente, que no dice por qué\./);
  assert.deepEqual([contra(200000).rumbo, contra(200000).corto, contra(200000).dice], ['igual', 'sin cambio desde el 29 dic', 'Del corte del 29 dic al del 30 dic, el total no cambió.']);
  assert.match(contra(200050).dice, /▲ menos de 0,1 %: 50 casos más/);
});

test('sin corte anterior, con el mismo corte, con uno posterior o partiendo de cero no hay aumento', () => {
  const ahora = de(216741, '2026-12-30');
  for (const [antes, por] of [[null, 'falta'], [de(211492, '2026-12-30'), 'es el mismo'], [de(211492, '2026-12-31'), 'es posterior'], [de(0, '2026-12-29'), 'parte de cero'], [de(null, '2026-12-29'), 'no trae valor']]) assert.equal(entreCortes(ahora, antes), null, por);
  assert.equal(entreCortes(null, ahora), null);
});

test('la semana compara dos completas y da las dos cifras', () => {
  assert.equal(deLaSemana(null), null);
  const x = deLaSemana({ semana: 11.89, ahora: 21586, antes: 19292, hasta: '2026-12-12' });
  assert.deepEqual([x.rumbo, x.pct, x.corto], ['sube', 12, 'en la semana al 12 dic']);
  assert.match(x.dice, /▲ 12 % contra la anterior: 21\.586 casos contra 19\.292\./);
  const igual = deLaSemana({ semana: 0.3, ahora: 1003, antes: 1000, hasta: '2026-12-12' });
  assert.equal(igual.corto, 'casi igual en la semana al 12 dic');
  assert.match(igual.dice, /casi sin cambio contra la anterior/);
});

test('en la tarjeta, cada total lleva sus fechas y su aumento, y dice contra qué; al abrirlo, también', () => {
  for (const periodo of ['hoy', 'temporada']) {
    const v = pinta([ANIO(), ANTES(), SEMANAS], periodo);
    assert.match(v.tarjeta, /216\.741 .*?Acumulado 2026, al 30 dic ▲ 2,5 % desde el 29 dic/, periodo);
    assert.match(v.tarjeta, /Del 1 nov al 26 dic ▲ 12 % en la semana al 12 dic/, periodo);
    assert.match(v.ventana('dengue-anio'), /Del corte del 29 dic al del 30 dic, ▲ 2,5 %: 5249 casos más/);
    assert.match(v.ventana('dengue'), /En la semana que terminó el 12 dic, ▲ 12 % contra la anterior: 21\.586 casos contra 19\.292/);
  }
});

test('un total atrasado no presume un aumento, y sin el corte anterior la tarjeta sigue', () => {
  const viejo = pinta([ANIO({ estado: 'atrasado', motivo: 'La sala no se actualiza desde el 20/12' }), ANTES()]);
  assert.equal(viejo.x('dengue-anio')?.aumento ?? null, null);
  const sin = pinta([ANIO(), SEMANAS]);
  assert.match(sin.tarjeta, /Acumulado 2026, al 30 dic/);
  assert.doesNotMatch(sin.tarjeta, /al 30 dic ▲/);
});

test('una semana atrasada no presume un aumento, con «Hoy» ni con ningún periodo', () => {
  const tarde = CON_SEMANAS({ estado: 'atrasado', motivo: 'La sala no se actualiza desde el 20/12' });
  for (const periodo of ['hoy', 'temporada', 'mes', 'semana']) {
    assert.ok(pinta([ANIO(), SEMANAS], periodo).x('dengue').aumento, `${periodo}: al día sí lo lleva`);
    assert.equal(pinta([ANIO(), tarde], periodo).x('dengue').aumento ?? null, null, periodo);
  }
});
