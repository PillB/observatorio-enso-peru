// La señal de GLP vehicular a prueba: qué dice en cada estado y qué no puede decir nunca. node --test python/tests/js/senal-glp.test.mjs
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import test from 'node:test';

globalThis.document ??= { baseURI: 'https://x.pe/', addEventListener() {} };
const RAIZ = new URL('../../../', import.meta.url), lee = (ruta) => readFileSync(new URL(ruta, RAIZ), 'utf8');
const { LECTURA_GLP, senalGlp, VIGENCIA } = await import(new URL('public/assets/js/tablero/senal-glp.js', RAIZ));
const { conPrueba, explicaPrueba } = await import(new URL('public/assets/js/tablero/en-prueba.js', RAIZ));
const { pagina } = await import(new URL('public/assets/js/tablero/publico/temas.js', RAIZ));
const { detalleDimension } = await import(new URL('public/assets/js/tablero/pantalla1.js', RAIZ));
const { LECTURAS } = await import(new URL('public/assets/js/tablero/lecturas.js', RAIZ));

const EJEMPLO = JSON.parse(lee('docs/tablero/contrato/ejemplos/glp-senal.json')), ESQUEMA = JSON.parse(lee('docs/tablero/contrato/glp-senal.schema.json'));
const AHORA = Date.parse('2026-12-31T15:00:00Z'); // 10:00 en Lima; los datos llegan al 29
const con = (cambios) => ({ ...structuredClone(EJEMPLO), ...cambios });
const seLee = (h) => String(h).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').replace(/ ([.,:;)])/g, '$1').trim();
const dice = (doc, ahora = AHORA) => seLee(senalGlp(doc, ahora));
const INTENTO = (motivo) => ({ en: '2026-12-31T02:26:00Z', como: 'nada', motivo });
const sinSenal = (...mas) => con({ provincias: EJEMPLO.provincias.map((p) => ({ ...p, posible: false })), ...Object.assign({}, ...mas) });

test('con señal: posible, dónde, cuántos grifos, qué días y hasta cuándo llegan los datos', () => {
  const t = dice(EJEMPLO);
  assert.match(t, /Posible desabastecimiento en Arequipa y Tacna \(28 dic y 29 dic\)\./);
  assert.match(t, /Arequipa: 15 de 49 grifos habituales no registraron precio dos días seguidos/);
  assert.match(t, /Datos hasta el 29 dic 2026/);
  assert.match(t, /uno o dos días tarde/);
});

/** Lo que queda con «Esencial» y sin abrir nada. Lo que espera más texto va en ``span`` o en ``p``, sin otro igual adentro. */
const conEsencial = (doc, ahora = AHORA) => seLee(String(senalGlp(doc, ahora)).replace(/<details.*?<\/details>/gs, '').replace(/<(span|p) data-desde="[234]">.*?<\/\1>/gs, ''));

test('con el texto más corto y sin abrir nada se lee qué se cuenta, que no es oficial y de cuándo es', () => {
  for (const doc of [EJEMPLO, sinSenal()]) {
    const t = conEsencial(doc);
    for (const x of [/no oficial/, /Cuenta qué grifos registraron su precio, no cuánto GLP queda\./, /Datos hasta el 29 dic 2026/]) assert.match(t, x);
    assert.doesNotMatch(t, /uno o dos días tarde/);
  }
});

test('con el texto más corto, lo que falta se sigue diciendo', () => {
  assert.match(conEsencial(con({ datosHasta: '2026-12-20' })), /Sin datos de GLP vehicular: los últimos son del 20 dic 2026\./);
  assert.match(conEsencial(con({ intento: INTENTO('negado') })), /La última lectura falló/);
  assert.match(conEsencial(con({ estado: 'sin_historia', datosHasta: null, desde: '2027-01-29', provincias: [], pais: null })), /Aún faltan datos de GLP vehicular: la señal sale desde el 29 ene 2027\./);
});

test('sin señal se dice qué se comparó, y nunca que hay gas', () => {
  const t = dice(sinSenal());
  assert.match(t, /Ninguna provincia revisada se aparta del resto del país \(28 dic y 29 dic\)\. Señal nuestra, no oficial\. Cuenta qué grifos registraron su precio, no cuánto GLP queda\./);
  assert.match(t, /13 provincias revisadas de 196/);
  assert.doesNotMatch(t, /Posible desabastecimiento|sin desabastecimiento|normal|abastecid|ninguna señal/i);
});

test('los datos valen cuatro días; al quinto la señal se esconde con su motivo', () => {
  const el = (dia) => Date.parse(`${dia}T15:00:00Z`);
  assert.match(dice(EJEMPLO, el('2027-01-02')), /Posible desabastecimiento/);
  const t = dice(con({ intento: INTENTO('red') }), el('2027-01-03'));
  assert.doesNotMatch(t, /Posible|Arequipa|Tacna/);
  assert.match(t, /Sin datos de GLP vehicular: los últimos son del 29 dic 2026\./);
  assert.match(t, /La última lectura falló \(30 dic 2026, 21:26\): OSINERGMIN no entregó la lista/);
  assert.doesNotMatch(dice(con({ datosHasta: 'mañana' })), /Posible/, 'una fecha que no se entiende no está vigente');
});

test('el día cambia a medianoche de Lima, no a la de Londres', () => {
  assert.match(dice(EJEMPLO, Date.parse('2027-01-03T04:59:00Z')), /Posible desabastecimiento/);
  assert.doesNotMatch(dice(EJEMPLO, Date.parse('2027-01-03T05:01:00Z')), /Posible desabastecimiento/);
});

test('la vigencia es la misma aquí y en el robot', () => {
  assert.equal(VIGENCIA, Number(/VIGENCIA, QUIETA = timedelta\(days=(\d+)\)/.exec(lee('python/enso/tablero/glp.py'))[1]));
});

test('cada motivo del contrato tiene su frase, y ninguno muestra provincias', () => {
  const ocultos = ESQUEMA.properties.motivo.enum.filter(Boolean);
  assert.ok(ocultos.length >= 5);
  const frases = ocultos.map((motivo) => dice(con({ estado: 'oculto', motivo, leidoEn: '2026-12-31T02:26:00Z', provincias: [], pais: null })));
  assert.equal(new Set(frases).size, ocultos.length);
  for (const t of frases) {
    assert.match(t, /Sin datos de GLP vehicular: .+ \(30 dic, 21:26\)\./);
    assert.doesNotMatch(t, /Posible|Ninguna|no se pudo usar/);
  }
});

test('si la última lectura falló, se muestra lo de antes y se dice por qué', () => {
  for (const [motivo, x] of [['negado', /no dejó leer/], ['mudado', /no está donde siempre/], ['red', /no entregó la lista/], ['plazo', /no alcanzó a llegar/]]) {
    const t = dice(con({ intento: INTENTO(motivo) }));
    assert.match(t, /Posible desabastecimiento en Arequipa y Tacna/);
    assert.match(t, new RegExp(`La última lectura falló \\(30 dic, 21:26\\):.*${x.source}`));
  }
  assert.doesNotMatch(dice(EJEMPLO), /falló/);
});

test('dice quién leyó, y si fue GitHub en vez del Perú, por qué', () => {
  assert.match(dice(con({ lector: 'peru', relevo: null })), /uno o dos días tarde, y se leyeron desde el Perú\./);
  const motivos = ESQUEMA.properties.relevo.enum.filter(Boolean), frases = motivos.map((relevo) => conEsencial(con({ lector: 'github', relevo })));
  assert.ok(motivos.length >= 7);
  for (const [i, t] of frases.entries()) assert.match(t, /Posible desabastecimiento en Arequipa y Tacna.*Se leyó desde GitHub: .*Perú/, motivos[i]);
  const nadieFalto = con({ lector: 'github', relevo: null });
  assert.doesNotMatch(dice(nadieFalto), /Se leyó desde GitHub/, 'si el Perú nunca leyó, no faltó nadie');
  const { lector, relevo, difieren, lecturas, ...deAntes } = EJEMPLO;
  assert.match(dice(deAntes), /Datos hasta el 29 dic 2026, de OSINERGMIN .*: llegan uno o dos días tarde\. Últimos/, 'un documento de antes de los dos lectores');
});

test('cuando dos lecturas del mismo día no coinciden, lo dice con su día y sus provincias', () => {
  const t = conEsencial(con({ difieren: { dia: '2026-12-29', provincias: ['2301', '0401'] } }));
  assert.match(t, /Las dos lecturas del 29 dic no coinciden en Tacna y Arequipa\. Se muestra la última\./);
  assert.doesNotMatch(dice(con({ difieren: null })), /no coinciden/);
  for (const valor of ['toString', '<img src=x>']) assert.doesNotMatch(String(senalGlp(con({ lector: valor, relevo: valor }), AHORA)), /undefined|function|<img/);
});

test('en enero, con la lista nueva: aún faltan datos, y no se dice nada de ninguna provincia', () => {
  const t = dice(con({ estado: 'sin_historia', datosHasta: null, desde: '2027-01-29', provincias: [], pais: null }), Date.parse('2027-01-06T15:00:00Z'));
  assert.match(t, /Aún faltan datos de GLP vehicular: la señal sale desde el 29 ene 2027\. Cada día se compara con los 28 anteriores/);
  assert.doesNotMatch(t, /Ninguna|Posible/);
});

test('mientras llega, si no llega, si es de otra versión o si viene mal armado: lo dice y no inventa', () => {
  assert.match(dice(undefined), /Cargando…/);
  for (const malo of [null, {}, con({ schema: 'glp-senal/2' }), con({ estado: 'toString' })]) assert.match(dice(malo), /Sin datos de GLP vehicular: no llegó la última lectura\./);
  const queja = console.error;
  console.error = () => {};
  try { assert.match(dice(con({ provincias: null })), /Sin datos de GLP vehicular: la última lectura no se entiende\./); } finally { console.error = queja; }
});

test('apagada no dibuja nada, y el resto de la página queda igual', () => {
  const fuera = { fuentes: [{ id: 'minem', estado: 'ok', institucion: 'MINEM', producto: 'emergencias', url: 'https://x.pe/', leidoEn: '2026-12-31T14:00:00Z', datosHasta: null, maxAtrasoHoras: 9600 }], indicadores: [], eventos: [], generadoEn: '2026-12-31T14:00:00Z' };
  const con_ = (doc) => String(pagina('combustible', fuera, AHORA, { glp: doc, precios: null }));
  assert.equal(senalGlp(con({ estado: 'apagado' }), AHORA), '');
  const viva = con_(EJEMPLO), apagada = con_({ ...EJEMPLO, estado: 'apagado' });
  assert.match(viva, /class="tb-glp"/);
  assert.equal(viva.replace(/<section class="tb-glp".*?<\/section>/s, ''), apagada);
  assert.match(String(pagina('combustible', { fuentes: [] }, AHORA, { glp: EJEMPLO })), /no llegó la lectura de este tema[\s\S]*Posible desabastecimiento/, 'sin lo del MINEM también sale');
});

test('sale junto al combustible y en ningún otro tema', () => {
  const detalle = (id, vista) => String(detalleDimension({ id, lista: [], antiguos: [], texto: 'x' }, AHORA, vista));
  for (const tema of ['agua', 'transporte', 'medicinas', 'alimentos', 'social', 'luz']) assert.doesNotMatch(detalle(tema, { glp: EJEMPLO }), /tb-glp/);
  const suyo = detalle('combustible', { glp: EJEMPLO, precios: null });
  assert.match(suyo, /Posible desabastecimiento[\s\S]*id="tb-h-precios"[\s\S]*tb-mirar/, 'antes de los precios, que no dicen si hay');
  assert.doesNotMatch(detalle('combustible', { precios: null }), /tb-glp/, 'quien no la pidió no la lleva');
  assert.ok(LECTURAS.includes(LECTURA_GLP), 'las pantallas con cuenta leen ese archivo');
});

test('sus clases no son de nadie más: «tb-junto» ya era de la leyenda y le corrió el alto a la sala', () => {
  const carpeta = new URL('public/assets/js/tablero/', RAIZ), propios = ['en-prueba.js', 'senal-glp.js'], css = readFileSync(new URL('public/assets/css/tablero.css', RAIZ), 'utf8');
  const clases = new Set(propios.flatMap((f) => [...readFileSync(new URL(f, carpeta), 'utf8').matchAll(/class="([^"$]+)"/g)].flatMap((m) => m[1].split(' '))));
  const conEstilo = [...clases].filter((k) => /^tb-(con-prueba|prueba|glp)/.test(k));
  assert.deepEqual(conEstilo.sort(), ['tb-con-prueba', 'tb-glp', 'tb-glp-dice', 'tb-prueba']);
  assert.deepEqual([...clases].filter((k) => !conEstilo.includes(k)).sort(), ['tb-resto', 'visually-hidden'], 'lo ajeno se usa a propósito');
  const otros = readdirSync(carpeta, { recursive: true }).filter((f) => f.endsWith('.js') && !propios.includes(f));
  for (const k of conEstilo) {
    const suya = new RegExp(`(?<![\\w-])${k}(?![\\w-])`);
    assert.match(css, suya);
    assert.deepEqual(otros.filter((f) => suya.test(readFileSync(new URL(f, carpeta), 'utf8'))), [], k);
  }
});

test('la historia separa los días con señal de los que no se pudieron revisar', () => {
  const dias = [{ dia: '2026-12-27', juzgadas: null, posibles: [] }, { dia: '2026-12-28', juzgadas: 15, posibles: ['2301'] }, { dia: '2026-12-29', juzgadas: 15, posibles: [] }];
  const t = dice(con({ dias }));
  assert.match(t, /Últimos 3 días: 1 con señal, 1 día sin datos 28 dic 2026: Tacna Sin datos: 1 día/);
  assert.match(dice(con({ dias: dias.slice(2) })), /Últimos 1 días: ninguna provincia se apartó/);
});

test('«e» delante de Ica y de Ilo, «y» en lo demás', () => {
  const solo = (...codigos) => dice(con({ provincias: EJEMPLO.provincias.map((p) => ({ ...p, posible: codigos.includes(p.ubigeo) })) }));
  assert.match(solo('0401', '1101'), /en Arequipa e Ica \(/);
  assert.match(solo('0401', '1501', '2301'), /en Arequipa, Lima y Tacna \(/);
  assert.match(solo('2301'), /en Tacna \(/);
});

test('no lleva color de nivel ni palabras de alerta', () => {
  const h = String(senalGlp(EJEMPLO, AHORA));
  assert.doesNotMatch(h, /tb-chip|tb-r[0-3]|tb-luz|role="alert"/);
  assert.doesNotMatch(seLee(h), /alerta|emergencia|confirmado|sin gas/i);
});

test('un texto malo del documento no se vuelve HTML', () => {
  const mala = '<img src=x onerror=alert(1)>';
  const h = String(senalGlp(con({ provincias: [{ ubigeo: mala, habituales: mala, sin2: mala, puntos: 40, posible: true }], dias: [{ dia: '2026-12-29', juzgadas: 1, posibles: [mala] }] }), AHORA));
  assert.doesNotMatch(h, /<img/);
});

test('la «t»: chica en el nombre, entera para el lector de pantalla, con su explicación', () => {
  const h = String(senalGlp(EJEMPLO, AHORA)), titulo = /<h3[^>]*>(.*?)<\/h3>/s.exec(h)[1];
  assert.match(titulo, /^GLP <span class="tb-con-prueba">vehicular <button type="button" class="tb-prueba" data-explica="prueba:glp"><span aria-hidden="true">t<\/span><span class="visually-hidden">en prueba/);
  assert.equal(h.split('tb-prueba').length - 1, 1, 'una sola, en el nombre');
  assert.doesNotMatch(seLee(h.replace(/<h3.*?<\/h3>/s, '')), /en prueba|a prueba/i);
  const e = explicaPrueba('glp');
  assert.equal(e.titulo, 'En prueba');
  assert.match(JSON.stringify(e.lineas), /no oficial.*Solo GLP para vehículos.*resto del país/);
});

test('lo que no tiene explicación no puede llevar la marca', () => {
  assert.equal(explicaPrueba('toString'), null);
  assert.throws(() => conPrueba('Otra cosa', 'otra'), /no tiene su explicación/);
  assert.match(String(conPrueba('Uno', 'glp')), /^<span class="tb-con-prueba">Uno <button/);
});
