import assert from 'node:assert/strict';
import test from 'node:test';
import { medidaDe } from '../../../public/assets/js/tablero/medidas.js';
import { cambioElegido, cifraDelCambio, contraQueCorto } from '../../../public/assets/js/tablero/tendencia-indicador.js';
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
  assert.equal(cambioElegido(m, { ...dato, anterior: { ...dato.anterior, valor: 0 } }).observado, 'de 0 a 120');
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
import { notaPronostico } from '../../../public/assets/js/tablero/pronostico-vista.js';
import { MEDIDAS } from '../../../public/assets/js/tablero/medidas.js';
import { conColorEn, conPeriodo } from '../../../public/assets/js/tablero/periodo-temas.js';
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
  assert.match(html, /fue el método que menos se equivocó/);
});
test('una serie real breve se queda explícitamente sin pronóstico y conserva la comparación de semanas', () => {
  const t = conNumeros(temas, filas, { numeros: { enfermedades: ['dengue-hospital-se'] }, formulas: [] }).find((x) => x.id === 'enfermedades');
  const x = t.numeros[0];
  assert.ok(x.cambio);
  assert.ok(pronosticoSemanal(x.seriePronostico, fechaReal).falta);
  assert.match(String(tarjeta(t, fechaReal)), /Pronóstico: aún faltan datos/);
});

test('la elegibilidad se activa sola con nuevas semanas cerradas y vuelve a bloquearse si la fuente pierde continuidad', () => {
  const semanal = (valores, incompletos = 0) => ({ desde: '2026-10-04', dias: 7, valores, incompletos, promedio: false });
  const v = Array(11).fill(21);
  const a = Date.parse('2026-12-19T17:00:00Z'), b = Date.parse('2026-12-26T17:00:00Z');
  assert.match(pronosticoSemanal(semanal(v), a).falta, /Hay 3 de las 4 semanas/);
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
  assert.match(String(tarjeta(elige(real), fechaReal)), /Pronóstico: aún faltan datos/);
  const escenario = { ...real, indicadores: real.indicadores.map((i) => i.id === 'vias:PE' ? { ...i, serie: diaria(Array(56).fill(15), { desde: '2026-11-03' }) } : i) };
  const t = elige(escenario), x = t.numeros.find((x) => x.id === 'transporte');
  assert.equal(x.elegido, undefined, 'no se convierte en fórmula propia ni cambia su semáforo');
  const p = pronosticoSemanal(x.seriePronostico, fechaReal);
  assert.equal(p.valor, 15, 'promedio de fotos, no total de 105');
  assert.match(String(tarjeta(t, fechaReal)), /Próx\. sem\. ≈ 15/);
  assert.match(String(listaDe({ ...x, personalizado: false }, filas, fechaReal)), /Se repite el último valor: .* se equivocó en 0 en promedio/);
});

test('la ventana de detalle vuelve a calcular la misma proyección aun sin lista de lugares', () => {
  const x = conColorEn(numeroPor('camas-uci-ocupacion', filas, []), filas, 'hoy');
  const p = pronosticoSemanal(x.seriePronostico, fechaReal);
  assert.ok(p.valor > 0 && p.valor <= 100, JSON.stringify(p));
  const detalle = String(listaDe(x, filas, fechaReal));
  assert.match(detalle, /tb-pronostico-detalle/);
  assert.match(detalle, /fue el método que menos se equivocó/);
  assert.match(detalle, /Próx\. sem\. ≈/);
});

test('la referencia al lado del cambio nombra la comparación de verdad, y no siempre una semana', () => {
  const casos = { 'la semana completa anterior': 'vs semana anterior', 'el mismo día de la semana anterior (hubo feriado)': 'vs mismo día, semana anterior (hubo feriado)', 'las 4 semanas anteriores': 'vs 4 semanas anteriores',
    ayer: 'vs ayer', 'ayer a las 07:52, a otra hora del día': 'vs ayer a las 07:52', 'hace 3 días': 'vs hace 3 días', 'el día anterior': 'vs día anterior' };
  for (const [frente, corto] of Object.entries(casos)) assert.equal(contraQueCorto(frente), corto);
});
test('un indicador de siempre también dice cuánto cambió: 22 después de 18 es +22,2 %, y de cero no sale un porcentaje', () => {
  assert.equal(cifraDelCambio({ delta: 4, i: { valor: 22 } }), '+22,2 %');
  assert.equal(cifraDelCambio({ delta: 5, antes: 0, i: { valor: 3 } }), 'de 0 a 5');
  assert.equal(cifraDelCambio({ delta: -14.9, unidad: ' puntos, de 39,8 % a 24,9 %,' }), '−14,9 puntos');
  assert.equal(cifraDelCambio({ delta: 0.01, i: { valor: 100.01 } }), 'menos de 0,1 %');
});
test('la flecha de un feriado lo dice: el 1 de enero y el 25 de diciembre informan menos hospitales', () => {
  const i = { ...dato, datosHasta: '2027-01-01T12:00:00Z', valor: 20, denominador: 100, serie: { desde: '2026-12-25', dias: 1, valores: [40], totales: [100] } };
  assert.match(cambioElegido(medidaDe('camas-ocupacion'), i).frente, /hubo feriado/);
});
test('un total del año lleva la flecha de sus casos nuevos por semana, y pronostica esos', () => {
  const t = conNumeros(temas, filas, { numeros: { enfermedades: ['dengue-casos'] }, formulas: [] }).find((x) => x.id === 'enfermedades'), [x] = t.numeros;
  const { valores, incompletos } = real.indicadores.find((i) => i.id === 'dengue-se:PE').serie, [antes, ahora_] = valores.slice(0, valores.length - incompletos).slice(-2);
  assert.ok(ahora_ > antes);
  assert.equal(x.cambio.observado, `+${(100 * (ahora_ - antes) / antes).toFixed(1).replace('.', ',')} % semanal`);
  assert.match(String(tarjeta(t, fechaReal)), /% semanal <span class="tb-giro-vs">\(vs semana anterior\)/);
  assert.equal(x.seriePronostico.nuevos, true);
});
test('lo que lee la persona no lleva palabras del programador', () => {
  const t = conNumeros(temas, filas, { numeros: { sanitario: ['camas-uci-ocupacion', 'camas-dengue-uci'] }, formulas: [] }).find((x) => x.id === 'sanitario');
  const dicho = [tarjeta(t, fechaReal), ...t.numeros.map((x) => listaDe(x, filas, fechaReal))].map(String).join(' ');
  assert.doesNotMatch(dicho, /MAE|orígenes|ingenuo|α=|NaN|undefined/i);
});

test('en «Desde el 1 nov», sin 2025 para comparar, el elegido conserva la flecha de esta semana con su referencia', () => {
  for (const periodo of ['temporada', 'mes', 'semana']) {
    const t = conNumeros(temas, filas, { numeros: { sanitario: ['camas-uci-ocupacion'] }, formulas: [], periodo }).find((x) => x.id === 'sanitario');
    assert.match(String(tarjeta(t, fechaReal)), /class="tb-giro [^>]*>[▲▼] <span class="tb-giro-cifra">/, periodo);
  }
});
test('las camas no se comparan contra ayer: sin el mismo día de la semana anterior no hay flecha', () => {
  const m = medidaDe('camas-dengue-uci'), i = { ...dato, familia: 'camas-dengue-uci' };
  assert.equal(cambioElegido(m, i), null);
  const c = cambioElegido(m, { ...i, serie: { desde: '2026-12-24', dias: 1, valores: [96, 100] } });
  assert.equal(cifraDelCambio(c), '+25 %');
  assert.match(c.frente, /mismo día de la semana anterior/);
});
test('con las semanas de antes de noviembre el pronóstico llega hoy: el tomate de Lima, de los boletines del MIDAGRI', () => {
  const dias = JSON.parse(readFileSync(new URL('../../../data/tablero/series-referencia.json', import.meta.url)))['precio-tomate:15'];
  const media = (domingo) => { const van = Array.from({ length: 7 }, (_, k) => dias[new Date(Date.parse(domingo) + k * 864e5).toISOString().slice(0, 10)]).filter((v) => v !== undefined); return van.length ? van.reduce((a, b) => a + b, 0) / van.length : null; };
  const semanas = (desde, n) => Array.from({ length: n }, (_, k) => media(new Date(Date.parse(desde) + k * 7 * 864e5).toISOString().slice(0, 10)));
  const serie = { desde: '2026-11-01', dias: 7, valores: semanas('2026-11-01', 8), incompletos: 0, promedio: true, unidad: 'S/' };
  assert.ok(pronosticoSemanal(serie, fechaReal).falta, 'con ocho semanas no se puede probar ningún método');
  const p = pronosticoSemanal({ ...serie, previos: semanas('2026-05-03', 26) }, fechaReal);
  assert.equal(p.origenes, 12);
  assert.ok(p.valor > 2 && p.valor < 6 && p.mae <= p.maeIngenuo, JSON.stringify(p));
  assert.ok(pronosticoSemanal({ ...serie, valores: [null, ...serie.valores.slice(1)], previos: semanas('2026-05-03', 26) }, fechaReal).falta, 'un hueco corta la historia');
});

/** El documento del 29/12 con historia de sobra, para que hable todo lo que puede llegar a tener pronóstico y no solo lo que hoy alcanza. */
function conHistoria(documento) {
  const larga = (i) => {
    if (i.id === 'vias:PE') return { ...i, serie: diaria(Array(56).fill(15), { desde: '2026-11-03' }) };
    const primero = i.serie?.valores?.find((v) => v !== null);
    return i.serie?.dias === 7 ? { ...i, serie: { ...i.serie, previos: Array(26).fill(primero) } } : i;
  };
  return { ...documento, indicadores: documento.indicadores.map(larga) };
}
/** Cada número con pronóstico en ese periodo, elegido o de siempre: {id, que, numero, dicho, detalle}. */
function losQueHablan(f, periodo) {
  const base = cincoTemas(f), elige = (m) => base.flatMap((t) => conNumeros([t], f, { numeros: { [t.id]: [m.id] }, formulas: [] }));
  const todos = [base, ...MEDIDAS.map(elige)].flatMap((ts) => conPeriodo(ts, f, periodo)).flatMap((t) => [...t.numeros, ...t.despues]);
  return todos.flatMap((x) => {
    const [, dicho, detalle] = String(notaPronostico(x, fechaReal)).match(/<b>Próx\. sem\. ≈ (.*?)<\/b>, no oficial<span data-desde="3">: (.*)<\/span><\/p>/) || [];
    return dicho ? [{ id: x.id, que: x.que, numero: numeroEscrito(x.grande), dicho, detalle }] : [];
  });
}
const numeroEscrito = (v) => Number(v.replace(/^S\/ /, '').match(/^[\d.]+(?:,\d+)?/)[0].replaceAll('.', '').replace(',', '.'));
test('en cada periodo, el pronóstico mide lo mismo que el número de al lado, o dice qué mide', () => {
  const f = afuera({ externo: conHistoria(real), interno: null, prospectiva: null }, fechaReal);
  for (const periodo of ['hoy', 'semana', 'mes', 'temporada']) {
    const son = losQueHablan(f, periodo);
    for (const id of ['agua', 'transporte', 'dengue', 'dengue-muertes', 'camas']) assert.ok(son.some((x) => x.id === id), `${id} sin pronóstico en ${periodo}`);
    for (const { id, que, numero, dicho, detalle } of son) {
      const de = `${periodo}, ${id}: ${numero} ${que} · ≈ ${dicho}`, nuevos = /nuevos|se cerraron/.test(que);
      assert.equal(/ (en curso|cerrados)$/.test(dicho), nuevos, de);
      if (nuevos) assert.match(detalle, /no de los nuevos que cuenta el número/, de);
      // Sin decir nada, los dos números se leen como lo mismo: tienen que ser del mismo tamaño.
      else if (!dicho.endsWith(' más')) assert.ok(Math.max(numero, numeroEscrito(dicho)) <= 2.5 * Math.min(numero, numeroEscrito(dicho)), de);
    }
    const dengue = son.find((x) => x.id === 'dengue');
    assert.equal(dengue.dicho.endsWith(' más'), periodo !== 'semana', `${periodo}: ${dengue.numero} ≈ ${dengue.dicho}`);
  }
});
test('una serie al azar no recibe un número: el mejor método se equivoca en más de un tercio del valor', () => {
  let x = 7; const azar = () => (x = (x * 16807) % 2147483647) / 2147483647;
  const salen = Array.from({ length: 400 }, () => pronosticoSemanal({ desde: '2026-05-03', dias: 7, incompletos: 0, promedio: false, valores: Array.from({ length: 34 }, () => Math.round(Math.exp(azar() * 4))) }, fechaReal));
  assert.ok(salen.filter((p) => p.varia).length >= 380, String(salen.filter((p) => p.varia).length));
});
test('el tope del error, en su borde: con el mismo error, el número sale solo cuando es más del triple', () => {
  const sube = [0, 8, 1, 1, 0, 9, 3, 6, 5, 1, 2, 9, 0, 7, 4, 2];
  const con = (piso) => pronosticoSemanal({ desde: '2026-09-06', dias: 7, incompletos: 0, promedio: false, valores: sube.map((v) => v + piso) }, fechaReal);
  // Subir toda la serie no cambia el error de ningún método, solo el valor.
  const { mae, valor } = con(1000), justo = 3 * mae - (valor - 1000);
  assert.equal(con(justo - 0.01).varia, true);
  assert.ok(con(justo + 0.01).valor > 3 * mae);
});
test('el rango va a los dos lados, no baja de cero ni pasa de 100 %, y la tarjeta lo dice con una sola unidad', () => {
  const t = conNumeros(temas, filas, { numeros: { sanitario: ['camas-uci-ocupacion'] }, formulas: [] }).find((x) => x.id === 'sanitario');
  const p = pronosticoSemanal(t.numeros[0].seriePronostico, fechaReal), [a, b] = p.rango;
  assert.ok(a < p.valor && p.valor < b && b <= 100);
  assert.ok(Math.abs((p.valor - a) - 2.5 * p.mae) < 1e-9);
  // Lo que cubrió en fechas que no se usaron para elegir el ancho: 78 de cada 100.
  assert.match(String(notaPronostico(t.numeros[0], fechaReal)), /rango orientativo: .* unas 3 de cada 4 semanas cayeron dentro/);
  assert.match(String(tarjeta(t, fechaReal)), /Próx\. sem\. ≈ 84,4 % \(\d\d(,\d)?–\d\d(,\d)? %\)/);
});
test('ganar por menos de 10 % no alcanza: se repite el último valor, y la ventana dice por qué', () => {
  // Aquí el suavizado con α=0,8 se equivoca 3 % menos que repetir el último valor.
  const serie = { desde: '2026-09-06', dias: 7, incompletos: 0, promedio: false, valores: [107, 108, 109, 111, 112, 103, 104, 108, 104, 107, 105, 109, 109, 102, 110, 102] };
  const p = pronosticoSemanal(serie, fechaReal);
  assert.equal(p.valor, 102); assert.equal(p.modelo, 'Último valor');
  const detalle = String(notaPronostico({ seriePronostico: serie, elegido: true }, fechaReal));
  assert.match(detalle, /Se repite el último valor: .* ningún otro método lo mejoró en 10 % o más/);
  assert.doesNotMatch(detalle, /menos se equivocó/);
});
