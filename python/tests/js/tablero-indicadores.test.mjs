// La pestaña «Indicadores», el aviso oficial de la cabecera y los documentos del sitio, sin navegador.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const { lee } = await import(new URL('avisos-oficiales.js', JS));
const { detalleOficiales, enCabecera, SIN_LEER } = await import(new URL('oficiales.js', JS));
const { franja } = await import(new URL('fuentes.js', JS));
const { reune } = await import(new URL('indicadores.js', JS));
const { pantalla4 } = await import(new URL('pantalla4.js', JS));
const { acierto } = await import(new URL('acierto.js', JS));
const { lecturas } = await import(new URL('lecturas.js', JS));
const { afuera, adentro } = await import(new URL('modelo1.js', JS));
const { contrastar } = await import(new URL('contraste.js', JS));

const AHORA = Date.parse('2027-01-04T12:10:00Z'), H = 3600e3;
const iso = (horas) => new Date(AHORA + horas * H).toISOString();
const nivel = (rank) => ({ rank, label: ['Verde', 'Amarillo', 'Naranja', 'Rojo'][rank] });
const aviso = (id, hazard, rank, mas = {}) => ({
  id, title: `Aviso de ${hazard}`, hazards: [hazard], institution: 'SENAMHI', kind: 'pronostico', date: iso(-5), url: 'https://www.senamhi.gob.pe/', severity: nivel(rank),
  valid: { from: iso(-3), until: iso(20) }, geo: { places: [{ code: '15', name: 'Lima' }] }, ...mas,
});
const feed = (items, { hace = 1, sources = [{ id: 'senamhi', ok: true }] } = {}) => ({ generatedAt: iso(-hace), groups: [{ id: 'alertas', items, sources }] });
const FILA = (id, chip) => ({ id, chip });

// --- El aviso de la cabecera ---------------------------------------------------------------------------------------

test('la cabecera nombra el nivel más alto que ninguna fila dice; a igual nivel, primero el tsunami', () => {
  const o = lee(feed([aviso('c', 'calor', 3), aviso('l', 'lluvias', 3), aviso('v', 'viento', 1), aviso('t', 'sismo', 3, { title: 'Alerta de tsunami' })]), AHORA);
  const dice = (filas) => { const { que, cuanto } = enCabecera(o, filas); return `${que} ${cuanto}`; };
  assert.equal(dice([]), 'Aviso rojo Tsunami y 2 más');
  assert.equal(dice([FILA('lluvia', 'r3')]), 'Aviso rojo Tsunami y 1 más', 'la lluvia ya la dice su fila');
  assert.equal(dice([FILA('lluvia', 'r2')]), 'Aviso rojo Tsunami y 2 más', 'la fila dice menos que el aviso');
  assert.equal(dice([FILA('lluvia', 'atrasado')]), 'Aviso rojo Tsunami y 2 más');
});

test('un aviso que ya venció, uno que aún no empieza y un foco de calor no son un aviso que rige', () => {
  const o = lee(feed([aviso('a', 'calor', 3, { valid: { from: iso(-30), until: iso(-2) } }), aviso('b', 'viento', 3, { valid: { from: iso(5), until: iso(30) } }), aviso('c', 'incendio', 3, { kind: 'deteccion' })]), AHORA);
  assert.deepEqual([o.filas.length, o.proximos.map((x) => x.id)], [0, ['b']]);
  assert.equal(enCabecera(o, []), null);
});

test('sin documento, viejo o sin fuentes la cabecera dice «sin dato»; mientras se lee, nada; con uno al día y sin nivel alto, el corte', () => {
  const dice = (o) => enCabecera(o, [])?.cuanto ?? null;
  assert.equal(dice(SIN_LEER), 'sin dato');
  assert.equal(dice(lee(null, AHORA)), 'sin dato');
  assert.equal(dice(lee(feed([], { hace: 13 }), AHORA)), 'sin dato');
  assert.equal(dice(lee(feed([], { sources: [{ id: 'senamhi', ok: false }] }), AHORA)), 'sin dato');
  assert.equal(dice(null), null);
  assert.equal(dice(lee(feed([aviso('v', 'viento', 1)]), AHORA)), null);
});

test('una lectura vieja no borra el rojo que sigue vigente', () => {
  const o = lee(feed([aviso('c', 'calor', 3)], { hace: 13 }), AHORA);
  assert.deepEqual([o.estado, enCabecera(o, []).cuanto], ['viejo', 'Calor']);
});

test('en pantalla el aviso ocupa el lugar del corte; en papel van los dos; una fila de ejemplo no tapa un aviso', () => {
  const oficiales = lee(feed([aviso('l', 'lluvias', 3)]), AHORA), v = { docs: { externo: null }, bloques: null, t: AHORA, oficiales, filas: [FILA('lluvia', 'r3')] };
  const que = (x, papel) => franja(x, papel).map((d) => d.que);
  assert.equal(que({ ...v, demo: { externo: false } })[0], 'Corte externo');
  assert.deepEqual(que({ ...v, demo: { externo: true } }), ['Aviso rojo', 'Fuentes al día', 'Datos internos vencidos']);
  assert.deepEqual(que({ ...v, demo: { externo: true } }, true).slice(0, 2), ['Aviso rojo', 'Corte externo']);
});

test('la ventana de un peligro lista solo los suyos, y sin lectura no dice que no hay avisos', () => {
  const o = lee(feed([aviso('c', 'calor', 3), aviso('v', 'viento', 2)]), AHORA);
  const texto = String(detalleOficiales(o, AHORA, 'Calor'));
  assert.ok(texto.includes('Aviso de calor') && !texto.includes('Aviso de viento'));
  assert.match(String(detalleOficiales(SIN_LEER, AHORA)), /No se pudieron leer los avisos oficiales/);
  assert.match(String(detalleOficiales(lee(feed([]), AHORA), AHORA)), /No se leyó ningún aviso vigente/);
});

// --- La lista ------------------------------------------------------------------------------------------------------

const ejemplo = (n) => JSON.parse(readFileSync(new URL(`../../../docs/tablero/contrato/ejemplos/${n}.json`, import.meta.url), 'utf8'));
function vista({ externo = ejemplo('externo'), interno = ejemplo('interno'), oficiales = null } = {}) {
  const docs = { externo, interno, prospectiva: null };
  return { t: AHORA, docs, filas: afuera(docs, AHORA), bloques: adentro(interno, AHORA), contraste: contrastar(docs, AHORA), medidas: [], avances: [{ id: 'dengue', titulo: 'Dengue', texto: 'Más casos', hay: true, enlace: '#/publico/dengue' }], proximo: null, comprobado: false, demo: {}, hayInterno: Boolean(interno), oficiales };
}
const NADA = { boletin: null, series: null, memoria: null, pluviometros: null, desbordes: null };

test('cada tema, bloque y familia de lectores tiene su fila, con id propio, clase conocida y algo que abrir', () => {
  const v = vista(), filas = reune(v, NADA), ids = filas.map((f) => f.id);
  assert.equal(new Set(ids).size, ids.length, 'ids repetidos');
  for (const id of [...v.filas.map((f) => `tema-${f.id}`), ...v.bloques.map((b) => `bloque-${b.id}`), ...v.docs.externo.indicadores.map((i) => `familia-${i.id.split(':')[0]}`), 'avance-dengue']) assert.ok(ids.includes(id), id);
  for (const f of filas) {
    assert.ok(['ciudad', 'alerta', 'riesgo', 'desempeno', 'metrica'].includes(f.clase), f.id);
    if (f.abre[0] === 'indicador') assert.ok(String(f.cuerpo()).length > 20, f.id);
  }
});

test('el indicador de un lector nuevo aparece sin tocar el código', () => {
  const externo = ejemplo('externo');
  externo.indicadores.push({ ...externo.indicadores[0], id: 'peajes-cerrados:PE', dimension: 'transporte', nombre: 'Peajes cerrados', nivel: null });
  const f = reune(vista({ externo }), NADA).find((x) => x.id === 'familia-peajes-cerrados');
  assert.deepEqual([f.titulo, f.grupo, f.clase], ['Peajes cerrados', 'Transporte', 'metrica']);
});

test('una familia con varias filas del mismo lugar cuenta lugares, y no filas', () => {
  const externo = ejemplo('externo'), una = (k, codigo) => ({ ...externo.indicadores[0], id: `peajes-cerrados:${codigo}-${k}`, dimension: 'transporte', nombre: 'Peajes cerrados', nivel: null, ambito: { nivel: 'departamento', codigo, nombre: codigo } });
  externo.indicadores.push(una(1, '20'), una(2, '20'), una(3, '14'));
  assert.match(reune(vista({ externo }), NADA).find((x) => x.id === 'familia-peajes-cerrados').texto, /(^|; )2 lugares/);
});

test('lo que no llegó queda en su lugar como «Sin dato», y lo interno no sale sin sesión', () => {
  const filas = reune(vista({ interno: null }), NADA), de = (id) => filas.find((f) => f.id === id);
  for (const id of ['oficiales', 'noaa', 'escenario', 'emergencias', 'series', 'memoria', 'pluviometros', 'desbordes', 'interno', 'contraste']) assert.equal(de(id).chip[1], 'Sin dato', id);
  assert.equal(filas.filter((f) => f.id.startsWith('bloque-')).length, 0);
});

const SERIES = {
  generatedAt: iso(-1), sources: { a: { institution: 'NOAA' } }, spark: { nino12: [['2026-10', 4.27], ['2026-11', 4.71]] },
  official: { noaa: { institution: 'NOAA', statusEs: 'Advertencia de El Niño', issued: '2026-12-10', nextIssue: '2027-01-14', stale: false, url: 'https://www.cpc.ncep.noaa.gov/' } },
  series: { nino12: { id: 'nino12', label: 'Niño 1+2', units: 'degC', scope: 'coastal', source: 'a', periodKind: 'month', description: 'Anomalía.', latest: { period: '2026-11', value: 4.71, stale: false, previous: { value: 4.27 } } } },
  grd: { disclaimer: 'En borrador.', signals: [{ name: 'TSM', region: 'Costa', value: 5.68, units: 'degC', period: '2026-11', level: 'alert', label: 'Señal operativa roja', basis: 'rojo > 2,1' }, { name: 'Vientos', region: 'Costa', value: 3, units: 'm/s', period: '2026-11', level: 'unclassified', label: 'Sin color', basis: '' }] },
};
const conSeries = (mas = {}) => reune(vista(), { ...NADA, series: { ...SERIES, ...mas } });

test('las señales del equipo no llevan el color de un nivel oficial, lo dicen, y su ventana no habla del borrador ni de la política', () => {
  const f = conSeries().find((x) => x.id === 'senales-grd');
  assert.deepEqual([f.chip, f.clase], [['conteo', 'Del equipo'], 'riesgo']);
  assert.match(f.texto, /1 de 2 en rojo .*; 1 sin color$/);
  const dice = String(f.cuerpo()).replace(/<[^>]+>/g, ' ');
  assert.match(dice, /no un nivel oficial del ENFEN ni de la NOAA[^]*Rojo[^]*Sin color/);
  assert.doesNotMatch(dice, /borrador|pol[ií]tica|operativa|sin aplicar/i);
});

test('una serie y el estado de la NOAA salen «Atrasado» si el sitio dejó de actualizarse o si su dato es viejo', () => {
  const chip = (filas, id) => filas.find((f) => f.id === id).chip[0];
  assert.deepEqual(['noaa', 'serie-nino12', 'senales-grd'].map((id) => chip(conSeries(), id)), ['conteo', 'conteo', 'conteo']);
  assert.deepEqual(['noaa', 'serie-nino12', 'senales-grd'].map((id) => chip(conSeries({ generatedAt: iso(-37) }), id)), ['atrasado', 'atrasado', 'atrasado']);
  const s = structuredClone(SERIES.series);
  s.nino12.latest.stale = true;
  assert.equal(chip(conSeries({ series: s }), 'serie-nino12'), 'atrasado');
});

const BOLETIN = { generatedAt: iso(-1), sources: { ok: 14, total: 15, failed: ['indeci'] }, scenario: { from: '2026-12', until: '2027-02', prepared: '2026-11', muyAlto: 915, alto: 750, districts: 1893, top: [{ name: 'Cajamarca', muyAlto: 103 }], url: 'https://sigrid.cenepred.gob.pe/' },
  reports: [{ title: 'Huaico en Chala', date: iso(-10), deps: ['04'], url: 'https://portal.indeci.gob.pe/' }, { title: 'Lluvia vieja', date: iso(-80), deps: ['04'], url: 'https://portal.indeci.gob.pe/' }] };

test('las emergencias se cuentan en 72 horas desde ahora, no desde que se armó el boletín', () => {
  const f = reune(vista(), { ...NADA, boletin: BOLETIN }).find((x) => x.id === 'emergencias');
  assert.match(f.texto, /^1 reporte\. El último: Huaico en Chala/);
  assert.ok(!String(f.cuerpo()).includes('Lluvia vieja'));
});

test('las emergencias se cuentan por la fecha del hecho, como en el Boletín', () => {
  const rep = (title, fact, occurred) => ({ title, date: iso(-5), deps: ['04'], url: 'https://portal.indeci.gob.pe/', fact, occurred });
  const reports = [rep('De noviembre', 'anterior', iso(-800)), rep('De ayer', 'reciente', iso(-20)), rep('Ya salió del plazo', 'reciente', iso(-73)), rep('Quebrada', 'inminente', null)];
  const f = reune(vista(), { ...NADA, boletin: { ...BOLETIN, reports } }).find((x) => x.id === 'emergencias');
  assert.match(f.texto, /^1 reporte\. El último: De ayer/);
  assert.doesNotMatch(String(f.cuerpo()), /De noviembre|Ya salió|Quebrada/);
  const solo = reune(vista(), { ...NADA, boletin: { ...BOLETIN, reports: [rep('Huaico', 'sin-fecha', null)] } }).find((x) => x.id === 'emergencias');
  assert.match(solo.texto, /ningún reporte con fecha de ese plazo\. Hay 1 sin fecha legible/);
});

test('el escenario de una temporada que pasó sale «Atrasado»', () => {
  const chip = (until) => reune(vista(), { ...NADA, boletin: { ...BOLETIN, scenario: { ...BOLETIN.scenario, until } } }).find((x) => x.id === 'escenario').chip[1];
  assert.deepEqual([chip('2027-02'), chip('2027-01'), chip('2026-12')], ['Escenario', 'Escenario', 'Atrasado']);
});

test('un documento con otra forma cuesta sus filas, no la pestaña', (t) => {
  t.mock.method(console, 'error', () => {});
  const filas = reune(vista(), { boletin: { generatedAt: iso(-1) }, series: { generatedAt: iso(-1) }, memoria: {}, pluviometros: {}, desbordes: {} });
  for (const id of ['escenario', 'series', 'memoria', 'pluviometros', 'desbordes']) assert.equal(filas.find((f) => f.id === id).chip[1], 'Sin dato', id);
});

// --- Piura y Lima --------------------------------------------------------------------------------------------------

/** Un documento de tormentas de verdad en su forma, sin el rótulo de ejemplo. */
const TORMENTAS = { ...ejemplo('tormentas'), demo: false };
const ciudad = (doc, id, t = AHORA) => reune({ ...vista(), tormentas: doc, t }, NADA).find((f) => f.id === `ciudad-${id}`);

const RADAR = { ...ejemplo('radar'), demo: false }, IMAGEN = Date.parse(RADAR.radares[0].imagen);
const deRadar = (radar, t = IMAGEN + 12 * 60e3) => reune({ ...vista(), t }, { ...NADA, radar }).filter((f) => f.titulo.startsWith('Radar'));

test('con un pronóstico de radar, cada ciudad dice primero lo del radar y después lo del satélite, cada uno en su fila', () => {
  const vistaDeAhora = { ...vista(), tormentas: TORMENTAS, t: IMAGEN + 12 * 60e3 };
  const filas = reune(vistaDeAhora, { ...NADA, radar: RADAR }).filter((f) => f.clase === 'ciudad');
  assert.deepEqual(['Piura', 'Lima'].map((c) => filas.filter((f) => f.ciudad === c).map((f) => f.id)), [['ciudad-piura-radar', 'ciudad-piura-satelite'], ['ciudad-lima-radar', 'ciudad-lima-satelite']]);
  const [piura, lima] = filas.filter((f) => f.id.endsWith('-radar'));
  assert.match(piura.texto, /mm\/h/);
  assert.doesNotMatch(lima.texto + lima.cuerpo(), /mm\/h/, 'el radar de Lima da la fuerza del eco, no milímetros');
  for (const f of [piura, lima]) {
    assert.doesNotMatch(f.texto, /%/, 'el porcentaje es del satélite');
    assert.match(String(f.cuerpo()), /no un aviso oficial.*radar del SENAMHI/s);
  }
  assert.match(String(lima.cuerpo()), /ve tormentas, no garúa/);
  assert.match(String(pantalla4(reune(vistaDeAhora, { ...NADA, radar: RADAR }), IMAGEN)), /con radar y con satélite: no son avisos oficiales/);
  assert.match(String(pantalla4(reune(vistaDeAhora, NADA), IMAGEN)), /Modelo propio con imágenes de satélite: no es un aviso oficial/);
});

test('sin radar que sirva, la fila lo dice y no dice que no llueve', () => {
  const casos = [['sin leer', undefined, 'No se pudo leer el pronóstico de radar'], [ejemplo('radar'), undefined, 'Documento de ejemplo: no es una proyección'], [{ demo: false, radares: [{ clave: 'PIU' }] }, undefined, 'No se pudo leer el pronóstico de radar']];
  for (const [doc, t, texto] of casos) assert.deepEqual(deRadar(doc, t).map((f) => [f.chip[1], f.texto]), Array(2).fill(['Sin dato', texto]));
  for (const f of deRadar(RADAR, IMAGEN + 5 * H)) {
    assert.match(f.texto, /^Sin radar desde las \d\d:\d\d$/);
    assert.match(String(f.cuerpo()), /Mire la línea del satélite/);
  }
  const [piura, lima] = deRadar({ ...RADAR, radares: RADAR.radares.filter((r) => r.clave === 'PIU') });
  assert.deepEqual([piura.chip[1], lima.chip[1], lima.texto], ['Modelo', 'Sin dato', 'Este radar no tiene imágenes recientes']);
  const [, dudosa] = deRadar({ ...RADAR, radares: RADAR.radares.filter((r) => r.clave === 'PIU'), sinComprobar: ['LIM'] });
  assert.deepEqual([dudosa.chip[1], dudosa.texto], ['Sin dato', 'Sin predicción con este radar']);
  assert.match(String(dudosa.cuerpo()), /[Mm]ire la línea del satélite/);
  assert.deepEqual([deRadar(null), deRadar(undefined)], [[], []], 'mientras nadie calcula con radar no se anuncia');
});

test('Piura y Lima tienen cada una su línea, que dice que sale del satélite; la del radar no se anuncia mientras no existe', () => {
  const filas = reune({ ...vista(), tormentas: TORMENTAS }, NADA).filter((f) => f.clase === 'ciudad');
  assert.deepEqual(filas.map((f) => `${f.ciudad}:${f.id}`), ['Piura:ciudad-piura-satelite', 'Lima:ciudad-lima-satelite']);
  for (const f of filas) {
    assert.match(f.titulo, /^Satélite/);
    assert.match(f.texto, /^\d+ % de probabilidad de lluvia fuerte/);
    assert.match(String(f.cuerpo()), /no un aviso oficial.*no del radar/s, 'la ventana sigue diciendo qué no es');
  }
});

test('sin documento, vencido o de ejemplo, la línea del satélite dice que no se sabe', () => {
  for (const [doc, t] of [[null, AHORA], [TORMENTAS, AHORA + 3 * H], [ejemplo('tormentas'), AHORA]]) {
    const f = ciudad(doc, 'piura-satelite', t);
    assert.equal(f.chip[1], 'Sin dato');
    assert.ok(!/%/.test(f.texto), f.texto);
  }
});

// --- Leer los documentos -------------------------------------------------------------------------------------------

test('sin sesión no se pide nada; si una lectura falla queda la anterior y se reintenta a los cinco minutos', async () => {
  let t = 0, bien = true, pedidos = 0;
  const l = lecturas({ lista: [{ id: 'x', documento: 'x.json', minutos: 10 }], ahora: () => t, avisa: () => {}, registra: () => {}, pide: async () => { pedidos++; return bien ? new Response('{"n":1}') : new Response('', { status: 500 }); } });
  await l.sigue(false);
  assert.deepEqual([pedidos, l.doc('x')], [0, undefined]);
  await l.sigue(true);
  t = 9 * 60e3; await l.sigue(true);
  assert.equal(pedidos, 1);
  bien = false; t = 10 * 60e3; await l.sigue(true);
  t += 4 * 60e3; await l.sigue(true);
  assert.deepEqual([pedidos, l.doc('x')], [2, { n: 1 }]);
  t += 60e3; await l.sigue(true);
  assert.equal(pedidos, 3);
});

test('que no haya documento es una respuesta; solo no poder leerlo es una falla, y otra lectura buena la borra', async () => {
  let t = 0, responde = () => new Response('null');
  const l = lecturas({ lista: [{ id: 'x', documento: 'x', minutos: 5 }], ahora: () => t, avisa: () => {}, registra: () => {}, pide: async () => responde() });
  const lee = async (r) => { responde = r; t += 5 * 60e3; await l.sigue(true); return [l.doc('x'), l.fallo('x')]; };
  const cae = () => new Response('', { status: 500 });
  assert.deepEqual(await lee(responde), [null, false]);
  assert.deepEqual(await lee(cae), [null, false], 'ya se sabía que no hay');
  assert.deepEqual(await lee(() => new Response('{"n":1}')), [{ n: 1 }, false]);
  assert.deepEqual(await lee(cae), [{ n: 1 }, false], 'queda el anterior');
  const otra = lecturas({ lista: [{ id: 'x', documento: 'x', minutos: 5 }], ahora: () => t, avisa: () => {}, registra: () => {}, pide: async () => responde() });
  const vuelve = async (r) => { responde = r; t += 5 * 60e3; await otra.sigue(true); return otra.fallo('x'); };
  assert.deepEqual([await vuelve(cae), await vuelve(cae), await vuelve(() => new Response('null'))], [true, true, false]);
});

test('un documento que nunca llegó es null, no «leyendo»', async () => {
  const l = lecturas({ lista: [{ id: 'x', documento: 'x.json', minutos: 10 }], avisa: () => {}, registra: () => {}, pide: async () => { throw new Error('red'); } });
  await l.sigue(true);
  assert.equal(l.doc('x'), null);
  assert.equal(l.fallo('x'), true);
});

test('sin avisos leídos, un corte viejo sigue en la franja; un aviso de verdad lo reemplaza igual', () => {
  const t = Date.parse('2027-01-05T06:00:00Z'), externo = (corte) => ({ corte, fuentes: [], indicadores: [] });
  const primero = (corte, oficiales) => franja({ docs: { externo: externo(corte) }, bloques: [], t, oficiales, filas: [] })[0].que;
  const rojo = { ...SIN_LEER, estado: 'viejo', motivos: [{ motivo: 'Calor', rango: 3 }] };
  assert.equal(primero('2027-01-04T12:00:00Z', SIN_LEER), 'Corte externo');
  assert.equal(primero('2027-01-05T05:00:00Z', SIN_LEER), 'Avisos oficiales');
  assert.equal(primero('2027-01-04T12:00:00Z', rojo), 'Aviso rojo');
});

test('en la lista de indicadores también se dice cuál es la parte y cuál el total', () => {
  const externo = ejemplo('externo'), [base] = externo.indicadores;
  for (const [id, dimension, unidad, valor, denominador] of [['agua-imprevistos:PE', 'agua', 'cortes en curso', 20, 26], ['vias:PE', 'transporte', 'tramos afectados', 6, 132]]) {
    externo.indicadores = externo.indicadores.filter((i) => i.id !== id).concat({ ...base, id, dimension, unidad, valor, denominador, nombre: id, ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, nivel: null, anterior: null, motivo: null, estado: 'vigente', datosHasta: iso(-1) });
  }
  const filas = reune(vista({ externo }), NADA), dice = (id) => filas.find((f) => f.id === id).texto;
  assert.match(dice('familia-agua-imprevistos'), /^Perú: 20 imprevistos de 26 en curso/);
  assert.match(dice('familia-vias'), /^Perú: 6 cerrados de 132 afectados/);
});

test('combustible y medicinas van en su tema, y un rojo del tablero dice que lo puso el tablero', () => {
  const externo = ejemplo('externo'), [base] = externo.indicadores;
  const pone = (id, dimension, mas) => externo.indicadores.push({ ...base, id, dimension, nombre: id, ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, valor: 1, denominador: null, unidad: 'emergencias', nivel: null, anterior: null, motivo: null, estado: 'vigente', datosHasta: iso(-1), ...mas });
  pone('combustible:PE', 'transporte'); pone('medicinas:PE', 'salud', { unidad: 'notas' });
  pone('emergencia-suministro:1', 'transporte', { nombre: 'Suministro de gas natural en emergencia', valor: null, ambito: { nivel: 'departamento', codigo: '23', nombre: 'Tacna' } });
  externo.generadoEn = iso(-1);
  const filas = reune(vista({ externo, interno: null }), NADA), de = (id) => filas.find((f) => f.id === id);
  assert.deepEqual(['familia-combustible', 'familia-medicinas'].map((id) => [de(id).grupo, de(id).ir.href]), [['Energía', '#/detalle/combustible'], ['Medicinas', '#/detalle/medicinas']]);
  assert.deepEqual([de('tema-combustible').clase, de('tema-combustible').chip[0]], ['riesgo', 'r3']);
  assert.match(de('tema-combustible').origen, /^Criterio del tablero$/);
});

// --- Las aclaraciones: una vez, donde cambian lo que se hace -------------------------------------------------------

const veces = (texto, que) => texto.split(que).length - 1;
const panelDe = (pagina, id) => pagina.split('<section ').find((x) => x.includes(`tb-clase-${id}"`));

test('lo de ejemplo se dice una vez por panel, con su parte, y solo en el que la usa', () => {
  const pagina = (demo) => String(pantalla4(reune({ ...vista(), demo }, NADA), AHORA));
  const interno = pagina({ interno: true });
  for (const [id, n] of [['desempeno', 1], ['riesgo', 1], ['alerta', 0], ['metrica', 0]]) assert.equal(veces(panelDe(interno, id), 'Frente interno: datos de ejemplo'), n, id);
  assert.match(panelDe(pagina({ externo: true }), 'alerta'), /Frente externo: datos de ejemplo/);
  assert.equal(veces(pagina({}), 'datos de ejemplo'), 0);
});

test('que no es un aviso oficial lo dice el título del panel, no cada fila', () => {
  const pagina = String(pantalla4(reune({ ...vista(), tormentas: TORMENTAS }, NADA), AHORA));
  assert.equal(veces(panelDe(pagina, 'riesgo'), 'No son avisos oficiales'), 1);
  assert.equal(veces(panelDe(pagina, 'ciudad'), 'no es un aviso oficial'), 1);
  assert.equal(veces(pagina, 'no aviso'), 0);
  assert.equal(veces(pagina, 'Fila de «Cómo amaneció»'), 0);
});

test('un dato atrasado lleva su etiqueta y su fecha, sin repetir el motivo; uno que falta sí dice por qué', () => {
  const externo = ejemplo('externo'), [base] = externo.indicadores;
  const pone = (id, estado, motivo) => externo.indicadores.push({ ...base, id, dimension: 'salud', nombre: id, ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, nivel: null, valor: estado === 'sin_dato' ? null : 5, estado, motivo });
  pone('viejo:PE', 'atrasado', 'El último boletín llega hasta el 05/12'); pone('hueco:PE', 'sin_dato', 'Sin cifra al día');
  const de = (id) => reune(vista({ externo }), NADA).find((f) => f.id === `familia-${id}`);
  assert.deepEqual([de('viejo').chip[1], de('viejo').hora, /boletín/.test(de('viejo').texto)], ['Atrasado', base.datosHasta, false]);
  assert.match(String(de('viejo').cuerpo()), /El último boletín llega hasta el 05\/12/, 'la ventana lo dice entero');
  assert.match(de('hueco').texto, /Sin cifra al día/);
});

test('lo que solo se anota a mano no ocupa cinco filas «Sin dato» fijas; lo anotado sí sale', () => {
  const externo = ejemplo('externo'), [base] = externo.indicadores;
  externo.fuentes.push({ ...externo.fuentes[0], id: 'a-mano', clase: 'manual', estado: 'sin_dato' });
  externo.indicadores.push({ ...base, id: 'impacto-heridos:PE', fuente: 'a-mano', dimension: 'impacto', valor: null, nivel: null, estado: 'sin_dato', motivo: 'Sin cifra al día' });
  externo.indicadores.push({ ...base, id: 'hueco-de-un-robot:PE', dimension: 'impacto', valor: null, nivel: null, estado: 'sin_dato', motivo: 'No respondió' });
  const interno = ejemplo('interno'), hecho = interno.registros.find((r) => r.tipo === 'registro_externo'), ids = (docs) => reune(vista(docs), NADA).map((f) => f.id);
  assert.ok(!ids({ externo }).includes('familia-impacto-heridos'));
  assert.ok(ids({ externo }).includes('familia-hueco-de-un-robot'), 'lo que un robot debía traer sí sale, y dice por qué falta');
  assert.ok(ids({ externo, interno: { ...interno, registros: [{ ...hecho, id: 'anotado-1', valor: null }] } }).includes('familia-anotado-1'), 'un hecho anotado sin número se ve');
});

test('el acierto de la lluvia es una cifra con sus días; con pocos días o sin lluvia medida no se inventa', () => {
  const fila = (mas) => ({ evento: 'lluvia24h>20mm', tramo: '1-3', casos: 900, brier: 0.09, brierClimatologia: 0.08, desde: '2026-12-22', hasta: '2026-12-27', ...mas });
  const altas = { desde: 0.6, casos: 300, dias: 6, dicho: 0.76, ocurrio: 0.35 };
  const doc = (...verificacion) => ({ verificacion });
  assert.deepEqual(acierto(doc(fila({ evento: 'lluvia24h>50mm', altas: { ...altas, ocurrio: 0.9 } }), fila({ tramo: '4-7', altas: { ...altas, ocurrio: 0.8 } }), fila({ altas }))), { medido: true, texto: 'Cuando dijo 60 % o más de pasar de 20 mm, pasó en el pluviómetro 35 de cada 100 veces (6 días medidos)' });
  assert.doesNotMatch(acierto(doc(fila({ altas: null }), fila({ tramo: '4-7', altas }), fila({ evento: 'lluvia24h>50mm', altas }))).texto, /de cada 100/, 'la cifra de otro plazo o de otra lluvia no sirve');
  assert.deepEqual(acierto(doc(fila({ altas: null }))).medido, true);
  for (const d of [null, doc(), doc(fila({ casos: 0, brier: null, altas: null }))]) assert.equal(acierto(d).medido, false);
  const v = vista(); v.docs.prospectiva = doc(fila({ altas }));
  assert.deepEqual(reune(v, NADA).find((f) => f.id === 'acierto').chip, ['conteo', 'Medido']);
});

test('una lista de hechos lleva el nombre del conjunto, cuántos rigen y dónde fue el último; nunca el texto de uno', () => {
  const externo = ejemplo('externo'), [base] = externo.indicadores;
  const pone = (id, horas, lugar, mas) => externo.indicadores.push({ ...base, id, dimension: 'agua', nombre: `Tipo: imprevista. Dirección ${lugar}`, ambito: { nivel: 'distrito', codigo: '150103', nombre: lugar }, valor: null, denominador: null, unidad: '', nivel: null, anterior: null, motivo: null, estado: 'vigente', datosHasta: iso(horas), ...mas });
  pone('corte-imprevisto:1', -5, 'Ate'); pone('corte-imprevisto:2', -2, 'Comas'); pone('corte-imprevisto:3', -1, 'Surco', { estado: 'sin_dato' });
  externo.generadoEn = iso(-1);
  const f = reune(vista({ externo, interno: null }), NADA).find((x) => x.id === 'familia-corte-imprevisto');
  assert.deepEqual([f.titulo, f.texto, f.hora], ['Cortes de agua imprevistos, uno por uno', '2 en la lista; lo último, en Comas', iso(-2)]);
});

test('un tema con página en «Datos públicos» lleva a ella, a la suya; los demás, a su «Detalle»', async () => {
  const { TEMAS } = await import(new URL('publico/temas.js', JS));
  const filas = reune(vista({ externo: ejemplo('externo'), interno: null }), NADA).filter((f) => f.id.startsWith('tema-'));
  const suya = new Map(Object.entries(TEMAS).map(([id, { tema }]) => [`tema-${tema}`, `#/publico/${id}`]));
  assert.equal(suya.size, 6);
  for (const f of filas) assert.equal(f.ir.href, suya.get(f.id) || f.id.replace('tema-', '#/detalle/'), f.id);
  for (const id of suya.keys()) assert.ok(filas.some((f) => f.id === id), id);
});

test('un peligro con avisos oficiales y tema propio es una sola fila: manda el nivel más alto, y la ventana trae los dos', () => {
  const o = lee(feed([aviso('l', 'lluvias', 3), aviso('c', 'calor', 2)]), AHORA), v = { ...vista({ oficiales: o }), filas: [] };
  const con = (chip, demo = {}) => reune({ ...v, demo, filas: vista().filas.map((f) => (f.id === 'lluvia' ? { ...f, chip, palabra: 'X', hora: iso(-7), texto: 'Tumbes' } : f)) }, NADA).filter((f) => f.clase === 'alerta');
  const una = (filas) => filas.find((f) => f.id === 'tema-lluvia'), avisos = (filas) => filas.map((f) => f.id).filter((id) => id.startsWith('aviso-'));
  assert.deepEqual(avisos(con('r3')), ['aviso-Calor']);
  assert.deepEqual([una(con('r3')).chip[0], una(con('r3')).hora], ['r3', iso(-7)]);
  assert.deepEqual([una(con('r1')).chip, una(con('r1')).hora], [['r3', 'Rojo'], o.leido], 'el aviso dice más que la fila');
  assert.equal(una(con('sin_dato')).chip[0], 'r3', 'sin dato en la fila, el aviso no se pierde');
  assert.match(una(con('r3')).texto, /^Tumbes.*1 aviso oficial: Lima$/);
  const ventana = String(una(con('r3')).cuerpo());
  assert.ok(ventana.includes('Aviso de lluvias') && !ventana.includes('Aviso de calor') && ventana.includes('tb-tabla'));
  assert.deepEqual(avisos(con('r3', { externo: true })).sort(), ['aviso-Calor', 'aviso-Lluvias'], 'con datos de ejemplo no se juntan');
});

test('un aviso oficial sin nivel no se vuelve «Sin aviso» al unirse con su tema, ni baja el nivel que el tema ya dice', () => {
  const o = lee(feed([aviso('l', 'lluvias', 1, { severity: null })]), AHORA), v = vista({ oficiales: o });
  const con = (chip, palabra) => reune({ ...v, filas: v.filas.map((f) => (f.id === 'lluvia' ? { ...f, chip, palabra } : f)) }, NADA).find((f) => f.id === 'tema-lluvia');
  for (const [chip, palabra] of [['sin_dato', 'Sin dato'], ['atrasado', 'Atrasado'], ['r0', 'Sin aviso']]) assert.deepEqual(con(chip, palabra).chip, ['conteo', 'Sin nivel'], chip);
  assert.deepEqual(con('r2', 'Naranja').chip, ['r2', 'Naranja']);
  assert.match(con('sin_dato', 'Sin dato').texto, /1 aviso oficial/);
});

test('en «Alertas» va primero el resumen y después cada peligro, del nivel más alto al más bajo', () => {
  const v = vista({ oficiales: lee(feed([aviso('v', 'viento', 1), aviso('c', 'calor', 3)]), AHORA) });
  const [todos, ...resto] = reune(v, NADA).filter((f) => f.clase === 'alerta' && !f.id.startsWith('noaa')), n = resto.map((f) => (/^r\d$/.test(f.chip[0]) ? Number(f.chip[0][1]) : -1));
  assert.equal(todos.id, 'oficiales');
  assert.deepEqual(n, [...n].sort((a, b) => b - a));
});

test('cada lista de hechos sueltos tiene el nombre del conjunto: ninguno sale con el texto de uno solo', () => {
  const familias = readFileSync(new URL('reciente.js', JS), 'utf8').match(/EVENTOS = new Set\(\[(.*?)\]\)/)[1].match(/[a-z-]+/g).filter((f) => f !== 'cortes-anunciados'); // esa es un conteo
  assert.ok(familias.includes('luz-otro'));
  const externo = ejemplo('externo'), uno = externo.indicadores.find((i) => i.estado !== 'atrasado' && !i.nivel) || externo.indicadores[0];
  externo.indicadores = familias.map((f) => ({ ...uno, id: `${f}:1`, dimension: 'transporte', nombre: 'Jr. Uno, cuadra 2', nivel: null }));
  const filas = reune(vista({ externo }), NADA);
  for (const f of familias) assert.notEqual(filas.find((x) => x.id === `familia-${f}`).titulo, 'Jr. Uno, cuadra 2', f);
});

// --- La red de medición --------------------------------------------------------------------------------------------

// Recorte de lo que publicó data-estaciones el 29-12-2026; test_tablero_red_de_medicion.py lo compara con su esquema.
const estaciones = (n) => JSON.parse(readFileSync(new URL(`../fixtures/estaciones/sitio-${n}.json`, import.meta.url), 'utf8'));
const deEstaciones = (id, doc) => reune(vista(), { ...NADA, [id]: doc }).find((f) => f.id === id);

test('un pluviómetro que marca cero es una duda: la fila cuenta también los que no se pueden juzgar', () => {
  const doc = { ...estaciones('pluviometros'), generadoEn: iso(-20) }, f = deEstaciones('pluviometros', doc), dice = String(f.cuerpo());
  assert.equal(f.texto, '3 con cero dudoso y 2 en observación, de 11. De 3 no se puede saber');
  assert.deepEqual([f.clase, f.chip], ['desempeno', ['conteo', 'Conteo']]);
  for (const e of doc.estaciones) assert.equal(dice.includes(e.texto), ['cero_dudoso', 'en_observacion'].includes(e.estado), e.nombre);
  assert.match(dice, /sin días de lluvia/);
  assert.doesNotMatch(f.titulo + f.texto + dice, /malogrado|averiado|>NN/);
});

test('la revisión de pluviómetros con más de dos días se marca atrasada', () => {
  const chip = (horas) => deEstaciones('pluviometros', { ...estaciones('pluviometros'), generadoEn: iso(horas) }).chip[1];
  assert.deepEqual([chip(-47), chip(-49)], ['Conteo', 'Atrasado']);
});

test('los ríos desbordados bajo el rojo son historia, con el rojo oficial y la fuente al lado, y «no se halló» no es «ninguno»', () => {
  const doc = estaciones('desbordes'), f = deEstaciones('desbordes', doc), dice = String(f.cuerpo());
  assert.match(f.texto, /^2 de 5 estaciones revisadas\. En 2 no se halló un desborde confirmado$/);
  assert.deepEqual([f.clase, f.chip], ['riesgo', ['conteo', 'Historia']], 'nunca un nivel de aviso');
  assert.match(dice, /1\.?249 m³\/s/);
  assert.match(dice, /1\.?600 m³\/s/);
  assert.ok(dice.includes(doc.aviso) && doc.fuentes.every((x) => dice.includes(x.slice(0, 20))));
  const con = (salida) => String(deEstaciones('desbordes', { ...doc, estaciones: doc.estaciones.map((e) => ({ ...e, casos: e.casos.map((c) => ({ ...c, salida })) })) }).cuerpo());
  assert.match(con('antes'), /Ya se había desbordado cuando se midieron 116 m³/);
  assert.match(con('con_menos'), /con menos agua, cuando se midieron 116 m³/);
  assert.match(con('despues'), /Se desbordó después de medirse 116 m³/);
  assert.match(con(null), /Hubo desborde en la crecida en que se midieron 116 m³/);
  assert.doesNotMatch(con('antes'), /<b>Se desbordó con/, 'no es el caudal con que empezó a salir');
  const conPropuesta = doc.estaciones.filter((e) => e.lectura === 'bajo_el_rojo' && e.propuesta);
  assert.ok(conPropuesta.length && dice.split('Nivel de aviso sugerido por este observatorio, no oficial').length === conPropuesta.length + 1);
  const callada = { ...doc, estaciones: doc.estaciones.map((e) => ({ ...e, propuesta: null })) };
  assert.doesNotMatch(String(deEstaciones('desbordes', callada).cuerpo()), /Propuesta/);
  assert.doesNotMatch(f.titulo + f.texto, /ropuesta/, 'la propuesta no sale de la ventana');
  assert.doesNotMatch(dice, /Charcani/, 'sin rojo publicado no hay con qué comparar');
});

test('con la cifra de un periodo, «en 30 días» deja el nombre y pasa a lo último', () => {
  const externo = ejemplo('externo'), [base] = externo.indicadores;
  const hoy = '2027-01-04', periodos = { semana: { valor: 7, desde: '2026-12-29', hasta: hoy }, temporada: { valor: 17, desde: '2026-11-01', hasta: hoy } };
  const ayuda = { ...base, id: 'ayuda-alimentos:PE', ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, datosHasta: '2027-01-04T11:00:00Z', dimension: 'alimentos', nombre: 'Lugares con alimentos, entregados o anunciados en 30 días', unidad: 'lugares', valor: 16, denominador: null, nivel: null, estado: 'vigente', motivo: null, anterior: null, periodos };
  const v = vista({ externo: { ...externo, indicadores: [...externo.indicadores, ayuda] } });
  const de = (periodo) => reune({ ...v, periodo }, NADA).find((f) => f.id === 'familia-ayuda-alimentos');
  assert.deepEqual([de('semana').titulo, de('semana').texto], ['Lugares con alimentos, entregados o anunciados', '7 lugares distintos, 29 dic–4 ene. Lo último, en 30 días: Perú: 16 lugares']);
  assert.match(de('temporada').texto, /^17 lugares distintos, 1 nov–4 ene\. /);
  for (const p of ['hoy', 'mes']) assert.deepEqual([de(p).titulo, de(p).texto], ['Lugares con alimentos, entregados o anunciados en 30 días', 'Perú: 16 lugares'], 'sin cifra del periodo no cambia nada');
});

test('del caudal, cada periodo dice el mayor y en qué estación, sin sumar estaciones; al abrirlo salen todas', () => {
  const externo = ejemplo('externo'), [base] = externo.indicadores, semana = (valor, mas = {}) => ({ semana: { valor, desde: '2026-12-29', hasta: '2027-01-04', ...mas } });
  const estacion = (codigo, nombre, valor, periodos) => ({ ...base, id: `caudal-maximo:${codigo}`, ambito: { nivel: 'estacion', codigo, nombre }, datosHasta: '2027-01-04T12:00:00Z', dimension: 'rios', nombre: 'Caudal del río, máximo en 24 horas', unidad: 'm3/s', valor, denominador: null, nivel: null, anterior: null, estado: 'vigente', motivo: null, periodos });
  const suyas = [estacion('A', 'Río Macará', 300, semana(900)), estacion('B', 'Río Chira, Sullana', 2350, semana(4200, { minimo: true, nota: 'faltan 2 días' })), estacion('C', 'Río Quiroz', 80, undefined)];
  const v = vista({ externo: { ...externo, indicadores: [...externo.indicadores, ...suyas] } }), de = (periodo) => reune({ ...v, periodo }, NADA).find((f) => f.id === 'familia-caudal-maximo');
  assert.match(de('semana').texto, /^el mayor, Río Chira, Sullana: al menos 4200 m³\/s, 29 dic–4 ene; faltan 2 días\. Lo último: /);
  const lista = String(de('semana').cuerpo()).split('</ul>')[0].replace(/<[^>]*>/g, '|');
  assert.match(lista, /Río Chira, Sullana\|: al menos 4200 m³\/s.*Río Macará\|: 900 m³\/s/);
  assert.doesNotMatch(lista, /Quiroz|5100/);
  for (const p of ['hoy', 'mes']) assert.doesNotMatch(de(p).texto + String(de(p).cuerpo()), /el mayor/i, 'sin cifra del periodo no se da la de otro');
});
