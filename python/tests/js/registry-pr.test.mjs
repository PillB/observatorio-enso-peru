// El issue que pide el PR del registro medido (.github/scripts/registry-pr.cjs) con un `github` de mentira.
import assert from 'node:assert/strict';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';

const { run } = createRequire(import.meta.url)('../../../.github/scripts/registry-pr.cjs');
const RAMA = 'bot/registry-pr/main';

function mundo(issues = [], lista = '') {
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
  const RUNNER_TEMP = mkdtempSync(join(tmpdir(), 'registry-pr-'));
  if (lista) writeFileSync(join(RUNNER_TEMP, 'registry-restricted.md'), lista);
  const corre = (PR_BRANCH, runId = 9) => run({
    github, core: { warning() {} }, env: { RUNNER_TEMP, PR_BRANCH },
    context: { repo: { owner: 'o', repo: 'r' }, ref: 'refs/heads/main', serverUrl: 'https://github.com', runId },
  });
  return { corre, hechos, comentarios, issues };
}
const enlace = (body) => new URL(body.match(/\[Abrir el pull request\]\(([^)\s]+)\)/)[1]);

test('abre un issue con el enlace que abre el PR y lo cierra al fusionarlo', async () => {
  const m = mundo();
  await m.corre(RAMA);
  const [issue] = m.issues;
  assert.deepEqual(issue.labels, ['incidente-datos']);  // la etiqueta que avisa por correo
  const url = enlace(issue.body);
  assert.equal(url.origin + url.pathname, `https://github.com/o/r/compare/main...${RAMA}`);
  assert.equal(url.searchParams.get('quick_pull'), '1');
  assert.equal(url.searchParams.get('body'), `Closes #${issue.number}`);
  assert.match(issue.body, /actions\/runs\/9/);
  assert.doesNotMatch(issue.body, /No conviene dejarlo/);
  // El correo de GitHub lleva el cuerpo de la creación: tiene que servir sin la segunda escritura.
  assert.equal(enlace(m.hechos[0][1]).pathname, url.pathname);
  assert.doesNotMatch(m.hechos[0][1], /undefined/);
});

test('la semana siguiente actualiza el mismo issue y lo dice', async () => {
  const m = mundo();
  await m.corre(RAMA, 9);
  await m.corre(RAMA, 10);
  assert.equal(m.issues.length, 1);
  assert.match(m.issues[0].body, /actions\/runs\/10/);
  assert.equal(m.comentarios.length, 1);
  assert.match(m.comentarios[0], /actions\/runs\/10/);
});

test('lo que la medición restringe por robots.txt sale en el issue como urgente', async () => {
  const m = mundo([], '- `https://a.example/feed`: robots.txt no permite la ruta\n');
  await m.corre(RAMA);
  assert.match(m.issues[0].body, /No conviene dejarlo[^]*https:\/\/a\.example\/feed/);
});

test('si la corrida escribió en la principal, cierra el que quedó y nada más', async () => {
  const otros = [{ number: 1, state: 'open', labels: ['incidente-datos'], body: '<!-- enso-fp:registry-gate -->' }];
  const m = mundo(otros);
  await m.corre('');
  assert.deepEqual(m.hechos, []);
  await m.corre(RAMA);
  const { number } = m.issues[1];
  m.hechos.length = 0;
  await m.corre('');
  assert.deepEqual(m.hechos, [['comenta', number], ['closed', number]]);
  assert.equal(m.issues[0].state, 'open');
});
