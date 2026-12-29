// Pruebas del flujo del boletín por correo: lib/boletin.js y los nodos «Decidir envío» y «Guardar estado», tal como
// los arma build.mjs. Ningún correo se manda: el nodo de Gmail no corre aquí (ver e2e-boletin.sh).

import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { libSource, nodeCode, WORKFLOWS } from '../build.mjs';

const L = new Function(`${libSource('boletin')}\nreturn { toB64, fromB64, parseRecipients, limaClock, pendingChanges, consolidate, changesHtml, personalize, relevantChanges, mime, encHeader, cleanSubs, decide, pointer, nextState, settle, joinEs, MAX_TRIES };`)();
const H = 3600000;
const NOW = Date.parse('2026-11-11T15:00:00Z'); // 10:00 en Lima

/** La fecha de una edición si la prueba no da otra: una por hora, la N° 20 a la hora de NOW. */
const AT = (n) => new Date(NOW - (20 - n) * H).toISOString();
function doc(edition, recent, extra = {}) {
  return {
    schema: 'enso-boletin/1', edition, editionAt: AT(edition), cutoff: new Date(NOW - 2 * H).toISOString(), segments: [{ code: '24' }],
    email: { subject: `Boletín El Niño N° ${edition}: 1 en rojo, 0 en naranja`, text: 'texto', html: '<p>x</p><!--cambios--><div>viejo</div><!--/cambios--><p>y</p>' },
    whatsapp: 'wa', recent: recent.map((r) => ({ at: AT(r.edition), ...r })), ...extra,
  };
}
const CFG = { to: 'yo@example.com', bcc: 'A@x.pe; b@y.com, a@x.pe no-es-correo', digest_hour: 7, max_age_hours: 36, send: true };
const imm = (t) => ({ rule: 'aviso-nuevo', tier: 'inmediata', text: t });
const dig = (t) => ({ rule: 'aviso-nuevo', tier: 'resumen', text: t });

test('las direcciones se limpian, sin repetidas y sin las inválidas', () => {
  assert.deepEqual(L.parseRecipients('A@x.pe; b@y.com, a@x.pe no-es-correo\n<c@z.org>'), ['a@x.pe', 'b@y.com']);
  assert.deepEqual(L.parseRecipients(''), []);
});

test('la hora de Lima es UTC−5', () => {
  assert.deepEqual(L.limaClock(Date.parse('2026-11-11T04:30:00Z')), { hour: 23, day: '2026-11-10', week: '2026-11-09' });
});

test('primer boletín: se manda completo, sin bloque de cambios', () => {
  const r = L.decide(doc(1, [{ edition: 1, changes: [{ rule: 'inicial', tier: 'inmediata', text: 'Primer boletín' }] }]), CFG, {}, NOW);
  assert.equal(r.send, true);
  assert.equal(r.kind, 'Primer boletín');
  assert.equal(r.subject, 'Boletín El Niño N° 1: 1 en rojo, 0 en naranja');
  assert.equal(r.to, 'yo@example.com');
  assert.equal(r.bcc, 'a@x.pe,b@y.com');
  assert.match(r.html, /<!--cambios--><!--\/cambios-->/);
});

test('sin ediciones nuevas no se manda nada', () => {
  const r = L.decide(doc(4, [{ edition: 4, changes: [imm('x')] }]), CFG, { lastEdition: 4 }, NOW);
  assert.equal(r.send, false);
  assert.match(r.reason, /Sin ediciones nuevas/);
});

test('un cambio inmediato sale ya y junta los cambios de todas las ediciones nuevas', () => {
  const d = doc(6, [{ edition: 6, changes: [imm('Tumbes sube de naranja a rojo.')] }, { edition: 5, changes: [dig('Nuevo aviso amarillo en Loreto.')] }, { edition: 4, changes: [imm('ya enviado')] }]);
  const r = L.decide(d, CFG, { lastEdition: 4 }, NOW);
  assert.equal(r.send, true);
  assert.equal(r.kind, 'Aviso');
  // El asunto dice el cambio principal, no el estado de siempre.
  assert.equal(r.subject, '[Aviso] Tumbes sube de naranja a rojo (+1 cambio) · Boletín El Niño N° 6');
  assert.ok(r.html.includes('Tumbes sube de naranja a rojo.') && r.html.includes('Nuevo aviso amarillo en Loreto.'));
  assert.ok(!r.html.includes('ya enviado') && !r.html.includes('viejo'));
  assert.ok(r.html.indexOf('Tumbes') < r.html.indexOf('Loreto'), 'lo importante primero');
  assert.match(r.text, /^Qué cambió desde el último correo:\n- Tumbes sube/);
});

test('un correo de cambios no repite el boletín: sin el detalle ni el ENFEN si no cambió', () => {
  const html = '<p>x</p><!--cambios--><!--/cambios--><p>FRASE</p><!--enfen--><div>ENFEN</div><!--/enfen--><!--detalle--><div>MAPA y LOS 10</div><!--/detalle--><a>Ver el boletín completo</a><!--baja--><!--/baja-->';
  const base = { email: { subject: 'Boletín El Niño N° 6: 1 en rojo', text: 'TEXTO COMPLETO', html }, summary: 'Ahora hay 1 en rojo.' };
  const upd = L.decide(doc(6, [{ edition: 6, changes: [imm('Nuevo aviso rojo en Piura.')] }], base), CFG, { lastEdition: 5 }, NOW);
  assert.ok(upd.html.includes('FRASE') && upd.html.includes('Ver el boletín completo') && upd.html.includes('Nuevo aviso rojo en Piura.'));
  assert.ok(!upd.html.includes('MAPA') && !upd.html.includes('ENFEN'));
  assert.ok(!upd.text.includes('TEXTO COMPLETO') && upd.text.includes('Ahora: Ahora hay 1 en rojo.'));
  assert.ok(!/Importante:/.test(upd.html), 'si todos son importantes, la etiqueta no dice nada');
  // Si cambió el ENFEN, su recuadro va.
  const enfen = L.decide(doc(6, [{ edition: 6, changes: [{ rule: 'enfen-estado', tier: 'inmediata', from: 'A', to: 'B', text: 'El ENFEN cambió.' }] }], base), CFG, { lastEdition: 5 }, NOW);
  assert.ok(enfen.html.includes('ENFEN</div>') && !enfen.html.includes('MAPA'));
  // El primero va completo.
  const first = L.decide(doc(6, [{ edition: 6, changes: [] }], base), CFG, {}, NOW);
  assert.ok(first.html.includes('MAPA') && first.html.includes('ENFEN') && first.text === 'TEXTO COMPLETO');
});

test('cada cambio enlaza lo que publicó la institución, y un enlace que no es http no va', () => {
  const changes = [{ ...imm('Nuevo aviso rojo en Piura.'), url: 'https://x.pe/aviso?a=1&b=2' }, { ...dig('Otro.'), url: 'javascript:alert(1)' }, { ...dig('Uno más.'), url: 'https://x.pe/" onclick="x' }];
  const r = L.decide(doc(6, [{ edition: 6, changes }]), CFG, { lastEdition: 5 }, NOW);
  assert.ok(r.html.includes('Nuevo aviso rojo en Piura. <a href="https://x.pe/aviso?a=1&amp;b=2"'));
  assert.ok(r.text.includes('- Nuevo aviso rojo en Piura. Fuente oficial: https://x.pe/aviso?a=1&b=2\n'));
  assert.ok(!/javascript|onclick/.test(r.html + r.text) && r.html.split('Fuente oficial').length === 2);
  assert.ok(!r.subject.includes('http'));
});

test('el cambio neto entre dos correos lleva el enlace solo si dice lo mismo que su última edición', () => {
  // Piura subió a rojo por un aviso, y al salir el correo está en amarillo: el aviso rojo no explica que haya bajado.
  const up = (edition, from, rank) => ({ rule: 'departamento-sube', dep: '20', deps: ['20'], edition, from, rank, tier: 'inmediata', text: 'Piura sube.', url: 'https://x.pe/rojo' });
  const net = (changes, rank) => L.consolidate(changes, { 20: { name: 'Piura', rank, hazards: [], now: true } })[0];
  assert.equal(net([up(5, 0, 2), up(6, 2, 3)], 3).url, 'https://x.pe/rojo');
  const down = net([{ ...up(5, 3, 1), rule: 'departamento-baja', url: undefined }, up(6, 1, 2)], 2);
  assert.ok(down.rule === 'departamento-baja' && !('url' in down), JSON.stringify(down));
  assert.ok(!('url' in net([up(5, 0, 2), up(6, 2, 3)], 1)));
});

test('una subida no enlaza el aviso que el mismo correo da por cancelado', () => {
  const up = { rule: 'departamento-sube', dep: '20', deps: ['20'], edition: 5, from: 1, rank: 2, tier: 'inmediata', text: 'Piura sube.', url: 'https://x.pe/462', events: ['s:462'] };
  const end = { rule: 'aviso-cancelado', key: 's:462', deps: ['20'], edition: 6, tier: 'inmediata', oldRank: 2, text: 'Cancelado: Aviso N° 462 (SENAMHI).', url: 'https://x.pe/462' };
  const link = (changes) => L.consolidate(changes, { 20: { name: 'Piura', rank: 2, hazards: [], now: true } }).find((c) => c.dep === '20').url;
  assert.equal(link([up]), 'https://x.pe/462');
  assert.equal(link([up, end]), undefined);
  assert.equal(link([{ ...up, events: ['s:480'], url: 'https://x.pe/480' }, end]), 'https://x.pe/480');
});

test('un enlace con «$» sale igual, sin copiar en medio un trozo del correo', () => {
  const odd = 'https://x.pe/$`a?b=$&c=$1';
  const r = L.decide(doc(6, [{ edition: 6, changes: [{ ...imm('Nuevo aviso rojo en Piura.'), url: odd }] }]), CFG, { lastEdition: 5 }, NOW);
  assert.ok(r.html.includes(`<a href="${odd.replace('&', '&amp;')}"`), r.html);
  assert.equal(r.html.split('Qué cambió').length, 2);
  const sub = { deps: [], preferencias: 'https://x.pe/p?t=$&', baja: 'https://x.pe/b?t=$`' };
  for (const page of ['<p>x</p><!--baja--><!--/baja-->', '<p>x</p></body>']) {
    const h = L.personalize(page, 't', sub, {}).html;
    assert.ok(h.includes('href="https://x.pe/p?t=$&amp;"') && h.includes('href="https://x.pe/b?t=$`"') && h.split('<p>x</p>').length === 2, h);
  }
});

test('el recuadro de cambios se lee también en modo oscuro', () => {
  // La hoja del correo (email_html, boletin.py) cambia los colores por clase: el fondo de ``.warn``, y la letra de p, li y ``.tx``.
  const block = L.changesHtml([imm('Nuevo aviso rojo en Piura.'), dig('Otro.')], true);
  assert.match(block, /^<div class="warn" style="background-color:/);
  const loose = [...block.matchAll(/<(div|strong|span)\b([^>]*)>/g)].slice(1).filter((m) => !/class="tx"/.test(m[2]));
  assert.deepEqual(loose.map((m) => m[0]), [], 'una letra sin clase queda oscura sobre el fondo oscuro');
  assert.ok(block.includes('Importante:'));
});

test('los cambios entre dos correos se dicen netos, sin repetir ni contar lo que se deshizo', () => {
  const C = (edition, c) => ({ edition, changes: [c] });
  const ups = [
    C(2, { rule: 'departamento-sube', dep: '20', from: 1, rank: 3, tier: 'inmediata', text: 'Piura sube de amarillo a rojo: lluvias.' }),
    C(3, { rule: 'departamento-baja', dep: '20', from: 3, rank: 1, tier: 'resumen', text: 'Piura baja de rojo a amarillo.' }),
    C(4, { rule: 'departamento-sube', dep: '24', from: 1, rank: 2, tier: 'inmediata', text: 'Tumbes sube de amarillo a naranja.' }),
    C(5, { rule: 'departamento-sube', dep: '24', from: 2, rank: 3, tier: 'inmediata', text: 'Tumbes sube de naranja a rojo.' }),
    C(2, { rule: 'aviso-nuevo', key: 'k1', rank: 3, tier: 'inmediata', text: 'Nuevo aviso rojo: oleaje.' }),
    C(4, { rule: 'aviso-cancelado', key: 'k1', tier: 'inmediata', text: 'Cancelado: oleaje.' }),
    C(3, { rule: 'aviso-nuevo', key: 'k2', rank: 1, tier: 'resumen', text: 'Nuevo aviso amarillo: lluvias.' }),
    C(5, { rule: 'aviso-sube', key: 'k2', rank: 2, tier: 'inmediata', text: 'Sube a naranja: lluvias.' }),
    C(2, { rule: 'enfen-comunicado', tier: 'resumen', text: 'Comunicado N° 20.' }),
    C(3, { rule: 'enfen-comunicado', tier: 'resumen', text: 'Comunicado N° 21.' }),
    C(4, { rule: 'noaa-estado', from: 'El Niño', to: 'Neutral', tier: 'resumen', text: 'La NOAA pasó de «El Niño» a «Neutral».' }),
    C(5, { rule: 'noaa-estado', from: 'Neutral', to: 'El Niño', tier: 'resumen', text: 'La NOAA pasó de «Neutral» a «El Niño».' }),
    C(5, { rule: 'aviso-nuevo', tier: 'resumen', text: 'Texto viejo sin clave.' }),
    C(5, { rule: 'aviso-nuevo', tier: 'resumen', text: 'Texto viejo sin clave.' }),
  ];
  const d = doc(5, ups, { segments: [{ code: '20', name: 'Piura' }, { code: '24', name: 'Tumbes' }] });
  const texts = L.pendingChanges(d, 1).changes.map((c) => c.text);
  assert.deepEqual(texts, ['Tumbes sube de amarillo a rojo.', 'Sube a naranja: lluvias.', 'Comunicado N° 21.', 'Texto viejo sin clave.']);
  // Un cambio de estado del ENFEN ya trae su comunicado.
  const e = L.consolidate([{ rule: 'enfen-comunicado', tier: 'resumen', text: 'Comunicado' }, { rule: 'enfen-estado', from: 'A', to: 'B', tier: 'inmediata', text: 'Estado' }]);
  assert.deepEqual(e.map((c) => c.text), ['Estado']);
});

test('solo cambios menores: esperan a la hora del resumen, una vez por día', () => {
  const d = doc(5, [{ edition: 5, changes: [dig('Nuevo aviso amarillo en Loreto.')] }]);
  const early = L.decide(d, CFG, { lastEdition: 4 }, Date.parse('2026-11-11T10:00:00Z')); // 05:00 en Lima
  assert.equal(early.send, false);
  assert.match(early.reason, /resumen diario/);
  const due = L.decide(d, CFG, { lastEdition: 4 }, NOW);
  assert.equal(due.send, true);
  assert.equal(due.kind, 'Resumen diario');
  assert.match(due.subject, /^\[Resumen\]/);
  const again = L.decide(d, CFG, { lastEdition: 4, lastDigestDay: '2026-11-11' }, NOW);
  assert.equal(again.send, false);
});

test('ediciones que ya no están en «recent»: se dice en el correo', () => {
  const r = L.decide(doc(30, [{ edition: 30, changes: [imm('x')] }]), CFG, { lastEdition: 10 }, NOW);
  assert.match(r.html, /no alcanzó a cubrir/);
});

test('«send» en false arma el correo pero no lo manda (simulacro)', () => {
  const r = L.decide(doc(1, [{ edition: 1, changes: [] }]), { ...CFG, send: false }, {}, NOW);
  assert.equal(r.send, false);
  assert.equal(r.simulate, true);
  assert.ok(r.html && r.subject);
});

test('sin «to» no se manda, y lo dice', () => {
  const r = L.decide(doc(1, [{ edition: 1, changes: [] }]), { ...CFG, to: '' }, {}, NOW);
  assert.equal(r.send, false);
  assert.match(r.reason, /Falta la dirección/);
});

test('un boletín viejo o con otro formato detiene la ejecución (el «Error workflow» avisa)', () => {
  const old = doc(3, [], { cutoff: new Date(NOW - 40 * H).toISOString() });
  assert.throws(() => L.decide(old, CFG, {}, NOW), /viejo/);
  assert.throws(() => L.decide({ schema: 'otra' }, CFG, {}, NOW), /formato/);
});

test('una numeración reiniciada (fecha posterior) se manda completa; la misma edición no', () => {
  const st = { lastEdition: 7, lastEditionAt: '2026-11-10T04:00:00Z' };
  const restarted = L.decide(doc(1, [{ edition: 1, changes: [{ rule: 'inicial', tier: 'inmediata', text: 'Primer boletín' }] }], { editionAt: '2026-11-11T04:00:00Z' }), CFG, st, NOW);
  assert.equal(restarted.send, true);
  assert.match(restarted.kind, /reiniciada/);
  assert.equal(restarted.editionAt, '2026-11-11T04:00:00Z');
  const same = L.decide(doc(7, [{ edition: 7, changes: [imm('x')] }], { editionAt: '2026-11-10T04:00:00Z' }), CFG, st, NOW);
  assert.equal(same.send, false);
});

test('el estado guarda la edición enviada y el día del resumen', () => {
  assert.deepEqual(L.nextState({}, { edition: 3, digest: false, digestDay: '2026-11-11', at: NOW }),
    { lastEdition: 3, lastEditionAt: null, lastSentAt: '2026-11-11T15:00:00.000Z', lastDigestDay: '2026-11-11' });
  assert.equal(L.nextState({}, { edition: 3, editionAt: '2026-11-11T14:00:00Z', at: NOW }).lastEditionAt, '2026-11-11T14:00:00Z');
  const s = L.nextState({ lastEdition: 3, lastDigestDay: '2026-11-10' }, { edition: 4, digest: false, digestDay: '2026-11-11', at: NOW });
  assert.equal(s.lastDigestDay, '2026-11-10'); // un aviso inmediato no cuenta como el resumen del día
});

const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
/** Un reloj que marca ``t``, para un nodo que pregunta la hora. */
const clockAt = (t) => class extends Date {
  constructor(...args) { super(...(args.length ? args : [t])); }

  static now() { return t; }
};

function runNode(name, { cfg, input, prior = {}, decided, list, gmail = null, now = null }) {
  const st = { ...prior };
  // «Repartir correos» (un ítem por correo, como boletin-repartir.js) y lo que contestó «Enviar por Gmail» por cada
  // uno: ``gmail`` es una lista de errores (null = salió); sin ella, todos salieron.
  const items = () => ((decided && decided.messages) || []).map((m) => ({ json: { id: m.id, to: m.to, kind: m.kind } }));
  const outs = () => items().map((_, i) => ({ json: gmail && gmail[i] ? { error: gmail[i] } : { id: `gm${i}` }, pairedItem: { item: i } }));
  const $ = (n) => ({
    first: () => ({ json: n === 'Configuración' ? cfg : n === 'Leer boletín' || n === 'Pedido del sitio' ? input : n === 'Leer suscripciones' ? list : decided }),
    all: () => (n === 'Repartir correos' ? items() : n === 'Enviar por Gmail' ? outs() : []),
  });
  const fn = new AsyncFunction('$', '$input', '$getWorkflowStaticData', 'Date', nodeCode(name, { VERSION: 'test' }));
  // Como en el flujo: «Armar correo» va después de «Configuración» (un Set que no deja pasar el pedido), así que su
  // entrada no trae el cuerpo; el pedido se lee del disparador.
  const inp = name === 'boletin-confirmar' ? cfg : input;
  return fn($, { first: () => ({ json: inp }) }, () => st, now === null ? Date : clockAt(now)).then((out) => ({ out, st }));
}

test('base64 hecho a mano: igual que Buffer, con tildes, emoji, «url-safe» y sin relleno', () => {
  for (const t of ['', 'a', 'ab', 'abc', 'Perú · ñandú', '🌊 El Niño 🌡️', '<!doctype html><p>añadir</p>'.repeat(50)]) {
    assert.equal(L.toB64(t), Buffer.from(t, 'utf8').toString('base64'));
    assert.equal(L.fromB64(L.toB64(t)), t);
    assert.equal(L.fromB64(Buffer.from(t, 'utf8').toString('base64url')), t);
  }
  assert.equal(L.fromB64('UGVyw7o=\n'), 'Perú');
  assert.equal(L.fromB64('<b>'), null);
  assert.equal(L.fromB64('abcde'), null);
  assert.equal(L.fromB64(42), null);
  // UTF-8 inválido no rompe el nodo: se cambia por U+FFFD (como TextDecoder).
  for (const bad of ['9JCAgA==', '7aCA', 'wIA=', '4ICA', '8ICAgA==', '/w==']) {
    assert.equal(L.fromB64(bad), new TextDecoder().decode(Buffer.from(bad, 'base64')), bad);
  }
  // Un medio par sustituto suelto se codifica como U+FFFD, igual que Buffer.
  assert.equal(L.toB64('a\ud800b'), Buffer.from('a\ud800b', 'utf8').toString('base64'));
});

test('cabecera con acentos: palabras de 75 caracteres o menos, sin partir emoji ni tildes', () => {
  const subj = 'Boletín El Niño N° 12 · 🌊🌊🌊 alerta en Piura, Tumbes y Lambayeque — ñandú 🌡️ y más texto con acentos áéíóú';
  const h = L.encHeader(subj);
  const words = h.split('\r\n ');
  assert.ok(words.length > 1);
  for (const w of words) assert.ok(w.length <= 75, w);
  assert.equal(words.map((w) => Buffer.from(w.slice(10, -2), 'base64').toString('utf8')).join(''), subj);
});

test('«Decidir envío» explica por qué no pudo leer la lista de suscripciones', async () => {
  const body = JSON.stringify(doc(2, [{ edition: 2, changes: [imm('Piura sube a rojo.')] }], { cutoff: new Date(Date.now() - H).toISOString() }));
  const cfg = { ...CFG, site: 'https://ejemplo/', use_list: true };
  const input = { statusCode: 200, data: body };
  await assert.rejects(runNode('boletin', { cfg, input, list: { statusCode: 401, data: '{"ok":false,"error":"No autorizado."}' } }), /HTTP 401: No autorizado\..*Lista del boletín ENSO.*Bearer/);
  await assert.rejects(runNode('boletin', { cfg, input, list: { statusCode: 503, data: '{"ok":false,"error":"La suscripción está apagada en este despliegue: falta BOLETIN_MAIL_WEBHOOK_SECRET."}' } }), /falta BOLETIN_MAIL_WEBHOOK_SECRET.*volver a desplegar/);
  await assert.rejects(runNode('boletin', { cfg, input, list: { statusCode: 403, data: '<html>403 Forbidden</html>' } }), /HTTP 403: <html>.*corta el pedido/);
  const ok = await runNode('boletin', { cfg, input, list: { statusCode: 200, data: '{"subs":[]}' } });
  assert.ok(ok.out[0].json);
});

test('los nodos «Decidir envío» y «Guardar estado» usan los datos estáticos del flujo', async () => {
  const body = JSON.stringify(doc(2, [{ edition: 2, changes: [imm('Piura sube a rojo.')] }], { cutoff: new Date(Date.now() - H).toISOString() }));
  const cfg = { ...CFG, site: 'https://ejemplo/' };
  const { out } = await runNode('boletin', { cfg, input: { statusCode: 200, data: body }, prior: { lastEdition: 1 } });
  assert.equal(out[0].json.send, true);
  assert.equal(out[0].json.lastEdition, 1);
  const { st } = await runNode('boletin-guardar', { cfg, decided: out[0].json, prior: { lastEdition: 1 } });
  assert.equal(st.lastEdition, 2);
  await assert.rejects(runNode('boletin', { cfg, input: { statusCode: 503 } }), /No se pudo leer el boletín/);
  await assert.rejects(runNode('boletin', { cfg, input: { statusCode: 200, data: '<html>' } }), /no es JSON/);
});

test('el flujo empieza sin mandar, y Gmail solo corre por la rama «true» de «¿Enviar?»', () => {
  const wf = WORKFLOWS['enso-n8n-boletin.json'];
  const cfg = wf.nodes.find((n) => n.name === 'Configuración').parameters.assignments.assignments;
  assert.equal(cfg.find((a) => a.name === 'send').value, false);
  assert.equal(cfg.find((a) => a.name === 'use_list').value, false);
  assert.equal(cfg.find((a) => a.name === 'bcc').value, '');
  assert.deepEqual(wf.connections['¿Enviar?'].main[0], [{ node: 'Repartir correos', type: 'main', index: 0 }]);
  assert.deepEqual(wf.connections['¿Enviar?'].main[1], []);
  assert.deepEqual(wf.connections['Repartir correos'].main[0], [{ node: 'Enviar por Gmail', type: 'main', index: 0 }]);
  const gmail = wf.nodes.find((n) => n.name === 'Enviar por Gmail');
  // El nodo Gmail propio de n8n, sin la firma de n8n, con el HTML y la copia oculta de cada ítem.
  assert.equal(gmail.type, 'n8n-nodes-base.gmail');
  assert.equal(gmail.parameters.operation, 'send');
  assert.equal(gmail.parameters.emailType, 'html');
  assert.equal(gmail.parameters.message, '={{ $json.html }}');
  assert.equal(gmail.parameters.options.appendAttribution, false);
  assert.ok(gmail.credentials.gmailOAuth2);
  // La lista se lee con una credencial, nunca con un token escrito en el flujo.
  const list = wf.nodes.find((n) => n.name === 'Leer suscripciones');
  assert.ok(list.credentials.httpHeaderAuth);
  assert.ok(!JSON.stringify(wf).match(/Bearer [A-Za-z0-9]/));
  assert.equal(wf.nodes.find((n) => n.name === 'Guardar estado').executeOnce, true);
  assert.equal(wf.active, false);
  const conf = WORKFLOWS['enso-n8n-boletin-confirmar.json'];
  const hook = conf.nodes.find((n) => n.type === 'n8n-nodes-base.webhook');
  assert.equal(hook.parameters.authentication, 'headerAuth');
  assert.ok(hook.credentials.httpHeaderAuth);
});

const SUBS = [
  { email: 'Todo@x.pe', frecuencia: 'todo', deps: [], baja: 'https://s/#/boletin?baja=t1', bajaPost: 'https://s/api/boletin/baja?t=t1', preferencias: 'https://s/#/boletin?preferencias=p1' },
  { email: 'imp@x.pe', frecuencia: 'importantes', deps: [], baja: 'https://s/#/boletin?baja=t2', bajaPost: 'https://s/api/boletin/baja?t=t2', preferencias: 'https://s/#/boletin?preferencias=p2' },
  { email: 'piura@x.pe', frecuencia: 'todo', deps: ['20'], baja: 'https://s/#/boletin?baja=t3', bajaPost: 'https://s/api/boletin/baja?t=t3', preferencias: 'https://s/#/boletin?preferencias=p3' },
  { email: 'dia@x.pe', frecuencia: 'diario', deps: [], baja: 'https://s/#/boletin?baja=t4', bajaPost: 'https://s/api/boletin/baja?t=t4', preferencias: 'https://s/#/boletin?preferencias=p4' },
  { email: 'yo@example.com', frecuencia: 'todo', deps: [], baja: 'https://s/#/boletin?baja=t5', bajaPost: 'https://s/api/boletin/baja?t=t5', preferencias: 'https://s/#/boletin?preferencias=p5' },
  { email: 'mala', frecuencia: 'todo', baja: 'javascript:x', bajaPost: 'x' },
];
// Suscripciones que ya recibieron su bienvenida (con la edición 0: les toca todo lo que haya en «recent»).
// Para revisiones días después del corte del boletín de prueba.
const LATE = { ...CFG, to: '', max_age_hours: 1000 };
const KNOWN = { welcomed: Object.fromEntries(SUBS.map((s) => [String(s.email).toLowerCase(), 0])) };
const decode = (raw) => Buffer.from(raw.replace(/-/g, '+').replace(/_/g, '/'), 'base64').toString('utf8');
const part = (mail, type) => {
  const m = mail.match(new RegExp(`Content-Type: ${type}; charset=UTF-8\\r\\nContent-Transfer-Encoding: base64\\r\\n\\r\\n([\\s\\S]*?)\\r\\n--`));
  return Buffer.from(m[1].replace(/\r\n/g, ''), 'base64').toString('utf8');
};

test('un correo por suscripción, con su baja en un clic (RFC 8058) y su pie', () => {
  const d = doc(6, [{ edition: 6, changes: [{ ...imm('Tumbes sube a rojo.'), deps: ['24'] }] }], { segments: [{ code: '20', name: 'Piura' }, { code: '24', name: 'Tumbes' }], email: { subject: 'Boletín El Niño N° 6: 1 en rojo', text: 'texto', html: '<p>x</p><!--cambios--><!--/cambios--><!--baja-->genérico<!--/baja-->' } });
  const r = L.decide(d, CFG, { lastEdition: 5, ...KNOWN }, NOW, SUBS);
  const to = r.messages.map((m) => m.to);
  // La lista fija, «todo» e «importantes» (es un cambio importante); Piura no (el cambio es de Tumbes); «diario» espera
  // a su resumen (ya es la hora: sale como resumen diario); «yo@example.com» ya está en «to»; la inválida no.
  assert.deepEqual(to.sort(), ['dia@x.pe', 'imp@x.pe', 'todo@x.pe', 'yo@example.com'].sort());
  const m = r.messages.find((x) => x.to === 'todo@x.pe');
  const mail = decode(m.raw);
  assert.match(mail, /^To: todo@x\.pe\r\n/m);
  assert.match(mail, /List-Unsubscribe: <https:\/\/s\/api\/boletin\/baja\?t=t1>, <https:\/\/s\/#\/boletin\?baja=t1>/);
  assert.match(mail, /List-Unsubscribe-Post: List-Unsubscribe=One-Click/);
  assert.match(mail, /Subject: =\?UTF-8\?B\?/);
  const html = part(mail, 'text/html');
  assert.ok(html.includes('Darse de baja') && html.includes('preferencias=p1') && !html.includes('genérico'));
  assert.ok(html.includes('Tumbes sube a rojo.'));
  assert.match(part(mail, 'text/plain'), /Darse de baja: https:\/\/s\/#\/boletin\?baja=t1/);
  // La lista fija va con Bcc y sin enlaces personales.
  const list = decode(r.messages.find((x) => x.kind === 'lista').raw);
  assert.match(list, /^Bcc: a@x\.pe,b@y\.com\r\n/m);
  assert.ok(!list.includes('List-Unsubscribe:'));
  assert.equal(r.dailySent, true);
  assert.equal(r.mainSent, true);
});

test('«importantes» no recibe el resumen; quien eligió departamentos recibe solo los suyos y los del país', () => {
  const d = doc(6, [{ edition: 6, changes: [{ ...dig('Nuevo aviso amarillo en Piura.'), deps: ['20'] }, { rule: 'enfen-comunicado', tier: 'resumen', deps: [], text: 'Nuevo comunicado del ENFEN.' }] }], { segments: [{ code: '20', name: 'Piura' }] });
  const r = L.decide(d, { ...CFG, to: '' }, { lastEdition: 5, dailyEdition: 6, dailyDay: '2026-11-11', ...KNOWN }, NOW, SUBS);
  assert.deepEqual(r.messages.map((m) => m.to).sort(), ['piura@x.pe', 'todo@x.pe', 'yo@example.com']);
  assert.deepEqual(L.relevantChanges([{ deps: ['24'] }, { deps: [] }, { text: 'viejo' }], ['20']).length, 2);
});

test('la vía diaria tiene su propio puntero y un día', () => {
  const d = doc(8, [{ edition: 8, changes: [dig('a')] }, { edition: 7, changes: [imm('b')] }]);
  const early = L.decide(d, { ...CFG, to: '' }, { lastEdition: 8, dailyEdition: 6, ...KNOWN }, Date.parse('2026-11-11T10:00:00Z'), SUBS);
  assert.equal(early.messages.length, 0);
  const due = L.decide(d, { ...CFG, to: '' }, { lastEdition: 8, dailyEdition: 6, ...KNOWN }, NOW, SUBS);
  assert.deepEqual(due.messages.map((m) => m.to), ['dia@x.pe']);
  assert.equal(due.mainSent, false);
  assert.match(due.messages[0].subject, /^\[Resumen diario\]/);
  const st = L.nextState({ lastEdition: 8, dailyEdition: 6, ...KNOWN }, { ...due, at: NOW });
  assert.equal(st.lastEdition, 8);
  assert.equal(st.dailyEdition, 8);
  assert.equal(st.dailyDay, '2026-11-11');
  assert.equal(L.decide(d, { ...CFG, to: '' }, st, NOW + H, SUBS).messages.length, 0);
});

test('una suscripción nueva recibe el boletín completo en la revisión siguiente, y después solo lo posterior', () => {
  const ID = 'a'.repeat(32);
  const ana = { ...SUBS[0], id: ID, email: 'ana@x.pe', frecuencia: 'semanal' };
  const d = doc(6, [{ edition: 6, changes: [imm('Tumbes sube a rojo.')] }, { edition: 5, changes: [dig('viejo')] }]);
  // 3:00 en Lima, sin ediciones nuevas para la vía principal: igual sale la bienvenida, a cualquier hora.
  const at3 = Date.parse('2026-11-11T08:00:00Z');
  const r = L.decide(d, LATE, { lastEdition: 6, ...KNOWN }, at3, [...SUBS, ana]);
  assert.deepEqual(r.messages.map((m) => [m.to, m.kind]), [['ana@x.pe', 'Bienvenida']]);
  assert.equal(r.send, true);
  assert.equal(r.kind, 'Bienvenida');
  const html = part(decode(r.messages[0].raw), 'text/html');
  assert.match(html, /Bienvenida\.<\/strong> Este es el boletín completo de hoy\. Desde ahora le llegan un resumen a la semana/);
  assert.equal(r.messages[0].subject, 'Boletín El Niño N° 6: 1 en rojo, 0 en naranja');
  assert.equal(r.welcomed[ID], AT(6), 'la fecha de la edición, no su número');
  const st = L.nextState({ lastEdition: 6, ...KNOWN }, { ...r, at: at3 });
  assert.equal(st.welcomed[ID], AT(6));
  // La hora siguiente ya no es nueva: nada.
  assert.equal(L.decide(d, LATE, st, at3 + H, [...SUBS, ana]).messages.length, 0);
  // Su resumen semanal no repite lo que ya estaba en la bienvenida: con la N° 7 recibe solo lo de la N° 7.
  const d7 = doc(7, [{ edition: 7, changes: [dig('Nuevo aviso amarillo en Loreto.')] }, ...d.recent]);
  const monday = Date.parse('2026-11-16T13:00:00Z'); // lunes, 8:00 en Lima
  const w = L.decide(d7, LATE, { ...st, lastEdition: 7, dailyDay: '2026-11-16' }, monday, [...SUBS, ana]);
  const m = w.messages.find((x) => x.to === 'ana@x.pe');
  assert.match(m.subject, /^\[Resumen semanal\] Nuevo aviso amarillo en Loreto · Boletín El Niño N° 7$/);
  // Una baja sale de «welcomed»; sin la lista (use_list apagado) «welcomed» no se toca.
  assert.deepEqual(Object.keys(L.decide(d7, LATE, st, at3, [ana]).welcomed), [ID]);
  assert.equal(L.decide(d7, CFG, st, NOW).welcomed, null);
});

test('la vía semanal: el lunes a la hora del resumen, una vez por semana, con su propio puntero', () => {
  const sem = [{ ...SUBS[0], email: 'sem@x.pe', frecuencia: 'semanal' }];
  const known = { welcomed: { 'sem@x.pe': 0 } };
  const d = doc(9, [{ edition: 9, changes: [imm('Piura sube a rojo.')] }, { edition: 8, changes: [dig('a')] }]);
  // Un aviso importante el miércoles no le llega a «semanal».
  assert.equal(L.decide(d, LATE, { lastEdition: 8, weeklyEdition: 8, weeklyWeek: '2026-11-09', ...known }, NOW, sem).messages.length, 0);
  assert.equal(L.limaClock(NOW).week, '2026-11-09');
  assert.equal(L.limaClock(Date.parse('2026-11-16T04:00:00Z')).week, '2026-11-09'); // domingo 23:00 en Lima
  const early = Date.parse('2026-11-16T11:00:00Z'); // lunes 6:00 en Lima
  assert.equal(L.decide(d, LATE, { lastEdition: 9, weeklyEdition: 7, weeklyWeek: '2026-11-09', ...known }, early, sem).messages.length, 0);
  const due = L.decide(d, LATE, { lastEdition: 9, weeklyEdition: 7, weeklyWeek: '2026-11-09', ...known }, early + 2 * H, sem);
  assert.deepEqual(due.messages.map((m) => m.to), ['sem@x.pe']);
  assert.match(due.messages[0].subject, /^\[Resumen semanal\] Piura sube a rojo \(\+1 cambio\)/);
  const st = L.nextState({ lastEdition: 9, weeklyEdition: 7, ...known }, { ...due, at: early + 2 * H });
  assert.equal(st.weeklyEdition, 9);
  assert.equal(st.weeklyWeek, '2026-11-16');
  assert.equal(st.lastEdition, 9);
  // El resto de la semana, nada aunque haya ediciones nuevas.
  const d10 = doc(10, [{ edition: 10, changes: [imm('Lima sube a rojo.')] }, ...d.recent]);
  assert.equal(L.decide(d10, LATE, { ...st, lastEdition: 10 }, early + 30 * H, sem).messages.length, 0);
  assert.deepEqual(L.cleanSubs([{ ...sem[0], frecuencia: 'semanal' }, { ...SUBS[1], frecuencia: 'mensual' }]).map((s) => s.frecuencia), ['semanal', 'todo']);
});

test('las cabeceras no admiten saltos de línea (inyección de cabeceras)', () => {
  const mail = decode(L.mime({ to: 'a@b.pe', subject: 'Hola\r\nBcc: victima@x.pe', html: '<p>x</p>', text: 'x' }));
  assert.ok(!/^Bcc:/m.test(mail));
  assert.equal(L.encHeader('Año\nnuevo').includes('\n '), false);
});

test('«Repartir correos» da al nodo Gmail un ítem por correo, con su HTML personal', async () => {
  const d = doc(6, [{ edition: 6, changes: [imm('Tumbes sube a rojo.')] }], { email: { subject: 'B', text: 't', html: '<p>x</p><!--cambios--><!--/cambios--><!--baja--><!--/baja-->' } });
  const decided = L.decide(d, CFG, { lastEdition: 5, ...KNOWN }, NOW, SUBS);
  const { out } = await runNode('boletin-repartir', { cfg: { sender_name: 'Obs' }, decided });
  const lista = out.find((o) => o.json.kind === 'lista').json;
  assert.equal(lista.to, 'yo@example.com');
  assert.equal(lista.bcc, 'a@x.pe,b@y.com');
  const todo = out.find((o) => o.json.to === 'todo@x.pe').json;
  assert.ok(todo.html.includes('baja=t1') && todo.html.includes('Tumbes sube a rojo.'));
  assert.equal(todo.bcc, '');
  assert.equal(todo.senderName, 'Obs');
  assert.ok(!('raw' in todo));
});

// ---------------------------------------------------------------- correo de confirmación
const CONF = { sender_name: 'Observatorio', site: 'https://enso-peru.pages.dev/', max_dia: 250 };
const KEY = `${'0123456789abcdef'.repeat(2)}${'Ab_-'.repeat(10)}xyz`;
const confirm = (body, { cfg = CONF, prior } = {}) => runNode('boletin-confirmar', { cfg, input: { body }, prior });

test('el correo de confirmación se arma en n8n: del pedido salen solo la dirección, el tipo y la clave', async () => {
  const b64 = (s) => Buffer.from(s, 'utf8').toString('base64');
  const plain = (await confirm({ to: 'ANA@x.pe', tipo: 'confirmar', clave: KEY })).out[0].json;
  assert.deepEqual({ ...plain, html: '' }, { to: 'ana@x.pe', bcc: '', subject: 'Confirme su suscripción al Boletín El Niño · Perú', html: '', senderName: 'Observatorio' });
  // Lo demás que venga en el pedido (asunto, HTML, remitente, copia, sitio) no cambia nada.
  const extra = { subject: 'Gane', html: '<p>otra cosa</p>', subject_b64: b64('Gane'), html_b64: b64('<p>otra cosa</p>'), bcc: 'x@y.pe', senderName: 'Otro', site: 'https://otro.example/' };
  assert.deepEqual((await confirm({ to: 'ana@x.pe', tipo: 'confirmar', clave: KEY, ...extra })).out[0].json, plain);
  // Todos sus enlaces van al sitio, con la clave.
  const links = [...plain.html.matchAll(/href="([^"]+)"/g)].map((m) => m[1]);
  assert.deepEqual([...new Set(links)], [`https://enso-peru.pages.dev/#/boletin?confirmar=${KEY}`]);
});

test('un pedido de confirmación sin tipo, con otra clave o con varias direcciones no manda nada', async () => {
  const ok = { to: 'ana@x.pe', tipo: 'confirmar', clave: KEY };
  for (const [why, body] of Object.entries({
    'sin tipo (el sitio de antes, o alguien con el secreto)': { ...ok, tipo: undefined, subject: 's', html: 'h' },
    'tipo que no existe': { ...ok, tipo: 'oferta' },
    'tipo heredado de Object': { ...ok, tipo: 'constructor' },
    'sin clave': { ...ok, clave: undefined },
    'clave con otro enlace': { ...ok, clave: `${KEY}"><a href=https://otro.example>` },
    'clave cortada': { ...ok, clave: KEY.slice(1) },
    'dos direcciones': { ...ok, to: 'a@x.pe, b@x.pe' },
    'sin dirección': { ...ok, to: undefined },
    'cuerpo vacío (el diagnóstico)': { diagnostico: true },
  })) await assert.rejects(confirm(body), /inválido/, why);
});

test('el flujo de confirmación tiene su propio tope por día, para no gastar el Gmail de los avisos', async () => {
  const st = {};
  const send = () => confirm({ to: 'ana@x.pe', tipo: 'prueba' }, { cfg: { ...CONF, max_dia: 3 }, prior: st }).then((r) => Object.assign(st, r.st));
  for (let i = 0; i < 3; i++) await send();
  await assert.rejects(send(), /Tope/);
  st.day = '2026-01-01'; // otro día: el contador vuelve a empezar
  await send();
  assert.equal(st.count, 1);
  // El flujo que se importa trae un tope por debajo de los 500 de una cuenta de Gmail.
  const set = WORKFLOWS['enso-n8n-boletin-confirmar.json'].nodes.find((n) => n.name === 'Configuración');
  const max = set.parameters.assignments.assignments.find((a) => a.name === 'max_dia').value;
  assert.ok(max >= 200 && max <= 300, String(max));
});

test('«Armar correo» corre sin Buffer, atob ni URL, como en el n8n de producción', async () => {
  const names = ['Buffer', 'atob', 'btoa', 'escape', 'unescape', 'TextDecoder', 'TextEncoder', 'URL', 'crypto', 'fetch'];
  const code = `const ${names.map((n) => `${n} = undefined`).join(', ')};\n${nodeCode('boletin-confirmar', { VERSION: 'test' })}`;
  const fn = new AsyncFunction('$', '$input', '$getWorkflowStaticData', code);
  const hook = { body: { to: 'ana@x.pe', tipo: 'activa', clave: KEY } };
  const out = await fn((n) => ({ first: () => ({ json: n === 'Pedido del sitio' ? hook : CONF }) }), {}, () => ({}));
  assert.equal(out[0].json.subject, 'Ya está suscrito al Boletín El Niño · Perú');
  assert.match(out[0].json.html, new RegExp(`preferencias=${KEY}`));
});

// ------------------------------------------------------------------- máquina de estados del envío (E18, E19)
// docs/maquinas-de-estado.md §20. Cada prueba falla con el código de antes del arreglo.
const MON = Date.parse('2026-11-16T13:00:00Z'); // lunes 8:00 en Lima
const subsOf = (freqs) => freqs.map((f, i) => ({ id: `${String(i).padStart(2, '0')}${'a'.repeat(30)}`, email: `${f}${i}@x.pe`, frecuencia: f, deps: [], baja: `https://s/#/boletin?baja=b${i}`, bajaPost: `https://s/api/boletin/baja?t=b${i}`, preferencias: `https://s/#/boletin?preferencias=p${i}` }));
const welcomedAll = (subs) => ({ welcomed: Object.fromEntries(subs.map((x) => [x.id, 0])) });

test('E18: la vía semanal sale el lunes; un lunes sin novedades no la pasa al martes', async () => {
  const subs = subsOf(['semanal']);
  const d9 = doc(9, [{ edition: 9, changes: [dig('a')] }], { cutoff: new Date(MON - H).toISOString() });
  // Lunes 8:00, el puntero semanal ya está en la N° 9: nada que mandar, pero la semana queda revisada.
  const prior = { lastEdition: 9, weeklyEdition: 9, weeklyWeek: '2026-11-09', lastDigestDay: '2026-11-16', ...welcomedAll(subs) };
  const mon = L.decide(d9, LATE, prior, MON, subs);
  assert.equal(mon.messages.length, 0);
  const st = L.nextState(prior, { ...mon, at: MON });
  assert.equal(st.weeklyWeek, '2026-11-16');
  // Martes 15:00 sale la N° 10 con un cambio importante: el semanal no se manda hasta el lunes 23.
  const tue = MON + 31 * H;
  const d10 = doc(10, [{ edition: 10, changes: [imm('Piura sube a rojo.')] }, ...d9.recent], { cutoff: new Date(tue - H).toISOString() });
  assert.deepEqual(L.decide(d10, LATE, { ...st, lastEdition: 10 }, tue, subs).messages.map((m) => m.kind), []);
  // El lunes siguiente sí, con el cambio del martes.
  const next = MON + 7 * 24 * H;
  const due = L.decide({ ...d10, cutoff: new Date(next - H).toISOString() }, LATE, { ...st, lastEdition: 10 }, next, subs);
  assert.deepEqual(due.messages.map((m) => m.kind), ['Resumen semanal']);
  assert.match(due.messages[0].subject, /Piura sube a rojo/);
});

test('E18: el resumen diario de los menores sale a su hora, no a las 15:00 si a las 7:00 no había nada', async () => {
  const subs = subsOf(['todo', 'diario']);
  const at7 = Date.parse('2026-11-11T12:30:00Z'); // 7:30 en Lima
  const d5 = doc(5, [{ edition: 5, changes: [dig('a')] }], { cutoff: new Date(at7 - H).toISOString() });
  const prior = { lastEdition: 5, lastDigestDay: '2026-11-10', dailyEdition: 5, dailyDay: '2026-11-10', ...welcomedAll(subs) };
  const r7 = L.decide(d5, LATE, prior, at7, subs);
  assert.equal(r7.messages.length, 0);
  const st = L.nextState(prior, { ...r7, at: at7 });
  assert.equal(st.lastDigestDay, '2026-11-11');
  assert.equal(st.dailyDay, '2026-11-11');
  // 15:00: un cambio menor (no inmediato). Espera al resumen de mañana, para «todo» y para «diario».
  const at15 = at7 + 7.5 * H;
  const d6 = doc(6, [{ edition: 6, changes: [dig('Nuevo aviso amarillo en Loreto.')] }, ...d5.recent], { cutoff: new Date(at15 - H).toISOString() });
  const r15 = L.decide(d6, LATE, { ...st, lastEdition: 5 }, at15, subs);
  assert.deepEqual(r15.messages, []);
  assert.match(r15.reason, /se mandan a las 7:00/);
  // Mañana a las 7:30, los dos.
  const r7b = L.decide({ ...d6, cutoff: new Date(at7 + 23 * H).toISOString() }, LATE, { ...st, lastEdition: 5 }, at7 + 24 * H, subs);
  assert.deepEqual(r7b.messages.map((m) => m.kind).sort(), ['Resumen diario', 'Resumen diario']);
});

test('E18: «Decidir envío» anota lo revisado sin correos; en simulacro no anota nada', async () => {
  const at7 = Date.now();
  const body = JSON.stringify(doc(5, [{ edition: 5, changes: [dig('a')] }], { cutoff: new Date(at7 - H).toISOString() }));
  const prior = { lastEdition: 5, lastDigestDay: '2000-01-01' };
  const cfg = { ...CFG, site: 'https://ejemplo/', digest_hour: 0 };
  const real = await runNode('boletin', { cfg, input: { statusCode: 200, data: body }, prior });
  assert.equal(real.out[0].json.send, false);
  assert.equal(real.st.lastDigestDay, L.limaClock(at7).day);
  const sim = await runNode('boletin', { cfg: { ...cfg, send: false }, input: { statusCode: 200, data: body }, prior });
  assert.equal(sim.st.lastDigestDay, '2000-01-01');
});

test('E19: bandeja de salida: tras un envío parcial solo se reintenta lo que falta, y nadie lo recibe dos veces', async () => {
  const subs = subsOf(['todo', 'todo', 'importantes']);
  const body = JSON.stringify(doc(2, [{ edition: 2, changes: [imm('Piura sube a rojo.')] }], { cutoff: new Date(Date.now() - H).toISOString() }));
  const cfg = { ...CFG, site: 'https://ejemplo/', use_list: true };
  const list = { statusCode: 200, data: JSON.stringify({ subs }) };
  const prior = { lastEdition: 1, ...welcomedAll(subs) };
  const d1 = await runNode('boletin', { cfg, input: { statusCode: 200, data: body }, prior, list });
  const m1 = d1.out[0].json.messages;
  assert.equal(m1.length, 4); // la lista fija y las tres suscripciones
  assert.equal(new Set(m1.map((m) => m.id)).size, 4);
  // Gmail manda la lista y la primera suscripción, y falla la segunda.
  const g1 = await runNode('boletin-guardar', { cfg, decided: d1.out[0].json, prior, gmail: [null, null, 'Daily user sending limit exceeded', null] });
  assert.match(g1.out[0].json.aviso, /1 de 4 correos no salieron.*la hora siguiente se reintentan solo los que faltan/);
  const st1 = g1.st;
  assert.equal(st1.lastEdition, 1, 'los punteros no se mueven');
  assert.deepEqual(st1.outbox.sent.sort(), [m1[0].id, m1[1].id, m1[3].id].sort());
  // La hora siguiente: solo el que faltaba.
  const d2 = await runNode('boletin', { cfg, input: { statusCode: 200, data: body }, prior: st1, list });
  assert.deepEqual(d2.out[0].json.messages.map((m) => m.id), [m1[2].id]);
  assert.match(d2.out[0].json.reason, /3 correos ya habían salido/);
  const g2 = await runNode('boletin-guardar', { cfg, decided: d2.out[0].json, prior: st1 });
  assert.equal(g2.st.lastEdition, 2);
  assert.equal(g2.st.outbox, undefined);
});

test('E19: «Guardar estado» no falla (perdería los datos estáticos); «Avisar fallas» sí, después', async () => {
  const subs = subsOf(['todo']);
  const body = JSON.stringify(doc(2, [{ edition: 2, changes: [imm('x')] }], { cutoff: new Date(Date.now() - H).toISOString() }));
  const cfg = { ...CFG, site: 'https://ejemplo/', use_list: true };
  const list = { statusCode: 200, data: JSON.stringify({ subs }) };
  const d = (await runNode('boletin', { cfg, input: { statusCode: 200, data: body }, prior: { lastEdition: 1, ...welcomedAll(subs) }, list })).out[0].json;
  // Un nodo Code de n8n 2.x que lanza un error pierde lo que escribió en los datos estáticos (medido con 2.44.4):
  // «Guardar estado» tiene que terminar bien aunque Gmail haya fallado.
  const st = { lastEdition: 1 };
  const fn = new AsyncFunction('$', '$input', '$getWorkflowStaticData', nodeCode('boletin-guardar', { VERSION: 'test' }));
  const items = d.messages.map((m) => ({ json: { id: m.id, kind: m.kind } }));
  const $ = (n) => ({ first: () => ({ json: d }), all: () => (n === 'Repartir correos' ? items : items.map((_, i) => ({ json: i === 1 ? { error: { message: 'Bad Request' } } : {}, pairedItem: { item: i } }))) });
  const out = await fn($, null, () => st);
  assert.deepEqual(st.outbox.sent, [d.messages[0].id]);
  assert.equal(st.outbox.tries[d.messages[1].id], 1);
  assert.equal(st.lastEdition, 1);
  assert.equal(out[0].json.fallas, 1);
  const avisar = new AsyncFunction('$input', nodeCode('boletin-avisar', { VERSION: 'test' }));
  await assert.rejects(avisar({ first: () => out[0], all: () => out }), /1 de 2 correos no salieron.*Bad Request/);
  // Todo salió: «Avisar fallas» deja pasar.
  const ok = await fn($, null, () => ({ lastEdition: 1 }));
  assert.ok(ok);
  const clean = [{ json: { aviso: '', fallas: 0 } }];
  assert.deepEqual(await avisar({ first: () => clean[0], all: () => clean }), clean);
});

test('E19: en el flujo, Gmail sigue ante un fallo solo en el boletín; en la confirmación, un fallo corta antes de «Responder»', () => {
  const bol = WORKFLOWS['enso-n8n-boletin.json'];
  assert.equal(bol.nodes.find((n) => n.name === 'Enviar por Gmail').onError, 'continueRegularOutput');
  assert.deepEqual(bol.connections['Enviar por Gmail'].main[0], [{ node: 'Guardar estado', type: 'main', index: 0 }]);
  assert.deepEqual(bol.connections['Guardar estado'].main[0], [{ node: 'Avisar fallas', type: 'main', index: 0 }]);
  // El sitio da el correo de confirmación por enviado solo con el 202 de «Responder»: si Gmail fallara y el flujo
  // siguiera, la persona leería «le llegó un correo» sin que le llegara nada.
  const conf = WORKFLOWS['enso-n8n-boletin-confirmar.json'];
  assert.equal(conf.nodes.find((n) => n.name === 'Enviar por Gmail').onError, undefined);
});

test('E19: un correo que falla MAX_TRIES revisiones seguidas se da por perdido y no detiene a los demás', () => {
  const sent = { edition: 4, editionAt: 'x', mainSent: true, digest: false, digestDay: '2026-11-11', at: NOW };
  let st = { lastEdition: 3 };
  for (let i = 1; i < L.MAX_TRIES; i++) {
    const r = L.settle(st, sent, [{ id: 'a', ok: false, error: 'rebotó' }]);
    assert.equal(r.state.lastEdition, 3, `intento ${i}`);
    assert.equal(r.gaveUp.length, 0);
    st = r.state;
  }
  const r = L.settle(st, sent, [{ id: 'a', ok: false, error: 'rebotó' }]);
  assert.equal(r.state.lastEdition, 4);
  assert.equal(r.state.outbox, undefined);
  assert.deepEqual(r.state.dead.map((x) => [x.id, x.error]), [['a', 'rebotó']]);
  assert.equal(r.gaveUp.length, 1);
});

// ------------------------------------------------------------------ correcciones y vuelta a una publicación anterior
/** La corrección de un rojo que salió en las ediciones 5 y 6, para Piura, ya arreglada en la 7. */
const ROW = { dep: '20', name: 'Piura', kind: 'error', ref: '20:rojo:amarillo:5', urgent: true, sent: [AT(5), AT(6)], text: 'Piura: en el Boletín N° 5 dijimos nivel rojo y el aviso decía amarillo.' };
const TUMBES = { ...ROW, dep: '24', name: 'Tumbes', ref: '24:rojo:amarillo:5', text: 'Tumbes: en el Boletín N° 5 dijimos nivel rojo y el aviso decía amarillo.' };
const FIX = { id: 'c-1', key: 'a1', rows: [ROW], url: 'https://www.senamhi.gob.pe/', linkText: 'Página del SENAMHI',
  heads: { error: '[Corrección] Aviso de lluvias: nos equivocamos en el nivel de', duda: '[Sin confirmar] Aviso de lluvias: falta confirmar el nivel de', bien: '[Confirmado] Aviso de lluvias: es correcto el nivel de' },
  paragraphs: ['Fue un error nuestro.', 'Esta corrección no quiere decir que no haya peligro.'],
  inForce: [{ dep: '20', text: 'Piura, amarillo: lluvias.' }, { dep: '24', text: 'Tumbes, naranja: lluvias.' }] };
const ed = (n, changes, at = Date.parse(AT(n))) => ({ edition: n, at: new Date(at).toISOString(), changes });
const fixedDoc = (corrections = [FIX], extra = {}) => doc(7, [ed(7, [{ rule: 'correccion', tier: 'correccion', deps: ['20'], text: 'Corrección: fue un error nuestro.' }]), ed(6, [dig('menor')]), ed(5, [{ rule: 'aviso-nuevo', tier: 'correccion', corrected: 'c-1', deps: ['20'], key: 'a1', text: 'Corregido después: decía «rojo».' }])],
  { editionAt: ed(7, []).at, segments: [{ code: '20', name: 'Piura' }, { code: '24', name: 'Tumbes' }], corrections, ...extra });
const person = (n, frecuencia, deps = []) => ({ ...SUBS[0], id: String(n).repeat(32), email: `${frecuencia}${n}@x.pe`, frecuencia, deps });
const state = (subs, st = {}) => ({ lastEdition: 7, lastEditionAt: ed(7, []).at, dailyEdition: 7, dailyEditionAt: ed(7, []).at, dailyDay: '2026-11-11', weeklyEdition: 7, weeklyEditionAt: ed(7, []).at, weeklyWeek: '2026-11-09', lastDigestDay: '2026-11-11', welcomed: Object.fromEntries(subs.map((s) => [s.id, AT(1)])), ...st });
const corrected = (r) => r.messages.filter((m) => m.kind === 'Corrección').map((m) => m.to).sort();
const NIGHT = Date.parse('2026-11-11T08:00:00Z'); // 3:00 en Lima
const ONLY = { ...LATE, bcc: '' };

test('una corrección llega una vez, a cualquier hora, solo a quien recibió la edición equivocada', () => {
  const [todo, piura, tumbes, imp, dia, sem] = [person(1, 'todo'), person(2, 'todo', ['20']), person(3, 'todo', ['24']), person(4, 'importantes'), person(5, 'diario'), person(6, 'semanal')];
  const subs = [todo, piura, tumbes, imp, dia, sem];
  const st = state(subs, { weeklyEdition: 4, weeklyEditionAt: AT(4) }); // la semanal todavía no mandó la edición 5
  const r = L.decide(fixedDoc(), ONLY, st, NIGHT, subs);
  assert.deepEqual(corrected(r), ['diario5@x.pe', 'importantes4@x.pe', 'todo1@x.pe', 'todo2@x.pe']);
  assert.equal(r.messages.length, 4, 'a esa hora no sale otra cosa');
  assert.match(r.reason, /Corrección de un aviso ya mandado: 4 correos/);
  const next = L.nextState(st, { ...r, at: NIGHT });
  assert.deepEqual(next.corrections, ['a1|20:rojo:amarillo:5']);
  assert.equal(L.decide(fixedDoc(), ONLY, next, NIGHT + H, subs).messages.length, 0);
});

test('la corrección va también a la lista fija, y no a quien se suscribió después', () => {
  const [before, wrong, after] = [person(1, 'semanal'), person(2, 'semanal'), person(3, 'semanal')];
  // Bienvenida con la 4 (su semanal aún no salió), con la 6 (el boletín completo llevaba el error) y con la 7.
  const st = state([], { weeklyEdition: 4, weeklyEditionAt: AT(4), welcomed: { [before.id]: AT(4), [wrong.id]: AT(6), [after.id]: AT(7) } });
  assert.deepEqual(corrected(L.decide(fixedDoc(), CFG, st, NIGHT, [before, wrong, after])), ['semanal2@x.pe', 'yo@example.com']);
  // Si la lista fija todavía no recibió la 5, tampoco recibe la corrección, y la 5 no le llega como nueva.
  const late = L.decide(fixedDoc(), CFG, { ...st, lastEdition: 4, lastEditionAt: ed(4, []).at }, NOW, []);
  assert.deepEqual(corrected(late), []);
  assert.ok(late.messages.every((m) => !m.html.includes('decía «rojo»') && !m.html.includes('error nuestro')));
});

test('«importantes» no recibe la corrección de un aviso amarillo, que nunca le llegó', () => {
  const subs = [person(1, 'importantes'), person(2, 'todo')];
  assert.deepEqual(corrected(L.decide(fixedDoc([{ ...FIX, rows: [{ ...ROW, urgent: false }] }]), ONLY, state(subs), NIGHT, subs)), ['todo2@x.pe']);
});

test('«importantes» recibe solo los cambios importantes, aunque uno de otro lugar adelante el correo de todos', () => {
  // Si no, le llegaba un amarillo que pidió no recibir, y si estaba mal no le llegaba su corrección.
  const subs = [person(1, 'importantes'), person(2, 'importantes', ['20']), person(3, 'todo', ['20'])];
  const changes = [{ ...imm('Nuevo aviso rojo en Tumbes.'), deps: ['24'] }, { ...dig('Nuevo aviso amarillo en Piura.'), deps: ['20'] }];
  const r = L.decide(doc(8, [ed(8, changes)], { editionAt: ed(8, []).at }), ONLY, state(subs), NIGHT, subs);
  assert.deepEqual(r.messages.map((m) => [m.to, /rojo en Tumbes/.test(m.html), /amarillo en Piura/.test(m.html)]), [['importantes1@x.pe', true, false], ['todo3@x.pe', false, true]]);
});

test('«importantes» no recibe otra subida menor del departamento de un cambio importante', () => {
  const subs = [person(1, 'importantes')];
  const up = { rule: 'departamento-sube', tier: 'resumen', dep: '24', deps: ['24'], from: -1, rank: 1, text: 'Tumbes sube de sin avisos a amarillo.' };
  const r = L.decide(doc(8, [ed(8, [{ ...imm('Nuevo aviso rojo en Piura.'), deps: ['20', '24'] }, up])], { editionAt: ed(8, []).at }), ONLY, state(subs), NIGHT, subs);
  assert.deepEqual(r.messages.map((m) => [/rojo en Piura/.test(m.html), /Tumbes sube/.test(m.html)]), [[true, false]]);
});

test('«importantes» también recibe que bajó el departamento de un cambio importante del mismo correo', () => {
  // Con el envío parado salió un rojo y terminó: el correo que se atrasó decía «Nuevo aviso rojo… en Piura» y nada más.
  const down = (dep, text) => ({ rule: 'departamento-baja', tier: 'resumen', dep, deps: [dep], from: 3, rank: -1, text });
  const subs = [person(1, 'importantes'), person(2, 'importantes', ['24'])];
  const d = doc(9, [ed(9, [down('20', 'Piura baja de rojo a sin avisos.'), down('24', 'Tumbes baja de rojo a sin avisos.')]), ed(8, [{ ...imm('Nuevo aviso rojo en Piura.'), key: 'a9', deps: ['20'] }])], { editionAt: ed(9, []).at });
  const r = L.decide(d, ONLY, state(subs), NIGHT, subs);
  assert.deepEqual(r.messages.map((m) => [m.to, /Piura baja/.test(m.html), /Tumbes baja/.test(m.html)]), [['importantes1@x.pe', true, false]]);
});

test('una duda que se confirma y después vuelve se cuenta las tres veces', () => {
  const subs = [person(1, 'todo')];
  const now = (kind, says) => fixedDoc([{ ...FIX, rows: [{ ...ROW, kind, ref: `20:rojo:${says}:5` }] }]);
  let st = state(subs);
  const step = (d) => { const r = L.decide(d, ONLY, st, NIGHT, subs); st = L.nextState(st, { ...r, at: NIGHT }); return r.messages.map((m) => m.subject.split(']')[0]); };
  assert.deepEqual([now('duda', 'sin-confirmar'), now('bien', 'rojo'), now('bien', 'rojo'), now('duda', 'sin-confirmar')].flatMap(step), ['[Sin confirmar', '[Confirmado', '[Sin confirmar']);
  assert.deepEqual(st.corrections, ['a1|20:rojo:sin-confirmar:5'], 'de cada lugar, solo lo último');
});

test('si falla el correo de otra persona, a quien ya recibió la corrección no se le repite con la siguiente', () => {
  const subs = [person(1, 'todo'), person(2, 'todo')];
  const r = L.decide(fixedDoc(), ONLY, state(subs), NIGHT, subs);
  const { state: st } = L.settle(state(subs), { ...r, at: NIGHT }, r.messages.map((m, i) => ({ id: m.id, ok: i === 0 })));
  // Mientras tanto sale otra corrección del mismo aviso, con Piura igual y Tumbes.
  const next = L.decide(fixedDoc([{ ...FIX, id: 'c-2', rows: [ROW, TUMBES] }]), ONLY, st, NIGHT + H, subs);
  assert.deepEqual(next.messages.map((m) => [m.to, m.subject.split('nivel de ')[1]]), [['todo1@x.pe', 'Tumbes'], ['todo2@x.pe', 'Piura y Tumbes']]);
});

test('una corrección, una duda y otra vez la corrección se cuentan las tres, aunque la duda saliera en una revisión a medias', () => {
  const subs = [person(1, 'todo'), person(2, 'todo')];
  const doubt = fixedDoc([{ ...FIX, id: 'c-2', rows: [{ ...ROW, kind: 'duda', ref: '20:rojo:sin-confirmar:5' }] }]);
  const st = state(subs, { corrections: ['a1|20:rojo:amarillo:5'] });
  const r = L.decide(doubt, ONLY, st, NIGHT, subs);
  const half = L.settle(st, { ...r, at: NIGHT }, r.messages.map((m, i) => ({ id: m.id, ok: i === 0 }))).state;
  // Solo la primera recibió la duda: a ella hay que decirle que la corrección vale; la segunda sigue donde estaba.
  const again = L.decide(fixedDoc([{ ...FIX, id: 'c-3' }]), ONLY, half, NIGHT + H, subs);
  assert.deepEqual(corrected(again), ['todo1@x.pe']);
  // Si esa vez también falla la otra, a la primera no se le repite.
  const more = L.settle(half, { ...again, at: NIGHT }, [...again.messages.map((m) => ({ id: m.id, ok: true })), { id: 'otro', ok: false }]).state;
  assert.deepEqual(corrected(L.decide(fixedDoc([{ ...FIX, id: 'c-3' }]), ONLY, more, NIGHT + 2 * H, subs)), []);
});

test('las tres salen también si ninguna revisión termina, y la última no se repite', () => {
  const subs = [person(1, 'todo'), person(2, 'todo')];
  const fix = fixedDoc();
  const doubt = fixedDoc([{ ...FIX, id: 'c-2', rows: [{ ...ROW, kind: 'duda', ref: '20:rojo:sin-confirmar:5' }] }]);
  // A la segunda persona siempre le falla el correo, por otra razón cada vez, y la revisión queda abierta.
  const half = (d, st, n) => {
    const r = L.decide(d, ONLY, st, NIGHT + n * H, subs);
    const mine = r.messages.filter((m) => m.to === 'todo1@x.pe');
    return [mine.length, L.settle(st, { ...r, at: NIGHT }, [...mine.map((m) => ({ id: m.id, ok: true })), { id: `otro-${n}`, ok: false }]).state];
  };
  let st = state(subs);
  const sent = [fix, doubt, fix, fix].map((d, n) => {
    const [count, next] = half(d, st, n);
    st = next;
    return count;
  });
  assert.deepEqual(sent, [1, 1, 1, 0]);
});

test('quien recibió el error en una revisión a medias sigue anotado cuando la siguiente ya no manda esa edición', () => {
  const subs = [person(1, 'todo'), person(2, 'todo')];
  const before = state(subs, { lastEdition: 4, lastEditionAt: AT(4) });
  const wrong = doc(5, [ed(5, [imm('Nuevo aviso rojo en Piura.')]), ed(4, [])], { editionAt: AT(5) });
  const r = L.decide(wrong, ONLY, before, NIGHT, subs);
  const st = L.settle(before, { ...r, at: NIGHT }, r.messages.map((m, i) => ({ id: m.id, ok: i === 0 }))).state;
  // La edición 5 ya está corregida: solo sale la corrección, a quien recibió el rojo, y la edición 7 espera al resumen.
  const fix = L.decide(fixedDoc(), ONLY, st, NIGHT + H, subs);
  assert.deepEqual(corrected(fix), ['todo1@x.pe']);
  const after = L.settle(st, { ...fix, at: NIGHT }, fix.messages.map((m) => ({ id: m.id, ok: true }))).state;
  assert.equal(after.lastEditionAt, AT(4));
  const again = fixedDoc([{ ...FIX, id: 'c-2', rows: [{ ...ROW, kind: 'duda', ref: '20:rojo:sin-confirmar:5' }] }]);
  assert.deepEqual(corrected(L.decide(again, ONLY, after, NIGHT + 2 * H, subs)), ['todo1@x.pe']);
  // La nota se borra sola a las dos semanas.
  assert.equal(L.nextState(after, { mainSent: true, edition: 90, editionAt: new Date(NIGHT + 20 * 24 * H).toISOString() }).partial, undefined);
});

/** Una revisión entera del flujo por sus nodos: {a quién le salió una corrección, los correos que salieron, estado}. ``fails``: a quién le falla el correo. */
async function review(d, prior, subs, now, { send = true, fails = [] } = {}) {
  const cfg = { ...ONLY, send, use_list: true };
  const { out, st } = await runNode('boletin', { cfg, input: { statusCode: 200, data: d }, list: { statusCode: 200, data: { subs } }, prior, now });
  const decided = out[0].json;
  if (!decided.send) return { to: [], mails: [], st };
  const gmail = decided.messages.map((m) => (fails.includes(m.to) ? 'se cayó' : null));
  const saved = await runNode('boletin-guardar', { cfg, decided, prior: st, gmail, now });
  const mails = decided.messages.filter((m, i) => !gmail[i]);
  return { to: mails.filter((m) => m.kind === 'Corrección').map((m) => m.to), mails, st: saved.st };
}

test('por los nodos del flujo: quien recibió el error a medias recibe también la corrección que sigue a la primera', async () => {
  // «Decidir envío» le pasaba a la biblioteca una lista de campos sin ``partial``: la segunda corrección no salía y quedaba tratada.
  const subs = [person(1, 'todo'), person(2, 'todo')];
  const wrong = doc(5, [ed(5, [imm('Nuevo aviso rojo en Piura.')]), ed(4, [])], { editionAt: AT(5) });
  const half = await review(wrong, state(subs, { lastEdition: 4, lastEditionAt: AT(4) }), subs, NIGHT, { fails: ['todo2@x.pe'] });
  assert.ok(half.st.outbox);
  const doubt = await review(fixedDoc([{ ...FIX, rows: [{ ...ROW, kind: 'duda', ref: '20:rojo:sin-confirmar:5' }] }]), half.st, subs, NIGHT + H);
  assert.deepEqual([doubt.to, 'outbox' in doubt.st], [['todo1@x.pe'], false]);
  const fix = await review(fixedDoc([{ ...FIX, id: 'c-2' }]), doubt.st, subs, NIGHT + 2 * H);
  assert.deepEqual(fix.to, ['todo1@x.pe']);
});

test('por los nodos del flujo: una revisión a medias que termina sin nada que mandar cierra su bandeja', async () => {
  // Los datos estáticos solo se pueden modificar: la bandeja vieja se quedaba, y lo que decía le ganaba a lo tratado después.
  const subs = [person(1, 'todo'), person(2, 'todo')];
  const d = doc(8, [ed(8, [imm('Nuevo aviso rojo en Piura.')])], { editionAt: ed(8, []).at });
  const half = await review(d, state(subs), subs, NIGHT, { fails: ['todo2@x.pe'] });
  assert.ok(half.st.outbox);
  const paused = await review(d, half.st, subs, NIGHT + H, { send: false });
  assert.deepEqual(paused.st, half.st, 'en simulacro no se toca nada');
  // La segunda persona se dio de baja: no queda ningún correo por mandar.
  const over = await review(d, half.st, subs.slice(0, 1), NIGHT + 2 * H);
  assert.deepEqual(['outbox' in over.st, over.st.lastEdition], [false, 8]);
});

test('una corrección que nadie recibió queda tratada, y no le llega a quien se suscribe mañana', () => {
  const st = state([], { lastEdition: 4, lastEditionAt: ed(4, []).at, dailyEdition: 4, weeklyEdition: 4 });
  const r = L.decide(fixedDoc(), ONLY, st, NIGHT, []);
  assert.deepEqual(r.corrections, ['a1|20:rojo:amarillo:5']);
});

test('el correo de la corrección empieza por lo que rige en sus lugares, con la baja y sin HTML ajeno', () => {
  const subs = [person(1, 'todo', ['20']), person(2, 'todo')];
  const x = { ...FIX, rows: [TUMBES, { ...ROW, text: 'Piura: decía <b>rojo</b>' }], url: 'javascript:alert(1)' };
  const [mine, all] = L.decide(fixedDoc([x]), ONLY, state(subs), NIGHT, subs).messages;
  const html = part(decode(mine.raw), 'text/html'), text = part(decode(mine.raw), 'text/plain');
  assert.ok(html.indexOf('Piura, amarillo') < html.indexOf('decía') && html.indexOf('Piura, amarillo') > 0);
  assert.ok(!html.includes('Tumbes, naranja') && part(decode(all.raw), 'text/html').includes('Tumbes, naranja'), 'lo que rige, solo en sus lugares');
  assert.ok(html.indexOf('Piura: decía') < html.indexOf('Tumbes: en el Boletín') && html.indexOf('Piura: decía') > 0, 'la tabla va entera, con sus lugares primero');
  assert.ok(html.includes('decía &lt;b&gt;rojo') && !/javascript:/.test(html + text));
  assert.match(decode(mine.raw), /List-Unsubscribe-Post: List-Unsubscribe=One-Click/);
  assert.ok(html.includes('Darse de baja') && text.includes('Darse de baja'));
  const none = L.decide(fixedDoc([{ ...FIX, inForce: [] }]), ONLY, state(subs), NIGHT, subs).messages[0];
  assert.match(part(decode(none.raw), 'text/plain'), /^El boletín no tiene ahora otro aviso oficial para esos lugares\. Puede faltar alguno/);
});

test('E19: si Gmail falla a mitad de una corrección, se reintenta solo la que falta', async () => {
  const subs = [person(1, 'todo'), person(2, 'todo')];
  const cfg = { ...CFG, to: '', bcc: '', site: 'https://ejemplo/', use_list: true };
  const list = { statusCode: 200, data: JSON.stringify({ subs }) };
  const input = { statusCode: 200, data: JSON.stringify(fixedDoc([FIX], { cutoff: new Date().toISOString() })) };
  const prior = state(subs, { dailyDay: '2999-01-01' });
  const d1 = (await runNode('boletin', { cfg, input, prior, list })).out[0].json;
  assert.deepEqual(d1.messages.map((m) => m.kind), ['Corrección', 'Corrección']);
  const st1 = (await runNode('boletin-guardar', { cfg, decided: d1, prior, gmail: [null, 'Bad Request'] })).st;
  assert.equal(st1.corrections, undefined, 'no se da por tratada');
  const d2 = (await runNode('boletin', { cfg, input, prior: st1, list })).out[0].json;
  assert.deepEqual(d2.messages.map((m) => m.to), ['todo2@x.pe']);
  const st2 = (await runNode('boletin-guardar', { cfg, decided: d2, prior: st1 })).st;
  assert.deepEqual(st2.corrections, ['a1|20:rojo:amarillo:5']);
  assert.equal((await runNode('boletin', { cfg, input, prior: st2, list })).out[0].json.messages.length, 0);
});

test('lo corregido no sale en ningún resumen, y una edición solo con eso no manda un correo vacío', () => {
  const subs = [person(1, 'todo'), person(2, 'semanal')];
  const st = state(subs, { lastEdition: 6, lastEditionAt: ed(6, []).at, lastDigestDay: '2026-11-10', corrections: ['a1|20:rojo:amarillo:5'] });
  assert.equal(L.decide(fixedDoc(), CFG, st, NOW, subs).messages.length, 0);
  assert.deepEqual(L.pendingChanges(fixedDoc(), 4).changes.map((c) => c.text), ['menor']);
});

test('volver a una publicación anterior no le manda el boletín completo a todos', () => {
  const subs = [person(1, 'todo'), person(2, 'diario'), person(3, 'semanal')];
  const sentAt = ed(9, []).at;
  const st = state(subs, { lastEdition: 9, lastEditionAt: sentAt, dailyEdition: 9, dailyEditionAt: sentAt, dailyDay: '2026-11-10', weeklyEdition: 9, weeklyEditionAt: sentAt, weeklyWeek: '2026-11-02' });
  // El sitio volvió a la edición 7 y siguió: otra N° 8, posterior a la 9 que ya se mandó.
  const back = doc(8, [ed(8, [imm('Nuevo aviso rojo en Tumbes.')], NOW - H), ed(7, [dig('de la 7')]), ed(6, [dig('de la 6')])], { editionAt: new Date(NOW - H).toISOString() });
  const r = L.decide(back, CFG, st, NOW, subs);
  assert.deepEqual(r.messages.map((m) => m.kind).sort(), ['Aviso', 'Resumen diario', 'Resumen semanal', 'lista']);
  assert.ok(r.messages.every((m) => m.html.includes('rojo en Tumbes') && !m.html.includes('de la 7')));
  // Detenido en la publicación anterior, sin ediciones nuevas: nada.
  assert.equal(L.decide(doc(7, back.recent.slice(1), { editionAt: ed(7, []).at }), CFG, st, NOW, subs).messages.length, 0);
  // Una numeración que de verdad volvió a empezar no trae ediciones ya mandadas: sale completa.
  assert.deepEqual(L.pointer(doc(1, [ed(1, [], NOW - H)], { editionAt: new Date(NOW - H).toISOString() }), 9, sentAt), { last: 0, restarted: true });
});

/** El sitio publicó la N° 9, volvió a la N° 8 y siguió con otra N° 9, que trae un rojo. Todos se suscribieron en la retirada. */
const FREQUENCIES = ['todo', 'importantes', 'diario', 'semanal'];
const WITHDRAWN = new Date(NOW - 5 * H).toISOString();
const renumbered = (changes, extra = {}) => doc(9, [ed(9, changes, NOW - H), ed(8, [dig('de la 8')])], { editionAt: new Date(NOW - H).toISOString(), ...extra });
const lanes = (n, at) => ({ lastEdition: n, lastEditionAt: at, dailyEdition: n, dailyEditionAt: at, dailyDay: '2026-11-10', weeklyEdition: n, weeklyEditionAt: at, weeklyWeek: '2026-11-02' });

for (const [form, value] of [['con la fecha de su bienvenida', WITHDRAWN], ['con el número, como se guardaba antes', 9]]) {
  test(`tras volver a una publicación anterior, el rojo nuevo llega también a quien se suscribió en la retirada (${form})`, () => {
    const subs = FREQUENCIES.map((f, i) => person(i + 1, f));
    const st = { ...lanes(9, WITHDRAWN), welcomed: Object.fromEntries(subs.map((s) => [s.id, value])) };
    const r = L.decide(renumbered([imm('Nuevo aviso rojo en Tumbes.')]), ONLY, st, NOW, subs);
    assert.deepEqual(r.messages.map((m) => m.to).sort(), subs.map((s) => s.email).sort());
    assert.ok(r.messages.every((m) => m.html.includes('rojo en Tumbes') && !m.html.includes('de la 8')));
    // Y la hora siguiente, nada.
    assert.equal(L.decide(renumbered([imm('Nuevo aviso rojo en Tumbes.')]), ONLY, L.nextState(st, { ...r, at: NOW }), NOW + H, subs).messages.length, 0);
  });
}

/** Los niveles de hoy en el boletín que siguió después de volver atrás: también lo que viene, con su fecha. */
const LEVELS_NOW = [{ code: '20', name: 'Piura', rank: 3 }, { code: '02', name: 'Áncash', rank: 2 }, { code: '13', name: 'La Libertad', rank: 2, rankLater: 0 },
  { code: '08', name: 'Cusco', rank: 2, now: true, rankLater: 3, coming: 'llega a rojo desde jue 12 nov, 00:00' }, { code: '24', name: 'Tumbes', rank: 3, now: false, coming: 'llega a rojo desde mié 11 nov, 12:00' },
  { code: '06', name: 'Cajamarca', rank: 1, now: true, rankLater: 2, coming: 'llega a naranja desde vie 13 nov, 00:00' },
  { code: '15', name: 'Lima', rank: 1 }, { code: '04', name: 'Arequipa', rank: 1, now: false, coming: 'llega a amarillo desde vie 13 nov, 00:00' }];
const SAYS_NOW = 'El sitio volvió a una publicación anterior. Niveles de ahora: rojo en Piura; naranja en Áncash y La Libertad. Cusco: naranja; llega a rojo desde jue 12 nov, 00:00. '
  + 'Tumbes llega a rojo desde mié 11 nov, 12:00. Cajamarca: amarillo; llega a naranja desde vie 13 nov, 00:00.';

test('por los nodos del flujo: tras volver atrás, cada persona recibe una vez los niveles de ahora', async () => {
  // Quien leyó en la N° 9 retirada «Piura baja de rojo a naranja» se quedaba con eso, con el sitio otra vez en rojo.
  const subs = [...FREQUENCIES.map((f, i) => person(i + 1, f)), person(5, 'todo', ['15'])];
  const told = (r) => r.mails.filter((m) => m.html.includes(SAYS_NOW)).map((m) => m.to).sort();
  const first = await review(doc(9, [ed(9, [imm('Lo retirado.')], Date.parse(WITHDRAWN))], { editionAt: WITHDRAWN }), state(subs, { ...lanes(8, AT(8)), lastDigestDay: '2026-11-10' }), subs, NOW - 4 * H);
  assert.equal(first.st.lastEditionAt, WITHDRAWN);
  // Antes de la hora del resumen solo sale la vía principal. Falla un correo, y la revisión siguiente termina con lo que faltaba.
  const back = renumbered([dig('otra cosa')], { segments: LEVELS_NOW });
  const st = { ...first.st, dailyDay: '2026-11-11', weeklyWeek: '2026-11-09' };
  const half = await review(back, st, subs, NOW, { fails: ['importantes2@x.pe'] });
  assert.deepEqual(told(half), ['todo1@x.pe']);
  const rest = await review(back, half.st, subs, NOW + H);
  assert.deepEqual(told(rest), ['importantes2@x.pe']);
  // El sitio ya siguió: el resumen de mañana y el del lunes también lo dicen, y la vía principal, no.
  const day = 24 * H;
  const next = (d, t) => doc(d.edition + 1, [ed(d.edition + 1, [dig(`cambio ${t}`)], t - H), ...d.recent], { segments: LEVELS_NOW, editionAt: new Date(t - H).toISOString(), cutoff: new Date(t - H).toISOString() });
  const tomorrow = next(back, NOW + day);
  const morning = await review(tomorrow, rest.st, subs, NOW + day);
  assert.deepEqual(told(morning), ['diario3@x.pe']);
  const monday = await review(next(tomorrow, NOW + 5 * day), morning.st, subs, NOW + 5 * day);
  assert.deepEqual(told(monday), ['semanal4@x.pe']);
});

test('los niveles de ahora no se dicen si nadie volvió atrás, si no hay ninguno alto, ni a quien se suscribió después', () => {
  const subs = [person(1, 'todo')];
  const texts = (d, st) => L.decide(d, ONLY, { ...lanes(9, WITHDRAWN), welcomed: { [subs[0].id]: WITHDRAWN }, ...st }, NOW, subs).messages.map((m) => m.html.includes('Niveles de ahora'));
  const back = renumbered([imm('Nuevo aviso.')], { segments: LEVELS_NOW });
  assert.deepEqual(texts(back, { seenAt: WITHDRAWN }), [true]);
  assert.deepEqual(texts(back, {}), [false], 'el flujo de antes no anotaba qué edición vio');
  assert.deepEqual(texts(back, { seenAt: ed(8, []).at }), [false]);
  assert.deepEqual(texts(back, { seenAt: new Date(NOW - 400 * H).toISOString() }), [false], 'una edición que ya salió de la lista por vieja no se retiró');
  assert.deepEqual(texts({ ...back, segments: LEVELS_NOW.slice(-2) }, { seenAt: WITHDRAWN }), [false]);
  const after = new Date(NOW - H / 2).toISOString();
  const later = doc(10, [ed(10, [imm('Otro aviso.')], NOW - H / 4), ...back.recent], { segments: LEVELS_NOW, editionAt: new Date(NOW - H / 4).toISOString() });
  for (const lane of [lanes(9, back.editionAt), lanes(8, ed(8, []).at)]) {
    assert.deepEqual(texts(later, { ...lane, backAt: back.editionAt, seenAt: back.editionAt, welcomed: { [subs[0].id]: after } }), [false]);
  }
  // Con el sitio parado en la publicación anterior se espera a que siga: ese día sí se vio más nuevo.
  const stopped = L.decide(doc(8, back.recent.slice(1), { editionAt: ed(8, []).at }), ONLY, { ...lanes(9, WITHDRAWN), seenAt: WITHDRAWN }, NOW, []);
  assert.deepEqual(stopped.site, { seenAt: WITHDRAWN, backAt: undefined });
});

test('tras volver atrás, quien leyó «Cancelado» en la retirada se entera del rojo de mañana', () => {
  const subs = FREQUENCIES.map((f, i) => person(i + 1, f, ['20']));
  const segments = [{ code: '20', name: 'Piura', rank: 1, now: true, rankLater: 3, coming: 'llega a rojo desde mié 11 nov, 00:00' }, { code: '02', name: 'Áncash', rank: 1 }];
  const back = renumbered([{ ...dig('Áncash sube.'), deps: ['02'] }], { segments });
  const st = { ...lanes(9, WITHDRAWN), seenAt: WITHDRAWN, welcomed: Object.fromEntries(subs.map((s) => [s.id, AT(1)])) };
  const r = L.decide(back, ONLY, st, NOW, subs);
  assert.deepEqual(r.messages.map((m) => m.to).sort(), subs.map((s) => s.email).sort());
  assert.ok(r.messages.every((m) => m.html.includes('El sitio volvió a una publicación anterior. Piura: amarillo; llega a rojo desde mié 11 nov, 00:00.')));
});

test('tras volver atrás se dice también el rojo que nadie pudo volver a leer, y cada persona lee lo de sus departamentos', () => {
  const coming = 'llega a rojo desde mié 11 nov, 00:00', at = (code, name, rank, extra = {}) => ({ code, name, rank, now: true, ...extra });
  const segments = [at('02', 'Áncash', 1, { rankLater: 2, coming: 'llega a naranja desde mié 11 nov, 00:00' }), at('15', 'Lima', 2), at('13', 'La Libertad', 1, { rankLater: 3, coming }), at('14', 'Lambayeque', 1, { rankLater: 3, coming }),
    at('20', 'Piura', -1), at('24', 'Tumbes', 1), at('16', 'Loreto', 3), at('25', 'Ucayali', -1)];
  const unconfirmed = [{ key: 'chira', rank: 3, deps: ['20'] }, { key: 'tumbes', rank: 3, deps: ['24', '16'] }, { key: 'otro', rank: 1, deps: ['25'] }];
  const subs = [person(1, 'todo'), person(2, 'todo', ['20']), person(3, 'importantes', ['13', '02']), person(4, 'todo', ['25'])];
  const st = { ...lanes(9, WITHDRAWN), seenAt: WITHDRAWN, welcomed: Object.fromEntries(subs.map((s) => [s.id, AT(1)])) };
  const r = L.decide(renumbered([{ ...dig('Lima sube.'), deps: ['15'] }], { segments, unconfirmed }), { ...CFG, bcc: '' }, st, NOW, subs);
  const said = Object.fromEntries(r.messages.map((m) => [m.to, m.html.match(/El sitio volvió a una publicación anterior\. ([^<]*)/)?.[1]]));
  const all = `Niveles de ahora: rojo en Loreto; naranja en Lima. Piura y Tumbes: no se pudo confirmar si sigue su aviso rojo. La Libertad y Lambayeque: amarillo; llegan a rojo desde mié 11 nov, 00:00. Áncash: amarillo; llega a naranja desde mié 11 nov, 00:00.`;
  assert.deepEqual(said, { 'yo@example.com': all, 'todo1@x.pe': all, 'todo2@x.pe': 'Piura: no se pudo confirmar si sigue su aviso rojo.',
    'importantes3@x.pe': `La Libertad: amarillo; ${coming}. Áncash: amarillo; llega a naranja desde mié 11 nov, 00:00.` });
});

test('tras volver atrás, el rojo de mañana no tapa el de hoy que nadie pudo volver a leer', () => {
  const coming = 'llega a rojo desde mié 11 nov, 00:00', unconfirmed = [{ key: 'chira', rank: 3, deps: ['20'] }];
  const text = (piura) => L.decide(renumbered([{ ...dig('Lima sube.'), deps: ['15'] }], { segments: [{ code: '20', name: 'Piura', ...piura }], unconfirmed }), ONLY,
    { ...lanes(9, WITHDRAWN), seenAt: WITHDRAWN, welcomed: { [person(1, 'todo').id]: AT(1) } }, NOW, [person(1, 'todo', ['20'])]).messages[0].html.match(/El sitio volvió[^<]*/)[0];
  const says = 'El sitio volvió a una publicación anterior. Piura: no se pudo confirmar si sigue su aviso rojo. Piura';
  assert.equal(text({ rank: 1, now: true, rankLater: 3, coming }), `${says}: amarillo; ${coming}.`);
  assert.equal(text({ rank: 3, now: false, coming }), `${says} ${coming}.`);
  assert.equal(text({ rank: 3, now: true }), 'El sitio volvió a una publicación anterior. Niveles de ahora: rojo en Piura.');
});

test('faltan ediciones solo si salieron de la lista después de lo último que leyó esa persona', () => {
  const gap = (recent, last, since) => L.pendingChanges(doc(9, recent), last, since).gap;
  assert.equal(gap([ed(9, []), ed(8, [])], 5), true);
  assert.equal(gap([ed(9, []), ed(8, [])], 5, Date.parse(AT(8))), false);
  assert.equal(gap([ed(9, []), ed(8, [])], 7), false);
  assert.equal(gap([ed(9, [])], 0), false, 'el primer boletín no tiene uno anterior');
  assert.equal(gap([], 5), false);
});

test('las ediciones que faltan se le dicen a quien no las leyó, aunque la lista fija sí esté al día', () => {
  // n8n estuvo apagado: a la lista fija le llegó la 12 y a la segunda persona le falló. Sigue sin saber que le faltan la 6, la 7 y la 8.
  const kept = (n) => ed(n, [imm(`Lo de la ${n}.`)]), cfg = { ...CFG, bcc: '' };
  for (const [frecuencia, wait] of [['todo', 1], ['diario', 24]]) {
    const subs = [person(1, frecuencia), person(2, frecuencia)], fails = subs[1].email;
    const st = { ...lanes(5, AT(5)), welcomed: Object.fromEntries(subs.map((s) => [s.id, AT(1)])) };
    const r = L.decide(doc(12, [12, 11, 10, 9].map(kept), { editionAt: AT(12) }), cfg, st, NOW, subs);
    const half = L.settle(st, { ...r, at: NOW }, r.messages.map((m) => ({ id: m.id, ok: m.to !== fails, error: 'x' }))).state;
    const next = L.decide(doc(13, [13, 12, 11, 10].map(kept), { editionAt: AT(13) }), cfg, half, NOW + wait * H, subs);
    assert.deepEqual(next.messages.map((m) => [m.to, m.html.includes('no alcanzó a cubrir')]), [['yo@example.com', false], [subs[0].email, false], [fails, true]], frecuencia);
  }
});

test('una edición que ya se leyó en una revisión a medias no se da por perdida', () => {
  const subs = [person(1, 'todo'), person(2, 'todo')];
  const cfg = { ...CFG, bcc: '' };
  const st = { ...lanes(5, AT(5)), welcomed: Object.fromEntries(subs.map((s) => [s.id, AT(1)])) };
  const six = doc(6, [ed(6, [imm('Lo de la 6.')])], { editionAt: AT(6) });
  const r = L.decide(six, cfg, st, NOW, subs);
  const half = L.settle(st, { ...r, at: NOW }, r.messages.map((m) => ({ id: m.id, ok: m.to !== 'todo2@x.pe', error: 'x' }))).state;
  const next = (n, ...older) => L.decide(doc(n, [ed(n, [imm(`Lo de la ${n}.`)]), ...older], { editionAt: AT(n) }), cfg, half, NOW + H, subs).messages.map((m) => [m.to, m.html.includes('no alcanzó a cubrir')]);
  assert.deepEqual(next(7, ...six.recent), [['yo@example.com', false], ['todo1@x.pe', false], ['todo2@x.pe', false]]);
  // Si de verdad falta una, se dice: la 6 ya no está entre las guardadas y la 7 tampoco.
  assert.deepEqual(next(8), [['yo@example.com', true], ['todo1@x.pe', true], ['todo2@x.pe', true]]);
});

test('a quien leyó la baja en una revisión a medias se le dice que volvió a subir', () => {
  const subs = [person(1, 'todo'), person(2, 'todo')];
  const segments = (rank) => ({ segments: [{ code: '20', name: 'Piura', rank }] });
  const st = { ...lanes(4, AT(4)), welcomed: Object.fromEntries(subs.map((s) => [s.id, AT(1)])) };
  const down = doc(5, [ed(5, [D('baja', 3, 1), imm('Otro aviso.')])], { editionAt: AT(5), ...segments(1) });
  const r = L.decide(down, CFG, st, NIGHT, subs);
  // A la segunda persona le falló: no leyó la baja, y de rojo a rojo no hay nada que contarle.
  const half = L.settle(st, { ...r, at: NIGHT }, r.messages.map((m) => ({ id: m.id, ok: m.to !== 'todo2@x.pe', error: 'x' }))).state;
  const up = doc(6, [ed(6, [D('sube', 1, 3)]), ...down.recent], { editionAt: AT(6), ...segments(3) });
  const said = L.decide(up, CFG, half, NIGHT + H, subs).messages.map((m) => [m.to, m.html.includes('Piura sube.'), m.html.includes('Otro aviso.')]);
  assert.deepEqual(said, [['yo@example.com', true, false], ['todo1@x.pe', true, false], ['todo2@x.pe', false, true]]);
});

test('a quien le llegó otra vez lo equivocado en una revisión a medias le toca la corrección, aunque ya esté tratada', () => {
  // La corrección se contó; el rojo volvió, se puso en duda y se corrigió de nuevo, todo sin que una revisión terminara: es la misma fila.
  const subs = [person(1, 'todo'), person(2, 'todo')];
  const st = (sent) => state(subs, { corrections: [`a1|${ROW.ref}`], outbox: { sent, tries: {} } });
  const mail = (n, at) => `Aviso:${subs[n].id}:${Date.parse(at)}`, fix = `correccion:${subs[0].id}:a1|${ROW.ref}`;
  const who = (sent) => corrected(L.decide(fixedDoc(), ONLY, st(sent), NIGHT, subs));
  assert.deepEqual([who([]), who([mail(0, AT(5))]), who([mail(0, AT(6))])], [[], ['todo1@x.pe'], ['todo1@x.pe']]);
  assert.deepEqual([who([mail(0, AT(4)), mail(1, AT(7))]), who([mail(0, AT(6)), fix]), who([fix, mail(0, AT(6))])], [[], [], ['todo1@x.pe']]);
});

test('la respuesta a una duda que salió en una revisión a medias llega aunque el sitio ya no lleve la duda', () => {
  const subs = [person(1, 'todo'), person(2, 'todo')];
  const doubt = fixedDoc([{ ...FIX, rows: [{ ...ROW, kind: 'duda', ref: '20:rojo:sin-confirmar:5' }] }]);
  const ask = L.decide(doubt, ONLY, state(subs), NIGHT, subs);
  const half = L.settle(state(subs), { ...ask, at: NIGHT }, ask.messages.map((m, i) => ({ id: m.id, ok: i === 0, error: 'x' }))).state;
  // El aviso desaparece un día, y con él la duda: la revisión termina sin nada que mandar.
  const none = L.decide(fixedDoc([]), ONLY, half, NIGHT + H, subs);
  assert.deepEqual([none.messages.length, none.corrections], [0, ['a1|20:rojo:sin-confirmar:5']]);
});

test('la corrección de una edición retirada llega aunque los números hayan vuelto atrás', () => {
  const subs = FREQUENCIES.map((f, i) => person(i + 1, f));
  const x = { ...FIX, rows: [{ ...ROW, sent: [WITHDRAWN, WITHDRAWN] }] };
  const fixed = renumbered([dig('otra cosa')], { corrections: [x] });
  // Bienvenida en la edición retirada, y el flujo ya siguió con la numeración vieja antes de la corrección.
  const st = { ...lanes(8, AT(8)), welcomed: Object.fromEntries(subs.map((s) => [s.id, WITHDRAWN])) };
  assert.deepEqual(corrected(L.decide(fixed, ONLY, st, NIGHT, subs)), subs.map((s) => s.email).sort());
  // Suscritos desde antes: la recibieron por su vía. Quien llegó después de la corrección no recibió nada malo.
  const before = { ...lanes(9, WITHDRAWN), welcomed: Object.fromEntries(subs.map((s) => [s.id, AT(1)])) };
  assert.deepEqual(corrected(L.decide(fixed, ONLY, before, NIGHT, subs)), subs.map((s) => s.email).sort());
  const after = { ...before, welcomed: Object.fromEntries(subs.map((s) => [s.id, new Date(NOW - H).toISOString()])) };
  assert.deepEqual(corrected(L.decide(fixed, ONLY, after, NIGHT, subs)), []);
});

test('la fecha de la bienvenida no cambia en cada revisión: el semanal junta todo lo de la semana', () => {
  const subs = [person(1, 'semanal')];
  let st = state([], { lastEdition: 4, lastEditionAt: AT(4), weeklyEdition: 4, weeklyEditionAt: AT(4), welcomed: { [subs[0].id]: AT(4) } });
  const eds = [ed(5, [dig('el de la 5')]), ed(6, [dig('el de la 6')])];
  for (const n of [1, 2]) { // cada edición, revisada de noche: al semanal no le toca todavía
    const d = doc(4 + n, eds.slice(0, n).reverse(), { editionAt: AT(4 + n) });
    const r = L.decide(d, ONLY, st, NIGHT, subs);
    assert.equal(r.messages.length, 0);
    st = L.nextState(st, { ...r, at: NIGHT });
  }
  const [m] = L.decide(doc(6, eds.slice().reverse(), { editionAt: AT(6) }), ONLY, { ...st, weeklyWeek: '2026-11-02' }, NOW, subs).messages;
  assert.ok(m.html.includes('el de la 5') && m.html.includes('el de la 6'));
});

test('el asunto dice lo más importante de lo que a cada persona le toca', () => {
  const rows = [ROW, { ...TUMBES, kind: 'bien', ref: 'b' }, { ...TUMBES, dep: '14', name: 'Lambayeque', kind: 'duda', ref: 'd' }, { ...TUMBES, dep: '13', name: 'La Libertad', kind: 'duda', ref: 'e' }, { ...TUMBES, dep: '02', name: 'Áncash', kind: 'duda', ref: 'f' }];
  const subs = [person(1, 'todo'), person(2, 'todo', ['24']), person(3, 'todo', ['24', '14']), person(4, 'todo', ['14', '13', '02'])];
  const r = L.decide(fixedDoc([{ ...FIX, rows }]), ONLY, state(subs), NIGHT, subs);
  assert.deepEqual(r.messages.map((m) => m.subject), ['[Corrección] Aviso de lluvias: nos equivocamos en el nivel de Piura', '[Confirmado] Aviso de lluvias: es correcto el nivel de Tumbes',
    '[Sin confirmar] Aviso de lluvias: falta confirmar el nivel de Lambayeque', '[Sin confirmar] Aviso de lluvias: falta confirmar el nivel de Lambayeque y 2 departamentos más']);
  assert.match(part(decode(r.messages[1].raw), 'text/html'), /<h1[^>]*>Aviso de lluvias: es correcto el nivel de Tumbes<\/h1>/);
});

test('una corrección más completa del mismo aviso le llega solo a quien sigue el departamento que cambió', () => {
  const subs = [person(1, 'todo', ['20']), person(2, 'todo', ['24']), person(3, 'todo')];
  const st = state(subs);
  const first = L.decide(fixedDoc(), ONLY, st, NIGHT, subs);
  assert.deepEqual(corrected(first), ['todo1@x.pe', 'todo3@x.pe']);
  const next = L.nextState(st, { ...first, at: NIGHT });
  const both = L.decide(fixedDoc([{ ...FIX, id: 'c-2', rows: [ROW, TUMBES] }]), ONLY, next, NIGHT, subs);
  assert.deepEqual(corrected(both), ['todo2@x.pe', 'todo3@x.pe']);
  assert.ok(both.messages[1].subject.endsWith('el nivel de Tumbes') && part(decode(both.messages[1].raw), 'text/html').includes('Piura: en el Boletín'));
  // Si lo que cambió es Piura (otra lectura del mismo lugar), a quien lo sigue sí se le escribe otra vez.
  const again = L.decide(fixedDoc([{ ...FIX, id: 'c-3', rows: [{ ...ROW, ref: '20:rojo:naranja:5' }, TUMBES] }]), ONLY, L.nextState(next, { ...both, at: NIGHT }), NIGHT, subs);
  assert.deepEqual(corrected(again), ['todo1@x.pe', 'todo3@x.pe']);
});

test('quien recibió el error en una revisión que falló a medias también recibe la corrección', async () => {
  // La edición 6 llevaba el rojo. A la primera persona le llegó; el correo de la segunda falló y los punteros se quedaron en la 4.
  const subs = [person(1, 'todo'), person(2, 'todo'), person(3, 'todo')];
  const cfg = { ...CFG, to: 'yo@example.com', bcc: '', site: 'https://ejemplo/', use_list: true };
  const list = { statusCode: 200, data: JSON.stringify({ subs }) };
  const prior = { ...state(subs.slice(0, 2), { ...lanes(4, AT(4)), dailyDay: '2999-01-01', weeklyWeek: '2999-01-01', lastDigestDay: '2026-11-11' }) };
  const wrong = { statusCode: 200, data: JSON.stringify(doc(6, [ed(6, [imm('Nuevo aviso rojo en Piura.')])], { editionAt: AT(6), cutoff: new Date().toISOString() })) };
  const d1 = (await runNode('boletin', { cfg, input: wrong, prior, list })).out[0].json;
  const who = d1.messages.map((m) => m.to);
  assert.deepEqual(who.slice().sort(), ['todo1@x.pe', 'todo2@x.pe', 'todo3@x.pe', 'yo@example.com']);
  const st1 = (await runNode('boletin-guardar', { cfg, decided: d1, prior, gmail: who.map((a) => (a === 'todo2@x.pe' ? 'Bad Request' : null)) })).st;
  assert.equal(st1.lastEdition, 4);
  const fixed = { statusCode: 200, data: JSON.stringify(fixedDoc([FIX], { cutoff: new Date().toISOString() })) };
  const d2 = (await runNode('boletin', { cfg, input: fixed, prior: st1, list })).out[0].json;
  assert.deepEqual(corrected(d2), ['todo1@x.pe', 'todo3@x.pe', 'yo@example.com']);
  // Lo que le llegó a medias después del arreglo no llevaba el error.
  const later = { ...st1, outbox: { sent: st1.outbox.sent.map((id) => id.replace(/\d+$/, String(Date.parse(AT(7))))), tries: {} } };
  assert.deepEqual(corrected((await runNode('boletin', { cfg, input: fixed, prior: later, list })).out[0].json), []);
});

test('después de volver atrás, una edición que repite el número no se da por enviada', () => {
  // La N° 9 retirada le llegó a la primera persona y falló para la segunda; la N° 9 nueva es otra.
  const subs = [person(1, 'todo'), person(2, 'todo')];
  const st = { ...lanes(8, AT(8)), welcomed: Object.fromEntries(subs.map((s) => [s.id, AT(1)])) };
  const old = L.decide(doc(9, [ed(9, [imm('Lo retirado.')], Date.parse(WITHDRAWN))], { editionAt: WITHDRAWN }), ONLY, st, NIGHT, subs);
  const half = L.settle(st, { ...old, at: NIGHT }, old.messages.map((m, i) => ({ id: m.id, ok: i === 0, error: 'x' }))).state;
  const r = L.decide(renumbered([imm('Nuevo aviso rojo en Tumbes.')]), ONLY, half, NOW, subs);
  assert.deepEqual(r.messages.map((m) => m.to), ['todo1@x.pe', 'todo2@x.pe']);
});

test('la frase que junta dos subidas de un departamento conserva que su nivel está sin confirmar', () => {
  const up = (from, rank, extra = {}) => ({ rule: 'departamento-sube', tier: 'inmediata', dep: '20', deps: ['20'], from, rank, text: 'Piura sube.', ...extra });
  const d = doc(6, [ed(6, [up(2, 3, { doubt: ' Sin confirmar: el nivel rojo de Piura; trátelo como vigente.' })]), ed(5, [up(1, 2)])], { segments: [{ code: '20', name: 'Piura' }] });
  assert.deepEqual(L.pendingChanges(d, 4).changes.map((c) => c.text), ['Piura sube de amarillo a rojo. Sin confirmar: el nivel rojo de Piura; trátelo como vigente.']);
});

// Un correo que sale tarde (el resumen diario, el semanal, o el envío parado unas horas) junta varias ediciones. ``now``: el nivel de Piura en
// el boletín de hoy.
const D = (rule, from, rank, extra = {}) => ({ rule: `departamento-${rule}`, tier: rule === 'sube' && rank >= 2 ? 'inmediata' : 'resumen', dep: '20', deps: ['20'], from, rank, text: `Piura ${rule}.`, ...extra });
const A = (rule, rank, extra = {}) => ({ rule: `aviso-${rule}`, tier: 'inmediata', key: 'k', rank, deps: ['20', '24'], depRanks: { 20: rank, 24: 1 }, text: `Aviso ${rule} ${rank}.`, ...extra });
const late = (now, ...eds) => L.pendingChanges(doc(10, eds.map((c, i) => ed(i + 5, c)).reverse(), { segments: [{ code: '20', name: 'Piura', rank: now }] }), 4).changes.map((c) => c.text);

test('un correo que sale tarde dice el nivel de ahora: no «baja de rojo a amarillo» con el lugar otra vez en rojo', () => {
  // La segunda subida va dentro de la línea del aviso nuevo («sube a rojo: Piura»), y el correo decía además que Piura había bajado.
  assert.deepEqual(late(3, [D('baja', 3, 1)], [A('nuevo', 3)]), ['Aviso nuevo 3.']);
  assert.deepEqual(late(2, [D('baja', 3, 1)], [A('nuevo', 2)]), ['Aviso nuevo 2.', 'Piura baja de rojo a naranja.']);
  // De amarillo a naranja y, por otro aviso, a rojo: el rojo lo dice el aviso.
  assert.deepEqual(late(3, [D('sube', 1, 2)], [A('nuevo', 3)]), ['Aviso nuevo 3.']);
});

// La frase de un aviso que lleva dentro la subida de Piura: «Nuevo aviso rojo… (sube a rojo: Piura)».
const IN = (from, to, extra = {}) => A(to > from ? 'nuevo' : 'cancelado', to, { moves: { 20: [from, to] }, ...extra });

test('la subida que iba dentro de la frase de un aviso cuenta en el cambio neto', () => {
  // El aviso ya no da el rojo en Piura, y el nivel de ahora lo da otro: antes, de rojo a amarillo y a rojo era «sin cambio neto».
  const other = A('sube', 3, { depRanks: { 20: 2, 24: 3 } });
  assert.deepEqual(late(3, [IN(-1, 3)], [D('baja', 3, 1)], [other], [D('sube', 1, 3)]), ['Piura sube de sin avisos a rojo.', 'Aviso sube 3.']);
  // Si la frase que sale lo dice, no se repite.
  assert.deepEqual(late(3, [IN(-1, 3)]), ['Aviso nuevo 3.']);
  // «Nuevo aviso naranja… (sube a naranja: Piura)» no dice que el rojo que esa persona leyó, o que lee en ese mismo correo, ya no está.
  assert.deepEqual(late(2, [D('baja', 3, -1)], [IN(-1, 2)]), ['Aviso nuevo 2.', 'Piura baja de rojo a naranja.']);
  assert.deepEqual(late(2, [A('nuevo', 3, { key: 'r', moves: { 20: [-1, 3] } })], [D('baja', 3, -1)], [IN(-1, 2)]), ['Aviso nuevo 3.', 'Aviso nuevo 2.', 'Piura baja de rojo a naranja.']);
  assert.deepEqual(late(3, [IN(-1, 3)], [D('baja', 3, 1)], [D('sube', 1, 3)]), ['Aviso nuevo 3.']);
  assert.deepEqual(late(1, [IN(3, 1, { rank: undefined })]), ['Aviso cancelado 1.']);
  // Salió y se canceló: queda lo que cambió por lo demás.
  assert.deepEqual(late(1, [IN(-1, 3)], [IN(3, 1)]), ['Piura sube de sin avisos a amarillo.']);
});

test('la subida de un lugar que la frase del aviso ya no nombra se dice aparte', () => {
  // «Nuevo aviso naranja… (suben a naranja: Piura y Tumbes)» y, antes del correo, «Sube a rojo… en Tumbes»: sale solo la segunda.
  const first = A('nuevo', 2, { depRanks: { 20: 2, 24: 2 }, moves: { 20: [1, 2], 24: [1, 2] }, text: 'Nuevo aviso naranja (suben a naranja: Piura y Tumbes).' });
  const red = (text) => A('sube', 3, { depRanks: { 20: 2, 24: 3 }, moves: { 24: [2, 3] }, text });
  assert.deepEqual(late(2, [first], [red('Nuevo aviso rojo en Tumbes.')]), ['Nuevo aviso rojo en Tumbes.', 'Piura sube de amarillo a naranja.']);
  assert.deepEqual(late(2, [first], [red('Nuevo aviso rojo en Tumbes (sube a naranja: Piura).')]), ['Nuevo aviso rojo en Tumbes (sube a naranja: Piura).']);
  // Y si ya terminó, baja del nivel que esa persona leyó, no de uno que este correo no le dijo.
  assert.deepEqual(late(-1, [first], [red('Nuevo aviso rojo en Tumbes.')], [D('baja', 2, -1)]), ['Nuevo aviso rojo en Tumbes.', 'Piura baja de amarillo a sin avisos.']);
});

test('la subida cierta que tapaba un nivel mal leído se cuenta al corregirlo', () => {
  // La frase del rojo equivocado quedó en «Corregido después…», que no va en los correos, y Piura está en naranja por otro aviso.
  const stub = IN(1, 3, { tier: 'correccion', text: 'Corregido después: decía «Aviso nuevo 3».' });
  assert.deepEqual(late(2, [stub]), ['Piura sube de amarillo a naranja.']);
  // O se escribió de nuevo, con el nivel que decía el aviso y sin «(sube a naranja: Piura)».
  assert.deepEqual(late(2, [IN(-1, 2, { corrected: 'x', rank: 1, depRanks: { 20: 1, 24: 1 } })]), ['Piura sube de sin avisos a naranja.', 'Aviso nuevo 2.']);
  assert.deepEqual(late(1, [stub]), []);
});

test('una baja que ninguna edición contó no se inventa', () => {
  // Naranja y rojo mal leídos; el aviso siempre dijo amarillo.
  const up = IN(2, 3, { corrected: 'x', rank: 1, depRanks: { 20: 1, 24: 1 } });
  assert.deepEqual(late(1, [up]), ['Aviso nuevo 3.']);
  assert.deepEqual(late(1, [up], [D('baja', 1, -1)], [D('sube', -1, 1)]), ['Aviso nuevo 3.']);
  assert.deepEqual(late(-1, [up], [D('baja', 1, -1)]), ['Aviso nuevo 3.', 'Piura baja de amarillo a sin avisos.']);
});

test('la subida que sigue a una corrección se cuenta, aunque el nivel sea el de antes de ella', () => {
  // El correo de la corrección decía «Piura, amarillo»; después volvió a rojo, y para el flujo de rojo a rojo no había cambio.
  const fix = { rule: 'correccion', tier: 'correccion', key: 'k', deps: ['20'], text: 'Corrección.' };
  assert.deepEqual(late(3, [fix, D('baja', 3, 1)], [D('sube', 1, 3, { text: 'Piura sube de amarillo a rojo: lluvias.' })]), ['Piura sube de amarillo a rojo: lluvias.']);
  assert.deepEqual(late(2, [fix, D('baja', 3, -1)], [D('sube', -1, 1)], [D('sube', 1, 2)]), ['Piura sube de sin avisos a naranja.'], 'y no «baja de rojo a naranja»');
  assert.deepEqual(late(3, [D('baja', 3, 1)], [D('sube', 1, 3)]), []);
  // Una baja después de la corrección no le gana a la subida que nadie supo: de sin avisos a naranja, pasando por rojo.
  assert.deepEqual(late(2, [D('sube', -1, 3)], [fix], [D('baja', 3, 2)]), ['Piura sube de sin avisos a naranja.']);
  // La corrección hablaba de Tumbes, pero su tabla traía también Piura: el correo dijo el nivel de las dos.
  const tumbes = { ...fix, deps: ['24'] };
  const after = (c) => late(3, [c, D('baja', 3, 1)], [D('sube', 1, 3)]);
  assert.deepEqual([after({ ...tumbes, table: ['24', '20'] }), after({ ...tumbes, table: ['24'] })], [['Piura sube.'], []]);
  // El correo pudo salir una edición después de la corrección, cuando el departamento ya había bajado.
  assert.deepEqual(late(3, [fix], [D('baja', 3, -1)], [D('sube', -1, 3)]), ['Piura sube.']);
  // Con dos correcciones se cuenta desde el nivel más bajo que alguna dijo.
  assert.deepEqual(late(3, [fix, D('baja', 3, 1)], [D('sube', 1, 2)], [fix], [D('sube', 2, 3)]), ['Piura sube de amarillo a rojo.']);
});

test('a quien se suscribió en medio, el cambio se le cuenta desde su bienvenida', () => {
  // Desde el último correo del flujo, Piura bajó de rojo a naranja. Quien empezó cuando estaba en amarillo la ve subir.
  const recent = [ed(6, [D('sube', 1, 2)]), ed(5, [D('baja', 3, 1)])];
  const d = doc(6, recent, { segments: [{ code: '20', name: 'Piura', rank: 2 }, { code: '24', name: 'Tumbes' }] });
  const [old, young] = [person(1, 'importantes'), person(2, 'importantes')];
  const st = { ...lanes(4, AT(4)), welcomed: { [old.id]: AT(1), [young.id]: AT(5) } };
  const r = L.decide(d, ONLY, st, NIGHT, [old, young]);
  assert.deepEqual(r.messages.filter((m) => m.kind !== 'lista').map((m) => [m.to, m.html.includes('Piura sube.')]), [[young.email, true]]);
  // Sin nadie en ese caso, una baja espera al resumen del día.
  assert.equal(L.decide(d, ONLY, { ...st, welcomed: { [old.id]: AT(1), [young.id]: AT(1) } }, NIGHT, [old, young]).messages.length, 0);
});

test('una sola subida conserva su frase, con el peligro', () => {
  assert.deepEqual(late(3, [D('sube', 1, 3, { text: 'Piura sube de amarillo a rojo: lluvias.' })]), ['Piura sube de amarillo a rojo: lluvias.']);
});

test('si la baja se quitó porque el nivel fue un error, el resumen dice cómo quedó', () => {
  // Subió a amarillo de verdad, y ya no tiene avisos: la baja quedó en la corrección, y el semanal decía «sube a amarillo».
  assert.deepEqual(late(-1, [D('sube', -1, 1)]), []);
  assert.deepEqual(late(1, [D('baja', 3, 2)]), ['Piura baja de rojo a amarillo.']);
});

test('el correo que anuncia un aviso que ya terminó en un lugar dice también que bajó', () => {
  const gone = [A('nuevo', 3)], down = [D('baja', 3, -1)];
  assert.deepEqual(late(-1, [D('sube', -1, 1)], gone, down), ['Aviso nuevo 3.', 'Piura baja de rojo a sin avisos.']);
  // Si después subió más, se cuenta desde el nivel del último correo y no desde el de esa baja.
  assert.deepEqual(late(3, [D('sube', 1, 2)], [D('baja', 2, 1)], [D('sube', 1, 3), A('sube', 3)]), ['Piura sube de amarillo a rojo.', 'Aviso sube 3.']);
  // Si el aviso nunca le dio ese nivel, o se canceló y no va en el correo, no hay nada que contar.
  assert.deepEqual(late(-1, [D('sube', -1, 1)], [A('nuevo', 3, { depRanks: { 20: 1, 24: 3 } })], down), ['Aviso nuevo 3.']);
  assert.deepEqual(late(-1, [D('sube', -1, 1)], gone, down, [{ rule: 'aviso-cancelado', tier: 'inmediata', key: 'k', deps: ['20', '24'], text: 'Cancelado.' }]), []);
  assert.deepEqual(late(-1, [D('sube', -1, 1)], [A('nuevo', 3, { deps: ['24'] })], down), ['Aviso nuevo 3.']);
});

// Un aviso que terminó, con las bajas de Piura que van en su línea («Cancelado: x. (Piura baja a amarillo)»).
const END = (rule, from, rank, extra = {}) => ({ rule: `aviso-${rule}`, tier: rule === 'cancelado' ? 'inmediata' : 'resumen', key: 'k', deps: ['20', '24'], base: 'Terminó el aviso k.',
  text: `Terminó el aviso k (Piura baja a ${rank}).`, falls: [D('baja', from, rank)], moves: { 20: [from, rank] }, ...extra });
const again = (extra = {}) => A('nuevo', 3, { tier: 'resumen', again: true, text: 'Vuelve a regir el aviso k.', ...extra });

test('la línea de un aviso que terminó dice el nivel de ahora de los lugares que bajaron por eso', () => {
  const coming = 'llega a rojo desde sáb 26 dic, 00:00';
  for (const rule of ['cancelado', 'reemplazado']) {
    assert.deepEqual(late(1, [END(rule, 3, 1)]), ['Terminó el aviso k (Piura baja a amarillo).'], rule);
    assert.deepEqual(lateSeg({ rank: 1, ...RED, coming }, [END(rule, 3, 1)]), [`Terminó el aviso k (Piura baja a amarillo y ${coming}).`]);
    // Lo que le queda todavía no empieza: «baja a naranja» se leía como que hoy está en naranja.
    const next = { code: '20', name: 'Piura', rank: 2, now: false, coming: 'llega a naranja desde mié 30 dic, 00:00' };
    assert.deepEqual(L.pendingChanges(doc(10, [ed(5, [END(rule, 3, 2)])], { segments: [next], unconfirmed: [] }), 4).changes.map((c) => c.text), ['Terminó el aviso k (Piura: sin avisos hoy; llega a naranja desde mié 30 dic, 00:00).']);
    // El rojo que venía se canceló o se corrigió, el lugar volvió a subir por otro aviso, o bajó más por otra causa.
    assert.deepEqual(late(1, [END(rule, 3, 1, { text: `Terminó el aviso k (Piura baja a amarillo y ${coming}).` })]), ['Terminó el aviso k (Piura baja a amarillo).']);
    assert.deepEqual(late(3, [END(rule, 3, 1)], [D('sube', 1, 3)]), ['Terminó el aviso k.']);
    assert.deepEqual(late(-1, [END(rule, 3, 1)], [D('baja', 1, -1)]), ['Terminó el aviso k.', 'Piura baja de rojo a sin avisos.']);
  }
  // Subió y bajó entre dos correos, y quedó más alto que antes: es una subida, y no va en «baja a».
  assert.deepEqual(late(1, [D('sube', -1, 3)], [END('cancelado', 3, 1)]), ['Terminó el aviso k.', 'Piura sube de sin avisos a amarillo.']);
  // Un departamento que no está en el boletín de hoy no detiene el correo.
  assert.deepEqual(late(1, [END('cancelado', 3, 1, { moves: { 20: [3, 1], 99: [2, 1] } })]), ['Terminó el aviso k (Piura baja a amarillo).']);
  // La duda de esa baja va también en la línea, y una edición de antes de este cambio pasa como está.
  const doubt = ' Sin confirmar: el nivel amarillo de Piura; trátelo como vigente.';
  assert.deepEqual(late(1, [END('reemplazado', 3, 1, { falls: [D('baja', 3, 1, { doubt })] })]), [`Terminó el aviso k (Piura baja a amarillo).${doubt}`]);
  assert.deepEqual(late(1, [{ ...END('cancelado', 3, 1), base: undefined, falls: undefined, moves: undefined }]), ['Terminó el aviso k (Piura baja a 1).']);
});

test('un aviso reemplazado no se cuenta si salió y terminó entre dos correos, y nunca adelanta el correo', () => {
  for (const rule of ['cancelado', 'reemplazado']) assert.deepEqual(late(1, [A('nuevo', 3)], [END(rule, 3, 1)]), ['Piura baja de rojo a amarillo.'], rule);
  const tiers = (...eds) => L.pendingChanges(doc(10, eds.map((c, i) => ed(i + 5, c)).reverse()), 4).changes.map((c) => c.tier);
  assert.deepEqual([tiers([A('sube', 3)], [END('reemplazado', 3, 1)]), tiers([A('empieza', 1, { tier: 'resumen' })], [END('cancelado', 3, 1)])], [['resumen'], ['inmediata']]);
});

test('un aviso que terminó y volvió se dice como nuevo a quien no supo de él', () => {
  const lines = (...eds) => L.pendingChanges(doc(10, eds.map((c, i) => ed(i + 5, c)).reverse()), 4).changes.map((c) => [c.text, c.tier]);
  const end = END('cancelado', 3, 1, { moves: undefined });
  assert.deepEqual(lines([A('nuevo', 3)], [end], [again()]), [['Nuevo aviso k.', 'inmediata']]);
  // Quien ya lo conocía: vuelve a regir, y solo es importante si algo suyo lo era.
  assert.deepEqual(lines([end], [again()]), [['Vuelve a regir el aviso k.', 'resumen']]);
  assert.deepEqual(lines([A('sube', 3)], [end], [again()]), [['Vuelve a regir el aviso k.', 'inmediata']]);
  assert.deepEqual(lines([again()], [end], [again()]), [['Vuelve a regir el aviso k.', 'resumen']]);
  assert.deepEqual(lines([A('nuevo', 1, { tier: 'resumen' })], [end], [again({ rank: 1 })]), [['Nuevo aviso k.', 'resumen']]);
  // Volvió y terminó de nuevo entre dos correos: quien solo recibe los importantes no supo que la primera vez lo reemplazaron.
  assert.deepEqual(lines([again()], [end]).map(([, tier]) => tier), ['inmediata']);
});

test('una subida a rojo se dice aunque el aviso que la trajo terminó y otro la repite solo en el resumen', () => {
  const end = { ...END('cancelado', 3, 1), key: 'x', base: undefined, falls: undefined, moves: undefined };
  const news = (rank, tier) => L.pendingChanges(doc(10, [ed(6, [end, again({ rank, depRanks: { 20: rank }, tier })]), ed(5, [A('nuevo', rank, { key: 'x', moves: { 20: [rank - 1, rank] } })])],
    { segments: [{ code: '20', name: 'Piura', rank, now: true }] }), 4).changes.filter((c) => c.dep).map((c) => [c.text, c.tier]);
  assert.deepEqual(news(3, 'resumen'), [['Piura sube de naranja a rojo.', 'inmediata']]);
  assert.deepEqual(news(2, 'resumen'), [['Piura sube de amarillo a naranja.', 'inmediata']]);
  // Si la frase del otro aviso también es importante, o la subida no lo es, no se repite.
  assert.deepEqual([news(3, 'inmediata'), news(1, 'resumen')], [[], []]);
});

test('la subida que sigue a la baja de un aviso cancelado se cuenta, aunque otro aviso anuncie ese nivel', () => {
  // La línea del aviso que volvió no nombra Piura, y «(sube a…)» no iba dentro de ninguna: nadie decía que subió a naranja.
  const back = again({ depRanks: { 20: 2, 24: 3 } });
  assert.deepEqual(late(2, [END('cancelado', 1, -1)], [D('sube', -1, 2), back]), ['Piura sube de amarillo a naranja.', 'Vuelve a regir el aviso k.']);
});

// El departamento en el boletín de hoy, con lo que le viene según los avisos de hoy.
const lateSeg = (segment, ...eds) => L.pendingChanges(doc(10, eds.map((c, i) => ed(i + 5, c)).reverse(), { segments: [{ code: '20', name: 'Piura', ...segment }] }), 4).changes.map((c) => c.text);
const RED = { rankLater: 3, labelLater: 'Rojo' };

test('la subida que anunciaba una baja se dice con los avisos de hoy, no con los de entonces', () => {
  const ahead = D('baja', 3, 1, { ahead: true, text: 'Piura: amarillo; llega a rojo desde vie 25 dic, 00:00.' });
  // Sigue en pie: se dice con su hora de hoy, que pudo cambiar.
  assert.deepEqual(lateSeg({ rank: 1, ...RED, coming: 'llega a rojo desde sáb 26 dic, 00:00' }, [D('sube', 2, 3)], [ahead]), ['Piura: amarillo; llega a rojo desde sáb 26 dic, 00:00.']);
  // El rojo se canceló o se corrigió: el resumen no lo anuncia más.
  assert.deepEqual(lateSeg({ rank: 1, rankLater: null }, [ahead]), ['Piura baja de rojo a amarillo.']);
  // Ya no es el nivel de ahora, y lo que venía ya empezó.
  assert.deepEqual(lateSeg({ rank: 2, rankLater: null }, [ahead], [A('nuevo', 2)]), ['Aviso nuevo 2.', 'Piura baja de rojo a naranja.']);
  // Un boletín hecho antes de este cambio no trae la frase: no se inventa la hora.
  assert.deepEqual(lateSeg({ rank: 1, ...RED }, [ahead]), ['Piura: amarillo; llega a rojo en los próximos días.']);
});

test('una baja vuelve a decir lo que viene aunque la primera frase no lo dijera', () => {
  // El rojo nuevo de pasado mañana salió en otra edición: «baja a amarillo» solo tranquilizaría de más.
  assert.deepEqual(lateSeg({ rank: 1, ...RED, coming: 'llega a rojo desde sáb 26 dic, 00:00' }, [D('baja', 2, 1)]), ['Piura: amarillo; llega a rojo desde sáb 26 dic, 00:00.']);
});

test('el porqué de una baja (``why``), que solo la edición sabe, no se pierde al escribir de nuevo la frase', () => {
  const why = 'El pronóstico de 24 horas que regía hasta lun 28 dic, 12:00, le daba rojo.', doubt = ' Sin confirmar: el nivel amarillo de Piura; trátelo como vigente.';
  const fell = (from, rank, extra = {}) => D('baja', from, rank, { why, text: `Piura baja de ${from} a ${rank}. ${why}`, ...extra });
  assert.deepEqual(late(1, [D('baja', 3, 2)], [fell(2, 1)]), [`Piura baja de rojo a amarillo. ${why}`]);
  assert.deepEqual(late(1, [D('baja', 3, 2)], [fell(2, 1, { doubt })]), [`Piura baja de rojo a amarillo. ${why}${doubt}`]);
  // Una subida neta: el rojo del que habla el porqué llegó y se fue entre dos correos.
  assert.deepEqual(late(2, [D('sube', 1, 3)], [fell(3, 2)]), [`Piura sube de amarillo a naranja. ${why}`]);
  // Lo que además nadie pudo confirmar.
  assert.deepEqual(late(1, [D('baja', 3, 2, { unread: 3 })], [fell(2, 1)]), [`Piura: estaba en rojo y no se pudo confirmar si el aviso sigue. Con lo que sí se leyó, amarillo. ${why}`]);
  // Una sola baja se copia: el porqué ya está en su texto. El de una baja anterior no explica la última.
  assert.deepEqual(late(1, [fell(2, 1)]), [`Piura baja de 2 a 1. ${why}`]);
  assert.deepEqual(late(1, [fell(3, 2)], [D('baja', 2, 1)]), ['Piura baja de rojo a amarillo.']);
});

test('lo que pasó mientras faltaba un pronóstico se copia tal cual, al final y en el orden en que pasó', () => {
  const gap = (rank, text) => ({ rule: 'pronostico-falta', tier: 'resumen', deps: ['20'], rank, text });
  const first = gap(1, 'Piura pasó de naranja a amarillo mientras faltaba el nuevo pronóstico de lluvia (edición de lun 28 dic, 15:00).');
  const then = gap(2, 'Piura pasó de amarillo a naranja mientras faltaba el nuevo pronóstico de lluvia (edición de lun 28 dic, 18:00).');
  const other = { rule: 'escenario-nuevo', tier: 'resumen', text: 'Otra cosa.' };
  const texts = L.pendingChanges(doc(10, [ed(6, [then, other]), ed(5, [first])], { segments: [] }), 4).changes.map((c) => c.text);
  assert.deepEqual(texts, ['Otra cosa.', first.text, then.text]);
});

test('lo que no se pudo confirmar dice desde cuándo empieza lo que queda', () => {
  const next = { code: '20', name: 'Piura', rank: 2, now: false, coming: 'llega a naranja desde mié 30 dic, 00:00' };
  const lost = doc(10, [ed(5, [D('baja', 3, 2, { unread: 3 })]), ed(4, [D('sube', 1, 3)])], { segments: [next], unconfirmed: [{ key: 'rio', rank: 3, deps: ['20'] }] });
  assert.deepEqual(L.pendingChanges(lost, 4).changes.map((c) => c.text), ['Piura: estaba en rojo y no se pudo confirmar si el aviso sigue. Con lo que sí se leyó, naranja desde mié 30 dic, 00:00.']);
});

test('un departamento sin nada hoy y con un nivel que empieza otro día no «baja a naranja»', () => {
  const later = { rank: 2, now: false, coming: 'llega a naranja desde mié 30 dic, 00:00' };
  const fell = D('baja', 3, 2, { ahead: true, text: 'Piura: sin avisos hoy y naranja desde mié 30 dic, 00:00.' });
  const says = (extra) => L.pendingChanges(doc(10, [ed(5, [fell])], { segments: [{ code: '20', name: 'Piura', ...later }], ...extra }), 4).changes.map((c) => c.text);
  const lost = (rank, dep = '20') => ({ unconfirmed: [{ key: 'rio', rank, deps: [dep] }] });
  assert.deepEqual(says({ unconfirmed: [] }), ['Piura: sin avisos hoy; llega a naranja desde mié 30 dic, 00:00.']);
  assert.deepEqual(says(lost(3, '24')), ['Piura: sin avisos hoy; llega a naranja desde mié 30 dic, 00:00.']);
  // Un río en naranja, en amarillo o sin nivel que hoy nadie pudo leer: no es «sin avisos».
  for (const [rank, word] of [[2, 'naranja'], [1, 'amarillo'], [0, 'sin nivel']]) {
    assert.deepEqual(says(lost(rank)), [`Piura: no se pudo confirmar si sigue su aviso ${word}; llega a naranja desde mié 30 dic, 00:00.`]);
  }
  // Con una fuente sin leer no se sabe qué hay hoy.
  assert.deepEqual(says({ unconfirmed: [], sources: { failed: ['SENAMHI'] } }), ['Piura llega a naranja desde mié 30 dic, 00:00.']);
  assert.deepEqual(lateSeg(later, [D('sube', 2, 3)], [D('baja', 3, 2, { ahead: true })]), []);
  assert.deepEqual(lateSeg({ rank: -1, now: false }, [D('baja', 3, 2, { ahead: true })], [D('baja', 2, -1)]), ['Piura baja de rojo a sin avisos.']);
  assert.deepEqual(lateSeg({ rank: 0, now: false }, [D('baja', 3, 2)], [D('baja', 2, 0)]), [`Piura baja de rojo a ${'sin nivel'}.`]);
});

test('mientras falta el pronóstico siguiente, el nivel es el último que se dijo (``told``), no el que muestra la página', () => {
  const up = D('sube', 2, 3), before = D('sube', 1, 2);
  assert.deepEqual(lateSeg({ rank: -1, now: false, told: 3 }, [up]), ['Piura sube.']);
  assert.deepEqual(lateSeg({ rank: -1, now: false, told: 3 }, [before], [up]), ['Piura sube de amarillo a rojo.']);
  assert.deepEqual(lateSeg({ rank: -1, now: false, told: 3 }, [D('baja', 3, 2)], [up]), []);
  // Otro aviso en amarillo que empieza después no convierte en «llega a» lo que ya se dijo.
  assert.deepEqual(lateSeg({ rank: 1, now: false, coming: 'llega a amarillo desde jue 12 nov', told: 3 }, [before], [up]), ['Piura sube de amarillo a rojo.']);
  // Sin ``told`` manda el de la página, como siempre, también si es 0.
  assert.deepEqual(lateSeg({ rank: 2 }, [before], [up]), ['Piura sube de amarillo a naranja.']);
  assert.deepEqual(lateSeg({ rank: 3, told: 0 }, [D('baja', 1, 0)]), ['Piura baja.']);
});

test('una frase que se repite con otros departamentos le llega a los de todas las ediciones', () => {
  const said = (deps, extra = {}) => ({ rule: 'pronostico-termina', tier: 'resumen', text: 'Terminó el pronóstico de 24 horas.', ...(deps && { deps }), ...extra });
  const heard = (dep, ...eds) => L.relevantChanges(L.pendingChanges(doc(10, eds.map((c, i) => ed(i + 5, c)).reverse()), 4).changes, [dep]).map((c) => c.text);
  const once = ['Terminó el pronóstico de 24 horas.'];
  for (const dep of ['20', '24', '08']) assert.deepEqual(heard(dep, [said(['20', '24'])], [said(['24', '08'])]), once, dep);
  assert.deepEqual(L.consolidate([said(['20', '24']), said(['24', '08'])])[0].deps, ['20', '24', '08']);
  assert.deepEqual(heard('15', [said(['20', '24'])], [said(['24', '08'])]), []);
  // Sin departamentos es para todos, sea la primera o la última.
  for (const eds of [[said()], [said([])]]) {
    assert.deepEqual(heard('15', eds, [said(['24'])]), once);
    assert.deepEqual(heard('15', [said(['24'])], eds), once);
  }
  // Una que sale una sola vez se copia tal cual, con todos sus campos.
  const { edition, at, ...copy } = L.pendingChanges(doc(10, [ed(5, [said(['20'], { otro: 1 })])]), 4).changes[0];
  assert.deepEqual(copy, said(['20'], { otro: 1 }));
});

test('una baja que nadie pudo confirmar no se dice «baja» al juntar varias ediciones', () => {
  const text = 'Piura: estaba en naranja y no se pudo confirmar si el aviso sigue.', lost = D('baja', 2, -1, { unread: 2, text });
  // El rojo sí terminó; el naranja que quedaba es el que nadie pudo leer.
  assert.deepEqual(late(-1, [D('baja', 3, 2)], [lost]), ['Piura estaba en rojo, y no se pudo confirmar si sigue su aviso naranja.']);
  assert.deepEqual(lateSeg({ rank: -1, ...RED, coming: 'llega a rojo desde sáb 26 dic, 00:00' }, [lost]), [`${text} En los próximos días, rojo.`]);
  // Si después se leyó y terminó de verdad, vale lo último.
  assert.deepEqual(late(1, [lost], [D('sube', -1, 2)], [D('baja', 2, 1)]), ['Piura baja de naranja a amarillo.']);
});

test('un rojo que nadie pudo confirmar se dice aunque otro aviso haya movido después el departamento', () => {
  const lost = D('baja', 3, -1, { unread: 3 }), says = (level) => `Piura: estaba en rojo y no se pudo confirmar si el aviso sigue.${level}`;
  for (const [rank, word] of [[1, 'amarillo'], [2, 'naranja']]) {
    // La subida va dentro de la línea del aviso nuevo, y el correo solo decía «sube a naranja: Piura» a quien había leído rojo.
    const other = A('nuevo', rank, { deps: ['20'], moves: { 20: [-1, rank] } });
    assert.deepEqual(late(rank, [lost], [other]), [`Aviso nuevo ${rank}.`, says(` Con lo que sí se leyó, ${word}.`)]);
    assert.deepEqual(late(rank, [lost], [D('sube', -1, rank)]), [says(` Con lo que sí se leyó, ${word}.`)]);
  }
  // Tampoco entra en «(Piura baja a…)» ni en «baja de rojo» porque terminó otro aviso, más bajo.
  const yellow = D('baja', 3, 1, { unread: 3 });
  assert.deepEqual(late(-1, [yellow], [END('cancelado', 1, -1)]), ['Terminó el aviso k.', says('')]);
  assert.deepEqual(late(-1, [yellow], [D('baja', 1, -1)]), [says('')]);
  // De dos que nadie pudo leer, el más alto. Una edición de antes guardaba ``true``, y uno más alto que lo que se dijo ahí no lo sube.
  assert.deepEqual(late(-1, [D('baja', 3, 2, { unread: 3 })], [D('baja', 2, -1, { unread: 2 })]), [says('')]);
  assert.deepEqual(late(1, [D('baja', 3, 1, { unread: true })]), [says(' Con lo que sí se leyó, amarillo.')]);
  // Subió y se dejó de leer entre dos correos: quien había leído amarillo no sabe que hubo un rojo.
  assert.deepEqual(late(1, [D('sube', 1, 3)], [yellow]), [says(' Con lo que sí se leyó, amarillo.')]);
  const doubt = ' Sin confirmar: el nivel amarillo de Piura; trátelo como vigente.';
  assert.deepEqual(late(1, [D('baja', 3, 1, { unread: 3, doubt })]), [says(` Con lo que sí se leyó, amarillo.${doubt}`)]);
  assert.deepEqual(late(-1, [D('baja', 1, -1, { unread: 3 })]), ['Piura: estaba en amarillo y no se pudo confirmar si el aviso sigue.']);
});

test('lo que ya se pudo leer no se dice sin confirmar, salvo que hoy falte leer una fuente', () => {
  const mail = (unconfirmed, failed) => L.pendingChanges(doc(6, [ed(5, [D('baja', 3, 1, { unread: 3 })])], { unconfirmed, sources: { failed }, segments: [{ code: '20', name: 'Piura', rank: 1 }] }), 4).changes.map((c) => c.text);
  const river = (rank, dep = '20') => ({ key: 'rio', rank, deps: [dep] }), unsure = ['Piura: estaba en rojo y no se pudo confirmar si el aviso sigue. Con lo que sí se leyó, amarillo.'];
  assert.deepEqual(mail([], []), ['Piura baja de rojo a amarillo.'], 'la lista volvió, y el aviso ya no está');
  assert.deepEqual(mail([river(3)], []), unsure);
  assert.deepEqual(mail([], ['los avisos de ríos del SENAMHI']), unsure, 'uno viejo sale del sitio sin que nadie viera que terminó');
  assert.deepEqual(mail([river(3, '24'), river(2)], []), ['Piura estaba en rojo, y no se pudo confirmar si sigue su aviso naranja. Con lo que sí se leyó, amarillo.']);
});

test('lo que nadie pudo confirmar mientras lo tapaba un error se dice a quien no recibió ese error', () => {
  // El río dejó de leerse el día en que otro aviso salió en rojo por un error nuestro: ninguna edición dijo que faltaba confirmarlo.
  const wrong = A('nuevo', 1, { deps: ['20'], moves: { 20: [2, 3] }, corrected: 'x' });
  // Ese día la fuente figura entre las que no respondieron.
  const mail = (rank, rows) => L.pendingChanges(doc(6, [ed(6, []), ed(5, [wrong])], { unconfirmed: rows, sources: { failed: ['ríos'] }, segments: [{ code: '20', name: 'Piura', rank }] }), 4).changes.map((c) => c.text);
  const river = (rank) => [{ key: 'rio', rank, deps: ['20'] }];
  assert.deepEqual(mail(1, river(2)), ['Aviso nuevo 1.', 'Piura: estaba en naranja y no se pudo confirmar si el aviso sigue. Con lo que sí se leyó, amarillo.']);
  assert.deepEqual(mail(1, []), ['Aviso nuevo 1.']);
  assert.deepEqual(mail(1, river(3)), ['Aviso nuevo 1.'], 'uno más alto que lo último que se leyó ya se había dicho');
  assert.deepEqual(mail(2, river(2)), ['Aviso nuevo 1.']);
});

test('la frase de un aviso nuevo dice si después nadie pudo volver a leerlo', () => {
  const unconfirmed = [{ key: 'k', rank: 3, deps: ['20'] }], segments = [{ code: '20', name: 'Piura', rank: 3 }];
  const mail = (...rows) => L.pendingChanges(doc(6, rows.map((c, i) => ed(i + 5, [c])).reverse(), { unconfirmed, segments }), 4).changes.map((c) => c.text);
  assert.deepEqual(mail(A('nuevo', 3)), ['Aviso nuevo 3. Después no se pudo confirmar si sigue.']);
  assert.deepEqual(mail(A('nuevo', 3, { key: 'otro' })), ['Aviso nuevo 3.']);
  assert.deepEqual(mail(END('cancelado', 3, -1)), ['Terminó el aviso k.']);
});

test('a quien leyó una corrección, un naranja nuevo le llega aunque el rojo de otro aviso esté sin confirmar', () => {
  const fix = { rule: 'correccion', tier: 'correccion', deps: ['20'], table: ['20'], key: 'k', text: 'Corrección.' };
  const eds = [ed(7, [D('sube', -1, 2)]), ed(6, [D('baja', 3, -1, { unread: 3 })]), ed(5, [fix])];
  const [c] = L.pendingChanges(doc(7, eds, { segments: [{ code: '20', name: 'Piura', rank: 2, now: true }] }), 4).changes;
  assert.deepEqual([c.text, c.tier], ['Piura: estaba en rojo y no se pudo confirmar si el aviso sigue. Con lo que sí se leyó, naranja.', 'inmediata']);
});

test('una lista cortada dice cuántos faltan, como en el sitio y en Python', () => {
  const { casos } = JSON.parse(readFileSync(new URL('../../python/tests/fixtures/listas.json', import.meta.url), 'utf8'));
  for (const [lista, tope, texto] of casos) assert.equal(L.joinEs(lista, tope || undefined), texto);
  const segment = { rank: 3, now: true, hazards: ['lluvias', 'huaicos', 'oleaje', 'vientos', 'heladas'] };
  assert.deepEqual(lateSeg(segment, [D('sube', -1, 1)], [D('sube', 1, 3)]), ['Piura sube de sin avisos a rojo: lluvias, huaicos, oleaje y 2 más.']);
});

test('una subida que aún no empieza no se dice en presente al juntarla con otra', () => {
  const coming = 'llega a rojo desde sáb 26 dic, 00:00';
  assert.deepEqual(lateSeg({ rank: 3, now: false, coming }, [D('sube', -1, 1)], [D('sube', 1, 3)]), ['Piura llega a rojo desde sáb 26 dic, 00:00.']);
  assert.deepEqual(lateSeg({ rank: 3, now: true }, [D('sube', -1, 1)], [D('sube', 1, 3)]), ['Piura sube de sin avisos a rojo.']);
});

test('una subida anunciada para después se dice con la fecha de hoy, o en presente si ya empezó', () => {
  const text = 'Piura llega a rojo desde vie 25 dic, 00:00: lluvias.', ahead = D('sube', 1, 3, { ahead: true, text });
  const at = (day) => ({ rank: 3, now: false, hazards: ['lluvias', 'huaicos', 'oleaje', 'vientos'], coming: `llega a rojo desde ${day}, 00:00` });
  assert.deepEqual(lateSeg(at('vie 25 dic'), [D('sube', -1, 1)], [ahead]), [text]);
  assert.deepEqual(lateSeg(at('sáb 26 dic'), [ahead]), ['Piura llega a rojo desde sáb 26 dic, 00:00: lluvias, huaicos, oleaje y vientos.']);
  assert.deepEqual(lateSeg({ rank: 3, now: true, hazards: ['lluvias'] }, [ahead]), ['Piura sube de amarillo a rojo: lluvias.']);
});

test('la frecuencia se explica con la espera que tiene de verdad', () => {
  const r = L.decide(doc(6, []), LATE, { lastEdition: 6 }, NOW, [person(1, 'todo'), person(2, 'importantes')]);
  for (const m of r.messages) {
    assert.match(m.html, /en la hora siguiente a cada actualización del sitio \(normalmente dos o más al día; si una falla, tardan más\)/);
    assert.ok(!m.html.includes('al momento'));
  }
});
