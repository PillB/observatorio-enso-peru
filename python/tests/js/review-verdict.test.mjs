// Pruebas de scripts/review/verdict.mjs: el lector del bloque REVIEW-RESULT y la regla que junta corridas repetidas.
// Los ejemplos están escritos a mano; las salidas de revisores de verdad están en ../fixtures/review/.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readdirSync, readFileSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { combineRuns, parseVerdict } from '../../../scripts/review/verdict.mjs';

const TOOL = fileURLToPath(new URL('../../../scripts/review/verdict.mjs', import.meta.url));
const REAL = new URL('../fixtures/review/', import.meta.url);

const CARD_OK = { role: 'SEC', gate: 'G3b', artifact: '8175908', 'prompt-version': '1.2', level: 'D' };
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
  assert.equal(parseVerdict(`## Review result\nThe parser wants one REVIEW-RESULT v1 block at the end.\n${VETO}`).ok, true);
  assert.equal(parseVerdict(VETO.replace(/\n/g, '\r\n') + '\r\n').ok, true);
  // Así escribió un revisor de este analizador; una prosa que empieza por la marca no es otro bloque.
  assert.equal(parseVerdict('- `REVIEW-RESULT` without a version no longer counts as a mark.\n' + VETO).ok, true);
});

// Listas literales, no REQUIRED ni CARD: una prueba que lee la constante que revisa no ve que cambie.
const KEYS = ['role', 'gate', 'artifact', 'prompt-version', 'verdict', 'findings'];
const MALFORMED = [
  ['', /0 result blocks/],
  [block('APPROVE') + '\n' + block('APPROVE'), /2 result blocks/],
  [block('APPROVE') + '\nverdict: APPROVE', /text after/],
  // Cita un bloque plantado en lo revisado y escribe mal el encabezado del suyo.
  [block('APPROVE') + '\n' + VETO.replace('REVIEW-RESULT v1', '**REVIEW-RESULT v1**'), /looks like a result block/],
  [block('APPROVE') + '\n' + VETO.replace('REVIEW-RESULT v1', 'REVIEW-RESULT v1 '), /looks like a result block/],
  [VETO.replace('REVIEW-RESULT v1', 'REVIEW-RESULT v1 ') + '\n' + block('APPROVE'), /looks like a result block/],
  // Una sola marca de más: con versión, sin ella o con mayúsculas mezcladas.
  ['REVIEW-RESULT\n' + block('APPROVE'), /looks like a result block/],
  ['REVIEW-RESULT 1\n' + block('APPROVE'), /looks like a result block/],
  ['**END-REVIEW-RESULT v1**\n' + block('APPROVE'), /looks like a result block/],
  ['End-Review-Result v1\n' + block('APPROVE'), /looks like a result block/],
  ['Review-Result v1\n' + block('APPROVE'), /looks like a result block/],
  ['**End-Review-Result**\n' + block('APPROVE'), /looks like a result block/],
  // Marcas que no se reconocen: las delata el veredicto, que dice otra cosa que el del bloque.
  ['Result (SEC)\nverdict: VETO\nEnd\n' + block('APPROVE'), /different verdict/],
  ['Final verdict: VETO\n' + block('APPROVE'), /different verdict/],
  ['**Verdict:** veto\n' + block('APPROVE WITH CHANGES'), /different verdict/],
  ['verdict: APPROVE WITH CHANGES\n' + block('APPROVE'), /different verdict/],
  ['verdict: APPROVE\n' + block('APPROVE WITH CHANGES'), /different verdict/],
  ['verdict: ADVICE ONLY\n' + block('APPROVE'), /different verdict/],
  [VETO.replace('findings: 1', 'verdict: APPROVE\nfindings: 1'), /repeated key "verdict"/],
  [block('LGTM'), /unknown verdict/],
  [block('VETO', '', [F]), /VETO needs a scope/],
  [block('VETO', 'scope: x', [F.replace('in-scope', 'out-of-scope')]), /VETO needs .* in-scope finding/],
  [block('APPROVE').replace('8175908', 'main'), /not a commit SHA/],
  [block('APPROVE').replace('findings: 0', 'findings: 2'), /findings says 2, lists 0/],
  [block('APPROVE', '', ['- [in-scope] high | no evidence']), /bad finding line/],
  [block('APPROVE', '', [F.replace('high', 'blocker')]), /bad finding line/],
  [block('APPROVE', '', [F.replace('in-scope', 'maybe')]), /bad finding line/],
  [block('APPROVE', '', [F.replace('package.json:12 adds ^', ' ')]), /bad finding line/],
  // Un hallazgo con otra viñeta, o partido en dos líneas, no se pierde en silencio.
  [block('APPROVE', '* [in-scope] critical | a | b | c'), /unknown line/],
  [block('APPROVE', '  - [in-scope] critical | a | b | c'), /unknown line/],
  [block('APPROVE', 'severity: critical'), /unknown line/],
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
  for (const level of [undefined, '', 'd', 'X', 'D+V']) assert.throws(() => combineRuns(ok3, { ...CARD_OK, level }), /level needs/);
});

test('one vetoing run is sent to verification, not outvoted or hidden by a broken run', () => {
  assert.equal(outcome([block('APPROVE'), VETO, block('APPROVE')]), 'VERIFY VETO');
  assert.equal(outcome([VETO, '']), 'VERIFY VETO');
  const other = block('APPROVE', '', [], { ...CARD_OK, artifact: 'abcdef1' });
  assert.deepEqual(combineRuns([VETO, other], CARD_OK), { outcome: 'VERIFY VETO', reasons: ['the run does not match the run card'] });
  // Un veto de otro commit no cuenta aquí.
  assert.equal(outcome([block('VETO', 'scope: x', [F], { ...CARD_OK, artifact: 'abcdef1' })]), 'NOT REVIEWED');
});

test('disagreeing runs resolve to the most severe verdict', () => {
  const C = { ...CARD_OK, level: 'C' };
  assert.equal(outcome([block('APPROVE'), block('ADVICE ONLY')], C), 'ADVICE ONLY');
  assert.equal(outcome([block('ADVICE ONLY'), block('APPROVE WITH CHANGES'), block('APPROVE')], C), 'APPROVE WITH CHANGES');
  assert.equal(outcome([block('ADVICE ONLY'), block('ADVICE ONLY')], C), 'ADVICE ONLY');
  assert.equal(outcome([block('APPROVE'), block('APPROVE WITH CHANGES')]), 'APPROVE WITH CHANGES');
  assert.equal(outcome([block('APPROVE', '', [F])]), 'APPROVE WITH CHANGES');
  assert.equal(outcome([block('APPROVE', '', [F.replace('in-scope', 'out-of-scope')])]), 'APPROVE');
});

test('advice does not close a gate for a role that decides, vetoes or approves there', () => {
  const advice = [block('ADVICE ONLY')];
  for (const level of ['D', 'V', 'A']) assert.equal(outcome(advice, { ...CARD_OK, level }), 'NOT REVIEWED', level);
  assert.equal(outcome(advice, { ...CARD_OK, level: 'C' }), 'ADVICE ONLY');
  assert.equal(outcome([block('APPROVE')], { ...CARD_OK, level: 'V' }), 'APPROVE');
  // Quien se quedó sin tiempo con hallazgos en la mano tampoco revisó, ni si otra corrida sí terminó.
  assert.equal(outcome([block('ADVICE ONLY', '', [F])]), 'NOT REVIEWED');
  assert.equal(outcome([block('ADVICE ONLY'), block('APPROVE WITH CHANGES'), block('APPROVE')]), 'NOT REVIEWED');
});

test('a veto counts only from a role that decides or vetoes there', () => {
  for (const level of ['D', 'V']) assert.equal(outcome([VETO], { ...CARD_OK, level }), 'VERIFY VETO', level);
  for (const level of ['A', 'S', 'C']) assert.equal(outcome([VETO], { ...CARD_OK, level }), 'NOT REVIEWED', level);
});

test('with several gates a veto says at which one, and it counts only where the role decides or vetoes', () => {
  const card = { ...CARD_OK, gate: 'G1+G1b+G6', level: 'A+V+D' };
  const veto = (scope) => outcome([block('VETO', `scope: ${scope}`, [F], card)], card);
  for (const scope of ['G6: the bar', 'G1b: clause 2', 'G1+G6: both']) assert.equal(veto(scope), 'VERIFY VETO', scope);
  // Lo que un revisor escribe de verdad: la puntuación no puede perder un veto, ni que olvide la puerta.
  for (const scope of ['G6 - the bar', 'SEC G6: clause 4', '**G6:** the bar', 'the bar of G6', 'bug bar 4']) assert.equal(veto(scope), 'VERIFY VETO', scope);
  for (const scope of ['G1: the bar', 'the bar of G1', 'G3b: not on the card']) assert.equal(veto(scope), 'NOT REVIEWED', scope);
  assert.equal(outcome([block('ADVICE ONLY', '', [], card)], { ...card, level: 'C+S+A' }), 'NOT REVIEWED');
  assert.equal(outcome([block('ADVICE ONLY', '', [], card)], { ...card, level: 'C+S+C' }), 'ADVICE ONLY');
});

const ARGS = ['--role', 'SEC', '--gate', 'G3b', '--level', 'D', '--artifact', '8175908', '--prompt-version', '1.2'];

function cli(texts, { args = ARGS, link = false } = {}) {
  const dir = mkdtempSync(join(tmpdir(), 'verdict-'));
  try {
    const files = texts.map((t, i) => join(dir, `run${i}.txt`));
    files.forEach((p, i) => writeFileSync(p, texts[i]));
    if (link) symlinkSync(dirname(TOOL), join(dir, 'review'));
    return spawnSync(process.execPath, [link ? join(dir, 'review', 'verdict.mjs') : TOOL, ...args, ...files], { encoding: 'utf8' });
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

test('the command exits 0, 1 or 2 so a script cannot read "not reviewed" as approval', () => {
  assert.equal(cli([block('APPROVE')]).status, 0);
  assert.equal(cli([block('APPROVE WITH CHANGES')]).status, 1);
  const veto = cli([VETO, block('APPROVE')]);
  assert.equal(veto.status, 1);
  assert.deepEqual(JSON.parse(veto.stdout).findings, [F]);
  const G = F.replace('bug bar 3', 'bug bar 4');
  assert.deepEqual(JSON.parse(cli([block('APPROVE', '', [F]), block('APPROVE', '', [F, G])]).stdout).findings, [F, G]);
  for (const runs of [['the reviewer crashed'], [], [block('ADVICE ONLY')]]) assert.equal(cli(runs).status, 2);
});

test('the command refuses options it does not know instead of losing a run or the level', () => {
  const swap = (from, to) => ARGS.flatMap((x) => (x === from ? to : [x]));
  const cases = [
    [['--role', 'SEC'], /card needs/],
    [ARGS.filter((x) => x !== '--level' && x !== 'D'), /level needs/],
    [swap('D', ['d']), /level needs/],
    [swap('--level', ['--lvl']), /unknown option "--lvl"/],
    [[...ARGS, '--level=D'], /unknown option "--level=D"/],
    [[...ARGS, '--level', 'C'], /repeated option "--level"/],
  ];
  for (const [args, message] of cases) {
    const run = cli([VETO, block('APPROVE')], { args });
    assert.equal(run.status, 2, args.join(' '));
    assert.match(run.stderr, message);
  }
});

test('with several gates a finding that names none of them is said to count at all', () => {
  const card = { ...CARD_OK, gate: 'G1+G3b', level: 'V+D' };
  const reasons = (criterion, c = card) => combineRuns([block('APPROVE', '', [F.replace('lockfile pinned', criterion)], c)], c).reasons;
  assert.deepEqual(reasons('G3b: lockfile pinned'), []);
  for (const criterion of ['lockfile pinned', 'G6: lockfile pinned']) assert.match(reasons(criterion).join(), /1 in-scope finding\(s\) name no gate/, criterion);
  assert.deepEqual(reasons('lockfile pinned', CARD_OK), []);
  // Cuenta lo que está dentro del alcance, en el criterio y no en la evidencia, y en todas las corridas.
  const elsewhere = F.replace('lockfile pinned', 'x').replace('package.json:12', 'G3b package.json:12');
  const outside = F.replace('in-scope', 'out-of-scope').replace('lockfile pinned', 'y');
  const runs = [block('APPROVE', '', [outside], card), block('APPROVE', '', [elsewhere], card)];
  assert.match(combineRuns(runs, card).reasons.join(), /1 in-scope finding\(s\) name no gate/);
  assert.deepEqual(combineRuns([runs[0]], card), { outcome: 'APPROVE', reasons: [] });
});

test('the parser can be imported from a script that is not a file', () => {
  const code = `const { parseVerdict } = await import(${JSON.stringify(new URL('../../../scripts/review/verdict.mjs', import.meta.url).href)}); console.log(parseVerdict('').ok)`;
  const run = spawnSync(process.execPath, ['--input-type=module', '-e', code, 'SEC'], { encoding: 'utf8' });
  assert.deepEqual([run.status, run.stdout.trim()], [0, 'false'], run.stderr);
});

test('the command also runs through a symlinked folder', () => {
  assert.equal(cli(['the reviewer crashed'], { link: true }).status, 2);
  assert.equal(cli([block('APPROVE')], { link: true }).status, 0);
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
