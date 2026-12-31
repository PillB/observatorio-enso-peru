// Hasta qué día dice la tarjeta que cuenta el dengue desde noviembre, y qué muestra cuando su semana está atrasada.
// Sin navegador: node --test python/tests/js/tablero-dengue-cortes.test.mjs
import assert from 'node:assert/strict';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url), trae = (f) => import(new URL(f, JS));
const { afuera } = await trae('modelo1.js'), { cincoTemas } = await trae('temas.js'), { conSemaforo } = await trae('semaforo.js');
const { conPeriodo } = await trae('periodo-temas.js'), { tarjeta } = await trae('temas-vista.js');

const AHORA = Date.parse('2026-12-28T23:41:00Z'), CORTE = '2026-12-28T13:00:00Z';
const fila = (id, valor, nombre, mas = {}) => ({ id: `${id}:PE`, dimension: 'salud', nombre, unidad: 'personas', fuente: 'f', ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, valor, denominador: null, anterior: null, nivel: null, datosHasta: CORTE, estado: 'vigente', motivo: null, enlace: null, ...mas });
const ANIO = fila('dengue-casos', 207064, 'Casos de dengue de 2026, hasta el 28/12');
const SEMANA = (mas) => fila('dengue-se', 21620, 'Casos de dengue de la SE 50, del 13/12 al 19/12', { serie: { desde: '2026-10-11', dias: 7, valores: [5585, 6679, 7653, 9784, 11491, 13415, 16062, 19378, 21590, 21620, 7510], incompletos: 2 }, ...mas });
const DESDE_NOV = (hasta) => fila('dengue-a-hoy', 120850, `Casos de dengue del 01/11 al ${hasta}/12, confirmados y probables: puede subir`);
const seVe = (h) => String(h).replace(/<[^>]+>/g, ' ').replace(/[\s\u00a0]+/g, ' ').trim();
function mira(periodo, ...indicadores) {
  const f = afuera({ interno: null, prospectiva: null, externo: { generadoEn: new Date(AHORA - 3e5).toISOString(), fuentes: [{ id: 'f', clase: 'reporte', institucion: 'CDC', producto: 'x', url: 'https://x.pe/', maxAtrasoHoras: 9600 }], indicadores } }, AHORA);
  const [t] = conPeriodo(conSemaforo(cincoTemas(f), f), f, periodo);
  return { x: t.numeros.find((n) => n.id === 'dengue'), dice: seVe(tarjeta(t, AHORA)) };
}

// El 28 de diciembre la semana nueva tenía 4 casos: el robot no la suma (restando se sabrían) y su cuenta llega al sábado 26, con un corte del 28.
for (const periodo of ['hoy', 'temporada']) {
  test(`desde noviembre dice hasta el día que suma, y no el de la lectura: «${periodo}»`, () => {
    const { dice } = mira(periodo, ANIO, SEMANA(), DESDE_NOV(26));
    assert.match(dice, /120\.850 .*1 nov–26 dic, parte de 2026/);
    assert.match(dice, /Acumulado 2026 al 28 dic/, 'lo del año sí llega al día de la lectura');
  });
}

test('si la semana en curso ya se suma, los dos dicen el mismo día', () => assert.match(mira('hoy', ANIO, SEMANA(), DESDE_NOV(28)).dice, /1 nov–28 dic, parte de 2026/));

for (const periodo of ['temporada', 'mes', 'semana']) {
  test(`una semana atrasada no lleva flecha, y la tarjeta dice que está atrasada: «${periodo}»`, () => {
    const { x, dice } = mira(periodo, ANIO, SEMANA({ estado: 'atrasado', motivo: 'La sala no se actualiza desde el 20/12' }));
    assert.equal(x.cambio, null);
    assert.match(dice, /[Aa]trasado/);
  });
}

const MUERTES = (mas = {}) => fila('dengue-muertes', 499, 'Muertes por dengue de 2026, hasta el 28/12, con las que se investigan', mas);
const DESDE_NOV_MUERTES = fila('dengue-a-hoy-muertes', 348, 'Muertes por dengue del 01/11 al 26/12, con las que se investigan');
for (const periodo of ['hoy', 'temporada', 'mes', 'semana']) {
  test(`los fallecidos de todo el año no pasan por los de otros días: «${periodo}»`, () => {
    const { x, dice } = mira(periodo, ANIO, SEMANA(), DESDE_NOV(26), MUERTES());
    assert.equal(dice.match(/499 fallecidos por dengue/g)?.length, 1, `solo en la tarjeta del año: ${dice}`);
    assert.match(dice, /s\/d fallecidos por dengue/);
    assert.deepEqual([x.fallecidos.grande, x.fallecidos.anio], ['499', 'en 2026'], 'en su «i» siguen, con su año');
  });
}
test('si llegan los de esos días, van en su tarjeta', () => assert.match(mira('hoy', ANIO, SEMANA(), DESDE_NOV(26), MUERTES(), DESDE_NOV_MUERTES).dice, /120\.850 .*348 fallecidos por dengue/));
test('la tarjeta que cuenta todo el año lleva los del año', () => assert.match(mira('hoy', ANIO, MUERTES()).dice, /499 fallecidos por dengue.*[Aa]cumulado del año.*499 fallecidos por dengue/));
test('las de noviembre no pasan por las del mes si faltan las de cada semana', () => assert.match(mira('mes', ANIO, SEMANA(), DESDE_NOV(26), MUERTES(), DESDE_NOV_MUERTES).dice, /s\/d fallecidos por dengue/));
