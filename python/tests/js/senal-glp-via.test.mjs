// La carretera por donde llega el GLP al sur, debajo de la cuenta de los grifos y aparte de ella. node --test python/tests/js/senal-glp-via.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

globalThis.document ??= { baseURI: 'https://x.pe/', addEventListener() {} };
const RAIZ = new URL('../../../', import.meta.url), lee = (ruta) => JSON.parse(readFileSync(new URL(ruta, RAIZ), 'utf8'));
const { senalGlp } = await import(new URL('public/assets/js/tablero/senal-glp.js', RAIZ));
const { viaGlp } = await import(new URL('public/assets/js/tablero/senal-glp-via.js', RAIZ));

const DOC = lee('docs/tablero/contrato/ejemplos/glp-senal.json'), FORMA = lee('docs/tablero/contrato/glp-senal.schema.json').properties.via.properties;
const AHORA = Date.parse('2026-12-31T20:00:00Z'); // 15:00 en Lima
const r = (dia, turno = 'dia') => ({ dia, turno });
const VIA = { estado: 'cerrada', motivo: null, reporte: r('2026-12-31'), desde: r('2026-12-25'), hasta: null, tramos: ['Atico - Ocoña'], km: [709, 782] };
const CASOS = {
  cerrada: VIA,
  un_reporte: { ...VIA, estado: 'un_reporte', desde: r('2026-12-31') },
  reabriendo: { ...VIA, estado: 'reabriendo', desde: null, hasta: r('2026-12-30', 'noche') },
  abierta: { ...VIA, estado: 'abierta', desde: null, tramos: [], km: null },
  sin_datos: { ...VIA, estado: 'sin_datos', motivo: 'no_llego', reporte: null, desde: null, tramos: [], km: null },
};
const seLee = (h) => String(h).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').replace(/ ([.,:;)])/g, '$1').trim();
const dice = (via, ahora = AHORA) => seLee(viaGlp(via, ahora));

test('cada estado del contrato tiene su frase', () => {
  assert.deepEqual(Object.keys(CASOS).sort(), [...FORMA.estado.enum].sort());
  const pie = 'Es el estado de la vía, no cuánto GLP queda. Según el MTC (se abre en otra pestaña), reporte de la mañana del 31 dic 2026.';
  const espera = {
    cerrada: `La Panamericana Sur figura cerrada en Atico - Ocoña, entre los km 709 y 782, desde el 25 dic 2026. Por ahí llega el GLP a Arequipa, Moquegua y Tacna. ${pie}`,
    un_reporte: `La Panamericana Sur figura cerrada solo en el último reporte, en Atico - Ocoña, entre los km 709 y 782. Por ahí llega el GLP a Arequipa, Moquegua y Tacna. ${pie}`,
    reabriendo: `La Panamericana Sur ya no figura cerrada en el último reporte. Lo estuvo en Atico - Ocoña, entre los km 709 y 782, hasta la noche del 30 dic 2026. ${pie}`,
    abierta: `La Panamericana Sur no figura cerrada entre los km 440 y 980. Por ahí llega el GLP a Arequipa, Moquegua y Tacna. ${pie}`,
    sin_datos: 'Carretera: s/d. No llegaron los reportes de vías del MTC.',
  };
  for (const [estado, texto] of Object.entries(espera)) assert.equal(dice(CASOS[estado]), `La carretera al sur ${texto}`);
});

test('ninguna frase dice que falte GLP, que haya, ni que esté confirmado', () => {
  for (const via of Object.values(CASOS)) assert.doesNotMatch(dice(via), /sin gas|sin GLP|falta|desabastec|escas|agot|abastecid|hay GLP|normal|confirmad|alerta/i);
});

test('un reporte vale dos días de Lima; después es s/d y no dice ni cerrada ni abierta', () => {
  for (const via of [CASOS.cerrada, CASOS.abierta]) {
    assert.match(dice(via, Date.parse('2027-01-03T04:59:00Z')), /figura cerrada/);
    assert.equal(dice(via, Date.parse('2027-01-03T05:01:00Z')), 'La carretera al sur Carretera: s/d. El último reporte de vías del MTC es de la mañana del 31 dic 2026.');
  }
  assert.match(dice(CASOS.cerrada, Date.parse('2026-12-30T20:00:00Z')), /s\/d/, 'un reporte de mañana no se cree');
});

test('cada motivo del contrato tiene su frase', () => {
  const motivos = FORMA.motivo.enum.filter(Boolean), frases = motivos.map((motivo) => dice({ ...CASOS.sin_datos, motivo }));
  assert.equal(new Set(frases).size, motivos.length);
  for (const t of frases) assert.match(t, /^La carretera al sur Carretera: s\/d\. (?!Los reportes de vías no se pudieron usar)/);
});

test('mal armada dice s/d, no se lleva la cuenta de los grifos y no mete HTML', () => {
  const queja = console.error;
  console.error = () => {};
  try {
    for (const mala of [null, {}, { ...VIA, estado: 'toString' }, { ...VIA, km: null }, { ...VIA, reporte: null }]) {
      const t = seLee(senalGlp({ ...DOC, via: mala }, AHORA));
      assert.match(t, /Posible desabastecimiento en Arequipa y Tacna[\s\S]*La carretera al sur Carretera: s\/d\./);
    }
  } finally { console.error = queja; }
  assert.doesNotMatch(String(viaGlp({ ...VIA, tramos: ['<img src=x>'] }, AHORA)), /<img/);
});

test('va debajo de los grifos y no les cambia una letra, con señal, sin señal o sin datos', () => {
  const sin = { ...DOC, provincias: DOC.provincias.map((p) => ({ ...p, posible: false })) }, oculto = { ...DOC, estado: 'oculto', motivo: 'cortado', leidoEn: '2026-12-31T02:26:00Z', provincias: [], pais: null };
  for (const doc of [DOC, sin, oculto]) {
    const solos = String(senalGlp(doc, AHORA)), h = String(senalGlp({ ...doc, via: VIA }, AHORA));
    assert.equal(h.replace(/<h4 id="tb-h-glp-via">.*(?=<\/section>)/s, ''), solos);
    assert.match(h, /Panamericana Sur/);
  }
});

test('apagada, o sin documento, no deja ni el título', () => {
  for (const doc of [DOC, null, undefined, { ...DOC, estado: 'apagado', via: VIA }]) assert.doesNotMatch(String(senalGlp(doc, AHORA)), /carretera/i);
});

test('todo se lee con el texto más corto', () => {
  for (const via of Object.values(CASOS)) assert.deepEqual([...String(viaGlp(via, AHORA)).matchAll(/data-desde="(\d)"/g)].filter((x) => x[1] !== '1'), []);
});
