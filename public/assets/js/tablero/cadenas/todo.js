// «Todo el camino»: la vista que abre la ruta. Las cuentas son de todo-modelo.js, las frases de todo-dice.js y el dibujo de todo-vistas.js. Aquí se pasan las 26 semanas.
import { html } from '../../lib/dom.js';
import { enlace } from '../piezas.js';
import { cuando, enFrase, gris, pregunta, segunda, titular } from './todo-dice.js';
import { noticia, relevo } from './todo-modelo.js';
import { losQueSuben } from './todo-alzas.js';
import { cabeza, clave, filas, tabla, tiempo } from './todo-vistas.js';
import { cuenta, para } from './reloj.js';

/** Las semanas, y al final el paso a hoy, que es donde aparecen el calor y las vías. En menos de cinco segundos (efectos.md, regla 2). */
const SEMANAS = 3900, HOY = 800;
/** ``k`` en null: hoy. Entre dos semanas, ``k`` va por el medio. */
export const QUIETO = Object.freeze({ k: null, corre: false });
const ultimo = (m) => m.fechas.length - 1;
const enCual = ({ todo, paseo }) => paseo.k ?? ultimo(todo);

/** ``alto``: los píxeles de cada fila. ``quieto``: la persona pidió que nada se mueva. */
export function pagina(e, { alto, quieto }) {
  const m = e.todo, k = enCual(e), en = Math.round(k), alFinal = en === ultimo(m), hoy = alFinal && !m.hace, n = noticia(m, en), dos = segunda(n), tres = gris(n);
  e.dicho = e.paseo.corre ? e.dicho ?? '' : `${cuando(m, en)}. ${enFrase(n, hoy)}`; // mientras se cuenta, no hay nada nuevo que oír
  return html`<section class="tb-panel cad-panel tod-panel"><div class="cad-dice"><p class="cad-semana" data-desde="1">${cuando(m, en)}${alFinal && m.hace ? html` <span class="cad-hace">hace ${m.hace} días</span>` : ''}</p><h2 class="cad-pregunta">${pregunta(hoy)}</h2><p class="cad-respuesta" data-desde="1">${titular(n, hoy).map((s, i) => (i % 2 ? html`<strong>${s}</strong>` : s))}</p><p class="cad-segunda" data-desde="1">${dos ? html`<strong>${dos}</strong>` : ''}${tres ? html` <span data-desde="2">${tres}</span>` : ''}</p></div><p class="visually-hidden" role="status" data-desde="1">${e.dicho}</p>
    ${cabeza(m, en)}${filas(m, { k, en }, { alto, noticia: n })}${clave()}${tiempo(m, relevo(m), { en, corre: e.paseo.corre }, quieto)}${alFinal ? losQueSuben(m.suben) : ''}</section>
  <details class="cad-datos"><summary>La tabla y cómo se cuenta</summary>${tabla(m, en)}<p data-desde="3">El vidrio de cada tubo es lo usual de la época. «Fuera de lo ordinario» es un precio o una llegada que se aparta de lo usual más que en 8 de cada 10 semanas; en la chacra, 10 kilos o más de cada 100 de donde hace más calor del que le conviene al cultivo, y que no hace todos los años; en el camino, 10 kilos o más de cada 100 de donde la vía está cerrada. Lo que llegó va de a cuatro semanas.</p></details>
  <p class="tb-nota" data-desde="1">Fuentes: ${m.fuentes.map((f, i) => html`${i ? '; ' : ''}${enlace(f.url, f.institucion)}`)}.</p>`;
}

// --- Las semanas --------------------------------------------------------------------------------------------------------------------

/** Por qué cuadro va a los ``ms`` de empezar. Al final queda en hoy. */
export function aLos(ms, m) {
  const semanas = ultimo(m) - 1;
  if (ms >= SEMANAS + HOY) return QUIETO;
  return { k: ms < SEMANAS ? (semanas * ms) / SEMANAS : semanas + (ms - SEMANAS) / HOY, corre: true };
}
export const aQuieto = (e) => { para(e); e.paseo = QUIETO; };
export const alCuadro = (e, k, pinta) => { para(e); e.paseo = { k: k === ultimo(e.todo) ? null : k, corre: false }; pinta(); };
/** El mismo botón cuenta y para: al parar queda en hoy, que es de lo que habla la pregunta. */
export function alTocar(e, pinta, reloj) {
  if (e.paseo.corre) { aQuieto(e); pinta(); } else cuenta(e, (ms) => { e.paseo = aLos(ms, e.todo); return e.paseo.corre; }, pinta, reloj);
}
