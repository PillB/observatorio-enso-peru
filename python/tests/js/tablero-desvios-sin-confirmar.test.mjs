// Las rutas alternas que un mapa oficial dibuja y nadie confirmó: se ven, pero no se pueden tomar por abiertas.
// node --test python/tests/js/tablero-desvios-sin-confirmar.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { comoEsta, desvios, rutasDe, TODOS } from '../../../public/assets/js/tablero/desvios.js';
import { cortada } from '../../../public/assets/js/tablero/desvios-cortes.js';
import { claseVia, detalleRuta, dibujaDesvios, listaDesvios, pieDesvios, tablaCierres, tablaRutas } from '../../../public/assets/js/tablero/desvios-vista.js';
import { planoCarretera } from '../../../public/assets/js/tablero/planos-vista.js';

globalThis.document = { baseURI: 'https://x.pe/tablero/' };
const RAIZ = new URL('../../../', import.meta.url), texto = (h) => h.toString().replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
const lee = (f) => JSON.parse(readFileSync(new URL(f, RAIZ), 'utf8'));
const PAIS = lee('public/assets/peru-map.json'), LISTA = lee('public/assets/capas/desvios.json'), TRAZOS = lee('public/assets/capas/desvios/trazos.json'), RECORRIDOS = lee('python/tools/trazos_desvios.json');
const AHORA = Date.parse('2026-12-30T23:00:00Z');

// --- Con datos inventados ------------------------------------------------------------------------------------------------

const FUENTES = { f: { medio: 'Diario de ejemplo', fecha: '2026-12-30', url: 'https://x.pe/n' } };
const ruta = (mas) => ({ id: 'r', tipo: 'alterna', estado: 'duda', lugar: 'Vía Inventada', codigo: '210309', porque: 'Huaico', sentidos: [{ hacia: 'Al sur', por: ['Pueblo Uno', 'Pueblo Dos'] }], emisor: 'Entidad', fecha: '2026-12-30', fuentes: ['f'], aviso: 'Sin confirmar', ojo: 'Nadie la confirmó.', ...mas });
const cierre = (mas) => ({ codigo: '210309', lugar: 'Punto Inventado', via: 'PE-3S, km 1', estado: 'cerrado', dice: 'Sin paso.', fecha: '2026-12-30', fuentes: ['f'], ...mas });
const con = (rutas, cierres = [], donde = '') => rutasDe({ doc: { demo: true, revisado: '2026-12-30', cobertura: {}, fuentes: FUENTES, rutas, cierres }, falla: false }, [], TODOS, donde, { osm: '2026-12-30', carretera: { r: { d: 'M1 1l2 2', pasa: { 210101: ['PE-3S'] } } } });
async function recibe(rutas) {
  const a = desvios({ avisa() {}, pide: async () => ({ demo: true, revisado: '2026-12-30', cobertura: {}, fuentes: FUENTES, rutas, cierres: [] }), hora: () => AHORA, registra() {} });
  await a.trae();
  return a.doc;
}

test('en el mapa solo va llena la que se usa hoy; lo que nadie confirmó y lo que no se conoce van delgados', () => {
  const de = (mas) => claseVia(ruta(mas), AHORA);
  assert.deepEqual([de({ estado: 'indicada' }), de({ estado: 'limitada' })], ['', '']);
  assert.deepEqual([de({ estado: 'previsto' }), de({ estado: 'indicada', fecha: '2026-12-29' })], [' tb-plan', ' tb-plan']);
  for (const mas of [{}, { estado: 'un estado nuevo' }, { estado: undefined }, { estado: 'pasada' }, { estado: 'abriendo' }, { estado: 'indicada', fecha: 'ayer' }]) assert.equal(de(mas), ' tb-duda', JSON.stringify(mas));
  assert.deepEqual([de({ interrumpida: true }), de({ estado: 'indicada', interrumpida: true })], [' tb-cortada', ' tb-cortada'], 'el corte manda');
});

test('cada trazo que no es de una ruta en uso tiene su raya en el mapa y en la ventana, y la leyenda dice cuál es', () => {
  const css = readFileSync(new URL('public/assets/css/tablero.css', RAIZ), 'utf8');
  for (const c of ['tb-plan', 'tb-duda', 'tb-cortada']) {
    assert.match(css, new RegExp(`\\.tb-mapa-svg \\.tb-carretera\\.${c} \\.tb-via \\{[^}]*stroke-dasharray`), `${c} en el mapa`);
    assert.match(css, new RegExp(`(^|\\} )\\.${c} \\.tb-via \\{[^}]*stroke-dasharray`, 'm'), `${c} en la ventana`);
  }
  const pie = (...rutas) => texto(pieDesvios({ desvios: con(rutas) }, AHORA));
  assert.match(pie(ruta({})), /Ruta alterna; delgada, sin confirmar\. No indican/);
  assert.doesNotMatch(pie(ruta({})), /a rayas|a puntos/, 'solo lo que se ve');
  assert.match(pie(ruta({ interrumpida: true })), /a puntos, cortada/);
  assert.match(pie(ruta({ estado: 'indicada', aviso: undefined, ojo: undefined })), /Ruta alterna; se usa hoy\./);
});

test('sin confirmar no lleva la marca de un hecho de hoy en ninguna lista', () => {
  const d = con([ruta({})]), marca = /tb-chip tb-atrasado">Sin confirmar</;
  assert.match(detalleRuta(d.todas[0], d.doc, AHORA).toString(), marca);
  assert.match(tablaRutas(d, '', AHORA).toString(), marca);
  assert.match(texto(listaDesvios({ desvios: { ...con([ruta({})], [], '21'), verCierres: true } }, AHORA)), /Entidad\. Sin confirmar Sin confirmar/);
  assert.match(tablaRutas(con([ruta({ estado: 'indicada' })]), '', AHORA).toString(), /tb-chip tb-conteo">Indicada</);
});

test('una ruta con un corte no se propone para rodear otro cierre, y se dice por qué', () => {
  const de = (rutas, cierres = [cierre({})]) => texto(tablaCierres(con(rutas, cierres), '', AHORA));
  assert.match(de([ruta({})]), /Cerrado Ruta alterna: Pueblo Uno → Pueblo Dos Sin confirmar Sin confirmar Sin paso/);
  for (const [mas, cierres] of [[{ interrumpida: true }], [{}, [cierre({}), cierre({ codigo: '210101' })]]]) {
    const t = de([ruta(mas)], cierres);
    assert.match(t, /Punto Inventado PE-3S, km 1 Cerrado No se encontró No vaya por aquí, también tiene un corte: Vía Inventada \./);
    assert.doesNotMatch(t, /Pueblo Uno → Pueblo Dos/);
  }
  const dos = de([ruta({ interrumpida: true }), ruta({ id: 's', lugar: 'La Libre', sentidos: [{ hacia: 'Al sur', por: ['Pueblo Tres'] }] })]);
  assert.match(dos, /Ruta alterna: Pueblo Tres .*No vaya por aquí, también tiene un corte: Vía Inventada/);
});

test('una sin confirmar de la que solo se sabe la provincia no se propone para un distrito', () => {
  const de = (mas) => /Pueblo Uno → Pueblo Dos/.test(texto(tablaCierres(con([ruta(mas)], [cierre({})]), '', AHORA)));
  assert.deepEqual([de({ codigo: '2103' }), de({ codigo: '210309' }), de({ codigo: '2103', estado: 'previsto' })], [false, true, true]);
});

test('«interrumpida» solo vale con sí o no y su explicación: si llega otra cosa, la ruta se aparta y se nombra', async () => {
  const buena = ruta({ id: 'b' });
  for (const mas of [{ interrumpida: 'no' }, { interrumpida: 1 }, { interrumpida: true, aviso: undefined, ojo: undefined }, { estado: 'confirmada' }]) {
    const doc = await recibe([buena, ruta(mas)]);
    assert.deepEqual([doc.rutas.map((r) => r.id), doc.malas.map((m) => m.nombre)], [['b'], ['Vía Inventada']], JSON.stringify(mas));
  }
  assert.equal((await recibe([ruta({ interrumpida: true })])).malas.length, 0);
});

test('la ventana dice el día del mapa de calles con el que se trazó esa línea, y va con el mismo trazo que en el mapa', () => {
  const linea = { d: 'M100 400l2 2', km: 12, por: [['Pueblo Uno', 100, 400], ['Pueblo Dos', 102, 402]] }, de = (mas) => planoCarretera({ ...linea, ...mas }, PAIS, { zoom: 0 }, '2026-12-30', { clase: ' tb-duda', cortes: [] });
  assert.match(texto(de({ osm: '2026-12-16' })), /© colaboradores de OpenStreetMap \(16\/12\/2026\)/);
  assert.match(texto(de({})), /OpenStreetMap \(30\/12\/2026\)/);
  assert.match(de({}).toString(), /class="tb-l tb-l0 tb-duda"/);
});

// --- Lo publicado --------------------------------------------------------------------------------------------------------

const TODAS = rutasDe({ doc: LISTA, falla: false }, [], TODOS, '', TRAZOS), DE_SUTRAN = LISTA.rutas.filter((r) => r.id.startsWith('sut-'));

/** Las que el mapa de Sutran da como alternas y no van, con su motivo. Las dos últimas son otro nombre de dos que sí van. */
const NO_VAN = { 'sut-jau-104': 'la JU-104 sale interrumpida en el mismo mapa', 'sut-hvca-2': 'usa la PE-28A interrumpida', 'sut-cim-101': 'acaba en la PE-3NG interrumpida', 'sut-24b': 'su recorrido sale interrumpido en el mismo mapa', 'sut-sma-08b': 'el mismo mapa interrumpe Soritor a Rioja', 'sut-piu-tam': 'Tambogrande no tenía paso el 30 de diciembre', 'sut-26a-hua': 'usa la PE-28A interrumpida', hvca1: 'es sut-3s-aco', hvca2: 'es sut-3s-pam' };
test('lo publicado: las que no se deben dibujar no están en la lista, ni en las líneas, ni en el reparto', () => {
  const estan = [...LISTA.rutas.map((r) => r.id), ...Object.keys(TRAZOS.carretera), ...Object.keys(RECORRIDOS.carretera)].map((id) => id.replaceAll('_', '-'));
  assert.deepEqual(Object.keys(NO_VAN).filter((id) => estan.some((e) => e === id || e === `sut-${id}`)), []);
  assert.equal(DE_SUTRAN.length, 30);
  assert.deepEqual(DE_SUTRAN.map((r) => r.id).sort(), Object.keys(TRAZOS.carretera).filter((id) => id.startsWith('sut-')).sort(), 'cada una con su línea');
});

test('lo publicado: ninguna de las que dio el mapa de Sutran parece confirmada, y cada una dice de cuándo es y quién lo dijo', () => {
  for (const r of DE_SUTRAN) {
    assert.deepEqual([r.estado, r.tipo, r.emisor, r.fecha, r.confirmada, r.fuentes[0]], ['duda', 'alterna', 'Sutran', '2026-12-30', undefined, 'sutran-mapa'], r.id);
    assert.match(r.ojo, /30 de diciembre a las 22:30.*Nadie confirmó que hoy esté abierta/, r.id);
    assert.match(r.aviso, /^(Sin confirmar|Sutran marca cortada)/, r.id);
  }
  for (const { ruta: r } of TODAS.lineas.filter((l) => comoEsta(l.ruta, AHORA).clave === 'duda')) {
    assert.equal(claseVia(r, AHORA), cortada(r) ? ' tb-cortada' : ' tb-duda', r.id);
    const t = texto(detalleRuta(TODAS.todas.find((x) => x.id === r.id), LISTA, AHORA));
    assert.match(t, /Sin confirmar .*Antes de ir: .*Publicada .*Leído en .*Sutran, mapa de alertas viales, 30\/12\/2026/, r.id);
  }
  assert.ok(!/tb-carretera" data-ruta="sut-/.test(dibujaDesvios({ ...TODAS, puntos: [], ancho: 500 }, AHORA).toString()));
});

test('lo publicado: la que usa un tramo que Sutran marcó interrumpido va cortada y no se propone', () => {
  assert.deepEqual(LISTA.rutas.filter((r) => r.interrumpida).map((r) => r.id).sort(), ['cen-05', 'sut-3s-aco', 'sut-3s-pam', 'sut-piu-01', 'sut-piu-can', 'sut-piu-mor']);
  for (const r of LISTA.rutas.filter((x) => x.interrumpida)) assert.match(`${r.aviso} ${r.ojo}`, /Sutran marca cortada.*marcaba (interrumpida|un corte)/, r.id);
  const t = tablaCierres(TODAS, '', AHORA).toString();
  for (const boton of t.match(/data-ruta="[^"]+">[^<]* → /g)) assert.ok(!cortada(TODAS.todas.find((r) => r.id === /"([^"]+)"/.exec(boton)[1])), boton);
});

/** Los puntos de una línea del país, uno cada 0,1 unidades (unos 280 m). */
function pasos(d) {
  return d.split('M').filter(Boolean).flatMap((parte) => {
    const n = parte.match(/-?\d*\.?\d+/g).map(Number), out = [[n[0], n[1]]];
    for (let i = 2; i < n.length; i += 2) {
      const [x, y] = out.at(-1), k = Math.ceil(Math.hypot(n[i], n[i + 1]) / 0.1) || 1;
      for (let j = 1; j <= k; j += 1) out.push([x + (n[i] * j) / k, y + (n[i + 1] * j) / k]);
    }
    return out;
  });
}
const cubre = (a, b) => a.filter(([x, y]) => b.some(([u, v]) => Math.hypot(x - u, y - v) < 0.15)).length / a.length;
test('lo publicado: ninguna carretera va dos veces con dos nombres', () => {
  const l = Object.entries(TRAZOS.carretera).map(([id, c]) => [id, pasos(c.d)]), dos = [];
  l.forEach(([a, x], i) => l.slice(i + 1).forEach(([b, y]) => { if (Math.min(cubre(x, y), cubre(y, x)) > 0.9) dos.push(`${a} y ${b}`); }));
  assert.deepEqual(dos, []);
  assert.ok(Math.min(cubre(l[0][1], l[0][1].slice(3)), 1) > 0.9, 'la medida ve una repetida');
});

test('lo publicado: cada línea dice de qué mapa de calles es, y en la ventana sale el crédito', () => {
  for (const [id, c] of Object.entries(TRAZOS.carretera)) {
    assert.equal(c.osm, id.startsWith('sut-') ? '2026-12-16' : undefined, id);
    assert.match(texto(planoCarretera(c, PAIS, { zoom: 0 }, TRAZOS.osm, { clase: '', cortes: [] })), /© colaboradores de OpenStreetMap \(\d\d\/12\/2026\)/, id);
  }
});
