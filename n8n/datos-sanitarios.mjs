// Flujo de los datos sanitarios del handover: dengue y leptospirosis (CDC) e incidentes en establecimientos de salud. Es una
// propuesta: sale a n8n/datos-sanitarios/, no a n8n/dist/, hasta que se decida activarlo. Lo construye build.mjs.
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';

const leer = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');
const lib = (n) => leer(`lib/${n}.js`).split('// @export')[0].trimEnd();
const TABLAS = lib('salud-tablas');
const LECTURA = [TABLAS, lib('salud-sala'), lib('salud-lectura')];
const ARMAR = [TABLAS, lib('salud-tapar'), lib('salud-incidentes'), lib('salud-armar')];
const EMBEBIDO = [`const GEO = ${JSON.stringify(JSON.parse(leer('lib/cortes-ubigeo.json')))};`, `const LEEME = ${JSON.stringify(leer('nodes/salud-leeme.md'))};`];

const huella = (s) => createHash('sha256').update(s).digest('hex');
function nodo(nombre, tipo, version, posicion, parameters, extra = {}) {
  const h = huella(`salud:${tipo}:${nombre}`);
  const id = `${h.slice(0, 8)}-${h.slice(8, 12)}-4${h.slice(13, 16)}-8${h.slice(17, 20)}-${h.slice(20, 32)}`;
  return { parameters, id, name: nombre, type: `n8n-nodes-base.${tipo}`, typeVersion: version, position: posicion, ...extra };
}
const codigo = (nombre, archivo, x, libs = [], y = 0) => nodo(nombre, 'code', 2, [x, y], { jsCode: [...libs, leer(`nodes/${archivo}`)].join('\n\n// ---- nodo ----\n') });

const REINTENTA = { retryOnFail: true, maxTries: 3, waitBetweenTries: 5000 };
const CFG = (c) => `{{ $('Configuración').first().json.${c} }}`;
const REPO = `=${CFG('api')}/repos/${CFG('repo')}`;
function github(nombre, x, method, url, { accept = 'application/vnd.github+json', formato = 'json', cuerpo } = {}) {
  return nodo(nombre, 'httpRequest', 4.2, [x, 0], {
    method, url, authentication: 'predefinedCredentialType', nodeCredentialType: 'githubApi', sendHeaders: true,
    headerParameters: { parameters: [{ name: 'Accept', value: accept }, { name: 'X-GitHub-Api-Version', value: '2022-11-28' }] },
    ...(cuerpo ? { sendBody: true, specifyBody: 'json', jsonBody: cuerpo } : {}),
    options: { timeout: 120000, response: { response: { fullResponse: true, neverError: true, responseFormat: formato } } },
  }, { credentials: { githubApi: { id: process.env.N8N_GITHUB_CRED_ID || 'JFHwj9JHLMkHWCLT', name: 'GitHub ENSO (n8n)' } }, ...REINTENTA });
}
const publicado = (nombre, x, archivo) => github(nombre, x, 'GET', `${REPO}/contents/${archivo}?ref={{ $('Leer rama').first().json.body.commit?.sha }}`, { accept: 'application/vnd.github.raw+json', formato: 'text' });

const CONFIG = { repo: 'PillB/observatorio-enso-peru', rama: 'data-sanitario', api: 'https://api.github.com', sala: 'https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/',
  agente: 'Observatorio-ENSO-Peru/4.0 (+https://github.com/PillB/observatorio-enso-peru; datos abiertos; n8n)' };
const NOTA = `## Datos sanitarios: dengue, leptospirosis e incidentes
1. Publicado, corre a las **9:40, 13:40, 17:40 y 21:40 de Lima**. Este n8n tiene que estar encendido a esa hora.
2. El CDC saca un corte por día, de lunes a viernes. Si el corte ya está publicado entero, no vuelve a recorrer la sala.
3. Con un corte nuevo lee el país, los departamentos y todas las provincias, y comprueba las sumas. Tarda unos 12 minutos.
4. Lee el primer índice de Contraloría y SUSALUD y suma los títulos nuevos **por revisar**.
5. Todo va en un solo commit de la rama. Si la rama no existe, la crea. Lo que no se pudo leer queda como estaba.

No usa ningún modelo de IA. Las camas no están aquí: ENSO ya las lee cada hora (python/enso/tablero/ext_camas.py).`;

const previos = [
  nodo('Configuración', 'set', 3.4, [220, 0], { assignments: { assignments: Object.entries(CONFIG).map(([name, value]) => ({ id: huella(name).slice(0, 8), name, value, type: 'string' })) }, options: {} }),
  github('Leer rama', 440, 'GET', `${REPO}/branches/${CFG('rama')}`),
  github('Leer lista de archivos', 660, 'GET', `${REPO}/git/trees/{{ $('Leer rama').first().json.body.commit?.commit?.tree?.sha }}`),
  publicado('Leer estado', 880, 'estado.json'),
  publicado('Leer histórico', 1100, 'cdc_departamento_historico.csv'),
  publicado('Leer incidentes', 1320, 'incidentes_candidatos.csv'),
  codigo('Índices', 'salud-indices.js', 1540, ARMAR),
  nodo('Leer índice', 'httpRequest', 4.2, [1760, 0], {
    url: '={{ $json.url }}', sendHeaders: true, headerParameters: { parameters: [{ name: 'User-Agent', value: `=${CFG('agente')}` }] },
    options: { timeout: 45000, batching: { batch: { batchSize: 1, batchInterval: 1000 } }, response: { response: { fullResponse: true, neverError: true, responseFormat: 'text' } } },
  }, { onError: 'continueRegularOutput' }),
  codigo('Leer sala del país', 'salud-pais.js', 1980, [...LECTURA, lib('salud-tapar'), lib('salud-incidentes'), lib('salud-armar')]),
  nodo('Uno por uno', 'splitInBatches', 3, [2200, 0], { batchSize: 1, options: {} }),
];
const vuelta = codigo('Leer departamento', 'salud-departamento.js', 2420, LECTURA, 220);
const finales = [
  codigo('Armar tablas', 'salud-armar.js', 2420, [...ARMAR, ...EMBEBIDO]),
  github('Crear árbol', 2640, 'POST', `${REPO}/git/trees`, { cuerpo: '={{ JSON.stringify($json.cuerpo) }}' }),
  codigo('Preparar commit', 'salud-commit.js', 2860),
  github('Crear commit', 3080, 'POST', `${REPO}/git/commits`, { cuerpo: '={{ JSON.stringify($json) }}' }),
  codigo('Preparar avance', 'salud-avance.js', 3300),
  github('Publicar', 3520, '={{ $json.method }}', '={{ $json.url }}', { cuerpo: '={{ JSON.stringify($json.body) }}' }),
  codigo('Resumen', 'salud-resumen.js', 3740),
];
const inicios = [
  nodo('Cuatro veces al día', 'scheduleTrigger', 1.2, [0, -120], { rule: { interval: [{ field: 'cronExpression', expression: '40 9,13,17,21 * * *' }] } }),
  nodo('Ejecutar a mano', 'manualTrigger', 1, [0, 120], {}),
];
const a = (n) => ({ node: n, type: 'main', index: 0 });
const enFila = (nodos) => nodos.slice(0, -1).map((n, i) => [n.name, { main: [[a(nodos[i + 1].name)]] }]);

export const datosSanitarios = {
  id: 'EnsoSanitarios01', name: 'ENSO · Datos sanitarios (dengue, leptospirosis e incidentes)',
  nodes: [nodo('Instrucciones', 'stickyNote', 1, [0, -520], { content: NOTA, height: 360, width: 700 }), ...inicios, ...previos, vuelta, ...finales],
  connections: Object.fromEntries([...inicios.map((n) => [n.name, { main: [[a('Configuración')]] }]), ...enFila(previos),
    ['Uno por uno', { main: [[a('Armar tablas')], [a('Leer departamento')]] }], ['Leer departamento', { main: [[a('Uno por uno')]] }], ...enFila(finales)]),
  active: false, pinData: {},
  settings: { executionOrder: 'v1', timezone: 'America/Lima', executionTimeout: 3000, saveDataSuccessExecution: 'none', saveManualExecutions: false }, tags: [],
};
