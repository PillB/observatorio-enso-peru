// «Todo el camino»: el dibujo. Cada alimento es una fila con dos tramos que no se tocan: lo que llega, en kilos, y lo que cuesta, en veces lo usual. Van separados porque ninguna cuenta dice
// cuánto de lo uno es de lo otro. El vidrio es siempre lo usual: lo que no lo llena, falta; lo que lo desborda, está de más.
import { html } from '../../lib/dom.js';
import { soles } from '../publico/alimentos-modelo.js';
import { fechaCorta, MES } from '../tiempo.js';
import { antes, bajo, CORTO, cifra, cuando, DE_QUE, despues, entera, entreDos, fecha, NOMBRE, pico } from './todo-dice.js';
import { entre, ESTACIONES, PRECIOS } from './todo-modelo.js';
import { banda, orilla as raya } from './viaje-vistas.js';

const oculto = (x) => (x ? html`<span class="visually-hidden">${x}</span>` : '');
const n1 = (v) => Math.round(v * 10) / 10;
/** Una estación mide 100 a lo ancho, que después se estiran; a lo alto, un píxel es un píxel. */
const E = 100, LLEGAN = ESTACIONES.filter((e) => !PRECIOS.includes(e));
/** Cuánto del alto de la fila es el tubo de lo que llega, y cuánto aire deja el precio más alto de las 26 semanas. */
const GRUESO = 0.56, AIRE = 4;

// --- Lo que llega ---------------------------------------------------------------------------------------------------------------

const BOCA = 2, SALE = 5, REJA = 3, CODO = 7;
/** La parte del tubo que sale de donde hace calor de más o de donde la vía está cerrada: una marca en la boca y, desde ahí, esa parte teñida. El alto es siempre kilos de cada 100. */
function marca({ v }, [tinte, filo], desde, y, g) {
  const alto = n1((g * Math.min(100, v)) / 100), x = desde + BOCA;
  return alto ? html`<rect class="${tinte}" x="${x}" y="${n1(y)}" width="${E - BOCA - CODO}" height="${alto}"/><rect class="${filo}" x="${x}" y="${n1(y - SALE)}" width="${REJA}" height="${n1(alto + SALE)}"/>` : '';
}
const DEL_CALOR = ['tod-calido', 'tod-calor'], DE_LA_LLUVIA = ['tod-mojado', 'tod-lluvia'], DE_LA_VIA = ['tod-cerrado', 'tod-reja'];
/** Abajo, desteñido, lo que viene de donde no hay dato. */
const enElCultivo = (x, y, g) => html`<rect class="tod-hay" x="0" y="${n1(y)}" width="${E}" height="${n1((g * (100 - x.nose)) / 100)}"/>${marca(x, x.es === 'lluvia' ? DE_LA_LLUVIA : DEL_CALOR, 0, y, g)}`;
/** Lo que llegó en cuatro semanas contra lo usual: el hueco va abajo y lo de más, arriba. */
function llego({ v, luz }, y, g) {
  const a = 2 * E - CODO, b = 2 * E + CODO, fin = 3 * E, d = (g * Math.min(Math.abs(v), 100)) / 100;
  if (d < 0.5) return '';
  const abajo = v < 0, y0 = abajo ? y + g : y, y1 = abajo ? y0 - d : y0 - d;
  return html`<path class="${abajo ? 'tod-hueco' : 'tod-demas'}${luz ? ' tod-luz' : ''}" d="${banda([[a, y0], [b, y1], [fin, y1]], [[a, y0], [b, y0], [fin, y0]])}"/>`;
}
/** De las semanas de antes no se sabe ni el calor ni las vías: ahí el tubo va desteñido, y no como si todo estuviera bien. */
function loQueLlega(x, alto) {
  const g = alto * GRUESO, y = (alto - g) / 2;
  return html`<svg class="tod-svg" height="${n1(alto)}" viewBox="0 0 ${3 * E} ${n1(alto)}" preserveAspectRatio="none" aria-hidden="true"><rect class="tod-vidrio" x="0" y="${n1(y)}" width="${3 * E}" height="${n1(g)}"/><rect class="tod-hay tod-nose" x="0" y="${n1(y)}" width="${E}" height="${n1(g)}"/><rect class="tod-hay${x.camino ? '' : ' tod-nose'}" x="${E}" y="${n1(y)}" width="${E}" height="${n1(g)}"/><rect class="tod-hay" x="${2 * E}" y="${n1(y)}" width="${E}" height="${n1(g)}"/>${x.chacra ? enElCultivo(x.chacra, y, g) : ''}${x.camino ? marca(x.camino, DE_LA_VIA, E, y, g) : ''}${x.llego ? llego(x.llego, y, g) : ''}</svg>`;
}

// --- Lo que cuesta --------------------------------------------------------------------------------------------------------------

/** El alto de lo usual: en la fila cabe el precio más alto de las 26 semanas, de cualquiera de los cinco, y la escala no cambia al pasar de una a otra. */
const usualEn = (alto, tope) => (alto - AIRE) / tope;
function loQueCuesta({ mayor, puesto }, alto, tope) {
  const k = usualEn(alto, tope) / 2, medio = alto / 2, [a, b] = [mayor?.v ?? 1, puesto?.v ?? 1], c = (a + b) / 2, fin = 2 * E;
  const orilla = (signo, de) => [[0, 1], [CODO * 2, a], [E - CODO * 2, a], [E, c], [E + CODO * 2, b], [fin, b]].map(([x, v]) => [x, medio + signo * k * de(v)]), parte = (l, desde) => l.slice(...(desde ? [3] : [0, 4]));
  const arriba = orilla(-1, (v) => Math.max(1, v)), abajo = orilla(1, (v) => Math.max(1, v)), techo = orilla(-1, (v) => Math.min(1, v)), piso = orilla(1, (v) => Math.min(1, v));
  const trozo = (x, d) => (x ? html`<path class="tod-sube${x.luz === 'mas' ? ' tod-luz' : ''}" d="${banda(parte(arriba, d), parte(abajo, d))}"/>${x.luz === 'mas' ? html`<path class="tod-filo" d="M${raya(parte(arriba, d))}M${raya(parte(abajo, d))}"/>` : ''}` : ''), hueco = (borde, dentro) => html`<path class="tod-baja" d="${banda(borde, dentro)}"/>`;
  return html`<svg class="tod-svg" height="${n1(alto)}" viewBox="0 0 ${fin} ${n1(alto)}" preserveAspectRatio="none" aria-hidden="true">${trozo(mayor, 0)}${trozo(puesto, 1)}<rect class="tod-usual" x="0" y="${n1(medio - k)}" width="${fin}" height="${n1(2 * k)}"/>${Math.min(a, b) < 1 ? html`${hueco([[0, medio - k], [fin, medio - k]], techo)}${hueco(piso, [[0, medio + k], [fin, medio + k]])}` : ''}</svg>`;
}

// --- Las filas -------------------------------------------------------------------------------------------------------------------

/** En un tubo angosto las rayas cruzan la cifra: ahí va sobre un fondo liso. */
const FINO = 1.5;
const enFino = (e, x) => (PRECIOS.includes(e) && x?.v < FINO ? ' tod-fino' : '');
/** Cada estación abre su parte del camino. En un teléfono queda la cifra, y lo demás está en la tabla. */
function estacion(a, e, x, { luego, manda }) {
  const pie = bajo(e, x);
  return html`<button type="button" class="tod-e tod-e-${e}${x?.luz ? ' tod-luz' : ''}${manda ? ' tod-manda' : ''}${enFino(e, x)}" data-estacion="${a.id}:${e}" data-nombre="${NOMBRE[e]}">${oculto(antes(a, e))}${x || luego ? html`<b>${cifra(e, x, luego)}</b>` : html`<b aria-hidden="true">${cifra(e, x)}</b>`}${oculto(entreDos(e, x))}${pie ? html`<small>${pie}</small>` : ''}${oculto(despues(x))}</button>`;
}
/** En un teléfono los soles no caben sobre su tubo: van al lado del nombre, los dos. Con uno solo, «S/ 5,92» se leía como el precio del que habla el titular. */
const enSoles = ({ mayor, puesto }) => (mayor?.soles && puesto?.soles ? html`<small class="tod-soles">mayorista ${soles(mayor.soles)}, puesto ${soles(puesto.soles)}</small>` : '');
/** ``k``: por dónde va el dibujo; las cifras son las del cuadro ``en``. ``alto``: los píxeles de cada fila. */
export function filas(m, { k, en }, { alto, noticia: { caro, llegada } }) {
  const manda = [caro, llegada].filter(Boolean).map((z) => `${z.a.id}:${z.e}`);
  const grupo = (a, l) => l.map((e) => estacion(a, e, a.cuadros[en][e], { luego: Boolean(a.cuadros.at(-1)[e]), manda: manda.includes(`${a.id}:${e}`) }));
  return html`<div class="tod-filas">${m.l.map((a) => { const x = entre(a, k); return html`<div class="tod-fila" role="group" aria-label="${a.nombre}"><b class="tod-nombre" aria-hidden="true">${a.nombre}${enSoles(a.cuadros[en])}</b><div class="tod-llega">${loQueLlega(x, alto)}${grupo(a, LLEGAN)}</div><div class="tod-cuesta">${loQueCuesta(x, alto, m.tope)}${grupo(a, PRECIOS)}</div></div>`; })}</div>`;
}
const DE = [['tod-llega', 'De la chacra a Lima', LLEGAN], ['tod-cuesta', 'Cuánto cuesta el kilo, contra lo usual', PRECIOS]];
/** ``deQue``: de una semana de la que no se sabe no se dice de qué es la cifra. */
const deQue = (dia, e) => html`<small class="tod-dia" data-desde="1">${dia}</small><small class="tod-que">${dia === 'sin dato' ? dia : DE_QUE[e]}</small>`;
export const cabeza = (m, en) => html`<div class="tod-fila tod-cabeza"><p class="tod-toque" data-desde="2">Toque un cuadro para ver el detalle</p>${DE.map(([clase, grupo, l]) => html`<div class="${clase}"><span class="tod-grupo">${grupo}</span>${l.map((e) => html`<span><b class="via-largo">${NOMBRE[e]}</b><b class="cha-corto">${CORTO[e]}</b> ${deQue(fecha(m, e, en), e)}</span>`)}</div>`)}</div>`;
export const clave = () => html`<p class="cad-clave" data-desde="1"><span><i class="tod-c-usual"></i>lo usual</span><span><i class="tod-c-luz"></i>fuera de lo ordinario para ese alimento</span><span data-desde="2"><i class="tod-c-hueco"></i>falta más de lo ordinario</span><span data-desde="1"><i class="tod-c-calido"></i>calor de más para el cultivo<span data-desde="2">; el de ahora cuenta para lo que se coseche después</span></span><span><i class="tod-c-cerrado"></i>vía cerrada</span><span><i class="tod-c-nose"></i>sin dato</span><span data-desde="2"><i class="tod-c-manda"></i>lo más fuerte</span></p>`;

// --- Las 26 semanas ---------------------------------------------------------------------------------------------------------------

/** Los meses bajo la raya del tiempo, cada uno donde empieza, y al final, hoy. Uno que dura una sola semana no cabe en un teléfono: se montaba en el que sigue («julago»). */
function meses({ fechas, hace, dia }) {
  const de = (f) => (f ? Number(f.slice(5, 7)) - 1 : null);
  const l = fechas.flatMap((f, k) => (!f ? [[k, hace ? fechaCorta(dia) : 'hoy']] : k === 0 || de(f) !== de(fechas[k - 1]) ? [[k, MES[de(f)]]] : []));
  return l.map(([k, dice], i) => html`<span${l[i + 1]?.[0] - k < 2 ? html` class="via-largo"` : ''} data-sitio-de="${k + 1}">${dice}</span>`);
}
/** Abajo, quién estuvo más caro cada semana y a cuántas veces lo usual: la historia, para quien no la pone a andar. Tocar un tramo lleva a su semana más alta; el de una sola semana, en un
 *  teléfono, es más angosto que un dedo: a ese se llega con la barra. */
const ALTO = 24;
/** Con menos semanas que esto, en un teléfono el nombre no cabe en su tramo: se dice en voz y se ve al tocarlo. El de hoy va siempre: sin él, dos de dos lectores creyeron que lo más caro de hoy
 *  era el último nombre que se leía. */
const LARGO = 4;
/** El nombre y su cifra van bajo la barra más alta, que es de la que hablan: al comienzo del tramo, «4,8 veces» se leía como de la primera semana. Si cae en la segunda mitad, terminan ahí; y los de
 *  hoy, en pocas semanas, terminan siempre con la raya: más allá no hay sitio. */
function bajoSuPico({ desde, hasta, pico: k, alturas: { length: n } }, ultima) {
  const i = k - desde, der = 2 * i + 1 >= n;
  return hasta === ultima && n < LARGO ? { lado: 'der', en: 0 } : { lado: der ? 'der' : 'izq', en: Math.round((100 * (der ? n - i - 1 : i)) / n) };
}
function tramo(r, m) {
  const ancho = r.alturas.length, alta = (v) => n1((ALTO * v) / m.tope), sitio = `${r.desde + 1} / ${r.hasta + 2}`, ultima = m.fechas.length - 1, { lado, en } = bajoSuPico(r, ultima);
  const dentro = html`<svg height="${ALTO}" viewBox="0 0 ${ancho} ${ALTO}" preserveAspectRatio="none" aria-hidden="true">${r.alturas.map((v, i) => html`<rect${i === r.pico - r.desde ? html` class="tod-pico"` : ''} x="${i + 0.04}" y="${n1(ALTO - alta(v))}" width="0.92" height="${alta(v)}"/>`)}</svg><span class="tod-quien${ancho < LARGO && r.hasta < ultima ? ' tod-corto' : ''}" data-lado="${lado}" data-en="${en}"><b>${r.nombre}</b>${oculto(', hasta')} <i>${pico(r)}</i>${oculto(` lo usual. ${cuando(m, r.pico)}`)}</span>`;
  return ancho > 1 ? html`<button type="button" class="tod-tramo" data-pico="${r.pico}" data-sitio-de="${sitio}">${dentro}</button>` : html`<div class="tod-tramo" data-sitio-de="${sitio}">${dentro}</div>`;
}
export function tiempo(m, relevos, { en, corre }, quieto) {
  const ultimo = m.fechas.length - 1;
  return html`<div class="tod-tiempo"><div class="cad-botones">${quieto ? '' : html`<button type="button" class="tb-btn tb-btn-1" data-paseo="corre">${corre ? 'Parar' : '▶ Ver cómo pasó'}</button>`}<b class="tod-va" aria-hidden="true">${cuando(m, en)}</b></div>
    <div class="tod-regla" data-cuadros="${m.fechas.length}"><p class="tod-de" data-desde="1">El más caro contra lo usual, semana por semana</p><div class="tod-relevo">${relevos.map((r) => tramo(r, m))}</div>
    <input type="range" name="paseo" aria-label="Semana" min="0" max="${ultimo}" value="${en}" aria-valuetext="${cuando(m, en)}"><div class="tod-meses" aria-hidden="true">${meses(m)}</div></div></div>`;
}

/** Lo mismo en letras: con la letra al doble, en un teléfono es lo que se ve. */
export const tabla = (m, en) => html`<table class="tb-tabla tod-tabla"><thead><tr><th scope="col">Alimento</th>${ESTACIONES.map((e) => html`<th scope="col">${NOMBRE[e]}</th>`)}</tr></thead><tbody>${m.l.map((a) => html`<tr><th scope="row">${a.nombre}</th>${ESTACIONES.map((e) => html`<td>${entera(e, a.cuadros[en][e])}</td>`)}</tr>`)}</tbody></table>`;
