// «¿De dónde dejó de llegar?» en palabras, tubos y semanas. Solo dibuja lo que da origen-modelo.js. Nada de aquí dice por qué llegó menos: la cuenta
// no lo sabe, y lo que creemos que influye sale aparte, sin cifra, hasta que se mida.
import { html } from '../../lib/dom.js';
import { fmtNumber } from '../../lib/format.js';
import { enlace } from '../piezas.js';
import { lista, soles, toneladas } from '../publico/alimentos-modelo.js';
import { fechaCorta, MES, rangoDeDias, sumaDias } from '../tiempo.js';
import { cabe, caso, racha } from './origen-modelo.js';

const LIMA = '15', SD = 's/d';
const ARTICULO = { Papa: 'la ', Cebolla: 'la ', Zanahoria: 'la ', Limón: 'el ', Tomate: 'el ' };
export const cien = (v) => (v === null ? SD : `${v > 0 ? '+' : v < 0 ? '−' : ''}${fmtNumber(Math.abs(Math.round(v)))}\u00a0%`);
const contra = ({ hay, usual }) => (hay === null || !usual ? null : 100 * (hay / usual - 1));
const t = (v) => (v === null ? SD : toneladas(v));

// --- La respuesta ---------------------------------------------------------------------------------------------------------

/** «los valles de la región Lima», para que no se confunda con la ciudad a la que todo llega. */
const QUIEN = { [LIMA]: { es: 'los valles de la región Lima', mandan: 'mandaron', suelen: 'suelen' } };
const quien = (z) => QUIEN[z.lugar] ?? { es: z.nombre, mandan: 'mandó', suelen: 'suele' };
const nombres = (l) => lista(l.map((z) => (z.lugar === LIMA ? 'la región Lima' : z.nombre)));
const lapso = (n) => (n === 1 ? 'en la semana' : `en ${['', '', 'dos', 'tres', 'cuatro'][n]} semanas`);
const parteDe = (z, c) => Math.round((10 * z.falta) / c.faltaron);
/** «De cada 10 t que faltaron, 9 son de ahí». Con todo el hueco en un solo lugar se dice así. */
const deCadaDiez = (z, c) => (parteDe(z, c) >= 10 ? 'Todo lo que faltó es de ahí.' : `De cada 10 toneladas que faltaron, ${parteDe(z, c)} son de ahí.`);
const masDe = (c) => (c.subieron.length ? ` ${c.subieron.length > 1 ? 'Mandaron' : 'Mandó'} más que de costumbre ${nombres(c.subieron.slice(0, 2))}.` : '');
const llego = (c, que) => `A Lima llegaron ${t(c.hay)} de ${que} ${lapso(c.n)}: ${cien(c.cambio).slice(1)} ${c.cambio < 0 ? 'menos' : 'más'} que lo usual en esta época.`;

const DICE = {
  falta: (c, que) => { const [z] = c.bajaron, q = quien(z); return [`De ${q.es}`, `${q.mandan} ${t(z.hay)} y ${q.suelen} mandar ${t(z.usual)}`, `${llego(c, que)} ${deCadaDiez(z, c)}${masDe(c)}`]; },
  'otro-origen': (c, que) => { const [z] = c.bajaron, q = quien(z); return [`De ${q.es}, y otros lo cubrieron`, `${q.mandan} ${t(z.hay)} y ${q.suelen} mandar ${t(z.usual)}`, `${llego(c, que)}${masDe(c)}`]; },
  sobra: (c, que) => ['No faltó', `llegó ${cien(c.cambio).slice(1)} más que lo usual`, `${llego(c, que)}${masDe(c)}${c.bajaron.length ? ` Quien más bajó: ${nombres(c.bajaron.slice(0, 1))}, ${t(c.bajaron[0].falta)} menos.` : ''}`],
  igual: (c, que) => ['Llegó lo de siempre', 'y de los mismos lugares', llego(c, que)],
  'sin-dato': (c) => ['No se sabe', `falta el dato de una semana entera`, `El mercado no reportó todos los días ${lapso(c.n)}: el total quedaría corto.`],
};
/** La respuesta en tres partes: el titular, su cifra y el total. Las tres salen de la cuenta. */
export const respuesta = (c, alimento) => DICE[caso(c)](c, alimento.toLowerCase());
export function dicho(c, alimento) {
  const [grande, cifra, resto] = respuesta(c, alimento);
  return html`<h2 class="cad-pregunta">¿De dónde dejó de llegar ${ARTICULO[alimento] ?? ''}${alimento.toLowerCase()}?</h2><p class="cad-respuesta"><strong>${grande}:</strong> ${cifra}.</p><p class="cad-resto">${resto}${desdeCuando(c)}</p>`;
}

// --- Las tomas ------------------------------------------------------------------------------------------------------------

const dif = (x) => (x.hay === null || x.usual === null ? SD : x.demas > 0 ? `+${fmtNumber(x.demas)}` : x.falta > 0 ? `−${fmtNumber(x.falta)}` : '0');
const n = (v) => (v === null ? SD : fmtNumber(v));
/** «Lima» es la ciudad a la que llega todo, un departamento que siembra y una provincia: cada vez se dice cuál. */
export const nombreDe = (x) => (x.resto ? 'Otras, o sin decir cuál' : x.lugar === LIMA ? 'Región Lima' : x.lugar === '1501' ? 'Lima (provincia)' : x.nombre);
const leido = (x) => `${nombreDe(x)}: ${t(x.hay)}, suele mandar ${t(x.usual)}`;
const cifras = (x) => html`<span class="cad-hay">${n(x.hay)}</span><span class="cad-de"><i>de </i>${n(x.usual)}</span><span class="cad-dif${x.falta > x.demas ? ' cad-menos' : ''}">${dif(x)}</span>`;
const boton = (x, puesta, abre) => html`<button type="button" data-toma="${x.lugar}" aria-pressed="${String(x.lugar === puesta)}" ${abre === undefined ? '' : html`aria-expanded="${String(abre)}"`} aria-label="${leido(x)}"><b>${nombreDe(x)}</b>${cifras(x)}</button>`;
const toma = (puesta) => (x) => html`<li class="cad-toma">${boton(x, puesta, x.lugar.length === 2 ? false : undefined)}</li>`;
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
export const filas = (c, puesta) => html`<div class="cad-lista"><p class="cad-cab" aria-hidden="true"><b>De norte a sur</b><span>Mandó</span><span>Suele</span><span>Diferencia, t</span></p><ol class="cad-tomas" aria-label="De dónde llega, de norte a sur">${porZona(c.tomas).map(zona(c, puesta))}</ol></div>`;

// --- Los tubos ------------------------------------------------------------------------------------------------------------

const trazo = (clase, d) => (d ? html`<path class="${clase}" d="${d}"/>` : '');
const caja = (clase, r) => html`<rect class="${clase}" x="${r.x}" y="${r.y}" width="${r.ancho}" height="${r.alto}" rx="2.5"/>`;
const unTubo = (x, clase = '', falta = 0) => html`<g class="cad-tubo${clase}">${trazo('cad-vidrio', x.vidrio)}${trazo('cad-lleno', x.lleno)}${trazo('cad-demas', x.demas)}${trazo('cad-raya', x.raya)}${trazo('cad-brillo', x.brillo)}${trazo('cad-borde', x.vidrio)}${x.boca ? caja('cad-anillo', x.boca) : ''}${x.letrero ? html`<text class="cad-letrero" x="${x.letrero.x}" y="${x.letrero.y}" dy="0.35em">faltan ${toneladas(Math.round(falta))}</text>` : ''}</g>`;
/** ``guias``: del punto de cada lugar en el mapa a su fila. */
export function tubos(d, tomas, puesta, guias = []) {
  return html`<svg viewBox="0 0 ${d.ancho} ${d.alto}" width="${d.ancho}" height="${d.alto}" aria-hidden="true" focusable="false">${guias.map((g) => trazo('cad-guia', g))}${d.tomas.map((x, i) => unTubo(x, tomas[i].lugar === puesta || tomas[i].depto === puesta ? ' cad-puesto' : '', tomas[i].falta))}${unTubo(d.tronco, ' cad-tronco')}${caja('cad-anillo', d.anillo)}</svg>`;
}

// --- Lima y el precio -----------------------------------------------------------------------------------------------------

const coma = (v) => v.toFixed(1).replace('.', ',');
/** «3,8 veces lo usual» o «12 % más que lo usual». */
const contraEl = (hoy, antes, que) => { const v = hoy / antes; return v >= 2 ? `${coma(v)} veces ${que}` : Math.abs(v - 1) < 0.01 ? `igual que ${que}` : `${cien(100 * (v - 1)).slice(1)} ${v > 1 ? 'más' : 'menos'} que ${que}`; };
/** Cuánto es contra lo usual o, en una semana pasada, contra la de un año antes: el documento trae lo usual solo de la última. El índice junta todas las
 *  variedades y nadie lo pagó: sirve para comparar y no se escribe en soles. */
export function comparado(nodo, fecha) {
  const en = new Map(nodo.serie), hoy = en.get(fecha), usual = fecha === nodo.hoy.fecha ? nodo.normal?.valor : null, antes = en.get(sumaDias(fecha, -364));
  if (!hoy || !(usual || antes)) return '';
  return usual ? contraEl(hoy, usual, 'lo usual en esta época') : contraEl(hoy, antes, 'un año antes');
}
const delKilo = ({ reciente: r }) => html`<b>${soles(r.valor)}</b><span>${r.variedad}, el kilo, ${fechaCorta(r.fecha)}</span><span>hace cuatro semanas, ${soles(r.antes.valor)}</span>`;
function precioDe(nodo, fecha) {
  const dice = comparado(nodo, fecha);
  return html`<p class="cad-precio"><small>Precio al por mayor en Lima</small>${fecha === nodo.hoy.fecha && nodo.reciente ? html`${delKilo(nodo)}${dice ? html`<span>todas las variedades, esa semana: <strong>${dice}</strong></span>` : ''}` : html`<b class="cad-solo">${dice || SD}</b><span>esa semana</span>`}</p>`;
}
export const llegada = (c, precio, fecha) => html`<button type="button" class="cad-entra" data-toma="" aria-label="Entró a Lima: ${t(c.hay)} de ${t(c.usual)} usuales. Ver sus semanas"><small>Entró a Lima</small><b>${t(c.hay)}</b><span>de ${t(c.usual)} usuales</span><span class="cad-cambio">${cien(c.cambio)}</span></button>${precioDe(precio, fecha)}`;
/** Un salto de precio de después de la última semana: sin esto, «no falta» se leería con un dato viejo. */
const SALTO = 25;
export function despues({ hoy, reciente: r }) {
  const cambio = r && hoy.valor ? 100 * (r.indice / hoy.valor - 1) : 0;
  return Math.abs(cambio) < SALTO ? '' : html`<p class="cad-ojo"><b>Después cambió.</b> El ${fechaCorta(r.fecha)} el kilo de ${r.variedad.toLowerCase()} estaba en ${soles(r.valor)}; cuatro semanas antes, en ${soles(r.antes.valor)}. Las toneladas de esos días todavía no están aquí.</p>`;
}

/** Lo que creemos que influye, como pregunta y con su cifra si ya se lee. Ninguna flecha: todavía no se sabe. */
const PREGUNTA = { calor: '¿Fue el calor?', lluvia: '¿La lluvia?', vias: '¿Las vías cerradas?', diesel: '¿El diésel?' };
const medido = ({ nodo: x }) => (x.hoy.valor === null ? 'Sin dato todavía' : `${x.nombre}: ${x.hoy.valor.toLocaleString('es')}\u00a0°C, estimado${x.normal ? `; lo usual, ${x.normal.valor.toLocaleString('es')}` : ''}`);
export const sinMedir = (enlaces) => html`<div class="cad-falta"><p><b>Lo que todavía no está medido</b></p><ul>${enlaces.map((e) => html`<li title="${e.frase}"><i aria-hidden="true"></i><span><b>${PREGUNTA[e.de] ?? e.nodo.nombre}</b> ${medido(e)}</span></li>`)}</ul></div>`;

// --- Semana por semana ----------------------------------------------------------------------------------------------------

const ALTO = 44;
/** Las semanas de un lugar o del total: la caja es lo usual y lo lleno, lo que llegó. Una semana sin dato queda vacía y sin caja. */
function columnas(x, fechas, i, n) {
  const tope = Math.max(1, ...fechas.map((_, k) => cabe({ hay: x.serie[k], usual: x.usual[k] }))), y = (v) => ALTO * (1 - (v ?? 0) / tope);
  return fechas.map((f, k) => html`<g class="${k <= i && k > i - n ? 'cad-col cad-col-si' : 'cad-col'}"><rect class="cad-col-u" x="${k * 10 + 1.5}" width="7" y="${y(x.usual[k])}" height="${ALTO - y(x.usual[k])}"/><rect class="cad-col-h" x="${k * 10 + 1.5}" width="7" y="${y(x.serie[k])}" height="${ALTO - y(x.serie[k])}"/></g>`);
}
/** Las semanas que vienen, en la misma tira: el pronóstico sigue a la línea y no es otra figura. */
export const FUTURO = 4;
const enX = (k) => k * 10 + 5;
function banda(l, x0, desde, y, abajo, arriba) {
  const van = l.map((s, j) => [enX(x0 + 1 + j), s]), ida = van.map(([x, s]) => `${x} ${y(s[arriba]).toFixed(1)}`), vuelta = [...van].reverse().map(([x, s]) => `${x} ${y(s[abajo]).toFixed(1)}`), punta = `${enX(x0)} ${y(desde).toFixed(1)}`;
  return `M${punta}L${[...ida, ...vuelta].join('L')}Z`;
}
/** El rango se abre desde el último precio; el rombo es lo que ya pasó después. */
function abanico(p, x0, y) {
  const { semanas: l, paso } = p, cerca = l[0].base, centro = `M${enX(x0)} ${y(cerca).toFixed(1)}${l.map((s, j) => `L${enX(x0 + 1 + j)} ${y(s.p50).toFixed(1)}`).join('')}`;
  return html`<path class="cad-abanico" d="${banda(l, x0, cerca, y, 'p10', 'p90')}"/><path class="cad-abanico cad-abanico-c" d="${banda(l, x0, cerca, y, 'p25', 'p75')}"/><path class="cad-linea cad-linea-p" d="${centro}"/>${paso ? html`<path class="cad-punto cad-punto-ya" d="M${enX(x0) + 10 * ((Date.parse(paso.fecha) - Date.parse(p.corte)) / 6048e5)} ${y(paso.valor).toFixed(1)}h0"/>` : ''}`;
}
function linea(nodo, fechas, i, p) {
  const en = new Map(nodo.serie), v = fechas.map((f) => en.get(f) ?? null), tope = 1.08 * Math.max(...v.filter((x) => x !== null), ...(p ? [...p.semanas.map((s) => s.p90), p.paso?.valor ?? 0] : [])), y = (q) => ALTO * (1 - q / tope);
  const d = v.map((q, k) => (q === null ? '' : `${k && v[k - 1] !== null ? 'L' : 'M'}${enX(k)} ${y(q).toFixed(1)}`)).join('');
  return html`${p ? abanico(p, fechas.length - 1, y) : ''}<path class="cad-linea" d="${d}"/>${v[i] === null ? '' : html`<path class="cad-punto" d="M${enX(i)} ${y(v[i]).toFixed(1)}h0"/>`}`;
}
export const semanaDe = (fechas, i, cuantas) => rangoDeDias({ desde: sumaDias(fechas[i], -7 * cuantas + 1), hasta: fechas[i] });
const dibujo = (cuerpo, ancho, dice) => html`<svg viewBox="0 0 ${ancho} ${ALTO}" preserveAspectRatio="none" role="img" aria-label="${dice} La tabla de abajo dice lo mismo.">${cuerpo}</svg>`;
/** El mes va bajo su primera semana. Todas las columnas miden lo mismo, y así cada nombre cae en la suya. */
const meses = (fechas) => html`<div class="cad-meses" aria-hidden="true">${fechas.map((f, k) => html`<span>${k === 0 || f.slice(5, 7) !== fechas[k - 1].slice(5, 7) ? MES[Number(f.slice(5, 7)) - 1] : ''}</span>`)}</div>`;
const conLoQueViene = (fechas) => [...fechas, ...Array.from({ length: FUTURO }, (_, k) => sumaDias(fechas.at(-1), 7 * (k + 1)))];
function viene(p) {
  if (!p) return html`<b>Lo que viene:</b> todavía no hay un pronóstico que haya pasado su prueba.`;
  const { paso, acierto, publicable } = p, ya = paso ? ` El precio del ${fechaCorta(paso.fecha)} ${paso.dentro ? 'quedó dentro de' : 'se salió de'} este rango.` : '';
  return html`${publicable ? '' : html`<span class="tb-ejemplo">En prueba</span> `}<b>Lo que viene:</b> ${p.clase === 'simple' ? 'nada le gana, por ahora, a repetir el último precio.' : 'según el modelo.'} En la prueba, ${Math.round(acierto.cobertura80)} de cada 100 precios cayeron en la franja.${ya ? html`<b>${ya}</b>` : ''}`;
}
/** ``x``: el lugar elegido o el total de Lima. ``botones``: los que mueven las semanas. ``p``: el pronóstico del precio, si hay uno que se pueda mostrar. */
export function tiempo({ x, precio, fechas, i, n: cuantas, desde, botones, p }) {
  const todas = conLoQueViene(fechas), ancho = todas.length * 10;
  return html`<div class="cad-tiempo"><p class="cad-rotulo"><b>${nombreDe(x)}</b><small>${n(x.serie[i])} t en la última semana; suele ser ${n(x.usual[i])}</small></p>${dibujo(columnas(x, fechas, i, cuantas), ancho, `${nombreDe(x)}, ${fechas.length} semanas: lo que mandó y lo que suele mandar.`)}
    <p class="cad-rotulo"><b>Precio al por mayor en Lima</b><small>índice de todas las variedades; ${comparado(precio, fechas[i]) || SD}</small></p>${dibujo(linea(precio, fechas, i, p), ancho, 'Precio al por mayor en las mismas semanas.')}
    <div class="cad-botones">${botones}</div><div class="cad-regla">${meses(todas)}<input type="range" name="semana" aria-label="Semana" min="${desde}" max="${fechas.length - 1}" value="${i}" aria-valuetext="${semanaDe(fechas, i, cuantas)}"></div>
    <p class="cad-viene">${viene(p)}</p></div>`;
}
const dichaRacha = (z, r) => `${QUIEN[z.lugar] ? 'La región Lima lleva' : `${z.nombre} lleva`} ${r} semanas seguidas mandando menos de la mitad de lo usual.`;
export const desdeCuando = (c) => { const [z] = c.bajaron, r = z ? racha(z, c.i) : 0; return r > 1 ? ` ${dichaRacha(z, r)}` : ''; };

// --- La tabla y la fuente -------------------------------------------------------------------------------------------------

const renglon = (x) => html`<tr><th scope="row">${nombreDe(x)}${x.enDepto ? html` <small>${x.enDepto === 'Lima' ? 'región Lima' : x.enDepto}</small>` : ''}${x.son?.length ? html` <small>${lista(x.son)}</small>` : ''}</th><td>${n(x.hay)}</td><td>${n(x.usual)}</td><td>${dif(x)}</td></tr>`;
export const tabla = (c) => html`<table class="tb-tabla cad-tabla"><thead><tr><th scope="col">Lugar</th><th scope="col">Mandó (t)</th><th scope="col">Suele mandar (t)</th><th scope="col">Diferencia (t)</th></tr></thead><tbody>${c.tomas.map(renglon)}</tbody></table>`;
export const fuente = (nodo) => html`Fuente: ${enlace(nodo.fuente.url, nodo.fuente.institucion)}`;
