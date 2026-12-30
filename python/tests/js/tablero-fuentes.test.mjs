// La incidencia de las fuentes atrasadas (.github/scripts/tablero-fuentes.cjs) con un `github` de mentira.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { test } from 'node:test';

const { run, cuerpo, MARCA } = createRequire(import.meta.url)('../../../.github/scripts/tablero-fuentes.cjs');
const context = { repo: { owner: 'o', repo: 'r' } };
const a = (fuente, mas = {}) => ({ fuente, institucion: 'SENAMHI', producto: `Capa ${fuente}`, url: 'https://x.test/', causa: 'institucion',
  dice: 'no muestra nada más nuevo', desde: '2026-12-28T18:00:00Z', ultimo: '2026-12-27T05:00:00Z', ...mas });

function mundo(issues = []) {
  const hechos = [], dichos = [];
  const github = { rest: { issues: {
    listForRepo: async () => ({ data: issues.filter((i) => i.state !== 'closed') }),
    create: async (p) => { hechos.push('abre'); issues.push({ number: 9, ...p }); },
    createComment: async (p) => { hechos.push('comenta'); dichos.push(p.body); },
    update: async (p) => { hechos.push(p.state ?? 'reescribe'); Object.assign(issues.find((i) => i.number === p.issue_number), p); },
  } } };
  const corre = async (atrasos, filas = []) => {
    hechos.length = 0;
    await run({ github, context, core: { info() {}, warning() {} }, env: { RUNNER_TEMP: '/t' }, lee: () => JSON.stringify({ atrasos, filas }) });
    return [...hechos];
  };
  return { corre, dichos, issues };
}

test('una sola incidencia: se abre, calla si nada cambia, comenta la que se suma y se cierra', async () => {
  const m = mundo([{ number: 3, body: 'otra cosa <!-- enso-fp:tablero-callado -->' }]);
  assert.deepEqual(await m.corre([]), []);
  assert.deepEqual(await m.corre([a('q')]), ['abre']);
  assert.deepEqual(m.issues[1].labels, ['incidente-datos']);
  assert.deepEqual(await m.corre([a('q')]), []);
  assert.deepEqual(await m.corre([a('q'), a('mtc')]), ['reescribe', 'comenta']);
  assert.match(m.dichos[0], /Capa mtc/);
  assert.doesNotMatch(m.dichos[0], /Capa q/);
  assert.deepEqual(await m.corre([a('mtc')]), ['reescribe'], 'la que vuelve sale de la lista sin otro aviso');
  assert.deepEqual(await m.corre([]), ['comenta', 'closed']);
  assert.equal(m.issues[0].state, undefined, 'las demás incidencias no se tocan');
});

test('lo nuestro va primero y cinco capas del mismo aviso son una línea', () => {
  const texto = cuerpo([a('q1'), a('q2'), a('q3', { desde: '2026-12-28T20:00:00Z' }), a('sinadef', { causa: 'nuestro', ultimo: null })]);
  assert.equal(texto.match(/^- /gm).length, 3);
  assert.match(texto, /Capa q1 \(`q1`\); Capa q2 \(`q2`\)\. no muestra/);
  assert.ok(texto.indexOf('Falta un paso nuestro') < texto.indexOf('La institución no publica'));
  assert.doesNotMatch(texto, /No se pudo leer/);
  assert.match(texto, /Falta desde el 28\/12, 13:00; último dato: ninguno/);
});

test('lo que escribe una página de afuera no menciona a nadie, no cierra la marca ni se cuela como lista', () => {
  const texto = cuerpo([a('q', { dice: 'x @alguien <!-- fuentes:mtc -->\n- **otra** [ven](http://mal)' })]);
  assert.doesNotMatch(texto, /@alguien|\]\(http/);
  assert.equal(texto.match(/<!-- fuentes:/g).length, 1);
  assert.equal(texto.match(/^- /gm).length, 1);
  assert.ok(texto.endsWith(MARCA));
});

test('sin un reporte legible no se abre ni se cierra nada', async () => {
  const issues = [{ number: 9, body: MARCA }], m = mundo(issues);
  await assert.rejects(m.corre(undefined), /no trae la lista/);
  assert.equal(issues[0].state, undefined);
});

const fila = (mas = {}) => ({ fuente: 'senamhi-rios', institucion: 'SENAMHI', producto: 'Estaciones', url: 'https://x.test/r', que: 'ya no viene',
  desde: '2026-12-29T15:30:11Z', cuantas: 1, cuales: ['Umbral del río, Tocache (San Martín)'], ...mas });

test('una fila perdida en una fuente al día abre la incidencia, dice cuál y qué hacer', async () => {
  const m = mundo();
  assert.deepEqual(await m.corre([], [fila({ cuantas: 12, cuales: ['A', 'B'] })]), ['abre']);
  const texto = m.issues[0].body;
  assert.match(texto, /### Filas que faltan o no cuadran/);
  assert.match(texto, /\*\*SENAMHI\*\*, Estaciones \(`senamhi-rios`\): ya no viene\. A; B y 10 más\. Desde el 29\/12, 10:30\. Abrir el enlace .*https:\/\/x\.test\/r/);
  assert.deepEqual(await m.corre([], [fila({ cuantas: 12, cuales: ['A', 'B'] })]), [], 'no repite');
  assert.deepEqual(await m.corre([], [fila({ cuantas: 12, cuales: ['A', 'B'] }), fila({ que: 'no suma', cuales: ['vias: 52 y 50'] })]), ['reescribe', 'comenta']);
  assert.match(m.dichos[0], /no suma\. vias: 52 y 50\./);
  assert.doesNotMatch(m.dichos[0], /ya no viene/, 'solo comenta lo que se suma');
  assert.deepEqual(await m.corre([], []), ['comenta', 'closed']);
});

test('si las filas no se pudieron revisar, la incidencia no se cierra', async () => {
  const m = mundo();
  await m.corre([], [fila(), fila({ que: 'volvió a una fecha anterior' })]);
  assert.deepEqual(await m.corre([], null), ['reescribe']);
  assert.match(m.issues[0].body, /Sin revisar\*\*, esta corrida no lo pudo comprobar \(`senamhi-rios`\): ya no viene/);
  assert.match(m.issues[0].body, /fila:senamhi-rios:volvió-a-una-fecha-anterior/);
  assert.deepEqual(await m.corre([], [fila(), fila({ que: 'volvió a una fecha anterior' })]), ['reescribe'], 'al volver no las cuenta como nuevas');
  assert.deepEqual(await mundo().corre([], null), [], 'sin nada anotado tampoco inventa una');
});
