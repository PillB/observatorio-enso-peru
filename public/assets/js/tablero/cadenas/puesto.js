// «Del mayorista al puesto»: la vista. Qué se cuenta lo decide puesto-modelo.js, lo dice puesto-dice.js y lo dibuja puesto-vistas.js. Aquí se pasa de una visita a
// otra y se cuentan las cuatro semanas: los tubos crecen visita por visita y al final se abre lo que viene.
import { html } from '../../lib/dom.js';
import { fechaCorta, rangoDeDias } from '../tiempo.js';
import { vencido } from './origen-caminos.js';
import { loQueViene, loUsual } from './origen-dice.js';
import { conArticulo } from './origen-nombres.js';
import { fuente } from './origen-vistas.js';
import { cuando, enPromedio, enVoz, pregunta, segunda, titular } from './puesto-dice.js';
import { enDia, entre, escala } from './puesto-modelo.js';
import { clave, filas, lineas, tabla, visitas } from './puesto-vistas.js';

/** Nada se mueve más de cinco segundos seguidos (efectos.md, regla 2): los días, y luego la franja de lo que viene. */
const DIAS = 4000, FRANJA = 800;
export const QUIETO = Object.freeze({ k: null, abre: 1, corre: false });
const DIA = 864e5;

export const elegido = (e) => e.puesto.l.find((a) => a.id === e.alimento) ?? e.puesto.l[0];
const ultima = (e) => e.puesto.fechas.length - 1;
/** Qué se mira: la visita que se lee, y el dibujo, que entre dos visitas va por el medio. */
export function momento(e) {
  const { fechas, l } = e.puesto, k = e.va.k ?? ultima(e), i = Math.floor(k + 1e-9), fecha = fechas[i];
  return { k, i, fecha, alFinal: i === ultima(e), abre: e.va.abre, elegido: elegido(e).id, viene: l.some((a) => a.pronostico), cifras: (a) => enDia(a, fecha), dibujo: (a) => entre(a, fechas, Math.min(k, ultima(e))) };
}

// --- La página ------------------------------------------------------------------------------------------------------------

const mueve = (que, texto, clase, { nombre = '', apagado = false } = {}) => html`<button type="button" class="tb-btn ${clase}" data-visita="${que}" ${nombre ? html`aria-label="${nombre}"` : ''} ${apagado ? html`aria-disabled="true"` : ''}>${texto}</button>`;
function botones(e, m, quieto) {
  const ver = e.va.corre ? mueve('fin', 'Parar', 'tb-btn-1') : mueve('corre', '▶ Ver cómo pasó', 'tb-btn-1');
  return html`<div class="cad-botones">${quieto ? '' : ver}${mueve('-1', '‹', 'cad-flecha', { nombre: 'Visita anterior', apagado: m.i === 0 })}${mueve('1', '›', 'cad-flecha', { nombre: 'Visita siguiente', apagado: m.alFinal })}</div>`;
}
function dice(a, m) {
  const x = enDia(a, m.fecha), [grande, cifra] = titular(a, m.fecha, m.alFinal), g = m.alFinal ? cuando(a) : '';
  return html`<h2 class="cad-pregunta">${pregunta(a)}</h2><p class="cad-respuesta" data-desde="1"><strong>${grande}${cifra ? ',' : '.'}</strong> ${cifra ? `${cifra}.` : ''}</p><p class="cad-segunda" data-desde="1"><strong>${segunda(a, x, m.fecha, m.alFinal)}</strong> <span data-desde="2">${g}</span></p>`;
}
function viene(a) {
  const [hasta, hizo, ojo, paso] = loQueViene(a.pronostico, conArticulo(a.nombre), a.r);
  return html`<p class="cad-viene" data-desde="1"><b>Lo que viene.</b> ${hasta}${hizo}<b>${ojo}</b>${paso}</p>`;
}
/** Lo que oye quien no ve la pantalla cambia al llegar, no en cada visita del camino. */
function alOido(e, a, m) {
  if (!e.va.corre) e.oidoPuesto = `${rangoDeDias({ desde: a.desde, hasta: m.fecha })}. ${enVoz(a, enDia(a, m.fecha), m.fecha, m.alFinal)}`;
  return e.oidoPuesto;
}
/** ``alto``: los píxeles que hay para las filas. ``quieto``: la persona pidió que nada se mueva; entonces se pasa de visita en visita con las flechas. */
export function pagina(e, { cabe, fila, grueso, quieto, ahora = Date.now() }) {
  const p = e.puesto, a = elegido(e), m = momento(e), viejo = vencido(a.r, a.nodo.maxDias, ahora), prom = enPromedio(p.enlaces);
  return html`<section class="tb-panel cad-panel pue-panel"><div class="cad-dice"><p class="cad-semana" data-desde="1">${m.i ? rangoDeDias({ desde: a.desde, hasta: m.fecha }) : fechaCorta(m.fecha)}${viejo ? html` <span class="cad-hace">hace ${Math.floor((ahora - Date.parse(`${a.r.fecha}T05:00:00Z`)) / DIA)} días</span>` : ''}</p>${dice(a, m)}</div><p class="visually-hidden" role="status" data-desde="1">${alOido(e, a, m)}</p>
    ${filas(p, m, escala(p, { cabe, fila, grueso }))}${clave(m.viene)}
    <div class="pue-pie">${botones(e, m, quieto)}${lineas(a, m)}</div>${viene(a)}${prom ? html`<p class="cad-viene" data-desde="2">${prom}</p>` : ''}</section>
  <details class="cad-datos"><summary>La tabla y cómo se cuenta</summary>${tabla(p)}<p data-desde="3">${loUsual({}, a.nodo)} El precio al por mayor y el del puesto son del mismo día, y no siempre de la misma variedad.</p>${visitas(a)}</details>
  <p class="tb-nota" data-desde="1">${fuente(a.nodo)}. Precios en los mercados de Lima, hasta el ${fechaCorta(a.hasta)}.</p>`;
}

// --- Las cuatro semanas ---------------------------------------------------------------------------------------------------

/** En qué va la cuenta a los ``ms`` de empezar: primero los días y después, con las cifras ya puestas, la franja. */
export function aLos(ms, visitas) {
  if (ms >= DIAS + FRANJA) return QUIETO;
  return { k: Math.min(visitas, (visitas * ms) / DIAS), abre: Math.max(0, ms - DIAS) / FRANJA, corre: true };
}
/** ``pinta``: vuelve a escribir la página. ``reloj``: pide el cuadro que sigue. */
export function juega(e, pinta, reloj = requestAnimationFrame) {
  let desde = null;
  const turno = Object.freeze({}), cuadro = (hora) => {
    if (e.turno !== turno || !e.caja.isConnected) return;
    desde ??= hora;
    e.va = aLos(hora - desde, ultima(e));
    pinta();
    if (e.va.corre) reloj(cuadro);
  };
  e.turno = turno;
  e.va = aLos(0, ultima(e));
  pinta();
  reloj(cuadro);
}
const para = (e) => { e.turno = null; };
/** Una visita antes o después de la que se lee. La última es la de hoy, y con ella vuelve lo que viene. */
function pasa(e, cuantas) {
  const i = Math.max(0, Math.min(ultima(e), momento(e).i + cuantas));
  e.va = i === ultima(e) ? QUIETO : { k: i, abre: 1, corre: false };
}
export const MUEVE = {
  corre: (e, pinta) => juega(e, pinta),
  fin: (e, pinta) => { para(e); e.va = QUIETO; pinta(); },
  1: (e, pinta) => { para(e); pasa(e, 1); pinta(); },
  '-1': (e, pinta) => { para(e); pasa(e, -1); pinta(); },
};
/** Al salir de la vista o cambiar de documento, lo que se estaba contando se acaba. */
export const aQuieto = (e) => { para(e); e.va = QUIETO; };
