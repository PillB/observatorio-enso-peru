// La línea de tormentas de «Lo que viene» (tarjetas.js). No toca la página ni pide nada: recibe el documento de
// GET /api/tablero/tormentas (o null), las sedes (o ninguna) y la hora, y devuelve qué decir en 95 letras como mucho.
import { ms, reloj } from '../tiempo.js';
import { capitales, decide, diaDe, distritosDe, enPunto, ventanas, vigencia } from '../tormentas/lectura.js';

const ENLACE = '#/publico/tormentas';
/** Desde qué probabilidad se cuenta una sede. Es el mismo valor con que abre el mapa. */
export const UMBRAL = 20;
const ALGUNA = `Lluvia fuerte, ${UMBRAL} % de probabilidad o más`;

const nada = (texto) => ({ texto, hay: false, enlace: ENLACE });
/** De la primera ventana en que llega alguno al final de la última en que llega: la cuenta es de todas juntas. Con «ahora», 919 distritos de seis horas se leían
 * como los de este momento, y eran 672. */
const cuando = (vs, ahora) => `de ${ms(vs[0].desde) <= ahora ? 'ahora a las' : `${reloj(vs[0].desde)} a`} ${reloj(vs.at(-1).hasta)}`;
const sinVer = (n) => (n ? `; ${n} sin dato` : '');

/** «Ninguna» solo cuenta las que se vieron. */
function ninguna(total, ciegas, [nadie, cuales], vs) {
  if (ciegas >= total) return `Lluvia fuerte: no se sabe, falta dato de ${total} ${total === 1 ? cuales.slice(0, -1) : cuales}`;
  return `Lluvia fuerte: ${nadie} de ${total - ciegas} ${cuales}${ciegas ? ' con dato' : ''} llega a ${UMBRAL} % hasta las ${reloj(vs.at(-1).hasta)}${sinVer(ciegas)}`;
}

/** Las sedes que llegan al umbral. Una sin coordenadas o que el satélite no vio cuenta como «sin dato», no como tranquila. */
function deSedes(doc, sedes, ahora) {
  const vs = ventanas(doc);
  const puntos = sedes.map((s) => (Number.isFinite(s.lat) && Number.isFinite(s.lon) ? enPunto(vs, s.lat, s.lon) : null));
  const todas = puntos.map((p) => (p ? decide(vs, p, { umbral: UMBRAL, minutos: 0 }, ahora) : { estado: 'sin' }));
  const llegan = todas.filter((d) => d.ventana !== undefined), ciegas = todas.filter((d) => ['sin', 'fuera'].includes(d.estado)).length;
  if (!llegan.length) return nada(ninguna(sedes.length, ciegas, ['ninguna', 'sedes'], vs));
  const cuales = vs.filter((_, k) => puntos.some((p) => p?.[k] >= UMBRAL));
  return { texto: `${ALGUNA}: ${llegan.length} de ${sedes.length} sedes, ${cuando(cuales, ahora)}${sinVer(ciegas)}`, hay: true, enlace: ENLACE };
}

function deDistritos(doc, ahora) {
  const ks = doc.ventanas.map((_, k) => k), { total, sin } = capitales(doc, ks);
  const n = distritosDe(doc, ks, UMBRAL).length;
  if (!n) return nada(ninguna(total, sin, ['ninguno', 'distritos'], doc.ventanas));
  const cuales = doc.ventanas.filter((_, k) => distritosDe(doc, [k], UMBRAL).length);
  return { texto: `${ALGUNA}: ${n} ${n === 1 ? 'distrito' : 'distritos'}, ${cuando(cuales, ahora)}${sinVer(sin)}`, hay: true, enlace: ENLACE };
}

export function tarjeta(doc, sedes, ahora) {
  const v = vigencia(doc, ahora);
  if (!doc) return nada('Sin dato: todavía no llega ningún cálculo');
  if (!v.vale) return nada(v.clase === 'vencido' ? `Sin dato desde las ${reloj(doc.imagen.hora)} del ${diaDe(doc.imagen.hora)}: no se sabe si hay tormentas` : 'Sin dato: la hora de este equipo está atrasada');
  // El servidor no acepta uno de ejemplo; si llegara, sus lugares no se cuentan como si la lluvia fuera de verdad.
  if (doc.demo) return nada('Documento de ejemplo: no es una proyección');
  return sedes?.length ? deSedes(doc, sedes, ahora) : deDistritos(doc, ahora);
}
