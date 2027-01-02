// «Del mayorista al puesto»: cuánto cambió el kilo en cada punta del tubo, visita por visita. Las dos puntas se miran el mismo día y cada una contra sí misma:
// los dos precios no se restan, porque no son de la misma variedad ni dicen la ganancia de nadie. Sin página ni navegador.
import { sumaDias } from '../tiempo.js';

/** Cuántos días atrás vale un precio: los domingos y los feriados no hay. Más viejo que esto, ese día no se sabe. */
const VALE = 7;
/** El último precio hasta ``fecha``, o null si es de hace más de una semana. */
export function hasta(serie, fecha) {
  const van = serie.filter(([f, v]) => f <= fecha && f >= sumaDias(fecha, -VALE) && v !== null);
  return van.length ? van.at(-1)[1] : null;
}
const menos = (a, b) => (a === null || b === null ? null : a - b);
/** Cuánto cambió cada punta entre el día de partida y ``fecha``. */
export const enDia = (a, fecha) => ({ mayor: menos(hasta(a.visitas.mayor, fecha), hasta(a.visitas.mayor, a.desde)), puesto: menos(hasta(a.visitas.puesto, fecha), hasta(a.visitas.puesto, a.desde)) });

function alimento(doc, { id, nombre }, suPronostico) {
  const nodo = doc.nodos.find((n) => n.id === `consumo-${id}`), r = nodo?.reciente, mayor = doc.nodos.find((n) => n.id === `precio-${id}`);
  if (!r?.antes || !nodo.visitas) return null;
  const a = { id, nombre, nodo, mayor, r, visitas: nodo.visitas, desde: r.antes.fecha, hasta: r.fecha, pronostico: suPronostico(nodo) };
  return { ...a, ...Object.fromEntries(Object.entries(enDia(a, r.fecha)).map(([k, v]) => [`cambio${k}`, v])) };
}
/** Las fechas que se pueden mirar: las visitas de cualquiera, desde cuatro semanas antes. El primer día todo está en cero. */
const visitasDe = (l) => [...new Set(l.flatMap((a) => a.visitas.puesto.map(([f]) => f).filter((f) => f >= a.desde)))].sort();
/** Los alimentos con precio en el puesto, del que más subió ahí al que más bajó, siempre en ese orden: si cambiaran de sitio al pasar los días, no se vería
 *  cuál se movió. ``suPronostico(nodo)``: el que se puede mostrar, o null. ``doc`` sin ninguno da null, y la pantalla no
 *  ofrece esta vista. */
export function prepara(doc, alimentos, suPronostico) {
  const l = alimentos.map((a) => alimento(doc, a, suPronostico)).filter(Boolean).sort((a, b) => (b.cambiopuesto ?? -Infinity) - (a.cambiopuesto ?? -Infinity));
  return l.length ? { l, fechas: visitasDe(l), enlaces: doc.enlaces.filter((e) => e.de === 'precio-cinco' && e.a === 'consumo-cinco' && e.efecto) } : null;
}

// --- Entre una visita y otra ----------------------------------------------------------------------------------------------

const mezcla = (x, y, t) => (x === null || y === null ? x : x + (y - x) * t);
/** El dibujo entre dos visitas. Las cifras, en cambio, son siempre las de una. */
export function entre(a, fechas, k) {
  const i = Math.floor(k), x = enDia(a, fechas[i]);
  if (k === i) return x;
  const y = enDia(a, fechas[i + 1]);
  return { mayor: mezcla(x.mayor, y.mayor, k - i), puesto: mezcla(x.puesto, y.puesto, k - i) };
}

// --- El grosor ------------------------------------------------------------------------------------------------------------

/** Cuánto más lejos llega la franja de lo que viene, hacia arriba y hacia abajo, desde el último precio. */
export const aperturas = ({ pronostico: p, r }) => (p ? p.semanas.filter((s) => s.fecha > r.fecha).map((s) => ({ fecha: s.fecha, abajo: s.p10 - r.indice, medio: s.p50 - r.indice, arriba: s.p90 - r.indice })) : []);
const abs = (v) => Math.abs(v ?? 0);
/** Lo más alto y lo más bajo que llega a estar un alimento contra su cero, en cualquier visita y con lo que viene. En soles. */
function lugarDe(a, fechas) {
  const v = [0, ...fechas.map((f) => enDia(a, f)).flatMap((x) => [x.mayor ?? 0, x.puesto ?? 0])], con = [...v, ...aperturas(a).flatMap((s) => [a.cambiopuesto + s.abajo, a.cambiopuesto + s.arriba])];
  return { tubo: Math.max(...v) - Math.min(...v), sube: Math.max(...con), baja: Math.min(...con) };
}
/** Un sol mide lo mismo en todos los tubos y en todas las franjas. ``cabe``: los píxeles para las filas juntas; ``fila``: lo mínimo de una; ``grueso``: lo
 *  máximo de un tubo. Devuelve los píxeles de un sol, el alto de cada fila y a qué altura va su cero, que no cambian con los días. */
export function escala({ l, fechas }, { cabe, fila, grueso }) {
  const son = l.map((a) => lugarDe(a, fechas)), altos = (k) => son.map((x) => Math.max(fila, Math.ceil(k * (x.sube - x.baja)) + 10)), suma = (v) => v.reduce((s, x) => s + x, 0);
  let k = grueso / Math.max(0.5, ...son.map((x) => x.tubo));
  while (suma(altos(k)) > Math.max(cabe, fila * l.length + 40) && k > 1) k *= 0.95;
  return { k, altos: altos(k), ceros: altos(k).map((alto, i) => (alto + k * (son[i].sube + son[i].baja)) / 2) };
}

// --- La noticia -----------------------------------------------------------------------------------------------------------

/** Desde cuánto, en soles, un cambio del puesto merece decir cuándo pasó, y qué parte de él tiene que caber entre dos visitas. */
const NOTABLE = 0.3, CASI = 0.5;
/** El tramo entre dos visitas en que el puesto cambió la mitad o más de lo que cambió en las cuatro semanas, o null si fue de a pocos. */
export function deGolpe(a) {
  const v = a.visitas.puesto.filter(([f, p]) => f >= a.desde && f <= a.hasta && p !== null), c = a.cambiopuesto;
  if (abs(c) < NOTABLE) return null;
  const pasos = v.slice(1).map(([f, p], k) => ({ de: v[k][0], a: f, cambio: p - v[k][1] })), x = pasos.sort((p, q) => Math.sign(c) * (q.cambio - p.cambio))[0];
  return x && x.cambio / c >= CASI ? x : null;
}
/** Lo que cambia el puesto por cada sol del mayorista, en el promedio de los cinco, al subir y al bajar. ``pronto``: tres cuartas partes o más, en una semana. */
export const porSol = (enlaces) => Object.fromEntries(enlaces.map((e) => [e.sentido, { valor: e.efecto.valor, pronto: (e.curva?.find((c) => c.semana === 1)?.valor ?? 0) >= 0.75 * e.efecto.valor }]));
