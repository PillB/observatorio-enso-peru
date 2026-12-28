// Pantalla 1, «Cómo amaneció»: afuera, no cuadra, adentro. Solo dibuja; qué dice cada fila lo decide modelo1.js.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { cambioNivel, cifra, deBoletin, nombreDe, PALABRA } from './cifras.js';
import { mirar } from './mirar.js';
import { chip, chipResultado, ejemplo, enlace, hora } from './piezas.js';

/** Cuántas líneas de «No cuadra» caben sin desplazarse; las demás se abren. */
export const CABEN = 4;

const une = (...partes) => partes.filter(Boolean).join(' · ');

const filaAfuera = (f, ahora) => html`<li><button type="button" class="tb-fila" data-dimension="${f.id}">
  ${chip(f.chip, f.palabra)}
  <span class="tb-fila-txt"><strong>${f.titulo}</strong> <span class="tb-linea">${f.texto}${f.modelo && !f.texto.includes('modelo') ? ' (modelo)' : ''}${f.falta ? `; sin dato: ${f.falta}` : ''}</span>
  ${f.nivelAntes || f.cifra || f.cambio ? html`<span class="tb-linea tb-cifra">${une(f.nivelAntes, f.cifra, f.nivelAntes ? '' : f.cambio)}</span>` : ''}</span>
  ${hora(f.hora, ahora, f.boletin)}</button></li>`;

export const evidencias = (x, ahora) => html`<dl class="tb-evid">${x.evidencias.map((e) => html`<div><dt>${e.lado}</dt><dd>${e.texto} <span class="tb-fuente">${e.fuente}${e.hora ? html`, ${hora(e.hora, ahora)}` : ''}</span></dd></div>`)}</dl>`;

const nombre = (x) => (x.incluye.length > 1 ? `${x.titulo} en ${x.zona}` : x.titulo);

const tarjeta = (x, k, ahora) => html`<li class="tb-tarjeta tb-t-${x.resultado}"><h3>${chipResultado(x.resultado)} <span>${nombre(x)}</span></h3>
  ${evidencias(x, ahora)}
  <p class="tb-accion"><span>${x.accion}</span>${x.incluye.length > 1 ? html` <button type="button" class="tb-link" data-grupo="${k}">Ver los ${x.incluye.length}</button>` : ''}</p></li>`;

function centro(c, ahora) {
  if (c.sinInterno) return html`<p class="tb-vacio">Sin datos internos no hay con qué comparar. Lo de afuera sigue siendo válido con su hora.</p>`;
  const { caben = CABEN } = c, todas = c.lineas.length > caben ? c.lineas.flatMap((x) => x.incluye).length : 0;
  return html`<ol class="tb-tarjetas">${c.lineas.slice(0, caben).map((x, k) => tarjeta(x, k, ahora))}</ol>
    ${c.lineas.length ? '' : html`<p class="tb-vacio">Nada se contradice en lo que se pudo comparar.</p>`}
    <p class="tb-pie">${todas ? html`<button type="button" class="tb-link" data-todas>Ver todo (${todas})</button> · ` : ''}${fmtNumber(c.cuadran)} ${c.cuadran === 1 ? 'comparación cuadra' : 'comparaciones cuadran'}${c.faltan ? `, ${fmtNumber(c.faltan)} sin dato para comparar` : ''}</p>`;
}

const bloque = (b, ahora) => html`<li><button type="button" class="tb-bloque" data-bloque="${b.id}">
  <span class="tb-bloque-cab"><strong>${b.titulo}</strong>${b.vencidos ? chip('vencido', b.vencidos === 1 ? '1 vencido' : `${b.vencidos} vencidos`) : ''}${hora(b.hora, ahora)}</span>
  <span class="tb-bloque-num"><b>${b.grande}</b> <span>${b.texto}</span></span>
  ${b.ayer ? html`<span class="tb-linea tb-cifra">${b.ayer}</span>` : ''}
  ${b.extra ? html`<span class="tb-linea">${b.extra}</span>` : ''}</button></li>`;

export function pantalla1({ filas, otros, contraste, bloques, proximo, demo }, ahora) {
  return html`<div class="tb-p1">
    <section class="tb-panel" aria-labelledby="t-afuera"><header><h2 id="t-afuera">Afuera</h2><span class="tb-nota">Lo que dicen las instituciones</span>${ejemplo({ externo: demo.externo })}</header>
      <ul class="tb-filas">${filas.map((f) => filaAfuera(f, ahora))}${otros ? html`<li class="tb-otros">${otros}</li>` : ''}</ul></section>
    <section class="tb-panel tb-centro" aria-labelledby="t-nocuadra"><header><h2 id="t-nocuadra">No cuadra</h2><span class="tb-nota">Lo que hay que verificar</span>${ejemplo({ externo: demo.externo, interno: demo.interno })}</header>${centro(contraste, ahora)}</section>
    <section class="tb-panel" aria-labelledby="t-adentro"><header><h2 id="t-adentro">Adentro</h2><span class="tb-nota">Lo propio, por área</span>${ejemplo({ interno: demo.interno })}</header>
      ${bloques ? html`<ul class="tb-bloques">${bloques.map((b) => bloque(b, ahora))}</ul>` : html`<p class="tb-vacio">Sin datos internos. Ingrese para verlos.</p>`}</section>
    <a class="tb-banda" href="#/viene"><strong>Lo próximo</strong><span>${proximo ? `${proximo.texto} (modelo)` : 'Sin proyección de lluvia vigente'}</span><span aria-hidden="true">Ver lo que viene →</span></a>
  </div>`;
}

// --- Detalle ------------------------------------------------------------------------------------------------------

const ESTADO = { atrasado: 'Atrasado', sin_dato: 'Sin dato' };

/** Lambayeque es un departamento y una provincia: la fila dice cuál. */
const CLASE = { provincia: 'provincia', distrito: 'distrito' };

function lugar(i, ahora) {
  const nivel = i.estado !== 'vigente' ? chip(i.estado, ESTADO[i.estado]) : i.rango === null ? chip('conteo', 'Conteo') : chip(`r${i.rango}`, PALABRA[i.rango]);
  const nivelDicho = i.nivel ? `${i.estado === 'atrasado' ? 'Lo último: ' : ''}${i.nivel.texto}` : '';
  const texto = [nivelDicho, cambioNivel([i], ahora).texto, cifra(i), i.motivo].filter(Boolean).join('. ');
  return html`<tr data-id="${i.id}"><td>${nivel}</td><th scope="row">${i.ambito.nombre}${CLASE[i.ambito.nivel] ? html` <span class="tb-fuente">${CLASE[i.ambito.nivel]}</span>` : ''}</th><td>${nombreDe(i)}${i.clase === 'modelo' && !i.nombre.includes('modelo') ? ' (modelo)' : ''}. ${texto}</td><td>${hora(i.datosHasta, ahora, deBoletin(i))}</td><td>${enlace(i.enlace, i.institucion) || i.institucion}</td></tr>`;
}

/** Cuántas filas se ven de entrada: un aviso de lluvia nacional trae más de setecientos lugares. */
const PRIMERAS = 40;
const FINURA = ['nacional', 'departamento', 'provincia'];
const finura = (i) => (FINURA.includes(i.ambito.nivel) ? FINURA.indexOf(i.ambito.nivel) : FINURA.length);

/** Primero los niveles, del más alto al más bajo; después los totales del país, aunque falten: plegado entre cien lugares,
 * un boletín que no llegó no se vería. Al final los demás lugares sin nivel, los atrasados y los que no tienen dato. */
const peso = (i) => {
  if (i.estado === 'vigente' && i.rango !== null) return 10 + i.rango;
  if (i.ambito.nivel === 'nacional') return 9;
  if (i.estado === 'atrasado') return i.rango >= 2 ? 9.1 + i.rango / 10 : 1; // lo último que se supo de ahí era naranja o rojo
  return i.estado === 'vigente' ? 8 : 0;
};

const tablaLugares = (lista, ahora) => html`<table class="tb-tabla"><thead><tr><th scope="col">Nivel</th><th scope="col">Lugar</th><th scope="col">Qué dice</th><th scope="col">Hora</th><th scope="col">Fuente</th></tr></thead><tbody>${lista.map((i) => lugar(i, ahora))}</tbody></table>`;

/** Qué hay en lo plegado, por nivel: «20 en rojo, 5 sin dato». Sin esto, un rojo escondido se lee como «lo demás no importa». */
function plegado(resto) {
  const palabra = (i) => (i.estado === 'sin_dato' ? 'sin dato' : i.estado === 'atrasado' ? 'atrasados' : i.rango === null ? 'sin nivel' : i.rango === 0 ? 'sin peligro' : `en ${PALABRA[i.rango].toLowerCase()}`);
  const cuenta = new Map();
  for (const p of resto.map(palabra)) cuenta.set(p, (cuenta.get(p) || 0) + 1);
  const estaban = resto.filter((i) => i.estado === 'atrasado' && i.rango === 3).length;
  const nota = (p) => (p === 'atrasados' && estaban ? ` (${fmtNumber(estaban)} ${estaban === 1 ? 'estaba' : 'estaban'} en rojo)` : '');
  return [...cuenta].map(([p, n]) => `${fmtNumber(n)} ${p}${nota(p)}`).join(', ');
}

const SEMANA = html`<p class="tb-nota">«SE 49» es la semana epidemiológica 49 del año, de domingo a sábado: así cuentan los casos el CDC y la OMS. «Corte» es hasta dónde llega la edición.</p>`;

/** De una dimensión a sus lugares, su fuente y su enlace. */
export function detalleDimension(fila, ahora) {
  if (!fila.lista.length) return html`<p>${fila.texto}. Se puede registrar a mano en la consola de carga.</p>${mirar(fila.id)}`;
  const lista = [...fila.lista].sort((a, b) => peso(b) - peso(a) || finura(a) - finura(b) || (a.rango === null && b.rango === null ? (b.valor ?? 0) - (a.valor ?? 0) : 0) || a.ambito.nombre.localeCompare(b.ambito.nombre, 'es'));
  const resto = lista.slice(PRIMERAS);
  return html`${lista.some((i) => /\bSE \d/.test(i.nombre)) ? SEMANA : ''}${tablaLugares(lista.slice(0, PRIMERAS), ahora)}
    ${resto.length ? html`<details class="tb-resto"><summary>Ver ${resto.length === 1 ? 'un lugar más' : `los otros ${fmtNumber(resto.length)} lugares`}: ${plegado(resto)}</summary>${tablaLugares(resto, ahora)}</details>` : ''}${mirar(fila.id)}`;
}

export const detalleGrupo = (lista, ahora) => html`<ol class="tb-tarjetas tb-suelta">${lista.map((x) => html`<li class="tb-tarjeta tb-t-${x.resultado}"><h3>${chipResultado(x.resultado)} <span>${x.titulo}</span></h3>${evidencias(x, ahora)}<p class="tb-accion">${x.accion}</p></li>`)}</ol>`;
