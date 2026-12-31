import assert from 'node:assert/strict';
import test from 'node:test';
import { medidaDe } from '../../../public/assets/js/tablero/medidas.js';
import { cambioElegido } from '../../../public/assets/js/tablero/tendencia-indicador.js';
import { pronosticoSemanal } from '../../../public/assets/js/tablero/pronostico-indicador.js';
import { gradoDe } from '../../../public/assets/js/tablero/umbrales.js';
import { giro } from '../../../public/assets/js/tablero/cifras.js';
const ahora = Date.parse('2026-12-31T17:00:00Z');
const dato = { estado: 'vigente', datosHasta: '2026-12-31T12:00:00Z', valor: 120, anterior: { valor: 100, datosHasta: '2026-12-30T12:00:00Z' } };
test('precio elegido muestra su porcentaje y dirección de umbral (no cuenta como puntos)', () => {
  const m = medidaDe('precio-papa'), c = cambioElegido(m, dato);
  assert.equal(c.observado, '+20 %');
  assert.equal(giro(c, ahora).tono, 'peor');
  assert.equal(gradoDe({ id: m.id, cambio: c }, 'peor').grado, 'ambar');
});
test('más alimentos es mejora, base cero nunca se dice infinito', () => {
  const m = medidaDe('mercado-total'), c = cambioElegido(m, dato);
  assert.equal(giro(c, ahora).tono, 'mejor');
  assert.match(cambioElegido(m, { ...dato, anterior: { ...dato.anterior, valor: 0 } }).observado, /sin %/);
  assert.equal(cambioElegido(m, { ...dato, estado: 'atrasado' }), null);
});
test('semanas cerradas, no tasa de la que todavía recibe notificaciones', () => {
  const m = medidaDe('dengue-hospital-se'), i = { ...dato, serie: { desde: '2026-12-06', dias: 7, valores: [100, 130, 8], incompletos: 1 } };
  const c = cambioElegido(m, i);
  assert.equal(c.observado, '+30 %');
  assert.equal(gradoDe({ id: m.id, cambio: c }, 'peor').grado, 'roja');
  assert.equal(cambioElegido(m, { ...i, serie: { ...i.serie, valores: [null, 130, 8] } }), null);
});
test('ocupación se compara en puntos con los dos denominadores, no camas libres', () => {
  const m = medidaDe('camas-ocupacion'), i = { ...dato, valor: 20, denominador: 100, serie: { desde: '2026-12-24', dias: 1, valores: [40], totales: [100] } };
  assert.equal(Math.round(cambioElegido(m, i).delta), 20);
  assert.equal(cambioElegido(m, { ...i, serie: { ...i.serie, totales: [] } }), null);
});
const diaria = (valores, mas = {}) => ({ desde: '2026-10-01', dias: 1, valores, incompletos: 0, promedio: true, ...mas });
test('constante: MAE cero, salida exacta, el modelo simple gana empate y fecha futura', () => {
  const p = pronosticoSemanal(diaria(Array(91).fill(40)), ahora);
  assert.equal(p.valor, 40);
  assert.equal(p.mae, 0);
  assert.equal(p.modelo, 'Último valor');
  assert.equal(p.desde, '2027-01-01');
  assert.equal(p.hasta, '2027-01-07');
});
test('tendencia: los modelos se eligen por horizonte semanal, superan al ingenuo', () => {
  const p = pronosticoSemanal(diaria(Array.from({ length: 91 }, (_, i) => 10 + i)), ahora);
  assert.ok(p.mae < p.maeIngenuo, JSON.stringify(p));
  assert.match(p.modelo, /Holt/);
  assert.ok(p.valor > 100 && p.valor < 110);
});
test('hueco reciente, atraso y dato incompleto nunca se proyectan como dato cierto', () => {
  const v = Array(91).fill(40); v[85] = null;
  assert.ok(pronosticoSemanal(diaria(v), ahora).falta);
  assert.ok(pronosticoSemanal(diaria(Array(40).fill(40)), ahora).falta);
  const p = pronosticoSemanal(diaria([...Array(90).fill(40), 999999], { incompletos: 1 }), ahora);
  assert.equal(p.valor, 40);
  assert.equal(p.corte, '2026-12-29');
});

import { readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { afuera } from '../../../public/assets/js/tablero/modelo1.js';
import { cincoTemas } from '../../../public/assets/js/tablero/temas.js';
import { conNumeros } from '../../../public/assets/js/tablero/elegidos.js';
import { tarjeta, listaDe } from '../../../public/assets/js/tablero/temas-vista.js';
import { numeroPor } from '../../../public/assets/js/tablero/elegidos.js';
import { conColorEn } from '../../../public/assets/js/tablero/periodo-temas.js';
const real = JSON.parse(gunzipSync(readFileSync(new URL('../fixtures/tablero/periodo/externo-20261229.json.gz', import.meta.url))));
const fechaReal = Date.parse('2026-12-29T16:00:00Z');
const filas = afuera({ externo: real, interno: null, prospectiva: null }, fechaReal);
const temas = cincoTemas(filas);
test('usuario cambia a ocupación UCI: dos fechas comparables, señal y proyección se conservan al renderizar', () => {
  const t = conNumeros(temas, filas, { numeros: { sanitario: ['camas-uci-ocupacion'] }, formulas: [] }).find((x) => x.id === 'sanitario');
  const x = t.numeros[0];
  assert.equal(x.id, 'camas-uci-ocupacion');
  assert.ok(x.cambio, JSON.stringify(x));
  const p = pronosticoSemanal(x.seriePronostico, fechaReal);
  assert.ok(p.valor >= 0 && p.valor <= 100, JSON.stringify(p));
  const html = String(tarjeta(t, fechaReal));
  assert.match(html, /tb-giro-cifra/);
  assert.match(html, /Próx\. sem\. ≈/);
  assert.match(html, /MAE de validación/);
});
test('una serie real breve se queda explícitamente sin pronóstico y conserva la comparación de semanas', () => {
  const t = conNumeros(temas, filas, { numeros: { enfermedades: ['dengue-hospital-se'] }, formulas: [] }).find((x) => x.id === 'enfermedades');
  const x = t.numeros[0];
  assert.ok(x.cambio);
  assert.ok(pronosticoSemanal(x.seriePronostico, fechaReal).falta);
  assert.match(String(tarjeta(t, fechaReal)), /Pronóstico: datos insuficientes/);
});

test('la elegibilidad se activa sola con nuevas semanas cerradas y vuelve a bloquearse si la fuente pierde continuidad', () => {
  const semanal = (valores, incompletos = 0) => ({ desde: '2026-10-04', dias: 7, valores, incompletos, promedio: false });
  const v = Array(11).fill(21);
  const a = Date.parse('2026-12-19T17:00:00Z'), b = Date.parse('2026-12-26T17:00:00Z');
  assert.match(pronosticoSemanal(semanal(v), a).falta, /3 de 4 orígenes/);
  assert.ok(pronosticoSemanal(semanal([...v, 21], 1), b).falta, 'provisional no habilita');
  const listo = pronosticoSemanal(semanal([...v, 21]), b);
  assert.equal(listo.valor, 21);
  assert.equal(listo.origenes, 4);
  assert.equal(listo.desde, '2026-12-27');
  assert.ok(pronosticoSemanal(semanal([...v.slice(0, 8), null, 21, 21, 21]), b).falta);
});

test('una medida de siempre en tema personalizado también se habilita cuando llega una historia nueva', () => {
  const elige = (documento) => {
    const f = afuera({ externo: documento, interno: null, prospectiva: null }, fechaReal);
    return conNumeros(cincoTemas(f), f, { numeros: { servicios: ['transporte', 'agua-imprevistos'] }, formulas: [] }).find((x) => x.id === 'servicios');
  };
  assert.match(String(tarjeta(elige(real), fechaReal)), /Pronóstico: datos insuficientes/);
  const escenario = { ...real, indicadores: real.indicadores.map((i) => i.id === 'vias:PE' ? { ...i, serie: diaria(Array(56).fill(15), { desde: '2026-11-03' }) } : i) };
  const t = elige(escenario), x = t.numeros.find((x) => x.id === 'transporte');
  assert.equal(x.elegido, undefined, 'no se convierte en fórmula propia ni cambia su semáforo');
  const p = pronosticoSemanal(x.seriePronostico, fechaReal);
  assert.equal(p.valor, 15, 'promedio de fotos, no total de 105');
  assert.match(String(tarjeta(t, fechaReal)), /Próx\. sem\. ≈ 15/);
  assert.match(String(listaDe({ ...x, personalizado: false }, filas, fechaReal)), /MAE de validación/);
});

test('la ventana de detalle vuelve a calcular la misma proyección aun sin lista de lugares', () => {
  const x = conColorEn(numeroPor('camas-uci-ocupacion', filas, []), filas, 'hoy');
  const p = pronosticoSemanal(x.seriePronostico, fechaReal);
  assert.ok(p.valor > 0 && p.valor <= 100, JSON.stringify(p));
  const detalle = String(listaDe(x, filas, fechaReal));
  assert.match(detalle, /tb-pronostico-detalle/);
  assert.match(detalle, /MAE de validación/);
  assert.match(detalle, /Próx\. sem\. ≈/);
});
