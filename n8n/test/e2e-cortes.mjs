#!/usr/bin/env node
// Prueba de punta a punta del flujo de cortes de agua con n8n de verdad y Sunass, GitHub y modelo falsos.
//
//   node n8n/test/e2e-cortes.mjs <imagen de n8n, o ruta de bin/n8n> <carpeta de trabajo>
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { chmodSync, closeSync, mkdirSync, openSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { NOMBRE } from '../nombre.mjs';
import { servidorFalso } from './fake-cortes.mjs';

const [n8n, carpeta] = process.argv.slice(2);
const dir = resolve(carpeta);
mkdirSync(dir, { recursive: true });
chmodSync(dir, 0o777);
const { estado, servidor } = servidorFalso();
await new Promise((ok) => { servidor.listen(0, '127.0.0.1', ok); });
const local = `http://127.0.0.1:${servidor.address().port}`;
const enDocker = !n8n.startsWith('/');
const ENTORNO = { N8N_USER_FOLDER: enDocker ? '/w/n8n-home' : join(dir, 'n8n-home'), N8N_DIAGNOSTICS_ENABLED: 'false', NO_PROXY: '127.0.0.1,localhost', no_proxy: '127.0.0.1,localhost' };
const ruta = (f) => (enDocker ? `/w/${f}` : join(dir, f));

/** La salida va a un archivo: por una tubería, el JSON de n8n a veces llega cortado. Devuelve el código de salida. */
async function correr(salida, ...args) {
  const fd = openSync(join(dir, salida), 'w');
  const [cmd, previos] = enDocker
    ? ['docker', ['run', '--rm', '--network', 'host', '-u', 'root', '-v', `${dir}:/w`, ...Object.entries(ENTORNO).flatMap(([k, v]) => ['-e', `${k}=${v}`]), '--entrypoint', 'n8n', n8n]]
    : [process.execPath, [n8n]];
  const codigo = await new Promise((ok) => { spawn(cmd, [...previos, ...args], { env: { ...process.env, ...ENTORNO }, stdio: ['ignore', fd, fd] }).on('exit', ok); });
  closeSync(fd);
  return codigo;
}

writeFileSync(join(dir, 'credenciales.json'), JSON.stringify([
  { id: 'JFHwj9JHLMkHWCLT', name: 'GitHub ENSO (n8n)', type: 'githubApi', data: { server: local, user: 'prueba', accessToken: 'prueba' } },
  { id: 'PruebaGemini0001', name: 'Gemini de prueba', type: 'googlePalmApi', data: { host: local, apiKey: 'prueba' } },
]));
assert.equal(await correr('credenciales.log', 'import:credentials', `--input=${ruta('credenciales.json')}`), 0);

const exportado = readFileSync(new URL('../cortes-agua/enso-n8n-cortes-agua.json', import.meta.url), 'utf8');
/** El archivo que se importa, tal cual, salvo las direcciones, las fechas y el modelo de prueba. */
async function importar(usar_modelo) {
  const flujo = JSON.parse(exportado.replaceAll('https://aplicaciones.sunass.gob.pe', local));
  const valores = { api: local, desde: '2026-12-01', hasta: '2026-12-15', ...(usar_modelo ? { usar_modelo } : {}) };
  for (const a of flujo.nodes.find((n) => n.name === 'Configuración').parameters.assignments.assignments) a.value = valores[a.name] ?? a.value;
  flujo.nodes.find((n) => n.name === 'Gemini').credentials.googlePalmApi.id = 'PruebaGemini0001';
  writeFileSync(join(dir, 'flujo.json'), JSON.stringify(flujo));
  assert.equal(await correr('importar.log', 'import:workflow', `--input=${ruta('flujo.json')}`), 0);
}

let numero = 0;
async function corrida(nombre) {
  Object.assign(estado, { fichas: [], tiempos: [] });
  const antes = new Map(estado.archivos);
  const salida = `${++numero}-${nombre}.out`;
  await correr(salida, 'execute', '--id=EnsoCortesAgua01', '--rawOutput');
  const texto = readFileSync(join(dir, salida), 'utf8');
  const csv = String(estado.archivos.get('cortes_sunass.csv') ?? '');
  const guardado = estado.archivos.has('estado.json') ? JSON.parse(estado.archivos.get('estado.json')) : null;
  const igual = (f) => antes.get(f) === estado.archivos.get(f);
  console.log(`${nombre}: último estado ${guardado?.resultado}, pidió ${new Set(estado.fichas).size} fichas`);
  return { texto, csv, codigos: [...csv.matchAll(/^(\d{6}),/gm)].map((m) => m[1]).sort(), guardado, igual, pedidas: [...new Set(estado.fichas)].sort() };
}

const TODOS = estado.cortes.map((c) => c.codigo);
await importar();

estado.caidas.add('900003');
let r = await corrida('una-ficha-caida');
assert.equal(r.guardado?.resultado, 'parcial', r.texto.slice(-3000));
assert.deepEqual(r.guardado.sin_ficha.map((f) => f.codigo), ['900003']);
assert.deepEqual(r.codigos, TODOS.filter((c) => c !== '900003'));
assert.equal(String(estado.archivos.get('README.md')), 'nota', 'los demás archivos de la rama se conservan');

estado.caidas.clear();
r = await corrida('se-recupera');
assert.deepEqual([r.guardado.resultado, r.codigos, r.pedidas], ['completo', TODOS, ['900003']]);
assert.match(r.csv, /^900001,.*,pendiente,/m, 'sin modelo, la causa que no dice la ficha queda pendiente');

r = await corrida('sin-novedades');
assert.deepEqual([r.guardado.resultado, r.pedidas, r.igual('cortes_sunass.csv')], ['sin_novedades', [], true]);

estado.cortes[3].motivo = 'CAMBIO DE VALVULA';
r = await corrida('motivo-corregido');
assert.deepEqual([r.guardado.resultado, r.pedidas], ['completo', ['900004']]);
assert.match(r.csv, /^900004,.*Cambio de valvula/m);
assert.equal(estado.modelo.length, 0, 'con usar_modelo en «no», nada llega al modelo');

for (const c of estado.cortes) c.motivo = 'FUGA EN CONEXION';
estado.caidas = new Set(TODOS);
r = await corrida('todas-caidas');
assert.match(r.texto, /No se pudieron leer 10 de 10 fichas/);
assert.ok(r.igual('cortes_sunass.csv') && r.igual('estado.json'), 'no se publica nada');

estado.caidas.clear();
// Falle la escritura que falle, el CSV y su estado quedan como estaban: nunca uno nuevo con el otro viejo.
for (const [i, pedido] of ['POST git/trees', 'POST git/commits', 'PATCH git/refs/heads/data-cortes-agua'].entries()) {
  estado.rechaza = pedido;
  r = await corrida(`escritura-${i + 1}-falla`);
  assert.match(r.texto, /GitHub respondió 503 al (preparar|crear|publicar)/, pedido);
  assert.ok(r.igual('cortes_sunass.csv') && r.igual('estado.json'), pedido);
}
estado.rechaza = '';
const pausas = estado.tiempos.slice(1).map((t, i) => t - estado.tiempos[i]);
assert.ok(pausas.length === 9 && Math.min(...pausas) > 900, `la Sunass recibe una ficha por segundo: ${pausas}`);

estado.intruso = r.csv.replace(/^900010,.*\n/m, '');
assert.notEqual(estado.intruso, r.csv);
r = await corrida('otra-corrida-publica');
assert.match(r.texto, /GitHub respondió 422 al publicar/);
assert.ok(r.csv === estado.intruso && r.igual('estado.json'), 'queda lo que publicó la otra corrida');
estado.intruso = '';
for (const c of estado.cortes) c.motivo = 'OTROS';
await importar('si');
r = await corrida('con-modelo');
for (const quien of ['modelo', 'agente']) assert.match(r.csv, new RegExp(`^9000\\d\\d,.*Cambio de válvula.*,${quien},`, 'm'), quien);
assert.ok(estado.modelo.some((p) => p.includes('functionResponse')), 'el agente usó su herramienta');
assert.doesNotMatch(estado.modelo.join(''), /QUISPE|JUANA|@/, 'llegó un nombre o un correo al modelo');

// La ficha de un corte ya publicado falla justo cuando llega su duplicado: salen los dos, y la corrida siguiente los une.
estado.cortes.push({ ...estado.cortes[4], codigo: '900011' });
for (const i of [5, 6, 7, 8]) estado.cortes[i].motivo = 'CAMBIO DE VALVULA';
estado.caidas.add('900005');
r = await corrida('duplicado-con-ficha-caida');
assert.deepEqual([r.guardado.resultado, r.guardado.por_releer, r.codigos], ['parcial', ['900005'], [...TODOS, '900011']]);
r = await corrida('la-misma-ficha-falla-otra-vez');
assert.deepEqual([r.pedidas, r.guardado.resultado, r.guardado.fichas_pedidas, r.guardado.por_releer], [['900005', '900011'], 'parcial', 2, ['900005']], r.texto.slice(-2000));
estado.caidas.clear();
r = await corrida('duplicado-unido');
assert.deepEqual([r.pedidas, r.guardado.por_releer, r.codigos], [['900005', '900011'], [], [...TODOS, '900011'].filter((c) => c !== '900005')]);
assert.deepEqual([...estado.agentes].filter((a) => !a === NOMBRE), [], 'la Sunass sabe quién pregunta');
servidor.close();
console.log('OK: el flujo de cortes de agua se comporta como dice su nota');
