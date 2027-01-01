// «El Niño en 2027», cuánto tardó en volver cada cosa en otros El Niño. Todo ya pasó: el eje cuenta años desde el golpe, sin fechas, para que no se lea como lo que viene.
import { html } from '../../lib/dom.js';
import { lista } from '../publico/alimentos-modelo.js';
import { susFuentes } from './adapta.js';
import { entera } from './arrastre-dice.js';

/** «La pesca de anchoveta», sin para qué: cada vez se contó con su cuadro, y el resto del nombre cambia. */
const deQue = ({ que }) => que.replace(/(,| para ).*/u, '');
/** Lo que volvió dos veces, una pronto y otra tarde, va seguido: con otra cosa en medio, la primera se leía sola. Solo se mueve entre los que tardaron lo mismo. */
function juntos(l) {
  const sitio = (r) => l.findIndex((o) => o.estado === r.estado && o.meses === r.meses), otraVez = (r) => l.some((o) => deQue(o) === deQue(r) && o.meses > r.meses);
  return l.toSorted((a, b) => sitio(a) - sitio(b) || otraVez(a) - otraVez(b));
}
/** ``null``: sin firma o ya vencido. El documento ya lo quita; si la página sigue abierta desde antes, lo quita ella. */
export function prepara({ vuelta }, hoy) {
  const [d] = vuelta ?? [];
  return d?.firma && hoy <= d.vence.fecha ? { l: juntos(d.renglones) } : null;
}

// --- Lo que se dice -----------------------------------------------------------------------------------------------------------------

const ANO = 12, NUMEROS = ['', 'un año', 'dos años', 'tres años', 'cuatro años', 'cinco años'];
export const cuanto = (meses) => (meses % ANO ? null : NUMEROS[meses / ANO]) ?? `${meses} meses`;
const de = (l, estado) => l.filter((r) => r.estado === estado);
const mayuscula = (t) => t[0].toUpperCase() + t.slice(1), sonVarios = ({ que }) => /^l[oa]s /iu.test(que);
const ANOS = / años$/;
const alCabo = (meses) => `a los ${cuanto(meses).replace(/^un año$/, '12 meses')}`;
/** Cuánto tardó lo que antes volvió y, si algo que volvió tardó más, cuánto: con lo primero solo, se leía que en un año vuelve todo. */
export function titular({ l }) {
  const volvio = de(l, 'volvio'), [uno, mucho] = [Math.min, Math.max].map((f) => f(...volvio.map((r) => r.meses))), tarde = volvio.find((r) => r.meses === mucho);
  return !volvio.length ? 'Después de otros El Niño, nada de esto había vuelto.' : html`Después de otros El Niño, lo que más rápido volvió tardó <strong>${cuanto(uno)}</strong>.${mucho > uno ? html` ${deQue(tarde)} ${sonVarios(tarde) ? 'llegaron' : 'llegó'} a tardar <strong>${cuanto(mucho).replace(ANOS, '')}</strong>.` : ''}`;
}
/** Las palabras firmadas de cada renglón: «seguían así los precios» no dice si altos o bajos, ni «no vuelve» que se perdió. El que no tiene las suyas no entra en la línea; su vara lo dice igual. */
const CON_SUS_PALABRAS = {
  sigue: { precios: 'los precios seguían más altos que sin El Niño', hogares: 'los hogares pobres que se inundaron seguían ganando menos' },
  'no-vuelve': { poechos: 'el espacio que perdió el reservorio Poechos no vuelve' },
};
/** Lo que seguía mal, una frase por cada cuántos años y en el orden en que vienen, y lo que no vuelve. «A los dos años… A los tres…»: la segunda ya no repite «años». */
export function loQueSigue({ l }) {
  const suyos = (k) => de(l, k).filter((r) => CON_SUS_PALABRAS[k][r.id]), dicen = (k, x) => lista(x.map((r) => CON_SUS_PALABRAS[k][r.id])), sigue = suyos('sigue'), nunca = suyos('no-vuelve');
  const tiempos = [...new Set(sigue.map((r) => r.meses))], cabo = (meses, i) => (i && ANOS.test(alCabo(tiempos[i - 1])) ? alCabo(meses).replace(ANOS, '') : alCabo(meses));
  return [...tiempos.map((meses, i) => `${cabo(meses, i)}, ${dicen('sigue', sigue.filter((r) => r.meses === meses))}`), dicen('no-vuelve', nunca)].filter(Boolean).map((t) => `${mayuscula(t)}.`).join(' ');
}
/** Qué le pasó, al final de su vara. */
const FIN = { volvio: (r) => `volvió en ${cuanto(r.meses)}`, sigue: (r) => `${alCabo(r.meses)} seguía así`, 'no-vuelve': () => 'no vuelve' };
/** No todas se cuentan desde lo mismo, y cada vara lo dice. */
const DESDE = { golpe: 'desde el golpe', empieza: 'desde que El Niño empieza' };
/** En qué El Niño, y dónde si no fue en todo el país. */
const cuando = ({ evento, lugar }) => [evento, lugar === 'Perú' ? '' : lugar].filter(Boolean).join(', ');

// --- El dibujo ----------------------------------------------------------------------------------------------------------------------

/** Un año de más después del último que se miró: ahí va lo que dice cada vara al terminar. */
export const losAnos = ({ l }) => Math.ceil(Math.max(ANO, ...l.map((r) => r.meses ?? 0)) / ANO) + 1;
const n1 = (v) => `${Math.round(v * 10) / 10}%`;
const ALTO = 26, MEDIO = ALTO / 2;
/** Al final de la vara: volvió, con su marca; seguía así, y se deshace, porque nadie miró después; o no vuelve, y sigue de largo. */
const PUNTA = {
  volvio: (x) => html`<svg x="${x}" y="${MEDIO}" class="vue-punta"><circle class="vue-volvio" r="10"/><path class="vue-marca" d="M-4.5 0.5L-1.5 3.8L4.8 -3.4"/></svg>`,
  sigue: (x) => html`<svg x="${x}" y="0" class="vue-punta">${[0, 1, 2, 3].map((k) => html`<rect class="vue-mal" x="${3 + k * 8}" y="4" width="${6 - k}" height="${ALTO - 8}" fill-opacity="${[0.7, 0.5, 0.3, 0.15][k]}"/>`)}</svg>`,
  'no-vuelve': () => html`<svg x="100%" y="${MEDIO}" class="vue-punta"><path class="vue-mal" d="M-12 -${MEDIO}L0 0L-12 ${MEDIO}Z"/></svg>`,
};
/** La que no vuelve llega hasta donde empieza su flecha: con el ancho en partes de cien, en un teléfono le tapaba la punta. */
const DE_LARGO = html`<svg class="vue-de-largo" x="-11" y="4" width="100%" height="${ALTO - 8}"><rect class="vue-mal" x="11" width="100%" height="100%"/></svg>`;
/** Dónde empieza lo que dice al terminar: después de su punta. */
const LUGAR = { volvio: 16, sigue: 42 };
/** ``hasta``: por dónde va la cuenta, de 0 a 12. Lo que no ha llegado va tapado. */
function vara(r, anos, { hasta }, ancha) {
  const fin = r.meses ? (r.meses / (anos * ANO)) * 100 : 100, letra = (x, clase, t) => html`<svg x="${x}" class="vue-punta"><text class="${clase}" y="${MEDIO}" dy="0.35em">${t}</text></svg>`;
  return html`<svg class="vue-vara" height="${ALTO}" aria-hidden="true">${Array.from({ length: anos - 1 }, (_, i) => html`<line class="dur-raya" x1="${n1(((i + 1) / anos) * 100)}" x2="${n1(((i + 1) / anos) * 100)}" y1="0" y2="${ALTO}"/>`)}
    ${r.meses ? html`<rect class="vue-mal" x="0" y="4" width="${n1(fin)}" height="${ALTO - 8}"/>` : DE_LARGO}${PUNTA[r.estado](n1(fin))}${ancha ? html`${letra('0.6%', 'vue-dentro', r.meses ? DESDE[r.desde] : FIN[r.estado](r))}${r.meses ? html`<svg x="${n1(fin)}" class="vue-punta"><text class="vue-fuera" x="${LUGAR[r.estado]}" y="${MEDIO}" dy="0.35em">${FIN[r.estado](r)}</text></svg>` : ''}` : ''}${hasta < ANO ? html`<rect class="vue-velo" x="${n1((hasta / ANO) * 100)}" width="100%" height="100%"/>` : ''}</svg>`;
}
const renglon = (r, anos, va, ancha) => html`<li class="vue-fila"><div class="vue-que"><h4>${r.que}</h4><small>${cuando(r)}</small><span class="${ancha ? 'visually-hidden' : 'vue-cuanto'}">${mayuscula(FIN[r.estado](r))}${r.desde ? `, ${DESDE[r.desde]}` : ''}.</span></div><div>${vara(r, anos, va, ancha)}<p class="vue-dice"><span data-desde="2">${entera(r.dice)} </span><small>${susFuentes(r.fuentes)}</small></p></div></li>`;
/** Que vuelvan las toneladas no dice que volvieran el trabajo o lo que se ganaba. */
const enToneladas = ({ dice }) => /toneladas/.test(dice);
/** En el orden en que vienen: de lo que volvió primero a lo que no vuelve. */
const GRUPOS = [['volvio', 'Volvió'], ['sigue', 'Seguía así la última vez que se miró'], ['no-vuelve', 'No vuelve']];
const grupo = (l, [estado, dice], ...mas) => { const suyos = de(l, estado); return suyos.length ? html`<section class="vue-grupo"><h3>${dice}${estado === 'volvio' && suyos.every(enToneladas) ? ', en toneladas' : ''}</h3><ul>${suyos.map((r) => renglon(r, ...mas))}</ul></section>` : ''; };
const eje = (anos) => html`<svg class="vue-eje" aria-hidden="true">${Array.from({ length: anos - 1 }, (_, i) => html`<text class="dur-mes" x="${n1(((i + 1) / anos) * 100)}" y="1em" text-anchor="middle">${i ? `${i + 1} años` : '1 año'}</text>`)}</svg>`;

/** ``dura``: el mismo reloj de las otras dos partes de «El Niño en 2027». */
export function pagina(e, { ancha, quieto }) {
  const { l } = e.vuelta, anos = losAnos(e.vuelta), sigue = loQueSigue(e.vuelta);
  return html`<section class="tb-panel cad-panel vue-panel${ancha ? ' vue-echada' : ''}"><div class="cad-dice"><h2 class="cad-pregunta">¿Cuánto tardó en volver cada cosa en otros El Niño?</h2><p class="cad-respuesta" data-desde="1">${titular(e.vuelta)}</p>${sigue ? html`<p class="cad-segunda" data-desde="1">${sigue}</p>` : ''}</div>
    <div class="vue-arriba">${quieto ? html`<span></span>` : html`<button type="button" class="tb-btn tb-btn-1" data-dura="ano">${e.dura.corre ? 'Ver todo' : '▶ Ver año por año'}</button>`}${eje(anos)}</div>${GRUPOS.map((g) => grupo(l, g, anos, e.dura, ancha))}</section>`;
}
