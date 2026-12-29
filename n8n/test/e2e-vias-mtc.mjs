#!/usr/bin/env node
// Prueba de punta a punta de n8n/vias-mtc/enso-n8n-vias-mtc.json, tal como se importa, en un n8n de verdad. El MTC, el
// modelo y GitHub son falsos (fake-vias-mtc.mjs): no se publica nada ni sale ningún pedido.
//
//   node n8n/test/e2e-vias-mtc.mjs <carpeta de trabajo> <comando de n8n...>
//   node n8n/test/e2e-vias-mtc.mjs /tmp/vias node /ruta/a/bin/n8n
//
// Con Docker: n8n/test/e2e-vias-mtc.sh <imagen> <carpeta de trabajo>
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { closeSync, mkdirSync, openSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { levantar } from './fake-vias-mtc.mjs';

const [carpeta, ...comando] = process.argv.slice(2);
const salida = resolve(carpeta);
mkdirSync(salida, { recursive: true });
const { mundo, servidor, local } = await levantar();
const { github } = mundo;
const env = { ...process.env, N8N_USER_FOLDER: join(salida, 'n8n'), N8N_DIAGNOSTICS_ENABLED: 'false', NO_PROXY: '127.0.0.1,localhost', no_proxy: '127.0.0.1,localhost' };

/** Corre n8n y deja su salida en un archivo: por una tubería el JSON grande a veces llega cortado. */
function n8n(archivo, ...args) {
  const fd = openSync(join(salida, archivo), 'w');
  return new Promise((ok) => { spawn(comando[0], [...comando.slice(1), ...args], { env, stdio: ['ignore', fd, fd] }).on('exit', (codigo) => { closeSync(fd); ok(codigo); }); });
}

// Lo único que cambia del archivo que se importa: a dónde apuntan los pedidos, la fecha y el turno.
const original = readFileSync(new URL('../vias-mtc/enso-n8n-vias-mtc.json', import.meta.url), 'utf8');
function preparado(hoy, turno) {
  const f = JSON.parse(original.replaceAll('https://www.gob.pe/institucion/mtc/informes-publicaciones', `${local}/mtc/pagina`));
  const valores = { hoy, turno, api: local };
  for (const a of f.nodes.find((n) => n.name === 'Configuración').parameters.assignments.assignments) a.value = valores[a.name] ?? a.value;
  f.nodes.find((n) => n.name === 'Bajar Excel').parameters.url = `={{ $json.url.replace('https://cdn.www.gob.pe/uploads/document/file/1', '${local}/mtc/archivo') }}`;
  for (const n of f.nodes.filter((x) => x.credentials?.googlePalmApi)) n.credentials.googlePalmApi.id = 'PruebaGemini0001';
  return f;
}

const TABLAS = ['vias_mtc.csv', 'vias_mtc_historico.csv', 'vias_mtc_reportes.csv'];
/** CSV sencillo: alcanza porque las celdas sintéticas no llevan comillas dobles. */
function filas(texto = '') {
  const [titulos, ...resto] = texto.trim().split('\n').map((l) => [...l.matchAll(/(?:^|,)(?:"([^"]*)"|([^,]*))/g)].map((m) => m[1] ?? m[2]));
  return resto.map((f) => Object.fromEntries(titulos.map((t, i) => [t, f[i]])));
}
const tablas = (ref) => TABLAS.map((t) => filas(github.archivos(ref)[t]));

let paso = 0;
async function corrida(nombre, hoy, turno) {
  Object.assign(mundo, { pedidosMtc: [] });
  const base = `${paso += 1}-${nombre}`;
  writeFileSync(join(salida, 'flujo.json'), JSON.stringify(preparado(hoy, turno)));
  assert.equal(await n8n(`${base}.import.log`, 'import:workflow', `--input=${join(salida, 'flujo.json')}`), 0, 'n8n no aceptó el flujo');
  await n8n(`${base}.out`, 'execute', '--id=FenViasMtc000001', '--rawOutput');
  const texto = readFileSync(join(salida, `${base}.out`), 'utf8');
  const bruto = texto.slice(texto.search(/^\{/m), texto.lastIndexOf('}') + 1);
  let datos; try { datos = JSON.parse(bruto).data.resultData; } catch { throw new Error(`n8n no devolvió la corrida: ${texto.slice(0, 3000)}`); }
  const r = { error: datos.error?.message, resumen: datos.runData.Resumen?.[0].data?.main[0][0].json, commits: github.historia().length - 1 };
  console.log(`== ${nombre}: ${r.error ?? r.resumen.resultado}${r.resumen?.reglas ? ` · limpió: ${r.resumen.reglas}` : ''}`);
  return r;
}

writeFileSync(join(salida, 'cred.json'), JSON.stringify([
  { id: 'JFHwj9JHLMkHWCLT', name: 'GitHub ENSO (n8n)', type: 'githubApi', data: { server: local, user: 'prueba', accessToken: 'prueba' } },
  { id: 'PruebaGemini0001', name: 'Gemini de prueba', type: 'googlePalmApi', data: { host: local, apiKey: 'prueba' } }]));
assert.equal(await n8n('credenciales.log', 'import:credentials', `--input=${join(salida, 'cred.json')}`), 0);

const cerrada = ['VIALES-000001', 'INTERRUMPIDO', 'Quebrada Km 1+000', 'Continúa la limpieza, se pasa por un carril.'];
const lenta = ['VIALES-000002', 'RESTRINGIDO', 'Puente Km 9+000', 'Continúa la limpieza, se pasa por un carril.'];
mundo.reportes = { '2026-12-25 noche': [cerrada], '2026-12-26 dia': [cerrada, lenta] };

let r = await corrida('primera-carga', '2026-12-26', 'dia');
assert.equal(r.error, undefined);
assert.equal(r.commits, 1, 'las tres tablas van en un solo commit');
let [vias, historico, reportes] = tablas();
assert.deepEqual(vias.map((v) => [v.codigo, v.vigente, v.estado, v.ubigeo.slice(0, 4), v.km_inicio]), [['VIALES-000001', 'si', 'interrumpido', '1507', '1'], ['VIALES-000002', 'si', 'restringido', '1507', '9']]);
assert.deepEqual(vias.map((v) => [v.paso_texto, v.paso_origen, v.revisar]), [['parcial', 'agente', 'si'], ['libre', 'modelo', 'no']], 'el agente revisó solo la contradicción');
assert.equal(historico.length, 3);
assert.deepEqual(reportes.map((x) => [x.reporte, x.interrumpidos, x.restringidos]), [['2026-12-25 noche', '1', '0'], ['2026-12-26 dia', '1', '1']]);
assert.ok(vias.every((v) => v.fuente === reportes.at(-1).fuente));

r = await corrida('al-dia-de-dia', '2026-12-26', 'dia');
assert.match(r.resumen.resultado, /^Ya estaban/);
assert.deepEqual(mundo.pedidosMtc, [], 'al día no se pide nada al MTC');

mundo.reportes['2026-12-26 noche'] = [];
r = await corrida('de-noche-llega-un-reporte-sin-tramos', '2026-12-26', 'noche');
assert.equal(r.error, undefined);
assert.equal(mundo.pedidosMtc.length, 3, 'las dos páginas y el Excel de la noche');
[vias, historico, reportes] = tablas();
assert.deepEqual(vias.map((v) => [v.vigente, v.ultimo_reporte]), [['no', '2026-12-26 dia'], ['no', '2026-12-26 dia']], 'cero tramos cierra los de antes');
assert.equal(historico.length, 3, 'su historia se conserva');
assert.deepEqual(Object.values(reportes.at(-1)).filter((_, i) => i !== 1), ['2026-12-26 noche', '0', '0']);

r = await corrida('de-noche-otra-vez', '2026-12-26', 'noche');
assert.match(r.resumen.resultado, /^Ya estaban/);
assert.deepEqual(mundo.pedidosMtc, [], 'con el de la noche leído no se baja nada');

// Una sola fila de diferencia, pero decide si hay algún cierre: el reporte se rechaza entero.
mundo.reportes['2026-12-27 dia'] = Object.assign([['VIALES-000001', 'NORMAL', 'Quebrada Km 1+000', 'Se reabrió la vía.']], { totales: [1, 0] });
const sinCambio = github.archivos();
r = await corrida('la-lista-contradice-al-resumen', '2026-12-27', 'dia');
assert.match(r.error, /Ningún reporte se pudo leer.*no coinciden con el resumen/);
assert.deepEqual(github.archivos(), sinCambio);

mundo.reportes['2026-12-27 dia'] = [lenta];
const antes = github.archivos();
github.antes = (metodo) => (metodo === 'PATCH' ? [502, { message: 'caído' }] : null);
r = await corrida('github-falla-al-publicar', '2026-12-27', 'dia');
assert.match(r.error, /respondió 502 en «Mover rama»: caído\. No se publicó nada/);
assert.deepEqual(github.archivos(), antes, 'no quedó ninguna tabla a medias');

let otra = false;
github.antes = (metodo) => { if (metodo === 'PATCH' && !otra) { otra = true; github.empujar({ 'README.md': 'otra corrida publicó antes' }); } return null; };
r = await corrida('otra-corrida-publica-antes', '2026-12-27', 'dia');
assert.match(r.error, /respondió 422 en «Mover rama»: la rama cambió mientras tanto/);
assert.deepEqual(github.archivos(), { ...antes, 'README.md': 'otra corrida publicó antes' }, 'no pisa lo de la otra');
r = await corrida('la-siguiente-relee-y-publica', '2026-12-27', 'dia');
assert.equal(r.error, undefined);
assert.equal(github.archivos()['README.md'], 'otra corrida publicó antes');
assert.deepEqual(tablas()[0].filter((v) => v.vigente === 'si').map((v) => [v.codigo, v.ultimo_reporte]), [['VIALES-000002', '2026-12-27 dia']]);

// Lo que pudo ver un lector en cualquier momento: en cada commit las tres tablas hablan del mismo último reporte.
for (const { sha, message } of github.historia().filter((c) => github.archivos(c.sha)[TABLAS[0]])) {
  const [v, h, m] = tablas(sha);
  const leidos = m.map((x) => x.reporte);
  assert.ok(h.every((x) => leidos.includes(x.reporte)), `${message}: el histórico trae un reporte sin registrar`);
  assert.ok(v.filter((x) => x.vigente === 'si').every((x) => x.ultimo_reporte === leidos.at(-1)), `${message}: las vías no son del último reporte`);
}
const fuera = mundo.alModelo.join('') + Object.values(github.archivos()).join('');
assert.ok(mundo.alModelo.length > 0 && !/Juana|@example|999 888/.test(fuera), 'salió un dato del personal');
servidor.close();
console.log('OK: el flujo de vías lee, limpia y publica como se espera');
