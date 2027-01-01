// La parte de «Personalizar» donde cada persona elige cómo se juntan los indicadores en el color de un tema y cuánto pesa cada uno. Solo
// dibuja: la cuenta es la de nivel-tema.js, la misma del botón, y lo que se guarda está en preferencias.js.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { componentesDe } from './color-tema.js';
import { DE_BASE_NIVEL, esPrecio, loTapado, METODOS, nivelTema, palabraDe, PESOS } from './nivel-tema.js';
import { chip, luz } from './piezas.js';

const opcion = (valor, texto, elegida) => html`<option value="${valor}" ${valor === elegida ? html`selected` : ''}>${texto}</option>`;
const CUENTA = { 0: 'No cuenta', 1: 'Cuenta entero' };
/** Con «El peor de todos» una fracción no cambia nada, y no se ofrece; una ya guardada se ve como lo que hace: contar. */
const pesosDe = (metodo) => (metodo === DE_BASE_NIVEL ? [0, 1] : PESOS);
const nombrePeso = (w) => CUENTA[w] ?? `Pesa ${fmtNumber(w, 2)}`;

const SIN = { corte: 'sin corte: no da color', dato: 'sin dato: no cuenta como verde' };
const colorDice = (x) => (x.rango === null ? SIN[x.motivo] : luz(x.rango, palabraDe(x), !x.oficial));
function renglon(t, x, { metodo, pesos }) {
  const guardado = pesos[x.id] ?? 1, w = metodo === DE_BASE_NIVEL && guardado ? 1 : guardado;
  const control = x.oficial ? html`<span class="tb-porque" data-desde="1">cuenta siempre: lo pone una institución</span>` : x.motivo === 'corte' ? ''
    : html`<select data-peso="${t.id}:${x.id}" aria-label="Cuánto cuenta ${x.titulo} en ${t.titulo}">${pesosDe(metodo).map((p) => opcion(String(p), nombrePeso(p), String(w)))}</select>`;
  return html`<li><span>${x.titulo} <small>${colorDice(x)}${metodo !== DE_BASE_NIVEL && esPrecio(x) ? '; los precios de alimentos se reparten el peso de un solo indicador' : ''}</small></span>${control}</li>`;
}

function deTema(t, pref) {
  const como = { metodo: DE_BASE_NIVEL, pesos: {}, ...pref.niveles[t.id] }, son = componentesDe(t), c = nivelTema(son, t.nivel, como), tapa = loTapado(c);
  return html`<section class="tb-elige"><h4>${t.titulo} ${c.rango === null ? chip(c.chip, c.palabra) : luz(c.rango, c.palabra, c.equipo)}</h4>
    <label class="tb-campo"><span>Cómo se calcula<span class="visually-hidden"> el color de ${t.titulo}</span></span><select data-metodo="${t.id}">${Object.entries(METODOS).map(([id, m]) => opcion(id, m.nombre, como.metodo))}</select></label>
    <p class="tb-nota" data-desde="2">${METODOS[como.metodo].nota}</p>${tapa ? html`<p class="tb-aviso">${tapa} en el color de este tema.</p>` : ''}
    <ul class="tb-armadas" aria-label="Cuánto cuenta cada indicador en ${t.titulo}">${son.map((x) => renglon(t, x, como))}</ul></section>`;
}

/** ``temas``: los de la persona, con las banderas puestas. */
export const grupoNivel = (temas, pref) => html`<section class="tb-grupo-p"><h3>Color de cada tema</h3><p class="tb-nota" data-desde="3">Cambia solo su vista. El nivel que pone una institución no se puede bajar, un indicador sin dato nunca cuenta como verde, y lo que quede tapado se dice junto al color.</p>${temas.map((t) => deTema(t, pref))}</section>`;
