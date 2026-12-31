// Una fuente cambia de forma sin avisar: falta un campo, llega un texto donde iba un número, una fecha imposible o todo vacío. La pantalla no
// se cae, no escribe «NaN», no convierte lo que falta en cero y lo demás se sigue viendo.
// Sin navegador: node --test python/tests/js/tablero-fuentes-raras.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url), lee = (n) => JSON.parse(readFileSync(new URL(`../../../docs/tablero/contrato/ejemplos/${n}.json`, import.meta.url), 'utf8'));
const { leeCapas, ranking } = await import(new URL('capas.js', JS));
const { afuera } = await import(new URL('modelo1.js', JS));
const { conSemaforo } = await import(new URL('semaforo.js', JS));
const { cincoTemas } = await import(new URL('temas.js', JS));
const { tarjeta } = await import(new URL('temas-vista.js', JS));

const EXTERNO = lee('externo'), AHORA = Date.parse('2027-01-04T12:10:00Z'), HOY = '2027-01-04T12:00:00Z';
const pais = (familia, dimension, valor, mas = {}) => ({ id: `${familia}:PE`, dimension, nombre: `${familia} del 13/12 al 19/12`, unidad: 'casos', fuente: 'f', ambito: { codigo: 'PE', nombre: 'Perú', nivel: 'nacional' }, valor, denominador: null,
  anterior: null, enlace: null, motivo: null, nivel: null, datosHasta: HOY, estado: 'vigente', ...mas });
const SERIE = { desde: '2026-10-11', dias: 7, incompletos: 0, valores: [90, 90, 90, 100, 100, 100, 100, 100, 150, 150] };
const DIA = [pais('dengue-se', 'salud', 150, { serie: SERIE }), pais('dengue-muertes', 'salud', 9), pais('dengue-a-hoy-muertes', 'salud', 7), pais('fallecidos-huaicos', 'impacto', 90), pais('vias', 'transporte', 15, { denominador: 139 }), pais('agua-cortes', 'agua', 15),
  pais('camas-disponibles', 'salud', 4219, { denominador: 14330 }), { ...pais('aviso-lluvia', 'lluvia', null), id: 'aviso-lluvia:2001', ambito: { codigo: '2001', nombre: 'Piura', nivel: 'provincia' }, nivel: { rango: 3, texto: 'x', escala: 'x', original: 3 } }];
const pinta = (indicadores) => {
  const filas = afuera({ externo: { ...EXTERNO, fuentes: [{ ...EXTERNO.fuentes[0], id: 'f', estado: 'ok' }], indicadores }, interno: null, prospectiva: null }, AHORA), temas = conSemaforo(cincoTemas(filas), filas);
  ranking(leeCapas(filas).coinciden);
  return Object.fromEntries(temas.map((t) => [t.id, String(tarjeta(t, AHORA)).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ')]));
};
const BASURA = /\b(NaN|undefined|null|Infinity|Invalid Date)\b|\[object/;
const sinBasura = (temas, caso) => { for (const [id, dice] of Object.entries(temas)) assert.doesNotMatch(dice, BASURA, `${caso}: en ${id} se lee «${dice.match(BASURA)?.[0]}»`); };
const cambia = (familia, mas) => DIA.map((i) => (i.id === `${familia}:PE` ? { ...i, ...mas } : i));
const NUMEROS = ['dengue-se', 'dengue-muertes', 'dengue-a-hoy-muertes', 'fallecidos-huaicos', 'vias', 'agua-cortes', 'camas-disponibles'];

test('con el día entero se leen los seis números: si no, lo de abajo no probaría nada', () => {
  const v = pinta(DIA);
  for (const [tema, cifra] of [['enfermedades', '800 casos'], ['enfermedades', '7 fallecidos'], ['huaicos', '90'], ['servicios', '15 cortes'], ['servicios', '15 tramos'], ['sanitario', '71 %']]) assert.ok(v[tema].includes(cifra), `${tema}: ${cifra}`);
  sinBasura(v, 'día entero');
});

test('un número que llega sin valor dice «s/d», nunca cero, y los demás temas quedan igual', () => {
  const entero = pinta(DIA), DE = { 'dengue-se': 'enfermedades', 'fallecidos-huaicos': 'huaicos', vias: 'servicios', 'agua-cortes': 'servicios', 'camas-disponibles': 'sanitario' };
  const QUE = { 'dengue-se': 'casos de dengue', 'fallecidos-huaicos': 'fallecidos', vias: 'tramos de vía', 'agua-cortes': 'cortes', 'camas-disponibles': '% camas ocupadas' };
  for (const [familia, tema] of Object.entries(DE)) {
    const v = pinta(cambia(familia, { valor: null, motivo: 'la tabla cambió de columnas' }));
    sinBasura(v, `${familia} sin valor`);
    assert.doesNotMatch(v[tema], new RegExp(`(^| )0 ${QUE[familia]}`), `${familia}: lo que falta se lee como cero`);
    assert.notEqual(v[tema], entero[tema], `${familia}: nada cambió en la pantalla`);
    for (const otro of Object.keys(entero).filter((t) => t !== tema)) assert.equal(v[otro], entero[otro], `${familia} cambió ${otro}`);
  }
});

test('campos que faltan o llegan con otra forma no botan la pantalla ni se leen como basura', () => {
  const RAROS = { 'sin fecha': { datosHasta: null }, 'sin nombre de semana': { nombre: '' }, 'sin total': { denominador: null }, 'total en cero': { denominador: 0 }, 'unidad nueva': { unidad: 'tn/día' }, 'sin serie': { serie: null },
    'serie vacía': { serie: { ...SERIE, valores: [] } }, 'serie con huecos': { serie: { ...SERIE, valores: [null, 90, null, 100, null, null, 100, 100, null, 150] } }, 'serie en cero': { serie: { ...SERIE, valores: Array(10).fill(0) } },
    'número enorme': { valor: 987654321 }, 'cero de verdad': { valor: 0 }, 'fecha de mañana': { datosHasta: '2027-01-09T12:00:00Z' }, 'atrasado': { estado: 'atrasado', datosHasta: '2026-11-01T12:00:00Z' }, 'anterior en cero': { anterior: { valor: 0, datosHasta: '2027-01-03T12:00:00Z' } } };
  for (const familia of NUMEROS) for (const [caso, mas] of Object.entries(RAROS)) {
    let v;
    assert.doesNotThrow(() => { v = pinta(cambia(familia, mas)); }, `${familia}, ${caso}`);
    sinBasura(v, `${familia}, ${caso}`);
    assert.equal(Object.keys(v).length, 5, `${familia}, ${caso}: faltan temas`);
  }
});

test('sin ninguna fuente, cinco temas que dicen que falta el dato, y ninguno en verde', () => {
  const v = pinta([]);
  sinBasura(v, 'vacío');
  for (const [id, dice] of Object.entries(v)) { assert.match(dice, /s\/d/, id); assert.doesNotMatch(dice, /Verde|Sin aviso|todo bien/i, id); }
});

test('si el reporte de fallecidos se atrasa, los 90 siguen a la vista con su fecha', () => {
  const v = pinta(cambia('fallecidos-huaicos', { estado: 'atrasado', datosHasta: '2027-01-01T18:00:00Z' }));
  assert.match(v.huaicos, /90 fallecidos, al menos/);
  assert.match(v.huaicos, /1 ene/);
});

test('una familia o un lugar que nadie conoce no tapa lo conocido', () => {
  const v = pinta([...DIA, pais('zzz-nueva', 'salud', 5), { ...pais('vias', 'transporte', 3), id: 'vias:99', ambito: { codigo: '99', nombre: 'Lugar nuevo', nivel: 'departamento' } }]);
  sinBasura(v, 'desconocidos');
  assert.ok(v.servicios.includes('15 tramos') && v.enfermedades.includes('800 casos'));
});
