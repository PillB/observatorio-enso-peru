// «En el camino»: la vista. La cuenta es de viaje-modelo.js, las frases de viaje-dice.js y el dibujo de viaje-vistas.js. Aquí se abren y se cierran las dos llaves.
import { html } from '../../lib/dom.js';
import { enlace } from '../piezas.js';
import { fechaCorta } from '../tiempo.js';
import { MAPA } from './mapa-de.js';
import { aviso, deQuien } from './origen-caminos.js';
import { cuenta, para } from './reloj.js';
import { delKilo, enVoz, gris, pregunta, segunda, sinVuelta, titular } from './viaje-dice.js';
import { centimos, suma } from './viaje-modelo.js';
import { escala, kilo, maquina, tabla } from './viaje-vistas.js';

/** Lo que tarda una llave, y la pausa entre una y otra al contarse. Todo junto, menos de tres segundos (efectos.md, regla 2). */
const LLAVE = 700, PAUSA = 450;
const ABIERTAS = Object.freeze({ via: 1, diesel: 1 });
/** Así se abre: las dos cosas están pasando. ``via`` y ``diesel`` son el dibujo, que se mueve; ``hacia``, lo que se lee, que cambia de una vez. */
export const QUIETO = Object.freeze({ ...ABIERTAS, hacia: ABIERTAS, corre: false, origen: '' });

export const elegido = (e) => e.viaje.l.find((f) => f.id === e.alimento) ?? e.viaje.l[0];
/** De dónde sale el camión: el que se escogió o, si no, el que más manda. */
export const suOrigen = (e) => { const { origenes: l } = elegido(e); return l.find((o) => o.lugar === e.llaves.origen) ?? l[0]; };

// --- La página ------------------------------------------------------------------------------------------------------------

const grupo = (nombre, l) => html`<div class="tb-periodo" role="group" aria-label="${nombre}">${l}</div>`;
export const alimentos = (e) => grupo('Alimento', e.viaje.l.map((f) => html`<button type="button" data-alimento="${f.id}" aria-pressed="${String(f === elegido(e))}">${f.nombre}</button>`));
/** De dónde sale el camión. Con un solo origen no se ofrece escoger. */
export const salidas = (e) => { const { origenes: l } = elegido(e); return l.length > 1 ? grupo('De dónde sale el camión', l.map((o) => html`<button type="button" data-salida="${o.lugar}" aria-pressed="${String(o === suOrigen(e))}">${o.nombre}</button>`)) : ''; };
const boton = ({ llaves: { hacia } }, que, texto) => html`<button type="button" data-llave="${que}" aria-pressed="${String(hacia[que] === 1)}">${texto}</button>`;
/** El mismo botón al contar y al parar: si fuera otro, al tocarlo se perdería el foco. Las llaves se ven en los tubos; estas dos son las mismas para el teclado y para quien no ve
 *  el dibujo, y al llegar a una se marca la de su tubo (cadenas.css). Con las cuatro a la vista, nadie sabía si hacían lo mismo. */
function mandos(e, v, quieto) {
  const ver = quieto || v.sola ? '' : html`<button type="button" class="tb-btn tb-btn-1" data-junta="corre">${e.llaves.corre ? 'Parar' : '▶ Ver cómo se juntan'}</button>`;
  return html`<div class="visually-hidden via-teclas">${grupo('Qué está pasando', [boton(e, 'via', 'Camino largo'), v.sola ? '' : boton(e, 'diesel', 'Diésel caro')])}</div>${ver ? html`<div class="cad-botones">${ver}</div>` : ''}`;
}
/** Lo que oye quien no ve la pantalla cambia al llegar. */
function alOido(e, v, x, f) {
  if (!e.llaves.corre) e.oidoViaje = enVoz(v, x, f, suOrigen(e), e.viaje.cima);
  return e.oidoViaje;
}
/** Con una sola causa, la llave del diésel no está y no cuenta. */
const sinDiesel = (v, x) => (v.sola ? { ...x, diesel: 0 } : x);
const deVias = (vias, antes) => (vias ? html`${antes}cortes, ${enlace(vias.url, vias.institucion)}` : '');
const fuentes = ({ fuentes: { diesel, vias } }) => html`<p class="tb-nota" data-desde="1">Fuente: ${enlace(diesel.url, diesel.institucion)}${deVias(vias, '; ')}; kilómetros, ${MAPA}.</p>`;
/** Un alimento sin vuelta que dar: lo que pasa, de quién depende y por dónde seguir mirando. */
function sinDibujo(e, f) {
  const { pregunta: p, grande, cifra, demas } = sinVuelta(f), x = f.cortes && { quien: deQuien(f.cortes, f.nombre), ...aviso(f.cortes, f.nombre) };
  return html`<section class="tb-panel cad-panel via-panel"><div class="cad-dice"><p class="cad-semana" data-desde="1">Vías al ${fechaCorta(f.fecha)}</p><h2 class="cad-pregunta">${p}</h2><p class="cad-respuesta" data-desde="1"><strong>${grande}:</strong> ${cifra}.</p>${x ? html`<p class="cad-segunda" data-desde="1"><strong>${x.quien}. ${demas}</strong> <span data-desde="2">${x.donde}</span></p>` : ''}</div>
    <p class="visually-hidden" role="status" data-desde="1">${grande}: ${cifra}. ${x ? `${x.quien}. ${demas}` : ''}</p><div class="via-mas"><button type="button" class="tb-btn tb-btn-1" data-vista="origen">Ver de dónde llega</button></div></section>${e.fuentes.vias ? html`<p class="tb-nota" data-desde="1">Fuente: ${deVias(e.fuentes.vias, '')}; caminos, ${MAPA}.</p>` : ''}`;
}
/** ``alto``: los píxeles que hay para el dibujo. ``aire``: los que pide el letrero de cada tubo. ``quieto``: la persona pidió que nada se mueva. */
export function pagina(e, { alto, aire, ancha, quieto }) {
  const f = elegido(e);
  if (!f.origenes.length) return sinDibujo(e, f);
  const o = suOrigen(e), v = o.viaje, abre = sinDiesel(v, e.llaves), x = sinDiesel(v, e.llaves.hacia), [grande, cifra] = titular(v, x);
  return html`<section class="tb-panel cad-panel via-panel"><div class="cad-dice"><p class="cad-semana" data-desde="1">Vías al ${fechaCorta(f.fecha)}</p><h2 class="cad-pregunta">${pregunta(o, x)}</h2><p class="cad-respuesta" data-desde="1"><strong>${grande}:</strong> ${cifra}.</p><p class="cad-segunda" data-desde="1"><strong>${segunda(v, x, f, o)}</strong> <span data-desde="2">${gris(v, x, f, o, e.viaje.cima)}</span></p></div><p class="visually-hidden" role="status" data-desde="1">${alOido(e, v, x, f)}</p>
    ${maquina(v, o, abre, { k: escala(v, { alto, aire }), aire, ancha })}${!ancha && suma(v, abre).extra ? html`<p class="cad-clave" data-desde="1"><span><i class="via-c-extra"></i>los kilómetros de más, al precio nuevo</span></p>` : ''}
    <div class="via-pie">${mandos(e, v, quieto)}${f.kilo ? kilo(centimos(v, x), f.kilo.valor, delKilo(f)) : ''}</div></section>
  <details class="cad-datos"><summary>La tabla y cómo se cuenta</summary>${tabla(v, o)}<p data-desde="3">El gasto es kilómetros por precio del galón: por eso juntos suman más que cada uno por su lado. Los céntimos cambian según el camión y si vuelve vacío. El camino de siempre es el más rápido en el mapa de carreteras; el largo, el más rápido sin la vía cerrada.</p></details>
  ${fuentes(e)}`;
}

// --- Las llaves -----------------------------------------------------------------------------------------------------------

const suave = (t) => { const x = Math.max(0, Math.min(1, t)); return x * x * (3 - 2 * x); };
/** Cómo van las dos a los ``ms`` de empezar a contar: cerradas, se abre el camino largo, una pausa, y se abre el diésel. Lo que se lee cambia cuando cada una llegó. */
export function aLos(ms) {
  const via = suave((ms - PAUSA) / LLAVE), diesel = suave((ms - 2 * PAUSA - LLAVE) / LLAVE);
  return { via, diesel, hacia: { via: Math.floor(via), diesel: Math.floor(diesel) }, corre: diesel < 1 };
}
export const aQuieto = (e) => { para(e); e.llaves = QUIETO; };
/** Abre o cierra una; la otra queda donde iba. Sin movimiento, de una vez. */
function gira(e, que, pinta, { quieto, reloj }) {
  const x = e.llaves, hacia = { via: Math.round(x.via), diesel: Math.round(x.diesel), [que]: x[que] >= 0.5 ? 0 : 1 }, pone = (t) => { e.llaves = { ...x, corre: false, hacia, via: x.via + (hacia.via - x.via) * t, diesel: x.diesel + (hacia.diesel - x.diesel) * t }; };
  para(e);
  if (quieto) { pone(1); pinta(); } else cuenta(e, (ms) => { pone(suave(ms / LLAVE)); return ms < LLAVE; }, pinta, reloj);
}
/** ``que``: 'corre', 'via' o 'diesel'. */
export function alTocar(e, que, pinta, { quieto = false, reloj } = {}) {
  if (que !== 'corre') gira(e, que, pinta, { quieto, reloj });
  else if (e.llaves.corre) { aQuieto(e); pinta(); } else cuenta(e, (ms) => { e.llaves = { ...e.llaves, ...aLos(ms) }; return e.llaves.corre; }, pinta, reloj);
}
