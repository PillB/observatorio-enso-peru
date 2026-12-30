import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { estadoFuentes } from '../../../public/assets/js/tablero/fuentes.js';
import { afuera, alertasRojas, sinRojos } from '../../../public/assets/js/tablero/modelo1.js';
import { detalleDimension } from '../../../public/assets/js/tablero/pantalla1.js';
import { pagina } from '../../../public/assets/js/tablero/publico/temas.js';
import { sutranDe } from '../../../public/assets/js/tablero/sutran.js';

// Tres alertas de la entrega del 29 de diciembre de 2026, 23:40, y un tramo del MTC del mismo distrito.
const CORTE = '2026-12-30T04:40:20Z', AHORA = Date.parse('2026-12-30T06:00:00Z'), H = 3600e3;
const base = { dimension: 'transporte', denominador: null, valor: null, nivel: null, estado: 'vigente', motivo: null, anterior: null };
const lugar = (codigo, nombre) => ({ nivel: 'distrito', codigo, nombre });
const alerta = (id, donde, ...lineas) => ({ ...base, id: `via-sutran:${id}`, fuente: 'sutran-alertas', unidad: 'alerta', ambito: donde, datosHasta: CORTE, nombre: lineas.join('\n'), enlace: `https://alertasviales.sutran.gob.pe/alerta/${id}` });
const OCONA = alerta('SIGEA-251226-01', lugar('040206', 'Ocoña (Arequipa)'), 'interrumpido', 'PE-1S, km 763 a 771', 'movimiento en masa', '2026-12-25');
const PARINAS = alerta('SIGEA-291226-02', lugar('200701', 'Pariñas (Piura)'), 'interrumpido', 'PE-1N, km 1097+530', 'Fenómeno El Niño', '2026-12-29');
const SECHURA = alerta('SIGEA-291226-10', lugar('200801', 'Sechura (Piura)'), 'restringido', 'PE-04, km 36', 'mejoramiento de la vía', 'sin fecha');
const HUECO = { ...OCONA, id: 'sutran-alertas:PE', nombre: 'Alertas de vías interrumpidas y restringidas', estado: 'sin_dato', motivo: 'no llegó', datosHasta: null };
const MTC = [{ ...base, id: 'vias:PE', fuente: 'mtc-vias', nombre: 'Vías nacionales interrumpidas', unidad: 'tramos afectados', ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, valor: 1, denominador: 124, datosHasta: '2026-12-29T17:00:00Z', enlace: 'https://x.pe/r' },
  { ...base, id: 'tramo:1', fuente: 'mtc-tramos', unidad: 'tramo', ambito: lugar('040206', 'Ocoña (Arequipa)'), datosHasta: '2026-12-26T05:00:00Z', enlace: null, nombre: 'Panamericana Sur, km 764+000 a 764+100, cerrada por erosión de plataforma. Tramo: Atico - Ocoña' }];
const fuente = (id, mas = {}) => ({ id, clase: 'reporte', institucion: 'MTC', producto: id, url: 'https://x.pe/', maxAtrasoHoras: 9600, estado: 'ok', datosHasta: '2026-12-29T17:00:00Z', detalle: null, ...mas });
const SUTRAN = fuente('sutran-alertas', { institucion: 'SUTRAN, alertas viales', url: 'https://alertasviales.sutran.gob.pe/', maxAtrasoHoras: 24, datosHasta: CORTE, detalle: 'Un programa del equipo la leyó de una página que rechaza a los programas' });
const docs = (indicadores, sutran = SUTRAN) => ({ interno: null, prospectiva: null, externo: { generadoEn: CORTE, fuentes: [fuente('mtc-vias'), fuente('mtc-tramos'), sutran], indicadores } });
const TODAS = [...MTC, SECHURA, OCONA, PARINAS];
const fila = (d, ahora = AHORA) => afuera(d, ahora).find((f) => f.id === 'transporte');
const PAIS = { width: 800, height: 1200, departments: [{ code: '04', d: 'M0 0', label: [1, 1] }, { code: '20', d: 'M0 0', label: [2, 2] }], points: { '040206': [300, 900], '200701': [50, 200] } };
const detalle = (d, pestana = 'resumen', ahora = AHORA) => String(detalleDimension(fila(d, ahora), ahora, { pestana, geo: { pais: PAIS } }));

test('de cada alerta se leen el estado, la vía, la causa, el lugar y el día; las interrumpidas van antes', () => {
  const s = sutranDe(docs([...TODAS, HUECO]), AHORA);
  assert.deepEqual(s.alertas.map((x) => [x.rango, x.via, x.causa, x.lugar, x.desde]), [
    [3, 'PE-1N, km 1097+530', 'Fenómeno El Niño', 'Pariñas (Piura)', '2026-12-29'], [3, 'PE-1S, km 763 a 771', 'movimiento en masa', 'Ocoña (Arequipa)', '2026-12-25'],
    [2, 'PE-04, km 36', 'mejoramiento de la vía', 'Sechura (Piura)', null]]);
  assert.equal(s.alertas[1].enlace, 'https://alertasviales.sutran.gob.pe/alerta/SIGEA-251226-01');
  assert.equal(sutranDe(docs(MTC, { ...SUTRAN, datosHasta: null }), AHORA), null, 'antes de la primera entrega');
  assert.equal(sutranDe({ externo: null }, AHORA), null);
});

test('no cambia la cifra, el color ni los huecos de «Transporte»: el mismo cierre no se cuenta dos veces', () => {
  const sin = { ...fila(docs(MTC)), sutran: null };
  for (const d of [docs(TODAS), docs([...MTC, HUECO])]) assert.deepEqual({ ...fila(d), sutran: null }, sin);
  assert.deepEqual(estadoFuentes(docs(TODAS).externo, AHORA).find((f) => f.id === 'sutran-alertas').afecta, []);
});

test('en el resumen va aparte, con su corte, cómo se leyó, y que no se suma', () => {
  const t = detalle(docs(TODAS)), suya = t.slice(t.indexOf('Alertas de la SUTRAN'));
  for (const trozo of ['2 interrumpidas · 1 restringida<', 'Corte: ayer 23:40', 'rechaza a los programas', 'No se suman a los tramos del MTC', 'Ver 1 restringida<', '25 dic']) assert.ok(suya.includes(trozo), `${trozo}\n${suya}`);
});

test('en el mapa lleva un rombo por distrito, también donde el MTC ya tiene su punto, y su leyenda', () => {
  const t = detalle(docs(TODAS), 'mapa');
  assert.ok(t.includes('M300 889l11 11') && t.includes('M50 189l11 11') && t.includes('SUTRAN: Ocoña (Arequipa), 1 interrumpida'), t);
  assert.ok(t.includes('<circle') && t.includes('Alertas de la SUTRAN: <svg') && t.includes('Ver las alertas de la SUTRAN: 2 interrumpidas'));
  const sin = detalle(docs(MTC), 'mapa');
  assert.ok(!sin.includes('class="tb-rombo') && !sin.includes('Alertas de la SUTRAN'));
});

test('el mapa dice a quien no lo ve qué vías son de la SUTRAN, y restringida no se distingue solo por el color', () => {
  assert.ok(detalle(docs(TODAS), 'mapa').includes('según el MTC en Ocoña. Vías interrumpidas según la SUTRAN en Pariñas (Piura), Ocoña (Arequipa). Vías restringidas según la SUTRAN en Sechura (Piura)"'));
  assert.match(readFileSync(new URL('../../../public/assets/css/tablero.css', import.meta.url), 'utf8'), /tb-rombo-2 \{[^}]*stroke-dasharray/);
});

test('una entrega que no se pudo leer lo dice en el resumen, en el mapa y en la cinta; antes de la primera no dice nada', () => {
  const rota = docs([...MTC, HUECO], { ...SUTRAN, estado: 'error', datosHasta: null, detalle: 'la tabla y su corte no cuentan lo mismo' });
  const t = detalle(rota);
  assert.ok(t.includes('Alertas de la SUTRAN: sin dato') && t.includes('la tabla y su corte no cuentan lo mismo') && t.includes('No quiere decir que las vías estén libres'));
  assert.ok(detalle(rota, 'mapa').includes('Alertas de la SUTRAN: sin dato'));
  const falta = (d, ahora = AHORA) => sinRojos(afuera(d, ahora), d.externo, ahora).falta ?? [];
  const titulo = fila(docs(MTC)).titulo, sin = docs(MTC, { ...SUTRAN, datosHasta: null });
  assert.ok(falta(rota).includes(titulo) && falta(docs(TODAS), Date.parse(CORTE) + 24 * H + 1).includes(titulo));
  assert.ok(!falta(sin).includes(titulo) && !falta(docs(TODAS)).includes(titulo) && !detalle(sin).includes('Alertas de la SUTRAN'));
});

test('con el robot detenido el atraso se dice igual, también junto al mapa', () => {
  for (const pestana of ['resumen', 'mapa']) {
    const t = (h) => detalle(docs(TODAS), pestana, Date.parse(CORTE) + h * H + 1);
    assert.ok(t(24).includes('Lista atrasada, tomada hace 24 h') && !t(23).includes('Lista atrasada'), pestana);
  }
  assert.ok(detalle(docs(TODAS), 'mapa', Date.parse(CORTE) + 25 * H).split('Lista atrasada').length > 2, 'en la leyenda y en la tabla plegada');
});

test('sale aunque no haya llegado el reporte del MTC', () => {
  assert.ok(detalle(docs([OCONA, PARINAS])).includes('Alertas de la SUTRAN'));
});

test('en la cinta va una sola línea, aparte de la del MTC, y solo con una entrega de menos de un día', () => {
  const suyas = (l, ahora = AHORA) => alertasRojas(afuera(docs(l), ahora)).filter((a) => a.emisor === 'SUTRAN');
  assert.deepEqual(suyas(TODAS), [{ tema: 'transporte', titulo: fila(docs(MTC)).titulo, tipoOrigen: 'propio', emisor: 'SUTRAN', texto: '2 alertas de vía interrumpida: Arequipa 1, Piura 1', hora: CORTE }]);
  assert.deepEqual(suyas([...MTC, SECHURA]), []);
  assert.deepEqual(suyas(TODAS, Date.parse(CORTE) + 24 * H + 1), []);
});

test('con el robot detenido la entrega también vence: a los tres días no se lista ninguna', () => {
  const tarde = detalle(docs(TODAS), 'resumen', Date.parse(CORTE) + 72 * H + 1);
  assert.ok(tarde.includes('Sus alertas ya no se listan') && !tarde.includes('SIGEA-251226-01'));
  assert.ok(detalle(docs(TODAS), 'resumen', Date.parse(CORTE) + 72 * H).includes('SIGEA-251226-01'));
  const mapa = (h) => detalle(docs(TODAS), 'mapa', Date.parse(CORTE) + h * H + 1);
  assert.ok(mapa(72).includes('Alertas de la SUTRAN: sin dato vigente, la última lista es de hace') && !mapa(72).includes('class="tb-rombo') && !mapa(71).includes('sin dato vigente'));
});

test('el texto que escribe el robot es el que se lee aquí', () => {
  const py = readFileSync(new URL('../../enso/tablero/ext_sutran.py', import.meta.url), 'utf8');
  assert.ok(py.includes(`f"{f['estado']}\\n{via}\\n{f['causa']}\\n{f['fecha_evento'] or 'sin fecha'}"`) && py.includes('HORAS_AL_DIA, HORAS_LISTA = 24, 72'));
});

test('en la página pública una entrega mal hecha es falla del equipo, no de la SUTRAN; la del MTC sigue siendo suya', () => {
  const rota = docs(MTC, { ...SUTRAN, estado: 'error', datosHasta: null, detalle: 'no cuadra' });
  const suya = String(pagina('vias', rota.externo, AHORA));
  assert.ok(suya.includes('No se pudo leer la entrega del equipo') && !suya.includes('No respondió'));
  const mtc = { ...docs(MTC).externo, fuentes: [fuente('mtc-vias', { estado: 'error' })] };
  assert.ok(String(pagina('vias', mtc, AHORA)).includes('No respondió'));
});

test('con la SUTRAN debajo el titular dice que su cifra es del MTC, también con cero cierres', () => {
  const sinCierres = [{ ...MTC[0], valor: 0 }, { ...MTC[1], id: 'via-limitada:1', nombre: MTC[1].nombre.replace('cerrada por', 'paso restringido por') }];
  for (const pestana of ['resumen', 'mapa']) {
    assert.match(detalle(docs([...sinCierres, OCONA]), pestana), /<strong>Ningún tramo cerrado[^<]* en las vías nacionales, según el MTC<\/strong>/, pestana);
    assert.match(detalle(docs(sinCierres, { ...SUTRAN, datosHasta: null }), pestana), /<strong>Ningún tramo cerrado[^<]* en las vías nacionales<\/strong>/, pestana);
  }
});

test('un departamento sin cierres del MTC no sale «sin alertas» si la SUTRAN las tiene', () => {
  const cero = { ...MTC[0], id: 'vias:04', valor: 0, ambito: { nivel: 'departamento', codigo: '04', nombre: 'Arequipa' } };
  for (const l of [[cero, OCONA], [...MTC, cero, OCONA]]) {
    const t = detalle(docs(l));
    assert.ok(t.includes('1 lugar sin vías cerradas según el MTC<') && !/sin vías cerradas ni alertas|Ningún lugar con alertas/.test(t), t);
  }
  assert.ok(detalle(docs([...MTC, cero], { ...SUTRAN, datosHasta: null })).includes('sin vías cerradas ni alertas'));
});

test('en la página pública la SUTRAN no figura entre las fuentes hasta la primera entrega', () => {
  const fuentesDe = (sutran) => String(pagina('vias', docs(TODAS, sutran).externo, AHORA)).split('De cuándo son los datos')[1];
  assert.ok(fuentesDe(SUTRAN).includes('SUTRAN, alertas viales'));
  for (const estado of ['ok', 'sin_dato']) assert.ok(!fuentesDe({ ...SUTRAN, estado, datosHasta: null }).includes('SUTRAN'), estado);
});

test('el titular de la página pública dice que solo cuenta las vías del MTC cuando debajo están las de la SUTRAN', () => {
  const h2 = (l, sutran) => /<h2 class="te-dice">([^]*?)<\/h2>/.exec(String(pagina('vias', docs(l, sutran).externo, AHORA)))[1].replace(/<[^>]+>/g, '');
  assert.match(h2(TODAS), /Ocoña.*, según el MTC$/);
  assert.doesNotMatch(h2(MTC, { ...SUTRAN, datosHasta: null }), /según el MTC/);
  assert.doesNotMatch(h2([OCONA]), /según el MTC/, 'sin el reporte del MTC no se le atribuye nada');
});
