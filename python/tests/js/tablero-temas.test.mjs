// Las páginas públicas de los seis temas: qué dicen con dato, sin dato y con una fuente caída.
import assert from 'node:assert/strict';
import test from 'node:test';
import { pagina, TEMAS } from '../../../public/assets/js/tablero/publico/temas.js';
import { SUBPESTANAS } from '../../../public/assets/js/tablero/subpestanas.js';
import { FUENTES } from '../../../functions/_lib/tablero-publico.js';

const AHORA = Date.parse('2026-12-28T18:00:00Z');
const ficha = (id, mas = {}) => ({ id, clase: 'reporte', institucion: `Institución de ${id}`, producto: 'Producto', url: 'https://x.pe/', maxAtrasoHoras: 9600, estado: 'ok', datosHasta: '2026-12-28T17:00:00Z', ...mas });
const nota = { id: 'medicina-falta:1', dimension: 'salud', nombre: 'Hospital sin sueros', valor: null, unidad: 'nota', denominador: null, nivel: null, ambito: { nivel: 'departamento', codigo: '20', nombre: 'Piura' }, fuente: 'contraloria-faltantes', datosHasta: '2026-12-27T17:00:00Z', estado: 'vigente', motivo: null, anterior: null, enlace: 'https://www.gob.pe/nota-1' };
const doc = (fuentes, indicadores = [], demo = false) => ({ schema: 'tablero-externo/1', demo, generadoEn: '2026-12-28T17:30:00Z', corte: '2026-12-28T17:00:00Z', fuentes, indicadores });
const TODAS = [...FUENTES].map((id) => ficha(id));
const dice = (id, d) => pagina(id, d, AHORA, { pestana: 'resumen', geo: {} }).toString();

test('cada tema tiene su línea en el menú y sus fuentes en la lista pública; ninguna fuente pública queda sin página', () => {
  const con = SUBPESTANAS.filter((s) => s.estilo === 'temas.css').map((s) => s.id);
  assert.deepEqual(con, Object.keys(TEMAS));
  const propia = { 'minsa-camas-dengue': 'camas', 'essalud-camas': 'camas', 'clinicas-camas': 'camas' }; // tienen una pantalla suya, no una ficha de temas.js
  for (const [f, id] of Object.entries(propia)) assert.ok(FUENTES.has(f) && SUBPESTANAS.some((s) => s.id === id), f);
  for (const f of [...FUENTES].filter((x) => !(x in propia))) assert.equal(Object.values(TEMAS).filter((t) => t.fuentes.test(f)).length, 1, f);
});

test('la página dice hasta cuándo son los datos', () => {
  const x = dice('medicinas', doc(TODAS, [nota]));
  assert.match(x, /Hospital sin sueros/);
  assert.match(x, /De cuándo son los datos[\s\S]*Institución de contraloria-faltantes[\s\S]*Datos hasta: <time[^>]*datetime="2026-12-28T17:00:00Z"/);
  assert.doesNotMatch(x, /Institución de (?:mtc|sunass)/, 'solo las fuentes de su tema');
});

test('sin documento o sin las fuentes del tema dice «sin dato», no una página vacía ni «todo bien»', () => {
  for (const d of [null, doc([ficha('mtc-vias')])]) assert.match(dice('agua', d), /Sin dato: no llegó/);
});

test('una fuente que no respondió se dice en la página de su tema', () => {
  assert.match(dice('combustible', doc([ficha('minem-emergencias', { estado: 'error', datosHasta: null })])), /No respondió[\s\S]*Sin fecha/);
});

test('si el robot se detiene, a los tres días ninguna fuente sigue «Al día», aunque el documento diga que lo estaba', () => {
  const plazo = { maxAtrasoHoras: 24, leidoEn: '2026-12-28T17:30:00Z' };
  // 9600 horas es el plazo de verdad de las fuentes que listan hechos.
  const d = doc([ficha('sunass-cortes', plazo), ficha('sunass-detalle', { ...plazo, maxAtrasoHoras: 9600, datosHasta: null })]);
  const estados = (ahora, x = d) => [...pagina('agua', x, ahora, { pestana: 'resumen', geo: {} }).toString().split('De cuándo son los datos')[1].matchAll(/<li><span[^>]*>([^<]*)/g)].map((m) => m[1].trim());
  assert.deepEqual(estados(AHORA), ['Al día', 'Al día']);
  assert.deepEqual(estados(AHORA + 3 * 864e5), ['Atrasado', 'Atrasado']);
  assert.deepEqual(estados(Date.parse('2026-12-29T17:15:00Z')), ['Atrasado', 'Al día'], 'el documento aún no cumple 24 horas');
  assert.deepEqual(estados(Date.parse('2026-12-29T17:30:01Z')), ['Atrasado', 'Atrasado']);
  assert.deepEqual(estados(AHORA, doc([ficha('sunass-detalle', { maxAtrasoHoras: 24, datosHasta: null, leidoEn: '2026-12-27T17:00:00Z' })])), ['Atrasado'], 'sin fecha del dato cuenta cuándo se leyó');
  assert.deepEqual(estados(AHORA, doc([ficha('sunass-detalle', { datosHasta: null, leidoEn: null })])), ['Sin fecha']);
});

test('un documento de ejemplo se rotula; uno real no', () => {
  assert.match(dice('vias', doc(TODAS, [], true)), /Datos de ejemplo/);
  assert.doesNotMatch(dice('vias', doc(TODAS)), /Datos de ejemplo/);
});

test('en agua se dice que el retorno es el que anuncia la empresa', () => {
  assert.match(dice('agua', doc(TODAS)), /retorno es el que anuncia la empresa/);
});
