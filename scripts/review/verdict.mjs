#!/usr/bin/env node
// Lee el bloque REVIEW-RESULT v1 con que termina cada corrida de un revisor y junta las corridas repetidas de un
// mismo rol en una misma puerta (docs/process/REVIEW_ROLES.md, secciones 7 y 8). Falla cerrado: un bloque que falta,
// está repetido o mal formado es «no revisado», nunca una aprobación. Los motivos van en inglés porque se le
// devuelven al revisor, cuyo texto de instrucciones está en inglés.
//
// Uso: node scripts/review/verdict.mjs --role SEC --gate G3b --artifact <sha> --prompt-version 1.0 --level V corrida1.txt …
// Escribe {"outcome", "reasons", "findings"} en JSON y sale con 0 (nada que cambie la puerta), 1 (cambios pedidos o un
// veto por verificar) o 2 (no revisado, o mal uso).

import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const VERDICTS = new Set(['APPROVE', 'APPROVE WITH CHANGES', 'VETO', 'ADVICE ONLY']);
const REQUIRED = ['role', 'gate', 'artifact', 'prompt-version', 'verdict', 'findings'];
const CARD = ['role', 'gate', 'artifact', 'prompt-version'];
// De menor a mayor severidad: si las corridas no coinciden, queda la más severa.
const SEVERITY = ['APPROVE', 'ADVICE ONLY', 'APPROVE WITH CHANGES', 'VETO'];
const FINDING = /^- \[(in-scope|out-of-scope)\] (critical|high|medium|low) \| [^|]+ \| [^|]+ \| [^|]+$/;
const BINDING = ['D', 'V', 'A'];
const MAY_VETO = ['D', 'V'];

function fields(body) {
  const out = {};
  for (const m of body.matchAll(/^([a-z-]+): (.+)$/gm)) {
    if (m[1] in out) return { repeated: m[1] };
    out[m[1]] = m[2].trim();
  }
  return out;
}

const inScope = (line) => line.startsWith('- [in-scope]');

function findingProblems(f, findings) {
  if (f.findings !== String(findings.length)) return `findings says ${f.findings}, lists ${findings.length}`;
  const bad = findings.find((l) => !FINDING.test(l));
  if (bad) return `bad finding line "${bad}"`;
  const vetoOk = f.scope && findings.some(inScope);
  return f.verdict === 'VETO' && !vetoOk ? 'VETO needs a scope and an in-scope finding' : null;
}

function problems(f, findings) {
  if (f.repeated) return `repeated key "${f.repeated}"`;
  const missing = REQUIRED.filter((k) => !f[k]);
  if (missing.length) return `missing ${missing.join(', ')}`;
  if (!VERDICTS.has(f.verdict)) return `unknown verdict "${f.verdict}"`;
  if (!/^[0-9a-f]{7,40}$/.test(f.artifact)) return 'artifact is not a commit SHA';
  return findingProblems(f, findings);
}

/** El resultado de una corrida: {ok: true, …campos, findings: [líneas]} o {ok: false, reason}. */
export function parseVerdict(text) {
  const clean = String(text).replace(/\r\n/g, '\n').trimEnd();
  const blocks = [...clean.matchAll(/^REVIEW-RESULT v1\n([\s\S]*?)\nEND-REVIEW-RESULT$/gm)];
  if (blocks.length !== 1) return { ok: false, reason: `${blocks.length} result blocks, need exactly 1` };
  if (!clean.endsWith('END-REVIEW-RESULT')) return { ok: false, reason: 'text after the result block' };
  const body = blocks[0][1];
  const f = fields(body);
  const findings = body.split('\n').filter((l) => l.startsWith('- '));
  const reason = problems(f, findings);
  return reason ? { ok: false, reason } : { ok: true, ...f, findings };
}

/** Todas las corridas son válidas y ninguna veta: queda el veredicto más severo, y un hallazgo dentro del alcance es
 *  por lo menos APPROVE WITH CHANGES. */
function mostSevere(valid, card) {
  const floor = valid.some((r) => r.findings.some(inScope)) ? SEVERITY.indexOf('APPROVE WITH CHANGES') : 0;
  const outcome = SEVERITY[Math.max(...valid.map((r) => SEVERITY.indexOf(r.verdict)), floor)];
  // Quien decide, veta o aprueba en la puerta tiene que pronunciarse: solo opinar no la cierra.
  if (outcome === 'ADVICE ONLY' && BINDING.includes(card.level)) {
    return { outcome: 'NOT REVIEWED', reasons: [`ADVICE ONLY from a role that holds ${card.level} at this gate`] };
  }
  const agree = new Set(valid.map((r) => r.verdict)).size === 1;
  return { outcome, reasons: agree ? [] : ['runs disagree: the most severe verdict stands'] };
}

/** Un veto pasa a verificación, salvo que venga de un rol que en esa puerta no decide ni veta: ahí no cuenta. */
function vetoOutcome(card, reasons) {
  if (!card.level || MAY_VETO.includes(card.level)) return { outcome: 'VERIFY VETO', reasons };
  return { outcome: 'NOT REVIEWED', reasons: [`VETO from a role that holds ${card.level} at this gate`] };
}

/** k corridas empezadas con la misma ficha (card). Un veto válido pasa a verificación aunque otra corrida se haya
 *  roto: votar por mayoría perdería defectos reales. `card.level` (D, V, A, S o C) es opcional. */
export function combineRuns(texts, card) {
  if (!card || CARD.some((k) => !card[k])) throw new Error(`card needs ${CARD.join(', ')}`);
  const runs = texts.map(parseVerdict);
  const valid = runs.filter((r) => r.ok);
  const reasons = runs.filter((r) => !r.ok).map((r) => r.reason);
  if (runs.length === 0) return { outcome: 'NOT REVIEWED', reasons: ['no runs'] };
  if (valid.some((r) => CARD.some((k) => r[k] !== card[k]))) {
    return { outcome: 'NOT REVIEWED', reasons: ['a run does not match the run card'] };
  }
  if (valid.some((r) => r.verdict === 'VETO')) return vetoOutcome(card, reasons);
  return reasons.length ? { outcome: 'NOT REVIEWED', reasons } : mostSevere(valid, card);
}

const EXIT = { APPROVE: 0, 'ADVICE ONLY': 0, 'APPROVE WITH CHANGES': 1, 'VERIFY VETO': 1, 'NOT REVIEWED': 2 };

function parseArgs(argv) {
  const card = {};
  const files = [];
  for (let i = 0; i < argv.length; i += 1) {
    if (argv[i].startsWith('--')) card[argv[i].slice(2)] = argv[(i += 1)];
    else files.push(argv[i]);
  }
  return { card, files };
}

function main(argv) {
  const { card, files } = parseArgs(argv);
  try {
    const texts = files.map((p) => readFileSync(p, 'utf8'));
    const result = combineRuns(texts, card);
    // Los hallazgos de todas las corridas, sin votar: uno solo con evidencia es un defecto real.
    const findings = [...new Set(texts.map(parseVerdict).flatMap((r) => r.findings ?? []))];
    console.log(JSON.stringify({ ...result, findings }, null, 2));
    return EXIT[result.outcome];
  } catch (e) {
    console.error(`verdict: ${e.message}\nuse: verdict.mjs --role R --gate G --artifact SHA --prompt-version V [--level D|V|A|S|C] run.txt …`);
    return 2;
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) process.exitCode = main(process.argv.slice(2));
