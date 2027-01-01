// La carretera por donde llega el GLP al sur, aparte de la cuenta de los grifos (docs/tablero/glp-senal.md#la-carretera). Solo dibuja
// lo que arma ``enso/tablero/glp_via.py`` con los reportes del MTC. Es un hecho de la vía: no dice que falte GLP, y sin cierres tampoco
// dice que haya. Lo que falta o quedó viejo sale «s/d» con su motivo.
import { html } from '../lib/dom.js';
import { enlace } from './piezas.js';
import { DIA, diaLima, fechaCorta, ms } from './tiempo.js';

const FUENTE = 'https://www.gob.pe/institucion/mtc/colecciones/673-reportes-de-emergencias-y-alertas-en-las-vias-nacionales';
/** El MTC reporta dos veces al día. Un reporte de hace más de dos días no dice cómo está la vía hoy. */
export const VIGENCIA_VIA = 2;

const FALTA = {
  no_llego: 'no llegaron los reportes de vías del MTC',
  formato: 'los reportes de vías del MTC cambiaron de formato',
  a_medias: 'los reportes de vías del MTC llegaron incompletos',
  sin_km: 'el MTC da un cierre en la Panamericana Sur y no dice en qué kilómetro',
};

const fecha = (dia) => `${fechaCorta(dia)} ${dia.slice(0, 4)}`;
/** «la mañana del 31 dic 2026». */
const turno = (r) => `la ${r.turno === 'noche' ? 'noche' : 'mañana'} del ${fecha(r.dia)}`;
const vigente = (r, ahora) => {
  const edad = Math.round((ms(diaLima(ahora)) - ms(r.dia)) / DIA);
  return edad >= 0 && edad <= VIGENCIA_VIA;
};
const donde = ({ tramos, km }) => `${tramos.length ? `en ${tramos.join(' y ')}, ` : ''}${km[0] === km[1] ? `km ${km[0]}` : `entre los km ${km[0]} y ${km[1]}`}`;

const PORQUE = 'Por ahí llega el GLP a Arequipa, Moquegua y Tacna.';
const DICE = {
  cerrada: (v) => html`<strong>La Panamericana Sur figura cerrada</strong> ${donde(v)}, desde el ${fecha(v.desde.dia)}. ${PORQUE}`,
  un_reporte: (v) => html`<strong>La Panamericana Sur figura cerrada solo en el último reporte</strong>, ${donde(v)}. ${PORQUE}`,
  reabriendo: (v) => html`<strong>La Panamericana Sur ya no figura cerrada en el último reporte.</strong> Lo estuvo ${donde(v)}, hasta ${turno(v.hasta)}.`,
  abierta: () => html`<strong>La Panamericana Sur no figura cerrada</strong> entre los km 440 y 980. ${PORQUE}`,
};

const falta = (porque) => html`<p data-desde="1"><strong>Carretera: s/d.</strong> ${porque}.</p>`;
const mayuscula = (t) => t[0].toUpperCase() + t.slice(1);

function dice(via, ahora) {
  if (via.estado === 'sin_datos') return falta(mayuscula(FALTA[via.motivo] ?? 'los reportes de vías no se pudieron usar'));
  if (!Object.hasOwn(DICE, via.estado)) throw new Error(`estado desconocido: ${via.estado}`);
  if (!vigente(via.reporte, ahora)) return falta(`El último reporte de vías del MTC es de ${turno(via.reporte)}`);
  return html`<p data-desde="1">${DICE[via.estado](via)}</p>
  <p data-desde="1">Es el estado de la vía, no cuánto GLP queda. Según el ${enlace(FUENTE, 'MTC')}, reporte de <time datetime="${via.reporte.dia}">${turno(via.reporte)}</time>.</p>`;
}

/** ``via``: undefined si está apagada en ``config/senal-glp.json`` o si no llegó ningún documento; entonces no se dibuja nada. */
export function viaGlp(via, ahora) {
  if (via === undefined) return '';
  let cuerpo;
  try {
    cuerpo = dice(via, ahora);
  } catch (x) { // mal armada no puede llevarse la cuenta de los grifos
    console.error('Tablero, carretera del GLP:', x);
    cuerpo = falta('La última lectura de las vías no se entiende');
  }
  return html`<h4 id="tb-h-glp-via">La carretera al sur</h4>${cuerpo}`;
}
