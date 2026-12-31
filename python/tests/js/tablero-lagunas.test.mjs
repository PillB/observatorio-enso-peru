// Lagunas glaciares: el semáforo es del INAIGEM, se nombra desde amarillo y lo que está en verde se pliega sin perderse.
import assert from 'node:assert/strict';
import test from 'node:test';
import { leeCapas } from '../../../public/assets/js/tablero/capas.js';
import { afuera, alertasRojas, sinRojos, titular } from '../../../public/assets/js/tablero/modelo1.js';
import { detalleDimension } from '../../../public/assets/js/tablero/pantalla1.js';
import { cincoTemas } from '../../../public/assets/js/tablero/temas.js';
import { tarjeta } from '../../../public/assets/js/tablero/temas-vista.js';

const AHORA = Date.parse('2026-12-29T04:30:00Z');
const laguna = (nombre, original, dice, mas = {}) => ({ id: `laguna:${nombre}`, dimension: 'rios', nombre: 'Semáforo de la laguna', unidad: 'nivel', fuente: 'inaigem-lagunas', denominador: null, anterior: null, enlace: null, motivo: null,
  ambito: { nivel: 'estacion', codigo: nombre, nombre }, valor: ['verde', 'amarillo', 'naranja', 'rojo'].indexOf(original), nivel: { rango: ['verde', 'amarillo', 'naranja', 'rojo'].indexOf(original), texto: `${original}: ${dice}`, escala: 'INAIGEM', original }, datosHasta: '2026-12-29T04:25:00Z', estado: 'vigente', ...mas });
const LAZO = laguna('Lazohuntay (Junín)', 'naranja', '4646,02 m s. n. m., 2 cm sobre su umbral crítico'), GANG = laguna('Gangrajanca (Huánuco)', 'amarillo', '4204,64 m s. n. m.');
const VERDES = [laguna('Upiscocha (Cusco)', 'verde', '4547,69 m s. n. m.'), laguna('Palcacocha (Áncash)', 'verde', 'sin nivel publicado'), laguna('Carhuacocha (Huánuco)', 'verde', 'sin nivel publicado')];
const docs = (l, estado = 'ok') => ({ interno: null, prospectiva: null, externo: { generadoEn: '2026-12-29T04:26:00Z', indicadores: l, fuentes: [{ id: 'inaigem-lagunas', clase: 'observado', institucion: 'INAIGEM', producto: 'x', url: 'https://x.pe/', maxAtrasoHoras: 3, estado, datosHasta: '2026-12-29T04:25:00Z' }] } });
const filas = (...l) => afuera(docs(l), AHORA), fila = (...l) => filas(...l).find((f) => f.id === 'lagunas');
const huaicos = (...l) => cincoTemas(filas(...l)).find((t) => t.id === 'huaicos');

test('la fila nombra primero las del color más alto y después las de uno menor; no se mezcla con los ríos', () => {
  const f = fila(LAZO, GANG, ...VERDES);
  assert.deepEqual([f.chip, f.texto], ['r2', 'Lazohuntay (Junín); en amarillo, Gangrajanca (Huánuco)']);
  assert.equal(filas(LAZO, ...VERDES).find((x) => x.id === 'rios').lista.length, 0);
});

const numero = (...l) => { const { grande, extra, rango, viejo } = huaicos(...l).numeros.find((x) => x.id === 'lagunas'); return [grande, extra, rango, Boolean(viejo)]; };
test('en su tarjeta dice cuántas no están en verde y cuál es la más grave, y no lo repite debajo', () => {
  assert.deepEqual(numero(GANG, ...VERDES), ['1', 'Gangrajanca, amarillo', 1, false]);
  assert.deepEqual(numero(GANG, LAZO, ...VERDES), ['2', 'Lazohuntay, naranja', 2, false]);
  assert.deepEqual(numero(...VERDES), ['0', '3 lagunas leídas, en verde', 0, false]);
  assert.deepEqual(huaicos(GANG, LAZO, ...VERDES).mas, []);
});

test('sin lectura de hoy va lo último que se supo, como atrasado; si no se sabe de ninguna, «s/d» y nunca cero', () => {
  const callada = { ...LAZO, estado: 'atrasado', motivo: 'Estaba en naranja el 03/01 a las 20:00' };
  assert.deepEqual(numero(callada), ['1', 'Lazohuntay, naranja', 2, true]);
  assert.equal(numero({ ...VERDES[0], valor: null, nivel: null, estado: 'sin_dato', motivo: 'no respondió' })[0], 's/d');
  assert.equal(huaicos().numeros.some((x) => x.id === 'lagunas'), false, 'un documento de antes no la nombra');
});

test('una naranja que hoy no se leyó, junto a una verde de hoy, va con su propia hora y dice que está atrasada', () => {
  const vieja = { ...LAZO, datosHasta: '2026-12-27T12:00:00Z', estado: 'atrasado', motivo: 'no respondió' }, x = huaicos(vieja, ...VERDES).numeros.find((y) => y.id === 'lagunas');
  assert.deepEqual([x.grande, x.extra, x.hora, x.rango], ['1', 'Lazohuntay, naranja, dato atrasado', '2026-12-27T12:00:00Z', 2]);
  assert.match(String(tarjeta(huaicos(vieja, ...VERDES), AHORA)).replace(/<[^>]+>/g, ''), /laguna glaciar en alerta/, 'una sola va en singular');
  assert.deepEqual(numero(GANG, vieja, ...VERDES), ['2', 'Lazohuntay, naranja, dato atrasado', 2, false]);
});

test('todas en verde: dice cuántas no publican su nivel', () => {
  assert.deepEqual([fila(...VERDES).chip, fila(...VERDES).texto], ['r0', '3 lagunas en verde; 2 sin nivel publicado']);
});

test('solo la roja entra en la cinta, como oficial del INAIGEM', () => {
  assert.deepEqual(alertasRojas(filas(LAZO, GANG)), []);
  const [a, ...otras] = alertasRojas(filas({ ...LAZO, valor: 3, nivel: { ...LAZO.nivel, rango: 3 } }, GANG));
  assert.deepEqual([a.tema, a.tipoOrigen, a.emisor, otras.length], ['lagunas', 'oficial', 'INAIGEM', 0]);
  assert.match(a.texto, /Lazohuntay/);
});

test('una que estaba en naranja y dejó de medir no pasa por verde', () => {
  const f = fila({ ...LAZO, estado: 'atrasado', motivo: 'La estación no manda una medición nueva hace más de 3 horas', datosHasta: '2026-12-29T00:25:00Z' }, ...VERDES);
  assert.equal(f.chip, 'sin_dato');
  assert.match(f.antes.donde, /Lazohuntay/);
});

test('si la fuente no respondió, falta el dato y la cinta no afirma que no hay rojos', () => {
  const d = docs([{ ...LAZO, valor: null, nivel: null, estado: 'sin_dato', motivo: 'INAIGEM: no respondió', datosHasta: null }], 'error'), todas = afuera(d, AHORA);
  assert.equal(todas.find((f) => f.id === 'lagunas').chip, 'sin_dato');
  assert.match(sinRojos(todas, d.externo, AHORA).texto, /^Lagunas glaciares: no respondió/);
});

test('el detalle dice cuántas se leyeron, pliega las verdes con su estado y no pliega la que falta', () => {
  const falta = { ...VERDES[0], valor: null, nivel: null, estado: 'sin_dato', motivo: 'El INAIGEM no la incluye en su lista', datosHasta: null };
  const dice = detalleDimension(fila(LAZO, GANG, ...VERDES), AHORA).toString(), incompleto = detalleDimension(fila(LAZO, falta, ...VERDES.slice(1)), AHORA).toString();
  assert.match(dice, /5 de 5 lagunas leídas/);
  assert.match(dice, /<summary>3 en verde: 1 con su nivel y 2 sin nivel publicado<\/summary>/);
  assert.match(dice.split('<details')[0], /Lazohuntay[\s\S]*Gangrajanca/);
  assert.match(incompleto, /3 de 4 lagunas leídas/);
  assert.match(incompleto.split('<details')[0], /Upiscocha[\s\S]*no la incluye/);
});

test('en el mapa, un departamento sin laguna vigilada queda sin dato; con dos, lleva la más alta', () => {
  const { deptos } = leeCapas(filas(LAZO, GANG, ...VERDES)).lagunas;
  assert.deepEqual([...deptos.keys()].sort(), ['02', '08', '10', '12']);
  assert.deepEqual([deptos.get('12').rango, deptos.get('10')], [2, { rango: 1, dice: 'Gangrajanca, amarillo; Carhuacocha, verde, sin nivel publicado' }]);
  assert.deepEqual([deptos.get('02').dice, deptos.get('08').dice], ['Palcacocha, verde, sin nivel publicado', 'Upiscocha, verde']);
});

test('en el mapa, un verde al que le falta otra laguna del departamento queda sin dato; un color alto, no', () => {
  const muda = { ...GANG, estado: 'atrasado', motivo: 'sin medir' }, seca = { ...VERDES[2], estado: 'sin_dato', valor: null, nivel: null };
  const capa = (...l) => leeCapas(filas(...l)).lagunas;
  assert.equal(capa(LAZO, muda, ...VERDES).deptos.has('10'), false);
  assert.match(capa(LAZO, muda, ...VERDES).nota, /Hoy falta Gangrajanca \(Huánuco\)\.$/);
  assert.deepEqual(capa(LAZO, GANG, ...VERDES.slice(0, 2), seca).deptos.get('10'), { rango: 1, dice: 'Gangrajanca, amarillo; Carhuacocha, sin dato' });
});

test('una laguna en rojo llega al titular, y también si dejó de medir', () => {
  const roja = { ...LAZO, valor: 3, nivel: { ...LAZO.nivel, rango: 3, original: 'rojo' } };
  assert.equal(titular(filas(roja, GANG, ...VERDES)), 'Rojo en Lazohuntay (Junín) por lagunas glaciares');
  assert.match(titular(filas({ ...roja, estado: 'atrasado', motivo: 'sin medir' }, GANG, ...VERDES)), /^Sin dato nuevo de lagunas glaciares: estaba en rojo en Lazohuntay/);
});

test('si el INAIGEM nunca respondió, el detalle no dice que hay una sola laguna', () => {
  const nada = { ...LAZO, id: 'inaigem-lagunas:PE', ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, valor: null, nivel: null, estado: 'sin_dato', motivo: 'INAIGEM: no respondió', datosHasta: null };
  assert.match(detalleDimension(fila(nada), AHORA).toString(), /No se leyó ninguna laguna\./);
});
