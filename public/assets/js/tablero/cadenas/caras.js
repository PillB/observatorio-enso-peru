// Un alimento que lleva un mes al doble de lo usual: dónde estaba el precio, seis meses después, las otras veces que una verdura costó así. Es una cuenta de lo que pasó, y no dice cuándo volverá este.
import { html } from '../../lib/dom.js';
import { enlace } from '../piezas.js';

// --- El dibujo --------------------------------------------------------------------------------------------------------------

/** Una marca por vez, quieta. De a cinco por columna, para contarlas de un vistazo. */
const ALTO = 5, PASO = 11, LADO = 9;
const marcas = (n) => html`<svg viewBox="0 0 ${Math.ceil(n / ALTO) * PASO - (PASO - LADO)} ${ALTO * PASO - (PASO - LADO)}" width="${Math.ceil(n / ALTO) * PASO - (PASO - LADO)}" aria-hidden="true" focusable="false">${Array.from({ length: n }, (_, k) => html`<rect x="${Math.floor(k / ALTO) * PASO}" y="${(k % ALTO) * PASO}" width="${LADO}" height="${LADO}" rx="1.5"/>`)}</svg>`;
/** Las que volvieron, las que seguían al doble y, en medio, las demás: suman todas. */
const grupos = ({ casos, usualOMenos: si, alDoble: no }) => [['si', si, 'lo de siempre o menos'], ['medio', casos - si - no, 'más que eso, sin llegar al doble'], ['no', no, 'el doble o más']].filter(([, n]) => n > 0);
const dibujo = (todas) => html`<ul class="car-dibujo" data-desde="2">${grupos(todas).map(([clase, n, que]) => html`<li class="car-${clase}">${marcas(n)}<span><b>${n}</b> ${que}</span></li>`)}</ul>`;

// --- En la página ---------------------------------------------------------------------------------------------------------------

/** ``hoy``: lo que se cuenta vale seis meses desde que empezó. Las tres primeras van siempre juntas y del mismo tamaño: las que tardan en crecer vuelven más despacio, y casi todas se contaron con un El Niño más débil; sin eso la primera tranquiliza de más. */
export function cuandoCaro(caras, id, hoy) {
  const x = (caras ?? []).find((c) => c.id === id && hoy <= c.seisMeses);
  if (!x) return '';
  const { todas, lentas, nino, ultimas } = x.frases;
  return html`<div class="cad-caras" data-desde="2"><h3>Otras ${x.todas.casos} veces al doble de lo usual, seis meses después</h3>${dibujo(x.todas)}<p data-desde="2">${[todas, lentas].filter(Boolean).join(' ')}</p><p data-desde="2">${nino}</p><p data-desde="2"><small>${ultimas} ${x.fuentes.map((f, i) => html`${i ? '; ' : ''}${enlace(f.url, f.institucion)}`)}.</small></p></div>`;
}
