#!/usr/bin/env node
// Prueba de punta a punta del flujo de cortes de luz con n8n de verdad y Osinergmin y GitHub falsos.
//
//   node n8n/test/e2e-luz.mjs <imagen de n8n, o ruta de bin/n8n> <carpeta de trabajo>
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { chmodSync, closeSync, mkdirSync, openSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { servidorFalso } from './fake-luz.mjs';

const [n8n, carpeta] = process.argv.slice(2);
const dir = resolve(carpeta);
mkdirSync(dir, { recursive: true });
chmodSync(dir, 0o777);
const { estado, servidor } = servidorFalso();
await new Promise((ok) => { servidor.listen(0, '127.0.0.1', ok); });
const local = `http://127.0.0.1:${servidor.address().port}`;
const enDocker = !n8n.startsWith('/');
const ruta = (f) => (enDocker ? `/w/${f}` : join(dir, f));
const ENTORNO = { N8N_USER_FOLDER: ruta('n8n-home'), N8N_DIAGNOSTICS_ENABLED: 'false', NO_PROXY: '127.0.0.1,localhost', no_proxy: '127.0.0.1,localhost' };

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
]));
assert.equal(await correr('credenciales.out', 'import:credentials', `--input=${ruta('credenciales.json')}`), 0);
// El archivo que se importa, tal cual, salvo las dos direcciones.
const exportado = readFileSync(new URL('../cortes-luz/enso-n8n-cortes-luz.json', import.meta.url), 'utf8');
writeFileSync(join(dir, 'flujo.json'), exportado.replaceAll('https://gisem.osinergmin.gob.pe', local).replaceAll('https://api.github.com', local));
assert.equal(await correr('importar.out', 'import:workflow', `--input=${ruta('flujo.json')}`), 0);

let numero = 0;
async function corrida(nombre) {
  const antes = estado.archivos;
  const salida = `${++numero}-${nombre}.out`;
  await correr(salida, 'execute', '--id=EnsoCortesLuz001', '--rawOutput');
  const guardado = estado.archivos.has('estado.json') ? JSON.parse(estado.archivos.get('estado.json')) : null;
  console.log(`${nombre}: ${guardado?.resultado}, ${guardado?.total} cortes`);
  return { texto: readFileSync(join(dir, salida), 'utf8'), csv: estado.archivos.get('cortes_luz.csv') ?? '', guardado, intacta: antes === estado.archivos };
}
/** Tras un error, la rama tiene que quedar como estaba. */
async function falla(nombre, mensaje) {
  const r = await corrida(nombre);
  assert.match(r.texto, mensaje);
  assert.ok(r.intacta, `${nombre}: la rama cambió`);
}

const registros = [...new Set(estado.respuesta.d.map((f) => f.Reg_cod))].sort();
const enCsv = (csv) => [...csv.matchAll(/^(\d{8}),/gm)].map((m) => m[1]).sort();

let r = await corrida('crea-la-rama');
assert.deepEqual(enCsv(r.csv), registros, r.texto.slice(-3000));
assert.deepEqual([r.guardado.resultado, r.guardado.nuevos], ['completo', registros.length]);
assert.match(estado.archivos.get('README.md'), /una fila por corte/);
assert.deepEqual(JSON.parse(estado.pedidos[0]), { numRegistros: 30, pIDEmpresa: '000' });

const primero = r.csv;
r = await corrida('sin-novedades');
assert.deepEqual([r.guardado.resultado, r.guardado.csv_cambio, r.csv], ['sin_novedades', false, primero]);

const completa = estado.respuesta;
const abierto = completa.d.find((f) => f.Reg_cod === '20266264');
estado.respuesta = { d: completa.d.map((f) => (f === abierto ? { ...f, Fec_fin: f.Reg_fecha } : f)) };
for (const [i, pedido] of ['POST git/trees', 'POST git/commits', 'PATCH git/refs/heads/data-cortes-luz'].entries()) {
  estado.rechaza = pedido;
  await falla(`escritura-${i + 1}-falla`, /GitHub respondió 503 al (preparar|crear|publicar)/);
}
estado.rechaza = '';
r = await corrida('llega-la-hora-de-fin');
assert.deepEqual([r.guardado.nuevos, r.guardado.actualizados, enCsv(r.csv).length], [0, 1, registros.length]);

estado.respuesta = { d: [] };
await falla('respuesta-vacia', /no devolvió cortes/);
estado.respuesta = { d: completa.d.filter((f) => ['20266267', completa.d.at(-1).Reg_cod].includes(f.Reg_cod)) };
await falla('respuesta-incompleta', /respuesta parece incompleta/);

estado.respuesta = completa;
estado.intruso = primero;
r = await corrida('otra-corrida-publica');
assert.match(r.texto, /GitHub respondió 422 al publicar/);
assert.equal(r.csv, primero, 'queda lo que publicó la otra corrida');
servidor.close();
console.log('OK: el flujo de cortes de luz se comporta como dice su nota');
