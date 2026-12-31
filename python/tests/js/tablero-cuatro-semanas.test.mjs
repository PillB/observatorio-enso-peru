// El dengue desde noviembre dice cuánto cambiaron sus casos en 4 semanas cerradas contra las 4 anteriores. Las cuentas de lo esperado están hechas a mano.
import assert from 'node:assert/strict';
import test from 'node:test';
import { afuera } from '../../../public/assets/js/tablero/modelo1.js';
import { conPeriodo } from '../../../public/assets/js/tablero/periodo-temas.js';
import { conSemaforo } from '../../../public/assets/js/tablero/semaforo.js';
import { cincoTemas } from '../../../public/assets/js/tablero/temas.js';
import { tarjeta } from '../../../public/assets/js/tablero/temas-vista.js';
import { detalleVariacion } from '../../../public/assets/js/tablero/variacion-vista.js';

const AHORA = Date.parse('2026-12-29T17:00:00Z'), CORTE = '2026-12-29T13:00:00Z';
const fila = (id, valor, mas = {}) => ({ id: `${id}:PE`, dimension: 'salud', nombre: id, unidad: 'personas', fuente: 'cdc-dengue', ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, valor, denominador: null, nivel: null, datosHasta: CORTE, estado: 'vigente', motivo: null, enlace: null, anterior: null, ...mas });
const lee = (l) => afuera({ interno: null, prospectiva: null, externo: { generadoEn: CORTE, fuentes: [{ id: 'cdc-dengue', clase: 'reporte', institucion: 'CDC', producto: 'x', url: 'https://x.pe/', maxAtrasoHoras: 400 }], indicadores: l } }, AHORA);
/** Semanas desde el 11 de octubre; las dos últimas todavía pueden subir. Cerradas: del 18 oct al 14 nov, y del 15 nov al 12 dic. */
const VALORES = [50, 100, 100, 100, 100, 100, 110, 150, 168, 900, 900];
function dengue(valores = VALORES, periodo = 'temporada', mas = {}) {
  const filas = lee([fila('dengue-se', 900, { nombre: 'Casos de dengue de la SE 50, del 13/12 al 19/12', serie: valores && { desde: '2026-10-11', dias: 7, valores, incompletos: 2 }, ...mas }),
    fila('dengue-a-hoy', 5000, { nombre: 'Casos de dengue del 01/11 al 29/12, confirmados y probables: puede subir' }), fila('dengue-a-hoy-muertes', 424), fila('dengue-muertes', 531, { nombre: 'Muertes por dengue de 2026, hasta el 29/12' }),
    fila('dengue-casos', 9000, { nombre: 'Casos de dengue de 2026, hasta el 29/12' })]);
  const t = conPeriodo(conSemaforo(cincoTemas(filas), filas), filas, periodo).find((y) => y.id === 'enfermedades'), x = t.numeros.find((y) => y.id === 'dengue');
  return { x, carta: String(tarjeta(t, AHORA)), ventana: plano(detalleVariacion(x, filas)) };
}
const plano = (h) => String(h).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
const alza = (carta) => [...carta.matchAll(/<span class="tb-alza[^"]*">.*?<\/span><\/span>/g)].map(([h]) => plano(h));

test('los casos de 4 semanas cerradas contra las 4 anteriores, una sola vez y con su plazo', () => {
  const { x, carta, ventana } = dengue(); // 100 + 110 + 150 + 168 = 528, contra 400
  assert.deepEqual([x.alza.ahora, x.alza.antes, x.alza.pct], [528, 400, 32]);
  assert.deepEqual(alza(carta), ['Los casos, ▲ +32 % en 4 semanas']);
  assert.match(ventana, /▲ \+32 % en 4 semanas: 528 casos \(15 nov–12 dic\) contra 400 \(18 oct–14 nov\)\. Solo semanas cerradas/);
});

test('la semana que todavía se completa no entra en el cambio', () => {
  assert.equal(dengue([...VALORES.slice(0, 9), 1, 1]).x.alza.pct, 32);
  assert.notEqual(dengue([...VALORES.slice(0, 8), 268, 900, 900]).x.alza.pct, 32);
});

test('si baja, la flecha baja; si no cambia, lo dice y no lleva flecha', () => {
  assert.deepEqual(alza(dengue([50, 100, 100, 100, 100, 95, 95, 95, 95, 9, 9]).carta), ['Los casos, ▼ −5 % en 4 semanas']);
  assert.deepEqual(alza(dengue([50, 100, 100, 100, 100, 100, 100, 100, 101, 9, 9]).carta), ['Los casos, sin cambio en 4 semanas']);
});

test('sin una de las ocho semanas, con cero o con muy pocos casos antes, no se compara y se dice por qué', () => {
  const casos = [[VALORES.with(2, null), /falta alguna de las ocho semanas/], [VALORES.with(6, null), /falta alguna de las ocho semanas/], [VALORES.slice(2), /falta alguna de las ocho semanas/],
    [[50, 0, 0, 0, 0, 100, 110, 150, 168, 9, 9], /en las 4 anteriores no hubo casos/], [[50, 1, 0, 1, 1, 100, 110, 150, 168, 9, 9], /muy pocos casos/]];
  for (const [valores, porque] of casos) {
    const { x, carta, ventana } = dengue(valores, 'hoy');
    assert.deepEqual([x.alza.pct, x.cambio, alza(carta)], [undefined, null, ['Los casos, 4 sem. no comparables']], String(valores));
    assert.match(ventana, /no se pueden comparar con las 4 anteriores/);
    assert.match(ventana, porque);
    assert.doesNotMatch(alza(carta).join(), /%|▲|▼/);
  }
});

test('la flecha del tema y la de la tarjeta dicen lo mismo; en «Última semana» queda la de la semana', () => {
  assert.deepEqual([dengue().x.cambio.delta, dengue().x.cambio.frente], [32, 'las 4 semanas anteriores']);
  const semana = dengue(VALORES, 'semana');
  assert.deepEqual([semana.x.alza, semana.x.cambio.delta, semana.x.cambio.frente], [undefined, 12, 'la semana anterior']); // 168 contra 150
  assert.deepEqual(alza(semana.carta), []);
});

test('ni los confirmados, ni los probables, ni las muertes llevan porcentaje en la tarjeta', () => {
  const { carta } = dengue();
  assert.deepEqual(plano(carta).match(/[^ ]+ %/g), ['+32 %']);
});
