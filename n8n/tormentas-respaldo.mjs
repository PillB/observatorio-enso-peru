// El respaldo del pronóstico de tormentas (docs/tormentas.md, «El respaldo al lado de n8n»): cada 15 minutos enciende el cálculo que corre en un
// contenedor al lado de n8n, y mira que lo publicado esté al día. Sin ese contenedor, solo mira y avisa. No usa credenciales: la clave del
// tablero está en el contenedor. Lo construye y comprueba build.mjs, como a los demás.
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';

function nodo(name, tipo, typeVersion, position, parameters, extra = {}) {
  const h = createHash('sha256').update(`tormentas:${tipo}:${name}`).digest('hex');
  const id = `${h.slice(0, 8)}-${h.slice(8, 12)}-4${h.slice(13, 16)}-8${h.slice(17, 20)}-${h.slice(20, 32)}`;
  return { parameters, id, name, type: `n8n-nodes-base.${tipo}`, typeVersion, position, ...extra };
}

const CALCULA = 'Calcular y enviar si hace falta';
/** El motivo de lo que falle lo arma «Revisar», que corre siempre. */
const pedir = (name, position, parameters, timeout, extra = {}) => nodo(name, 'httpRequest', 4.2, position, {
  ...parameters, options: { timeout, response: { response: { fullResponse: true, neverError: true, responseFormat: 'text' } } },
}, { onError: 'continueRegularOutput', ...extra });

const NOTA = `## Respaldo del pronóstico de tormentas
**Calcula** el contenedor «tormentas», al lado de este n8n. Envía solo si lo publicado se quedó media hora atrás, y una vez por semana para probar que puede.

**Sin contenedor:** borrar el valor de \`calcula\` en **Configuración**. Entonces solo mira el sitio y avisa.

En **Settings → Error workflow** va \`Avisar fallas\`. Un problema avisa si sigue 15 minutos después, y otra vez cada 6 horas; con **Execute workflow** falla siempre que haya uno.`;

const nodos = [
  nodo('Cada 15 minutos', 'scheduleTrigger', 1.2, [0, -120], { rule: { interval: [{ field: 'cronExpression', expression: '10,25,40,55 * * * *' }] } }),
  nodo('Ejecutar a mano', 'manualTrigger', 1, [0, 120], {}),
  nodo('Configuración', 'set', 3.4, [220, 0], {
    assignments: { assignments: [['calcula', 'http://tormentas:8080/vuelta'], ['sitio', 'https://enso-peru.pages.dev/']]
      .map(([name, value]) => ({ id: createHash('sha256').update(name).digest('hex').slice(0, 8), name, value, type: 'string' })) },
    options: {},
  }),
  nodo('¿Hay contenedor?', 'if', 2, [440, 0], {
    conditions: {
      options: { caseSensitive: true, leftValue: '', typeValidation: 'loose' }, combinator: 'and',
      conditions: [{ id: '3d0c5b7e-8f21-4a96-b1c4-6e7d2a9f0b38', leftValue: '={{ $json.calcula }}', rightValue: '', operator: { type: 'string', operation: 'notEmpty', singleValue: true } }],
    },
    options: {},
  }),
  // Sin reintentos: la vuelta siguiente es en 15 minutos. Los 11 minutos son más de lo que puede durar una (tools/tormentas_servidor.py).
  pedir(CALCULA, [660, -120], { method: 'POST', url: "={{ $('Configuración').first().json.calcula }}" }, 660000),
  pedir('Mirar el sitio', [880, 0], { url: "={{ $('Configuración').first().json.sitio.replace(/\\/?$/, '/') + 'api/tablero/salud?t=' + Date.now() }}" }, 30000,
    { retryOnFail: true, maxTries: 3, waitBetweenTries: 5000 }),
  nodo('Revisar', 'code', 2, [1100, 0], { jsCode: readFileSync(new URL('nodes/tormentas-respaldo.js', import.meta.url), 'utf8') }),
];
const a = (...nombres) => nombres.map((node) => [{ node, type: 'main', index: 0 }]);

export const tormentasRespaldo = {
  id: 'EnsoRespTorment1', name: 'ENSO · Respaldo del pronóstico de tormentas',
  nodes: [nodo('Instrucciones', 'stickyNote', 1, [0, -460], { content: NOTA, height: 300, width: 620 }), ...nodos],
  connections: {
    'Cada 15 minutos': { main: a('Configuración') },
    'Ejecutar a mano': { main: a('Configuración') },
    Configuración: { main: a('¿Hay contenedor?') },
    '¿Hay contenedor?': { main: a(CALCULA, 'Mirar el sitio') },
    [CALCULA]: { main: a('Mirar el sitio') },
    'Mirar el sitio': { main: a('Revisar') },
  },
  active: false, pinData: {}, settings: { executionOrder: 'v1', timezone: 'America/Lima', executionTimeout: 840 }, tags: [],
};
