// Por qué un indicador sale «s/d» y cómo vuelve: la página que quedó abierta, lo último que decía cada número y qué pasa cuando una fuente
// cambia o calla. Los datos son los de producción del 30 de diciembre de 2026, 00:54 de Lima, sin las filas que nombran a personas.
// Sin navegador: node --test python/tests/js/tablero-sin-dato.test.mjs
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { gunzipSync } from 'node:zlib';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url), trae = (f) => import(new URL(f, JS));
const { CADA_CUANTO, regreso, SEGUIDAS, VIEJA } = await trae('regreso.js');
const { avisos } = await trae('avisos.js');
const { afuera } = await trae('modelo1.js');
const { cincoTemas } = await trae('temas.js');
const { conLoUltimo } = await trae('ultimo.js');
const { completo } = await trae('completo.js');
const { medidaDe, medidasDe } = await trae('medidas.js');
const { estadoFuentes } = await trae('fuentes.js');
const GUION = new URL('../../../.github/scripts/tablero-numeros.mjs', import.meta.url);
const { sinDato } = await import(GUION);
const { run, MARCA } = createRequire(import.meta.url)('../../../.github/scripts/tablero-fuentes.cjs');

const MIN = 60e3, H = 60 * MIN;
const DIA = JSON.parse(gunzipSync(readFileSync(new URL('../fixtures/tablero/dia-2026-12-30.json.gz', import.meta.url))));
// Ese día el documento traía las camas del país y todavía no las de cada departamento: van aquí, todas en Lima, con la misma hora.
const DEL_PAIS = DIA.indicadores.find((i) => i.id === 'camas-disponibles:PE');
DIA.indicadores.push({ ...DEL_PAIS, id: 'camas-disponibles:15', ambito: { codigo: '15', nombre: 'Lima', nivel: 'departamento' } });
const T0 = Date.parse(DIA.generadoEn);

// --- La página que quedó abierta -------------------------------------------------------------------------------------------

/** Una página abierta en ``t = 0``, con un servidor que dice quién hay. */
function pagina(mas = {}) {
  const s = { t: 0, quien: null, visible: true, sobra: false, hecho: [], pedidos: 0, turnos: new Map(), k: 0 };
  const reloj = { setInterval: (f, ms) => { s.turnos.set(++s.k, { f, ms, va: s.t + ms }); return s.k; }, clearInterval: (k) => s.turnos.delete(k) };
  const r = regreso({
    pide: async () => { s.pedidos += 1; if (s.quien instanceof Error) throw s.quien; return s.quien; },
    sobra: () => s.sobra, entra: async (p) => s.hecho.push(`entra ${p.usuario}`), recarga: () => s.hecho.push('recarga'), visible: () => s.visible, ahora: () => s.t, reloj, ...mas,
  });
  const quieto = () => new Promise(setImmediate);
  async function pasa(ms) {
    const fin = s.t + ms;
    for (let x; (x = [...s.turnos.values()].filter((y) => y.va <= fin).sort((a, b) => a.va - b.va)[0]);) { s.t = x.va; x.va += x.ms; x.f(); await quieto(); }
    s.t = fin;
    await quieto();
  }
  return { s, r, pasa, vence: () => r.sigue({ sesion: false, porque: 'vencida' }), quieto };
}
const ANA = { usuario: 'ana' };

test('una página abierta desde ayer se carga de nuevo cuando la sesión vuelve; una de hace un rato solo pide los datos', async () => {
  for (const [edad, hace] of [[VIEJA, 'recarga'], [VIEJA - 1, 'entra ana']]) {
    const p = pagina();
    await p.pasa(edad);
    p.s.quien = ANA;
    p.vence();
    await p.quieto();
    assert.deepEqual(p.s.hecho, [hace], `${edad / MIN} min`);
  }
});

test('con la sesión vencida pregunta sola y se detiene al volver', async () => {
  const p = pagina();
  p.vence();
  await p.quieto();
  await p.pasa(3 * CADA_CUANTO);
  assert.deepEqual([p.s.pedidos, p.s.hecho], [4, []], 'al vencer y en cada vuelta; sin sesión no hace nada');
  p.s.quien = ANA;
  await p.pasa(CADA_CUANTO);
  assert.deepEqual(p.s.hecho, ['entra ana']);
  p.r.sigue({ sesion: true, porque: 'vencida' });
  await p.pasa(10 * CADA_CUANTO);
  assert.equal(p.s.pedidos, 5, 'con sesión no pregunta más');
});

test('no deshace una salida ni un permiso retirado, y no interrumpe a quien está ingresando', async () => {
  for (const porque of [null, 'permiso']) {
    const p = pagina();
    p.s.quien = ANA;
    p.r.sigue({ sesion: false, porque });
    await p.pasa(CADA_CUANTO * 3);
    await p.r.pregunta();
    assert.deepEqual([p.s.pedidos, p.s.hecho], [0, []], String(porque));
  }
  const p = pagina();
  Object.assign(p.s, { quien: ANA, sobra: true });
  p.vence();
  await p.pasa(CADA_CUANTO);
  assert.deepEqual(p.s.hecho, []);
});

test('quien sale mientras se pregunta queda fuera: la respuesta que venía en camino no lo devuelve', async () => {
  let suelta;
  const hecho = [], r = regreso({ pide: () => new Promise((si) => { suelta = si; }), sobra: () => false, entra: () => hecho.push('entra'), recarga: () => hecho.push('recarga'), visible: () => true, reloj: { setInterval: () => 1, clearInterval() {} } });
  r.sigue({ sesion: false, porque: 'vencida' });
  r.sigue({ sesion: false, porque: null }); // salir() borra el porqué
  suelta(ANA);
  await new Promise(setImmediate);
  assert.deepEqual(hecho, []);
});

test('oculta no pregunta; al mirarla otra vez, en el momento, y no dos veces seguidas', async () => {
  const p = pagina();
  p.s.visible = false;
  p.vence();
  await p.pasa(12 * H);
  assert.equal(p.s.pedidos, 0);
  p.s.visible = true;
  await p.r.pregunta();
  await p.pasa(SEGUIDAS - 1);
  await p.r.pregunta();
  assert.equal(p.s.pedidos, 1);
});

test('sin red sigue probando; y una pantalla completa no se recarga, porque el navegador no la devuelve sola', async () => {
  const p = pagina({ conserva: () => true });
  p.s.quien = new Error('sin red');
  p.vence();
  await p.pasa(2 * H);
  assert.deepEqual(p.s.hecho, []);
  p.s.quien = ANA;
  await p.pasa(CADA_CUANTO);
  assert.deepEqual(p.s.hecho, ['entra ana'], 'pasó la hora, pero está en pantalla completa');
});

// --- Un solo aviso, con lo que hay que hacer -------------------------------------------------------------------------------

test('con la sesión vencida hay un aviso y dice qué hacer; no culpa a las fuentes de lo que la página no pidió', () => {
  const docs = { externo: DIA, prospectiva: { generadoEn: DIA.generadoEn } }, e = { fallo: null, raros: [], vista: T0 + 5 * MIN };
  const [uno, ...mas] = avisos({ ...e, sesion: false, porque: 'vencida' }, docs, T0 + 30 * H);
  assert.deepEqual(mas, []);
  for (const dice of [/La sesión venció/, /dejó de recibir datos/, /Presione «Ingresar»/, /No llega nada nuevo desde hace 29 h/]) assert.match(uno, dice);
  assert.doesNotMatch(avisos({ ...e, sesion: false, porque: 'permiso' }, docs, T0 + 30 * H)[0], /Ingresar/, 'ingresar otra vez no le devuelve el permiso');
  assert.equal(avisos({ ...e, sesion: true, vista: T0 + 30 * H }, docs, T0 + 30 * H).length, 2, 'con sesión, un robot detenido sí se dice');
  const yaViejo = avisos({ ...e, sesion: false, porque: 'vencida', vista: T0 + 5 * H }, docs, T0 + 6 * H);
  assert.equal(yaViejo.length, 2, 'si ya estaba detenido cuando la página todavía preguntaba, también');
});

// --- Lo último que dijo un número ------------------------------------------------------------------------------------------

const filasDe = (externo, t) => afuera({ externo: completo(externo), interno: null, prospectiva: null, hechos: null }, t);
const numerosEn = (externo, t) => conLoUltimo(cincoTemas(filasDe(externo, t)), () => cincoTemas(filasDe(externo, Date.parse(externo.generadoEn)))).flatMap((x) => [...x.numeros, ...x.despues]);
const HORAS = [0, 2.9, 4, 12, 13, 24, 36, 48, 72, 24 * 8, 24 * 40];

test('en 40 días sin que llegue nada, ningún número cambia de valor: o sigue, o dice «s/d» con lo último exacto y su hora', () => {
  const alLlegar = new Map(numerosEn(DIA, T0).map((x) => [x.id, x]));
  assert.ok(alLlegar.size >= 18 && [...alLlegar.values()].every((x) => x.hay), 'el día de prueba trae todos los números');
  const vencidos = new Set();
  for (const h of HORAS) for (const x of numerosEn(DIA, T0 + h * H)) {
    const antes = alLlegar.get(x.id), donde = `${x.id} a las ${h} h`;
    if (x.hay && x.grande !== antes.grande) { assert.ok(x.id === 'rios' && /dejaron de medir estando así/.test(x.extra), `${donde}: ${x.grande} ${x.extra}`); continue; }
    if (x.hay) continue;
    vencidos.add(x.id);
    assert.equal(x.grande, 's/d', donde);
    assert.deepEqual([x.extra, x.rango, x.cambio], [`decía ${antes.grande}; no llegó otro`, null, undefined], donde);
    assert.deepEqual([x.que, x.hora], [antes.que, antes.hora], `${donde}: lo que cuenta y su hora son los de esa cifra`);
  }
  for (const id of ['lluvia', 'quebradas', 'huaicos-vias', 'agua', 'transporte', 'rios', 'camas']) assert.ok(vencidos.has(id), `${id} no venció nunca: la prueba no mira nada`);
});

test('a las 24 horas salen los cinco «s/d» que se vieron el 30 de diciembre, y con lo leído a tiempo, ninguno', () => {
  const faltan = (h) => numerosEn(DIA, T0 + h * H).filter((x) => !x.hay).map((x) => x.id).sort();
  assert.deepEqual(faltan(24), ['agua', 'huaicos-vias', 'lluvia', 'quebradas', 'transporte']);
  assert.deepEqual(faltan(1.75), [], 'la vuelta más larga del reloj no deja vencer ninguno');
  const vencidas = (d) => estadoFuentes(completo(d), T0 + 1.75 * H).filter((f) => !f.alDia).map((f) => f.id), con3 = structuredClone(DIA);
  assert.deepEqual(vencidas(DIA), ['senamhi-umbrales'], 'con su plazo de 2 h, como estaba, vencía en cada vuelta');
  con3.fuentes.find((f) => f.id === 'senamhi-umbrales').maxAtrasoHoras = 3; // el de ahora: test_tablero_plazos.py
  assert.deepEqual(vencidas(con3), []);
});

test('un cero que venció no se repite: «decía 0» se leería como que no pasa nada', () => {
  const d = structuredClone(DIA);
  for (const i of d.indicadores) if (/^(aviso-lluvia|agua-cortes|agua-imprevistos)/.test(i.id)) { i.valor = 0; if (i.nivel) i.nivel = { rango: 0, texto: 'Sin aviso' }; }
  assert.deepEqual(numerosEn(d, T0).filter((x) => ['lluvia', 'agua'].includes(x.id)).map((x) => x.grande), ['0', '0']);
  for (const x of numerosEn(d, T0 + 26 * H).filter((y) => ['lluvia', 'agua'].includes(y.id))) assert.deepEqual([x.grande, /decía/.test(x.extra + x.motivo)], ['s/d', false], x.id);
});

test('lo que la fuente ya daba por perdido no se presenta como lo último que dijo', () => {
  const d = structuredClone(DIA);
  for (const i of d.indicadores) if (i.id === 'agua-cortes:PE') Object.assign(i, { estado: 'atrasado', motivo: 'SUNASS no respondió' });
  const x = numerosEn(d, T0 + 26 * H).find((y) => y.id === 'agua');
  assert.deepEqual([x.grande, x.extra], ['s/d', 'SUNASS no respondió']);
});

// --- Una fuente que cambia -------------------------------------------------------------------------------------------------

/** Las cuatro formas en que una fuente se rompe sin avisar. */
const CAMBIOS = {
  'deja de llegar': (d, id) => { d.indicadores = d.indicadores.filter((i) => i.fuente !== id); },
  'llega vacía': (d, id) => { for (const i of d.indicadores) if (i.fuente === id) Object.assign(i, { valor: null, estado: 'sin_dato', motivo: 'No respondió' }); },
  'cambia el nombre de sus series': (d, id) => { for (const i of d.indicadores) if (i.fuente === id) i.id = `otra-${i.id}`; },
  'pierde sus totales del país': (d, id) => { d.indicadores = d.indicadores.filter((i) => i.fuente !== id || i.ambito.codigo !== 'PE'); },
};

/** Un número distinto del que había: o «s/d» con su porqué, o una cifra de menos, pero nunca un cero nuevo. */
function esHonesto(x, era, donde) {
  if (!x.hay) assert.ok(x.grande === 's/d' && x.motivo && x.extra, donde);
  else assert.ok(x.grande !== '0' || era === '0', `${donde} pasó de ${era} a 0`);
}
const roto = (cambia, id) => { const d = structuredClone(DIA); cambia(d, id); return numerosEn(d, T0); };

test('si cualquier fuente se rompe, su número dice «s/d» y por qué: nunca un cero que no estaba, ni una pantalla caída', () => {
  const antes = new Map(numerosEn(DIA, T0).map((x) => [x.id, x])), tocados = Object.fromEntries(Object.keys(CAMBIOS).map((k) => [k, new Set()]));
  for (const { id } of DIA.fuentes) for (const [como, cambia] of Object.entries(CAMBIOS)) {
    const otros = roto(cambia, id).filter((x) => x.grande !== antes.get(x.id).grande);
    for (const x of otros) { tocados[como].add(x.id); esHonesto(x, antes.get(x.id).grande, `${id} ${como}: ${x.id}`); }
  }
  assert.ok(tocados['deja de llegar'].size >= 14, `solo se tocaron ${[...tocados['deja de llegar']]}`);
  for (const [como, son] of Object.entries(tocados)) assert.ok(son.size >= 8, `${como}: ${son.size}`);
});

test('la corrida nombra el número que se perdió aunque su fuente haya llegado bien, y la incidencia lo pone primero', async () => {
  assert.deepEqual(sinDato(DIA), []);
  const d = structuredClone(DIA);
  CAMBIOS['cambia el nombre de sus series'](d, 'sunass-cortes');
  assert.equal(d.fuentes.find((f) => f.id === 'sunass-cortes').estado, 'ok', 'para la lista de fuentes no pasa nada');
  const carpeta = mkdtempSync(join(tmpdir(), 'numeros-')), [doc, reporte] = ['externo.json', 'tablero-reporte.json'].map((f) => join(carpeta, f));
  writeFileSync(doc, JSON.stringify(d));
  writeFileSync(reporte, JSON.stringify({ atrasos: [], otra: 1 }));
  assert.match(execFileSync(process.execPath, [fileURLToPath(GUION), doc, reporte], { encoding: 'utf8' }), /sin dato: 1\n- Servicios esenciales: cortes de agua \(agua\)/);
  assert.equal(JSON.parse(readFileSync(reporte)).otra, 1, 'lo que ya decía el reporte queda');
  const hechos = [], dichos = [], issues = [];
  const github = { rest: { issues: {
    listForRepo: async () => ({ data: issues.filter((i) => i.state !== 'closed') }), create: async (p) => { hechos.push('abre'); issues.push({ number: 1, ...p }); },
    createComment: async () => { hechos.push('comenta'); }, update: async (p) => { hechos.push(p.state || 'reescribe'); Object.assign(issues[0], p); },
  } } };
  const corre = () => run({ github, context: { repo: {} }, core: { info() {}, warning: (x) => dichos.push(x) }, env: { RUNNER_TEMP: carpeta } });
  await corre(); await corre();
  assert.deepEqual(hechos, ['abre'], 'una vez, y no en cada corrida');
  assert.match(issues[0].body, /^### Números grandes que salen «s\/d»[^]*cortes de agua \(`agua`\)/);
  assert.ok(issues[0].body.includes('<!-- fuentes:numero:agua -->') && issues[0].body.endsWith(MARCA));
  assert.match(dichos[0], /agua/);
  writeFileSync(reporte, JSON.stringify({ atrasos: [] }));
  await corre();
  assert.match(dichos.at(-1), /no se sabe si algún número/, 'si la revisión no corrió, se dice');
  assert.deepEqual(hechos.slice(1), ['reescribe'], 'y no se cierra ni se comenta que volvió');
  assert.match(issues[0].body, /`agua`\). Esta corrida no lo pudo comprobar[^]*fuentes:numero:agua -->/);
  writeFileSync(reporte, JSON.stringify({ atrasos: [], numeros: [] }));
  await corre();
  assert.deepEqual(hechos.slice(2), ['comenta', 'closed'], 'solo una revisión hecha dice que volvió');
});

// --- Lo que nunca tendrá dato ------------------------------------------------------------------------------------------------

test('no se ofrece un indicador que ninguna fuente llena, y quien ya tenía uno en una fórmula no la pierde', () => {
  const manuales = DIA.indicadores.filter((i) => DIA.fuentes.find((f) => f.id === i.fuente).clase === 'manual').map((i) => i.id.split(':')[0]);
  assert.equal(manuales.length, 5);
  const ofrecidas = ['enfermedades', 'inundacion', 'huaicos', 'servicios', 'sanitario'].flatMap((t) => medidasDe(t).map((m) => m.familia));
  assert.deepEqual(manuales.filter((f) => ofrecidas.includes(f)), []);
  for (const f of manuales) assert.ok(medidaDe(f), f);
  for (const f of ['fallecidos-lluvias', 'heridos-lluvias', 'damnificados-lluvias']) assert.ok(ofrecidas.includes(f), `${f}, del COEN, sí`);
});
