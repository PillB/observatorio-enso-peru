// La próxima semana en «Lo que viene»: los mismos números de «Cómo amaneció», con el pronóstico que ya lleva la ventana de cada uno.
import assert from 'node:assert/strict';
import test from 'node:test';
import { afuera } from '../../../public/assets/js/tablero/modelo1.js';
import { conPeriodo } from '../../../public/assets/js/tablero/periodo-temas.js';
import { pronosticoSemanal, serieParaPronostico } from '../../../public/assets/js/tablero/pronostico-indicador.js';
import { enTarjeta, enVentana, proximaSemana } from '../../../public/assets/js/tablero/proxima-semana.js';
import { conSemaforo } from '../../../public/assets/js/tablero/semaforo.js';
import { cincoTemas } from '../../../public/assets/js/tablero/temas.js';

const AHORA = Date.parse('2026-12-29T17:00:00Z');
const fila = (id, dimension, valor, mas = {}) => ({ id: `${id}:PE`, dimension, nombre: id, unidad: 'casos', fuente: 'f', ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, valor, denominador: null, nivel: null, datosHasta: '2026-12-29T13:00:00Z', estado: 'vigente', motivo: null, anterior: null, enlace: null, ...mas });
const serie = (dias, valores, mas) => ({ serie: { desde: dias === 7 ? '2026-08-02' : '2026-11-01', dias, valores, incompletos: 0, ...mas } });
const DIAS = Array.from({ length: 58 }, (_, k) => 20 + (k % 7));
const FILAS = [fila('dengue-se', 'salud', 1000, { nombre: 'Casos de dengue de la SE 50, del 13/12 al 19/12', ...serie(7, Array(20).fill(1000)) }),
  fila('agua-cortes', 'agua', 22, { unidad: 'cortes', ...serie(1, DIAS), acumula: { nuevos: { desde: '2026-11-01', dias: 1, valores: DIAS } } }), fila('camas-disponibles', 'salud', 30, { denominador: 100, unidad: 'camas', ...serie(1, Array(58).fill(30), { totales: Array(58).fill(100) }) }),
  fila('luz-cortes', 'transporte', 4, { unidad: 'cortes', ...serie(1, [3, 4, 5], { desde: '2026-12-26' }) })];
const lee = (periodo, indicadores = FILAS) => {
  const filas = afuera({ interno: null, prospectiva: null, externo: { generadoEn: '2026-12-29T16:55:00Z', fuentes: [{ id: 'f', clase: 'reporte', institucion: 'Una', producto: 'x', url: 'https://x.pe/', maxAtrasoHoras: 9600 }], indicadores } }, AHORA);
  const temas = conPeriodo(conSemaforo(cincoTemas(filas), filas), filas, periodo);
  return { filas, temas, van: proximaSemana(temas, filas, AHORA) };
};
const plano = (h) => String(h).replace(/<[^>]+>/g, ' ').replace(/[\s\u00a0]+/g, ' ');

test('cada tema lleva la próxima semana de sus números, con la misma cifra que la ventana de cada uno', () => {
  const { filas, temas, van } = lee('hoy'), agua = temas.find((t) => t.id === 'servicios').numeros.find((x) => x.id === 'agua'), p = pronosticoSemanal(serieParaPronostico(agua, filas), AHORA);
  const [suyo] = van.get('servicios');
  assert.ok(p.valor > 20 && p.valor < 26);
  assert.deepEqual([suyo.que, suyo.corto, suyo.desde, suyo.hasta], ['cortes de agua', `≈ ${Math.round(p.valor)} por día`, p.desde, p.hasta]);
  assert.deepEqual(van.get('sanitario').map((x) => [x.entero, x.corto]), [['camas de hospital ocupadas', '≈ 70 %']]);
  assert.deepEqual(van.get('enfermedades').map((x) => [x.que, x.corto]), [['dengue', '≈ 1000']]);
});

test('el que todavía no se puede pronosticar no se nombra, y un tema sin ninguno no lleva el renglón', () => {
  const { van } = lee('hoy');
  assert.ok(!van.get('servicios').some((x) => /luz/.test(x.que)), 'tres días no dan una semana');
  assert.deepEqual([van.get('huaicos'), enTarjeta(van.get('huaicos')), String(enVentana(van.get('huaicos'))), enTarjeta(undefined)], [[], [], '', []]);
});

test('no depende del periodo que se eligió en la otra pantalla', () => {
  const de = (periodo) => [...lee(periodo).van].map(([id, l]) => [id, l.map((x) => [x.que, x.entero, x.dice])]);
  for (const periodo of ['temporada', 'mes', 'semana']) assert.deepEqual(de(periodo), de('hoy'), periodo);
});

test('la tarjeta lleva dos y la ventana todos, con su rango y sus días', () => {
  const uno = (k) => ({ que: `q${k}`, entero: `entero ${k}`, corto: `≈ ${k}`, dice: `≈ ${k} (1–9)`, promedio: k === 3, desde: '2026-12-30', hasta: '2027-01-05' }), l = [1, 2, 3].map(uno);
  assert.deepEqual(enTarjeta(l), [{ titulo: 'Próxima semana', texto: 'q1 ≈ 1; q2 ≈ 2' }]);
  assert.match(plano(enVentana(l)), /entero 1 ≈ 1 \(1–9\) 30 dic a 5 ene .*entero 3 ≈ 3 \(1–9\), en promedio por día 30 dic a 5 ene/);
});
