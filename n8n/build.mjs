#!/usr/bin/env node
// Construye los flujos de n8n (dist/*.json) a partir del código probado en
// lib/ y nodes/ y del registro de fuentes. Los nodos Code no se editan en la
// interfaz de n8n: se cambia el código aquí, se vuelve a construir y se
// vuelve a importar.
//
//   node n8n/build.mjs          # escribe dist/, con versiones.txt (la versión de cada flujo), y las propuestas
//   node n8n/build.mjs --check  # falla si dist/ no está al día

import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { cortesAgua } from './cortes-agua.mjs';
import { cortesLuz } from './cortes-luz.mjs';
import { datosSanitarios } from './datos-sanitarios.mjs';
import { probarFuentes } from './probar-fuentes.mjs';
import { tormentasRespaldo } from './tormentas-respaldo.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = join(HERE, '..');
const read = (p) => readFileSync(join(HERE, p), 'utf8');

/** Lo que el sitio y n8n tienen que decir igual se escribe una vez, en functions/_lib/. */
const SHARED = { 'correo-corto': '../functions/_lib/correo-corto.js' };

/** Código de una biblioteca sin la línea de exportación para Node (ni las palabras «export» de las del sitio). */
export function libSource(name) {
  const src = SHARED[name] ? read(SHARED[name]).replace(/^export (?=function|const)/gm, '') : read(`lib/${name}.js`);
  const cut = src.indexOf('// @export');
  return (cut >= 0 ? src.slice(0, cut) : src).trimEnd() + '\n';
}

const NODE_LIBS = {
  'fuentes': ['robots'],
  'analizar': ['classify', 'robots'],
  'segunda': ['classify', 'enfen', 'robots'],
  'informe': ['relay'],
  'preparar': ['hash', 'classify', 'relay'],
  'arbol': [],
  'commit': [],
  'rama': [],
  'resumen': [],
  'vigilante': [],
  'extraer-pedido': [],
  'extraer-respuesta': [],
  'boletin': ['boletin'],
  'boletin-guardar': ['boletin'],
  'boletin-repartir': [],
  'boletin-avisar': [],
  'boletin-confirmar': ['boletin', 'correo-corto'],
};

/** Código final de un nodo Code: bibliotecas + cuerpo, con los marcadores reemplazados. */
export function nodeCode(name, vars = {}) {
  let body = read(`nodes/${name}.js`);
  for (const [k, v] of Object.entries(vars)) body = body.split(`__${k}__`).join(v);
  const missing = body.match(/__[A-Z_]+__/);
  if (missing) throw new Error(`nodes/${name}.js: falta el valor de ${missing[0]}`);
  const libs = NODE_LIBS[name].map(libSource).join('\n');
  const head = `// Generado por n8n/build.mjs desde n8n/nodes/${name}.js${libs ? ' y n8n/lib/' : ''}. No editar en n8n.\n`;
  return head + (libs ? `${libs}\n// ---- nodo ----\n` : '') + body;
}

const registryText = readFileSync(join(ROOT, 'registry/sources.json'), 'utf8');
const registry = JSON.parse(registryText);
/** El lugar de la versión de cada flujo hasta que está armado (``sealed``). */
const VERSION = 'enso-version-por-poner';
const SITE = process.env.N8N_SITE_URL || 'https://enso-peru.pages.dev/';
/** El registro de fuentes tal como queda dentro del código de un nodo. */
const EMBEDDED = JSON.stringify(JSON.stringify(registry)).slice(1, -1);

/**
 * El flujo con su versión: la huella de sus nodos y conexiones. No entran el registro de fuentes, que el recolector lee de
 * GitHub en cada corrida, ni lo que cambia al construirlo para otro n8n (credenciales y dirección del sitio). Así cambia solo
 * cuando hay que volver a importar ese flujo; el pipeline la compara con la que corre (python/enso/n8n_flujos.py).
 */
export function sealed(wf) {
  const bare = JSON.stringify(wf, (k, v) => (k === 'credentials' ? undefined : v)).split(EMBEDDED).join('').split(SITE).join('');
  const version = createHash('sha256').update(bare).digest('hex').slice(0, 10);
  return JSON.parse(JSON.stringify(wf).split(VERSION).join(version));
}

const GH = '{{ $(\'Configuración\').first().json.api }}/repos/{{ $(\'Configuración\').first().json.repo }}';
// Id de la credencial en el n8n de destino, para que al reimportar el flujo no
// haya que volver a elegirla en cada nodo. Por defecto, la del n8n del
// proyecto (la parte final de la URL de la credencial); otro n8n la cambia
// con N8N_GITHUB_CRED_ID. No es un secreto: el token queda en n8n.
const CRED = { githubApi: { id: process.env.N8N_GITHUB_CRED_ID || 'JFHwj9JHLMkHWCLT', name: 'GitHub ENSO (n8n)' } };
const GH_HEADERS = [
  { name: 'Accept', value: 'application/vnd.github+json' },
  { name: 'X-GitHub-Api-Version', value: '2022-11-28' },
];
const UA = '=Observatorio-ENSO-Peru/4.0 (+{{ $(\'Configuración\').first().json.contact }}; datos abiertos; n8n)';

let nextX = 0;
function node(name, type, typeVersion, parameters, extra = {}) {
  const id = createHash('sha256').update(`${type}:${name}`).digest('hex');
  const uuid = `${id.slice(0, 8)}-${id.slice(8, 12)}-4${id.slice(13, 16)}-8${id.slice(17, 20)}-${id.slice(20, 32)}`;
  const n = { parameters, id: uuid, name, type, typeVersion, position: [extra.x ?? (nextX += 240), extra.y ?? 0] };
  delete extra.x; delete extra.y;
  return Object.assign(n, extra);
}

function code(name, file, vars, extra = {}) {
  return node(name, 'n8n-nodes-base.code', 2, { jsCode: nodeCode(file, { VERSION, ...vars }) }, extra);
}

function setNode(name, fields, extra = {}) {
  return node(name, 'n8n-nodes-base.set', 3.4, {
    assignments: {
      assignments: fields.map(([k, value, type = 'string']) => ({
        id: createHash('sha256').update(k).digest('hex').slice(0, 8), name: k, value, type,
      })),
    },
    options: {},
  }, extra);
}

function download(name, timeoutMs, extra = {}) {
  return node(name, 'n8n-nodes-base.httpRequest', 4.2, {
    url: '={{ $json.url }}',
    sendHeaders: true,
    headerParameters: { parameters: [{ name: 'User-Agent', value: UA }, { name: 'Accept', value: '*/*' }] },
    options: {
      redirect: { redirect: { maxRedirects: 10 } },
      response: { response: { fullResponse: true, neverError: true, responseFormat: 'file', outputPropertyName: 'data' } },
      timeout: timeoutMs,
    },
  }, { onError: 'continueRegularOutput', ...extra });
}

function github(name, method, url, body, opts = {}) {
  const parameters = {
    method,
    url,
    authentication: 'predefinedCredentialType',
    nodeCredentialType: 'githubApi',
    sendHeaders: true,
    headerParameters: { parameters: opts.headers || GH_HEADERS },
    options: {},
  };
  if (body) Object.assign(parameters, { sendBody: true, specifyBody: 'json', jsonBody: body });
  if (opts.full) parameters.options.response = { response: { fullResponse: true, neverError: true, responseFormat: opts.text ? 'text' : 'json' } };
  if (opts.batch) parameters.options.batching = { batch: { batchSize: 1, batchInterval: opts.batch } };
  const extra = { credentials: CRED, ...opts.extra };
  if (opts.retry) Object.assign(extra, { retryOnFail: true, maxTries: 3, waitBetweenTries: 5000 });
  return node(name, 'n8n-nodes-base.httpRequest', 4.2, parameters, extra);
}

const CONFIG_COMMON = [
  ['contact', 'https://github.com/PillB/observatorio-enso-peru'],
  ['only', ''],
  // «i/n»: solo una parte de los servidores (CI reparte la validación en n trabajos).
  ['shard', ''],
];

// El nodo HTTP lanza todas las peticiones de su entrada y recién al final lee
// los cuerpos (Promise.allSettled): con ~150 URL, las respuestas grandes de las
// primeras quedan sin leer hasta que el socket se corta por inactividad
// («aborted»), aunque el servidor respondió en un segundo. Por eso cada URL
// pasa sola por el nodo HTTP, dentro de un bucle «Loop Over Items».
function loop(name, extra = {}) {
  return node(name, 'n8n-nodes-base.splitInBatches', 3, { batchSize: 1, options: {} }, extra);
}

// Pausa antes de cada descarga («pause_s», calculada en Fuentes y en Segunda
// pasada): el intervalo entre peticiones al mismo servidor público del Perú.
function pause(name, extra = {}) {
  return node(name, 'n8n-nodes-base.wait', 1.1,
    { resume: 'timeInterval', amount: '={{ Math.max(0, Number($json.pause_s) || 0) }}', unit: 'seconds' },
    { webhookId: `enso-${name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/-$/, '')}`, ...extra });
}

function passes(sourceNode) {
  return [
    loop('Una por una'),
    pause('Pausa'),
    download('Descargar', 40000),
    code('Analizar', 'analizar', { SOURCE_NODE: sourceNode }),
    code('Segunda pasada', 'segunda', {}, { y: 200 }),
    node('Esperar 30 s', 'n8n-nodes-base.wait', 1.1, { resume: 'timeInterval', amount: 30, unit: 'seconds' }, { y: 200, webhookId: 'enso-espera-30s' }),
    loop('Una por una (2.ª pasada)', { y: 200 }),
    pause('Pausa (2.ª pasada)', { y: 200 }),
    download('Descargar (2.ª pasada)', 60000, { y: 200 }),
    code('Analizar (2.ª pasada)', 'analizar', { SOURCE_NODE: 'Segunda pasada' }, { y: 200 }),
    node('Unir pasadas', 'n8n-nodes-base.merge', 3, {}),
  ];
}

function chain(names, connections = {}) {
  for (let i = 0; i + 1 < names.length; i++) {
    const [a, b, input = 0] = Array.isArray(names[i + 1]) ? [names[i], ...names[i + 1]] : [names[i], names[i + 1]];
    const from = Array.isArray(a) ? a[0] : a;
    connections[from] = connections[from] || { main: [[]] };
    connections[from].main[0].push({ node: b, type: 'main', index: input });
  }
  return connections;
}

/** Bucle: salida 1 («loop») → pausa → descarga → vuelve al bucle; salida 0 («done») → sigue. */
function loopConnections(c, loopName, wait, body, next) {
  c[loopName] = { main: [[{ node: next, type: 'main', index: 0 }], [{ node: wait, type: 'main', index: 0 }]] };
  c[wait] = { main: [[{ node: body, type: 'main', index: 0 }]] };
  c[body] = { main: [[{ node: loopName, type: 'main', index: 0 }]] };
}

const PASS_CONNECTIONS = (c) => {
  loopConnections(c, 'Una por una', 'Pausa', 'Descargar', 'Analizar');
  chain(['Analizar', 'Segunda pasada', 'Esperar 30 s', 'Una por una (2.ª pasada)'], c);
  loopConnections(c, 'Una por una (2.ª pasada)', 'Pausa (2.ª pasada)', 'Descargar (2.ª pasada)', 'Analizar (2.ª pasada)');
  chain(['Analizar (2.ª pasada)', ['Unir pasadas', 1]], c);
  chain(['Analizar', 'Unir pasadas'], c);
  return c;
};

function workflow(id, name, nodes, connections, settings = {}) {
  return sealed({
    id, name, nodes, connections, active: false, pinData: {},
    settings: { executionOrder: 'v1', timezone: 'America/Lima', saveManualExecutions: true, ...settings },
    meta: { templateCredsSetupCompleted: false, ensoVersion: VERSION },
    tags: [],
  });
}

// ---------------------------------------------------------------- validación
nextX = -240;
const validation = workflow('EnsoValidacion01', 'ENSO · Validación de fuentes desde n8n', [
  node('Ejecutar a mano', 'n8n-nodes-base.manualTrigger', 1, {}),
  setNode('Configuración', [['scope', 'todas'], ...CONFIG_COMMON]),
  code('Fuentes', 'fuentes', { REGISTRY: JSON.stringify(registry) }),
  ...passes('Fuentes'),
  code('Informe', 'informe', {}),
  node('Informe CSV', 'n8n-nodes-base.convertToFile', 1.1, { options: { fileName: 'validacion-fuentes-n8n.csv' } }),
], (() => {
  const c = chain(['Ejecutar a mano', 'Configuración', 'Fuentes', 'Una por una']);
  PASS_CONNECTIONS(c);
  chain(['Unir pasadas', 'Informe', 'Informe CSV'], c);
  return c;
})());

// ---------------------------------------------------------------- recolector
nextX = -240;
const contents = (path, ref) => `=${GH}/contents/${path}?ref={{ encodeURIComponent($('Configuración').first().json.${ref}) }}`;
const RAW = [{ name: 'Accept', value: 'application/vnd.github.raw+json' }, { name: 'X-GitHub-Api-Version', value: '2022-11-28' }];
const collector = workflow('EnsoRecolector01', 'ENSO · Recolector n8n (fuentes no bloqueadas)', [
  node('Cada día 22:50 (Lima)', 'n8n-nodes-base.scheduleTrigger', 1.2,
    { rule: { interval: [{ field: 'cronExpression', expression: '50 22 * * *' }] } }, { y: -120 }),
  node('Ejecutar a mano', 'n8n-nodes-base.manualTrigger', 1, {}, { x: 0, y: 120 }),
  setNode('Configuración', [
    ['repo', 'PillB/observatorio-enso-peru'],
    ['api', 'https://api.github.com'],
    ['data_branch', 'data-n8n'],
    ['registry_ref', 'main'],
    ['registry_path', 'registry/sources.json'],
    ['scope', 'n8n'],
    ['host_label', 'n8n-aws'],
    ['egress', 'aws-us-east-1'],
    ['carry_hours', 72, 'number'],
    ['max_file_mb', 8, 'number'],
    ...CONFIG_COMMON,
  ]),
  github('Leer registro', 'GET', contents("{{ $('Configuración').first().json.registry_path }}", 'registry_ref'), null, { full: true, text: true, headers: RAW, retry: true, extra: { onError: 'continueRegularOutput' } }),
  github('Leer copia anterior', 'GET', contents('index.json', 'data_branch'), null, { full: true, text: true, headers: RAW, retry: true, extra: { onError: 'continueRegularOutput', executeOnce: true } }),
  code('Fuentes', 'fuentes', { REGISTRY: JSON.stringify(registry) }),
  ...passes('Fuentes'),
  code('Preparar copia', 'preparar', {}),
  github('Crear blobs', 'POST', `=${GH}/git/blobs`, "={{ JSON.stringify({ content: $json.content, encoding: 'base64' }) }}", { batch: 800, retry: true }),
  code('Armar árbol', 'arbol', {}),
  github('Crear árbol', 'POST', `=${GH}/git/trees`, '={{ JSON.stringify({ tree: $json.tree }) }}', { retry: true }),
  code('Preparar commit', 'commit', {}),
  github('Crear commit', 'POST', `=${GH}/git/commits`, '={{ JSON.stringify($json) }}', { retry: true }),
  github('Leer rama', 'GET', `=${GH}/git/ref/heads/{{ $('Configuración').first().json.data_branch }}`, null, { full: true }),
  code('Preparar rama', 'rama', {}),
  github('Publicar', '={{ $json.method }}', '={{ $json.url }}', '={{ JSON.stringify($json.body) }}', { full: true }),
  code('Resumen', 'resumen', {}),
  github('Avisar al sitio', 'POST', `=${GH}/dispatches`, "={{ JSON.stringify({ event_type: 'enso-refresh', client_payload: { from: 'n8n' } }) }}",
    { extra: { disabled: true, notes: 'Opcional: pide la actualización del sitio en el momento. Activar solo si el token tiene permiso para repository_dispatch.' } }),
], (() => {
  const c = chain(['Cada día 22:50 (Lima)', 'Configuración', 'Leer registro', 'Leer copia anterior', 'Fuentes', 'Una por una']);
  chain(['Ejecutar a mano', 'Configuración'], c);
  PASS_CONNECTIONS(c);
  chain(['Unir pasadas', 'Preparar copia', 'Crear blobs', 'Armar árbol', 'Crear árbol', 'Preparar commit', 'Crear commit', 'Leer rama', 'Preparar rama', 'Publicar', 'Resumen', 'Avisar al sitio'], c);
  return c;
})());

// ---------------------------------------------------------------- vigilante
// Revisa el sitio publicado cada 6 horas, sin depender de GitHub: si
// data/manifest.json no responde o es de hace más de 30 horas, la ejecución
// falla y el «Error workflow» de n8n avisa (GitHub ya desactivó una vez los
// flujos programados por inactividad sin que nadie lo notara).
nextX = -240;
const watcher = workflow('EnsoVigilante001', 'ENSO · Vigilante del sitio publicado', [
  node('Cada 6 horas', 'n8n-nodes-base.scheduleTrigger', 1.2, { rule: { interval: [{ field: 'hours', hoursInterval: 6 }] } }, { y: -120 }),
  node('Ejecutar a mano', 'n8n-nodes-base.manualTrigger', 1, {}, { x: 0, y: 120 }),
  setNode('Configuración', [
    // El sitio está en Cloudflare Pages; N8N_SITE_URL lo cambia al construir (dominio propio).
    ['site', process.env.N8N_SITE_URL || 'https://enso-peru.pages.dev/'],
    ['max_age_hours', 30, 'number'],
    ...CONFIG_COMMON.filter(([k]) => k === 'contact'),
  ]),
  node('Leer manifest.json', 'n8n-nodes-base.httpRequest', 4.2, {
    url: "={{ $('Configuración').first().json.site.replace(/\\/?$/, '/') + 'data/manifest.json?t=' + Date.now() }}",
    sendHeaders: true,
    headerParameters: { parameters: [{ name: 'User-Agent', value: UA }, { name: 'Cache-Control', value: 'no-cache' }] },
    options: { timeout: 30000, response: { response: { fullResponse: true, neverError: true, responseFormat: 'text' } } },
  }, { onError: 'continueRegularOutput', retryOnFail: true, maxTries: 3, waitBetweenTries: 5000 }),
  code('Revisar frescura', 'vigilante', {}),
], (() => {
  const c = chain(['Cada 6 horas', 'Configuración', 'Leer manifest.json', 'Revisar frescura']);
  chain(['Ejecutar a mano', 'Configuración'], c);
  return c;
})());

// ---------------------------------------------------------------- reloj del Tablero
// GitHub atrasa u omite las corridas programadas: del 25 al 28 de diciembre de 2026 llegó una de tablero.yml cada 6 horas,
// con cuatro turnos pedidos por hora. n8n llega a su hora, así que las pide él. Un pedido rechazado (token vencido o sin
// permiso) hace fallar la ejecución y avisa el «Error workflow». Pedir de más no hace
// daño: tablero.yml salta lo que sobra y tablero-prospectiva.yml baja solo lo que falta y vuelve a enviar su documento.
const pide = (name, evento, y) => github(name, 'POST', 'https://api.github.com/repos/PillB/observatorio-enso-peru/dispatches',
  `={{ JSON.stringify({ event_type: '${evento}', client_payload: { from: 'n8n' } }) }}`, { retry: true, extra: { x: 240, y } });
const cron = (name, expresiones, y) => node(name, 'n8n-nodes-base.scheduleTrigger', 1.2,
  { rule: { interval: expresiones.map((expression) => ({ field: 'cronExpression', expression })) } }, { x: 0, y });
const clock = workflow('EnsoReloj0000001', 'ENSO · Reloj del Tablero', [
  cron('Cada hora', ['7 * * * *'], -120),
  // El ECMWF termina de publicar hacia las 04:00 y las 16:00 de Lima. Son los mismos cuatro turnos de tablero-prospectiva.yml.
  cron('Con cada corrida del ECMWF', ['40 4,16 * * *', '25 6,18 * * *'], 240),
  node('Ejecutar a mano', 'n8n-nodes-base.manualTrigger', 1, {}, { x: 0, y: 60 }),
  pide('Pedir lo de afuera', 'enso-tablero', -120),
  pide('Pedir lo que viene', 'enso-prospectiva', 240),
], {
  ...chain(['Cada hora', 'Pedir lo de afuera']),
  ...chain(['Con cada corrida del ECMWF', 'Pedir lo que viene']),
  'Ejecutar a mano': { main: [['Pedir lo de afuera', 'Pedir lo que viene'].map((n) => ({ node: n, type: 'main', index: 0 }))] },
});

// ---------------------------------------------------------------- extractor
// Respaldo con OpenAI para los informes del ENFEN cuando el lector determinista
// encuentra un formato nuevo (python/enso/reports.py, llm_extract). Webhook
// con token, el modelo propone un JSON según el esquema y el pipeline lo
// vuelve a validar y lo guarda como propuesta para revisión.
const OPENAI_CRED = { openAiApi: { id: process.env.N8N_OPENAI_CRED_ID || 'EnsoOpenAiCred01', name: 'OpenAI ENSO (n8n)' } };
const HOOK_CRED = { httpHeaderAuth: { id: process.env.N8N_HOOK_CRED_ID || 'EnsoHookToken01', name: 'Token del extractor ENSO' } };
export const EXTRACTOR_PATH = 'enso-extraer';
nextX = -240;
const extractor = workflow('EnsoExtractor001', 'ENSO · Extractor de informes (OpenAI)', [
  node('Petición del pipeline', 'n8n-nodes-base.webhook', 2, {
    httpMethod: 'POST', path: EXTRACTOR_PATH, authentication: 'headerAuth', responseMode: 'responseNode', options: {},
  }, { webhookId: 'b1f0c6d2-4e5a-4c1e-9a77-0e2f5d8c3a11', credentials: HOOK_CRED }),
  setNode('Configuración', [
    ['model', 'gpt-4.1-mini'],
    ['api', 'https://api.openai.com/v1'],
    ['max_chars', 120000, 'number'],
  ]),
  code('Preparar pedido', 'extraer-pedido', {}),
  node('¿Pedido válido?', 'n8n-nodes-base.if', 2, {
    conditions: {
      options: { caseSensitive: true, leftValue: '', typeValidation: 'strict' },
      conditions: [{ id: 'f3a1c2d4-0b5e-4e6f-9a7b-8c9d0e1f2a3b', leftValue: '={{ $json.ok }}', rightValue: '', operator: { type: 'boolean', operation: 'true', singleValue: true } }],
      combinator: 'and',
    },
    options: {},
  }),
  node('Preguntar al modelo', 'n8n-nodes-base.httpRequest', 4.2, {
    method: 'POST',
    url: "={{ $('Configuración').first().json.api }}/chat/completions",
    authentication: 'predefinedCredentialType',
    nodeCredentialType: 'openAiApi',
    sendBody: true,
    specifyBody: 'json',
    jsonBody: '={{ JSON.stringify($json.request) }}',
    // Sin «neverError»: un 429 o 5xx de OpenAI cuenta como falla y se reintenta;
    // si sigue fallando, el error llega a «Armar respuesta», que responde 502.
    options: { timeout: 110000, response: { response: { fullResponse: true, responseFormat: 'json' } } },
  }, { credentials: OPENAI_CRED, onError: 'continueRegularOutput', retryOnFail: true, maxTries: 3, waitBetweenTries: 5000 }),
  code('Armar respuesta', 'extraer-respuesta', {}),
  node('Responder', 'n8n-nodes-base.respondToWebhook', 1.1, {
    respondWith: 'json',
    responseBody: '={{ JSON.stringify($json.body) }}',
    options: { responseCode: '={{ $json.status }}' },
  }),
], (() => {
  const c = chain(['Petición del pipeline', 'Configuración', 'Preparar pedido', '¿Pedido válido?']);
  c['¿Pedido válido?'] = { main: [[{ node: 'Preguntar al modelo', type: 'main', index: 0 }], [{ node: 'Responder', type: 'main', index: 0 }]] };
  return chain(['Preguntar al modelo', 'Armar respuesta', 'Responder'], c);
})());

// ---------------------------------------------------------------- boletín
// Cada hora lee data/boletin.json del sitio publicado (la actualización diaria lo arma con los avisos oficiales, el
// ENFEN y el CENEPRED; docs/boletin.md) y, si hay una edición nueva con cambios que lo piden, manda el boletín por
// Gmail. Las fuentes geobloqueadas ya llegan al boletín por el recolector del Perú. «send» empieza en false: el flujo
// arma el correo pero no lo manda hasta que alguien configure la cuenta de Gmail y la lista (docs/boletin.md).
const GMAIL_CRED = { gmailOAuth2: { id: process.env.N8N_GMAIL_CRED_ID || 'EnsoGmailCred001', name: 'Gmail boletín ENSO' } };
// La lista de suscripciones (/api/boletin/lista) se lee con una credencial «Header Auth» (Authorization: Bearer …), así
// el token no queda escrito en el flujo exportado.
const LIST_CRED = { httpHeaderAuth: { id: process.env.N8N_LIST_CRED_ID || 'EnsoListaCred001', name: 'Lista del boletín ENSO' } };
const BOL_HOOK_CRED = { httpHeaderAuth: { id: process.env.N8N_BOL_HOOK_CRED_ID || 'EnsoBolHook0001', name: 'Boletín: secreto del sitio' } };
/** Envío con el nodo Gmail de n8n («Send a message»), uno por ítem: {to, bcc, subject, html}. Usa la credencial «Gmail
 * OAuth2» como cualquier nodo Gmail, sin la firma «sent automatically with n8n». No admite cabeceras propias: la baja
 * va como enlace en el pie de cada correo (lib/boletin.js, ``personalize``). */
const gmailSend = (name, extra = {}) => node(name, 'n8n-nodes-base.gmail', 2.1, {
  resource: 'message',
  operation: 'send',
  sendTo: '={{ $json.to }}',
  subject: '={{ $json.subject }}',
  emailType: 'html',
  message: '={{ $json.html }}',
  options: { appendAttribution: false, senderName: '={{ $json.senderName }}', bccList: '={{ $json.bcc }}' },
}, { credentials: GMAIL_CRED, retryOnFail: true, maxTries: 3, waitBetweenTries: 5000, ...extra });
nextX = -240;
const bulletin = workflow('EnsoBoletin00001', 'ENSO · Boletín de eventos El Niño por correo (Gmail)', [
  node('Cada hora', 'n8n-nodes-base.scheduleTrigger', 1.2, { rule: { interval: [{ field: 'hours', hoursInterval: 1 }] } }, { y: -120 }),
  node('Ejecutar a mano', 'n8n-nodes-base.manualTrigger', 1, {}, { x: 0, y: 120 }),
  setNode('Configuración', [
    ['site', process.env.N8N_SITE_URL || 'https://enso-peru.pages.dev/'],
    // Para quién: «to» va visible (por ejemplo, la misma cuenta que manda); «bcc», una lista fija, en copia oculta.
    ['to', ''],
    ['bcc', ''],
    // true: además, a cada suscripción confirmada del sitio (/api/boletin/lista), con su enlace de baja.
    ['use_list', false, 'boolean'],
    ['list_url', ''],
    ['sender_name', 'Observatorio ENSO Perú'],
    // Hora de Lima del resumen diario (cambios menores). Los cambios importantes salen en la hora en que llegan.
    ['digest_hour', 7, 'number'],
    ['max_age_hours', 36, 'number'],
    // false: arma los correos y los deja en la salida de «Decidir envío», sin mandarlos (simulacro).
    ['send', false, 'boolean'],
  ]),
  node('Leer boletín', 'n8n-nodes-base.httpRequest', 4.2, {
    url: "={{ $('Configuración').first().json.site.replace(/\\/?$/, '/') + 'data/boletin.json?t=' + Date.now() }}",
    sendHeaders: true,
    headerParameters: { parameters: [{ name: 'User-Agent', value: UA.replace("$('Configuración').first().json.contact", "'https://github.com/PillB/observatorio-enso-peru'") }, { name: 'Cache-Control', value: 'no-cache' }] },
    options: { timeout: 30000, response: { response: { fullResponse: true, neverError: true, responseFormat: 'text' } } },
  }, { onError: 'continueRegularOutput', retryOnFail: true, maxTries: 3, waitBetweenTries: 5000 }),
  node('¿Con lista?', 'n8n-nodes-base.if', 2, {
    conditions: {
      options: { caseSensitive: true, leftValue: '', typeValidation: 'loose' },
      conditions: [{ id: '7c2e1a90-3b4d-4e5f-8a6b-1c2d3e4f5a6b', leftValue: "={{ $('Configuración').first().json.use_list }}", rightValue: '', operator: { type: 'boolean', operation: 'true', singleValue: true } }],
      combinator: 'and',
    },
    options: {},
  }),
  node('Leer suscripciones', 'n8n-nodes-base.httpRequest', 4.2, {
    url: "={{ $('Configuración').first().json.list_url || ($('Configuración').first().json.site.replace(/\\/?$/, '/') + 'api/boletin/lista') }}",
    authentication: 'genericCredentialType',
    genericAuthType: 'httpHeaderAuth',
    // Para que el sitio sepa qué versión de este flujo corre (functions/_lib/boletin-subs.js, ``lista``).
    sendHeaders: true,
    headerParameters: { parameters: [{ name: 'X-Enso-Flow', value: VERSION }] },
    options: { timeout: 30000, response: { response: { fullResponse: true, neverError: true, responseFormat: 'text' } } },
  }, { credentials: LIST_CRED, onError: 'continueRegularOutput', retryOnFail: true, maxTries: 3, waitBetweenTries: 5000 }),
  code('Decidir envío', 'boletin', {}),
  node('¿Enviar?', 'n8n-nodes-base.if', 2, {
    conditions: {
      options: { caseSensitive: true, leftValue: '', typeValidation: 'strict' },
      conditions: [{ id: '5b1d0f4e-2c3a-4b8d-9e6f-7a1b2c3d4e5f', leftValue: '={{ $json.send }}', rightValue: '', operator: { type: 'boolean', operation: 'true', singleValue: true } }],
      combinator: 'and',
    },
    options: {},
  }),
  code('Repartir correos', 'boletin-repartir', {}),
  // Sigue con los demás correos si uno falla (deja {error} en su salida): «Guardar estado» anota los que salieron y
  // «Avisar fallas» termina en error para que avise (bandeja de salida, lib/boletin.js ``settle``).
  gmailSend('Enviar por Gmail', { onError: 'continueRegularOutput' }),
  code('Guardar estado', 'boletin-guardar', {}),
  code('Avisar fallas', 'boletin-avisar', {}),
], (() => {
  const c = chain(['Cada hora', 'Configuración', 'Leer boletín', '¿Con lista?']);
  chain(['Ejecutar a mano', 'Configuración'], c);
  c['¿Con lista?'] = { main: [[{ node: 'Leer suscripciones', type: 'main', index: 0 }], [{ node: 'Decidir envío', type: 'main', index: 0 }]] };
  chain(['Leer suscripciones', 'Decidir envío', '¿Enviar?'], c);
  c['¿Enviar?'] = { main: [[{ node: 'Repartir correos', type: 'main', index: 0 }], []] };
  return chain(['Repartir correos', 'Enviar por Gmail', 'Guardar estado', 'Avisar fallas'], c);
})());
// «Guardar estado» corre una vez, después de todos los correos.
bulletin.nodes.find((n) => n.name === 'Guardar estado').executeOnce = true;

// ---------------------------------------------------------------- confirmación de la suscripción
// El sitio (functions/_lib/boletin-subs.js, con BOLETIN_MAIL_WEBHOOK) pide aquí el correo de confirmación; se manda
// con la misma cuenta de Gmail. El disparador exige la cabecera X-Enso-Secret (credencial «Header Auth»).
nextX = -240;
const confirmFlow = workflow('EnsoBoletinConf1', 'ENSO · Boletín: correo de confirmación de la suscripción', [
  node('Pedido del sitio', 'n8n-nodes-base.webhook', 2, {
    httpMethod: 'POST', path: 'enso-boletin-confirmar', authentication: 'headerAuth', responseMode: 'responseNode', options: {},
  }, { credentials: BOL_HOOK_CRED, webhookId: 'a4f1c2d3-5e6f-4a7b-8c9d-0e1f2a3b4c5d' }),
  setNode('Configuración', [['sender_name', 'Observatorio ENSO Perú'], ['site', process.env.N8N_SITE_URL || 'https://enso-peru.pages.dev/'], ['max_dia', 250, 'number']]),
  code('Armar correo', 'boletin-confirmar', {}),
  // Aquí un fallo de Gmail tiene que detener el flujo antes de «Responder»: el sitio solo da el correo por enviado con
  // el 202 de «Responder» (functions/_lib/boletin-subs.js). Sin onError, a propósito.
  gmailSend('Enviar por Gmail'),
  node('Responder', 'n8n-nodes-base.respondToWebhook', 1.1, { respondWith: 'json', responseBody: '={{ JSON.stringify({ ok: true }) }}', options: { responseCode: 202 } }),
], chain(['Pedido del sitio', 'Configuración', 'Armar correo', 'Enviar por Gmail', 'Responder']));

export const WORKFLOWS = {
  'enso-n8n-validacion.json': validation,
  'enso-n8n-recolector.json': collector,
  'enso-n8n-vigilante.json': watcher,
  'enso-n8n-reloj.json': clock,
  'enso-n8n-extractor.json': extractor,
  'enso-n8n-boletin.json': bulletin,
  'enso-n8n-boletin-confirmar.json': confirmFlow,
};

/** {flujo: versión}, para comparar con lo que corre en n8n. */
export const VERSIONS = Object.fromEntries(Object.entries(WORKFLOWS).map(([file, wf]) => [file.replace('.json', ''), wf.meta.ensoVersion]));

/** Flujos que se construyen y comprueban igual, pero no están en dist/: tres en revisión, uno de una sola vez y el respaldo de las tormentas, que necesita
 * un contenedor al lado. */
export const PROPOSALS = {
  'cortes-agua/enso-n8n-cortes-agua.json': cortesAgua,
  'cortes-luz/enso-n8n-cortes-luz.json': cortesLuz,
  'datos-sanitarios/enso-n8n-datos-sanitarios.json': datosSanitarios,
  'probar-fuentes/enso-n8n-probar-fuentes.json': probarFuentes,
  'tormentas-respaldo/enso-n8n-tormentas-respaldo.json': tormentasRespaldo,
};

if (import.meta.url === `file://${process.argv[1]}`) {
  const check = process.argv.includes('--check');
  mkdirSync(join(HERE, 'dist'), { recursive: true });
  let stale = 0;
  // En dist/, para que los commits automáticos que lo regeneran la suban; sin «.json», para que no parezca otro flujo.
  const files = [...Object.entries(WORKFLOWS).map(([f, wf]) => [`dist/${f}`, wf]), ...Object.entries(PROPOSALS),
    ['dist/versiones.txt', Object.entries(VERSIONS).map((v) => v.join(' ')).join('\n')]];
  for (const [file, wf] of files) {
    const text = (typeof wf === 'string' ? wf : JSON.stringify(wf, null, 2)) + '\n';
    const path = join(HERE, file);
    if (check) {
      let cur = '';
      try { cur = readFileSync(path, 'utf8'); } catch (e) { /* falta */ }
      if (cur !== text) { console.error(`${file} no está al día: correr node n8n/build.mjs`); stale++; }
    } else {
      writeFileSync(path, text);
      console.log(`${file}${wf.nodes ? `: ${wf.nodes.length} nodos${wf.meta ? `, versión ${wf.meta.ensoVersion}` : ''}` : ''}`);
    }
  }
  process.exit(stale ? 1 : 0);
}
