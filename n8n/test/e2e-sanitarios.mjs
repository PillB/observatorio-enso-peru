#!/usr/bin/env node
// Prueba de punta a punta del flujo de datos sanitarios con n8n de verdad y el CDC, gob.pe y GitHub falsos.
//
//   node n8n/test/e2e-sanitarios.mjs <imagen de n8n, o ruta de bin/n8n> <carpeta de trabajo>
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { chmodSync, closeSync, mkdirSync, openSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { RAMA, salaFalsa, servidorFalso } from './fake-salud.mjs';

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
// El archivo que se importa, tal cual, salvo las direcciones.
const exportado = readFileSync(new URL('../datos-sanitarios/enso-n8n-datos-sanitarios.json', import.meta.url), 'utf8');
writeFileSync(join(dir, 'flujo.json'), exportado.replaceAll(/https:\/\/(app7\.dge|www)\.gob\.pe/g, local).replaceAll('https://api.github.com', local));
assert.equal(await correr('importar.out', 'import:workflow', `--input=${ruta('flujo.json')}`), 0);

let numero = 0;
async function corrida(nombre) {
  const antes = estado.archivos;
  const salida = `${++numero}-${nombre}.out`;
  await correr(salida, 'execute', '--id=EnsoSanitarios01', '--rawOutput');
  const guardado = estado.archivos.has('estado.json') ? JSON.parse(estado.archivos.get('estado.json')) : null;
  console.log(`${nombre}: ${guardado?.resultado}, CDC ${guardado?.cdc?.resultado}`);
  return { texto: readFileSync(join(dir, salida), 'utf8'), guardado, archivos: estado.archivos, intacta: antes === estado.archivos };
}
const filasDe = (r, archivo) => (r.archivos.get(archivo) ?? '').trim().split('\n').length - 1;

let r = await corrida('crea-la-rama');
assert.equal(r.guardado?.resultado, 'completo', r.texto.slice(-3000));
assert.match(r.archivos.get('cdc_departamento.csv'), /^dengue,TUMBES,2353,2819,5172,,,,19,2026-12-28,.*,24,fallecidos_atribuidos;fallecidos_en_investigacion$/m);
assert.equal(filasDe(r, 'cdc_departamento.csv'), 6);
assert.deepEqual([r.guardado.cdc.cobertura.sin_archivo, r.guardado.cdc.cobertura.rechazado], [0, 0]);
assert.deepEqual(Object.keys(r.guardado.incidentes.fuentes), ['Contraloría', 'SUSALUD']);
assert.ok(filasDe(r, 'incidentes_candidatos.csv') > 0);
assert.match(r.archivos.get('README.md'), /Rama solo de datos/);
const { pedidos } = estado.sala;
const primera = r.archivos;

r = await corrida('mismo-corte');
assert.deepEqual([r.guardado.resultado, estado.sala.pedidos], ['sin_novedades', pedidos], 'no se vuelve a recorrer la sala');
assert.equal(r.archivos.get('cdc_provincia_semana.csv'), primera.get('cdc_provincia_semana.csv'));

estado.sala = salaFalsa();
for (const e of ['dengue', 'leptospirosis']) estado.sala.datos[e].corte = '2026-12-29';
estado.rechaza = `PATCH git/refs/heads/${RAMA}`;
r = await corrida('publicar-falla');
assert.match(r.texto, /GitHub respondió 503 al publicar/);
assert.ok(r.intacta);
estado.rechaza = '';
r = await corrida('corte-nuevo');
assert.deepEqual([r.guardado.cdc.corte.dengue, filasDe(r, 'cdc_departamento.csv'), filasDe(r, 'cdc_departamento_historico.csv')], ['2026-12-29', 6, 12]);

estado.sala = salaFalsa();
for (const e of ['dengue', 'leptospirosis']) estado.sala.datos[e].corte = '2026-12-30';
estado.sala.datos.dengue.lugares['Perú'].values['tab-tbl_dis'].x.tag.attribs.data['Casos**'][0] += 1;
const vigente = r.archivos.get('cdc_distrito.csv');
r = await corrida('la-sala-no-cuadra');
assert.match(r.texto, /Falta: CDC: .*sus provincias no suman/);
assert.deepEqual([r.guardado.cdc.resultado, r.guardado.cdc.corte.dengue, r.archivos.get('cdc_distrito.csv')], ['error', '2026-12-29', vigente]);
servidor.close();
console.log('OK: el flujo de datos sanitarios se comporta como dice su nota');
