// La pestaña «Indicadores» (#/indicadores). Solo dibuja: qué dice cada fila lo decide indicadores.js.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { CLASES } from './indicadores.js';
import { chip, ejemplo, hora } from './piezas.js';

const fila = (f, ahora) => html`<li><button type="button" class="tb-fila" data-${f.abre[0]}="${f.abre[1]}">
  ${chip(...f.chip)}
  <span class="tb-fila-txt"><strong>${f.titulo}</strong> <span class="tb-linea">${f.texto}</span>
  ${f.origen ? html`<span class="tb-linea tb-cifra">${f.origen}</span>` : ''}</span>
  ${f.hora ? hora(f.hora, ahora, f.boletin) : ''}</button>${f.ir ? html`<a class="tb-ir" href="${f.ir.href}">${f.ir.texto}<span class="visually-hidden">: ${f.titulo}</span></a>` : ''}</li>`;

const lista = (filas, ahora) => html`<ul class="tb-filas">${filas.map((f) => fila(f, ahora))}</ul>`;

/** Las métricas son muchas: van por tema, cada uno con su título. */
function porGrupo(filas, ahora) {
  const grupos = [...new Set(filas.map((f) => f.grupo))];
  if (grupos.length === 1 && !grupos[0]) return lista(filas, ahora);
  return html`<div class="tb-grupos">${grupos.map((g) => html`<div><h3>${g}</h3>${lista(filas.filter((f) => f.grupo === g), ahora)}</div>`)}</div>`;
}

/** Qué partes de un panel son inventadas. Se dice una vez, en su título: en cada fila eran ocho rótulos iguales. */
const partes = (suyas) => Object.fromEntries(['externo', 'interno', 'prospectiva'].map((k) => [k, suyas.some((f) => f.ejemplo === k)]));

const panel = (filas, ahora) => ([id, titulo, nota]) => {
  const suyas = filas.filter((f) => f.clase === id);
  return html`<section class="tb-panel tb-clase-${id}" aria-labelledby="t-${id}"><header><h2 id="t-${id}">${titulo}</h2><span class="tb-nota" data-desde="2">${nota}</span>${ejemplo(partes(suyas))}<b class="tb-cuantos">${fmtNumber(suyas.length)}</b></header>${porGrupo(suyas, ahora)}</section>`;
};

/** Piura y Lima van arriba y a todo el ancho: son las ciudades con radar. */
const ciudades = (filas, ahora) => html`<section class="tb-panel tb-clase-ciudad" aria-labelledby="t-ciudad"><header><h2 id="t-ciudad">Piura y Lima: lluvia en las próximas horas</h2><span class="tb-nota">${filas.some((f) => f.titulo.startsWith('Radar')) ? 'Modelos propios con radar y con satélite: no son avisos oficiales' : 'Modelo propio con imágenes de satélite: no es un aviso oficial'}</span></header>
  <div class="tb-ciudades">${porCiudad(filas).map(([nombre, suyas]) => html`<div><h3>${nombre}</h3>${lista(suyas, ahora)}</div>`)}</div></section>`;
const porCiudad = (filas) => [...new Set(filas.map((f) => f.ciudad).filter(Boolean))].map((c) => [c, filas.filter((f) => f.ciudad === c)]);

export const pantalla4 = (filas, ahora) => html`<div class="tb-p4">${ciudades(filas, ahora)}${CLASES.map(panel(filas, ahora))}</div>`;
