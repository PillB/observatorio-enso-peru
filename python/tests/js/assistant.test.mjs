// Asistente de datos (public/assets/js/assistant.js). Se corre con `node --test` (la lanza tests/test_alert_map.py).
// Las preguntas son las que hizo una persona en el sitio el 20 de diciembre de 2026 (informe de uso): «¿va a llover en
// piura esta semana?» recibía la perspectiva del ENFEN sin los avisos de Piura que el sitio tenía, y «¿Qué debo hacer
// si se inunda mi casa?» recibía «No encontré una respuesta».
import assert from 'node:assert/strict';
import { it } from 'node:test';

globalThis.document ??= { baseURI: 'https://observatorio.example/', addEventListener() {} };
const { answer, depIn } = await import('../../../public/assets/js/assistant.js');
const S = { pub: 'p', dash: { official: {}, series: {}, events: [], grd: { signals: [] } } };

it('reconoce el departamento como palabra entera, sin tildes', () => {
  const n = (s) => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  assert.equal(depIn(n('va a llover en piura esta semana')), '20');
  assert.equal(depIn(n('avisos en áncash')), '02');
  assert.equal(depIn(n('lluvias en san martín')), '22');
  assert.equal(depIn(n('hay alerta en el callao')), '07');
  assert.equal(depIn(n('el pacifico central')), ''); // «ica» dentro de «pacifico» no es Ica
  assert.equal(depIn(n('limarino')), '');
});

it('una pregunta por el tiempo de un lugar lleva a Mi zona de ese lugar', () => {
  const a = answer('¿va a llover en piura esta semana?', S);
  assert.match(a.html, /href="#\/zona\?area=20">Mi zona: Piura<\/a>/);
  assert.match(a.html, /no pronostica el tiempo/);
  assert.deepEqual(a.evidence, ['lugar:20']);
  // Sin un lugar sigue siendo la perspectiva oficial.
  assert.match(answer('¿va a llover este verano?', S).html, /no hace pronósticos propios/);
});

it('una emergencia recibe los teléfonos nacionales (gob.pe/547) y nunca «no encontré»', () => {
  for (const q of ['¿Qué debo hacer si se inunda mi casa?', '¿debo evacuar?', 'se cayó un huaico en mi calle', 'auxilio']) {
    const h = answer(q, S).html;
    assert.match(h, /href="tel:115">115<\/a><\/strong> <span>Defensa Civil/, q);
    assert.match(h, /href="tel:116">116<\/a><\/strong> <span>Bomberos/, q);
    assert.doesNotMatch(h, /No encontré/, q);
  }
});

// Las 48 preguntas comunes que se probaron el 25-12-2026 contra la publicación de ese día: 27 no tenían respuesta.
const HOY = { ...S, dash: { ...S.dash, generatedAt: '2026-12-25T03:29:16Z',
  official: { enfen: { status: 'Alerta de El Niño costero', number: '22-2026', issued: '2026-12-17' }, noaa: { statusEs: 'Aviso de El Niño', status: 'El Niño Advisory', issued: '2026-12-10' } },
  events: [
    { phase: 'warm', start: '1982-07', end: '1983-11', peak: 3.2, magnitude: 'extraordinaria' }, { phase: 'warm', start: '1997-03', end: '1998-09', peak: 3.5, magnitude: 'extraordinaria' },
    { phase: 'cold', start: '2007-04', end: '2007-12', peak: -1.6, magnitude: 'fuerte' }, { phase: 'warm', start: '2015-04', end: '2016-07', peak: 2.1, magnitude: 'fuerte' },
    { phase: 'warm', start: '2023-02', end: '2024-01', peak: 2.6, magnitude: 'fuerte' }] } };
const plano = (q) => answer(q, HOY).html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');

it('cómo está El Niño, dicho de cualquier forma, responde con lo que declararon ENFEN y NOAA', () => {
  for (const q of ['¿Cómo está El Niño hoy?', '¿Cómo va El Niño?', '¿Qué pasa con El Niño?', '¿Ya llegó El Niño?', '¿El Niño sigue activo?', '¿El Niño está activo?', '¿Qué tan fuerte es El Niño?', '¿Hay La Niña?']) {
    assert.match(plano(q), /Estado de ENFEN: Alerta de El Niño costero .* Estado de NOAA: Aviso de El Niño/, q);
  }
});

it('lo que aún no pasó no se contesta con el estado de hoy, sino con las perspectivas oficiales', () => {
  for (const q of ['¿Cuándo termina El Niño?', '¿Será fuerte El Niño?', '¿Cuánto dura El Niño?', '¿Va a seguir El Niño?', '¿Viene El Niño?']) assert.match(plano(q), /no hace pronósticos propios/, q);
});

it('«¿cuál fue el peor?» da los tres más intensos, del mayor al menor, sin los fríos', () => {
  const h = plano('¿Cuál fue el peor Niño?');
  const orden = ['marzo 1997', 'julio 1982', 'febrero 2023'].map((m) => h.indexOf(m));
  assert.ok(orden[0] > 0 && orden[0] < orden[1] && orden[1] < orden[2], h);
  assert.doesNotMatch(h, /2007|2015/);
  assert.match(h, /no cuánto daño hubo/);
});

it('un sismo o un tsunami mandan a quien los informa, con la hora de la última lectura', () => {
  for (const q of ['¿Hay tsunami?', '¿hubo un temblor?', 'maremoto en Paita', '¿Hay sismo hoy en Lima?']) {
    const h = answer(q, HOY).html;
    assert.match(h, /dhn\.mil\.pe/, q);
    assert.match(h, /ultimosismo\.igp\.gob\.pe/, q);
    assert.match(plano(q), /por última vez el 24 de diciembre de 2026 a las 10:29/, q);
  }
});

it('una emergencia va antes que todo lo demás, también con un lugar o un sismo en la frase', () => {
  for (const q of ['ayuda', 'socorro', 'Mi casa se inundó en Piura', '¿debo evacuar por el tsunami?', '¿qué hago si hay un sismo?', '¿Hay alerta roja?']) assert.match(answer(q, HOY).html, /href="tel:116"/, q);
});

it('los avisos sin un lugar llevan al mapa de alertas, al Boletín y a Mi zona', () => {
  for (const q of ['¿Qué avisos hay hoy?', '¿Hay oleaje anómalo?']) {
    const h = answer(q, HOY).html;
    for (const r of ['noticias', 'boletin', 'zona']) assert.match(h, new RegExp(`href="#/${r}"`), q);
  }
});

it('lo que no entiende no termina ahí: ofrece dónde seguir', () => {
  const h = answer('¿cuánto cuesta el pasaje?', HOY).html;
  assert.match(h, /No encontré/);
  assert.match(h, /href="#\/zona"/);
  assert.match(h, /href="#\/noticias"/);
});

// Sintético. Casos que las mutaciones del 29-12 cambiaban sin que ninguna prueba se enterara.
const con = (dash = {}) => ({ pub: 'p', dash: { official: {}, series: {}, events: [], grd: { signals: [] }, ...dash } });
const leer = (q, S, datos) => String(answer(q, S, datos).html).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
const evento = (start, end, mas = {}) => ({ name: `Evento ${start.slice(0, 4)}`, phase: 'warm', start, end, peak: 2, magnitude: 'fuerte', months: 10, ...mas });

it('lo que no está en la publicación se dice, y no rompe la respuesta', () => {
  assert.match(leer('¿cómo están los alisios?', con()), /No sabemos: ese dato no está en esta publicación/);
  assert.match(leer('señal grd', con()), /No sabemos: la señal del equipo GRD no está/);
  assert.match(leer('¿hay el niño?', { pub: 'p', dash: { series: {}, events: [], grd: { signals: [] } } }), /No sabemos cómo está hoy/);
});

it('un viento apenas más fuerte que lo normal no sale como más débil', () => {
  const alisios = (value) => leer('¿cómo están los alisios?', con({ series: { cpac850_anom: { label: 'Alisios', frequency: 'mensual', description: 'd', periodKind: 'month', units: 'm/s', latest: { period: '2026-11', value } } } }));
  assert.match(alisios(0.5), /más fuertes que lo normal/);
  assert.match(alisios(-0.5), /más débiles que lo normal/);
});

it('las probabilidades vencidas no se dan, y sin la fecha de frescura no fallan', () => {
  const informe = { number: '22', probabilities: [{ region: 'nino12', months: ['2027-03'], categories: { neutro: [50] } }] };
  const prob = (stale) => leer('¿qué probabilidad hay de el niño en marzo?', con({ official: { enfen: { status: 'x', stale, informe } } }));
  assert.match(prob(false), /marzo 2027: ni El Niño ni La Niña, 50 %/i);
  assert.match(prob(true), /ya vencieron/);
});

it('un año posterior al último ICEN no se contesta como pasado, y uno de antes trae lo documentado de su evento', () => {
  assert.match(leer('¿qué pasó en 1997?', con({ events: [evento('1996-01', '1996-05')] })), /no hace pronósticos propios/);
  assert.match(leer('¿qué pasó en 1997?', con({ events: [evento('1997-03', '1998-09')] })), /actividad pesquera cayó/);
  assert.doesNotMatch(leer('¿qué pasó en 2016?', con({ events: [evento('2015-04', '2016-07'), evento('2017-01', '2017-05')] })), /El Niño Costero 2017/);
});

it('«¿cuál fue el último?» responde aunque no haya uno en curso, o solo ese', () => {
  assert.match(leer('¿cuál fue el último niño?', con({ events: [evento('2023-02', '2024-01')] })), /febrero 2023/);
  assert.match(leer('¿cuál fue el último niño?', con({ events: [evento('2026-02', '2026-11', { ongoing: true })] })), /en curso/);
});

it('«el niño del 50» es 1950', () => {
  assert.match(leer('el niño del 50', con({ events: [evento('1950-01', '1950-06')] })), /enero 1950/);
});

it('dos años traen lo documentado de los dos', () => {
  const h = leer('¿qué pasó en 1997 y 2017?', con({ events: [evento('1997-03', '1998-09'), evento('2017-01', '2017-05')] }));
  assert.match(h, /actividad pesquera cayó/);
  assert.match(h, /El Niño Costero 2017: 169 fallecidos/);
});

it('el último año con ICEN sale de la serie cuando la hay', () => {
  const series = { icen: { latest: { period: '1996-05' } } };
  assert.match(leer('¿qué pasó en 1997?', con({ series, events: [evento('1997-03', '1998-09')] })), /no hace pronósticos propios/);
});

it('la perspectiva no repite la oración del resumen, ni toma la del Pacífico central por la de la costa', () => {
  const outlook = [{ region: 'nino34', phase: 'calida', magnitude: 'fuerte', until: '2027-03', quote: 'El mar seguirá cálido. Sigue la alerta.' }];
  const h = leer('¿cuánto va a durar el niño?', con({ official: { enfen: { status: 'Alerta', number: '1', issued: '2026-12-01', summary: 'El mar seguirá cálido. Habrá lluvias.', outlook } } }));
  assert.equal(h.match(/El mar seguirá cálido/g).length, 1);
  assert.match(h, /Sigue la alerta/);
  assert.doesNotMatch(h, /El Niño Costero siga con magnitud/);
});

it('el estado de hoy trae el ICEN oficial, y un trimestre se escribe como trimestre', () => {
  const s = (periodKind, period) => ({ label: 'ICEN', frequency: 'mensual', description: 'd', periodKind, units: '°C', latest: { period, value: 1.2 } });
  assert.match(leer('¿cómo está el niño?', con({ series: { icen: s('month', '2026-11') } })), /ICEN:.*noviembre 2026/);
  assert.match(leer('dame el oni', con({ series: { oni: { ...s('season', '2026-10'), label: 'ONI' } } })), /Válido para [A-Z]{3} 2026/);
});
