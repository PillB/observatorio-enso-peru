// Los desvíos en la página: el botón, sus tipos, la lista de al lado, las marcas del mapa y las ventanas. Solo dibuja; qué rutas van lo decide
// desvios.js. No son avisos: ninguna lleva un color de nivel.
import { DEP_NAMES } from '../lib/departamentos.js';
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { comoEsta, esDe, TIPOS } from './desvios.js';
import { chip, enlace } from './piezas.js';
import { fechaConAno } from './tiempo.js';

const NOMBRE = Object.fromEntries(TIPOS.map(([id, , uno]) => [id, uno]));
const cuantas = (n) => `${fmtNumber(n)} ${n === 1 ? 'ruta' : 'rutas'}`;

/** El botón que enciende la capa. */
export const botonDesvios = (m) => html`<button type="button" class="tb-btn" data-desvios aria-pressed="${String(Boolean(m.desvios))}">Desvíos</button>`;

const eligeTipos = ({ tipos, cuantas: n }) => html`<div class="tb-capas tb-tipos-ruta" role="group" aria-label="Qué rutas se muestran">${TIPOS.map(([id, varios]) => html`<button type="button" class="tb-capa tb-suma" data-tiporuta="${id}" aria-pressed="${String(tipos.includes(id))}">${varios} <b>${fmtNumber(n[id])}</b></button>`)}</div>`;

const estado = (ruta, ahora) => { const { clave, palabra } = comoEsta(ruta, ahora); return chip(clave === 'vieja' ? 'atrasado' : 'conteo', palabra); };
const quien = (r) => `${r.emisor}${r.oficial === false ? ' (no oficial)' : ''}`;
/** La restricción en pocas palabras, junto al nombre de la ruta: quien solo mira la lista también la ve. */
const corto = (r) => (r.aviso ? html` <em class="tb-ruta-corto">${r.aviso}</em>` : '');
const renglon = (ahora) => (r) => html`<li><button type="button" data-ruta="${r.id}"><strong>${r.lugar}</strong> <small>${NOMBRE[r.tipo]}, ${quien(r)}. ${comoEsta(r, ahora).palabra}</small>${corto(r)}</button></li>`;
const renglonDepto = (d) => html`<li><button type="button" data-depto="${d.codigo}"><b class="tb-cuenta tb-m-ruta">${fmtNumber(d.cuantas)}</b> <strong>${d.nombre}</strong></button></li>`;

/** Que no haya rutas en la lista no quiere decir que no existan: se dice si ya se buscó en ese departamento y cuándo. */
function sinRutas({ doc, falla, donde, buscado, falta }, ahora) {
  if (!doc) return falla ? 'La lista de rutas no cargó; se vuelve a pedir cada minuto.' : 'Cargando las rutas…';
  if (!donde) return 'Ninguna ruta de los tipos elegidos.';
  return buscado ? `No se encontró ninguna de los tipos elegidos. Última búsqueda: ${fechaConAno(buscado, ahora)}. ${falta}`.trim() : 'Todavía no se revisan los planes de este departamento. Puede haber desvíos que no salen aquí.';
}

/** Lima y el Callao tienen además un plano con todos sus desvíos. */
const botonLima = (codigo) => (['15', '07'].includes(codigo) ? html`<button type="button" class="tb-link" data-planolima>Ver los desvíos de Lima y Callao en un plano</button>` : '');
const cierresSin = (n) => `${fmtNumber(n)} ${n === 1 ? 'cierre' : 'cierres'} sin desvío publicado`;
/** Lo que va al lado del mapa con la capa encendida: en el país, los departamentos; de cerca, cada ruta. */
export function listaDesvios({ desvios: d }, ahora) {
  const l = d.donde ? d.vistas.map(renglon(ahora)) : d.deptos.map(renglonDepto);
  const aviso = !l.length || !d.doc ? html`<p class="tb-vacio" role="status">${sinRutas(d, ahora)}</p>` : '';
  return html`<h3>Desvíos <small>${d.donde ? DEP_NAMES[d.donde] : 'por departamento'}</small></h3>${eligeTipos(d)}
    ${l.length ? html`<ol class="tb-lugares tb-corre tb-rutas" tabindex="0" aria-label="${d.donde ? `Rutas de ${DEP_NAMES[d.donde]}` : 'Departamentos con rutas'}">${l}</ol>` : ''}${aviso}
    ${d.vistas.length ? html`<button type="button" class="tb-link" data-rutas="${d.donde}">Ver ${cuantas(d.vistas.length)} con su recorrido</button>` : ''}${botonLima(d.donde)}
    ${d.cierres.length ? html`<button type="button" class="tb-link" data-cierres="${d.donde}">${cierresSin(d.cierres.length)}</button>` : ''}`;
}

/** Debajo del mapa: qué es cada marca y qué no dice. */
export function pieDesvios({ desvios: d }) {
  if (!d) return '';
  return html`<p class="tb-nota tb-clave tb-pie-rutas"><i class="tb-m-ruta"></i>${d.donde ? 'Lugar del cierre, en el centro de su distrito o provincia. Las rutas que solo pasan por aquí están en la lista.' : 'Cuántas rutas hay en cada departamento.'}${d.lineas.length ? html` <i class="tb-m-carretera"></i>Carretera de una ruta alterna; a rayas, no está en uso hoy.` : ''} No indican que hoy haya un cierre.</p>`;
}

const rombo = ([x, y], r) => `M${x} ${y - r}L${x + r} ${y}L${x} ${y + r}L${x - r} ${y}Z`;
const dondeEsta = (p) => p.rutas.map((r) => `${r.lugar}${r.aviso ? ` (${r.aviso})` : ''}`).slice(0, 4).join('; ') + (p.rutas.length > 4 ? '…' : '');
/** Las carreteras de las rutas entre departamentos. Al tocar una, su ventana. Van debajo de las marcas. */
const carretera = (ahora) => ({ ruta, d }) => html`<g class="tb-carretera${['previsto', 'vieja', 'pasada'].includes(comoEsta(ruta, ahora).clave) ? ' tb-plan' : ''}" data-ruta="${ruta.id}"><title>${ruta.lugar}${ruta.aviso ? ` (${ruta.aviso})` : ''}</title><path class="tb-toca" d="${d}"/><path class="tb-orla" d="${d}"/><path class="tb-via" d="${d}"/></g>`;
/** Las marcas. En el país llevan al departamento; de cerca, a la ruta o a la lista de las que comparten el punto. ``ancho``: lo que mide el dibujo que se ve. */
export function dibujaDesvios(puntos, donde, ancho, lineas = [], ahora = Date.now()) {
  const r = ancho * 0.028;
  const lleva = (p) => (!donde ? html`data-depto="${p.codigo}"` : p.rutas.length > 1 ? html`data-rutas="${p.codigo}"` : html`data-ruta="${p.rutas[0].id}"`);
  return html`<g class="tb-desvios">${lineas.map(carretera(ahora))}${puntos.map((p) => html`<g ${lleva(p)}><title>${donde ? dondeEsta(p) : `${DEP_NAMES[p.codigo]}: ${cuantas(p.rutas.length)}`}</title><path d="${rombo(p.xy, r)}"/><text x="${p.xy[0]}" y="${p.xy[1]}" font-size="${r * 0.95}">${fmtNumber(p.rutas.length)}</text></g>`)}</g>`;
}

// --- Las ventanas -------------------------------------------------------------------------------------------------------

/** Una flecha es un orden de paso; las horas de pase o unos puentes sueltos (``lista``) no lo tienen. */
const por = (s) => html`${s.por.join(s.lista ? ', ' : ' → ')}${s.parcial ? html` <span class="tb-falta">y otras que la fuente no nombra</span>` : ''}`;
const sentidos = (r) => html`<ul class="tb-sentidos">${r.sentidos.map((s) => html`<li><strong>${s.hacia}:</strong> ${por(s)}</li>`)}</ul>`;
const notas = (ids, fuentes) => ids.map((id) => fuentes[id]).map((f, i) => html`${i ? ' · ' : ''}${enlace(f.url, `${f.medio}, ${f.fecha.split('-').reverse().join('/')}`)}`);
const leidoEn = (r, fuentes) => (r.delDia ? enlace(r.enlace, 'Reporte del MTC') || 'Reporte del MTC' : notas(r.fuentes, fuentes));
const oficial = (doc) => (doc?.mapaOficial ? html` ${enlace(doc.mapaOficial, 'Mapa oficial de Sutran')}` : '');
const sinTrazo = (doc) => html`<p class="tb-nota">Aquí no se dibuja su recorrido. Siga la señalización y a la Policía de Tránsito.${oficial(doc)}</p>`;
/** Donde entra el plano (planos.js). Las que no tienen línea lo dicen. */
const suPlano = (r, doc, trazo) => (trazo ? html`<div class="tb-plano" data-plano="${r.id}"></div>${doc?.mapaOficial ? html`<p class="tb-nota">${oficial(doc)}</p>` : ''}` : sinTrazo(doc));

/** Una ruta con todo lo que se sabe de ella, y lo que no. ``trazo``: si tiene plano. */
export function detalleRuta(r, doc, ahora, trazo = '') {
  const datos = [['Qué se cierra', r.lugar], ['Cuándo se usa', r.porque], [r.tipo === 'contingencia' ? 'Qué cambia' : 'Por dónde ir', sentidos(r)], ['Para quién', r.vehiculos || 'La fuente no dice qué vehículos'],
    ['Quién la indica', quien(r)], [r.delDia ? 'Reporte' : 'Publicada', fechaConAno(r.fecha, ahora)], ...(r.confirmada ? [['Vista por última vez', fechaConAno(r.confirmada, ahora)]] : []), ['Leído en', leidoEn(r, doc?.fuentes || {})]];
  return html`<p>${chip('conteo', NOMBRE[r.tipo])} ${estado(r, ahora)}</p>${ojo(r)}${trazo ? suPlano(r, doc, trazo) : ''}<dl class="tb-ruta">${datos.map(([que, dice]) => html`<div><dt>${que}</dt><dd>${dice}</dd></div>`)}</dl>
    ${r.nota ? html`<p>${r.nota}</p>` : ''}${trazo ? '' : sinTrazo(doc)}
    <button type="button" class="tb-link" data-rutas="${r.codigo.slice(0, 2)}">Ver las rutas de ${DEP_NAMES[r.codigo.slice(0, 2)]}</button>`;
}

const ojo = (r) => (r.ojo ? html`<p class="tb-ruta-ojo"><strong>Antes de ir:</strong> ${r.ojo}</p>` : '');
const filaRuta = (ahora) => (r) => html`<tr><th scope="row"><button type="button" class="tb-link" data-ruta="${r.id}">${r.lugar}</button></th><td>${NOMBRE[r.tipo]}</td><td>${ojo(r)}${sentidos(r)}</td><td>${r.vehiculos || '—'}</td><td>${estado(r, ahora)}</td><td>${quien(r)}, ${fechaConAno(r.fecha, ahora)}</td></tr>`;
/** Las rutas de un lugar con sus calles. ``codigo``: un departamento, una marca del mapa o, vacío, todas. */
export function tablaRutas(d, codigo, ahora) {
  const van = d.todas.filter((r) => d.tipos.includes(r.tipo) && esDe(r, codigo)), falta = d.doc?.faltan?.[codigo.slice(0, 2)];
  return html`${falta ? html`<p class="tb-falta">${falta}</p>` : ''}${botonLima(codigo.slice(0, 2))}<p class="tb-nota">El recorrido de cada una se ve al abrirla. Siga la señalización y a la Policía de Tránsito.${oficial(d.doc)}</p>
    <div class="tb-corre-x"><table class="tb-tabla tb-donde"><thead><tr><th scope="col">Qué se cierra</th><th scope="col">Tipo</th><th scope="col">Por dónde ir</th><th scope="col">Para quién</th><th scope="col">Estado</th><th scope="col">Quién y cuándo</th></tr></thead><tbody>${van.map(filaRuta(ahora))}</tbody></table></div>`;
}

const filaCierre = (doc, ahora) => (c) => html`<tr><th scope="row">${c.lugar}</th><td>${c.via || '—'}</td><td>${estado(c, ahora)}</td><td>${c.dice}</td><td>${notas(c.fuentes, doc.fuentes)}</td></tr>`;
/** Dónde no hay por dónde ir, o no se encontró que alguien lo dijera. No se propone nada en su lugar. */
export function tablaCierres(d, codigo, ahora) {
  const van = (d.doc?.cierres || []).filter((c) => esDe(c, codigo));
  return html`<p class="tb-nota">No se encontró un desvío publicado para estos puntos. Eso no prueba que no exista: pregunte antes de viajar.${d.doc?.mapaOficial ? html` ${enlace(d.doc.mapaOficial, 'Mapa oficial de Sutran')}` : ''}</p>
    <div class="tb-corre-x"><table class="tb-tabla tb-donde"><thead><tr><th scope="col">Dónde</th><th scope="col">Vía</th><th scope="col">Estado</th><th scope="col">Qué pasa</th><th scope="col">Leído en</th></tr></thead><tbody>${van.map(filaCierre(d.doc, ahora))}</tbody></table></div>`;
}
