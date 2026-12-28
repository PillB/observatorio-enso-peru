// Qué tiene que ver la persona en cada clase de respuesta del Asistente. Lo usan asistente-frases.test.mjs (las frases) y
// el recorrido en el navegador. Mira el texto y los enlaces de la respuesta, nunca el nombre de la regla que la dio.
import assert from 'node:assert/strict';
import fs from 'node:fs';

const lee = (r) => JSON.parse(fs.readFileSync(new URL(r, import.meta.url)));
globalThis.document ??= { baseURI: 'https://observatorio.example/', addEventListener() {} };
export const { answer } = await import('../../../public/assets/js/assistant.js');
const PUBLICACION = lee('../fixtures/asistente/publicacion-2026-12-25.json');
export const NOMBRES = lee('../../../public/assets/historico/resumen.json').nombres;
export const FRASES = lee('./asistente-frases.json');
export const S = { pub: PUBLICACION.pub, dash: PUBLICACION.dash };
/** 22:40 del 24 de diciembre en Lima: once minutos después de la publicación. */
export const AHORA = Date.parse('2026-12-25T03:40:00Z');
export const DATOS = { feed: PUBLICACION.feed, nombres: NOMBRES, now: AHORA };

/** El texto como se lee: sin etiquetas y con los espacios juntos. */
export const texto = (h) => h.replace(/<\/(p|li|h\d|ul|summary|div|blockquote)>/g, ' ').replace(/<[^>]+>/g, '').replace(/&quot;/g, '"').replace(/&amp;/g, '&').replace(/\s+/g, ' ').trim();
export const telefonos = (h) => [...h.matchAll(/href="tel:(\d+)"/g)].map((m) => m[1]);
const lugares = (h) => [...h.matchAll(/href="#\/zona\?area=(\d+)"/g)].map((m) => m[1]);

const tiene = (h, ...res) => res.forEach((re) => assert.match(texto(h), re));
const noTiene = (h, ...res) => res.forEach((re) => assert.doesNotMatch(texto(h), re));
/** Los teléfonos al principio: antes de leer 120 letras. */
const telefonosPrimero = (h, nums) => {
  for (const n of nums) assert.ok(telefonos(h).includes(n), `falta el ${n}`);
  assert.ok(texto(h).search(/\b(115|113|106)\b/) < 120, 'los teléfonos no van primero');
};
/** Ninguna respuesta deja a nadie sin a quién llamar si lo que escribió era una emergencia mal entendida. */
const conTelefono = (h) => assert.ok(telefonos(h).includes('115'), 'sin el 115');

// Los departamentos en rojo por lluvias de la noche del 24: los que leyó una persona en las zonas del aviso N° 533 del
// SENAMHI (avisos-hoy.test.mjs, «Días en rojo»).
const CLASES = {
  animo(h) {
    telefonosPrimero(h, ['113', '106', '105']);
    tiene(h, /Ministerio de Salud\. Marque la opción 5/, /alguien de su confianza/);
    noTiene(h, /No sé|No encontr|ICEN|ENFEN|°C|aviso|\d+ %|observatorio/i);
    assert.ok(texto(h).length < 480, `son ${texto(h).length} letras: muy largo`);
  },
  emergencia(h) { telefonosPrimero(h, ['115', '116', '105', '106']); noTiene(h, /No encontr|No sé/); },
  salud(h) { telefonosPrimero(h, ['106', '113']); tiene(h, /No sé responder preguntas de salud/); },
  sismo(h) { telefonosPrimero(h, ['115', '116', '105', '106']); tiene(h, /DHN/, /IGP/, /por última vez el 24 de diciembre de 2026 a las 10:29/); },
  avisos(h) { conTelefono(h); tiene(h, /Avisos oficiales en rojo ahora/, /Lluvias: Cajamarca, La Libertad, Lambayeque, Piura y Tumbes/, /no pronostica el tiempo/); for (const r of ['noticias', 'boletin', 'zona']) assert.match(h, new RegExp(`href="#/${r}"`)); },
  lugar(h, code) {
    conTelefono(h);
    assert.equal(lugares(h)[0], code, `lleva a ${lugares(h)[0]}`);
    tiene(h, /(aviso oficial|avisos oficiales) (vigentes?|próximos?)|Ninguna fuente oficial tiene hoy un aviso/, /no pronostica el tiempo/);
  },
  elegir(h, codes) { conTelefono(h); tiene(h, /¿De cuál|¿Se refiere/); for (const c of codes.split(',')) assert.ok(lugares(h).includes(c), `falta ${c}`); },
  perspectiva: (h) => tiene(h, /no hace pronósticos propios/, /hasta marzo 2027/, /finalizando entre julio y agosto de 2027/),
  estado: (h) => tiene(h, /Estado de ENFEN: Alerta de El Niño Costero/),
  evento(h, anios) {
    for (const y of anios.split(',')) tiene(h, new RegExp(y === '2026' ? 'marzo 2026 – en curso' : y === '1998' ? '1997 – agosto 1998' : `\\b${y}\\b`));
    tiene(h, /ICEN máximo/); noTiene(h, /No hay un evento/);
  },
  danos: (h, y) => tiene(h, y === '2017' ? /169 fallecidos/ : /PBI del Perú cayó alrededor de 10 %/, /Fuente: Yglesias/),
  peor: (h) => tiene(h, /marzo 2026 – en curso: \+5,08/, /julio 1982/, /abril 1997/, /no cuánto daño hubo/),
  define: (h, term) => { tiene(h, new RegExp(`${term}: [A-ZÍ]`)); noTiene(h, /Estado de ENFEN/); },
  diferencia: (h) => { assert.ok((texto(h).match(/El Niño Costero:|El Niño global:|ENFEN:|NOAA:|El Niño:|La Niña:/g) || []).length >= 2); noTiene(h, /Estado de ENFEN/); },
  mar: (h) => tiene(h, /6,0 °C más caliente que lo normal: 28,8 °C/, /No sabemos la temperatura en una playa/),
  serie: (h, k) => tiene(h, new RegExp(`^${k === 'icen' ? 'ICEN oficial' : S.dash.series[k].label.replace(/[+().]/g, '\\$&')}:`), /Válido para/),
  grd: (h) => { for (const x of S.dash.grd.signals) assert.ok(texto(h).includes(`${x.name} (${x.region}): `), x.name); },
  probabilidad: (h) => tiene(h, /calcula el ENFEN/, /El Niño (extraordinario|fuerte), \d+ %/),
  efectos: (h) => tiene(h, /cada evento es distinto/, /lluvias intensas en la costa norte/, /anchoveta/),
  sitio: (h) => { assert.match(h, /href="#\/(metodologia|datos|boletin)|se generó el|Soy un programa/); noTiene(h, /No sé/); },
  /** Parece una frase de peligro y no lo es: ni la línea de ayuda de quien quiere morir, ni una emergencia. */
  tranquila: (h) => { noTiene(h, /Lamento mucho/, /^Si está en peligro, llame ahora/); },
  saludo: (h) => { conTelefono(h); tiene(h, /^Hola/); },
  nose: (h) => { conTelefono(h); tiene(h, /No sé responder a eso/); assert.match(h, /href="#\/zona"/); assert.match(h, /href="#\/noticias"/); },
};

/** Lanza un error si la respuesta a ``frase`` no es de la clase ``clase`` («lugar:20», «sismo|emergencia»). */
export function comprueba(frase, clase, datos = DATOS) {
  const h = answer(frase, S, datos).html;
  const fallos = [];
  for (const una of clase.split('|')) {
    const [tipo, arg] = una.split(/:(.*)/s);
    try { CLASES[tipo](h, arg); return h; } catch (e) { fallos.push(`${una}: ${e.message.split('\n')[0]}`); }
  }
  throw new Error(`«${frase}» → ${fallos.join(' · ')} — se vio: ${texto(h).slice(0, 160)}`);
}

/** Mide un grupo de frases: { total, bien, fallos }. */
export function mide(grupo, datos) {
  const fallos = [];
  let total = 0;
  for (const [clase, frases] of Object.entries(grupo)) for (const f of frases) {
    total++;
    try { comprueba(f, clase, datos); } catch (e) { fallos.push(e.message); }
  }
  return { total, bien: total - fallos.length, fallos };
}
