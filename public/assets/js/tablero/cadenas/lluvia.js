// «En la chacra», la lluvia: la vista. Las cuentas son de lluvia-modelo.js, las frases de lluvia-dice.js y el dibujo de lluvia-vistas.js. Aquí los años se cuentan mes a mes.
import { html } from '../../lib/dom.js';
import { enlace } from '../piezas.js';
import { fechaCorta } from '../tiempo.js';
import { enLosOtros, enVoz, esteAnio, milimetros, pregunta, regla, titular, ventana } from './lluvia-dice.js';
import { MESES, pasoLaRaya } from './lluvia-modelo.js';
import { clave, filas, tabla } from './lluvia-vistas.js';
import { vencido } from './origen-caminos.js';
import { cuenta, para } from './reloj.js';

/** Los catorce meses, en menos de cinco segundos (efectos.md, regla 2). */
const TODO = 4600, DIA = 864e5, VENCE = 21;
/** ``k``: hasta qué mes va el dibujo. */
export const QUIETO = Object.freeze({ k: MESES, corre: false });
export const elegido = (e) => e.lluvia.l.find((f) => f.id === e.alimento) ?? e.lluvia.l[0];

/** Una gota solo si este año ya pasó la raya: entonces es una noticia, como el termómetro del calor. */
export const GOTA = html`<svg class="cha-t llu-gota-i" viewBox="0 0 12 16" aria-hidden="true"><path d="M6 1C9 6 11 8 11 11a5 5 0 0 1-10 0C1 8 3 6 6 1Z"></path></svg>`;
export const pestana = (e) => (f) => html`<button type="button" data-alimento="${f.id}" aria-pressed="${String(f.id === e.alimento)}">${f.nombre}${pasoLaRaya(f) ? html` ${GOTA}<span class="visually-hidden"> Con lluvia fuerte este año</span>` : ''}</button>`;

const mandos = (e) => html`<div class="cad-botones"><button type="button" class="tb-btn tb-btn-1" data-anos="corre">${e.anos.corre ? 'Parar' : '▶ Ver los años mes a mes'}</button></div>`;
/** Para quien no ve la pantalla. Es lo mismo mientras se cuenta: no hay nada nuevo que oír. */
const enTexto = (f) => [`${titular(f).join(': ')}.`, regla(f), enLosOtros(f), ...f.filas.map((x) => enVoz(x, f)), esteAnio(f)].filter(Boolean).join(' ');
/** ``alto``: los píxeles de cada año. ``quieto``: la persona pidió que nada se mueva. ``canal``: el del riego, si esos días casi no lleva agua; va aparte y debajo. */
export function pagina(e, { alto, letra, quieto, canal = '', ahora = Date.now() }) {
  const f = elegido(e), { r } = f, [grande, cifra] = titular(f), hasta = r.ahora.hasta, dice = esteAnio(f);
  const viejo = vencido({ fecha: hasta }, VENCE, ahora) ? html` <span class="cad-hace">hace ${Math.floor((ahora - Date.parse(`${hasta}T05:00:00Z`)) / DIA)} días</span>` : '';
  return html`<section class="tb-panel cad-panel llu-panel"><div class="cad-dice"><p class="cad-semana" data-desde="1">Lluvia hasta el ${fechaCorta(hasta)}${viejo}</p><h2 class="cad-pregunta">${pregunta(f)}</h2><p class="cad-respuesta" data-desde="1"><strong>${grande}:</strong> ${cifra}.</p><p class="cad-segunda" data-desde="1"><strong>${regla(f)}</strong> ${enLosOtros(f)}</p></div><p class="visually-hidden" role="status" data-desde="1">${enTexto(f)}</p>
    ${filas(f, e.anos, { alto, letra })}${clave(f)}
    <div class="llu-pie">${quieto ? '' : mandos(e)}${dice ? html`<p class="cad-viene" data-desde="1">${f.ahora.suma === null ? '' : html`<b>${r.ahora.ano}.</b> `}${dice}</p>` : ''}</div></section>${canal}
  <details class="cad-datos"><summary>La tabla y cómo se cuenta</summary>${tabla(f)}<p data-desde="3">Los otros ${r.secos.anos} años desde ${r.desde} tuvieron ${milimetros(r.secos.semanas.at(-1))} o menos de ${ventana(r)}. Lo usual de cada mes es el promedio de los tres años de antes sin lluvia fuerte, o de los que haya. Con esto no se calcula la cosecha de otro año. La lluvia se estima con satélite en los campos de ${f.nombre.toLowerCase()} de ${r.nombre}; la cosecha es la de todo el Perú.</p></details>
  <p class="tb-nota" data-desde="1">Fuente: lluvia, ${enlace(r.fuenteLluvia.url, r.fuenteLluvia.institucion)}; cosecha, ${enlace(r.fuenteCosecha.url, r.fuenteCosecha.institucion)}.</p>`;
}

// --- Los meses ------------------------------------------------------------------------------------------------------------

/** Por qué mes va a los ``ms`` de empezar. Al final queda entero. */
export const aLos = (ms) => (ms >= TODO ? QUIETO : { k: (MESES * ms) / TODO, corre: true });
export const aQuieto = (e) => { para(e); e.anos = QUIETO; };
/** El mismo botón cuenta y para: al parar queda entero, que es lo que dice el título. */
export function alTocar(e, pinta, reloj) {
  if (e.anos.corre) { aQuieto(e); pinta(); } else cuenta(e, (ms) => { e.anos = aLos(ms); return e.anos.corre; }, pinta, reloj);
}
