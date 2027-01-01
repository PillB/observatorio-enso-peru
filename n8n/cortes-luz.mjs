// Flujo de los cortes de luz de Osinergmin. Es una propuesta: sale a n8n/cortes-luz/, no a n8n/dist/, hasta que se
// decida activarlo. Lo construye y comprueba build.mjs, como a los demás.
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { NOMBRE } from './nombre.mjs';

const leer = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');
const LIB = [leer('lib/luz.js').split('// @export')[0].trimEnd(), `const GEO = ${leer('lib/luz-ubigeo.json').trim()};`, `const LEEME = ${JSON.stringify(leer('nodes/luz-leeme.md'))};`];

const huella = (s) => createHash('sha256').update(s).digest('hex');
function nodo(nombre, tipo, version, posicion, parameters, extra = {}) {
  const h = huella(`luz:${tipo}:${nombre}`);
  const id = `${h.slice(0, 8)}-${h.slice(8, 12)}-4${h.slice(13, 16)}-8${h.slice(17, 20)}-${h.slice(20, 32)}`;
  return { parameters, id, name: nombre, type: `n8n-nodes-base.${tipo}`, typeVersion: version, position: posicion, ...extra };
}
const codigo = (nombre, archivo, x, lib = []) => nodo(nombre, 'code', 2, [x, 0], { jsCode: [...lib, leer(`nodes/${archivo}`)].join('\n\n// ---- nodo ----\n') });

const REINTENTA = { retryOnFail: true, maxTries: 3, waitBetweenTries: 5000 };
const CFG = (c) => `{{ $('Configuración').first().json.${c} }}`;
const REPO = `=${CFG('api')}/repos/${CFG('repo')}`;
function github(nombre, x, method, url, { accept = 'application/vnd.github+json', formato = 'json', cuerpo } = {}) {
  return nodo(nombre, 'httpRequest', 4.2, [x, 0], {
    method, url, authentication: 'predefinedCredentialType', nodeCredentialType: 'githubApi', sendHeaders: true,
    headerParameters: { parameters: [{ name: 'Accept', value: accept }, { name: 'X-GitHub-Api-Version', value: '2022-11-28' }] },
    ...(cuerpo ? { sendBody: true, specifyBody: 'json', jsonBody: cuerpo } : {}),
    options: { timeout: 60000, response: { response: { fullResponse: true, neverError: true, responseFormat: formato } } },
  }, { credentials: { githubApi: { id: process.env.N8N_GITHUB_CRED_ID || 'JFHwj9JHLMkHWCLT', name: 'GitHub ENSO (n8n)' } }, ...REINTENTA });
}

const CONFIG = { repo: 'PillB/observatorio-enso-peru', rama: 'data-cortes-luz', archivo: 'cortes_luz.csv', archivo_estado: 'estado.json', api: 'https://api.github.com' };
const NOTA = `## Cortes de luz de Osinergmin
1. Publicado, corre a las **7:10, 10:10, 13:10, 16:10, 19:10 y 22:10 de Lima**. Este n8n tiene que estar encendido a esa hora.
2. Hace un solo pedido a Osinergmin, que devuelve los cortes de los últimos 30 días. Los más viejos ya publicados se conservan.
3. Si la respuesta viene vacía, incompleta o con otro formato, termina en error y no publica.
4. **cortes_luz.csv** y **estado.json** van en un mismo commit. Si la rama no existe, la crea.

No usa ningún modelo de IA.`;

const cadena = [
  nodo('Configuración', 'set', 3.4, [220, 0], { assignments: { assignments: Object.entries(CONFIG).map(([name, value]) => ({ id: huella(name).slice(0, 8), name, value, type: 'string' })) }, options: {} }),
  github('Leer rama', 440, 'GET', `${REPO}/branches/${CFG('rama')}`),
  github('Leer CSV publicado', 660, 'GET', `${REPO}/contents/${CFG('archivo')}?ref={{ $json.body.commit?.sha }}`, { accept: 'application/vnd.github.raw+json', formato: 'text' }),
  nodo('Pedir cortes a Osinergmin', 'httpRequest', 4.2, [880, 0], {
    method: 'POST', url: 'https://gisem.osinergmin.gob.pe/InterrupcionesxSE/ServicioVisorInterrupciones.asmx/ConsultaAlerta',
    sendHeaders: true, headerParameters: { parameters: [{ name: 'User-Agent', value: NOMBRE }] }, sendBody: true, specifyBody: 'json', jsonBody: JSON.stringify({ numRegistros: 30, pIDEmpresa: '000' }),
    options: { timeout: 120000, response: { response: { responseFormat: 'json' } } },
  }, REINTENTA),
  codigo('Armar tabla', 'luz-armar.js', 1100, LIB),
  github('Crear árbol', 1320, 'POST', `${REPO}/git/trees`, { cuerpo: '={{ JSON.stringify($json.cuerpo) }}' }),
  codigo('Preparar commit', 'luz-commit.js', 1540),
  github('Crear commit', 1760, 'POST', `${REPO}/git/commits`, { cuerpo: '={{ JSON.stringify($json) }}' }),
  codigo('Preparar avance', 'luz-avance.js', 1980),
  github('Publicar', 2200, '={{ $json.method }}', '={{ $json.url }}', { cuerpo: '={{ JSON.stringify($json.body) }}' }),
  codigo('Resumen', 'luz-resumen.js', 2420),
];
const inicios = [
  nodo('Seis veces al día', 'scheduleTrigger', 1.2, [0, -120], { rule: { interval: [{ field: 'cronExpression', expression: '10 7,10,13,16,19,22 * * *' }] } }),
  nodo('Ejecutar a mano', 'manualTrigger', 1, [0, 120], {}),
];
const hacia = (n) => ({ main: [[{ node: n, type: 'main', index: 0 }]] });

export const cortesLuz = {
  id: 'EnsoCortesLuz001', name: 'ENSO · Cortes de luz de Osinergmin',
  nodes: [nodo('Instrucciones', 'stickyNote', 1, [0, -480], { content: NOTA, height: 320, width: 620 }), ...inicios, ...cadena],
  connections: Object.fromEntries([...inicios.map((n) => [n.name, hacia('Configuración')]), ...cadena.slice(0, -1).map((n, i) => [n.name, hacia(cadena[i + 1].name)])]),
  active: false, pinData: {},
  settings: { executionOrder: 'v1', timezone: 'America/Lima', executionTimeout: 900, saveDataSuccessExecution: 'none', saveManualExecutions: false }, tags: [],
};
