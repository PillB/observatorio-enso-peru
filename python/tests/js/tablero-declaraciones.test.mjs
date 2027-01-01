import assert from 'node:assert/strict';
import test from 'node:test';
import { declaracionesDe } from '../../../public/assets/js/tablero/declaraciones.js';
import { botonDichos, detalleDichos } from '../../../public/assets/js/tablero/declaraciones-vista.js';
import { afuera } from '../../../public/assets/js/tablero/modelo1.js';

const AHORA = Date.parse('2026-12-29T01:05:00Z');
const TITULAR = 'Arequipa: 47 huaicos afectan 62 kilómetros de la Panamericana Sur y ministro Arnillas piden no viajar';
const AREQUIPA = { nivel: 'departamento', codigo: '04', nombre: 'Arequipa' };
const fila = (id, hora, mas = {}) => ({ id, dimension: 'impacto', nombre: `«${TITULAR}» (Diario Correo). Autoridad: Ministro Arnillas`, unidad: 'cifras', fuente: 'declaraciones', ambito: AREQUIPA,
  valor: null, denominador: null, nivel: null, datosHasta: hora, estado: 'vigente', motivo: null, anterior: null, enlace: 'https://medio.pe/1', ...mas });
const docs = (...indicadores) => ({ interno: null, prospectiva: null, externo: { generadoEn: '2026-12-29T01:00:00Z', indicadores,
  fuentes: [{ id: 'declaraciones', clase: 'reporte', institucion: 'Prensa peruana', producto: 'x', url: 'https://x.pe/', maxAtrasoHoras: 72 }] } });
const UNA = fila('declaracion:a', '2026-12-28T20:00:00Z');

test('de una declaración salen quién, el titular, el medio, el lugar, la hora y el enlace', () => {
  assert.deepEqual(declaracionesDe(docs(UNA), AHORA), [{ id: 'declaracion:a', quien: 'Ministro Arnillas', titular: TITULAR, medio: 'Diario Correo', tema: 'cifras', lugar: AREQUIPA, hora: '2026-12-28T20:00:00Z', enlace: 'https://medio.pe/1' }]);
  const raro = fila('declaracion:b', '2026-12-28T20:00:00Z', { nombre: '«Ministro: «cerrada 15 días» (Ocoña)» (Medio (sur)). Autoridad: MTC' });
  assert.deepEqual(declaracionesDe(docs(raro), AHORA).map((d) => [d.quien, d.titular, d.medio]), [['MTC', 'Ministro: «cerrada 15 días» (Ocoña)', 'Medio (sur)']]);
});

test('van las de tres días, la más nueva primero; con el robot callado un día, ninguna', () => {
  const doc = docs(fila('declaracion:vieja', '2026-12-26T01:04:00Z'), UNA, fila('declaracion:nueva', '2026-12-28T23:00:00Z'), fila('declaracion:tarde', '2026-12-28T23:30:00Z', { estado: 'atrasado' }));
  assert.deepEqual(declaracionesDe(doc, AHORA).map((d) => d.id), ['declaracion:nueva', 'declaracion:a']);
  assert.deepEqual(declaracionesDe(doc, AHORA + 24 * 3600e3), []);
  assert.deepEqual(declaracionesDe({ externo: null }, AHORA), []);
});

test('las de vías y evacuaciones no salen: ahí la regla no se ha medido', () => {
  const de = (unidad) => declaracionesDe(docs({ ...UNA, unidad }), AHORA).length;
  assert.deepEqual(['cifras', 'emergencia', 'vias', 'evacuacion'].map(de), [1, 1, 0, 0]);
});

test('lo que dijo una autoridad, o su hueco, no cambia ninguna fila de «Afuera»', () => {
  const hueco = fila('declaraciones:PE', null, { estado: 'sin_dato', motivo: 'no llegó' });
  assert.deepEqual(afuera(docs(UNA, hueco, { ...UNA, id: 'declaracion:v', dimension: 'transporte' }), AHORA), afuera(docs(), AHORA));
});

test('al abrirlas se lee quién, dónde, el medio y a qué hora, y antes que nada que no están comprobadas', () => {
  const sale = String(detalleDichos(declaracionesDe(docs(UNA, fila('declaracion:p', '2026-12-28T18:00:00Z', { ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, enlace: 'javascript:alert(1)' })), AHORA), AHORA));
  const lee = sale.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
  assert.ok(lee.indexOf('No cambian ninguna cifra') < lee.indexOf('Ministro Arnillas'));
  assert.match(lee, /Ministro Arnillas Arequipa « ?Arequipa: 47 huaicos[^]*Diario Correo, /);
  assert.match(sale, /datetime="2026-12-28T20:00:00Z"/);
  assert.doesNotMatch(sale, /javascript:|>Perú</);
  assert.match(String(botonDichos(declaracionesDe(docs(UNA), AHORA))), /data-dichos/);
  assert.equal(String(botonDichos([])), '', 'sin ninguna, no hay botón');
});
