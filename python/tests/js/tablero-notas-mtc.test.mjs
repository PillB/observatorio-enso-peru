import assert from 'node:assert/strict';
import test from 'node:test';
import { estadoFuentes } from '../../../public/assets/js/tablero/fuentes.js';
import { afuera } from '../../../public/assets/js/tablero/modelo1.js';
import { notasMtcDe } from '../../../public/assets/js/tablero/notas-mtc.js';
import { detalleDimension } from '../../../public/assets/js/tablero/pantalla1.js';

// Cierres y nota del MTC de la noche del 28 de diciembre de 2026.
const AHORA = Date.parse('2026-12-29T02:30:00Z');
const base = { dimension: 'transporte', unidad: 'tramo', fuente: 'mtc-tramos', denominador: null, valor: null, nivel: null, estado: 'vigente', motivo: null, anterior: null, enlace: null };
const tramo = (id, km, familia = 'tramo', entre = 'Atico - Ocoña') => ({ ...base, id: `${familia}:${id}`, ambito: { nivel: 'distrito', codigo: '040206', nombre: 'Ocoña (Arequipa)' }, datosHasta: '2026-12-26T05:00:00Z',
  nombre: `Panamericana Sur, km ${km}, ${familia === 'tramo' ? 'cerrada' : 'paso restringido'} por erosión de plataforma. Tramo: ${entre}` });
const PAIS = { ...base, id: 'vias:PE', fuente: 'mtc-vias', nombre: 'Vías nacionales interrumpidas', unidad: 'tramos afectados', ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, valor: 2, denominador: 124, datosHasta: '2026-12-28T17:00:00Z', enlace: 'https://x.pe/r' };
const TITULO = 'Comando FEN: MTC anuncia ruta alterna que conecta Lima y Arequipa tras huaicos que han afectado la Panamericana Sur';
const RESUMEN = 'El Gobierno dispuso el traslado de una estructura modular para recuperar la conectividad en el tramo Atico-Ocoña, que estará cerrada unos 15 días...';
const URL_NOTA = 'https://www.gob.pe/institucion/mtc/noticias/1492295-x';
const NOTA = { ...base, id: 'via-nota:1492295', fuente: 'mtc-notas', unidad: 'nota', nombre: `«${TITULO}»\n${RESUMEN}\nTramo: Atico - Ocoña`, ambito: { nivel: 'departamento', codigo: '04', nombre: 'Arequipa' }, datosHasta: '2026-12-27T05:00:00Z', enlace: URL_NOTA };
const HUECO = { ...NOTA, id: 'mtc-notas:PE', nombre: 'Lo que el MTC dice de los tramos cerrados', estado: 'sin_dato', motivo: 'no llegó', datosHasta: null, enlace: null };
const fuente = (id) => ({ id, clase: 'reporte', institucion: 'MTC', producto: id, url: 'https://x.pe/', maxAtrasoHoras: 9600, estado: 'ok', datosHasta: '2026-12-28T17:00:00Z', detalle: null });
const docs = (...indicadores) => ({ interno: null, prospectiva: null, externo: { generadoEn: '2026-12-29T02:22:00Z', fuentes: ['mtc-vias', 'mtc-tramos', 'mtc-notas'].map(fuente), indicadores } });
const CERRADOS = [PAIS, tramo(1, '764+000 a 764+100'), tramo(2, '780+050 a 780+100')];
const transporte = (d) => afuera(d, AHORA).find((f) => f.id === 'transporte');
const detalle = (d) => String(detalleDimension(transporte(d), AHORA, {}));

test('de una nota se leen el título, el resumen, el tramo, el día y el enlace; la más nueva primero', () => {
  const otra = { ...NOTA, id: 'via-nota:9', nombre: '«MTC: «hay paso»»\nEl ministro dijo «quince días». Habrá ruta\nTramo: A - B', datosHasta: '2026-12-28T05:00:00Z' };
  const [a, b] = notasMtcDe(docs(NOTA, HUECO, otra, { ...NOTA, id: 'via-nota:8', nombre: 'otra forma' }));
  assert.deepEqual([a.titulo, a.resumen, a.tramo], ['MTC: «hay paso»', 'El ministro dijo «quince días». Habrá ruta', 'A - B']);
  assert.deepEqual(b, { id: 'via-nota:1492295', titulo: TITULO, resumen: RESUMEN, tramo: 'Atico - Ocoña', lugar: NOTA.ambito, dia: '2026-12-27T05:00:00Z', enlace: URL_NOTA, aviso: '' });
  assert.deepEqual(notasMtcDe({ externo: null }), []);
});

test('en la página de vías va una vez por tramo, antes de los cierres, con su día y el del reporte', () => {
  const t = detalle(docs(...CERRADOS, NOTA));
  assert.equal(t.split('unos 15 días').length - 1, 1);
  assert.ok(t.includes(`${TITULO}<`) && t.includes('Sobre Atico y Ocoña, ayer'), t);
  assert.ok(t.includes('El reporte del 28 dic todavía da el tramo por cerrado') && t.includes('Confirme la ruta antes de salir.<'));
  assert.ok(t.indexOf('unos 15 días') < t.indexOf('764+000'));
});

test('si hoy no se pudo leer la lista, se dice junto a las guardadas', () => {
  assert.ok(detalle(docs(...CERRADOS, { ...NOTA, estado: 'atrasado', motivo: 'No se pudo leer la lista' })).includes('antes de salir. No se pudo leer la lista.'));
});

test('con muchas notas se ven las dos más nuevas y las demás van plegadas', () => {
  const varias = (n) => detalle(docs(...CERRADOS, ...Array.from({ length: n }, (_, k) => ({ ...NOTA, id: `via-nota:${k}`, nombre: `«Nota ${k}»\nx\nTramo: Atico - Ocoña` }))));
  assert.ok(!varias(2).includes('<details><summary>Ver'));
  assert.ok(varias(3).includes('Ver una nota más'));
  const cinco = varias(5), pliegue = cinco.indexOf('Ver otras 3 notas');
  assert.deepEqual([4, 3, 2, 1, 0].map((k) => cinco.indexOf(`Nota ${k}<`) < pliegue), [true, true, false, false, false]);
});

test('el reporte puede escribir el tramo con o sin tildes', () => {
  assert.ok(detalle(docs(PAIS, tramo(1, '1+000', 'tramo', 'San Gaban - Ollachea'), { ...NOTA, nombre: '«Ruta»\nx\nTramo: San Gabán - Ollachea' })).includes('Sobre San Gabán y Ollachea'));
});

test('no sale si el tramo ya tiene paso, si es de otro tramo o si solo llegó su hueco', () => {
  const abierto = [PAIS, tramo(1, '764+000', 'via-limitada'), tramo(3, '10+000', 'tramo', 'Olmos - Piura')];
  for (const d of [docs(...abierto, NOTA), docs(...CERRADOS, HUECO)]) assert.ok(!detalle(d).includes('Lo que dicen las notas') && detalle(d).includes('suelen salir en las '));
});

test('una nota no cambia la cifra, el color ni los huecos de «Transporte», y su fuente no dice que afecta algo', () => {
  const sin = transporte(docs(...CERRADOS));
  for (const d of [docs(...CERRADOS, NOTA), docs(...CERRADOS, HUECO)]) assert.deepEqual({ ...transporte(d), notas: [] }, sin);
  assert.deepEqual(estadoFuentes(docs(...CERRADOS, NOTA).externo, AHORA).find((f) => f.id === 'mtc-notas').afecta, []);
});
