// El aviso oficial más alto, en la cabecera, y la ventana con todos los que rigen. Los lee avisos-oficiales.js; aquí solo se
// eligen y se dibujan.
import { html } from '../lib/dom.js';
import { PALABRA } from './cifras.js';
import { chip, enlace, hora } from './piezas.js';
import { cuando } from './tiempo.js';
import { codigosDe } from './zoom-ventana.js';

/** Los peligros que ya tienen su fila en «Cómo amaneció»: si esa fila ya dice ese nivel, la cabecera no lo repite. */
export const TEMA = { Huaicos: 'quebradas', 'Ríos e inundaciones': 'rios', Lluvias: 'lluvia' };
const CORTO = { 'Ríos e inundaciones': 'Ríos', 'Incendios forestales': 'Incendios', 'Falta de agua': 'Sequía', 'Otros avisos': 'Otro' };
const NARANJA = 2;

const yaDicho = (m, filas) => filas.some((f) => f.id === TEMA[m.motivo] && /^r\d$/.test(f.chip) && Number(f.chip[1]) >= m.rango);

/** Lo que se sabe cuando no se pudo leer nada. */
export const SIN_LEER = { estado: 'sin_dato', filas: [], proximos: [], motivos: [], dudas: [], enRojo: 0, evalua: false, leido: null };

/** Lo que va en la cabecera, o null: el nivel más alto entre los peligros que ninguna fila dice ya. Lo que no se sabe también se
 * dice; que no haya nada que decir no se escribe, porque se leería como «no hay avisos». */
export function enCabecera(oficiales, filas) {
  if (!oficiales) return null;
  if (oficiales.evalua) return { que: 'La DHN evalúa', cuanto: 'Tsunami', abre: 'oficiales' };
  const nuevos = oficiales.motivos.filter((m) => m.rango >= NARANJA && !yaDicho(m, filas));
  if (!nuevos.length) return oficiales.estado === 'ok' ? null : { que: 'Avisos oficiales', cuanto: 'sin dato', abre: 'oficiales' };
  const rango = Math.max(...nuevos.map((m) => m.rango)), [alto, ...mas] = nuevos.filter((m) => m.rango === rango);
  return { que: `Aviso ${PALABRA[rango].toLowerCase()}`, cuanto: `${CORTO[alto.motivo] || alto.motivo}${mas.length ? ` y ${mas.length} más` : ''}`, abre: 'oficiales' };
}

// --- La ventana ---------------------------------------------------------------------------------------------------

export const chipAviso = (rango) => (rango ? chip(`r${rango}`, PALABRA[rango]) : chip('conteo', 'Sin nivel'));

const TODOS = 25; // departamentos
const donde = (l) => (l.length >= TODOS ? 'Todo el Perú' : l.join(', ') || 'Su fuente no dice el departamento');
const plazo = (f, ahora) => [f.desde && `Desde ${cuando(f.desde, ahora)}`, f.hasta ? `hasta ${cuando(f.hasta, ahora)}` : 'sin hora de término'].filter(Boolean).join(', ');

const filaAviso = (f, ahora) => html`<tr data-cae="${codigosDe(f.donde)}"><td>${chipAviso(f.rango)}</td><th scope="row">${f.motivo}</th><td>${enlace(f.url, f.titulo) || f.titulo}</td><td>${donde(f.donde)}</td><td>${plazo(f, ahora)}</td><td>${f.institucion}</td></tr>`;
const tabla = (filas, ahora) => html`<table class="tb-tabla"><thead><tr>${['Nivel', 'Peligro', 'Aviso', 'Dónde', 'Vigencia', 'Quién'].map((c) => html`<th scope="col">${c}</th>`)}</tr></thead><tbody>${filas.map((f) => filaAviso(f, ahora))}</tbody></table>`;

const lectura = (o, ahora) => html`<p data-desde="1">${o.leido ? html`Última lectura: ${hora(o.leido, ahora)}. ` : ''}<span data-desde="3">El nivel es el que dio cada institución. Uno por zonas muestra el más alto de hoy: no rige igual en todos los departamentos que nombra.</span></p>
  ${o.dudas.length ? html`<p><strong>Puede haber más avisos:</strong> ${o.dudas.join('; ')}.</p>` : ''}`;

const NO_LEIDO = html`<p data-desde="1">No se pudieron leer los avisos oficiales. Véalos en ${enlace('https://www.senamhi.gob.pe/?p=aviso-meteorologico', 'el SENAMHI')}, ${enlace('https://www.gob.pe/indeci', 'el INDECI')} y ${enlace('https://www.dhn.mil.pe/portal/boletin-sismo-tsunami', 'la DHN')}.</p>`;

/** Todos los avisos que rigen y los que suben, o solo los de un peligro (``motivo``). */
export function detalleOficiales(o, ahora, motivo = '') {
  if (!o || o.estado === 'sin_dato') return NO_LEIDO;
  const de = (l) => (motivo ? l.filter((f) => f.motivo === motivo) : l), rigen = de(o.filas), vienen = de(o.proximos);
  return html`${lectura(o, ahora)}
    ${rigen.length ? tabla(rigen, ahora) : html`<p data-desde="1">No se leyó ningún aviso vigente.</p>`}
    ${vienen.length ? html`<h3>Suben o empiezan en los próximos días</h3>${tabla(vienen, ahora)}` : ''}`;
}
