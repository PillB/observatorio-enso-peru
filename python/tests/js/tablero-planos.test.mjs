// El plano de cada desvío: qué se pide, qué se dice si no llega, qué hacen sus botones, y que lo publicado siga las calles que nombra la ATU.
// node --test python/tests/js/tablero-planos.test.mjs
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import test from 'node:test';
import { cauces } from '../../../public/assets/js/tablero/cauces.js';
import { rutasDe, TODOS } from '../../../public/assets/js/tablero/desvios.js';
import { dibujaDesvios, listaDesvios, pieDesvios } from '../../../public/assets/js/tablero/desvios-vista.js';
import { INDICE, tieneTrazo, TODAS, visor } from '../../../public/assets/js/tablero/planos.js';
import { PASOS, planoCiudad } from '../../../public/assets/js/tablero/planos-vista.js';

globalThis.document = { baseURI: 'https://x.pe/tablero/' };
const CAPAS = new URL('../../../public/assets/capas/', import.meta.url);
const lee = (ruta) => JSON.parse(readFileSync(new URL(ruta, CAPAS), 'utf8'));
const PLANO = { titulo: 'Paso Inventado', ancho: 1000, alto: 600, calles: { grandes: 'M0 0L9 9' }, rotulos: [['Av. Falsa', 5, 5, 1]], inunda: [[500, 300]], donde: [-77, -12],
  lados: [{ hacia: 'Hacia el sur', m: 850, calles: ['Avenida Falsa', 'Calle Falsa'], d: 'M1 1L2 2', f: [[1, 1, 90]], va: [[1, 1], [2, 2]] }, { hacia: 'Hacia el norte', m: 1850, calles: ['Calle Otra'], d: 'M3 3L4 4', f: [], va: [[3, 3], [4, 4]] }] };
const TRAZOS = { osm: '2026-12-30', ciudad: { a: [1, 1] }, carretera: { c: { d: 'M10 10l5 5', km: 90, por: [['Pueblo Uno', 10, 10], ['Pueblo Dos', 15, 15]] } } };
const PAIS = { points: { 150101: [12, 12] }, departments: [{ ubigeo: '15', d: 'M0 0L50 50Z' }] };
const sinMarcas = (s) => s.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();

/** El visor con una ventana de mentira y archivos que llegan, o no, cuando la prueba quiere. */
function arma(archivos, { pais = PAIS, ancho = 900 } = {}) {
  const pedidos = [], sitio = { innerHTML: '', clientWidth: ancho, querySelector: () => null };
  sitio.querySelector = (que) => (que === '.tb-plano-caja' && sitio.innerHTML.includes('tb-plano-caja') ? { scrollLeft: 0, scrollTop: 0, clientWidth: 1, clientHeight: 1, scrollWidth: 1, scrollHeight: 1 } : null);
  const limites = { datos: { pais: null, falla: false }, trae() { pedidos.push('pais'); limites.datos.pais = pais; limites.datos.falla = !pais; v.llego(); } };
  const planos = cauces({ carpeta: 'desvios', avisa: () => v.llego(), pide: async (u) => { const k = u.split('/').pop().replace('.json', ''); pedidos.push(k); assert.ok(pedidos.length < 20, 'se pide sin parar'); if (!archivos[k]) throw new Error(k); return archivos[k]; } });
  const v = visor({ planos, limites, sitio: () => sitio });
  return { v, sitio, pedidos, dice: () => sinMarcas(sitio.innerHTML), espera: () => new Promise((r) => { setTimeout(r, 5); }) };
}

test('se pide el índice y, recién cuando dice que la ruta tiene plano, su plano', async () => {
  const x = arma({ trazos: TRAZOS, a: PLANO });
  x.v.abre('a');
  assert.deepEqual([x.pedidos, x.dice()], [['trazos'], 'Cargando el plano…']);
  await x.espera();
  assert.deepEqual(x.pedidos, ['trazos', 'a']);
  assert.match(x.dice(), /Hacia el sur 850 m Hacia el norte 1,9 km Acercar Alejar .*Avenida Falsa → Calle Falsa/);
});

test('la ruta sin línea lo dice y no pide un archivo que no existe', async () => {
  const x = arma({ trazos: TRAZOS });
  x.v.abre('sin-linea');
  await x.espera();
  assert.deepEqual(x.pedidos, ['trazos']);
  assert.match(x.dice(), /Aquí no se dibuja su recorrido/);
});

test('si un archivo falla se avisa una vez, no se insiste solo, y el botón lo vuelve a pedir', async () => {
  for (const [id, falta] of [['a', 'trazos'], ['a', 'a'], [TODAS, 'trazos']]) {
    const todos = { trazos: TRAZOS, a: PLANO, [TODAS]: { ...PLANO, rutas: [] } }, hay = { ...todos, [falta]: undefined }, x = arma(hay);
    x.v.abre(id);
    await x.espera();
    assert.match(x.dice(), /El plano no cargó. Volver a pedirlo/, `${id} sin ${falta}`);
    assert.equal(x.pedidos.filter((p) => p === falta).length, 1);
    hay[falta] = todos[falta];
    x.v.acciones.otravez();
    await x.espera();
    assert.match(x.sitio.innerHTML, /tb-plano-caja/, `${id} sin ${falta}: el botón no lo trajo`);
  }
});

test('un índice o un plano al que le falta una parte cuenta como que no cargó', async () => {
  for (const archivos of [{ trazos: TRAZOS, a: { ...PLANO, lados: undefined } }, { trazos: TRAZOS, a: {} }]) {
    const x = arma(archivos);
    x.v.abre('a');
    await x.espera();
    assert.match(x.dice(), /El plano no cargó/);
  }
  const x = arma({ trazos: { osm: '2026-12-30' } });
  x.v.abre('a');
  await x.espera();
  assert.match(x.dice(), /Aquí no se dibuja su recorrido/);
  for (const trazos of [{}, { carretera: null }, { carretera: { c: {} } }]) assert.deepEqual(rutasDe({ doc: { cobertura: {}, rutas: [RUTA] }, falla: false }, [], TODOS, '', trazos).lineas, []);
});

test('la carretera espera el contorno del país; si no llega, lo dice y no insiste', async () => {
  const x = arma({ trazos: TRAZOS });
  x.v.abre('c', { clase: ' tb-plan', cortes: [{ codigo: '150101' }] });
  await x.espera();
  assert.match(x.dice(), /^90 km Acercar Alejar Pueblo Uno Pueblo Dos Trazado nuestro/);
  assert.match(x.sitio.innerHTML, /class="tb-l tb-l0 tb-plan"/, 'va como en el mapa');
  assert.equal(x.sitio.innerHTML.split('class="tb-aspa"').length, 2, 'la cruz del corte');
  const sin = arma({ trazos: TRAZOS }, { pais: null });
  sin.v.abre('c');
  await sin.espera();
  assert.match(sin.dice(), /El plano no cargó/);
  assert.equal(sin.pedidos.filter((p) => p === 'pais').length, 1);
});

test('cada sentido se resalta solo, con sus calles, y «Todos» vuelve', async () => {
  const x = arma({ trazos: TRAZOS, a: PLANO });
  x.v.abre('a');
  await x.espera();
  x.v.acciones.lado('1');
  assert.match(x.sitio.innerHTML, /class="tb-l tb-l0 tb-atras".*class="tb-l tb-l1"/s);
  assert.match(x.sitio.innerHTML, /data-lado="1" aria-pressed="true"/);
  assert.doesNotMatch(x.dice(), /Avenida Falsa → Calle Falsa/);
  x.v.acciones.lado('-1');
  assert.doesNotMatch(x.sitio.innerHTML, /tb-atras/);
});

test('acercar y alejar se detienen en los extremos, y en un teléfono abre un paso más cerca', async () => {
  const x = arma({ trazos: TRAZOS, a: PLANO }), paso = () => Number(/tb-zoom-(\d)/.exec(x.sitio.innerHTML)[1]);
  x.v.abre('a');
  await x.espera();
  assert.equal(paso(), 0);
  x.v.acciones.acerca('-1');
  assert.equal(paso(), 0);
  for (let i = 0; i < 9; i += 1) x.v.acciones.acerca('1');
  assert.equal(paso(), PASOS - 1);
  assert.match(x.sitio.innerHTML, /data-acerca="1" aria-disabled="true"/);
  const chico = arma({ trazos: TRAZOS, a: PLANO }, { ancho: 340 });
  chico.v.abre('a');
  await chico.espera();
  assert.match(chico.sitio.innerHTML, /tb-zoom-1/);
});

test('un nombre de calle no entra como HTML', () => {
  const h = planoCiudad({ ...PLANO, rotulos: [['<img src=x>', 1, 1, 0]], lados: [{ ...PLANO.lados[0], calles: ['<b>x'] }] }, { lado: -1, zoom: 0 }, '2026-12-30').toString();
  assert.doesNotMatch(h, /<img|<b>x/);
});

// --- En el mapa ----------------------------------------------------------------------------------------------------------

const RUTA = { id: 'c', tipo: 'alterna', estado: 'previsto', lugar: 'Vía Inventada', codigo: '150101', pasa: ['12'], porque: '', sentidos: [], fecha: '2026-12-29', fuentes: [] };
const AHORA = Date.parse('2026-12-30T15:00:00Z');

test('la carretera sale en cada departamento que cruza, se apaga con su tipo y va a rayas si no está en uso', () => {
  const doc = { revisado: '2026-12-30', cobertura: {}, rutas: [RUTA, { ...RUTA, id: 'otra' }] }, de = (tipos, donde) => rutasDe({ doc, falla: false }, [], tipos, donde, TRAZOS).lineas;
  assert.deepEqual([de(TODOS, '').length, de(TODOS, '12').length, de(TODOS, '20').length, de(['desvio'], '').length], [1, 1, 0, 0]);
  const dibuja = (ruta) => dibujaDesvios({ puntos: [], donde: '', ancho: 100, lineas: [{ ruta, d: 'M0 0' }] }, AHORA).toString();
  assert.match(dibuja(RUTA), /tb-carretera tb-plan" data-ruta="c"/);
  assert.match(dibuja({ ...RUTA, estado: 'indicada', fecha: '2026-12-30' }), /tb-carretera" data-ruta="c"/);
  assert.match(sinMarcas(pieDesvios({ desvios: rutasDe({ doc, falla: false }, [], TODOS, '', TRAZOS) }).toString()), /a rayas, plan o falta confirmar hoy/);
  assert.doesNotMatch(sinMarcas(pieDesvios({ desvios: rutasDe({ doc, falla: false }, [], ['desvio'], '', TRAZOS) }).toString()), /a rayas/);
});

test('el plano de Lima se ofrece en el mapa del país, en Lima y en el Callao, y en ningún otro lugar', () => {
  const ofrece = (donde) => /data-planolima/.test(listaDesvios({ desvios: rutasDe({ doc: { revisado: '2026-12-30', cobertura: {}, rutas: [RUTA] }, falla: false }, [], TODOS, donde) }, AHORA).toString());
  assert.deepEqual(['', '15', '07', '12'].map(ofrece), [true, true, true, false]);
});

// --- Lo publicado --------------------------------------------------------------------------------------------------------

const indice = lee('desvios/trazos.json'), rutas = lee('desvios.json').rutas, de = (id) => rutas.find((r) => r.id === id);
const planoDe = (id) => lee(`desvios/${id}.json`);
const llano = (s) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

test('lo publicado: cada línea es de una ruta que existe, y cada plano está en su archivo', () => {
  const ciudad = Object.keys(indice.ciudad);
  assert.deepEqual([...ciudad, ...Object.keys(indice.carretera)].filter((id) => !de(id)), []);
  assert.deepEqual(readdirSync(new URL('desvios/', CAPAS)).sort(), [...ciudad, INDICE, TODAS].map((x) => `${x}.json`).sort());
  assert.deepEqual(rutas.filter((r) => r.fuentes.includes('atu-mapas') && !tieneTrazo(indice, r.id)).map((r) => r.id), [], 'un punto del plan de la ATU sin su línea');
  assert.equal(lee(`desvios/${TODAS}.json`).rutas.flatMap((r) => r.xy).length, 20, 'los 20 puntos del plan');
});

/** Cómo se llama en OpenStreetMap lo que la ATU llama de otra forma; cada plano lo dice en su nota o en su rótulo. */
const OTRO_NOMBRE = { 'larosa lozano': 'cristobal de peralta', 'salvador allende': 'nicolas de pierola', guadalupe: 'rosa vera', 'nicolas ayllon': 'haya de la torre' };
const PALABRA = { 'la rosa lozano': 'larosa lozano' };
test('lo publicado: la línea pasa por cada calle que nombra la ATU', () => {
  const faltan = [];
  for (const id of Object.keys(indice.ciudad)) {
    const plano = planoDe(id), pasa = llano(plano.lados.flatMap((l) => l.calles).join('|'));
    for (const calle of de(id).sentidos.flatMap((s) => s.por)) {
      const suya = llano(calle).replace(/.*\b(av\.|calle|jr\.|ovalo) |^.*(de la|del) (?=panamericana)/, '').replace(/^agustin /, ''), nombre = PALABRA[suya] || suya;
      const busca = OTRO_NOMBRE[nombre] || nombre.replace(/.*\b(sucre|vivanco|faucett)$/, '$1');
      const enOvalo = /panamericana norte/.test(busca) && /ovalo|puente piedra|gambetta/.test(pasa); // su vía auxiliar toma el nombre del óvalo
      if (!pasa.includes(busca) && !enOvalo) faltan.push(`${id}: ${calle}`);
    }
  }
  // El puente es de la av. Primavera, que al otro lado se llama Angamos. Y el retorno a la av. Universitaria es la rampa donde termina la línea, sin nombre.
  assert.deepEqual(faltan, ['atu-angamos: Av. Angamos', 'atu-universitaria: Retorno a la av. Universitaria']);
});

/** Los puntos de un trazo de OpenStreetMap: «M x y l dx dy …». */
function puntos(d) {
  return d.split('M').filter(Boolean).flatMap((parte) => {
    const n = parte.match(/-?\d*\.?\d+/g).map(Number), out = [[n[0], n[1]]], rel = /l/.test(parte);
    for (let i = 2; i < n.length; i += 2) { const [x, y] = out.at(-1); out.push(rel ? [x + n[i], y + n[i + 1]] : [n[i], n[i + 1]]); }
    return [out];
  });
}
const mide = (linea) => linea.slice(1).reduce((a, [x, y], i) => a + Math.hypot(x - linea[i][0], y - linea[i][1]), 0);

test('lo publicado: ninguna línea se sale del plano, se corta sin decirlo ni mide otra cosa que lo que dice', () => {
  for (const id of Object.keys(indice.ciudad)) {
    const { ancho, alto, lados, inunda } = planoDe(id);
    for (const l of lados) {
      const partes = puntos(l.d), todos = partes.flat();
      assert.ok(todos.every(([x, y]) => x >= 0 && y >= 0 && x <= ancho && y <= alto), `${id}, ${l.hacia}: se sale`);
      const m = partes.reduce((a, p) => a + mide(p), 0);
      assert.ok(Math.abs(m - l.m) <= Math.max(20, l.m * 0.03), `${id}, ${l.hacia}: dice ${l.m} y la línea mide ${Math.round(m)}`);
      assert.ok(partes.length === 1 || /separadora/.test(id), `${id}, ${l.hacia}: cortada`);
      assert.deepEqual([partes[0][0], partes.at(-1).at(-1)].map((p, i) => Math.hypot(p[0] - l.va[i][0], p[1] - l.va[i][1]) < 3), [true, true], `${id}, ${l.hacia}: no empieza o no termina donde dice`);
      assert.ok(l.f.length, `${id}, ${l.hacia}: sin flecha no se sabe hacia dónde va`);
    }
    assert.ok(inunda.every(([x, y]) => x > 0 && y > 0 && x < ancho && y < alto), id);
  }
});

test('lo publicado: donde el mapa y el texto de la ATU no coinciden, van los dos', () => {
  const { lados } = planoDe('atu-gambetta-panamericana');
  assert.deepEqual(lados.map((l) => l.hacia), ['Hacia Ancón, según el texto', 'Hacia el Callao, según el texto', 'De norte a sur, según el mapa']);
  const orden = (l) => ['Avenida Copacabana', 'Avenida Playa Hermosa'].map((c) => l.calles.indexOf(c));
  assert.ok(orden(lados[0])[0] > orden(lados[0])[1] && orden(lados[2])[0] < orden(lados[2])[1], 'uno va y el otro vuelve');
  assert.match(planoDe('atu-la-marina-brasil').nota, /Salaverry.*Juan de Aliaga/);
});

test('lo publicado: Ilo a Tacna no lleva línea, porque su descripción no dice por qué vía llega a El Fiscal', () => {
  assert.equal(tieneTrazo(indice, 'tac-01'), '');
});

test('lo publicado: cada carretera pasa por sus pueblos', () => {
  for (const [id, c] of Object.entries(indice.carretera)) {
    const linea = puntos(c.d).flat(), minimo = id.startsWith('sut-') ? 10 : 90; // entre las de Sutran hay ramales cortos
    for (const [pueblo, x, y] of c.por) assert.ok(Math.min(...linea.map(([a, b]) => Math.hypot(a - x, b - y))) < 1.2, `${id}: lejos de ${pueblo}`);
    assert.ok(c.km > minimo && c.km < 1700, `${id}: ${c.km} km`);
  }
});
