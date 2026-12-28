// La pestaña «Indicadores» (#/indicadores). Solo dibuja: qué dice cada fila lo decide indicadores.js.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { CLASES } from './indicadores.js';
import { chip, hora } from './piezas.js';

const fila = (f, ahora) => html`<li><button type="button" class="tb-fila" data-${f.abre[0]}="${f.abre[1]}">
  ${chip(...f.chip)}
  <span class="tb-fila-txt"><strong>${f.titulo}</strong> <span class="tb-linea">${f.texto}</span>
  <span class="tb-linea tb-cifra">${[f.origen, f.ejemplo && 'datos de ejemplo'].filter(Boolean).join(' · ')}</span></span>
  ${f.hora ? hora(f.hora, ahora, f.boletin) : ''}</button>${f.ir ? html`<a class="tb-ir" href="${f.ir.href}">${f.ir.texto}<span class="visually-hidden">: ${f.titulo}</span></a>` : ''}</li>`;

const lista = (filas, ahora) => html`<ul class="tb-filas">${filas.map((f) => fila(f, ahora))}</ul>`;

/** Las métricas son muchas: van por tema, cada uno con su título. */
function porGrupo(filas, ahora) {
  const grupos = [...new Set(filas.map((f) => f.grupo))];
  if (grupos.length === 1 && !grupos[0]) return lista(filas, ahora);
  return html`<div class="tb-grupos">${grupos.map((g) => html`<div><h3>${g}</h3>${lista(filas.filter((f) => f.grupo === g), ahora)}</div>`)}</div>`;
}

const panel = (filas, ahora) => ([id, titulo, nota]) => {
  const suyas = filas.filter((f) => f.clase === id);
  return html`<section class="tb-panel tb-clase-${id}" aria-labelledby="t-${id}"><header><h2 id="t-${id}">${titulo}</h2><span class="tb-nota">${nota}</span><b class="tb-cuantos">${fmtNumber(suyas.length)}</b></header>${porGrupo(suyas, ahora)}</section>`;
};

export const pantalla4 = (filas, ahora) => html`<div class="tb-p4">${CLASES.map(panel(filas, ahora))}</div>`;
