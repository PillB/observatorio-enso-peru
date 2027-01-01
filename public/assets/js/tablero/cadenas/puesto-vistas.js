// «Del mayorista al puesto», dibujado: un tubo por alimento, tan grueso en cada punta como cambió ahí el kilo, y a la salida del puesto, lo que viene, que se
// abre con la misma escala. Debajo, las dos líneas del alimento elegido, visita por visita. Todo es texto: no mide la página.
import { html } from '../../lib/dom.js';
import { soles } from '../publico/alimentos-modelo.js';
import { fechaCorta } from '../tiempo.js';
import { SD, usualDelMes } from './origen-dice.js';
import { conSigno, enPalabras } from './puesto-dice.js';
import { aperturas, hasta } from './puesto-modelo.js';

const MS = (f) => Date.parse(f), n1 = (v) => v.toFixed(1), oculto = (x) => html`<span class="visually-hidden">${x}</span>`;

// --- El tubo --------------------------------------------------------------------------------------------------------------

/** Un tramo de ``x0`` a ``x1``, del cero a lo que cambió: ``a`` al entrar y ``b`` al salir. Lo que subió va hacia arriba y lo que bajó, hacia abajo. */
function tramo(x0, x1, a, b) {
  const m = n1((x0 + x1) / 2);
  return `M${x0} 0V${n1(-a)}C${m} ${n1(-a)} ${m} ${n1(-b)} ${x1} ${n1(-b)}V0Z`;
}
const que = (v) => (v < 0 ? 'pue-baja' : 'pue-sube');
/** Las dos puntas con el mismo sentido son un solo tubo. Si una subió y la otra bajó, pasa por el cero al medio y cambia de color. Sin dato en una, una línea de
 *  puntos: un tubo que se cierra se leería como que ahí no cambió. */
export function partes({ mayor, puesto }, k) {
  if (mayor === null || puesto === null) return [{ clase: 'pue-hueco', d: 'M0 0H100' }];
  if (mayor * puesto >= 0) return [{ clase: que(mayor || puesto), d: tramo(0, 100, mayor * k, puesto * k) }];
  return [{ clase: que(mayor), d: tramo(0, 50, mayor * k, 0) }, { clase: que(puesto), d: tramo(50, 100, 0, puesto * k) }];
}
/** El tubo lleno, con sus dos anillos y su cero. ``x``: lo que cambió cada punta; ``cero``: a qué altura de la fila va el cero. */
function tubo(x, k, alto, cero) {
  const son = partes(x, k), aro = (donde, v) => (v === null ? '' : html`<svg x="${donde}" overflow="visible"><rect class="pue-aro" x="-3" width="6" rx="2" y="${n1(cero - Math.max(0, v * k) - 3)}" height="${n1(Math.abs(v * k) + 6)}"/></svg>`);
  return html`<svg class="pue-tubo" height="${alto}" aria-hidden="true"><svg viewBox="0 ${n1(-cero)} 100 ${alto}" width="100%" height="100%" preserveAspectRatio="none"><path class="pue-eje" d="M0 0H100"/>${son.map((s) => html`<path class="${s.clase}" d="${s.d}"/>`)}</svg>${aro('0%', x.mayor)}${aro('100%', x.puesto)}</svg>`;
}

// --- Lo que viene ---------------------------------------------------------------------------------------------------------

/** La franja sale de donde quedó el precio en el puesto y se abre hasta la última semana, en la misma escala del tubo. ``abre``: de 0 a 1, cuánto va abierta. */
export function franja(a, k, abre = 1) {
  const l = aperturas(a), de = MS(a.r.fecha), fin = MS(l.at(-1).fecha), va = a.cambiopuesto, en = (s, v) => `${n1((100 * (MS(s.fecha) - de)) / (fin - de))} ${n1(-(va + v * abre) * k)}`, sale = `M0 ${n1(-va * k)}L`;
  return { banda: `${sale}${l.map((s) => en(s, s.arriba)).join('L')}L${[...l].reverse().map((s) => en(s, s.abajo)).join('L')}Z`, medio: `${sale}${l.map((s) => en(s, s.medio)).join('L')}`, fin: l.at(-1) };
}
/** Dónde va el precio de cada punta de la franja: a su altura, sin pisarse y sin salirse de su fila. */
const LETRA = 15;
export function puntas(arriba, abajo, alto) {
  const medio = Math.max(LETRA, Math.min(alto - LETRA, (arriba + abajo) / 2)), lejos = Math.max(LETRA / 2, Math.min((abajo - arriba) / 2, medio - LETRA / 2, alto - LETRA / 2 - medio));
  return [medio - lejos, medio + lejos];
}
/** Un alimento sin pronóstico dice, en su sitio, lo que costó ese mes en otros años: vacío parecía que no había cargado. Empieza por los años: «lo usual en enero», en
 *  esa columna, se leía primero como un pronóstico. */
function suele({ r }) {
  const u = r.indice === r.valor ? usualDelMes(r) : null;
  return html`<span class="pue-viene pue-suele">${u && r.normal?.anos ? html`${oculto('. ')}<small>De ${r.normal.anos.join(' a ')}, en ${u.mes}: cerca de ${soles(u.valor)}</small>` : ''}</span>`;
}
/** Mientras se miran los días de antes, la franja no está: sale del precio de hoy. Las puntas van en soles solo si el rango es de la misma variedad que el precio. */
function abanico(a, k, alto, cero, abre) {
  if (!abre) return html`<span class="pue-viene"></span>`;
  if (!a.pronostico || a.cambiopuesto === null) return suele(a);
  const f = franja(a, k, abre), en = (v) => cero - (a.cambiopuesto + v) * k, y = puntas(en(f.fin.arriba), en(f.fin.abajo), alto), mismo = a.r.indice === a.r.valor;
  const punta = (v, en) => html`<text x="100%" dx="6" y="${n1(en)}" dy="0.35em">${soles(a.r.valor + v)}</text>`;
  return html`<span class="pue-viene"><svg class="pue-abanico" height="${alto}" aria-hidden="true"><svg viewBox="0 ${n1(-cero)} 100 ${alto}" width="100%" height="100%" preserveAspectRatio="none"><path class="pue-banda" d="${f.banda}"/><path class="pue-medio" d="${f.medio}"/></svg>${mismo && abre === 1 ? html`${punta(f.fin.arriba, y[0])}${punta(f.fin.abajo, y[1])}` : ''}</svg>${mismo ? oculto(`. El ${fechaCorta(f.fin.fecha)}, entre ${soles(a.r.valor + f.fin.abajo)} y ${soles(a.r.valor + f.fin.arriba)}`) : ''}</span>`;
}

// --- Las filas ------------------------------------------------------------------------------------------------------------

/** El toldo de un puesto: dice qué punta es esa sin leer. */
const TOLDO = html`<svg class="pue-toldo" viewBox="0 0 24 22" aria-hidden="true"><path class="pue-caja" d="M3.5 8V21H20.5V8"/><path class="pue-tela" d="M1 1H23V8A2.75 2.75 0 0 1 17.5 8A2.75 2.75 0 0 1 12 8A2.75 2.75 0 0 1 6.5 8A2.75 2.75 0 0 1 1 8Z"/><path class="pue-raya" d="M6.5 1V8A2.75 2.75 0 0 0 12 8V1ZM17.5 1V8A2.75 2.75 0 0 0 23 8V1Z"/></svg>`;
/** «bajó 2,40», y debajo «lo usual, S/ 2,66»: con el signo solo, bajar y seguir caro se leía como un error. En soles, los cinco se comparan; con uno en por ciento y otro
 *  en «veces», no. */
const cambioEn = (v) => (v === null ? '' : html` <i>${enPalabras(v)}</i>`);
const loUsualDe = ({ normal }) => (normal ? `lo usual, ${soles(normal.valor)}` : '');
/** ``m``: el momento. ``fecha``: la de la visita que se lee; ``dibujo(a)``: lo que cambió cada punta, que entre visitas va por el medio. */
function fila(a, m, { k, alto, cero }) {
  const x = m.cifras(a), precio = hasta(a.visitas.puesto, m.fecha), viejo = a.hasta < m.fecha ? ` al ${fechaCorta(a.hasta)}` : '', veces = m.alFinal ? loUsualDe(a.r) : '';
  return html`<li><button type="button" class="pue-fila" data-alimento="${a.id}" aria-pressed="${String(a.id === m.elegido)}"><b class="pue-nombre">${a.nombre}</b><span class="pue-mayor"><small>al por mayor </small>${conSigno(x.mayor)}</span>${tubo(m.dibujo(a), k, alto, cero)}<span class="pue-puesto">${TOLDO}<span><b>${oculto('. En el puesto, ')}${precio === null ? SD : soles(precio)}</b>${cambioEn(x.puesto)}${veces ? html`<small class="pue-veces">${veces}</small>` : ''}${viejo ? html`<small>${viejo}</small>` : ''}</span></span>${m.viene ? abanico(a, k, alto, cero, precio === null ? 0 : m.abre) : ''}</button></li>`;
}
/** ``p``: lo que preparó puesto-modelo.js. ``e``: la escala. */
export function filas(p, m, { k, altos, ceros }) {
  const desde = p.l[0].desde;
  return html`<div class="pue-filas${m.viene ? '' : ' pue-sin-viene'}"><div class="pue-cabeza" aria-hidden="true"><span><b class="pue-corto">Al por mayor</b><span class="pue-ancho"><b>Cambió al por mayor,</b> S/ por kilo, desde el ${fechaCorta(desde)}</span></span><b>En el puesto<span class="pue-largo">: precio y cambio</span></b>${m.viene ? html`<span></span>` : ''}</div>
    <ul>${p.l.map((a, i) => fila(a, m, { k, alto: altos[i], cero: ceros[i] }))}</ul></div>`;
}
/** De cada 10, las veces que el precio en el puesto cae en su franja. */
export const VECES = '7 u 8';
/** Va antes de los tubos: leída después, el grosor ya se tomó por la cantidad de comida (probadores, rondas 5 y 6). */
export function clave({ l }, viene) {
  const fin = viene && l.find((a) => a.pronostico)?.pronostico.semanas.at(-1).fecha;
  return html`<p class="cad-clave pue-clave" data-desde="1"><span><b>Más grueso, cambió más el precio del kilo:</b></span><span><i class="pue-c-sube"></i>subió</span><span><i class="pue-c-baja"></i>bajó</span>${fin ? html`<span data-desde="2"><i class="pue-c-viene"></i>lo más probable hasta el ${fechaCorta(fin)}</span>` : ''}</p>`;
}

// --- Las dos líneas del elegido -------------------------------------------------------------------------------------------

const ALTO = 100;
const cambios = (serie, desde) => { const base = hasta(serie, desde); return base === null ? [] : serie.filter(([, v]) => v !== null).map(([f, v]) => [f, v - base]); };
/** Marcas redondas para el eje: tres o cuatro, con el cero. */
export function marcas(abajo, arriba) {
  const paso = [0.1, 0.2, 0.5, 1, 2, 5, 10].find((q) => (arriba - abajo) / q <= 4) ?? 20, l = [];
  for (let v = Math.ceil(abajo / paso); v * paso <= arriba; v += 1) l.push(Math.round(v * paso * 100) / 100 || 0);
  return l;
}
/** Cuánto cambió cada punta desde el mismo día: las dos salen del mismo cero, y así se ve cuál se movió antes sin restar un precio de otro. */
export function lineas(a, m) {
  const mayor = cambios(a.visitas.mayor, a.desde), puesto = cambios(a.visitas.puesto, a.desde), todo = [...mayor, ...puesto], v = todo.map(([, q]) => q), x = m.cifras(a);
  if (!mayor.length || !puesto.length) return '';
  const abajo = Math.min(0, ...v) - 0.1, arriba = Math.max(0, ...v) + 0.1, t0 = Math.min(...todo.map(([f]) => MS(f))), t1 = Math.max(MS(a.hasta), ...todo.map(([f]) => MS(f)));
  const enX = (f) => (100 * (MS(f) - t0)) / (t1 - t0), enY = (q) => (ALTO * (arriba - q)) / (arriba - abajo), d = (l) => l.map(([f, q], k) => `${k ? 'L' : 'M'}${n1(enX(f))} ${n1(enY(q))}`).join('');
  const antes = (l) => l.filter(([f]) => f <= m.fecha), raya = (clase, l) => html`<path class="${clase} cad-luego" d="${d(l)}"/><path class="${clase}" d="${d(antes(l))}"/>`;
  const bola = ([f, q]) => html`<svg x="${n1(enX(f))}%" y="${n1(enY(q))}%" overflow="visible"><circle class="pue-bola${f > m.fecha ? ' cad-luego' : ''}" r="${f === m.fecha ? 5 : 2.5}"/></svg>`;
  const eje = marcas(abajo, arriba), dias = [puesto[0][0], a.desde, a.hasta];
  return html`<div class="pue-lineas"><div class="pue-rotulo"><b>${a.nombre}, soles por kilo</b><small data-desde="1">Cuánto cambió desde el ${fechaCorta(a.desde)}</small><span><i class="pue-c-mayor"></i>al por mayor <strong>${conSigno(x.mayor)}</strong></span><span><i class="pue-c-puesto"></i>en el puesto <strong>${conSigno(x.puesto)}</strong></span></div>
    <div class="pue-cuadro"><svg class="pue-dibujo" role="img" aria-label="Cuánto cambió el precio al por mayor y en el puesto desde el ${fechaCorta(a.desde)}. Está en la tabla de visitas, más abajo."><svg viewBox="0 0 100 ${ALTO}" width="100%" height="100%" preserveAspectRatio="none">${eje.map((q) => html`<path class="${q ? 'cad-eje' : 'pue-cero'}" d="M0 ${n1(enY(q))}H100"/>`)}<path class="pue-desde" d="M${n1(enX(a.desde))} 0V${ALTO}"/>${raya('pue-l-mayor', mayor)}${raya('pue-l-puesto', puesto)}</svg>${eje.map((q) => html`<text class="pue-marca" x="0" dx="-6" y="${n1(enY(q))}%" dy="0.35em">${q > 0 ? '+' : q < 0 ? '−' : ''}${Math.abs(q).toLocaleString('es')}</text>`)}${puesto.map(bola)}</svg>
    <svg class="pue-dias" height="16" aria-hidden="true">${dias.map((f, k) => html`<text x="${n1(enX(f))}%" y="12" class="pue-dia-${k}">${fechaCorta(f)}</text>`)}</svg></div></div>`;
}

// --- La tabla -------------------------------------------------------------------------------------------------------------

const celda = (v) => (v === null ? SD : soles(v));
export function tabla(p) {
  return html`<table class="tb-tabla cad-tabla"><caption>Del mayorista al puesto, soles por kilo</caption><thead><tr><th scope="col">Alimento</th><th scope="col" class="num">En el puesto</th><th scope="col">Día</th><th scope="col" class="num">Cuatro semanas antes</th><th scope="col" class="num">Cambió</th><th scope="col" class="num">Al por mayor cambió</th><th scope="col">En el puesto es</th><th scope="col">Al por mayor es</th></tr></thead>
    <tbody>${p.l.map((a) => html`<tr><th scope="row">${a.nombre}</th><td class="num">${celda(a.r.valor)}</td><td>${fechaCorta(a.hasta)}</td><td class="num">${celda(a.r.antes.valor)}</td><td class="num">${conSigno(a.cambiopuesto)}</td><td class="num">${conSigno(a.cambiomayor)}</td><td>${a.r.variedad}</td><td>${a.mayor?.reciente?.variedad ?? ''}</td></tr>`)}</tbody></table>`;
}
/** El de ese día o, si ese día no hubo, el último de esa semana con su fecha. */
function deEseDia(serie, fecha) {
  const v = hasta(serie, fecha), dia = serie.filter(([f, q]) => f <= fecha && q !== null).at(-1)?.[0];
  return html`${celda(v)}${v !== null && dia !== fecha ? html` <small>(${fechaCorta(dia)})</small>` : ''}`;
}
export function visitas(a) {
  return html`<table class="tb-tabla cad-tabla"><caption>${a.nombre}, visita por visita, soles por kilo</caption><thead><tr><th scope="col">Día</th><th scope="col" class="num">En el puesto</th><th scope="col" class="num">Al por mayor</th></tr></thead>
    <tbody>${a.visitas.puesto.map(([f, v]) => html`<tr><th scope="row">${fechaCorta(f)}</th><td class="num">${celda(v)}</td><td class="num">${deEseDia(a.visitas.mayor, f)}</td></tr>`)}</tbody></table>`;
}
