// Las piezas que comparten las secciones y los cuadros de «Combustibles»: la flecha de un cambio, de cuándo es un dato y una tabla con filtros.
import { DEP_NAMES } from '../../lib/departamentos.js';
import { html } from '../../lib/dom.js';
import { chip, enlace } from '../piezas.js';
import { fechaConAno } from '../tiempo.js';
import { pct, vigente } from './alimentos-modelo.js';
import { DEPTOS, NOMBRE } from './combustibles-modelo.js';

export const SIN = html`<small>sin dato</small>`;
/** Una flecha además del color: el sentido no depende de distinguir tonos. */
export function cambio(v, decimales = 1) {
  if (v === null || v === undefined) return SIN;
  const r = Number(v.toFixed(decimales));
  if (!r) return html`<span>sin cambio</span>`;
  return html`<span class="${r > 0 ? 'com-sube' : 'com-baja'}"><span aria-hidden="true">${r > 0 ? '▲' : '▼'}</span> ${pct(r, decimales)}</span>`;
}
export const varia = (ahora, antes) => (ahora === null || !antes ? null : 100 * (ahora / antes - 1));
export const fuente = (doc, id) => doc.fuentes.find((f) => f.id === id);
export const deCuando = (doc, id, ahora) => { const f = fuente(doc, id); return html`${vigente(f, ahora) ? '' : html`${chip('atrasado', 'Atrasado')} `}${enlace(f.url, f.institucion)}, al ${fechaConAno(f.datosHasta, ahora)}`; };

const opcion = (valor, texto, puesto) => html`<option value="${valor}" ${valor === puesto ? html`selected` : ''}>${texto}</option>`;
export const elige = (rotulo, name, son, puesto) => html`<label class="com-elige">${rotulo} <select name="${name}">${son.map(([v, texto]) => opcion(v, texto, puesto))}</select></label>`;
export const deptos = () => DEPTOS.map((c) => [c, DEP_NAMES[c]]);

const ROTULO = { producto: ['Combustible', 'Todos', (v) => NOMBRE[v]], departamento: ['Departamento', 'Todos', (v) => DEP_NAMES[v]] };
/** Solo se ofrece lo que está en la tabla. */
function filtro(id, campo, filas, puesto) {
  const [rotulo, todos, dice] = ROTULO[campo], hay = [...new Set(filas.map((f) => f[campo]))].map((v) => [v, dice(v)]).sort((a, b) => a[1].localeCompare(b[1], 'es'));
  return elige(rotulo, `filtro:${id}:${campo}`, [['', todos], ...hay], puesto);
}
export const filtradas = (filas, puestos) => filas.filter((f) => Object.entries(puestos).every(([campo, v]) => !v || f[campo] === v));
/**
 * Una tabla que se desplaza dentro de su cuadro. ``cab``: [[título, debajo]…]; ``filas``: [{producto, departamento, celdas}]; ``filtros``: por qué campos se filtra;
 * ``puestos``: lo elegido.
 */
export function cuadro({ id, nombre, cab, filas, filtros = [], puestos = {} }) {
  const van = filtradas(filas, puestos);
  return html`${filtros.length ? html`<div class="com-mandos">${filtros.map((c) => filtro(id, c, filas, puestos[c] ?? ''))}</div>` : ''}<div class="com-corre" role="region" tabindex="0" aria-label="${nombre}"><table class="tb-tabla com-tabla"><thead><tr>${cab.map(([t, s]) => html`<th scope="col">${t}${s ? html`<small>${s}</small>` : ''}</th>`)}</tr></thead>
    <tbody>${van.map(({ celdas: [titulo, ...mas] }) => html`<tr><th scope="row">${titulo}</th>${mas.map((c) => html`<td>${c}</td>`)}</tr>`)}</tbody></table>${van.length ? '' : html`<p>Ninguna fila con esos filtros.</p>`}</div>`;
}
