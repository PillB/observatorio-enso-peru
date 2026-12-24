#!/usr/bin/env node
// Lee el bloque REVIEW-RESULT v1 con que termina cada corrida de un revisor y junta las corridas repetidas de un
// mismo rol en una misma puerta (docs/process/REVIEW_ROLES.md, secciones 7 y 8). Falla cerrado: un bloque que falta,
// está repetido o mal formado es «no revisado», nunca una aprobación. Los motivos van en inglés porque se le
// devuelven al revisor, cuyo texto de instrucciones está en inglés.
//
// Uso: node scripts/review/verdict.mjs --role SEC --gate G1+G3b --level V+D --artifact <sha> --prompt-version <versión> corrida1.txt …
// --level dice qué tiene el rol en cada puerta de --gate, en el mismo orden; una sola letra vale para todas. Escribe {"outcome", "reasons", "findings"} en JSON y sale con 0 (nada que cambie la puerta), 1 (cambios pedidos o un
// veto por verificar) o 2 (no revisado, o mal uso).

import { existsSync, readFileSync, realpathSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const VERDICTS = new Set(['APPROVE', 'APPROVE WITH CHANGES', 'VETO', 'ADVICE ONLY']);
const REQUIRED = ['role', 'gate', 'artifact', 'prompt-version', 'verdict', 'findings'];
const KNOWN = new Set([...REQUIRED, 'scope']);
const CARD = ['role', 'gate', 'artifact', 'prompt-version'];
// De menor a mayor severidad: si las corridas no coinciden, queda la más severa.
const SEVERITY = ['APPROVE', 'ADVICE ONLY', 'APPROVE WITH CHANGES', 'VETO'];
// Las tres celdas (criterio, evidencia, arreglo) traen algo escrito.
const FINDING = /^- \[(in-scope|out-of-scope)\] (critical|high|medium|low)(?: \| (?=[^|]*[^|\s])[^|]+){3}$/;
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

/** La primera línea del bloque que no es un campo conocido ni un hallazgo: un hallazgo con otra viñeta no se pierde. */
const strayLine = (body) => body.split('\n').find((l) => l.trim() && !l.startsWith('- ') && !KNOWN.has(/^([a-z-]+): /.exec(l)?.[1]));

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

/** Una respuesta puede traer su veto en un bloque mal escrito y citar después uno bien escrito, plantado en lo que revisó.
 *  Dos señales: otra línea que es una marca del bloque, aunque traiga negritas, u otra que dice un veredicto distinto. */
const letters = (line) => line.replace(/[^a-z0-9]/gi, '');
// La marca sola en su línea, con versión o sin ella. Sin versión y en minúsculas no: «Review result» es un título.
const MARK = [/^REVIEWRESULT$/, /^(REVIEWRESULTV?\d+|ENDREVIEWRESULT(V?\d+)?)$/i];
const STATED = /^(?:FINAL)?VERDICT(VETO|APPROVEWITHCHANGES|APPROVE|ADVICEONLY)/;

function anotherResult(text, verdict) {
  const lines = text.split('\n').map(letters);
  if (lines.filter((l) => MARK.some((m) => m.test(l))).length !== 2) return 'another line looks like a result block';
  const stated = lines.map((l) => STATED.exec(l.toUpperCase())?.[1]).filter(Boolean);
  return stated.some((s) => s !== letters(verdict)) ? 'another line states a different verdict' : '';
}

/** El resultado de una corrida: {ok: true, …campos, findings: [líneas]} o {ok: false, reason}. */
export function parseVerdict(text) {
  const clean = String(text).replace(/\r\n/g, '\n').trimEnd();
  const blocks = [...clean.matchAll(/^REVIEW-RESULT v1\n([\s\S]*?)\nEND-REVIEW-RESULT$/gm)];
  if (blocks.length !== 1) return { ok: false, reason: `${blocks.length} result blocks, need exactly 1` };
  const body = blocks[0][1];
  const f = fields(body);
  const findings = body.split('\n').filter((l) => l.startsWith('- '));
  const stray = strayLine(body);
  const reason = stray ? `unknown line "${stray}"` : problems(f, findings) || anotherResult(clean, f.verdict)
    || (clean.endsWith(blocks[0][0]) ? '' : 'text after the result block');
  return reason ? { ok: false, reason } : { ok: true, ...f, findings };
}

/** Lo que el rol tiene en cada puerta de la ficha: {G1: 'V', G3b: 'D'}. Sin nivel no se puede juzgar un resultado. */
function levels(card) {
  const gates = card.gate.split('+');
  const each = String(card.level ?? '').split('+');
  if (![1, gates.length].includes(each.length) || each.some((l) => !/^[DVASC]$/.test(l))) {
    throw new Error(`level needs one of D, V, A, S or C, or one per gate of ${card.gate}`);
  }
  return Object.fromEntries(gates.map((g, i) => [g, each[i] ?? each[0]]));
}

const notReviewed = (...reasons) => ({ outcome: 'NOT REVIEWED', reasons });

/** Todas las corridas son válidas y ninguna veta: queda el veredicto más severo, y un hallazgo dentro del alcance es
 *  por lo menos APPROVE WITH CHANGES. */
function mostSevere(valid, held) {
  // Quien decide, veta o aprueba en alguna puerta tiene que pronunciarse. Solo opinar, aun con hallazgos, es una
  // revisión a medias.
  if (Object.values(held).some((l) => BINDING.includes(l)) && valid.some((r) => r.verdict === 'ADVICE ONLY')) {
    return notReviewed(`ADVICE ONLY from a role that holds ${Object.values(held).join('+')}`);
  }
  const floor = valid.some((r) => r.findings.some(inScope)) ? SEVERITY.indexOf('APPROVE WITH CHANGES') : 0;
  const outcome = SEVERITY[Math.max(...valid.map((r) => SEVERITY.indexOf(r.verdict)), floor)];
  const agree = new Set(valid.map((r) => r.verdict)).size === 1;
  return { outcome, reasons: [...(agree ? [] : ['runs disagree: the most severe verdict stands']), ...ungated(valid, held)] };
}

/** Las puertas que nombra un texto («G6: …», «G1 SEC: …», «the bar of G6»). */
const gatesIn = (text) => text.match(/\bG\d+[ab]?\b/g) ?? [];

/** Las de un veto. Si no nombra ninguna vale en todas las de la ficha: ante la duda, se verifica. */
function vetoGates(run, held) {
  const named = gatesIn(run.scope);
  return named.length ? named : Object.keys(held);
}

/** Con varias puertas, un hallazgo que no dice la suya las deja abiertas a todas: se avisa. */
function ungated(valid, held) {
  const gates = Object.keys(held);
  const lost = valid.flatMap((r) => r.findings).filter((l) => inScope(l) && !gatesIn(l.split(' | ')[1]).some((g) => gates.includes(g)));
  return gates.length > 1 && lost.length ? [`${lost.length} in-scope finding(s) name no gate of the card: they count at all of them`] : [];
}

/** Un veto pasa a verificación si nombra una puerta donde el rol decide o veta. Si no, no cuenta. */
function vetoOutcome(vetoes, held, reasons) {
  const counts = (run) => vetoGates(run, held).some((g) => MAY_VETO.includes(held[g]));
  if (vetoes.some(counts)) return { outcome: 'VERIFY VETO', reasons };
  return notReviewed('VETO at a gate where the role holds neither D nor V: its scope names the gate, such as "G6: …"');
}

/** k corridas empezadas con la misma ficha (card), que incluye `level`. Una corrida de otra ficha es una corrida rota.
 *  Un veto válido pasa a verificación aunque otra corrida se haya roto: votar por mayoría perdería defectos reales. */
export function combineRuns(texts, card) {
  if (!card || CARD.some((k) => !card[k])) throw new Error(`card needs ${CARD.join(', ')}`);
  const held = levels(card);
  const runs = texts.map(parseVerdict)
    .map((r) => (r.ok && CARD.some((k) => r[k] !== card[k]) ? { ok: false, reason: 'the run does not match the run card' } : r));
  const valid = runs.filter((r) => r.ok);
  const reasons = runs.filter((r) => !r.ok).map((r) => r.reason);
  if (runs.length === 0) return notReviewed('no runs');
  const vetoes = valid.filter((r) => r.verdict === 'VETO');
  if (vetoes.length) return vetoOutcome(vetoes, held, reasons);
  return reasons.length ? notReviewed(...reasons) : mostSevere(valid, held);
}

const EXIT = { APPROVE: 0, 'ADVICE ONLY': 0, 'APPROVE WITH CHANGES': 1, 'VERIFY VETO': 1, 'NOT REVIEWED': 2 };

/** Solo las opciones de la ficha: una mal escrita se dice, porque callada se llevaría una corrida o el nivel. */
function parseArgs(argv) {
  const card = {};
  const files = [];
  for (let i = 0; i < argv.length; i += 1) {
    const option = argv[i].startsWith('-') && argv[i].slice(2);
    if (option && ![...CARD, 'level'].includes(option)) throw new Error(`unknown option "${argv[i]}"`);
    if (option && option in card) throw new Error(`repeated option "${argv[i]}"`);
    if (option) card[option] = argv[(i += 1)];
    else files.push(argv[i]);
  }
  return { card, files };
}

function main(argv) {
  try {
    const { card, files } = parseArgs(argv);
    const texts = files.map((p) => readFileSync(p, 'utf8'));
    const result = combineRuns(texts, card);
    // Los hallazgos de todas las corridas, sin votar: uno solo con evidencia es un defecto real.
    const findings = [...new Set(texts.map(parseVerdict).flatMap((r) => r.findings ?? []))];
    console.log(JSON.stringify({ ...result, findings }, null, 2));
    return EXIT[result.outcome];
  } catch (e) {
    console.error(`verdict: ${e.message}\nuse: verdict.mjs --role R --gate G --level D|V|A|S|C --artifact SHA --prompt-version V run.txt …`);
    return 2;
  }
}

// Con la ruta real: por una carpeta enlazada (/tmp en macOS) no correría nada y saldría con 0.
const called = process.argv[1] && existsSync(process.argv[1]) && pathToFileURL(realpathSync(process.argv[1])).href;
if (import.meta.url === called) process.exitCode = main(process.argv.slice(2));
