// Cuando llega menos de un alimento: cuánto más arriba suele estar el precio a la semana siguiente, y en cuánto se apaga.
import { html } from '../../lib/dom.js';
import { enlace } from '../piezas.js';

/** Al limón no le toca: saltó por otra cosa, y ahí se leería como su pronóstico. */
const NO_VA = ['limon'];
/** Las cuatro semanas son las de una falta que dura una sola. Al lado de uno que sigue corto, la línea que baja diría que el suyo ya va a bajar. */
const sigueCorto = (cambios, menos) => cambios.some((c) => c === null || c <= -menos);

// --- El dibujo --------------------------------------------------------------------------------------------------------------

/** El precio contra el de antes de la falta, a una, dos, tres y cuatro semanas. ``PX``: lo que mide un 1 %. Va sin cifras: la que se puede decir es la de la frase. */
const PX = 7, PASO = 46, FALTA = 78, ARRIBA = 6, PIE = 18;
const en = (k) => FALTA + k * PASO, redondo = (v) => Number(v.toFixed(1));
/** Un tramo parejo por semana: nadie midió lo que pasa dentro de cada una. */
function dibujo({ semanas }) {
  const [abajo, tope] = [Math.min(...semanas.map((s) => s.rango[0])), Math.max(...semanas.map((s) => s.rango[1]))], y = (v) => redondo(ARRIBA + PX * (tope - v)), suelo = y(abajo) + PIE, ancho = en(semanas.length);
  const franja = ({ rango: [de, a] }, k) => html`<rect class="men-rango" x="${en(k)}" y="${y(a)}" width="${PASO}" height="${redondo(PX * (a - de))}"/>`;
  const linea = semanas.map(({ valor }, k) => `V${y(valor)}H${en(k + 1)}`).join('');
  return html`<svg class="men-dibujo" viewBox="0 0 ${ancho} ${suelo + 4}" width="${ancho}" aria-hidden="true" focusable="false">${semanas.map(franja)}<path class="men-base" d="M0 ${y(0)}H${ancho}"/><path class="men-precio" d="M0 ${y(0)}H${FALTA}${linea}"/>
    <text x="0" y="${y(0) - 7}">el precio</text><text x="0" y="${suelo}">llega menos</text>${semanas.map((_, k) => html`<text class="men-semana" x="${en(k) + PASO / 2}" y="${suelo}">${k ? k + 1 : '1 sem.'}</text>`)}</svg>`;
}

// --- En la página ---------------------------------------------------------------------------------------------------------------

const anos = ({ desde, hasta }) => `de ${desde.slice(0, 4)} a ${hasta.slice(0, 4)}`;
/** ``cambios``: cuánto menos llegó en la última semana y en las cuatro últimas. Las dos frases van siempre juntas: la primera sola diría que el precio se queda arriba. */
export function cuandoMenos(x, id, cambios) {
  if (!x || NO_VA.includes(id)) return '';
  const seDibuja = !sigueCorto(cambios, x.menos);
  return html`<div class="cad-menos-llega" data-desde="2"><h3>Otras ${x.verduras} verduras: cuando llega menos</h3>${seDibuja ? dibujo(x) : ''}<p data-desde="2">${x.frase} ${x.vuelve.frase} <small>${enlace(x.fuente.url, x.fuente.institucion)}, ${anos(x)}.</small></p>${seDibuja ? html`<p class="cad-clave" data-desde="2"><span><i class="men-c-antes"></i>el precio de antes de la falta</span><span><i class="men-c-rango"></i>margen del promedio</span></p>` : ''}</div>`;
}
