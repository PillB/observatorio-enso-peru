// El precio al por mayor de un alimento subió de golpe: qué pasó una semana después con otras verduras que subieron así, al lado de una semana cualquiera. La frase es la que
// firmó quien la revisó; el dibujo cuenta lo mismo con diez hilos que salen juntos y se abren. Ninguno habla del alimento que subió, porque de él no se sabe.
import { html } from '../../lib/dom.js';
import { MES, fechaCorta } from '../tiempo.js';
import { soles } from '../publico/alimentos-modelo.js';
import { conArticulo, conMayuscula, deSu } from './origen-nombres.js';

/** El aviso de ese alimento, si todavía vale: cuenta una semana y dura una semana. ``hoy``: el día de Lima. */
export const vigente = (avisos, id, hoy) => avisos?.find((x) => x.alimento === id && hoy <= x.hasta) ?? null;
const DIEZ = 10;
/** De cada diez, de arriba abajo: los que subieron, los que casi no cambiaron y los que bajaron. Enteros, y siempre diez. */
export function reparte(x) {
  const baja = Math.round(x.baja), sube = Math.min(DIEZ - baja, Math.round(x.sube));
  return [['sube', sube, ['subió', 'subieron']], ['igual', DIEZ - sube - baja, ['casi igual', 'casi igual']], ['baja', baja, ['bajó', 'bajaron']]].filter(([, cuantos]) => cuantos > 0);
}

// --- Los hilos ------------------------------------------------------------------------------------------------------------

/** En un cuadro de cien por cien: lo que mide un hilo, el aire entre dos, y cuánto se aparta cada grupo del de al lado al abrirse. */
const HILO = 6.2, AIRE = 1, APARTE = 14, PASO = HILO + AIRE;
const SALE = 22, LLEGA = 84, n = (v) => Math.round(v * 10) / 10;
/** Cada hilo con su grupo, la altura a la que sale y a la que llega. Salen juntos y centrados, como de un tubo; al final cada grupo queda por su lado. */
export function hilos(grupos) {
  const alto = DIEZ * PASO, base = (100 - alto) / 2, medio = (grupos.length - 1) / 2;
  return grupos.flatMap(([que, cuantos], g) => Array.from({ length: cuantos }, () => ({ que, aparta: (g - medio) * APARTE }))).map((h, i) => ({ que: h.que, de: base + i * PASO, a: base + i * PASO + h.aparta }));
}
const cinta = ({ que, de, a }) => html`<path class="alz-${que}" d="M0 ${n(de)}H${SALE}C52 ${n(de)} 52 ${n(a)} ${LLEGA} ${n(a)}H100V${n(a + HILO)}H${LLEGA}C52 ${n(a + HILO)} 52 ${n(de + HILO)} ${SALE} ${n(de + HILO)}H0Z"></path>`;
const enPalabras = (grupos) => grupos.map(([, k, [uno, varios]]) => `${k} ${k === 1 ? uno : varios}`);
/** ``abre``: de 0 a 1, hasta dónde van los hilos. ``k``: cuál de los dos dibujos es. */
function caso(titulo, x, abre, k) {
  const grupos = reparte(x), l = hilos(grupos), dice = enPalabras(grupos), medio = (que) => { const suyos = l.filter((h) => h.que === que); return n((suyos[0].a + suyos.at(-1).a + HILO) / 2); };
  return html`<div class="alz-caso"><p class="alz-rotulo" data-desde="1">${titulo}</p><svg class="alz-dibujo" role="img" aria-label="${titulo}, de cada 10: ${dice.join(', ')}."><svg width="55%" height="100%" viewBox="0 0 100 100" preserveAspectRatio="none"><defs><clipPath id="alz-${k}"><rect width="${n(100 * abre)}" height="100"></rect></clipPath></defs><g clip-path="url(#alz-${k})">${l.map(cinta)}</g></svg>${grupos.map(([que], g) => html`<text class="alz-cifra" x="58%" y="${medio(que)}%" dy="0.35em">${dice[g]}</text>`)}</svg></div>`;
}

// --- El aviso -------------------------------------------------------------------------------------------------------------

const veces = (v) => v.toLocaleString('es', { maximumFractionDigits: 1 });
/** Desde cuántas veces lo usual se dice que es mucho mayor que las que se contaron, que empiezan en una y media. */
const MUCHO = 2.5;
/** Hasta qué parte de las que se contaron es «casi ninguna». */
const CASI = 0.05;
/** Las tres frases que firmó Validación. Sin la cuenta (un documento de antes) no se compara. */
function lasOtras({ asi, casos, mitad }) {
  if (asi === 0) return ': ninguna de las otras llegó a tanto';
  if (asi <= CASI * casos) return ': casi ninguna de las otras llegó a tanto';
  return mitad ? `: la mitad de las otras no pasó de ${veces(mitad)} veces lo usual` : '';
}
/** De qué tamaño es al lado de las otras: con «un alza así» se creía que todas habían sido como esta. */
export function mayor({ salto, cuenta }, nombre) {
  return salto.veces >= MUCHO ? `El alza ${deSu(nombre)} es mucho mayor${lasOtras(cuenta)}.` : '';
}
/** ``precio``: el último al por mayor, en soles. Al lado del «88 % más» del puesto, «3,7 veces» solo no decía cuánto cuesta. El de la víspera no va. */
export const titulo = (x, nombre, precio) => `${conMayuscula(conArticulo(nombre))} subió de golpe al por mayor el ${fechaCorta(x.salto.fecha)}: llegó a ${veces(x.salto.veces)} veces lo usual${precio?.fecha >= x.salto.fecha ? `; el ${fechaCorta(precio.fecha)}, ${soles(precio.valor)} el kilo` : ''}.`;
/** ``abre``: cuánto van abiertos los hilos; null mientras se cuentan los días de antes, cuando el precio no había subido: su sitio queda, y nada salta. */
export function dibuja(x, nombre, abre = 1, precio = null) {
  return html`<div class="alz${abre === null ? ' alz-espera' : ''}" tabindex="-1"><p class="alz-titulo" data-desde="1"><b>${titulo(x, nombre, precio)}</b> ${mayor(x, nombre)}</p><p class="alz-titulo" data-desde="1">¿Qué pasó en otras verduras, de cada 10 veces?</p>
    <div class="alz-casos">${caso('A la semana de subir 50 % o más', { baja: x.despues.baja[0], sube: x.despues.sube[0] }, abre ?? 1, 0)}${caso('En una semana cualquiera', x.cualquiera, abre ?? 1, 1)}</div><p class="alz-frase" data-desde="1">${x.frase}</p></div>`;
}

// --- La tabla -------------------------------------------------------------------------------------------------------------

const mesDe = (f) => `${MES[Number(f.slice(5, 7)) - 1]} de ${f.slice(0, 4)}`;
const conRango = ([v, de, a]) => `${v} (de ${de} a ${a})`;
export function tabla({ despues: d, cualquiera: c, cuenta }) {
  return html`<table class="tb-tabla cad-tabla"><caption>Una semana después de ${cuenta.casos} alzas de golpe, en Lima: ${cuenta.verduras} verduras, de ${mesDe(cuenta.desde)} a ${mesDe(cuenta.hasta)}</caption><thead><tr><th scope="col">De cada 10</th><th scope="col" class="num">Bajó 10 % o más</th><th scope="col" class="num">Subió 10 % o más</th></tr></thead>
    <tbody><tr><th scope="row">Después de un alza de golpe</th><td class="num">${conRango(d.baja)}</td><td class="num">${conRango(d.sube)}</td></tr><tr><th scope="row">En una semana cualquiera</th><td class="num">${c.baja}</td><td class="num">${c.sube}</td></tr></tbody></table>
  <p data-desde="3">Un alza de golpe son dos días de mercado seguidos con el kilo al por mayor a una vez y media lo usual o más.</p>`;
}
