// «Dicho por autoridades»: quién, qué, en qué medio y cuándo. Solo dibuja. No está comprobado, y por eso no entra en ninguna cifra, color ni
// titular: se abre aparte y lo dice primero.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { enlace, hora } from './piezas.js';
import { caeEn } from './zoom-niveles.js';

export const botonDichos = (l) => (l.length ? html`<button type="button" class="tb-corta tb-dichos" data-dichos title="Según la prensa"><strong>Dicho por autoridades</strong> ${fmtNumber(l.length)}</button>` : '');

const dicho = (ahora) => (x) => html`<li data-id="${x.id}" data-cae="${caeEn(x.lugar)}"><strong>${x.quien}</strong>${x.lugar.codigo === 'PE' ? '' : html` <span class="tb-nota">${x.lugar.nombre}</span>`}<span class="tb-linea">«${enlace(x.enlace, x.titular) || x.titular}»</span><span class="tb-linea">${x.medio}, ${hora(x.hora, ahora)}</span></li>`;
export const detalleDichos = (l, ahora) => html`<p data-desde="2">Son titulares de prensa de los últimos tres días sobre lo que dijo o decidió una autoridad. No cambian ninguna cifra ni color del Tablero. La hora es la de la nota.</p><ul class="tb-lista-dichos">${l.map(dicho(ahora))}</ul>`;
