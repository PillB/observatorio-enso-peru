// Lo que «Personalizar» ofrece en «Alimentos»: qué indicadores y columnas van en cada sección, cómo se cuenta el último mes y el formulario para armar una
// fórmula. Dibuja y dice qué cambió; las cuentas están en alimentos-indicadores.js y lo que se guarda, en ../pantallas-suyas.js.
import { DEP_NAMES } from '../../lib/departamentos.js';
import { html } from '../../lib/dom.js';
import { calculaDe, CUENTAS, DATOS, DE_SIEMPRE_G, listos, revisaFormulaDe, tituloDeFormula, TODOS } from './alimentos-indicadores.js';
import { clave } from './alimentos-modelo.js';
import { comparaciones } from './alimentos-periodos.js';
import { CABEN_COLUMNAS, COLUMNAS, deSiempre } from './alimentos-tabla.js';

const mayuscula = (s) => s[0].toUpperCase() + s.slice(1);
const opcion = (valor, texto, elegida) => html`<option value="${valor}" ${String(valor) === String(elegida) ? html`selected` : ''}>${texto}</option>`;
const campo = (rotulo, control) => html`<label class="tb-campo"><span>${rotulo}</span>${control}</label>`;
const elige = (nombre, son, elegida) => html`<select data-campo="${nombre}">${son.map(([v, texto]) => opcion(v, texto, elegida))}</select>`;

const CANASTA = { papa: 6, arroz: 4, pollo: 1.5, huevos: 1 }; // kilos por persona al mes, redondos: solo para empezar
const cuentasDe = (dato) => Object.entries(CUENTAS).filter(([, c]) => c.con.includes(dato)).map(([id, c]) => [id, c.nombre]);
const LIMITE = { cambio: 10, anual: 10, precio: 5 };
export const borradorNuevo = () => ({ dato: 'cambio', cuenta: 'contar', alimento: TODOS, op: 'min', limite: LIMITE.cambio, donde: [], canasta: { ...CANASTA } });

const suelta = (b, k) => { const { [k]: _, ...queda } = b; return queda; };
const AL_CAMBIAR = {
  dato: (b, { value }) => { const son = cuentasDe(value).map(([id]) => id); return { ...b, dato: value, cuenta: son.includes(b.cuenta) ? b.cuenta : son[0], limite: LIMITE[value] ?? b.limite }; },
  limite: (b, { value }) => ({ ...b, limite: value === '' ? null : Number(value) }),
  lleva: (b, { checked }, id) => ({ ...b, canasta: checked ? { ...b.canasta, [id]: CANASTA[id] ?? 1 } : suelta(b.canasta, id) }),
  kilos: (b, { value }, id) => ({ ...b, canasta: { ...b.canasta, [id]: Number(value) } }),
};
/** El borrador después de tocar un campo: ``data-campo="kilos:papa"``. */
export function conCampoDe(b, el) {
  const [que, id] = el.dataset.campo.split(':');
  return Object.hasOwn(AL_CAMBIAR, que) ? AL_CAMBIAR[que](b, el, id) : { ...b, [que]: el.value };
}
export const conLugarDe = (b, codigo, va) => ({ ...b, donde: va ? [...b.donde, codigo] : b.donde.filter((c) => c !== codigo) });
export const deBorradorDe = (doc, b, id = 'f0') => revisaFormulaDe({ ...b, id, alimentos: Object.keys(b.canasta), kilos: Object.values(b.canasta) }, doc);
export function queFaltaDe(b) {
  if (b.dato === 'canasta') return Object.keys(b.canasta).length ? 'Revise los kilos: van de más de 0 a 100.' : 'Marque al menos un alimento.';
  return b.limite === null || Number.isNaN(b.limite) ? 'Escriba el valor.' : 'Ese valor es demasiado grande.';
}

const OP = [['min', 'este valor o más'], ['max', 'este valor o menos']];
const condicion = (b) => (CUENTAS[b.cuenta].condicion ? html`${campo('Que tengan', elige('op', OP, b.op))}${campo(`Valor ${DATOS[b.dato].unidad}`, html`<input type="number" step="any" inputmode="decimal" data-campo="limite" value="${b.limite ?? ''}">`)}` : '');
const DEPTOS = Object.entries(DEP_NAMES).sort(([, a], [, b]) => a.localeCompare(b, 'es'));
const cuantosDeptos = (n) => (n ? `${n} ${n === 1 ? 'departamento' : 'departamentos'}` : 'todos los que tienen dato');
const donde = (b) => html`<details class="tb-donde"><summary>Dónde: ${cuantosDeptos(b.donde.length)}</summary><div class="tb-deptos-e">${DEPTOS.map(([c, n]) => html`<label><input type="checkbox" data-donde="${c}" ${b.donde.includes(c) ? html`checked` : ''}> ${n}</label>`)}</div></details>`;
const abecedario = (doc) => [...doc.alimentos].map((x) => x.n).sort((a, b) => a.localeCompare(b, 'es'));
const renglon = (b) => (n) => {
  const id = clave(n), va = Object.hasOwn(b.canasta, id);
  return html`<li><label><input type="checkbox" data-campo="lleva:${id}" ${va ? html`checked` : ''}> ${n}</label>${va ? html`<label class="tb-kilos"><span class="visually-hidden">Kilos de ${n}</span><input type="number" min="0" step="0.5" inputmode="decimal" data-campo="kilos:${id}" value="${b.canasta[id]}"> kg</label>` : ''}</li>`;
};
const canasta = (doc, b) => html`<fieldset class="tb-canasta"><legend>Kilos por persona al mes</legend><ul>${abecedario(doc).map(renglon(b))}</ul></fieldset>`;
const deAlimento = (doc, b) => campo('Alimento', elige('alimento', [[TODOS, 'Todos: se comparan los alimentos'], ...abecedario(doc).map((n) => [clave(n), `${n}: se comparan los departamentos`])], b.alimento));

const resultado = (x) => html`<div class="tb-resultado"><b>${x.grande}</b> <span>${mayuscula(x.que)}</span><dl>${x.lineas.map(([que, dice]) => html`<div><dt>${que}</dt><dd>${dice}</dd></div>`)}</dl></div>`;
/** El formulario. ``cabe``: si entra uno más en su sección. */
export function armadorDe(doc, b, id, cabe) {
  const f = deBorradorDe(doc, b);
  return html`<div class="tb-armador" role="group" aria-label="Crear un indicador con una fórmula">
    ${campo('Dato', elige('dato', Object.entries(DATOS).map(([k, d]) => [k, d.nombre]), b.dato))}
    ${b.dato === 'canasta' ? canasta(doc, b) : deAlimento(doc, b)}
    ${campo('Fórmula', elige('cuenta', cuentasDe(b.dato), b.cuenta))}<p class="tb-nota" data-desde="2">En Excel: ${CUENTAS[b.cuenta].excel}. Sigue el periodo que elija arriba.</p>
    ${b.dato === 'canasta' ? '' : condicion(b)}${donde(b)}
    ${f ? resultado(calculaDe(doc, f)) : html`<p class="tb-porque" data-desde="1">${queFaltaDe(b)}</p>`}
    <button type="button" class="tb-btn tb-si" data-agrega="${id}" ${f ? '' : html`aria-disabled="true"`}>${cabe ? 'Agregar a esta sección' : 'Poner en lugar del último'}</button></div>`;
}

const enOpcion = (clase) => (x) => ({ id: x.id, clase, numero: { que: x.que, grande: x.grande } });
/**
 * Lo que la ventana necesita de esta pantalla (../mandos-suyos.js). ``lee()``: {doc, extra, ahora} de ahora, porque el periodo cambia el documento.
 */
export function mandosDeAlimentos(lee) {
  const deFormulas = (formulas) => { const { doc } = lee(); return formulas.map((f) => revisaFormulaDe(f, doc)).filter(Boolean).map((f) => calculaDe(doc, f)); };
  const indicadores = (formulas) => { const { doc, extra, ahora } = lee(); return [...listos(doc, extra, ahora).map(enOpcion('listo')), ...deFormulas(formulas).map(enOpcion('formula'))]; };
  const columnas = () => Object.entries(COLUMNAS).map(([id, c]) => ({ id, clase: 'listo', numero: { que: c.titulo(lee().doc), grande: c.bajo(lee().doc) } }));
  return {
    secciones: [
      { id: 'generales', nombre: 'Indicadores', caben: 8, minimo: 1, siempre: () => { const hay = new Set(indicadores([]).map((x) => x.id)); return DE_SIEMPRE_G.filter((id) => hay.has(id)); }, opciones: indicadores, formulas: true },
      { id: 'criticas', nombre: 'Variaciones críticas: números que agrega', caben: 3, minimo: 0, siempre: () => [], opciones: indicadores, formulas: true },
      { id: 'columnas', nombre: 'Precio y abastecimiento: columnas', caben: CABEN_COLUMNAS, minimo: 1, siempre: () => deSiempre(lee().doc), opciones: columnas, formulas: false },
    ],
    metodos: [{ id: 'comparacion', nombre: 'Cómo se cuenta «Último mes»', opciones: comparaciones(lee().doc), nota: 'El promedio del mes mezcla lo de hoy con lo de hace 30 días. Con cuatro semanas se ve antes si un precio ya bajó. Cambia tarjetas, mapa, lista y fórmulas a la vez.' }],
    formulas: {
      nuevo: borradorNuevo, conCampo: conCampoDe, conLugar: conLugarDe, falta: queFaltaDe,
      deBorrador: (b, id) => deBorradorDe(lee().doc, b, id), titulo: (f) => { const buena = revisaFormulaDe(f, lee().doc); return buena ? tituloDeFormula(lee().doc, buena) : 'una fórmula'; }, calcula: (f) => calculaDe(lee().doc, f),
      html: (b, id, cabe) => armadorDe(lee().doc, b, id, cabe),
    },
  };
}
