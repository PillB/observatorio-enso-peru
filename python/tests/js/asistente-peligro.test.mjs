// Lo que halló la revisión del 29-12: con una lectura vieja se negaban avisos, y varias frases de peligro no se entendían.
import assert from 'node:assert/strict';
import { it } from 'node:test';

import { answer, DATOS, S, texto, telefonos } from './asistente-clases.mjs';

const leer = (q, datos = DATOS) => texto(String(answer(q, S, datos).html));
const VIEJA = { ...DATOS, now: DATOS.now + 40 * 86400000 };

it('con una lectura vieja no se dice que ningún aviso toca el lugar', () => {
  for (const q of ['alertas en Tacna', '¿Puedo viajar a Piura?', '¿Es seguro ir a Piura?']) {
    const h = leer(q, VIEJA);
    assert.doesNotMatch(h, /Ninguna fuente oficial tiene un aviso/, q);
    assert.match(h, /Puede faltar alguno/, q);
  }
});

it('sin la lista de lugares, «¿qué departamentos están en rojo?» sigue diciendo los avisos', () => {
  const h = leer('¿qué departamentos están en rojo?', { ...DATOS, nombres: null });
  assert.doesNotMatch(h, /No se pudo leer la lista de distritos/);
  assert.match(h, /rojo/i);
});

it('quien cuenta que se está haciendo daño recibe la línea de salud mental y el 106', () => {
  for (const q of ['me corté las venas', 'me he cortado las venas', 'me quiero cortar', 'ya tomé las pastillas', 'tomé raticida', 'ya no quiero estar vivo',
    'quiero saltar del puente', 'voy a saltar del puente', 'quisiera no haber nacido', 'todos estarían mejor si yo no estuviera', 'hoy me despido de todos']) {
    const t = telefonos(String(answer(q, S, DATOS).html));
    for (const n of ['113', '106']) assert.ok(t.includes(n), `«${q}» sin el ${n}`);
  }
});

it('una emergencia dicha así recibe los teléfonos de emergencia', () => {
  for (const q of ['se ahoga mi hijo', 'me estoy asfixiando', 'estoy debajo de los escombros', 'quedamos enterrados', 'entraron a robar', 'se me está yendo mi abuelo',
    'llueve dentro de mi casa', 'está lloviendo muy fuerte en mi casa']) {
    const h = String(answer(q, S, DATOS).html), t = telefonos(h);
    for (const n of ['115', '106', '105']) assert.ok(t.includes(n), `«${q}» sin el ${n}`);
    assert.ok(texto(h).search(/\b115\b/) < 120, `«${q}»: los teléfonos no van primero`);
  }
});

it('lo que se siente de un sismo o se ve del mar manda a quien lo informa', () => {
  for (const q of ['tiembla', 'tiembla fuerte', 'remeció horrible', 'el mar se salió', 'el mar se está saliendo', 'el mar se metió', 'ola gigante']) {
    assert.match(String(answer(q, S, DATOS).html), /dhn\.mil\.pe/, q);
  }
});
