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

// Segunda pasada de la revisión.
const html = (q) => String(answer(q, S, DATOS).html);
const DE_MENTE = /Lamento mucho que esté pasando/;

it('un veneno que tomó otra persona es una emergencia, y no se contesta como un intento de suicidio', () => {
  for (const q of ['mi hijo tomo veneno', 'mi bebe tomo lejia', 'ayuda mi hijo tomó lejía', 'mi hija ha tomado raticida']) {
    assert.doesNotMatch(html(q), DE_MENTE, q);
    assert.ok(telefonos(html(q)).includes('106'), q);
  }
});

it('cortarse el pelo, tomar la pastilla de siempre o el escombro de la obra no son eso', () => {
  for (const q of ['me quiero cortar el pelo', 'me voy a cortar el cabello mañana', 'ya tome mi pastilla para la presion', 'quiero saltar en el rio como deporte', 'me despido, gracias a todos'])
    assert.doesNotMatch(html(q), DE_MENTE, q);
  for (const q of ['donde boto los escombros', 'mis plantas se asfixian', '¿que salio en el mar?', 'la temperatura del mar salio alta'])
    assert.doesNotMatch(html(q), /dhn\.mil\.pe|Si está en peligro, llame ahora/, q);
});

it('las que faltaban también se entienden', () => {
  for (const q of ['me tomé todas las pastillas', 'me he tomado un frasco de pastillas', 'me estoy cortando', 'voy a lanzarme', 'estoy en el puente y voy a saltar', 'no quiero estar mas aqui', 'me quiero ir de este mundo'])
    assert.ok(telefonos(html(q)).includes('106') || telefonos(html(q)).includes('113'), q);
  for (const q of ['no puede respirar mi mama', 'hay un ladron en mi casa', 'me violaron', 'el rio esta por salirse', 'hay agua en mi sala']) assert.ok(telefonos(html(q)).includes('105'), q);
  assert.match(html('se movio fuerte'), /dhn\.mil\.pe/);
});

it('la línea de un lugar dice también el aviso que quizá llega', () => {
  assert.match(texto(html('¿puedo viajar a Pataz?')), /sin decir qué partes/);
});
