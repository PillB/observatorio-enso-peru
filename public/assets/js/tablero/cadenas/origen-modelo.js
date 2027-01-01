// La cuenta de «¿De dónde dejó de llegar?»: qué mandó cada lugar, qué suele mandar en esa época y cuánto falta. Es una resta con cifras del SIEA:
// no dice por qué, y ninguna palabra de aquí lo sugiere. Solo calcula; dibujar es de origen-vistas.js.
import { sumaDias } from '../tiempo.js';

/** Cuántas semanas se juntan. Cuatro va primero: una sola salta por un feriado (la de Navidad trae menos todos los años) y se lee como escasez. */
export const VENTANAS = [4, 1];
/** Cuántos departamentos salen con su tubo. Los demás van en uno solo, que dice cuáles son. */
export const TOMAS = 8;
/** Hasta aquí, en %, se dice «lo usual», y hasta donde cada alimento suele moverse si el documento lo trae en ``suele``: la papa se sale del 5 % casi siempre.
 *  Desde CAMBIO, como parte de lo usual, lo que unos dejaron de mandar es un cambio de origen. Y quien explica menos de MAYOR no carga solo con el titular. */
export const CERCA = 5, CAMBIO = 0.1, MAYOR = 0.5;
/** «Por debajo de la mitad»: desde cuándo se cuenta una racha. */
const MITAD = 0.5;
/** Lo que pesa menos que esta parte del mayor no lleva tubo propio: sería una raya. */
const MINIMO = 0.01;

const suma = (l) => l.reduce((s, v) => s + v, 0);
const entero = (l) => (l.length && l.every((v) => v !== null) ? suma(l) : null);
/** Lo de ``n`` semanas que terminan en la ``i``. Si una no se sabe, el total tampoco. */
export const tramo = (serie, i, n) => (i - n + 1 < 0 ? null : entero(serie.slice(i - n + 1, i + 1)));
const resta = (de, partes) => de.map((v, i) => (v === null ? null : Math.max(0, v - suma(partes.map((p) => p[i] ?? 0)))));
const juntas = (l, campo, largo) => Array.from({ length: largo }, (_, i) => suma(l.map((x) => x[campo][i] ?? 0)));
const hayAlgo = (x) => [...x.serie, ...x.usual].some((v) => v > 0);
/** El mes en que más pesa un lugar: uno que solo manda en diciembre cuenta tanto como uno que manda poco todo el año. */
const pico = (x) => Math.max(...rango(x.serie.length, VENTANAS[0]).map((i) => cabe(medida(x, i, VENTANAS[0]))));
const deNorteASur = (a, b) => b.lat - a.lat;

/** Un departamento abierto en sus provincias, que suman lo suyo: la última toma trae lo demás, que a veces es una provincia que la fuente no dijo. */
function abierto(d, provincias) {
  const suyas = provincias.filter((p) => p.lugar.startsWith(d.lugar)).sort(deNorteASur);
  const demas = { ...d, lugar: `${d.lugar}-resto`, resto: true, serie: resta(d.serie, suyas.map((p) => p.serie)), usual: resta(d.usual, suyas.map((p) => p.usual)) };
  return [...suyas, ...(pico(demas) > MINIMO * pico(d) ? [demas] : [])].map((x) => ({ ...x, depto: d.lugar, enDepto: d.nombre }));
}
/** Las tomas de un alimento, siempre las mismas y en el mismo orden para todas las semanas: si cambiaran de sitio, no se vería cuál se secó. Una por
 *  departamento, de norte a sur, con ``abre`` en sus provincias; al final, los que no caben y lo que la fuente no asignó a ninguno. */
export function tomas(o, abre = '') {
  const van = [...o.departamentos].sort((a, b) => pico(b) - pico(a)).filter((d, k, l) => k < TOMAS && pico(d) > MINIMO * pico(l[0])), otros = o.departamentos.filter((d) => !van.includes(d)), largo = o.semanas.length;
  const ultima = { lugar: 'otros', nombre: otros.length ? 'Otros' : 'Origen no dicho', son: otros.map((x) => x.nombre), serie: juntas([...otros, { serie: o.sinLugar }], 'serie', largo), usual: juntas(otros, 'usual', largo) };
  return [...van.sort(deNorteASur).flatMap((d) => (d.lugar === abre ? abierto(d, o.provincias) : [d])), ...(hayAlgo(ultima) ? [ultima] : [])].map((x) => ({ depto: x.lugar, ...x }));
}

/** Cuántas semanas seguidas, hasta la ``i``, llegó menos de la mitad de lo usual. */
export function racha(x, i) {
  let n = 0;
  while (i - n >= 0 && x.serie[i - n] !== null && x.usual[i - n] > 0 && x.serie[i - n] < MITAD * x.usual[i - n]) n += 1;
  return n;
}

/** Cuántas semanas seguidas, hasta la ``i``, entró a Lima más, o menos, de lo usual: dice si lo de ahora es nuevo. ``todas``: viene de antes de la primera. */
function seguidas(o, i) {
  const lado = (k) => { const hay = entero([...o.departamentos.map((d) => d.serie[k]), o.sinLugar[k]]), usual = entero(o.departamentos.map((d) => d.usual[k])); return hay === null || usual === null ? 0 : Math.sign(hay - usual); };
  const va = lado(i); let n = va ? 1 : 0;
  while (va && n <= i && lado(i - n) === va) n += 1;
  return { n, va, todas: n > i };
}

/** Lo que mandó, lo que suele mandar y la diferencia: ``falta`` o ``demas``, nunca las dos. */
function medida(x, i, n) {
  const hay = tramo(x.serie, i, n), usual = tramo(x.usual, i, n), sabe = hay !== null && usual !== null;
  return { ...x, hay, usual, falta: sabe ? Math.max(0, usual - hay) : null, demas: sabe ? Math.max(0, hay - usual) : null };
}
const pct = (hay, usual) => (hay === null || !usual ? null : 100 * (hay / usual - 1));

/** Un alimento en una semana: sus tomas, el total que entró a Lima y quién explica el cambio, en la cuenta y no en las causas. */
export function corte(o, lista, i, n) {
  const son = lista.map((x) => medida(x, i, n)), zonas = o.departamentos.map((d) => medida(d, i, n)), sinLugar = tramo(o.sinLugar, i, n);
  const hay = entero([...zonas.map((z) => z.hay), sinLugar]), usual = entero(zonas.map((z) => z.usual)), faltaron = suma(zonas.map((z) => z.falta ?? 0));
  const orden = (campo) => zonas.filter((z) => z[campo] > 0).sort((a, b) => b[campo] - a[campo]);
  return { i, n, tomas: son, deptos: zonas, hay, usual, cambio: pct(hay, usual), faltaron, demas: suma(zonas.map((z) => z.demas ?? 0)), bajaron: orden('falta'), subieron: orden('demas'), suele: o.suele?.[n] ?? null, seguidas: seguidas(o, i) };
}

/** Qué pasó, en una palabra: falta, sobra, cambió de origen o está como siempre. Lo decide la cuenta y no quien escribe la frase. */
export function caso({ cambio, faltaron, usual, suele }) {
  const [desde, hasta] = suele ?? [-CERCA, CERCA];
  if (cambio === null) return 'sin-dato';
  if (cambio < Math.min(-CERCA, desde)) return 'falta';
  if (cambio > Math.max(CERCA, hasta)) return 'sobra';
  return faltaron > CAMBIO * usual ? 'otro-origen' : 'igual';
}

/** ¿Faltó en algún lugar, aunque otros lo cubrieran? */
export const falto = (c) => ['falta', 'otro-origen'].includes(caso(c));
/** ¿Uno solo explica la mitad o más de lo que se dejó de mandar? Si no, el titular no puede nombrar a uno. */
export const deUno = (c) => c.bajaron[0].falta >= MAYOR * c.faltaron;
/** De cada 10 toneladas que unos dejaron de mandar, cuántas pusieron otros. */
export const cubierto = (c) => Math.min(10, Math.round((10 * c.demas) / c.faltaron));
/** El feriado que cae en la semana que termina en ``fecha``: lo que entra se mueve, y una sola semana lo lee como escasez. */
const FERIADOS = { '12-25': 'Navidad', '01-01': 'Año Nuevo', '07-28': 'Fiestas Patrias' };
/** El domingo de Pascua de ese año (Meeus): la Semana Santa termina ahí y no tiene fecha fija. */
function pascua(anio) {
  const a = anio % 19, b = Math.floor(anio / 100), c = anio % 100, d = (19 * a + b - Math.floor(b / 4) - Math.floor((b - Math.floor((b + 8) / 25) + 1) / 3) + 15) % 30;
  const e = (32 + 2 * (b % 4) + 2 * Math.floor(c / 4) - d - (c % 4)) % 7, dias = d + e - 7 * Math.floor((a + 11 * d + 22 * e) / 451) + 21;
  return sumaDias(`${anio}-03-01`, dias);
}
export const feriado = (fecha) => (pascua(Number(fecha.slice(0, 4))) === fecha ? 'Semana Santa' : Array.from({ length: 7 }, (_, k) => FERIADOS[sumaDias(fecha, -k).slice(5)]).find(Boolean) ?? '');

/** Lo usual de un nodo en una semana. ``usuales`` trae null donde no hay tres años con qué comparar: ahí no se sabe. */
export const usualDe = ({ usuales = [], normal, hoy }, fecha) => new Map(usuales).get(fecha) ?? (fecha === hoy.fecha ? normal?.valor ?? null : null);
/** El nodo como se leía la semana que termina en ``fecha``: su último dato de esos siete días, o ninguno. El de otra semana no la explica. */
export function enSemana(nodo, fecha) {
  const desde = sumaDias(fecha, -6), [dia, valor] = (nodo.serie ?? []).filter(([f, v]) => f >= desde && f <= fecha && v !== null).at(-1) ?? [fecha, null];
  const usual = new Map(nodo.usuales).get(dia) ?? null;
  return { ...nodo, hoy: { valor, fecha: dia }, normal: usual === null ? null : { valor: usual } };
}
/** Un salto del precio en los días de después de la última semana entera, en %: desde aquí es otra noticia, y callarlo sería contar una historia vieja. */
export const SALTO = 25;
export function salto({ hoy, reciente: r }) {
  const v = r && hoy.valor && r.fecha > hoy.fecha ? 100 * (r.indice / hoy.valor - 1) : 0;
  return Math.abs(v) < SALTO ? 0 : v;
}
/** Un día suelto contra ese mismo día en las cinco semanas anteriores. */
export function contraSuDia({ valor, desde, hasta }) {
  if ([valor, desde, hasta].some((v) => (v ?? null) === null)) return 'sin-dato';
  return valor < desde ? 'menos' : valor > hasta ? 'mas' : 'igual';
}

/** La primera semana que se puede mirar juntando ``n``. */
export const primera = (n) => n - 1;
/** Entre dos semanas, para que los tubos no salten: solo cambia el dibujo. Las cifras son siempre las de una semana. */
const mezcla = (x, y, t) => (x === null || y === null ? x : x + (y - x) * t);
const medio = (a, b, t) => ({ ...a, hay: mezcla(a.hay, b.hay, t), usual: mezcla(a.usual, b.usual, t) });
export const entre = (a, b, t) => ({ ...medio(a, b, t), tomas: a.tomas.map((x, k) => medio(x, b.tomas[k], t)) });
/** Lo más que ocupan todas las tomas juntas, con cualquier semana: fija la escala, y así el ancho de un tubo se compara entre semanas. */
export const tope = (lista, semanas, n) => Math.max(...rango(semanas, n).map((i) => suma(lista.map((x) => cabe(medida(x, i, n))))));
export const cabe = ({ hay, usual }) => Math.max(hay ?? 0, usual ?? 0);
export const rango = (semanas, n) => Array.from({ length: semanas - n + 1 }, (_, k) => k + primera(n));
/** El tubo más ancho que tendrá cada toma: reserva su sitio, y al pasar las semanas ninguna empuja a otra. */
export const mayores = (lista, semanas, n) => lista.map((x) => Math.max(...rango(semanas, n).map((i) => cabe(medida(x, i, n)))));

/** De cada 100 kg que entraron a Lima en las ``n`` últimas semanas del documento (sin ``n``, en todas), los de cada provincia. El documento nombra a las que mandan 2 o más; de otra no se sabe
 *  cuántos. */
export function loQueManda({ origenes }, id, n = 0) {
  const o = origenes.find((x) => x.nodo === `abasto-${id}`), toneladas = (serie) => suma(serie.slice(-n).map((v) => v ?? 0));
  if (!o) return () => null;
  const todo = suma(o.departamentos.map((d) => toneladas(d.serie))) + toneladas(o.sinLugar), suyas = new Map(o.provincias.map((p) => [p.lugar, (100 * toneladas(p.serie)) / todo]));
  return (lugar) => suyas.get(lugar) ?? null;
}
