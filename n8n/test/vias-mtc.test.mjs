// Propuesta n8n/vias-mtc: lo que no puede fallar en un flujo que se importa a mano desde un repositorio público.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const texto = readFileSync(new URL('../vias-mtc/enso-n8n-vias-mtc.json', import.meta.url), 'utf8');
const flujo = JSON.parse(texto);
const nodo = (nombre) => flujo.nodes.find((n) => n.name === nombre);
const haciaDe = (destino) => Object.entries(flujo.connections).filter(([, c]) => JSON.stringify(c).includes(`"${destino}"`)).map(([n]) => n);

test('vías del MTC: el flujo no trae claves ni correos', () => {
  assert.doesNotMatch(texto, /AIza[\w-]{20}|AQ\.[\w-]{20}|gh[pousr]_\w{20}|github_pat_\w+|sk-[\w-]{20}|Bearer [\w.-]{20}/);
  assert.doesNotMatch(texto, /[\w.+-]+@[\w-]+\.\w+/);
  const usadas = flujo.nodes.flatMap((n) => Object.values(n.credentials || {})).map((c) => `${c.name}|${c.id}`);
  assert.deepEqual([...new Set(usadas)].sort(), ['GitHub ENSO (n8n)|JFHwj9JHLMkHWCLT', 'Google Gemini(PaLM) Api account|']);
});

test('vías del MTC: se importa apagado, sin entradas abiertas a internet, y escribe solo en su rama de datos', () => {
  assert.equal(flujo.active, false);
  assert.deepEqual(flujo.nodes.filter((n) => /formTrigger|webhook|chatTrigger/i.test(n.type)).map((n) => n.name), []);
  const v = Object.fromEntries(nodo('Configuración').parameters.assignments.assignments.map((a) => [a.name, a.value]));
  assert.equal(v.api, 'https://api.github.com', 'a esa dirección se manda la credencial de GitHub');
  assert.deepEqual([v.repo, v.rama, v.archivo, v.historico, v.reportes], ['PillB/observatorio-enso-peru', 'data-vias-mtc', 'vias_mtc.csv', 'vias_mtc_historico.csv', 'vias_mtc_reportes.csv']);
  const escriben = flujo.nodes.filter((n) => n.type.endsWith('.httpRequest') && ['PUT', 'PATCH', 'DELETE', 'POST'].includes(n.parameters.method));
  assert.deepEqual(escriben.map((n) => `${n.parameters.method} ${n.parameters.url.split('/repos/')[1].replace(/\{\{.*?\}\}/g, '*')}`), ['POST */git/trees', 'POST */git/commits', 'PATCH */git/refs/heads/*']);
  assert.match(nodo('Pedir cambio de rama').parameters.jsCode, /force: false/, 'la rama nunca se fuerza');
});

test('vías del MTC: corre cada 3 horas de 7 a 22 de Lima', () => {
  assert.deepEqual(nodo('Cada 3 horas, de 7 a 22').parameters.rule.interval, [{ field: 'cronExpression', expression: '0 7-22/3 * * *' }]);
  assert.equal(flujo.settings.timezone, 'America/Lima');
});

test('vías del MTC: conexiones y referencias entre nodos existen', () => {
  const nombres = new Set(flujo.nodes.map((n) => n.name));
  const destinos = Object.values(flujo.connections).flatMap((c) => Object.values(c).flat(2)).map((d) => d.node);
  const citados = [...texto.matchAll(/\$\('([^']+)'\)/g)].map((m) => m[1]);
  assert.ok(destinos.length > 30 && citados.length > 5);
  assert.deepEqual([...Object.keys(flujo.connections), ...destinos, ...citados].filter((n) => !nombres.has(n)), []);
});

test('vías del MTC: entre dos pedidos al sitio del Estado siempre hay una pausa', () => {
  assert.deepEqual([haciaDe('Bajar Excel'), haciaDe('Página nocturna')], [['Pausa'], ['Pausa entre páginas']]);
  for (const p of ['Pausa', 'Pausa entre páginas']) assert.deepEqual([nodo(p).parameters.amount, nodo(p).parameters.unit], [2, 'seconds']);
});

// Tramos sintéticos con la forma de los reales.
const fila = (codigo, estado, sector = `Km ${codigo}`) => ({ codigo, estado, ruta: 'PE-1N', sector, km_inicio: '1' });

test('vías del MTC: un tramo repetido queda una vez y un reporte atrasado no reemplaza al último', () => {
  const limpiar = (e) => new Function('$', nodo('Limpiar (respaldo)').parameters.jsCode)(() => ({ first: () => ({ json: e }) }))[0].json;
  const vacio = { vias: [], historico: [] };
  const a = limpiar({ ...vacio, reportes: [{ reporte: '2026-12-25 dia', filas: [fila('1', 'restringido'), fila('1', 'interrumpido'), fila('2', 'normal', 'Km 1')] }] });
  assert.deepEqual(a.vias.map((f) => [f.codigo, f.estado, f.vigente]), [['1', 'interrumpido', 'si']]);
  const b = limpiar({ ...a, reportes: [{ reporte: '2026-12-24 noche', filas: [fila('1', 'restringido')] }] });
  assert.deepEqual(b.vias.map((f) => [f.estado, f.estado_desde, f.estado_anterior]), [['interrumpido', '2026-12-25 dia', 'restringido']]);
  assert.equal(b.historico.length, 2);
});

test('vías del MTC: un reporte sin tramos cierra los de antes y conserva su historia', () => {
  const limpiar = (e) => new Function('$', nodo('Limpiar (respaldo)').parameters.jsCode)(() => ({ first: () => ({ json: e }) }))[0].json;
  const a = limpiar({ vias: [], historico: [], reportes: [{ reporte: '2026-12-26 dia', filas: [fila('1', 'interrumpido')] }] });
  const b = limpiar({ ...a, reportes: [{ reporte: '2026-12-26 noche', filas: [] }] });
  assert.deepEqual([b.vias.map((f) => [f.codigo, f.vigente]), b.historico], [[['1', 'no']], a.historico]);
});
