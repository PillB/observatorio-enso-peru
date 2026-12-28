// Pantalla 2, «Lo que viene». Solo dibuja; las lecturas y el orden los decide modelo2.js.
import { html } from '../lib/dom.js';
import { AREA, PLAZO, comprobada, porciento } from './modelo2.js';
import { cifra } from './modelo1.js';
import { chip } from './piezas.js';
import { cuando, diaLima, diaSemana, fechaCorta, hace, ms } from './tiempo.js';

/** Cuántas zonas y medidas caben sin desplazarse. */
export const ZONAS_TABLA = 5;
export const ZONAS_RIESGO = 3;
export const MEDIDAS = 3;
export const AGRAVANTES = 3;

const num = (v) => (v === null ? 's/d' : v < 0.01 ? '<1 %' : `${Math.round(v * 100)} %`);

function celda(c, d) {
  if (!c) return html`<td class="tb-prob tb-b-nd tb-tr-${d.tramo}"><span class="visually-hidden">Sin dato</span><span aria-hidden="true">s/d</span></td>`;
  const ventana = `del ${diaSemana(d.dia)} a las 07:00 al día siguiente a las 07:00`;
  return html`<td class="tb-prob tb-b${c.banda} tb-tr-${d.tramo}${c.actua ? ' tb-actua' : ''}" title="${`${porciento(c.fuerte ?? 0)} de más de 20 mm, ${ventana}`}"><b>${num(c.fuerte)}</b>${c.extrema === null ? '' : html`<small><span class="visually-hidden">, más de 50 mm: </span>${num(c.extrema)}</small>`}</td>`;
}

const filaLluvia = (z, dias) => html`<tr><th scope="row"><button type="button" class="tb-link" data-zona="${z.codigo}">${z.nombre}</button></th>${dias.map((d) => celda(z.dias[d.en], d))}
  <td class="tb-semana">${z.semana ? html`<b>${z.semana.palabra}</b> <span>${z.semana.rango}</span>` : 'Sin dato'}</td></tr>`;

function tablaLluvia(tabla, dias, caben) {
  return html`<table class="tb-lluvia"><thead>
      <tr><td></td><th colspan="4" scope="colgroup">Hoy a día 3: preparar cierres</th><th colspan="4" scope="colgroup">Días 4 a 7: turnos y respaldo</th><th scope="colgroup">Días 8 a 14: compras</th></tr>
      <tr><th scope="col">Zona</th>${dias.map((d) => html`<th scope="col">${d.en === 0 ? 'hoy' : diaSemana(d.dia)}</th>`)}<th scope="col">Tendencia de la semana</th></tr></thead>
    <tbody>${tabla.slice(0, caben).map((z) => filaLluvia(z, dias))}</tbody></table>`;
}

const filaZona = (z) => html`<tr><th scope="row"><button type="button" class="tb-link" data-zona="${z.codigo}">${z.nombre}</button></th><td>${z.viene}</td><td>${z.expuesto}</td><td>${z.capacidad}</td><td>${z.recuperar}</td></tr>`;

export const tablaZonas = (zonas) => html`<table class="tb-tabla tb-zonas"><thead><tr><th scope="col">Zona</th><th scope="col">Qué viene</th><th scope="col">Qué está expuesto</th><th scope="col">Capacidad hoy</th><th scope="col">Falta recuperar</th></tr></thead><tbody>${zonas.map(filaZona)}</tbody></table>`;

export const filaMedida = (m) => html`<li>${m.vencida ? chip('vencida', 'Vencida') : chip('conteo', m.vence ? fechaCorta(m.vence) : 'Sin fecha')}
  <span><b>${m.titulo}</b> <span class="tb-linea">${PLAZO[m.plazo]} · ${AREA[m.area]}${m.vencida ? ` · venció el ${fechaCorta(m.vence)}` : ''}</span></span></li>`;

function origen(corrida, comprobado, ahora) {
  if (!corrida) return 'No llegó ninguna corrida del modelo';
  const edad = corrida.vieja ? `; es de ${hace(corrida.horas)} y hay una más nueva que no llegó` : '';
  return `${corrida.modelo}, corrida: ${cuando(corrida.corrida, ahora)}${edad}. ${comprobado ? 'Ya se comparó con lo que llovió: vea en el detalle cuánto acertó.' : 'Aún sin comprobar contra lo que llovió.'}`;
}

const avance = (a) => html`<div><dt>${a.titulo}</dt><dd class="${a.hay ? '' : 'tb-falta'}">${a.texto}${a.enlace ? html` <a href="${a.enlace}">Ver detalle<span class="visually-hidden">: ${a.titulo}</span></a>` : ''}</dd></div>`;
const propias = (l) => (l.length ? html`<dl class="tb-senales tb-avances">${l.map(avance)}</dl>` : '');

const dia = (iso, ahora) => fechaCorta(diaLima(ms(iso) || ahora));
const agravante = (ahora) => ({ tema, titulo, i }) => html`<div><dt>${titulo}</dt><dd><a href="#/detalle/${tema}">${i.nombre}</a>${cifra(i) ? `: ${cifra(i)}` : ''}, al ${dia(i.datosHasta, ahora)}</dd></div>`;
const agravantesDe = (l, ahora) => (l.length ? html`<h3 class="tb-agrava">Agravantes: ya venían de antes</h3><dl class="tb-senales">${l.map(agravante(ahora))}</dl>` : '');

/** Con agravantes que mostrar cabe una zona menos, aquí y en la tabla de lluvia; las demás siguen en «Ver las N zonas». */
function riesgo(zonas, agravantes, ahora) {
  const caben = agravantes.length ? ZONAS_RIESGO - 1 : ZONAS_RIESGO;
  return html`${zonas.length ? tablaZonas(zonas.slice(0, caben)) : html`<p class="tb-vacio">Sin zonas con proyección.</p>`}
      ${zonas.length > caben ? html`<p class="tb-pie"><button type="button" class="tb-link" data-zonas>Ver las ${zonas.length} zonas</button></p>` : ''}
      ${agravantesDe(agravantes, ahora)}`;
}

export function pantalla2({ tabla, dias, zonas, medidas, senales, agravantes, avances, corrida, comprobado, demo, hayInterno }, ahora) {
  const caben = agravantes.length ? ZONAS_TABLA - 1 : ZONAS_TABLA;
  return html`<div class="tb-p2">
    <section class="tb-panel tb-ancho" aria-labelledby="t-lluvia"><header><h2 id="t-lluvia">Probabilidad de lluvia fuerte</h2><span class="tb-nota">Arriba, de pasar de 20 mm; abajo, de 50 mm. Cada día va de 07:00 a 07:00</span>${demo.prospectiva ? html`<span class="tb-ejemplo">Datos de ejemplo</span>` : ''}</header>
      ${tabla.length ? tablaLluvia(tabla, dias, caben) : html`<p class="tb-vacio">Sin proyección de lluvia vigente. Mire los avisos del SENAMHI en la pantalla «Cómo amaneció».</p>`}
      <p class="tb-pie">${origen(corrida, comprobado, ahora)} <button type="button" class="tb-link" data-verificacion>Qué significa</button>${tabla.length > caben ? html` · <button type="button" class="tb-link" data-tabla>Ver las ${tabla.length} zonas</button>` : ''}</p></section>
    <section class="tb-panel" aria-labelledby="t-zonas"><header><h2 id="t-zonas">Riesgo, capacidad y recuperación</h2><span class="tb-nota">Orden provisional: por lluvia o por el modelo, lo que dé más; luego, donde falta más capacidad</span></header>
      ${riesgo(zonas, agravantes, ahora)}
      ${propias(avances)}</section>
    <section class="tb-panel" aria-labelledby="t-medidas"><header><h2 id="t-medidas">Medidas y señales</h2>${demo.interno ? html`<span class="tb-ejemplo">Datos de ejemplo</span>` : ''}</header>
      ${medidas.length ? html`<ul class="tb-medidas">${medidas.slice(0, MEDIDAS).map(filaMedida)}</ul>` : html`<p class="tb-vacio">${hayInterno ? 'Ninguna medida abierta.' : 'Sin datos internos.'}</p>`}
      ${medidas.length > MEDIDAS ? html`<p class="tb-pie"><button type="button" class="tb-link" data-medidas>Ver las ${medidas.length} medidas</button></p>` : ''}
      <dl class="tb-senales">${senales.map((s) => html`<div><dt>${s.titulo}</dt><dd class="${s.hay ? '' : 'tb-falta'}">${s.texto}</dd></div>`)}</dl></section>
  </div>`;
}

// --- Detalle ------------------------------------------------------------------------------------------------------

export const detalleTabla = (tabla, dias) => tablaTodas(tabla, dias);
const tablaTodas = (tabla, dias) => html`<table class="tb-lluvia"><thead><tr><th scope="col">Zona</th>${dias.map((d) => html`<th scope="col">${d.en === 0 ? 'hoy' : diaSemana(d.dia)}</th>`)}<th scope="col">Días 8 a 14</th></tr></thead><tbody>${tabla.map((z) => filaLluvia(z, dias))}</tbody></table>`;

const cerca = (q) => (q.pVecindad === null || q.pVecindad <= q.p ? '' : ` (hasta ${porciento(q.pVecindad)} a unos 30 km)`);
const evento = (e) => `más de ${e.replace(/^\D+24h>/, '').replace('mm', ' mm')}`;

/** Una zona, día por día hasta el séptimo. De ahí en adelante, solo la semana. */
export function detalleZona(z, dias) {
  return html`<p>El modelo mira una celda de unos 28 km de lado. «Hasta» es el valor más alto de las celdas vecinas: la lluvia puede caer unos kilómetros más allá. No es la probabilidad de toda la provincia.</p>
    <table class="tb-tabla"><thead><tr><th scope="col">Día</th><th scope="col">Probabilidad en 24 h</th><th scope="col">Lectura</th></tr></thead><tbody>
    ${dias.filter((d) => z.dias[d.en]).map((d) => html`<tr><th scope="row">${diaSemana(d.dia)}, 07:00 a 07:00</th><td>${z.dias[d.en].x.probabilidades.map((q) => html`<div>${porciento(q.p)} de ${evento(q.evento)}${cerca(q)}</div>`)}</td><td>${z.dias[d.en].x.lectura}</td></tr>`)}
    ${z.semana ? html`<tr><th scope="row">Días 8 a 14</th><td>Más de 20 mm: ${z.semana.rango}</td><td>${z.semana.palabra}. Es una tendencia, no un día exacto</td></tr>` : ''}</tbody></table>`;
}

const filaVerif = (v) => html`<tr><th scope="row">${evento(v.evento)}, días ${v.tramo.replace('-', ' a ')}</th><td>${v.casos}</td><td>${!comprobada(v) ? 'Aún sin comprobar' : `${v.brier.toFixed(3).replace('.', ',')} (sin modelo: ${v.brierClimatologia === null ? 's/d' : v.brierClimatologia.toFixed(3).replace('.', ',')})`}</td></tr>`;

export const detalleVerificacion = (verificacion) => html`
  <p>Un 27 % quiere decir que unos 14 de los 51 pronósticos del modelo pasan de esa cantidad; ${verificacion.some(comprobada) ? 'cuánto acertó está abajo, en «¿Acierta?»' : 'aún no se sabe con qué frecuencia ocurre de verdad'}. No es un aviso oficial: los avisos los emite el SENAMHI.</p>
  <p>El color de un departamento en los modelos de ríos y deslizamientos del SENAMHI es el más alto que alcanza al menos una de cada diez de sus cuencas. Ese corte es provisional y lo puso este tablero, no el SENAMHI.</p>
  <p>El 22 de diciembre de 2026 cayeron 130 mm en Piura y el modelo daba 27 % de pasar de 50 mm con 36 horas de anticipación. Un número bajo no es un «no».</p>
  <h3>¿Acierta?</h3>
  <p>Se compara cada pronóstico con lo que midió un pluviómetro del SENAMHI. El modelo habla de una celda de unos 28 km y el pluviómetro, de un punto: una parte de la diferencia es esa. El puntaje de Brier va de 0 (perfecto) a 1; tiene que ser menor que el de «sin modelo».</p>
  ${verificacion.length ? html`<table class="tb-tabla"><thead><tr><th scope="col">Pronóstico</th><th scope="col">Casos</th><th scope="col">Puntaje de Brier</th></tr></thead><tbody>${verificacion.map(filaVerif)}</tbody></table>` : html`<p>Aún sin comprobar: no hay casos.</p>`}`;
