// Propuesta n8n/cortes-agua: lo que no puede fallar en un flujo que se importa a mano desde un repositorio público.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const texto = readFileSync(new URL('../cortes-agua/enso-n8n-cortes-agua.json', import.meta.url), 'utf8');
const flujo = JSON.parse(texto);
const nodo = (nombre) => flujo.nodes.find((n) => n.name === nombre);

test('cortes de agua: el flujo no trae claves ni correos', () => {
  assert.doesNotMatch(texto, /AIza[\w-]{20}|AQ\.[\w-]{20}|gh[pousr]_\w{20}|github_pat_\w+|sk-[\w-]{20}|Bearer [\w.-]{20}/);
  assert.doesNotMatch(texto, /[\w.+-]+@[\w-]+\.\w+/);
  const usadas = flujo.nodes.flatMap((n) => Object.values(n.credentials || {})).map((c) => `${c.name}|${c.id}`);
  assert.deepEqual([...new Set(usadas)].sort(), ['GitHub ENSO (n8n)|JFHwj9JHLMkHWCLT', 'Google Gemini(PaLM) Api account|']);
});

test('cortes de agua: se importa apagado, sin formulario abierto a internet, y escribe solo en su rama de datos', () => {
  assert.equal(flujo.active, false);
  const abiertos = flujo.nodes.filter((n) => /formTrigger|webhook|chatTrigger/i.test(n.type) && !n.disabled);
  assert.deepEqual(abiertos.map((n) => n.name), []);
  const valores = Object.fromEntries(nodo('Configuración').parameters.assignments.assignments.map((a) => [a.name, a.value]));
  assert.equal(valores.api, 'https://api.github.com', 'a esa dirección se manda la credencial de GitHub');
  assert.deepEqual([valores.repo, valores.rama, valores.archivo], ['PillB/observatorio-enso-peru', 'data-cortes-agua', 'cortes_sunass.csv']);
  const escriben = flujo.nodes.filter((n) => n.type.endsWith('.httpRequest') && ['PUT', 'PATCH', 'DELETE'].includes(n.parameters.method));
  assert.deepEqual(escriben.map((n) => n.name), ['Publicar en GitHub']);
});

test('cortes de agua: conexiones y referencias entre nodos existen', () => {
  const nombres = new Set(flujo.nodes.map((n) => n.name));
  const destinos = Object.values(flujo.connections).flatMap((c) => Object.values(c).flat(2)).map((d) => d.node);
  const citados = [...texto.matchAll(/\$\('([^']+)'\)/g)].map((m) => m[1]);
  assert.ok(destinos.length > 30 && citados.length > 5);
  assert.deepEqual([...Object.keys(flujo.connections), ...destinos, ...citados].filter((n) => !nombres.has(n)), []);
});

test('cortes de agua: la Sunass recibe una ficha por segundo', () => {
  assert.deepEqual(nodo('Bajar ficha').parameters.options.batching.batch, { batchSize: 1, batchInterval: 1000 });
  assert.deepEqual([nodo('Pausa').parameters.amount, nodo('Pausa').parameters.unit], [1, 'seconds']);
  const antes = Object.entries(flujo.connections).filter(([, c]) => JSON.stringify(c).includes('"Bajar ficha"')).map(([n]) => n);
  assert.deepEqual(antes, ['Pausa'], 'nada llega a la descarga sin pasar por la pausa');
});

// Cortes sintéticos con la forma de los reales.
const corte = (codigo, cambia = {}) => ({ codigo, distrito: 'Cajamarca', inicio: '2026-12-02 09:00', retorno_previsto: '2026-12-02 16:00',
  tipo: 'imprevista', conexiones: '100', empresa: 'EPS', estado_registro: 'completo', _lugar: 'JR ALFONSO UGARTE', ...cambia });

test('cortes de agua: un corte repetido queda una vez y dos lugares distintos no se juntan', () => {
  const quitar = (e) => new Function('$', nodo('Quitar duplicados (respaldo)').parameters.jsCode)(() => ({ first: () => ({ json: e }) }))[0].json;
  const quedan = (previas, leidas, anulados = []) => quitar({ previas, leidas, anulados }).filas.map((f) => f.codigo);
  assert.deepEqual(quedan([corte('1')], [corte('1')]), ['1']);
  assert.deepEqual(quedan([], [corte('1'), corte('2')]), ['2']);
  assert.deepEqual(quedan([], [corte('1'), corte('2', { _lugar: 'RESERVORIO TIWINZA' })]), ['2', '1']);
  assert.deepEqual(quedan([corte('1')], [], ['1']), []);
});
