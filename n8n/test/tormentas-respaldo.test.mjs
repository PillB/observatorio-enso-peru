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

/** Corre «Revisar» a una hora UTC. Devuelve lo que diría su salida, con ``error`` si falla. */
function revisa({ calcula = contesta('callo'), pagina = sitio(0.2), hora = '03:25', aMano = false } = {}) {
  const nodos = { Configuración: { calcula: 'http://tormentas:8080/vuelta' }, [CALCULA]: calcula };
  const $ = (n) => ({ isExecuted: nodos[n] !== null, first: () => ({ json: nodos[n] }) });
  class Reloj extends Date { constructor(...a) { super(...(a.length ? a : [`2026-12-29T${hora}:07Z`])); } }
  const corre = new Function('$', '$input', '$execution', 'Date', nodo('Revisar').parameters.jsCode);
  try {
    return corre($, { first: () => ({ json: pagina }) }, { mode: aMano ? 'test' : 'production' }, Reloj)[0].json;
  } catch (e) { return { error: e.message }; }
}
/** En cuáles de las vueltas de un día avisa un problema que empieza en la primera. ``en(i)`` arma lo que se ve en la vuelta ``i`` (desde 1). */
const avisos = (en, vueltas = 96) => Array.from({ length: vueltas }, (_, i) => i + 1).filter((i) => {
  const minutos = 10 + 15 * (i - 1) + 60; // empieza a la 01:10 UTC
  const hora = `${String(Math.floor(minutos / 60) % 24).padStart(2, '0')}:${String(minutos % 60).padStart(2, '0')}`;
  return revisa({ ...en(i), hora }).error;
});
const horasEntre = (l) => l.slice(1).map((x, i) => (x - l[i]) / 4);

test('si todo anda, termina bien y lo dice', () => {
  for (const cual of ['callo', 'ensayo', 'ocupado']) {
    assert.deepEqual(revisa({ calcula: contesta(cual) }), { resultado: 'bien', dice: '', respaldo: cual, horas: 0.2 });
  }
  assert.equal(revisa({ calcula: null }).respaldo, 'sin respaldo');
});

test('un problema que dura avisa a la segunda vuelta y después cada seis horas, no cada quince minutos', () => {
  for (const [cual, dice] of [['falla', /El respaldo falló: no se pudo enviar: HTTP 401/], ['envio', /Google dejó de enviar .* La última imagen que envió otro es la de las \d\d:\d\d del \d\d\/12$/]]) {
    const l = avisos((seguidas) => ({ calcula: contesta(cual, { seguidas }) }));
    assert.deepEqual(l, [2, 26, 50, 74], cual);
    assert.match(revisa({ calcula: contesta(cual, { seguidas: 2 }) }).error, dice);
    assert.match(revisa({ calcula: contesta(cual, { seguidas: 3 }) }).dice, dice, 'mientras tanto queda dicho en la salida');
  }
  assert.doesNotMatch(revisa({ calcula: contesta('envio', { seguidas: 2, titular: null }) }).error, /NaN|Invalid|null/);
});

test('una página vieja avisa aunque el respaldo diga que todo va bien, y también sin respaldo', () => {
  for (const calcula of [contesta('callo'), contesta('ocupado'), null]) {
    const l = avisos((i) => ({ calcula, pagina: sitio(0.8 + i / 4) }));
    assert.equal(l[0], 1, 'pasa de una hora en la primera vuelta');
    assert.ok(horasEntre(l).every((h) => h >= 5.75 || h === 0.25) && l.length <= 8, `${l}`);
    assert.match(revisa({ calcula, pagina: sitio(1.02) }).error, /de hace 61 minutos/);
    assert.equal(revisa({ calcula, pagina: sitio(1) }).resultado, 'bien');
  }
});

test('la primera vuelta que ve la página vieja es la que avisa, caiga donde caiga', () => {
  for (let c = 76; c <= 101; c++) { // centésimas de hora, como las da el sitio
    const vueltas = [0, 25, 50].map((mas) => revisa({ pagina: sitio((c + mas) / 100) }));
    const primera = vueltas.find((v) => v.error || v.dice);
    assert.ok(primera.error, `empezando en ${c} centésimas`);
  }
});

test('un contenedor o un sitio que no contesta avisa cuatro veces al día, y el motivo llega entero', () => {
  const caidas = [
    [{ calcula: { error: { message: 'getaddrinfo ENOTFOUND tormentas' } } }, /no contesta en http:\/\/tormentas:8080\/vuelta: getaddrinfo ENOTFOUND/],
    [{ calcula: { error: { level: 'info', description: 'The target 172.18.0.2 is not allowed.' } } }, /vuelta: The target 172\.18\.0\.2 is not allowed/],
    [{ calcula: { statusCode: 404, data: '{"error":"solo hay POST /vuelta"}' } }, /no contesta .*: HTTP 404/],
    [{ calcula: { statusCode: 200, data: '<html>' } }, /no contesta/],
    [{ pagina: { error: { message: 'connect ETIMEDOUT' } } }, /El sitio no dice cómo va .*ETIMEDOUT/],
    [{ pagina: { statusCode: 503, data: '{"error":"La base no responde."}' } }, /HTTP 503/],
    [{ pagina: { statusCode: 200, data: 'Just a moment' } }, /El sitio no dice/],
    [{ pagina: sitio(null) }, /no tiene ningún pronóstico/],
  ];
  for (const [mundo, dice] of caidas) {
    const l = avisos(() => mundo);
    assert.equal(l.length, 4, `${dice}`);
    assert.deepEqual(horasEntre(l), [6, 6, 6]);
    assert.match(revisa({ ...mundo, aMano: true }).error, dice, 'a mano se ve siempre');
  }
});

test('a mano falla siempre que haya un problema, y no cuando no lo hay', () => {
  assert.match(revisa({ calcula: contesta('falla', { seguidas: 9 }), aMano: true }).error, /El respaldo falló/);
  assert.equal(revisa({ aMano: true }).resultado, 'bien');
});

test('dos problemas a la vez se dicen los dos', () => {
  assert.match(revisa({ calcula: contesta('falla', { seguidas: 7 }), pagina: sitio(1.1) }).error, /El respaldo falló.*hace 66 minutos/);
});

test('no trae claves, corre entre las vueltas de Google y se importa apagado', () => {
  assert.equal(flujo.active, false);
  assert.ok(flujo.nodes.every((n) => !n.credentials) && !/token|bearer|authorization/i.test(JSON.stringify(flujo)));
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
