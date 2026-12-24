// El issue que pide el PR del registro medido (.github/scripts/registry-pr.cjs) con un `github` de mentira.
import assert from 'node:assert/strict';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';

const { run } = createRequire(import.meta.url)('../../../.github/scripts/registry-pr.cjs');
const RAMA = 'bot/registry-pr/main';

function mundo(issues = []) {
  const hechos = [], comentarios = [];
  const github = { rest: { issues: {
    listForRepo: async (p) => ({ data: issues.filter((i) => i.state === p.state && i.labels.includes(p.labels)) }),
    create: async (p) => {
      const nuevo = { number: 41 + issues.length, state: 'open', title: p.title, body: p.body, labels: p.labels };
      issues.push(nuevo);
      hechos.push(['abre', p.body]);
      return { data: nuevo };
    },
    createComment: async (p) => { hechos.push(['comenta', p.issue_number]); comentarios.push(p.body); },
    update: async ({ owner, repo, issue_number, ...p }) => { hechos.push([p.state || 'escribe', issue_number]); Object.assign(issues.find((i) => i.number === issue_number), p); },
  } } };
  const corre = ({ PR_BRANCH = RAMA, GATE = '', runId = 9, lista = '' } = {}) => {
    const RUNNER_TEMP = mkdtempSync(join(tmpdir(), 'registry-pr-'));
    if (lista) writeFileSync(join(RUNNER_TEMP, 'registry-restricted.md'), lista);
    return run({
      github, core: { warning() {} }, env: { RUNNER_TEMP, PR_BRANCH, GATE },
      context: { repo: { owner: 'o', repo: 'r' }, ref: 'refs/heads/main', serverUrl: 'https://github.com', runId },
    });
  };
  return { corre, hechos, comentarios, issues };
}
const LISTA = '- `https://a.example/feed`: robots.txt no permite la ruta\n';
const enlace = (body) => new URL(body.match(/\[Abrir el pull request\]\(([^)\s]+)\)/)[1]);

test('abre un issue con el enlace que abre el PR y lo cierra al fusionarlo', async () => {
  const m = mundo();
  await m.corre({ lista: LISTA });
  const [issue] = m.issues;
  assert.deepEqual(issue.labels, ['incidente-datos']);  // la etiqueta que avisa por correo
  const url = enlace(issue.body);
  assert.equal(url.origin + url.pathname, `https://github.com/o/r/compare/main...${RAMA}`);
  assert.equal(url.searchParams.get('quick_pull'), '1');
  assert.equal(url.searchParams.get('body'), `Closes #${issue.number}`);
  assert.match(issue.body, /actions\/runs\/9/);
  // El correo de GitHub lleva el cuerpo de la creación: dice lo urgente y no da un enlace que dejaría el issue abierto.
  const correo = m.hechos[0][1];
  assert.match(correo, /No conviene dejarlo[^]*https:\/\/a\.example\/feed/);
  assert.doesNotMatch(correo, /quick_pull|se cierra con él|undefined/);
});

test('la semana siguiente actualiza el mismo issue y avisa con un comentario completo', async () => {
  const m = mundo();
  await m.corre();
  assert.doesNotMatch(m.issues[0].body, /No conviene dejarlo/);
  await m.corre({ runId: 10, lista: LISTA });
  assert.equal(m.issues.length, 1);
  assert.equal(m.comentarios.length, 1);
  for (const texto of [m.issues[0].body, m.comentarios[0]]) {
    assert.match(texto, /actions\/runs\/10/);
    assert.match(texto, /No conviene dejarlo[^]*https:\/\/a\.example\/feed/);
    assert.equal(enlace(texto).searchParams.get('body'), `Closes #${m.issues[0].number}`);
  }
});

test('si una semana no pasa las pruebas, el issue abierto dice que la rama lleva solo las restricciones', async () => {
  const m = mundo();
  await m.corre();
  assert.match(m.issues[0].body, /registro nuevo entero, que pasa las pruebas/);
  await m.corre({ GATE: 'failure', lista: LISTA });
  for (const texto of [m.issues[0].body, m.comentarios[0]]) {
    assert.match(texto, /lleva solo lo que la medición restringe/);
    assert.doesNotMatch(texto, /que pasa las pruebas/);
  }
});

test('si la corrida escribió en la principal, cierra el que quedó y nada más', async () => {
  const otros = [{ number: 1, state: 'open', labels: ['incidente-datos'], body: '<!-- enso-fp:registry-gate -->' }];
  const m = mundo(otros);
  await m.corre({ PR_BRANCH: '' });
  assert.deepEqual(m.hechos, []);
  await m.corre();
  const { number } = m.issues[1];
  m.hechos.length = 0;
  await m.corre({ PR_BRANCH: '' });
  assert.deepEqual(m.hechos, [['comenta', number], ['closed', number]]);
  assert.equal(m.issues[0].state, 'open');
});
