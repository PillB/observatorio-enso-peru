// Piura y Lima, las dos ciudades con radar, en su propio lugar arriba de «Indicadores». Cada una tiene la fila del radar, hasta 2 horas,
// y la del satélite, hasta 6: son dos cálculos, y lo de uno nunca va en la fila del otro.
import { deUnaZona } from './zoom-ventana.js';
import { html } from '../lib/dom.js';
import { dice, enPunto, QUE, tramo, ventanas, vigencia } from './tormentas/lectura.js';
import { acierta, enCiudad } from './tormentas/radar.js';

/** El centro de cada ciudad. */
export const CIUDADES = [
  { id: 'piura', clave: 'PIU', nombre: 'Piura', zona: '200101', lat: -5.1945, lon: -80.6328 },
  { id: 'lima', clave: 'LIM', nombre: 'Lima', zona: '150101', lat: -12.0464, lon: -77.0428 },
];

const PAGINA = { href: '#/publico/tormentas', texto: 'Ver el mapa' };
const NO_OFICIAL = 'Es una proyección de este tablero, no un aviso oficial.';

const sinSaber = (texto) => ({ chip: ['sin_dato', 'Sin dato'], texto, hora: null, cuerpo: () => html`<p>${texto}</p><p>${NO_OFICIAL}</p>` });

/** La hora de más probabilidad. Si el satélite no vio alguna, se dice: la más alta podría ser esa. */
function resumen(vs, p) {
  const vistas = p.filter((x) => typeof x === 'number');
  if (!vistas.length) return 'El satélite no da dato de la ciudad: no se sabe si se acerca lluvia fuerte';
  const alta = Math.max(...vistas), falta = vistas.length < p.length ? '. Falta dato de otras horas' : '';
  if (!alta) return `0 % de ${QUE} hasta las ${tramo(vs.at(-1)).split(' a ')[1]}${falta}`;
  return `${alta} % de ${QUE}, de ${tramo(vs[p.indexOf(alta)])}${falta}`;
}

function satelite(doc, { lat, lon }, ahora) {
  const v = vigencia(doc, ahora);
  if (!v.vale) return sinSaber(v.texto);
  if (doc.demo) return sinSaber('Documento de ejemplo: no es una proyección');
  const vs = ventanas(doc), p = enPunto(vs, lat, lon), hay = p.some((x) => typeof x === 'number');
  return {
    chip: hay ? ['conteo', 'Modelo'] : ['sin_dato', 'Sin dato'], texto: resumen(vs, p), hora: doc.imagen.hora,
    cuerpo: () => html`<p>${v.texto} ${NO_OFICIAL}</p><p data-desde="3">Es la ${QUE} del centro de la ciudad. Sale de imágenes de satélite y modelos del tiempo, no del radar.</p>
      <table class="tb-tabla"><thead><tr><th scope="col">Horas</th><th scope="col">Probabilidad</th></tr></thead><tbody>${vs.map((x, k) => html`<tr><th scope="row">${tramo(x)}</th><td>${dice(p[k])}</td></tr>`)}</tbody></table>`,
  };
}

const sinRadar = (texto) => ({ ...sinSaber(texto), cuerpo: () => html`<p>${texto}.</p><p data-desde="3">Mire la línea del satélite y los avisos del SENAMHI.</p>` });

function radar(doc, { clave }, ahora) {
  if (doc === SIN_LEER) return sinRadar('No se pudo leer el pronóstico de radar');
  if (doc.demo) return sinRadar('Documento de ejemplo: no es una proyección');
  const c = enCiudad(doc, clave, ahora);
  if (!c.vale) return sinRadar(c.texto);
  const r = doc.radares.find((x) => x.clave === clave), acierto = acierta(r);
  return {
    chip: ['conteo', 'Modelo'], texto: c.texto, hora: r.imagen,
    cuerpo: () => html`<p>${c.texto}. ${NO_OFICIAL}</p><p data-desde="3">Mueve la lluvia que vio el radar del SENAMHI en sus últimas imágenes, hasta 2 horas adelante.</p>
      <table class="tb-tabla"><tbody>${c.detalle.map((d) => html`<tr><th scope="row">${d.nombre}</th><td>${d.valor}</td></tr>`)}</tbody></table><p>${acierto}</p>`,
  };
}

/** Una fila por ciudad, para «Indicadores». Que no es un aviso oficial lo dice una vez el título del panel. */
const filas = (cual, titulo, lee) => (doc, ahora) => CIUDADES.map((c) => ({ ...lee(doc, c, ahora), id: `ciudad-${c.id}-${cual}`, titulo, origen: '', ir: PAGINA, clase: 'ciudad', ciudad: c.nombre, zona: c.zona, mapa: () => deUnaZona(titulo, c.zona, c.nombre, titulo) }));
export const filasDeCiudades = filas('satelite', 'Satélite, próximas horas', satelite);
/** Lo mismo en una línea, para la sección de un radar que no da predicción. */
export const porSatelite = (doc, clave, ahora) => satelite(doc, CIUDADES.find((c) => c.clave === clave), ahora).texto.replace(/\.$/, '');

/** En lugar del documento, cuando no se pudo leer o llegó con otra forma. */
export const SIN_LEER = 'sin leer';
const deRadar = filas('radar', 'Radar, próximas 2 horas', radar);
/** `doc`: GET /api/tablero/radar. Es null mientras nadie calcula con radar, y entonces no hay fila: no se anuncia lo que falta. */
export const filasDeRadar = (doc, ahora) => (doc ? deRadar(doc, ahora) : []);
