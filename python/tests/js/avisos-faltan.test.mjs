// ¿Qué avisos del SENAMHI le faltan al sitio? (.github/scripts/avisos-faltan.cjs). Con las respuestas del 30 de diciembre de 2026
// a las 17:18 de Lima (python/tests/fixtures/tablero/avisos-faltan): el sitio era de las 14:45, y lo que faltaba se contó a mano.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { test } from 'node:test';

const { compara } = createRequire(import.meta.url)('../../../.github/scripts/avisos-faltan.cjs');
const lee = (f) => JSON.parse(readFileSync(new URL(`../fixtures/tablero/avisos-faltan/${f}.json`, import.meta.url), 'utf8'));
const SITIO = lee('sitio').groups[0].items, RIOS = lee('hidrologicos'), AHORA = Date.parse('2026-12-30T22:18:00Z');
const NADA = { features: [] };
const dia = (nivel, fin, mas = {}) => ({ features: [{ properties: { nivel: `Nivel ${nivel}`, fech_fin: fin, pub: 3, ...mas } }] });
const reales = Object.fromEntries([546, 547, 548, 549].map((n) => [`2026-${n}-1`, lee(`aviso-${n}-1`)]));

/** `mapas`: «año-número-día» → respuesta. Lo que no está, el SENAMHI lo contesta vacío. Un Error es una capa que no responde.
 *  `rios` puede ser una lista de respuestas, una por pedido; la última se repite. */
async function mira({ alertas = SITIO, rios = RIOS, mapas = reales, ahora = AHORA } = {}) {
  const avisos = [], urls = [], esperas = [], turnos = [rios].flat();
  const fetch = async (url) => {
    urls.push(url);
    const [, num, k, anio] = /viewparams=qry:(\d+)_(\d+)_(\d+)/.exec(url) ?? [];
    const cuerpo = num ? mapas[`${anio}-${num}-${k}`] ?? NADA : turnos.length > 1 ? turnos.shift() : turnos[0];
    if (cuerpo instanceof Error) throw cuerpo;
    return cuerpo instanceof Response ? cuerpo.clone() : Response.json(cuerpo);
  };
  return { ...await compara({ fetch, core: { warning: (t) => avisos.push(t) }, alertas, ahora, espera: async (ms) => { esperas.push(ms); } }), avisos, urls, esperas };
}
const claves = (r) => r.faltan.map((x) => `${x.clave}${x.fuerte ? ' fuerte' : ''}`).sort();

test('el 30 de diciembre faltaban tres hidrológicos y el meteorológico 548, con su fuerza', async () => {
  const r = await mira();
  assert.deepEqual(claves(r), ['H2065 fuerte', 'H2066', 'H2067 fuerte', 'M2026-548 fuerte']);
  assert.deepEqual([r.entero, r.avisos], [true, []]);
});

test('la lista de ríos que llega vacía se vuelve a pedir antes de decir que no falta ninguno', async () => {
  // 31-12-2026: a las 7:09 de Lima faltaban ocho; a las 8:30 la lista llegó vacía y se dijo «ninguno», con el sitio aún sin ellos.
  const deRios = (r) => r.urls.filter((u) => u.includes('aviso_hidro_pub')).length, H = ['H2065 fuerte', 'H2066', 'H2067 fuerte'];
  for (const vacias of [0, 1, 2, 5]) {
    const r = await mira({ rios: [...Array(vacias).fill(NADA), RIOS], mapas: {} });
    assert.deepEqual([claves(r), deRios(r), r.entero], [H, vacias + 1, true]);
    assert.ok(r.esperas.length === vacias && r.esperas.every((ms) => ms >= 5000), 'segundos después, no enseguida');
  }
  const nunca = await mira({ rios: NADA, mapas: {} });  // fuera de la temporada de lluvias no hay ninguno
  assert.deepEqual([claves(nunca), deRios(nunca), nunca.entero, nunca.avisos], [[], 6, true, []]);
  const cae = await mira({ rios: [NADA, new Error('red')], mapas: {} });
  assert.deepEqual([claves(cae), cae.entero, cae.avisos.length], [[], false, 1], 'vacía y después caída: no se sabe');
});

test('con el sitio al día no falta ninguno', async () => {
  const suyos = [2065, 2066, 2067].map((n) => ({ source: 'news-senamhi-hidrologicos', title: `SENAMHI · aviso hidrológico N° ${n} (nivel naranja)` }));
  assert.deepEqual(claves(await mira({ alertas: [...SITIO, ...suyos, { source: 'news-senamhi-avisos', aviso: { num: 548, year: 2026 } }] })), []);
});

test('que otra fuente nombre el aviso no basta: el sitio lo tiene si está el del SENAMHI', async () => {
  const coen = { source: 'news-indeci-coen', title: 'Aviso hidrológico N° 2067 del SENAMHI: situación actual del caudal' };
  assert.ok(claves(await mira({ alertas: [...SITIO, coen] })).includes('H2067 fuerte'));
});

test('en enero la numeración empieza de nuevo y el aviso 1 no se pierde', async () => {
  const mapas = { ...reales, '2027-1-1': dia(4, '2027-01-04T04:59:59Z') };
  const enero = await mira({ mapas, rios: NADA, ahora: Date.parse('2027-01-01T05:30:00Z') });
  assert.deepEqual(claves(enero), ['M2026-548 fuerte', 'M2027-1 fuerte']);
  // media hora antes todavía es 31 de diciembre en Lima, aunque en UTC ya sea enero
  const antes = await mira({ mapas, rios: NADA, ahora: Date.parse('2027-01-01T04:30:00Z') });
  assert.deepEqual(claves(antes), ['M2026-548 fuerte']);
  assert.ok(!antes.urls.some((u) => u.includes('_2027')));
});

test('un hueco en la numeración no esconde el siguiente; tres seguidos terminan la búsqueda', async () => {
  const con = (n) => mira({ rios: NADA, mapas: { ...reales, [`2026-${n}-1`]: dia(4, '2027-01-04T04:59:59Z') } });
  assert.deepEqual(claves(await con(551)), ['M2026-548 fuerte', 'M2026-551 fuerte']);
  assert.deepEqual(claves(await con(552)), ['M2026-548 fuerte']);
});

test('uno que ya terminó, que se canceló o que no pinta nada no se pide; uno que sigue en su segundo día, sí', async () => {
  const de = async (mapas) => claves(await mira({ rios: NADA, mapas }));
  const ayer = '2026-12-30T04:59:59Z', manana = '2027-01-01T04:59:59Z';
  assert.deepEqual(await de({ '2026-548-1': dia(4, ayer) }), []);
  assert.deepEqual(await de({ '2026-548-1': dia(4, ayer), '2026-548-2': dia(2, manana) }), ['M2026-548 fuerte']);
  for (const pub of [4, 5]) assert.deepEqual(await de({ '2026-548-1': dia(4, manana, { pub }) }), []);
  assert.deepEqual(await de({ '2026-548-1': dia(1, manana) }), []);
});

test('el borde de la fuerza: amarillo no, naranja sí, y un nivel que no se entiende, sí', async () => {
  const rio = async (nivel) => claves(await mira({ rios: { features: [{ properties: { num_aviso: 9, nivel } }] }, mapas: {} }));
  assert.deepEqual([await rio(1), await rio(2), await rio('?')], [['H9'], ['H9 fuerte'], ['H9 fuerte']]);
  const met = async (nivel) => claves(await mira({ rios: NADA, mapas: { '2026-548-1': dia(nivel, '2027-01-02T04:59:59Z') } }));
  assert.deepEqual([await met(2), await met(3), await met('X')], [['M2026-548'], ['M2026-548 fuerte'], ['M2026-548 fuerte']]);
});

test('una capa que no responde no tapa a la otra, y se dice que no se miró todo', async () => {
  const sinRios = await mira({ rios: new Error('red') });
  assert.deepEqual([claves(sinRios), sinRios.entero, sinRios.avisos.length], [['M2026-548 fuerte'], false, 1]);
  const roto = await mira({ mapas: { '2026-548-1': new Response('x', { status: 503 }) } });
  assert.deepEqual([claves(roto), roto.entero], [['H2065 fuerte', 'H2066', 'H2067 fuerte'], false]);
});

test('si 2027 no responde, el aviso de 2026 que ya se halló no se pierde', async () => {
  const r = await mira({ rios: NADA, mapas: { ...reales, '2027-1-1': new Error('tiempo') }, ahora: Date.parse('2027-01-01T06:00:00Z') });
  assert.deepEqual([claves(r), r.entero], [['M2026-548 fuerte'], false]);
});

test('una capa que cambió se avisa y no pasa por «no falta nada»', async () => {
  for (const rios of [{ error: 'x' }, { features: [{ properties: { numero: 2067, nivel: 3 } }] }]) {
    const r = await mira({ rios, mapas: {} });
    assert.deepEqual([r.faltan, r.entero, r.avisos.length], [[], false, 1]);
  }
});

test('sin ningún aviso meteorológico en el sitio no se adivina el número: se avisa', async () => {
  const r = await mira({ alertas: [], rios: NADA });
  assert.deepEqual([r.faltan, r.entero, r.avisos.length], [[], false, 1]);
  assert.ok(r.urls.every((u) => u.includes('aviso_hidro_pub')), 'solo se pidió la lista de ríos');
});
