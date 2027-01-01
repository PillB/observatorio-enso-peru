// «En la chacra»: la vista. Qué se cuenta lo decide chacra-modelo.js, lo dice chacra-dice.js y lo dibuja chacra-vistas.js. Aquí se pasa de un mes de cosecha a otro.
import { html } from '../../lib/dom.js';
import { diaLima, fechaCorta, MES } from '../tiempo.js';
import { cuandoFue, enCorto, enVoz, gris, pregunta, segunda, titular } from './chacra-dice.js';
import { deHoy, entre, pasados, primero } from './chacra-modelo.js';
import { CALOR, clave, etapas, filas, historia, meses, semanas, tabla } from './chacra-vistas.js';
import { vencido } from './origen-caminos.js';
import { fuente } from './origen-vistas.js';
import { cuenta, para } from './reloj.js';

/** Cuánto dura un mes al contarse. Entre todos no pasan de cinco segundos (efectos.md, regla 2). */
const PASO = 800, TOPE = 4600, DIA = 864e5, VENCE = 14;
/** ``k`` en null: el mes de hoy. ``lugar`` vacío: el que más se aparta. */
export const QUIETO = Object.freeze({ k: null, lugar: '', corre: false });

export const elegido = (e) => e.chacra.l.find((f) => f.id === e.alimento) ?? e.chacra.l[0];
const ultimo = (f) => f.momentos.length - 1;
/** Qué se mira: el mes que se lee, el dibujo y el lugar. */
export function momento(e, hoy) {
  const f = elegido(e), k = e.mes.k ?? deHoy(f, hoy), i = Math.floor(k + 1e-9), m = f.momentos[i];
  return { f, k, i, m, puesto: m.sitios.some((x) => x.lugar === e.mes.lugar) ? e.mes.lugar : primero(m).lugar, dibujo: entre(f, k) };
}

/** El renglón que va en «De dónde llega», entre lo que pasa en las mismas semanas. No va junto a los tubos: ahí se leía como la causa de lo que no llegó. */
export function enElOrigen(e, hoy) {
  const f = e.chacra?.l.find((x) => x.id === e.alimento), dice = f && enCorto(f, f.momentos[deHoy(f, hoy)]);
  return dice ? html`<li><b>Calor en la chacra:</b> ${dice}. <button type="button" class="cad-ver" data-vista="chacra">Ver la chacra</button></li>` : '';
}

// --- La página ------------------------------------------------------------------------------------------------------------

const pestana = (e, f, hoy) => { const pasa = conCalor(f, hoy); return html`<button type="button" data-alimento="${f.id}" aria-pressed="${String(f.id === (e.vista === 'lluvia' ? e.alimento : elegido(e).id))}">${f.nombre}${pasa ? html` ${CALOR}<span class="visually-hidden"> Con más calor del que le conviene</span>` : ''}</button>`; };
/** ``otros``: los que no traen calor y sí lluvia. */
export const alimentos = (e, hoy, otros = '') => html`<div class="tb-periodo" role="group" aria-label="Alimento">${(e.chacra?.l ?? []).map((f) => pestana(e, f, hoy))}${otros}</div>`;
/** Ese alimento tiene hoy, en algún lugar, más calor del que le conviene. */
export const conCalor = (f, hoy) => pasados(f.momentos[deHoy(f, hoy)]).l.length > 0;
const mueve = (que, texto, clase, { nombre = '', apagado = false } = {}) => html`<button type="button" class="tb-btn ${clase}" data-mes="${que}" ${nombre ? html`aria-label="${nombre}"` : ''} ${apagado ? html`aria-disabled="true"` : ''}>${texto}</button>`;
/** El mismo botón al contar y al parar: si fuera otro, al tocarlo se perdería el foco. Las flechas dicen a qué mes llevan. */
function botones(e, { f, i }, quieto) {
  const el = (k) => (f.momentos[k] ? MES[Number(f.momentos[k].mes.slice(5)) - 1] : ''), antes = el(i - 1), luego = el(i + 1);
  return html`<div class="cad-botones">${quieto ? '' : mueve('corre', e.mes.corre ? 'Parar' : '▶ Ver mes a mes', 'tb-btn-1')}${mueve('antes', antes ? `‹ ${antes}` : '‹', 'cad-flecha', { nombre: antes ? `Mes anterior, ${antes}` : 'Mes anterior', apagado: !antes })}${mueve('sigue', luego ? `${luego} ›` : '›', 'cad-flecha', { nombre: luego ? `Mes siguiente, ${luego}` : 'Mes siguiente', apagado: !luego })}</div>`;
}
/** A la derecha, de cuándo es el calor que se dibuja: en una cosecha, de las noches en que se formó. */
const suSemana = (f, m) => { if (!m.mes) return `Cuatro semanas al ${fechaCorta(f.regla.hasta)}`; const cuando = cuandoFue(m.sitios[0]); return cuando && `Noches ${cuando}`; };
/** Lo que oye quien no ve la pantalla cambia al llegar, no en cada mes del camino. */
function alOido(e, { f, m }, hoy) {
  if (!e.mes.corre) e.oidoChacra = enVoz(f, m, hoy);
  return e.oidoChacra;
}
/** ``quieto``: la persona pidió que nada se mueva; entonces se pasa de mes en mes con los botones. */
export function pagina(e, { quieto, ahora = Date.now() }) {
  const hoy = diaLima(ahora), v = momento(e, hoy), { f, i, m, puesto } = v, [grande, cifra] = titular(f, m), r = f.regla;
  const viejo = vencido({ fecha: r.hasta }, VENCE, ahora) ? html` <span class="cad-hace">hace ${Math.floor((ahora - Date.parse(`${r.hasta}T05:00:00Z`)) / DIA)} días</span>` : '';
  return html`<section class="tb-panel cad-panel cha-panel"><div class="cad-dice"><p class="cad-semana" data-desde="1">${suSemana(f, m)}${viejo}</p><h2 class="cad-pregunta">${pregunta(f)}</h2><p class="cad-respuesta" data-desde="1"><strong>${grande}:</strong> ${cifra}.</p><p class="cad-segunda" data-desde="1"><strong>${segunda(f, m, hoy)}</strong> <span data-desde="2">${gris(f, m, hoy)}</span></p></div><p class="visually-hidden" role="status" data-desde="1">${alOido(e, v, hoy)}</p>
    <div class="cha-maquina"><div class="cha-mapa" data-aparte></div>${filas(f, m, v.dibujo, puesto)}</div>${clave(f, m)}
    ${m.mes ? html`<div class="cha-pie">${botones(e, v, quieto)}${meses(f, i, puesto)}</div>` : historia(f, puesto)}${m.mes && r.enElPeru ? html`<p class="cad-viene" data-desde="2"><b>En el Perú.</b> ${r.enElPeru}</p>` : ''}</section>
  <details class="cad-datos"><summary>La tabla y los estudios</summary>${tabla(f, m)}${m.mes ? '' : semanas(f, puesto)}${etapas(f)}</details>
  <p class="tb-nota" data-desde="1">${fuente(r)}. Temperatura hasta el ${fechaCorta(r.hasta)}.</p>`;
}

// --- Los meses ------------------------------------------------------------------------------------------------------------

/** En qué mes va a los ``ms`` de empezar. En el último se queda: es lo que viene. */
export function aLos(ms, meses) {
  const cada = Math.min(PASO, TOPE / Math.max(1, meses)), k = ms / cada;
  return k >= meses ? { k: meses, corre: false } : { k, corre: true };
}
export const aQuieto = (e) => { para(e); e.mes = QUIETO; };
function juega(e, pinta, reloj) {
  const f = elegido(e), { lugar } = e.mes;
  cuenta(e, (ms) => { e.mes = { ...aLos(ms, ultimo(f)), lugar }; return e.mes.corre; }, pinta, reloj);
}
const pasa = (e, hoy, cuantos) => { const { f, i } = momento(e, hoy); para(e); e.mes = { ...e.mes, k: Math.max(0, Math.min(ultimo(f), i + cuantos)), corre: false }; };
/** ``que``: 'corre', 'antes', 'sigue' o el número del mes. */
export function alMes(e, que, pinta, { hoy = diaLima(Date.now()), reloj } = {}) {
  if (que === 'corre' && !e.mes.corre) { juega(e, pinta, reloj); return; }
  if (que === 'corre') pasa(e, hoy, 0);
  else if (que === 'antes') pasa(e, hoy, -1);
  else if (que === 'sigue') pasa(e, hoy, 1);
  else { para(e); e.mes = { ...e.mes, k: Number(que), corre: false }; }
  pinta();
}
