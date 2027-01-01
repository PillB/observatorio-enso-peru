// «¿De dónde dejó de llegar?» en filas, tubos y cifras. Solo dibuja lo que da origen-modelo.js; las frases son de origen-dice.js y las semanas, de
// origen-semanas.js.
import { html } from '../../lib/dom.js';
import { fmtNumber } from '../../lib/format.js';
import { enlace } from '../piezas.js';
import { lista, soles, toneladas } from '../publico/alimentos-modelo.js';
import { diaSemana, fechaCorta } from '../tiempo.js';
import { MAPA } from './mapa-de.js';
import { cien, comparado, CONTRA_SU_DIA, delDia, SD, segunda, t, titular } from './origen-dice.js';
import { aviso, enLeyenda, porOrigen, sigueLlegando, yaVenia } from './origen-caminos.js';
import { contraSuDia, enSemana, salto } from './origen-modelo.js';
import { nombreDe } from './origen-nombres.js';

const n = (v) => ((v ?? null) === null ? SD : fmtNumber(v));
const contra = ({ hay, usual }) => (hay === null || !usual ? null : 100 * (hay / usual - 1));

// --- La respuesta ---------------------------------------------------------------------------------------------------------

/** ``fecha``: el domingo en que termina lo que se mira. ``alFinal``: es la última semana entera. ``que``: lo que se pregunta. */
export function dicho(c, { precio, pasado }, que, fecha, alFinal) {
  const [grande, cifra, cuenta] = titular(c, precio, fecha, alFinal);
  return html`<h2 class="cad-pregunta">${que}</h2><p class="cad-respuesta" data-desde="1"><strong>${grande}:</strong> ${cifra}.</p><p class="cad-segunda" data-desde="1"><strong>${segunda(c, precio, fecha, alFinal, pasado)}</strong> <span data-desde="2">${cuenta}</span></p>`;
}
/** Cada día suelto es una barra con lo que trajo ese mismo día en cinco semanas y una raya con lo de ahora. Todas a la misma escala. */
function dias(l) {
  const tope = Math.max(1, ...l.flatMap((d) => [d.valor ?? 0, d.hasta ?? 0])), x = (v) => (100 * (v ?? 0)) / tope;
  const marca = (d) => html`<svg viewBox="0 0 100 10" preserveAspectRatio="none" aria-hidden="true" focusable="false"><path class="cad-eje" d="M0 5H100"/><rect class="cad-suelen" x="${x(d.desde)}" width="${Math.max(1, x(d.hasta) - x(d.desde))}" y="2" height="6"/>${(d.valor ?? null) === null ? '' : html`<path class="cad-hoy" d="M${x(d.valor)} 0V10"/>`}</svg>`;
  return html`<ul class="cad-dias">${l.map((d) => html`<li><b>${diaSemana(d.fecha)}</b><span>${t(d.valor)}, ${CONTRA_SU_DIA[contraSuDia(d)]}</span>${marca(d)}<small>suele traer de ${n(d.desde)} a ${n(d.hasta)}</small></li>`)}</ul>`;
}
const DE_LOS_DIAS = 'contra ese mismo día en las cinco semanas anteriores:';
/** Un paso de la historia, en el mismo lugar que la respuesta. */
export const contado = (paso, k, total, que) => html`<h2 class="cad-pregunta">${que}</h2><p class="cad-respuesta" data-desde="1"><strong>${paso.titulo}</strong> <small>${k + 1} de ${total}</small></p>${paso.dias ? html`<p class="cad-resto" data-desde="1">Lo que entró, ${DE_LOS_DIAS}</p>${dias(paso.dias)}` : html`<p class="cad-resto cad-paso" data-desde="1">${paso.texto}</p>`}`;
/** Los días de después de la última semana. Si el precio saltó van arriba, todos; si no, con la tabla. */
export const sueltos = ({ sueltos: l }) => (l?.length ? html`<p data-desde="1">Después de la última semana entera entró a Lima, ${DE_LOS_DIAS}</p>${dias(l)}` : '');
export const despues = ({ precio, nodo: { hoy, sueltos: l } }) => (salto(precio) && l?.length ? html`<div class="cad-ojo"><p data-desde="1"><b>Después del ${fechaCorta(hoy.fecha)}.</b> Lo que entró esos días, ${DE_LOS_DIAS}</p>${dias(l)}</div>` : '');

// --- Los caminos de hoy ---------------------------------------------------------------------------------------------------

/** Un triángulo de vía cortada: el mismo en el aviso, el botón, la fila, el tubo y el mapa. */
const triangulo = (x, y, r) => html`<path class="cad-triangulo" d="M${x} ${y - r}L${x + r * 1.1} ${y + r * 0.9}H${x - r * 1.1}Z"/><path class="cad-exclama" d="M${x} ${y - r * 0.3}V${y + r * 0.25}M${x} ${y + r * 0.6}v.01"/>`;
export const SENAL = html`<svg class="cad-senal" viewBox="0 0 24 24" aria-hidden="true" focusable="false">${triangulo(12, 12.5, 9.5)}</svg>`;
/** La línea de arriba de todo: lo único de la pantalla que es del último reporte y no de la última semana entera. Primero, de quién depende y qué está cerrado;
 *  enseguida, si siguió llegando, que es lo que evita leerlo como escasez; al final, dónde. ``manda``: del alimento no hay otra noticia. ``viejo``: el reporte ya
 *  venció: lo último que dijo va con su fecha, sin rojo ni triángulos. */
/** Si el cierre es por una protesta, lo que pasó otras veces: el de pocos días y el de semanas, siempre los dos. Callado, el reporte no dice que no lo sea. */
const otrasProtestas = (cortes, bloqueos) => (cortes?.cierres.some((c) => c.protesta === true) ? bloqueos : []).map(({ dias, semanas: s }) => html` <p class="cad-protesta" data-desde="1">${dias.frase} ${s.frase}</p>`);
const tonoDe = (viejo, manda) => (viejo ? ' cad-aviso-viejo' : manda ? ' cad-aviso-manda' : '');
/** ``mas``: un botón a la vista que sigue la noticia, si la hay. */
export function avisoDe({ cortes, vencidos, nombre, nodo }, manda, { mas = '', bloqueos = [] } = {}) {
  const viejo = cortes ? '' : nodo.hoy.fecha, { titulo, donde, otra } = aviso(cortes ?? vencidos, nombre, viejo), sigue = sigueLlegando(nodo.sueltos, nombre) || (viejo ? '' : yaVenia(cortes, nodo.sueltos, nombre));
  return html`<div class="cad-aviso${tonoDe(viejo, manda)}">${viejo ? '' : SENAL}<div><h2>${titulo}</h2> ${sigue ? html`<p data-desde="1">${sigue}</p>` : ''} <p data-desde="1">${donde} ${otra} ${mas}</p>${otrasProtestas(cortes, bloqueos)}</div></div>`;
}
export const clave = (x) => html`<span>${SENAL} ${enLeyenda(x)}</span>`;
export const losCortes = (x, fuente) => html`<h3>Las vías cortadas al ${fechaCorta(x.fecha)}</h3><ul>${porOrigen(x).map((o) => html`<li>${o}</li>`)}</ul><p data-desde="3">El camino de cada lugar a Lima es el más rápido en el mapa de carreteras (${MAPA}).${fuente ? html` Cortes: ${enlace(fuente.url, fuente.institucion)}.` : ''}</p>`;

// --- Las tomas ------------------------------------------------------------------------------------------------------------

const dif = (x) => (x.hay === null || x.usual === null ? SD : x.demas > 0 ? `+${fmtNumber(x.demas)}` : x.falta > 0 ? `−${fmtNumber(x.falta)}` : '0');
/** Las palabras que la vista saca de la cabecera van dentro, para quien oye la fila: el nombre del botón es su texto, y no otro. */
const oculto = (s) => html`<span class="visually-hidden">${s}</span>`;
const cifras = (x) => html`${oculto(': mandó ')}<span class="cad-hay">${n(x.hay)}</span>${oculto('t, suele mandar ')}<span class="cad-de"><i>de </i>${n(x.usual)}</span>${oculto('t, diferencia ')}<span class="cad-dif${x.falta > x.demas ? ' cad-menos' : ''}">${dif(x)}</span>${x.cerrada ? oculto(', con una vía cortada en su camino') : ''}`;
const boton = (x, puesta, abre) => html`<button type="button" data-toma="${x.lugar}" aria-pressed="${String(x.lugar === puesta)}" ${abre === undefined ? '' : html`aria-expanded="${String(abre)}"`}><b>${nombreDe(x)}${x.cerrada ? SENAL : ''}</b>${cifras(x)}</button>`;
/** «Origen no dicho» guarda su sitio, para que al pasar las semanas nada salte, pero sin nada que contar no se ve. */
const vacia = (x) => x.lugar === 'otros' && !x.hay && !x.usual;
const toma = (puesta) => (x) => html`<li class="cad-toma${vacia(x) ? ' cad-vacia' : ''}">${boton(x, puesta, x.lugar.length === 2 ? false : undefined)}</li>`;
/** Un departamento abierto: su suma arriba y sus provincias, cada una con su tubo. */
const zona = (c, puesta) => ([depto, son]) => {
  if (son[0].lugar === depto) return toma(puesta)(son[0]);
  const suya = c.deptos.find((d) => d.lugar === depto);
  return html`<li class="cad-zona"><div class="cad-zona-n">${boton(suya, puesta, true)}<span class="cad-zona-p">${cien(contra(suya))}</span></div><ul>${son.map(toma(puesta))}</ul></li>`;
};
function porZona(tomas) {
  const van = new Map();
  for (const x of tomas) van.set(x.depto, [...(van.get(x.depto) ?? []), x]);
  return [...van];
}
/** Desde un millón de toneladas las cifras no caben en la columna de siempre: se ensancha para todas, y siguen alineadas. */
const LARGA = 999_999.5;
const largas = (c) => c.tomas.some((x) => Math.max(x.hay ?? 0, x.usual ?? 0) >= LARGA);
export const filas = (c, puesta) => html`<div class="cad-lista${largas(c) ? ' cad-largas' : ''}"><p class="cad-cab" data-desde="1" aria-hidden="true"><b>De norte a sur</b><span>Mandó, t</span><span>Suele</span><span>Diferencia</span></p><ol class="cad-tomas" aria-label="De dónde llega, de norte a sur">${porZona(c.tomas).map(zona(c, puesta))}</ol></div>`;

// --- Los tubos ------------------------------------------------------------------------------------------------------------

const trazo = (clase, d) => (d ? html`<path class="${clase}" d="${d}"/>` : '');
const caja = (clase, r) => html`<rect class="${clase}" x="${r.x}" y="${r.y}" width="${r.ancho}" height="${r.alto}" rx="2.5"/>`;
const unTubo = (x, clase = '', falta = 0, k = 0) => html`<g class="cad-tubo${clase}">${trazo('cad-vidrio', x.vidrio)}${trazo('cad-lleno', x.lleno)}${trazo('cad-demas', x.demas)}${trazo('cad-raya', x.raya)}${trazo('cad-brillo', x.brillo)}${trazo('cad-borde', x.vidrio)}${x.boca ? caja('cad-anillo', x.boca) : ''}${x.compuerta ? html`<g class="cad-compuerta">${trazo('cad-placa', x.compuerta.placa)}${triangulo(...x.compuerta.senal, 9)}</g>` : ''}${x.letrero ? html`<path id="cad-hueco-${k}" class="cad-hueco" d="${x.letrero.linea}"/><text class="cad-letrero" dy="0.35em"><textPath href="#cad-hueco-${k}" startOffset="${x.letrero.desde}">faltan ${toneladas(Math.round(falta))}</textPath></text>` : ''}</g>`;
/** ``guias``: del punto de cada lugar en el mapa a su fila. */
export function tubos(d, tomas, puesta, guias = []) {
  return html`<svg viewBox="0 0 ${d.ancho} ${d.alto}" width="${d.ancho}" height="${d.alto}" aria-hidden="true" focusable="false">${guias.map((g) => trazo('cad-guia', g))}${d.tomas.map((x, i) => unTubo(x, vacia(tomas[i]) ? ' cad-vacia' : tomas[i].lugar === puesta || tomas[i].depto === puesta ? ' cad-puesto' : '', tomas[i].falta, i))}${unTubo(d.tronco, ' cad-tronco')}${caja('cad-anillo', d.anillo)}</svg>`;
}

// --- Lima y el precio -----------------------------------------------------------------------------------------------------

/** El precio del último día con lo usual de ese mismo día: el de la semana, al lado, contradecía a la cifra grande cuando el precio saltó. */
const delKilo = ({ reciente: r }, dice) => html`<b>${soles(r.valor)}</b><span>${r.variedad}, el kilo, ${fechaCorta(r.fecha)}</span>${dice ? html`<span><strong>${dice}</strong></span>` : ''}<span>hace cuatro semanas, ${soles(r.antes.valor)}</span>`;
/** ``mas``: lo que va debajo del precio de hoy. */
const precioDe = (nodo, fecha, mas) => html`<p class="cad-precio" data-desde="1"><small>Precio al por mayor en Lima</small>${fecha === nodo.hoy.fecha && nodo.reciente ? delKilo(nodo, delDia(nodo)) : html`<b class="cad-solo">${comparado(nodo, fecha) || SD}</b><span>semana al ${fechaCorta(fecha)}</span>`}${mas}</p>`;
export const llegada = (c, precio, fecha, mas = '') => html`<button type="button" class="cad-entra" data-toma=""><small>Entró a Lima</small><b>${t(c.hay)}</b><span class="cad-usuales">de ${t(c.usual)} usuales</span><span class="cad-cambio">${cien(c.cambio)}</span>${oculto('. Ver sus semanas')}</button>${precioDe(precio, fecha, mas)}`;
const EN = { '°C de mínima': (v) => `${v.toLocaleString('es')}\u00a0°C`, 'soles por galón': (v) => `${soles(v)} el galón`, cortes: fmtNumber };
const conUnidad = (x, v) => (EN[x.unidad] ?? ((y) => `${fmtNumber(y)} ${x.unidad}`))(v);
/** Un nodo por semanas se fecha por su semana; uno que se cuenta cada día, por su día. */
const porSemana = ({ serie: l }) => l?.length > 1 && Date.parse(l.at(-1)[0]) - Date.parse(l.at(-2)[0]) === 6048e5;
const estimado = (x) => (/^Estimaci/.test(x.fuente.institucion) ? ', estimado' : '');
/** La cifra lleva su unidad y su fecha: al mirar octubre, lo de diciembre no es de octubre. */
const conDato = (x) => `${conUnidad(x, x.hoy.valor)}${estimado(x)}, ${porSemana(x) ? 'semana ' : ''}al ${fechaCorta(x.hoy.fecha)}${x.normal ? `; lo usual, ${conUnidad(x, x.normal.valor)}` : ''}`;
/** Lo que se mide en las mismas semanas y no es de este alimento. Va al lado y sin flecha ni pregunta: que coincida no dice que influya. Lo que no trajo
 *  un dato esa semana no sale. ``fecha``: la semana que se mira, si no es la última; entonces cada cosa va como estaba esa semana. ``hoy``: el renglón de la chacra. */
export function mientras(enlaces, fecha = null, hoy = '') {
  const son = enlaces.map((e) => (fecha ? enSemana(e.nodo, fecha) : e.nodo)).filter((x) => x.hoy.valor !== null);
  return son.length || hoy ? html`<div class="cad-mientras" data-desde="2"><h3>Mientras tanto</h3><ul>${son.map((x) => html`<li><b>${x.nombre}:</b> ${conDato(x)}</li>`)}${hoy}</ul></div>` : '';
}

// --- La tabla y la fuente -------------------------------------------------------------------------------------------------

const renglon = (x) => html`<tr><th scope="row">${nombreDe(x)}${x.enDepto ? html` <small>${x.depto === '15' ? 'región Lima' : x.enDepto}</small>` : ''}${x.son?.length ? html` <small>${lista(x.son)}</small>` : ''}</th><td>${n(x.hay)}</td><td>${n(x.usual)}</td><td>${dif(x)}</td></tr>`;
export const tabla = (c) => html`<table class="tb-tabla cad-tabla"><thead><tr><th scope="col">Lugar</th><th scope="col">Mandó (t)</th><th scope="col">Suele mandar (t)</th><th scope="col">Diferencia (t)</th></tr></thead><tbody>${c.tomas.map(renglon)}</tbody></table>`;
/** Las mismas 26 semanas de la tira, en números: para quien no la ve, o quiere la cifra. */
export const semanas = (x, a) => html`<table class="tb-tabla cad-tabla"><caption>${nombreDe(x)}, semana por semana</caption><thead><tr><th scope="col">Semana al</th><th scope="col">Mandó (t)</th><th scope="col">Suele mandar (t)</th><th scope="col">Precio en Lima</th></tr></thead><tbody>${a.origen.semanas.map((f, k) => html`<tr><th scope="row">${fechaCorta(f)}</th><td>${n(x.serie[k])}</td><td>${n(x.usual[k])}</td><td>${comparado(a.precio, f) || SD}</td></tr>`).reverse()}</tbody></table>`;
export const fuente = (nodo) => html`Fuente: ${enlace(nodo.fuente.url, nodo.fuente.institucion)}`;
