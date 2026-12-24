// Pruebas de scripts/review/verdict.mjs: el lector del bloque REVIEW-RESULT y la regla que junta corridas repetidas.
// Los ejemplos están escritos a mano; las salidas de revisores de verdad están en ../fixtures/review/.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { combineRuns, parseVerdict } from '../../../scripts/review/verdict.mjs';

const TOOL = fileURLToPath(new URL('../../../scripts/review/verdict.mjs', import.meta.url));
const REAL = new URL('../fixtures/review/', import.meta.url);

const CARD_OK = { role: 'SEC', gate: 'G3b', artifact: '8175908', 'prompt-version': '1.2' };
const block = (verdict, extra = '', findings = [], card = CARD_OK) => [
  'notes the reviewer wrote first', 'REVIEW-RESULT v1', `role: ${card.role}`, `gate: ${card.gate}`,
  `artifact: ${card.artifact}`, `prompt-version: ${card['prompt-version']}`, `verdict: ${verdict}`, extra,
  `findings: ${findings.length}`, ...findings, 'END-REVIEW-RESULT',
].filter(Boolean).join('\n');
const F = '- [in-scope] high | lockfile pinned (bug bar 3) | package.json:12 adds ^ | pin the version';
const VETO = block('VETO', 'scope: bug bar 3', [F]);
const outcome = (texts, card = CARD_OK) => combineRuns(texts, card).outcome;

test('well-formed results parse, including CRLF line endings', () => {
  assert.equal(parseVerdict(block('APPROVE')).verdict, 'APPROVE');
  assert.equal(parseVerdict(VETO).findings.length, 1);
  assert.equal(parseVerdict(VETO.replace(/\n/g, '\r\n') + '\r\n').ok, true);
});

// Listas literales, no REQUIRED ni CARD: una prueba que lee la constante que revisa no ve que cambie.
const KEYS = ['role', 'gate', 'artifact', 'prompt-version', 'verdict', 'findings'];
const MALFORMED = [
  ['', /0 result blocks/],
  [block('APPROVE') + '\n' + block('APPROVE'), /2 result blocks/],
  [block('APPROVE') + '\nverdict: APPROVE', /text after/],
  [VETO.replace('findings: 1', 'verdict: APPROVE\nfindings: 1'), /repeated key "verdict"/],
  [block('LGTM'), /unknown verdict/],
  [block('VETO', '', [F]), /VETO needs a scope/],
  [block('VETO', 'scope: x', [F.replace('in-scope', 'out-of-scope')]), /VETO needs .* in-scope finding/],
  [block('APPROVE').replace('8175908', 'main'), /not a commit SHA/],
  [block('APPROVE').replace('findings: 0', 'findings: 2'), /findings says 2, lists 0/],
  [block('APPROVE', '', ['- [in-scope] high | no evidence']), /bad finding line/],
  [block('APPROVE', '', [F.replace('high', 'blocker')]), /bad finding line/],
  [block('APPROVE', '', [F.replace('in-scope', 'maybe')]), /bad finding line/],
  ...KEYS.map((k) => [block('APPROVE').replace(new RegExp(`^${k}: .*\\n`, 'm'), ''), new RegExp(`missing ${k}`)]),
];

test('each malformed result fails closed with a reason', () => {
  for (const [text, reason] of MALFORMED) {
    const r = parseVerdict(text);
    assert.equal(r.ok, false, text);
    assert.match(r.reason, reason);
  }
});

test('combining runs never turns a broken, missing or off-card run into approval', () => {
  const ok3 = [block('APPROVE'), block('APPROVE'), block('APPROVE')];
  assert.equal(outcome(ok3), 'APPROVE');
  for (const runs of [[], ['timed out'], [block('APPROVE'), 'timed out']]) assert.equal(outcome(runs), 'NOT REVIEWED');
  for (const [key, value] of [['role', 'X9'], ['gate', 'X9'], ['artifact', 'abcdef1'], ['prompt-version', 'X9']]) {
    assert.equal(outcome([block('APPROVE', '', [], { ...CARD_OK, [key]: value })]), 'NOT REVIEWED', key);
  }
  assert.throws(() => combineRuns(ok3), /card needs/);
});

test('one vetoing run is sent to verification, not outvoted or hidden by a broken run', () => {
  assert.equal(outcome([block('APPROVE'), VETO, block('APPROVE')]), 'VERIFY VETO');
  assert.equal(outcome([VETO, '']), 'VERIFY VETO');
});

test('disagreeing runs resolve to the most severe verdict', () => {
  assert.equal(outcome([block('APPROVE'), block('ADVICE ONLY')]), 'ADVICE ONLY');
  assert.equal(outcome([block('ADVICE ONLY'), block('APPROVE WITH CHANGES'), block('APPROVE')]), 'APPROVE WITH CHANGES');
  assert.equal(outcome([block('ADVICE ONLY'), block('ADVICE ONLY')]), 'ADVICE ONLY');
  assert.equal(outcome([block('APPROVE'), block('APPROVE WITH CHANGES')]), 'APPROVE WITH CHANGES');
  assert.equal(outcome([block('APPROVE', '', [F])]), 'APPROVE WITH CHANGES');
  assert.equal(outcome([block('APPROVE', '', [F.replace('in-scope', 'out-of-scope')])]), 'APPROVE');
});

test('advice does not close a gate for a role that decides, vetoes or approves there', () => {
  const advice = [block('ADVICE ONLY')];
  for (const level of ['D', 'V', 'A']) assert.equal(outcome(advice, { ...CARD_OK, level }), 'NOT REVIEWED', level);
  assert.equal(outcome(advice, { ...CARD_OK, level: 'C' }), 'ADVICE ONLY');
  assert.equal(outcome([block('APPROVE')], { ...CARD_OK, level: 'V' }), 'APPROVE');
});

test('a veto counts only from a role that decides or vetoes there', () => {
  for (const level of ['D', 'V']) assert.equal(outcome([VETO], { ...CARD_OK, level }), 'VERIFY VETO', level);
  for (const level of ['A', 'S', 'C']) assert.equal(outcome([VETO], { ...CARD_OK, level }), 'NOT REVIEWED', level);
});

function cli(texts, args = ['--role', 'SEC', '--gate', 'G3b', '--artifact', '8175908', '--prompt-version', '1.2']) {
  const dir = mkdtempSync(join(tmpdir(), 'verdict-'));
  try {
    const files = texts.map((t, i) => join(dir, `run${i}.txt`));
    files.forEach((p, i) => writeFileSync(p, texts[i]));
    return spawnSync(process.execPath, [TOOL, ...args, ...files], { encoding: 'utf8' });
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

test('the command exits 0, 1 or 2 so a script cannot read "not reviewed" as approval', () => {
  assert.equal(cli([block('APPROVE')]).status, 0);
  const veto = cli([VETO, block('APPROVE')]);
  assert.equal(veto.status, 1);
  assert.deepEqual(JSON.parse(veto.stdout).findings, [F]);
  assert.equal(cli(['the reviewer crashed']).status, 2);
  assert.equal(cli([]).status, 2);
  const noCard = cli([block('APPROVE')], ['--role', 'SEC']);
  assert.equal(noCard.status, 2);
  assert.match(noCard.stderr, /card needs/);
});

test('recorded outputs of real reviewer sessions parse and match their card', () => {
  const cards = JSON.parse(readFileSync(new URL('cards.json', REAL), 'utf8'));
  assert.ok(cards.length > 0);
  assert.deepEqual(readdirSync(REAL).filter((n) => n.endsWith('.txt')).sort(), cards.map((c) => c.file).sort());
  for (const { file, card, expected } of cards) {
    const text = readFileSync(new URL(file, REAL), 'utf8');
    assert.equal(combineRuns([text], card).outcome, expected, file);
  }
});
