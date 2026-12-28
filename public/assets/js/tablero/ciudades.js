// Piura y Lima, las dos ciudades con radar, en su propio lugar arriba de «Indicadores». Dos fuentes que no se mezclan: la
// proyección que hoy sale de imágenes de satélite y la del radar, que todavía no existe y se dice así. Un número del satélite
// nunca va en la línea del radar.
import { html } from '../lib/dom.js';
import { dice, enPunto, QUE, tramo, ventanas, vigencia } from './tormentas/lectura.js';

/** El centro de cada ciudad. */
export const CIUDADES = [
  { id: 'piura', nombre: 'Piura', lat: -5.1945, lon: -80.6328 },
  { id: 'lima', nombre: 'Lima', lat: -12.0464, lon: -77.0428 },
];

const PAGINA = { href: '#/publico/tormentas', texto: 'Ver el mapa' };
const NO_OFICIAL = 'Es una proyección experimental de este tablero, no un aviso oficial: los avisos los emite el SENAMHI.';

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
    cuerpo: () => html`<p>${v.texto} ${NO_OFICIAL}</p><p>Es la ${QUE} del centro de la ciudad. Sale de imágenes de satélite y modelos del tiempo, no del radar.</p>
      <table class="tb-tabla"><thead><tr><th scope="col">Horas</th><th scope="col">Probabilidad</th></tr></thead><tbody>${vs.map((x, k) => html`<tr><th scope="row">${tramo(x)}</th><td>${dice(p[k])}</td></tr>`)}</tbody></table>`,
  };
}

const RADAR = {
  chip: ['sin_dato', 'Aún no'], texto: 'Todavía no hay predicción con radar', hora: null,
  cuerpo: () => html`<p>La predicción con radar se está construyendo. Dirá si se acerca lluvia, hacia dónde y a qué velocidad va, si crece o se debilita y a qué hora llega.</p><p>Mientras tanto, lo que este tablero muestra para la ciudad sale del satélite y está en la otra línea.</p>`,
};

/** Dos filas por ciudad, para «Indicadores». */
export const filasDeCiudades = (doc, ahora) => CIUDADES.flatMap((c) => [
  { ...satelite(doc, c, ahora), id: `ciudad-${c.id}-satelite`, titulo: 'Satélite, próximas horas', origen: 'Modelo propio, no aviso', ir: PAGINA },
  { ...RADAR, id: `ciudad-${c.id}-radar`, titulo: 'Radar, próximas 2 horas', origen: 'En construcción' },
].map((f) => ({ ...f, clase: 'ciudad', ciudad: c.nombre })));
