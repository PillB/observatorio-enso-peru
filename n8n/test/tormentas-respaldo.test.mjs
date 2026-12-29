// El flujo del respaldo de las tormentas: qué avisa, cuándo y qué calla. Lo que contesta el contenedor sale de una corrida de verdad
// (fixtures/tormentas-respaldo.json; python/tests/test_tormentas_servidor.py mira que siga siendo así). Con un n8n de verdad y el contenedor
// entero, en nube/tormentas/prueba-n8n.sh.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { PROPOSALS } from '../build.mjs';

const flujo = PROPOSALS['tormentas-respaldo/enso-n8n-tormentas-respaldo.json'];
const nodo = (n) => flujo.nodes.find((x) => x.name === n);
const CALCULA = 'Calcular y enviar si hace falta';
const EJEMPLOS = JSON.parse(readFileSync(new URL('fixtures/tormentas-respaldo.json', import.meta.url), 'utf8'));
const contesta = (cual, cambios = {}) => ({ statusCode: EJEMPLOS[cual].statusCode, data: JSON.stringify({ ...EJEMPLOS[cual].dice, ...cambios }) });
const sitio = (horas) => ({ statusCode: 200, data: JSON.stringify({ configurado: true, horasDesdeTormentas: horas }) });

const VUELTA = 15 * 60e3;
const corre = new Function('$', '$input', '$execution', '$getWorkflowStaticData', 'Date', nodo('Revisar').parameters.jsCode);

/** Corre «Revisar». Devuelve lo que diría su salida, con ``error`` si falla. Como n8n, guarda ``memoria`` solo si termina bien. */
function revisa({ calcula = contesta('callo'), pagina = sitio(0.2), hora = Date.parse('2026-12-29T03:25:07Z'), aMano = false, memoria = {} } = {}) {
  const nodos = { Configuración: { calcula: 'http://tormentas:8080/vuelta' }, [CALCULA]: calcula };
  const $ = (n) => ({ isExecuted: nodos[n] !== null, first: () => ({ json: nodos[n] }) });
  const suya = structuredClone(memoria);
  class Reloj extends Date { static now() { return hora; } }
  try {
    const [{ json }] = corre($, { first: () => ({ json: pagina }) }, { mode: aMano ? 'test' : 'production' }, () => suya, Reloj);
    Object.assign(memoria, JSON.parse(JSON.stringify(suya)));
    return json;
  } catch (e) { return { error: e.message }; }
}

/** En cuáles de las vueltas avisa. ``en(i)`` arma lo que se ve en la vuelta ``i``, desde 0, o null si n8n se la saltó. Ninguna llega en punto. */
function avisos(en, vueltas = 96) {
  const memoria = {}, l = [];
  for (let i = 0; i < vueltas; i++) {
    const mundo = en(i), tarde = (i * 37) % 120 * 1000;
    if (mundo && revisa({ ...mundo, memoria, hora: Date.parse('2026-12-29T03:25:00Z') + i * VUELTA + tarde }).error) l.push(i);
  }
  return l;
}
const FALLA = { calcula: contesta('falla') }, ENVIO = { calcula: contesta('envio') };
/** Todo lo que puede andar mal, y lo que se dice. */
const PROBLEMAS = [
  [FALLA, /El respaldo falló: no se pudo enviar: HTTP 401/],
  [ENVIO, /Google dejó de enviar .* La última imagen que envió otro es la de las \d\d:\d\d del \d\d\/12$/],
  [{ calcula: { error: { message: 'getaddrinfo ENOTFOUND tormentas' } } }, /no contesta en http:\/\/tormentas:8080\/vuelta: getaddrinfo ENOTFOUND/],
  [{ calcula: { error: { level: 'info', description: 'The target 172.18.0.2 is not allowed.' } } }, /vuelta: The target 172\.18\.0\.2 is not allowed/],
  [{ calcula: { statusCode: 404, data: '{"error":"solo hay POST /vuelta"}' } }, /no contesta .*: HTTP 404/],
  [{ calcula: { statusCode: 200, data: '<html>' } }, /no contesta/],
  [{ pagina: { error: { message: 'connect ETIMEDOUT' } } }, /El sitio no dice cómo va .*ETIMEDOUT/],
  [{ pagina: { statusCode: 503, data: '{"error":"La base no responde."}' } }, /HTTP 503/],
  [{ pagina: { statusCode: 200, data: 'Just a moment' } }, /El sitio no dice/],
  [{ pagina: { statusCode: 200, data: '{"configurado":false,"horasDesdeTormentas":null}' } }, /en Cloudflare falta TABLERO_INGESTA_TOKEN/],
  [{ pagina: sitio(null) }, /no tiene ningún pronóstico/],
  [{ calcula: null, pagina: sitio(0.77) }, /de hace 46 minutos/],
];

test('si todo anda, termina bien y lo dice', () => {
  for (const cual of ['callo', 'ensayo', 'ocupado']) {
    assert.deepEqual(revisa({ calcula: contesta(cual), pagina: sitio(0.75) }), { resultado: 'bien', dice: '', respaldo: cual, horas: 0.75 });
  }
  assert.equal(revisa({ calcula: null }).respaldo, 'sin respaldo');
});

test('un problema que dura avisa a la segunda vuelta y a la tercera, y después cada seis horas', () => {
  for (const [mundo, dice] of PROBLEMAS) {
    assert.deepEqual(avisos(() => mundo), [1, 2, 25, 49, 73], `${dice}`);
    assert.match(revisa(mundo).dice, dice, 'mientras no avisa, queda dicho en la salida');
    assert.match(revisa({ ...mundo, aMano: true }).error, dice, 'a mano se ve siempre');
  }
  assert.doesNotMatch(revisa({ calcula: contesta('envio', { titular: null }) }).dice, /NaN|Invalid|null/);
  assert.equal(revisa({ aMano: true }).resultado, 'bien');
});

test('el que va y viene no avisa cada vez que vuelve, y uno suelto no avisa', () => {
  const azar = (i) => (Math.imul(i + 1, 2654435761) >>> 16) % 100; // siempre los mismos, repartidos de 0 a 99
  const casos = [
    ['uno suelto cada diez', (i) => i % 10 === 0, 0, 0], ['dos sí y uno no', (i) => i % 3 < 2, 3, 7], ['tres sí y uno no', (i) => i % 4 < 3, 3, 7],
    ['dos sí y dos no', (i) => i % 4 < 2, 3, 7], ['la mitad, al azar', (i) => azar(i) < 50, 3, 9], ['dos seguidas cada tres horas', (i) => i % 12 < 2, 8, 8],
  ];
  for (const [nombre, mal, menos, mas] of casos) {
    const n = avisos((i) => (mal(i) ? ENVIO : {})).length;
    assert.ok(n >= menos && n <= mas, `${nombre}: ${n} al día`);
  }
});

test('avisa pronto aunque n8n se salte la vuelta en que tocaba, y si estuvo apagado empieza de nuevo', () => {
  assert.deepEqual(avisos((i) => (i === 1 ? null : FALLA), 24), [2]);
  assert.deepEqual(avisos((i) => (i > 0 && i < 30 ? null : FALLA), 40), [31, 32]);
});

test('dos problemas se dicen los dos, y el que empieza después avisa cuando le toca', () => {
  const dos = { calcula: contesta('falla', { hizo: 'envio', titular: '2026-12-29T02:00:00Z', fallas: ['no se pudo ordenar lo guardado: OSError'] }), pagina: sitio(1.1) };
  assert.match(revisa(dos).dice, /no se pudo ordenar.*Google dejó de enviar.*21:00 del 28\/12.*hace 66 minutos/);
  assert.deepEqual(avisos((i) => (i < 5 ? FALLA : { ...FALLA, pagina: sitio(1.1) }), 24), [1, 2, 6, 7]);
});

test('no trae claves, corre entre las vueltas de Google y se importa apagado', () => {
  assert.equal(flujo.active, false);
  assert.ok(flujo.nodes.every((n) => !n.credentials) && !/token|bearer|authorization/i.test(JSON.stringify(flujo).replace('falta TABLERO_INGESTA_TOKEN', '')));
  const minutos = nodo('Cada 15 minutos').parameters.rule.interval[0].expression.split(' ')[0].split(',').map(Number);
  const google = readFileSync(new URL('../../nube/tormentas/instala.sh', import.meta.url), 'utf8').match(/(\d+)-59\/15 \* \* \* \*/)[1];
  assert.deepEqual(minutos.map((m) => m % 15), Array(4).fill(minutos[0] % 15));
  assert.ok(minutos[0] - Number(google) >= 5, 'la de Google ya terminó');
});

test('la página se pide sin pasar por la copia de un minuto, y la dirección aguanta con barra o sin ella', () => {
  const url = nodo('Mirar el sitio').parameters.url.replace(/^=\{\{|\}\}$/g, '');
  for (const s of ['https://x.pe', 'https://x.pe/']) {
    assert.match(new Function('$', `return ${url}`)(() => ({ first: () => ({ json: { sitio: s } }) })), /^https:\/\/x\.pe\/api\/tablero\/salud\?t=\d+$/);
  }
});
