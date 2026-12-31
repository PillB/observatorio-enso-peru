// Cómo se dicen los números, sus cambios y sus periodos, sin navegador: node --test python/tests/js/tablero-cifras.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

import { deFilas } from './tablero_vista.mjs';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const { cambio, cambioNivel, cifra, nombreDe, semanaDe } = await import(new URL('cifras.js', JS));
const { afuera, titular } = await import(new URL('modelo1.js', JS));
const { contrastar } = await import(new URL('contraste.js', JS));
const { detalleTema } = await import(new URL('temas-vista.js', JS));
const { detalleDimension, pantalla1 } = await import(new URL('pantalla1.js', JS));

const externo = JSON.parse(readFileSync(new URL('../../../docs/tablero/contrato/ejemplos/externo.json', import.meta.url), 'utf8'));
const AHORA = Date.parse('2027-01-04T12:10:00Z'); // lunes 4, 07:10 en Lima
const PLANTILLA = externo.indicadores.find((i) => i.id === 'aviso-lluvia:20');
const LUGAR = { PE: ['nacional', 'Perú'], 20: ['departamento', 'Piura'], 24: ['departamento', 'Tumbes'], 2007: ['provincia', 'Talara'], 2001: ['provincia', 'Piura'] };
/** Un indicador inventado, con la forma del contrato. */
function ind(id, mas = {}) {
  const [, codigo = 'PE'] = id.split(':'), [nivel, nombre] = LUGAR[codigo] || ['estacion', codigo];
  return { ...structuredClone(PLANTILLA), id, ambito: { nivel, codigo, nombre }, nivel: null, ...mas };
}
/** Un aviso o una estación con su rango de hoy y el valor que tenía ayer a las 07:00. */
const conNivel = (id, rango, valor, antes, mas = {}) => ind(id, { valor, nivel: { ...PLANTILLA.nivel, rango }, anterior: antes === null ? null : { valor: antes, datosHasta: '2027-01-03T12:00:00Z' }, ...mas });
const filas = (indicadores, clases = {}) => {
  const fuentes = [...externo.fuentes, ...Object.entries(clases).map(([id, clase]) => ({ ...externo.fuentes[0], id, clase, maxAtrasoHoras: 2000 }))];
  return afuera({ externo: { ...externo, fuentes, indicadores }, interno: null, prospectiva: null }, AHORA);
};
const fila = (id, ...mas) => filas(...mas).find((f) => f.id === id);
const TITULO = (...a) => titular(filas(...a), { sinInterno: true });

// --- T13: comparaciones y singulares -------------------------------------------------------------------------------

test('una comparación dice contra qué y para dónde', () => {
  const dice = (nombre, valor) => { const i = { familia: 'x-cambio', unidad: '%', denominador: null, nombre, valor }; return [nombreDe(i), cifra(i)]; };
  assert.deepEqual(dice('Ingreso de alimentos frente a los cuatro miércoles anteriores', 38), ['Ingreso de alimentos', '38 % más que los cuatro miércoles anteriores']);
  assert.deepEqual(dice('Episodios de diarrea frente al mismo periodo de 2025', -7.9), ['Episodios de diarrea', '7,9 % menos que el mismo periodo de 2025']);
  assert.deepEqual(dice('Dengue: SE 49 frente a la SE 48', 0), ['Dengue: SE 49', 'igual que la SE 48']);
  assert.deepEqual(dice('Cambio semanal del dengue', 12.5), ['Cambio semanal del dengue', '12,5 % más']);
  assert.deepEqual(dice('Ingreso de papa frente a los cuatro lunes anteriores', null), ['Ingreso de papa frente a los cuatro lunes anteriores', ''], 'sin número, el nombre queda entero');
});

test('un porcentaje que no es una comparación queda como está', () => {
  const i = { familia: 'embalse', unidad: '%', denominador: null, nombre: 'Llenado del embalse', valor: 38 };
  assert.deepEqual([nombreDe(i), cifra(i)], ['Llenado del embalse', '38 %']);
});

test('uno va en singular; cero, uno de varios y una unidad desconocida, no', () => {
  const dice = (valor, unidad, denominador = null) => cifra({ familia: 'x', nombre: '', valor, unidad, denominador });
  assert.deepEqual([dice(1, 'cortes'), dice(0, 'cortes'), dice(2, 'cortes'), dice(1, 'tramos afectados'), dice(1, 'estaciones', 24), dice(1, 'm3/s'), dice(1, 'sacos')],
    ['1 corte', '0 cortes', '2 cortes', '1 tramo afectado', '1 de 24 estaciones', '1 m³/s', '1 sacos']);
});

test('una sola estación sobre su umbral se dice en singular en «No cuadra»', () => {
  const con = (valor) => {
    const d = { externo: structuredClone(externo), interno: JSON.parse(readFileSync(new URL('../../../docs/tablero/contrato/ejemplos/interno.json', import.meta.url), 'utf8')) };
    d.externo.indicadores = [conNivel('aviso-lluvia:20', 0, 1, null), ind('umbral-lluvia:20', { fuente: 'senamhi-umbrales', unidad: 'estaciones', valor })];
    return JSON.stringify(contrastar(d, AHORA).lineas);
  };
  assert.match(con(1), /"1 estación sobre su umbral de lluvia"/);
  assert.match(con(2), /"2 estaciones sobre su umbral de lluvia"/);
});

// --- T8: qué cambió desde ayer -------------------------------------------------------------------------------------

const desde = (valor, antes, hasta, previo) => cambio({ familia: 'x', nombre: '', unidad: 'cortes', valor, datosHasta: hasta, anterior: { valor: antes, datosHasta: previo } }, AHORA);
test('«ayer» solo se dice de un dato de hoy, y la misma lectura no es un cambio', () => {
  assert.equal(desde(7, 4, '2027-01-04T12:00:00Z', '2027-01-03T12:05:00Z'), '▲ 3 desde ayer');
  assert.equal(cambio({ familia: 'x', unidad: 'cortes', valor: 7, datosHasta: '2027-01-05T04:00:00Z', anterior: { valor: 9, datosHasta: '2027-01-03T12:05:00Z' } }, Date.parse('2027-01-05T04:10:00Z')), '▼ 2 desde ayer', 'a las 23:00 siguen siendo un día, no dos');
  assert.equal(desde(7, 4, '2027-01-02T12:00:00Z', '2027-01-01T12:00:00Z'), '▲ 3 desde el día anterior');
  assert.equal(desde(7, 7, '2027-01-04T12:00:00Z', '2026-12-28T12:00:00Z'), 'igual que la semana anterior');
  assert.equal(desde(7, 7, '2027-01-02T12:00:00Z', '2027-01-02T12:00:00Z'), '', 'antes decía «igual que hace 0 días»');
});

for (const [caso, lista, texto, nuevo] of [
  ['subió desde sin aviso', [conNivel('aviso-lluvia:20', 3, 4, 1)], '▲ ayer: sin aviso', true],
  ['subió desde amarillo', [conNivel('aviso-lluvia:20', 3, 4, 2)], '▲ ayer: amarillo', true],
  ['sigue igual', [conNivel('aviso-lluvia:20', 3, 4, 4)], '', false],
  ['bajó de rojo', [conNivel('aviso-lluvia:20', 2, 3, 4)], '▼ ayer: rojo', false],
  ['solo uno es nuevo', [conNivel('aviso-lluvia:20', 3, 4, 4), conNivel('aviso-lluvia:24', 3, 4, 2)], '▲ nuevo en Tumbes', false],
  ['no hubo corte de ayer', [conNivel('aviso-lluvia:20', 3, 4, null)], '', false],
]) {
  test(`lluvia, contra ayer: ${caso}`, () => {
    const f = fila('lluvia', lista);
    assert.deepEqual([f.nivelAntes, f.nuevo], [texto, nuevo]);
    assert.equal(TITULO(lista).startsWith('Nuevo: '), nuevo);
  });
}

test('el titular marca lo nuevo y la fila lo dice', () => {
  const lista = [conNivel('aviso-lluvia:20', 3, 4, 1), conNivel('aviso-lluvia:2007', 3, 4, null), conNivel('aviso-lluvia:2001', 1, 2, 1)];
  assert.equal(TITULO(lista), 'Nuevo: rojo en Talara (Piura) por lluvia');
  const { temas, mapa } = deFilas(filas(lista));
  assert.match(String(detalleTema(temas.find((t) => t.id === 'inundacion'), mapa.capas, AHORA)), /data-dimension="lluvia"[\s\S]*?▲ ayer: sin aviso/);
  assert.match(String(detalleDimension(fila('lluvia', lista), AHORA)), /Nivel 4 \(rojo\)\. ▲ ayer: sin aviso/);
});

test('ríos y quebradas: la escala de las estaciones empieza en 0, y un conteo que ayer era cero no tenía nivel', () => {
  const rio = (valor, antes) => conNivel('rio-estacion:X', valor, valor, antes, { dimension: 'rios', fuente: 'senamhi-phisis' });
  assert.deepEqual([fila('rios', [rio(2, 0)]).nivelAntes, fila('rios', [rio(2, 1)]).nivelAntes, fila('rios', [rio(2, -1)]).nivelAntes], ['▲ ayer: bajo su umbral', '▲ ayer: amarillo', '▲ ayer: bajo su umbral']);
  const quebradas = (antes) => fila('quebradas', [conNivel('quebradas-distritos:20', 3, 4, antes, { dimension: 'quebradas', unidad: 'distritos' })]);
  assert.equal(quebradas(0).nivelAntes, '▲ ayer: sin aviso');
  assert.deepEqual([quebradas(2).nivelAntes, quebradas(2).cambio], ['', '▲ 2 desde ayer'], 'había distritos en aviso, pero no se sabe en qué nivel');
});

test('un nivel de ayer no se compara si la lectura es la misma', () => {
  const i = { ...conNivel('aviso-lluvia:20', 3, 4, 1), familia: 'aviso-lluvia', clase: 'aviso', rango: 3 };
  i.anterior.datosHasta = i.datosHasta;
  assert.deepEqual(cambioNivel([i], AHORA, () => 'x'), { texto: '', nuevo: false });
});

// --- T11: el periodo de un reporte ---------------------------------------------------------------------------------

test('dengue: dice de qué semana son los casos y que la fecha es la del corte', () => {
  assert.equal(semanaDe('Casos de dengue de la SE 48, del 29/11 al 05/12'), 'del 29 nov al 5 dic');
  assert.equal(semanaDe('Casos en la semana'), '');
  const de = (id, nombre, valor) => ind(id, { dimension: 'salud', fuente: 'boletin', nombre, valor, unidad: id.startsWith('dengue-cambio') ? '%' : 'personas', datosHasta: '2026-12-28T13:00:00Z' });
  const f = fila('salud', [de('dengue-se:PE', 'Casos de dengue de la SE 49, del 06/12 al 12/12', 849), de('dengue-cambio:PE', 'Dengue: SE 49 frente a la SE 48', 8)], { boletin: 'reporte' });
  assert.equal(f.texto, 'Dengue: 849 casos del 6 al 12 dic, 8 % más que la semana anterior');
  const html = String(pantalla1(deFilas([f]), AHORA));
  assert.match(html, /<b>849<\/b>[\s\S]*?casos de dengue<[\s\S]*?<small class="tb-linea1">En la última semana<\/small>/);
  assert.match(String(detalleDimension(f, AHORA)), /semana epidemiológica/);
});

test('conflictos lleva el corte de su mes; un corte de agua de hoy, solo su hora', () => {
  const de = (dimension, fuente) => fila(dimension, [ind(`x:PE`, { dimension, fuente, nombre: 'Algo', valor: 3, unidad: 'casos' })], { boletin: 'reporte' }).boletin;
  assert.deepEqual([de('social', 'boletin'), de('agua', 'boletin'), de('salud', 'senamhi-umbrales')], [true, false, false]);
  assert.doesNotMatch(String(detalleDimension(fila('agua', [ind('x:PE', { dimension: 'agua', nombre: 'Cortes', valor: 3, unidad: 'cortes' })]), AHORA)), /epidemiológica|<small>/);
});

test('un precio va en soles con sus dos céntimos, también en su cambio', () => {
  const papa = ind('precio-papa:20', { valor: 4.5, unidad: 'S/', datosHasta: '2027-01-04T11:00:00Z', anterior: { valor: 4.25, datosHasta: '2027-01-03T11:00:00Z' } });
  assert.equal(cifra(papa), 'S/ 4,50');
  assert.equal(cambio(papa, AHORA), '▲ S/ 0,25 desde ayer');
});
