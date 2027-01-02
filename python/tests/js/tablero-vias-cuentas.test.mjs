// Las sumas de las vías: el total del país, sus departamentos, sus provincias, la lista, los puntos del mapa y las dos cifras dicen lo mismo.
// Sin navegador: node --test python/tests/js/tablero-vias-cuentas.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { gunzipSync } from 'node:zlib';
import { leeCapas, provinciasDe } from '../../../public/assets/js/tablero/capas.js';
import { dondeDe } from '../../../public/assets/js/tablero/donde.js';
import { afuera } from '../../../public/assets/js/tablero/modelo1.js';
import { detalleDimension } from '../../../public/assets/js/tablero/pantalla1.js';
import { dicho } from '../../../public/assets/js/tablero/mapa.js';
import { panelMapa } from '../../../public/assets/js/tablero/temas-vista.js';

// El documento publicado el 30 de diciembre de 2026: 15 cerradas de 139 afectadas. Es de antes de contar por provincia.
const DIA = JSON.parse(gunzipSync(readFileSync(new URL('../fixtures/tablero/dia-2026-12-30.json.gz', import.meta.url))));
const AHORA = Date.parse(DIA.generadoEn), familia = (i) => i.id.split(':')[0];
const doc = (cambia = (l) => l) => ({ externo: { ...DIA, indicadores: cambia(DIA.indicadores) }, interno: null, prospectiva: null });
const filasDe = (cambia) => afuera(doc(cambia), AHORA);
const suma = (l, que) => l.reduce((a, x) => a + x[que], 0);
const texto = (h) => String(h).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
const cifras = (h) => [...String(h).matchAll(/<li><b>([\d ]+)<\/b>/g)].map((m) => Number(m[1].replace(/\D/g, '')));
const pie = (h) => [.../<tfoot>.*<\/tfoot>/s.exec(String(h))[0].matchAll(/<td>([\d ]+)<\/td>/g)].map((m) => Number(m[1].replace(/\D/g, '')));
const filasTabla = (h) => [.../<tbody>.*<\/tbody>/s.exec(String(h))[0].matchAll(/<td>(\d+)<\/td><td>(\d+)<\/td>/g)].map((m) => ({ cerrados: Number(m[1]), restringidos: Number(m[2]) }));
const NUMERO = { id: 'transporte', que: 'tramos de vía cerrados', grande: '15', hay: true };
function panel(filas, depto = '', numero = NUMERO, opciones = {}) {
  const capas = leeCapas(filas), capa = capas.transporte;
  return panelMapa({ capa, capas, activos: [], depto, numero, donde: numero && dondeDe(numero, filas), porDepto: true, falta: '' }, '', AHORA, opciones);
}
/** El conteo del robot para una provincia. */
const provincia = (codigo, valor, denominador) => ({ ...DIA.indicadores.find((i) => i.id === 'vias:20'), id: `vias-provincia:${codigo}`, ambito: { nivel: 'provincia', codigo, nombre: codigo }, valor, denominador });

test('el país: las dos cifras, la lista, los puntos del mapa, los departamentos y el total de la tabla dan lo mismo', () => {
  const filas = filasDe(), dicho = panel(filas), html = String(dicho), pais = DIA.indicadores.find((i) => i.id === 'vias:PE');
  const espera = [pais.valor, pais.denominador - pais.valor], enTabla = filasTabla(html);
  assert.deepEqual(espera, [15, 124]);
  assert.deepEqual(cifras(html), espera, 'las dos cifras');
  assert.deepEqual(pie(html), espera, 'el total de la tabla');
  assert.deepEqual([suma(enTabla, 'cerrados'), suma(enTabla, 'restringidos')], espera, 'los departamentos a la vista');
  assert.equal(html.match(/<li data-id="tramo:/g).length, espera[0], 'la lista, entera y sin tocar nada');
  assert.equal(suma(dondeDe(NUMERO, filas).lugares, 'valor'), espera[0], 'los puntos del mapa');
  for (const i of DIA.indicadores.filter((x) => familia(x) === 'tramo')) assert.ok(html.includes(`data-id="${i.id}"`), i.nombre);
});

test('cada departamento: sus dos cifras, sus provincias y su lista dan lo mismo, aunque el dato no llegue por provincia', () => {
  const filas = filasDe(), capa = leeCapas(filas).transporte;
  for (const { ambito: { codigo }, valor, denominador } of DIA.indicadores.filter((i) => familia(i) === 'vias' && i.ambito.codigo !== 'PE')) {
    const suyas = provinciasDe(capa, codigo), html = String(panel(filas, codigo)), espera = [valor, denominador - valor];
    assert.deepEqual([suma(suyas, 'cerrados'), suma(suyas, 'restringidos')], espera, codigo);
    assert.deepEqual([cifras(html), pie(html)], [espera, espera], codigo);
    assert.equal((html.match(/<li data-id="tramo:/g) || []).length, valor, codigo);
  }
});

test('con el conteo por provincia no queda ningún resto, y si falta uno se dice cuántos', () => {
  const con = (...l) => leeCapas(filasDe((todos) => [...todos.filter((i) => !['via-demora', 'via-limitada'].includes(familia(i))), ...l])).transporte;
  const pura = DIA.indicadores.find((i) => i.id === 'vias:20');
  assert.deepEqual([pura.valor, pura.denominador], [4, 44]);
  assert.deepEqual(provinciasDe(con(provincia('2002', 3, 30), provincia('2007', 1, 14)), '20').map((p) => [p.nombre, p.dice]), [['Ayabaca', '3 interrumpidos y 27 restringidos'], ['Talara', '1 interrumpido y 13 restringidos']]);
  assert.deepEqual(provinciasDe(con(provincia('2002', 3, 30), provincia('2007', 1, 9)), '20').at(-1).dice, '5 restringidos');
  assert.equal(provinciasDe(con(provincia('2002', 3, 30), provincia('2007', 1, 9)), '20').at(-1).nombre, 'Provincia sin precisar');
});

test('de cada vía cerrada se ven la vía, el kilómetro, el tramo, la provincia, la causa y desde cuándo', () => {
  assert.match(texto(panel(filasDe(), '23')), /Tacna vías nacionales 2 Tránsito interrumpido no hay paso .* PE-1SD, km 285\+100 a 285\+300 Ite, provincia de Jorge Basadre\. Tramo Ite - Tacahuay\. Pérdida de plataforma, desde el 28 dic/);
});

test('si la lista trae menos cierres que el reporte se dice, y un texto que no se entiende no saca a la vía', () => {
  const sinUna = (l) => l.filter((i) => i !== l.find((x) => familia(x) === 'tramo')), rara = (l) => l.map((i) => (i === l.find((x) => familia(x) === 'tramo') ? { ...i, nombre: 'Vía cortada' } : i));
  assert.match(texto(panel(filasDe(sinUna))), /El reporte cuenta 15 y la lista trae 14\./);
  assert.doesNotMatch(texto(panel(filasDe())), /la lista trae/);
  assert.match(String(panel(filasDe(rara))), /Vía cortada/);
});

test('sin reporte de hoy no se pone un cero, y otro número sobre la misma capa conserva su lista', () => {
  const sin = panel(filasDe((l) => l.map((i) => (i.dimension === 'transporte' ? { ...i, estado: 'sin_dato', valor: null, motivo: 'No llegó' } : i))));
  assert.match(texto(sin), /Vías nacionales Sin dato/);
  assert.doesNotMatch(String(sin), /tb-vias-dos/);
  assert.doesNotMatch(String(panel(filasDe(), '', { ...NUMERO, id: 'mio', donde: { lugares: [], vacio: 'x', que: 'x' } })), /tb-vias-dos/);
  assert.doesNotMatch(String(panel(filasDe(), '', null, { lista: 'no' })), /tb-vias-dos/, 'el diseño sin lista sigue sin ella');
});

test('los conteos por provincia no repiten filas en el detalle común', () => {
  const con = (l) => [...l.filter((i) => !['tramo', 'via-limitada', 'via-demora'].includes(familia(i))), provincia('2002', 3, 30)];
  const fila = filasDe(con).find((f) => f.id === 'transporte');
  assert.ok(fila.lista.some((i) => i.id === 'vias-provincia:2002'));
  assert.doesNotMatch(texto(detalleDimension(fila, AHORA)), /2002/, 'la provincia no sale como una fila más');
});

test('un departamento que el reporte contó en cero dice que no tiene vías afectadas, y no «sin aviso», que es otra cosa', () => {
  const cero = DIA.indicadores.filter((i) => familia(i) === 'vias' && i.ambito.nivel === 'departamento' && !i.denominador).map((i) => i.ambito.codigo);
  const { deptos } = leeCapas(filasDe()).transporte;
  assert.ok(cero.length, 'el día archivado trae alguno en cero');
  for (const c of cero) assert.equal(dicho('Lugar', deptos.get(c)), 'Lugar: ninguna vía nacional afectada, según el MTC', c);
  assert.equal(dicho('Piura', deptos.get('20')), 'Piura: rojo, 4 interrumpidos y 40 restringidos');
});

test('si el conteo dice cero y hay una vía cerrada listada ahí, no se dice a la vez «rojo» y «ninguna vía afectada»', () => {
  const enCero = (l) => l.map((i) => (i.id === 'vias:20' ? { ...i, valor: 0, denominador: 0 } : i)), { deptos } = leeCapas(filasDe(enCero)).transporte;
  assert.ok(filasDe(enCero).some((f) => f.lista.some((i) => familia(i) === 'tramo' && i.ambito.codigo.startsWith('20'))), 'la lista trae un cierre en Piura');
  assert.equal(dicho('Piura', deptos.get('20')), 'Piura: rojo');
});
