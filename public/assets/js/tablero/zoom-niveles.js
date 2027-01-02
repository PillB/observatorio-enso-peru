// Hasta dónde se acercó un mapa (país, departamento, distrito y ciudad), qué se sabe en cada paso y qué lugares caen ahí.
// Solo cuentas, sin HTML: el dibujo está en zoom-dibujo.js y los mandos, en zoom.js. Un dato que su fuente da por departamento
// sigue siendo del departamento al acercarse: aquí se dice, y no se reparte entre sus distritos.
import { DEP_NAMES } from '../lib/departamentos.js';
import { deptoDe } from './capas.js';
import { caja, puntos as vertices } from './cortes-geo.js';
import { enElPais } from './donde.js';
import { PROVINCIA } from './lugares-peru.js';
import { enMapa } from './mapa.js';

export const PAIS = Object.freeze({ depto: '', distrito: '', ciudad: false });

/** Un lugar escrito: '' o 'pais', '20', '200104' y, para su ciudad, '200104+'. Lo que no es un lugar del mapa deja el país. */
export function lee(clave = '') {
  const [, codigo = '', mas = ''] = /^(\d{2}|\d{6})(\+?)$/.exec(clave) || [];
  if (!DEP_NAMES[codigo.slice(0, 2)]) return PAIS;
  return { depto: codigo.slice(0, 2), distrito: codigo.length === 6 ? codigo : '', ciudad: codigo.length === 6 && mas === '+' };
}
export const clave = ({ depto, distrito, ciudad }) => (distrito ? `${distrito}${ciudad ? '+' : ''}` : depto || 'pais');
/** Un paso atrás. */
export const aleja = (e) => (e.ciudad ? { ...e, ciudad: false } : e.distrito ? { ...e, distrito: '' } : PAIS);
export const nivel = ({ depto, distrito, ciudad }) => (ciudad ? 'ciudad' : distrito ? 'distrito' : depto ? 'depto' : 'pais');

/** ``[nombre, capital, x, y, aproximado]`` de capitales.json, con nombres. ``null`` si no llegó. */
export function distritoDe(capitales, codigo) {
  const f = capitales?.[codigo];
  return f ? { codigo, nombre: f[0], capital: f[1], xy: [f[2], f[3]], aprox: Boolean(f[4]), provincia: PROVINCIA[codigo.slice(0, 4)] || '' } : null;
}
/** Los distritos de un departamento para elegir: [{codigo, nombre, provincia}], por provincia y nombre. */
export function distritosDe(capitales, depto) {
  return Object.keys(capitales || {}).filter((c) => c.startsWith(depto)).map((c) => distritoDe(capitales, c))
    .sort((a, b) => a.provincia.localeCompare(b.provincia, 'es') || a.nombre.localeCompare(b.nombre, 'es'));
}

// --- Qué se sabe ahí --------------------------------------------------------------------------------------------------------

/** El dato de un distrito, el mismo que lo pinta, y de dónde sale: suyo, de su provincia o de todo el departamento. ``null`` si no hay ninguno. */
export function valorEn(capa, codigo) {
  if (!capa.finos.size) { const v = capa.deptos.get(codigo.slice(0, 2)); return v ? { v, de: 'departamento' } : null; }
  const v = enMapa(capa, codigo);
  return v && { v, de: !capa.finos.has(codigo) && capa.finos.has(codigo.slice(0, 4)) ? 'provincia' : 'distrito' };
}
/** El dato de un lugar cualquiera del mapa. */
export const valorDe = (capa, { depto, distrito }) => (distrito ? valorEn(capa, distrito) : capa.deptos.has(depto) ? { v: capa.deptos.get(depto), de: 'departamento' } : null);
/** ¿Hasta dónde llega el dato de una capa? 'distrito', 'provincia' o 'departamento'. */
export function alcance(capa) {
  const largos = [...capa.finos.keys()].map((c) => c.length);
  return largos.includes(6) ? 'distrito' : largos.length ? 'provincia' : 'departamento';
}

// --- Los lugares ------------------------------------------------------------------------------------------------------------

/** ¿Está el punto en ese trazo? Cada «M» abre otro anillo; contar los bordes vale para todos juntos. */
export function enTrazo([x, y], d) {
  let hay = false;
  for (const anillo of d.split(/(?=M)/)) {
    const p = vertices(anillo);
    p.forEach(([x1, y1], i) => {
      const [x2, y2] = p[(i + 1) % p.length];
      if ((y1 > y) !== (y2 > y) && x < (x2 - x1) * (y - y1) / (y2 - y1) + x1) hay = !hay;
    });
  }
  return hay;
}
const distritoEn = (xy, distritos = {}) => Object.keys(distritos).find((c) => enTrazo(xy, distritos[c])) || '';

/** Dónde va un lugar. ``exacto``: la fuente o el sitio da sus coordenadas; si no, va al centro de su distrito, provincia o departamento. ``ciudad``: el dato es de la ciudad misma, y va en su capital. */
export const ubica = (x, geo, estaciones) => enCapital(x, geo) || enPunto(x, geo, estaciones?.[x.codigo]) || enCentro(x, geo);
function enCapital(x, { capitales }) {
  const suya = x.ciudad && distritoDe(capitales, x.codigo.length === 2 ? `${x.codigo}0101` : x.codigo);
  return suya ? { ...x, xy: suya.xy, exacto: !suya.aprox, distrito: suya.codigo } : null;
}
/** ``estacion``: las coordenadas de su estación. Su código no es el de un distrito: se busca en cuál cae. */
function enPunto(x, { pais, distritos = {} }, estacion) {
  if (!(x.punto || estacion) || !pais.lonLat) return null;
  const xy = enElPais(pais, x.punto || estacion);
  return { ...x, xy, exacto: !x.aprox, distrito: x.codigo.length === 6 && !estacion ? x.codigo : distritoEn(xy, distritos[x.depto]) };
}
function enCentro(x, { pais }) {
  const centro = (x.codigo.length > 2 && pais.points?.[x.codigo]) || pais.departments.find((d) => d.code === x.depto)?.label;
  return centro ? { ...x, xy: centro, exacto: false, distrito: /^\d{6}$/.test(x.codigo) ? x.codigo : '' } : null;
}
/** Lo que se ve de una lista de lugares: los del departamento; en un distrito, los suyos y los que solo dicen la provincia o el departamento (``amplio``). */
export function enVista(lugares, { depto, distrito }) {
  if (!depto) return lugares;
  const suyos = lugares.filter((x) => x.depto === depto);
  if (!distrito) return suyos;
  return suyos.filter((x) => x.distrito === distrito || (!x.distrito && distrito.startsWith(x.codigo))).map((x) => (x.distrito ? x : { ...x, amplio: true }));
}
/** El código con que una fila dice de dónde es: el de su distrito, provincia o departamento; el de una estación, el de su departamento. Lo de todo el país, vacío. */
export const caeEn = (ambito) => (!ambito.codigo || ambito.codigo === 'PE' ? '' : /^\d{2,6}$/.test(ambito.codigo) ? ambito.codigo : deptoDe(ambito));
/** ¿Va una fila de una lista en lo que se mira? ``codigos``: los suyos, separados por un espacio. Lo que solo dice la provincia o el departamento sigue yendo en sus distritos. */
export function pasa(codigos, { depto, distrito }) {
  if (!depto) return true;
  return codigos.split(' ').filter(Boolean).some((c) => (distrito ? distrito.startsWith(c) : c.slice(0, 2) === depto));
}
/** Los que caen en el mismo sitio van juntos: [{xy, exacto, lugares}]. ``cerca``: la distancia que ya no se distingue. */
export function junta(lugares, cerca) {
  const grupos = [];
  for (const x of lugares) {
    const g = grupos.find((k) => k.exacto === x.exacto && Math.hypot(k.xy[0] - x.xy[0], k.xy[1] - x.xy[1]) <= cerca);
    if (g) g.lugares.push(x); else grupos.push({ xy: x.xy, exacto: x.exacto, lugares: [x] });
  }
  return grupos;
}

// --- Los marcos -------------------------------------------------------------------------------------------------------------

/** Un marco con algo de aire alrededor. */
const conAire = (c, parte) => { const b = parte * Math.max(c.ancho, c.alto); return { x: c.x - b, y: c.y - b, ancho: c.ancho + 2 * b, alto: c.alto + 2 * b }; };
/** Cuántas unidades del dibujo son un kilómetro: el mapa lleva 40 por grado. */
export const porKm = (pais) => (pais.lonLat?.k ?? 40) / 111.2;
/** Lo que mide de lado el cuadro de la ciudad. */
export const CIUDAD_KM = 9;
export function marcoDe(e, { pais, distritos, capitales }) {
  const suyos = distritos[e.depto] || {}, d = distritoDe(capitales, e.distrito);
  if (e.ciudad && d) { const lado = CIUDAD_KM * porKm(pais); return { x: d.xy[0] - lado / 2, y: d.xy[1] - lado / 2, ancho: lado, alto: lado }; }
  if (e.distrito && suyos[e.distrito]) return conAire(caja([suyos[e.distrito]]), 0.18);
  return conAire(caja(Object.values(suyos)), 0.06);
}
/** Una regla redonda que mida cerca de un cuarto del ancho: {km, largo}. */
export function regla(ancho, pais) {
  const km = ancho / porKm(pais) / 4, base = 10 ** Math.floor(Math.log10(km)), redondo = [5, 2, 1].find((k) => k * base <= km) * base;
  return { km: redondo, largo: redondo * porKm(pais) };
}
