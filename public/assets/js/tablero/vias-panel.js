// Lo que va al lado del mapa de vías: dos cifras, tránsito interrumpido y restringido; cada vía cerrada, a la vista; y la cuenta por lugar, que
// termina en su total. Solo dibuja: las cuentas son de capa-vias.js.
import { DEP_NAMES } from '../lib/departamentos.js';
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { totalDe } from './capa-vias.js';
import { luz } from './piezas.js';
import { desde, mayuscula } from './vias-vista.js';

const NADA = { cerrados: 0, restringidos: 0 };
const cifra = (rango, valor, que, nota) => html`<li><b>${fmtNumber(valor)}</b><span>${luz(rango, '')}<strong>${que}</strong> <small>${nota}</small></span></li>`;
const cifras = (c) => html`<ul class="tb-vias-dos">${cifra(3, c.cerrados, 'Tránsito interrumpido', 'no hay paso')}${cifra(1, c.restringidos, 'Tránsito restringido', 'paso con límites o demora')}</ul>`;

const via = (ahora) => (x) => (x.texto ? html`<li data-id="${x.id}"><strong>${x.lugar}</strong><small>${x.texto}</small></li>`
  : html`<li data-id="${x.id}"><strong>${x.via}, ${x.km}</strong><small>${[[x.lugar, x.provincia && `provincia de ${x.provincia}`].filter(Boolean).join(', '), x.entre && `Tramo ${x.entre}`, `${mayuscula(x.que)}, ${desde(x, ahora)}`].filter(Boolean).join('. ')}</small></li>`);

/** Las cerradas de cada departamento, del que tiene más al que tiene menos. */
function porDepto(cerradas) {
  const m = new Map();
  for (const x of cerradas) m.set(x.depto, [...(m.get(x.depto) || []), x]);
  return [...m].sort((a, b) => b[1].length - a[1].length || DEP_NAMES[a[0]].localeCompare(DEP_NAMES[b[0]], 'es'));
}
const grupo = (ahora, solo) => ([depto, suyas]) => html`${solo ? '' : html`<h4><button type="button" class="tb-link" data-depto="${depto}">${DEP_NAMES[depto]}</button> ${fmtNumber(suyas.length)}</h4>`}<ul class="tb-vias-l">${suyas.map(via(ahora))}</ul>`;
/** Si el reporte cuenta más cierres de los que se pudieron listar, se dice: una lista corta no puede pasar por completa. */
const faltan = (cuenta, lista) => (cuenta === lista ? '' : html`<p class="tb-falta">El reporte cuenta ${fmtNumber(cuenta)} y la lista trae ${fmtNumber(lista)}.</p>`);
const cerradas = (suyas, c, { ahora, solo, tarde }) => html`<h3>${tarde ? `Vías cerradas en el reporte del ${tarde}` : 'Vías cerradas ahora'} <small>${fmtNumber(suyas.length)}</small></h3>${faltan(c.cerrados, suyas.length)}${suyas.length ? porDepto(suyas).map(grupo(ahora, solo)) : c.cerrados ? '' : html`<p class="tb-vacio">Ninguna, según el reporte</p>`}`;

const celdas = (x) => html`<td>${fmtNumber(x.cerrados)}</td><td>${fmtNumber(x.restringidos)}</td>`;
/** Las dos columnas llevan la forma y el color de su cifra de arriba: con la palabra entera, la segunda no cabía al lado del mapa. */
const cuenta = (titulo, filas, c) => html`<table class="tb-tabla tb-vias-cuenta"><thead><tr><th scope="col">${titulo}</th><th scope="col">${luz(3, 'Interrumpido')}</th><th scope="col">${luz(1, 'Restringido')}</th></tr></thead>
  <tbody>${filas.map((x) => html`<tr><th scope="row">${x.boton ? html`<button type="button" class="tb-link" data-depto="${x.codigo}">${x.nombre}</button>` : x.nombre}</th>${celdas(x)}</tr>`)}</tbody><tfoot><tr><th scope="row">Total</th>${celdas(c)}</tr></tfoot></table>`;

const deptosDe = ({ deptos }) => [...deptos].filter(([, v]) => totalDe(v)).map(([codigo, v]) => ({ codigo, nombre: DEP_NAMES[codigo], boton: true, ...v }))
  .sort((a, b) => b.cerrados - a.cerrados || b.restringidos - a.restringidos || a.nombre.localeCompare(b.nombre, 'es'));

/** ``depto``: vacío, todo el país. ``pie``: los botones de siempre. ``data-vias`` distingue la lista de cada lugar: al cambiar de lugar es otra y
 * empieza desde arriba; al actualizarse es la misma y no se mueve (redibujo.js). */
export function panelVias({ capa, depto }, ahora, pie) {
  if (capa.falta) return html`<h3>Vías nacionales</h3><p class="tb-vacio">Sin dato: ${capa.motivo}</p>${pie}`;
  const donde = depto ? DEP_NAMES[depto] : 'Todo el Perú', c = depto ? capa.deptos.get(depto) || NADA : capa.pais, suyas = capa.cerradas.filter((x) => !depto || x.depto === depto);
  return html`<h3>${donde} <small>vías nacionales</small></h3>${cifras(c)}
    <div class="tb-corre tb-vias-corre" data-vias="${depto || 'PE'}" tabindex="0" role="region" aria-label="Vías cerradas y cuenta por lugar, ${donde}">${cerradas(suyas, c, { ahora, solo: Boolean(depto), tarde: capa.tarde })}
    ${depto ? cuenta('Provincia', capa.provincias(depto), c) : cuenta('Departamento', deptosDe(capa), c)}</div>${pie}`;
}
