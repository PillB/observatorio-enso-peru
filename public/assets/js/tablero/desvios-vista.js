// Los desvíos en la página: el botón, sus tipos, la lista de al lado, las marcas del mapa y las ventanas. Solo dibuja; qué rutas van lo decide
// desvios.js. No son avisos: ninguna lleva un color de nivel.
import { DEP_NAMES } from '../lib/departamentos.js';
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { comoEsta, enUso, esDe, sinRevisar, TIPOS } from './desvios.js';
import { rutasDelCierre } from './desvios-cortes.js';
import { chip, enlace } from './piezas.js';
import { cuando, fechaConAno } from './tiempo.js';

const NOMBRE = Object.fromEntries(TIPOS.map(([id, , uno]) => [id, uno]));
const cuantas = (n) => `${fmtNumber(n)} ${n === 1 ? 'ruta' : 'rutas'}`;

/** El botón que enciende la capa. */
export const botonDesvios = (m) => html`<button type="button" class="tb-btn" data-desvios aria-pressed="${String(Boolean(m.desvios))}">Desvíos</button>`;

const eligeTipos = ({ tipos, cuantas: n, cierres, verCierres }) => html`<div class="tb-capas tb-tipos-ruta" role="group" aria-label="Qué se muestra">${TIPOS.map(([id, varios]) => html`<button type="button" class="tb-capa tb-suma" data-tiporuta="${id}" aria-pressed="${String(tipos.includes(id))}">${varios} <b>${fmtNumber(n[id])}</b></button>`)}<button type="button" class="tb-capa tb-suma" data-vercierres aria-pressed="${String(verCierres)}">Vías cerradas <b>${fmtNumber(cierres.length)}</b></button></div>`;

const estado = (ruta, ahora) => { const { hoy, palabra } = comoEsta(ruta, ahora); return chip(hoy ? 'conteo' : 'atrasado', palabra); };
const quien = (r) => `${r.emisor}${r.oficial === false ? ' (no oficial)' : ''}`;
/** La restricción en pocas palabras, junto al nombre de la ruta: quien solo mira la lista también la ve. */
const cortada = (r) => r.cortes?.some((c) => c.segura && c.estado === 'cerrado');
const corto = (r) => { const dice = r.aviso || (cortada(r) ? 'Esta ruta también tiene un cierre' : ''); return dice ? html` <em class="tb-ruta-corto">${dice}</em>` : ''; };
const renglon = (ahora) => (r) => html`<li><button type="button" data-ruta="${r.id}"><strong>${r.lugar}</strong> <small>${NOMBRE[r.tipo]}, ${quien(r)}. ${comoEsta(r, ahora).palabra}</small>${corto(r)}</button></li>`;
const renglonDepto = (d) => html`<li><button type="button" data-depto="${d.codigo}"><b class="tb-cuenta tb-m-ruta">${fmtNumber(d.cuantas)}</b> <strong>${d.nombre}</strong></button></li>`;

/** Que no haya rutas en la lista no quiere decir que no existan: se dice si ya se buscó en ese departamento y cuándo. */
function sinRutas({ doc, falla, donde, buscado, falta }, ahora) {
  if (!doc) return falla ? 'La lista de rutas no cargó; se vuelve a pedir cada minuto.' : 'Cargando las rutas…';
  if (!donde) return 'Ninguna ruta de los tipos elegidos.';
  return buscado ? `Ninguna ruta de los tipos elegidos al ${fechaConAno(buscado, ahora)}. Puede haber otras: pregunte antes de viajar. ${falta}`.trim() : 'Sin datos de desvíos en este departamento.';
}

/** Lima y el Callao tienen además un plano con todos sus desvíos. Se abre también desde el mapa del país. */
const botonLima = (codigo) => (['', '15', '07'].includes(codigo) ? html`<button type="button" class="tb-link" data-planolima>Plano de Lima y Callao</button>` : '');
const cuantosCierres = (n) => `Ver ${fmtNumber(n)} ${n === 1 ? 'vía cerrada' : 'vías cerradas'}`;
/** Lo que no se pudo leer se nombra: si solo faltara, parecería que esa ruta no existe. */
function noSeLee({ doc, donde }) {
  const l = (doc?.malas || []).filter((m) => !donde || !m.codigo || m.codigo.startsWith(donde));
  if (!l.length) return '';
  const nombres = `${l.slice(0, 3).map((m) => m.nombre).join('; ')}${l.length > 3 ? ` y ${fmtNumber(l.length - 3)} más` : ''}`;
  return html`<p class="tb-falta tb-de-la-lista" role="status">${l.length === 1 ? 'Un registro no se pudo leer y no sale' : `${fmtNumber(l.length)} registros no se pudieron leer y no salen`}: ${nombres}.</p>`;
}
/** De cuándo es la lista, y si es una copia porque la nueva no llegó. */
function deCuando({ doc, falla }, ahora) {
  if (!doc) return '';
  const copia = falla ? ` No se pudo volver a leer: es la copia de ${cuando(new Date(doc.leida).toISOString(), ahora)}.` : '', dia = fechaConAno(doc.revisado, ahora);
  if (sinRevisar(doc, ahora)) return html`<p class="tb-falta tb-de-la-lista" role="status" data-desde="1">Esta lista es del ${dia} y puede haber cambiado. Pregunte antes de salir.${copia}</p>`;
  return html`<p class="tb-nota tb-de-la-lista" data-desde="1">${doc.demo ? 'Rutas inventadas, de ejemplo. ' : ''}Lista revisada el ${dia}.${copia}</p>`;
}

/** Lo que va al lado del mapa con la capa encendida: en el país, los departamentos; de cerca, cada ruta. */
export function listaDesvios({ desvios: d }, ahora) {
  const l = d.donde ? d.vistas.map(renglon(ahora)) : d.deptos.map(renglonDepto);
  const aviso = !l.length || !d.doc ? html`<p class="tb-vacio" role="status">${sinRutas(d, ahora)}</p>` : '';
  return html`<h3>Desvíos <small>${d.donde ? DEP_NAMES[d.donde] : 'por departamento'}</small></h3>${eligeTipos(d)}
    ${l.length ? html`<ol class="tb-lugares tb-corre tb-rutas" tabindex="0" aria-label="${d.donde ? `Rutas de ${DEP_NAMES[d.donde]}` : 'Departamentos con rutas'}">${l}</ol>` : ''}${aviso}
    ${d.vistas.length ? html`<button type="button" class="tb-link" data-rutas="${d.donde}">Ver ${cuantas(d.vistas.length)} en una lista</button>` : ''}${botonLima(d.donde)}
    ${d.cierres.length ? html`<button type="button" class="tb-link" data-cierres="${d.donde}">${cuantosCierres(d.cierres.length)}</button>` : ''}${noSeLee(d)}${deCuando(d, ahora)}`;
}

/** Debajo del mapa: qué es cada marca y qué no dice. */
export function pieDesvios({ desvios: d, capa }) {
  if (!d) return '';
  return html`${capa?.falta ? html`<p class="tb-falta">El mapa va sin color: ${capa.motivo}.</p>` : ''}<p class="tb-nota tb-clave tb-pie-rutas" data-desde="1"><i class="tb-m-ruta"></i>${d.donde ? html`Lugar aproximado del cierre. <span data-desde="3">Las rutas de paso están en la lista.</span>` : 'Cuántas rutas hay en cada departamento.'}${d.lineas.length ? html` <i class="tb-m-carretera"></i>Ruta alterna; a rayas, es un plan o va sin confirmar hoy.` : ''} No indican que hoy haya un cierre.${d.verCierres && d.cierres.length ? html` <i class="tb-m-cruz">✕</i>Vía cerrada o con límite${d.cierres.every((c) => c.punto) ? '' : '; con aro, lugar aproximado'}.` : ''}</p>`;
}

const rombo = ([x, y], r) => `M${x} ${y - r}L${x + r} ${y}L${x} ${y + r}L${x - r} ${y}Z`;
const dondeEsta = (p) => p.rutas.map((r) => `${r.lugar}${r.aviso ? ` (${r.aviso})` : ''}`).slice(0, 4).join('; ') + (p.rutas.length > 4 ? '…' : '');
/** Las carreteras de las rutas entre departamentos. Al tocar una, su ventana. Van debajo de las marcas. */
const claseVia = (ruta, ahora) => (cortada(ruta) ? ' tb-cortada' : enUso(ruta, ahora) ? '' : ' tb-plan');
const carretera = (ahora) => ({ ruta, d }) => html`<g class="tb-carretera${claseVia(ruta, ahora)}" data-ruta="${ruta.id}"><title>${ruta.lugar}${ruta.aviso ? ` (${ruta.aviso})` : ''}</title><path class="tb-toca" d="${d}"/><path class="tb-orla" d="${d}"/><path class="tb-via" d="${d}"/></g>`;
const aspa = (x, y, r) => `M${x - r} ${y - r}L${x + r} ${y + r}M${x + r} ${y - r}L${x - r} ${y + r}`;
/** La cruz de una vía cerrada. Si en el mismo punto hay una marca de ruta, va a su lado: se tienen que ver las dos. */
const cruz = (r, ocupados) => ({ codigo, suyos, xy: [x, y], exacto }) => {
  const cx = ocupados.has(`${x},${y}`) ? x + r * 1.7 : x, d = aspa(cx, y, r * 0.42);
  return html`<g class="tb-cierre" data-cierres="${codigo}"><title>${suyos.map((c) => `${c.lugar}${c.via ? `, ${c.via}` : ''}`).slice(0, 4).join('; ')}${exacto ? '' : '. En el centro de su distrito o provincia'}</title><circle class="tb-toca${exacto ? '' : ' tb-aro'}" cx="${cx}" cy="${y}" r="${r}"/><path class="tb-orla" d="${d}"/><path class="tb-aspa" d="${d}"/></g>`;
};
/** Las marcas. En el país llevan al departamento; de cerca, a la ruta o a la lista de las que comparten el punto. ``ancho``: lo que mide el dibujo que se ve. */
export function dibujaDesvios({ puntos, donde, ancho, lineas = [], cruces = [] }, ahora = Date.now()) {
  const r = ancho * 0.028;
  const lleva = (p) => (!donde ? html`data-depto="${p.codigo}"` : p.rutas.length > 1 ? html`data-rutas="${p.codigo}"` : html`data-ruta="${p.rutas[0].id}"`);
  return html`<g class="tb-desvios">${lineas.map(carretera(ahora))}${cruces.map(cruz(r, new Set(puntos.map((p) => p.xy.join()))))}${puntos.map((p) => html`<g ${lleva(p)}><title>${donde ? dondeEsta(p) : `${DEP_NAMES[p.codigo]}: ${cuantas(p.rutas.length)}`}</title><path d="${rombo(p.xy, r)}"/><text x="${p.xy[0]}" y="${p.xy[1]}" font-size="${r * 0.95}">${fmtNumber(p.rutas.length)}</text></g>`)}</g>`;
}

// --- Las ventanas -------------------------------------------------------------------------------------------------------

/** Una flecha es un orden de paso; las horas de pase o unos puentes sueltos (``lista``) no lo tienen. */
const por = (s) => html`${s.por.join(s.lista ? ', ' : ' → ')}${s.parcial ? html` <span class="tb-falta">y otras</span>` : ''}`;
const sentidos = (r) => html`<ul class="tb-sentidos">${r.sentidos.map((s) => html`<li><strong>${s.hacia}:</strong> ${por(s)}</li>`)}</ul>`;
const notas = (ids, fuentes) => ids.map((id) => fuentes[id]).map((f, i) => html`${i ? ' · ' : ''}${enlace(f.url, `${f.medio}, ${f.fecha.split('-').reverse().join('/')}`)}`);
const leidoEn = (r, fuentes) => (r.delDia ? enlace(r.enlace, 'Reporte del MTC') || 'Reporte del MTC' : notas(r.fuentes, fuentes));
const oficial = (doc) => (doc?.mapaOficial ? html` ${enlace(doc.mapaOficial, 'Mapa oficial de Sutran')}` : '');
/** Donde entra el plano, o que no lo hay (planos.js). */
const suPlano = (r, doc) => html`<div class="tb-plano" data-plano="${r.id}"></div>${doc?.mapaOficial ? html`<p class="tb-nota" data-desde="1">${oficial(doc)}</p>` : ''}`;

const unCorte = (ahora) => (c) => html`<li>${c.lugar}${c.via ? `, ${c.via}` : ''}. ${comoEsta(c, ahora).palabra}. ${c.dice}${c.segura ? '' : ' Puede ser en otra vía.'}</li>`;
/** Lo que se cierra en la propia ruta alterna. */
export const susCortes = (r, ahora) => html`${r.cortes?.length ? html`<div class="tb-ruta-ojo tb-cortes"><strong>${cortada(r) ? 'Esta ruta también tiene un cierre:' : 'Hay un cierre en un distrito por donde pasa esta ruta:'}</strong><ul>${r.cortes.map(unCorte(ahora))}</ul></div>` : ''}${r.sinComparar ? html`<p class="tb-falta">${r.sinComparar}</p>` : ''}`;

/** Una ruta con todo lo que se sabe de ella, y lo que no. */
export function detalleRuta(r, doc, ahora) {
  const datos = [['Qué se cierra', r.lugar], ['Cuándo se usa', r.porque], [r.tipo === 'contingencia' ? 'Qué cambia' : 'Por dónde ir', sentidos(r)], ['Para quién', r.vehiculos || 'Pregunte si su vehículo puede pasar'],
    ['Quién la indica', quien(r)], [r.delDia ? 'Reporte' : 'Publicada', r.fecha ? fechaConAno(r.fecha, ahora) : 'Sin fecha'], ...(r.confirmada ? [['Vista por última vez', fechaConAno(r.confirmada, ahora)]] : []), ['Leído en', leidoEn(r, doc?.fuentes || {})]];
  return html`<p>${chip('conteo', NOMBRE[r.tipo])} ${estado(r, ahora)}</p>${ojo(r)}<div data-cortes="${r.id}">${susCortes(r, ahora)}</div>${suPlano(r, doc)}<dl class="tb-ruta">${datos.map(([que, dice]) => html`<div><dt>${que}</dt><dd>${dice}</dd></div>`)}</dl>
    ${r.nota ? html`<p>${r.nota}</p>` : ''}
    <button type="button" class="tb-link" data-rutas="${r.codigo.slice(0, 2)}">Ver las rutas de ${DEP_NAMES[r.codigo.slice(0, 2)]}</button>`;
}

const ojo = (r) => (r.ojo ? html`<p class="tb-ruta-ojo"><strong>Antes de ir:</strong> ${r.ojo}</p>` : '');
const filaRuta = (ahora) => (r) => html`<tr data-cae="${r.codigo || ''}"><th scope="row"><button type="button" class="tb-link" data-ruta="${r.id}">${r.lugar}</button></th><td>${NOMBRE[r.tipo]}</td><td>${ojo(r)}${cortada(r) ? corto({ cortes: r.cortes }) : ''}${sentidos(r)}</td><td>${r.vehiculos || '—'}</td><td>${estado(r, ahora)}</td><td>${quien(r)}${r.fecha ? `, ${fechaConAno(r.fecha, ahora)}` : ''}</td></tr>`;
/** Las rutas de un lugar con sus calles. ``codigo``: un departamento, una marca del mapa o, vacío, todas. */
export function tablaRutas(d, codigo, ahora) {
  const van = d.todas.filter((r) => d.tipos.includes(r.tipo) && esDe(r, codigo)), falta = d.doc?.faltan?.[codigo.slice(0, 2)];
  return html`${falta ? html`<p class="tb-falta">${falta}</p>` : ''}${botonLima(codigo.slice(0, 2))}<p class="tb-nota" data-desde="2">El recorrido de cada una se ve al abrirla. Siga la señalización y a la Policía de Tránsito.${oficial(d.doc)}</p>
    <div class="tb-corre-x"><table class="tb-tabla tb-donde"><thead><tr><th scope="col">Qué se cierra</th><th scope="col">Tipo</th><th scope="col">Por dónde ir</th><th scope="col">Para quién</th><th scope="col">Estado</th><th scope="col">Quién y cuándo</th></tr></thead><tbody>${van.map(filaRuta(ahora))}</tbody></table></div>`;
}

const irPor = (c, d) => { const van = rutasDelCierre(c, d.todas); return van.length ? van.map((r) => html`<button type="button" class="tb-link" data-ruta="${r.id}">${NOMBRE[r.tipo]}: ${r.sentidos[0].por.join(' → ')}</button>${corto(r)}`) : 'No se encontró'; };
const filaCierre = (d, ahora) => (c) => html`<tr data-cae="${c.codigo}"><th scope="row">${c.lugar}${c.punto ? '' : html`<small class="tb-linea">Sin punto exacto</small>`}</th><td>${c.via || '—'}</td><td>${estado(c, ahora)}</td><td>${irPor(c, d)}</td><td>${c.dice}</td><td>${leidoEn(c, d.doc?.fuentes || {})}</td></tr>`;
/** Cada vía cerrada con la ruta que la rodea. Donde nadie publicó una, se dice, y no se propone nada en su lugar. */
export function tablaCierres(d, codigo, ahora) {
  const van = d.cerradas.filter((c) => esDe(c, codigo));
  return html`<p class="tb-nota" data-desde="2">«No se encontró»: sin desvío publicado. Pregunte antes de viajar.${oficial(d.doc)}</p>
    <div class="tb-corre-x"><table class="tb-tabla tb-donde"><thead><tr><th scope="col">Dónde</th><th scope="col">Vía</th><th scope="col">Estado</th><th scope="col">Por dónde ir</th><th scope="col">Qué pasa</th><th scope="col">Leído en</th></tr></thead><tbody>${van.map(filaCierre(d, ahora))}</tbody></table></div>`;
}
