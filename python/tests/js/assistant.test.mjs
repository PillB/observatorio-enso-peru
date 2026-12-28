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
