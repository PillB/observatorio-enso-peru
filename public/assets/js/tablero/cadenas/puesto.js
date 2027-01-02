// «Del mayorista al puesto»: la vista. Qué se cuenta lo decide puesto-modelo.js, lo dice puesto-dice.js y lo dibuja puesto-vistas.js. Aquí se pasa de una visita a
// otra y se cuentan las cuatro semanas: los tubos crecen visita por visita y al final se abre lo que viene.
import { html } from '../../lib/dom.js';
import { diaLima, fechaCorta, rangoDeDias } from '../tiempo.js';
import { dibuja as dibujaElAlza, tabla as tablaDelAlza, vigente } from './alza.js';
import { vencido } from './origen-caminos.js';
import { loUsual, rango } from './origen-dice.js';
import { viene } from './origen-semanas.js';
import { fuente } from './origen-vistas.js';
import { cuando, enPromedio, enVoz, losAnosDe, pregunta, segunda, titular } from './puesto-dice.js';
import { enDia, entre, escala } from './puesto-modelo.js';
import { clave, filas, lineas, tabla, veces, visitas } from './puesto-vistas.js';
import { cuenta, para } from './reloj.js';

/** Nada se mueve más de cinco segundos seguidos (efectos.md, regla 2): los días, y luego la franja de lo que viene. */
const DIAS = 4000, FRANJA = 800;
export const QUIETO = Object.freeze({ k: null, abre: 1, corre: false });
const DIA = 864e5;
/** El alza de golpe se cuenta al llegar al último día: antes, su sitio va vacío. */
const elAlza = (x, a, m) => (x ? dibujaElAlza(x, a.nombre, m.alFinal ? m.abre : null, a.mayor?.reciente) : '');

export const elegido = (e) => e.puesto.l.find((a) => a.id === e.alimento) ?? e.puesto.l[0];
const ultima = (e) => e.puesto.fechas.length - 1;
/** Qué se mira: la visita que se lee, y el dibujo, que entre dos visitas va por el medio. */
export function momento(e) {
  const { fechas, l } = e.puesto, k = e.va.k ?? ultima(e), i = Math.floor(k + 1e-9), fecha = fechas[i];
  return { k, i, fecha, alFinal: i === ultima(e), abre: e.va.abre, elegido: elegido(e).id, viene: l.some((a) => a.pronostico), cifras: (a) => enDia(a, fecha), dibujo: (a) => entre(a, fechas, Math.min(k, ultima(e))) };
}

// --- La página ------------------------------------------------------------------------------------------------------------

const mueve = (que, texto, clase, { nombre = '', apagado = false } = {}) => html`<button type="button" class="tb-btn ${clase}" data-visita="${que}" ${nombre ? html`aria-label="${nombre}"` : ''} ${apagado ? html`aria-disabled="true"` : ''}>${texto}</button>`;
/** Dicen a qué día llevan: con la flecha sola no se sabía si cambiaba el día o el alimento. */
function botones(e, m, quieto) {
  const dia = (i) => e.puesto.fechas[i] && fechaCorta(e.puesto.fechas[i]), antes = dia(m.i - 1), luego = dia(m.i + 1);
  const ver = mueve('corre', e.va.corre ? 'Parar' : '▶ Ver cómo pasó', 'tb-btn-1'); // el mismo botón: si fuera otro, al tocarlo se perdería el foco
  return html`<div class="cad-botones">${quieto ? '' : ver}${mueve('-1', antes ? `‹ ${antes}` : '‹', 'cad-flecha', { nombre: antes ? `Visita anterior, ${antes}` : 'Visita anterior', apagado: !antes })}${mueve('1', luego ? `${luego} ›` : '›', 'cad-flecha', { nombre: luego ? `Visita siguiente, ${luego}` : 'Visita siguiente', apagado: !luego })}</div>`;
}
function dice(a, m, viejo) {
  const x = enDia(a, m.fecha), [grande, cifra] = titular(a, m.fecha, m.alFinal), g = m.alFinal ? `${cuando(a)}${losAnosDe(a)}`.trim() : '';
  return html`<h2 class="cad-pregunta">${pregunta(a, viejo)}</h2><p class="cad-respuesta" data-desde="1"><strong>${grande}${cifra ? ',' : '.'}</strong> ${cifra ? `${cifra}.` : ''}</p><p class="cad-segunda" data-desde="1"><strong>${segunda(a, x, m.fecha, m.alFinal)}</strong> <span data-desde="2">${g}</span></p>`;
}
/** Lo que oye quien no ve la pantalla cambia al llegar, no en cada visita del camino. */
function alOido(e, a, m) {
  if (!e.va.corre) e.oidoPuesto = `${rangoDeDias({ desde: a.desde, hasta: m.fecha })}. ${enVoz(a, enDia(a, m.fecha), m.fecha, m.alFinal)}`;
  return e.oidoPuesto;
}
/** ``alto``: los píxeles que hay para las filas. ``quieto``: la persona pidió que nada se mueva; entonces se pasa de visita en visita con las flechas. */
export function pagina(e, { cabe, fila, grueso, quieto, ahora = Date.now() }) {
  const p = e.puesto, a = elegido(e), m = momento(e), viejo = vencido(a.r, a.nodo.maxDias, ahora), prom = enPromedio(p.enlaces), alza = vigente(e.alzas, a.id, diaLima(ahora));
  return html`<section class="tb-panel cad-panel pue-panel"><div class="cad-dice"><p class="cad-semana" data-desde="1">${m.i ? rangoDeDias({ desde: a.desde, hasta: m.fecha }) : fechaCorta(m.fecha)}${viejo ? html` <span class="cad-hace">hace ${Math.floor((ahora - Date.parse(`${a.r.fecha}T05:00:00Z`)) / DIA)} días</span>` : ''}</p>${dice(a, m, viejo)}</div><p class="visually-hidden" role="status" data-desde="1">${alOido(e, a, m)}</p>
    ${clave(p, m.viene)}${filas(p, { ...m, abajo: alza ? a.id : '' }, escala(p, { cabe, fila, grueso }))}
    <div class="pue-pie${alza ? ' pue-con-alza' : ''}">${botones(e, m, quieto)}${lineas(a, m)}${elAlza(alza, a, m)}</div>${viene({ ...a, precio: a.nodo })}</section>
  <details class="cad-datos"><summary>La tabla y cómo se cuenta</summary>${tabla(p)}<p data-desde="3">${loUsual({}, a.nodo)} El precio al por mayor y el del puesto son del mismo día, y no siempre de la misma variedad. ${prom} ${m.viene ? rango(veces(a.pronostico)) : ''}</p>${visitas(a)}${alza ? tablaDelAlza(alza) : ''}</details>
  <p class="tb-nota" data-desde="1">${fuente(a.nodo)}. Precios en los mercados de Lima, hasta el ${fechaCorta(a.hasta)}.</p>`;
}

// --- Las cuatro semanas ---------------------------------------------------------------------------------------------------

/** En qué va la cuenta a los ``ms`` de empezar: primero los días y después, con las cifras ya puestas, la franja. */
export function aLos(ms, visitas) {
  if (ms >= DIAS + FRANJA) return QUIETO;
  return { k: Math.min(visitas, (visitas * ms) / DIAS), abre: Math.max(0, ms - DIAS) / FRANJA, corre: true };
}
/** ``pinta``: vuelve a escribir la página. ``reloj``: pide el cuadro que sigue. */
export const juega = (e, pinta, reloj) => cuenta(e, (ms) => { e.va = aLos(ms, ultima(e)); return e.va.corre; }, pinta, reloj);
/** Al salir de la vista o cambiar de documento, lo que se estaba contando se acaba. */
export const aQuieto = (e) => { para(e); e.va = QUIETO; };
/** Una visita antes o después de la que se lee. La última es la de hoy, y con ella vuelve lo que viene. */
function pasa(e, cuantas) {
  const i = Math.max(0, Math.min(ultima(e), momento(e).i + cuantas));
  e.va = i === ultima(e) ? QUIETO : { k: i, abre: 0, corre: false };
}
export const MUEVE = {
  corre: (e, pinta) => { if (e.va.corre) { aQuieto(e); pinta(); } else juega(e, pinta); },
  1: (e, pinta) => { para(e); pasa(e, 1); pinta(); },
  '-1': (e, pinta) => { para(e); pasa(e, -1); pinta(); },
};
