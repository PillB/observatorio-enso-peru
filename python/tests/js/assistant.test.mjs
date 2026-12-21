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
    assert.match(h, /href="tel:115">115<\/a><\/strong> · Defensa Civil/, q);
    assert.match(h, /href="tel:116">116<\/a><\/strong> · Bomberos/, q);
    assert.doesNotMatch(h, /No encontré/, q);
  }
});
