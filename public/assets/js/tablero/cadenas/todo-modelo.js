// «Todo el camino»: los cinco alimentos, cada uno en un tubo con cinco estaciones, de la chacra al puesto. El orden es el del viaje del alimento, y no una cadena de causas: cada estación se
// compara solo con lo suyo. Se enciende la que se sale de lo ordinario, y por eso una semana tranquila se ve tranquila.
import { deHoy } from './chacra-modelo.js';
import { losQueDestacan } from './todo-alzas.js';
import { pasoLaRaya } from './lluvia-modelo.js';
import { GRAVE, vencido } from './origen-caminos.js';
import { caso, corte, loQueManda, primera, usualDe, VENTANAS } from './origen-modelo.js';

export const ESTACIONES = ['chacra', 'camino', 'llego', 'mayor', 'puesto'];
export const PRECIOS = ['mayor', 'puesto'];
/** Lo que llega se cuenta de a cuatro semanas, como en «De dónde llega». */
const N = VENTANAS[0];

// --- Una estación -------------------------------------------------------------------------------------------------------------
// ``v``: su cifra. ``luz``: 'mas' o 'menos' si se sale de lo ordinario por arriba o por abajo, o '' si no. Una estación sin dato es null.

/** De la lluvia que ya pasó su raya, qué parte de lo que llega sale de ahí. De las otras provincias no se sabe cuánto llovió. */
const laLluvia = ({ ahora, r }, { hasta, manda }) => { const v = manda(r.lugar); return { v, nose: 100 - v, es: 'lluvia', hasta, mm: ahora.suma, lugar: r.nombre, luz: 'mas' }; };
const MITAD = 50;
/** De lo que no sale de un valle medido, qué parte queda sin dato. El documento nombra en ``frescas`` las provincias medidas que están bajo el límite: lo demás no se midió. Si no las trae, solo se
 *  pinta sin dato lo de donde se juntan valle y sierra: el 86 % de la zanahoria sale de Huancayo, que sí se mide, y decir «sin dato» era falso. ``nadie``: lo que de veras puede no estar medido. */
function sinDato(sitios, frescas, parte) {
  const otras = 100 - parte(sitios.filter((x) => !x.sierra));
  if (!frescas) return { nose: parte(sitios.filter((x) => x.sierra)), nadie: otras };
  const nose = otras - parte(frescas.filter((x) => !sitios.some((s) => s.lugar === x.lugar)));
  return { nose, nadie: nose };
}
/** Los nombres de las que quedan sin dato: las que juntan valle y sierra, y las que el documento dice que tienen campos tibios y fríos o que el censo casi no vio. */
const deQuienNo = (sitios, { sinDecir = [] }) => [...new Set([...sitios.filter((x) => x.sierra && Math.round(x.manda ?? 0)).map((x) => x.nombre), ...sinDecir])];
/** Lo que llegó en cuatro semanas, en tres partes de cien: la que sale de donde hace más calor del que le conviene al cultivo (``v``), la de donde no, y la de donde no hay dato (``nose``). Es la misma cuenta que la de la vía cerrada. No dice que por eso llegue menos. ``de``: de las primeras, la que más manda.
 *  Se enciende con la vara de la vía, sin contar donde ese calor hace todos los años. Si no hay calor de más y de la mitad no se sabe, no hay dato. */
function enLaChacra(calor, lluvia, { hasta, manda }) {
  if (lluvia && pasoLaRaya(lluvia) && Math.round(manda(lluvia.r.lugar) ?? 0)) return laLluvia(lluvia, { hasta, manda });
  if (!calor) return null;
  const k = deHoy(calor, hasta), { sitios } = calor.momentos[k], parte = (l) => l.reduce((s, x) => s + (manda(x.lugar) ?? 0), 0);
  const pasan = sitios.filter((x) => !x.sierra && x.vivo && x.pasa).toSorted((a, b) => (b.manda ?? 0) - (a.manda ?? 0)), v = parte(pasan), { nose, nadie } = sinDato(sitios, calor.regla.frescas, parte);
  if (!Math.round(v) && nadie >= MITAD) return null;
  return { v, nose, sinDecir: deQuienNo(sitios, calor.regla), es: 'calor', hasta, k, de: pasan[0] ?? null, ceso: calor.regla.hasta, luz: parte(pasan.filter((x) => !x.usualPasa)) >= GRAVE ? 'mas' : '' };
}
/** Qué parte de lo que llega viene de donde la vía está cerrada. Un reporte vencido no enciende nada. */
function enElCamino({ camino, cortes, vencidos }, maxDias, ahora) {
  if (!camino) return null;
  const v = (cortes ?? vencidos)?.parte ?? 0;
  return { v, hasta: camino.fecha, viejo: vencido(camino, maxDias, ahora), luz: cortes && v >= GRAVE ? 'mas' : '' };
}
const LUZ = { falta: 'menos', sobra: 'mas' };
function loQueLlego({ origen, lista }, i) {
  const c = corte(origen, lista, i, N);
  return c.cambio === null ? null : { v: c.cambio, hasta: origen.semanas[i], luz: LUZ[caso(c)] ?? '' };
}
/** En centésimos, como vienen los dos bordes: 1,05 entre 1,50 da en el programa un pelo menos de 0,7. */
function conLuz(valor, suele) {
  const v = Math.round(100 * valor) / 100;
  return !suele ? '' : v > suele[1] ? 'mas' : v < suele[0] ? 'menos' : '';
}
/** Un precio, en veces lo usual: el de una semana, del índice, o al final el del último día, de la variedad que se nombra. */
function elPrecio(nodo, fecha) {
  const r = nodo.reciente, dia = fecha === null, valor = dia ? r?.valor : new Map(nodo.serie).get(fecha), usual = dia ? r?.normal?.valor : usualDe(nodo, fecha);
  return valor && usual ? { v: valor / usual, hasta: dia ? r.fecha : fecha, luz: conLuz(valor / usual, nodo.suele), ...(dia && { soles: r.valor, variedad: r.variedad }) } : null;
}

// --- Los cinco, semana por semana y hoy -----------------------------------------------------------------------------------------

function alimento(a, puesto, { chacra, lluvia }, { ahora, maxDias, manda }) {
  const de = (otra) => otra?.l.find((f) => f.id === a.id), semanas = a.origen.semanas.map((f, i) => [f, i]).slice(primera(N)), ultima = a.origen.semanas.length - 1;
  const antes = semanas.map(([f, i]) => ({ chacra: null, camino: null, llego: loQueLlego(a, i), mayor: elPrecio(a.precio, f), puesto: elPrecio(puesto, f) }));
  const ya = { chacra: enLaChacra(de(chacra), de(lluvia), { hasta: a.origen.semanas[ultima], manda }), camino: enElCamino(a, maxDias, ahora), llego: loQueLlego(a, ultima), mayor: elPrecio(a.precio, null), puesto: elPrecio(puesto, null) };
  return { id: a.id, nombre: a.nombre, cuadros: [...antes, ya], cortes: a.cortes };
}
const DIA = 864e5;
/** El mercado publica de lunes a sábado: con un feriado largo, el último precio tiene cuatro días. Desde cinco ya no se dice «hoy». */
const DE_HOY = 4;
const dias = (fecha, ahora) => Math.floor((ahora - Date.parse(`${fecha}T05:00:00Z`)) / DIA);
/** ``hace``: cuántos días tiene el último precio, si ya no es de hoy. ``son``: los alimentos ya preparados para «De dónde llega». Sin saber hasta dónde es ordinario un precio no se ofrece: nada diría cuál se enciende. */
export function prepara(doc, son, otras, { ahora }) {
  const de = (id) => doc.nodos.find((n) => n.id === id), puestos = son.map((a) => de(`consumo-${a.id}`));
  if (!son.length || son.some((a, i) => a.precio?.suele === undefined || puestos[i]?.suele === undefined)) return null;
  const l = son.map((a, i) => alimento(a, puestos[i], otras, { ahora, maxDias: de('vias')?.maxDias, manda: loQueManda(doc, a.id, N) }));
  const dia = l.map((a) => a.cuadros.at(-1).mayor?.hasta).filter(Boolean).sort().at(-1), fuentes = ['calor', 'vias', `abasto-${son[0].id}`, `precio-${son[0].id}`, `consumo-${son[0].id}`].map((id) => de(id)?.fuente).filter(Boolean);
  return { l, suben: losQueDestacan(doc, son, ahora), dia, hace: dia && dias(dia, ahora) > DE_HOY ? dias(dia, ahora) : 0, fuentes: [...new Map(fuentes.map((f) => [f.institucion, f])).values()], fechas: [...son[0].origen.semanas.slice(primera(N)), null], tope: Math.max(1, ...l.flatMap((a) => a.cuadros.flatMap((c) => PRECIOS.map((e) => c[e]?.v ?? 0)))) };
}

// --- Dónde está el problema -----------------------------------------------------------------------------------------------------

const elMayor = (l, de) => l.reduce((a, b) => (a && de(a) >= de(b) ? a : b), null);
/** Las noticias de un cuadro. Cada una compara cosas de la misma clase: de los precios encendidos, el más ``caro`` contra lo usual y el más ``barato``; y de lo que llega, la parte más grande que
 *  falta o que viene de donde la vía está cerrada; ``sobra``, lo que llegó de más, que no es un problema y por eso va al final. No hay una nota que mezcle grados, tantos por ciento y soles: habría que inventarla. */
export function noticia({ l }, k) {
  const todas = (es) => l.flatMap((a) => es.map((e) => ({ a, e, x: a.cuadros[k][e] })).filter(({ x }) => x?.luz));
  const precios = (luz) => todas(PRECIOS).filter(({ x }) => x.luz === luz);
  return {
    caro: elMayor(precios('mas'), ({ x }) => x.v),
    barato: elMayor(precios('menos'), ({ x }) => -x.v),
    llegada: elMayor(todas(['camino', 'llego']).filter(({ e, x }) => e === 'camino' || x.luz === 'menos'), ({ x }) => Math.abs(x.v)),
    sobra: elMayor(todas(['llego']).filter(({ x }) => x.luz === 'mas'), ({ x }) => x.v),
    chacra: todas(['chacra']),
  };
}

/** Quién estuvo más caro contra lo usual, semana por semana: las seguidas del mismo van juntas, con su ``pico``. Las semanas en que ninguno estuvo caro quedan en blanco. */
export function relevo(m) {
  const salen = [];
  m.fechas.forEach((_, k) => {
    const de = noticia(m, k).caro, u = salen.at(-1);
    if (!de) return;
    if (u?.id === de.a.id && u.hasta === k - 1) Object.assign(u, { hasta: k, alturas: [...u.alturas, de.x.v], ...(de.x.v >= u.v && { pico: k, v: de.x.v }) });
    else salen.push({ id: de.a.id, nombre: de.a.nombre, desde: k, hasta: k, pico: k, v: de.x.v, alturas: [de.x.v] });
  });
  return salen;
}

// --- De una semana a otra --------------------------------------------------------------------------------------------------------

const mezcla = (x, y, t) => x + (y - x) * t;
/** Donde no hay dato, el dibujo parte de nada: la vía y el calor solo se saben hoy, y aparecen al llegar. */
const QUIETA = { chacra: 0, camino: 0, llego: 0, mayor: 1, puesto: 1 };
/** Una estación a medio camino. Se enciende con su cifra, al pasar la mitad. */
function una(e, a, b, t) {
  const quieta = { v: QUIETA[e], luz: '' }, [x, y] = [a ?? quieta, b ?? quieta];
  return a || b ? { ...(b ?? a), luz: (t < 0.5 ? x : y).luz, v: mezcla(x.v, y.v, t) } : null;
}
/** El dibujo entre dos cuadros. Las cifras, en cambio, son siempre las de uno. */
export function entre({ cuadros }, k) {
  const i = Math.floor(k), a = cuadros[i], b = cuadros[i + 1];
  if (k === i || !b) return a;
  return Object.fromEntries(ESTACIONES.map((e) => [e, una(e, a[e], b[e], k - i)]));
}
