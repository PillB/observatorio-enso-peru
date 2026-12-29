// Pantalla 2, «Lo que viene». Solo dibuja; las lecturas y el orden los decide modelo2.js.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { cifra } from './cifras.js';
import { mayuscula } from './modelo1.js';
import { AREA, comprobada, enumera, MEDIDA, PLAZO, porciento, porDecidir, urgencia } from './modelo2.js';
import { DISPOSICION, paneles, SIN_INTERNO } from './paneles.js';
import { chip, hora } from './piezas.js';
import { cuando, diaLima, diaSemana, fechaCorta, hace, ms } from './tiempo.js';

/** Cuántas zonas y medidas caben sin desplazarse. En la sala caben menos y con otra sección plegada, más: ``v.caben``. */
export const CABEN = { tabla: 6, zonas: 3, medidas: 3 };
export const AGRAVANTES = 3;

const num = (v) => (v === null ? 's/d' : v < 0.01 ? '<1 %' : `${Math.round(v * 100)} %`);

const nombreDia = (d) => (d.en === 0 ? 'hoy' : diaSemana(d.dia));
/** En el teléfono la tabla pierde su cabecera: cada casilla lleva su día. */
const enCasilla = (d) => html`<span class="tb-dia">${nombreDia(d)}</span>`;

function celda(c, d) {
  if (!c) return html`<td class="tb-prob tb-b-nd tb-tr-${d.tramo}">${enCasilla(d)}<span class="visually-hidden">Sin dato</span><span aria-hidden="true">s/d</span></td>`;
  const ventana = `del ${diaSemana(d.dia)} a las 07:00 al día siguiente a las 07:00`;
  return html`<td class="tb-prob tb-b${c.banda} tb-tr-${d.tramo}${c.actua ? ' tb-actua' : ''}" title="${`${porciento(c.fuerte ?? 0)} de más de 20 mm, ${ventana}`}">${enCasilla(d)}<b>${num(c.fuerte)}</b>${c.extrema === null ? '' : html`<small><span class="visually-hidden">, más de 50 mm: </span>${num(c.extrema)}</small>`}</td>`;
}

const filaLluvia = (z, dias) => html`<tr><th scope="row"><button type="button" class="tb-link" data-zona="${z.codigo}">${z.nombre}</button></th>${dias.map((d) => celda(z.dias[d.en], d))}
  <td class="tb-semana">${z.semana ? html`<b>${z.semana.palabra}</b> <span>${z.semana.rango}</span>` : 'Sin dato'}</td></tr>`;

function tablaLluvia(tabla, dias) {
  return html`<table class="tb-lluvia"><thead>
      <tr><td></td><th colspan="4" scope="colgroup">Hoy a día 3: preparar cierres</th><th colspan="4" scope="colgroup">Días 4 a 7: turnos y respaldo</th><th scope="colgroup">Días 8 a 14: compras</th></tr>
      <tr><th scope="col">Zona</th>${dias.map((d) => html`<th scope="col">${nombreDia(d)}</th>`)}<th scope="col">Tendencia de la semana</th></tr></thead>
    <tbody>${tabla.map((z) => filaLluvia(z, dias))}</tbody></table>`;
}

const filaZona = (z) => html`<tr><th scope="row"><button type="button" class="tb-link" data-zona="${z.codigo}">${z.nombre}</button></th><td>${z.viene}</td><td>${z.expuesto}</td><td>${z.capacidad}</td><td>${z.recuperar}</td></tr>`;

export const tablaZonas = (zonas) => html`<table class="tb-tabla tb-zonas"><thead><tr><th scope="col">Zona</th><th scope="col">Qué viene</th><th scope="col">Qué está expuesto</th><th scope="col">Capacidad hoy</th><th scope="col">Falta recuperar</th></tr></thead><tbody>${zonas.map(filaZona)}</tbody></table>`;

export const filaMedida = (m) => html`<li>${m.vencida ? chip('vencida', 'Vencida') : chip('conteo', m.vence ? fechaCorta(m.vence) : 'Sin fecha')}
  <span><b>${m.titulo}</b> <span class="tb-linea">${MEDIDA[m.estado]}<span class="tb-menos"> · ${PLAZO[m.plazo].toLowerCase()} · ${AREA[m.area]}${m.vencida ? ` · ${fechaCorta(m.vence)}` : ''}</span></span></span></li>`;

/** Cuántas esperan una decisión y el botón que las abre todas. Va en el título: debajo de la lista quitaba un renglón. */
function abreMedidas(medidas, caben) {
  const n = medidas.length, faltan = porDecidir(medidas);
  if (!faltan && n <= caben) return '';
  return html`<button type="button" class="tb-link" data-medidas>${faltan ? `Por decidir: ${faltan} de ${n}` : `Ver las ${n}`}<span class="visually-hidden"> medidas</span></button>`;
}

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

const cuantas = (n, una, varias) => [fmtNumber(n), n === 1 ? una : varias];

/** La primera zona con lo que le viene y las que siguen. El orden es del modelo y provisional: lo dice también aquí. */
function primeras([primera, ...siguen]) {
  const orden = `${siguen.length === 1 ? 'la sigue' : 'la siguen'} en el orden provisional`;
  return [[primera.nombre, primera.viene], ...(siguen.length ? [[enumera(siguen.map((z) => z.nombre)), orden]] : [])];
}

/** Lo que queda de «Riesgo» plegada. «Ninguna» se dice solo de la lluvia y solo si su modelo llegó; lo peor de cada modelo oficial va
 * siempre en su línea, aunque no sea de las primeras zonas, y ahí se lee también si el modelo falta. */
function tiraZonas({ zonas, tabla, modelos, agravantes = [] }) {
  const altas = zonas.filter(urgencia), nada = ['Ninguna', 'con lluvia fuerte probable (modelo)'];
  return [
    ...(tabla.length ? [] : [['s/d', 'proyección de lluvia']]), ...(altas.length ? primeras(altas) : tabla.length ? [nada] : []),
    ...modelos.map((m) => [m.titulo, m.texto, m.rango >= 2]), ...(agravantes.length ? [['Agravantes', enumera(agravantes.map((x) => x.titulo.toLowerCase()), agravantes.length)]] : []),
  ];
}

const seguidas = (l) => enumera(l.map((s) => s.titulo.toLowerCase()), l.length);
/** De qué señales hay dato y de cuáles no. Sus frases no van: en una tira angosta la hacían más alta que la pantalla. */
function cualesSenales(senales) {
  const hay = senales.filter((s) => s.hay), faltan = senales.filter((s) => !s.hay);
  return [hay.length && [fmtNumber(hay.length), `${hay.length === 1 ? 'señal' : 'señales'} con dato: ${seguidas(hay)}`], faltan.length && ['s/d', seguidas(faltan)]].filter(Boolean);
}

/** Y de «Medidas y señales»: las cuentas, que sin sesión no son cero. */
function tiraMedidas({ medidas, senales, hayInterno }) {
  const vencidas = medidas.filter((m) => m.vencida).length, faltan = porDecidir(medidas), suyas = cualesSenales(senales);
  if (!hayInterno) return [...SIN_INTERNO, ...suyas];
  return [[...cuantas(vencidas, 'medida vencida', 'medidas vencidas'), vencidas > 0], [fmtNumber(faltan), 'por decidir', faltan > 0], cuantas(medidas.length, 'medida abierta', 'medidas abiertas'), ...suyas];
}

function cuerpoLluvia({ tabla, dias, corrida, comprobado }, caben, ahora) {
  return html`${tabla.length ? tablaLluvia(tabla.slice(0, caben), dias) : html`<p class="tb-vacio">Sin proyección de lluvia vigente. Mire los avisos del SENAMHI en la pantalla «Cómo amaneció».</p>`}
      <p class="tb-pie">${origen(corrida, comprobado, ahora)} <button type="button" class="tb-link" data-verificacion>Qué significa</button>${tabla.length > caben ? html` · <button type="button" class="tb-link" data-tabla>Ver las ${tabla.length} zonas</button>` : ''}</p>`;
}

/** Qué modelo no llegó entero, los de igual motivo juntos. En la fila de una zona sin nivel no se nota, y se leería como que no hay peligro. */
function queFalta(modelos) {
  const por = new Map();
  for (const m of modelos.filter((x) => x.falta)) por.set(m.falta, [...(por.get(m.falta) || []), m.titulo.toLowerCase()]);
  return [...por].map(([falta, cuales]) => `${mayuscula(enumera(cuales, cuales.length))}: ${falta}`).join('; ');
}

/** Sin ninguna zona, el motivo va en la misma frase: abajo, lejos de ella, no se lee junto. */
function cuerpoZonas({ zonas, modelos, agravantes = [] }, caben, ahora) {
  const falta = queFalta(modelos), vienen = agravantesDe(agravantes, ahora);
  if (!zonas.length) return html`<p class="tb-vacio">Sin zonas con proyección.${falta && ` ${falta}.`}</p>${vienen}`;
  const todas = zonas.length > caben ? html`<button type="button" class="tb-link" data-zonas>Ver las ${zonas.length} zonas</button>` : '';
  return html`${tablaZonas(zonas.slice(0, caben))}
      ${falta || todas ? html`<p class="tb-pie">${falta}${falta && todas ? '. ' : ''}${todas}</p>` : ''}
      ${vienen}`;
}

const cuerpoMedidas = ({ medidas, senales, hayInterno }, caben, ahora) => html`${medidas.length ? html`<ul class="tb-medidas">${medidas.slice(0, caben).map(filaMedida)}</ul>` : html`<p class="tb-vacio">${hayInterno ? 'Ninguna medida abierta.' : 'Sin datos internos.'}</p>`}
      <dl class="tb-senales">${senales.map((s) => html`<div><dt>${s.titulo}</dt><dd class="${s.hay ? '' : 'tb-falta'}">${s.texto}${s.hay ? html` <span class="tb-fuente">(${s.quien}, ${hora(s.hora, ahora, s.boletin)})</span>` : ''}</dd></div>`)}</dl>`;

/** Con agravantes que mostrar cabe una zona menos en cada tabla, también si «Riesgo» está plegada: van en su tira, que es angosta. Las
 * demás siguen en «Ver las N zonas». Con las dos de abajo plegadas sobra alto. */
function cuantasCaben({ caben, agravantes = [], disposicion: { plegadas } = DISPOSICION }) {
  const son = { ...CABEN, ...caben };
  return agravantes.length && !['zonas', 'medidas'].every((id) => plegadas.includes(id)) ? { ...son, tabla: son.tabla - 1, zonas: Math.max(1, son.zonas - 1) } : son;
}

export function pantalla2(v, ahora) {
  const { medidas, demo, disposicion = DISPOSICION } = v, caben = cuantasCaben(v);
  // Las líneas de otros equipos (tormentas, dengue) van con «Riesgo»; si se pliega, pasan a la primera que quede abierta.
  const conLineas = ['zonas', 'medidas', 'lluvia'].find((id) => !disposicion.plegadas.includes(id));
  const mas = (id) => (id === conLineas ? propias(v.avances) : '');
  const son = {
    lluvia: { junto: html`<span class="tb-nota tb-clave">Arriba, de pasar de 20 mm; abajo, de 50 mm. Cada día va de 07:00 a 07:00</span>`, demo: { prospectiva: demo.prospectiva }, cuerpo: html`${cuerpoLluvia(v, caben.tabla, ahora)}${mas('lluvia')}` },
    zonas: { junto: html`<span class="tb-nota">Orden provisional: por lo que viene${demo.interno && !demo.externo ? '' : '; luego, donde falta más capacidad'}</span>`, demo: { interno: demo.interno, prospectiva: demo.prospectiva }, cuerpo: html`${cuerpoZonas(v, caben.zonas, ahora)}${mas('zonas')}`, resumen: () => tiraZonas(v) },
    medidas: { junto: abreMedidas(medidas, caben.medidas), demo: { externo: demo.externo, interno: demo.interno }, cuerpo: html`${cuerpoMedidas(v, caben.medidas, ahora)}${mas('medidas')}`, resumen: () => tiraMedidas(v) },
  };
  return html`<div class="tb-p2">${paneles(son, disposicion, 'viene')}</div>`;
}

// --- Detalle ------------------------------------------------------------------------------------------------------

export const detalleTabla = (tabla, dias) => tablaTodas(tabla, dias);
const tablaTodas = (tabla, dias) => html`<table class="tb-lluvia"><thead><tr><th scope="col">Zona</th>${dias.map((d) => html`<th scope="col">${nombreDia(d)}</th>`)}<th scope="col">Días 8 a 14</th></tr></thead><tbody>${tabla.map((z) => filaLluvia(z, dias))}</tbody></table>`;

const sinCorregir = (q) => (typeof q.pModelo === 'number' ? `el modelo dio ${porciento(q.pModelo)}` : '');
const entreParentesis = (partes) => (partes.some(Boolean) ? ` (${partes.filter(Boolean).join('; ')})` : '');
const cerca = (q) => entreParentesis([q.pVecindad === null || q.pVecindad <= q.p ? '' : `hasta ${porciento(q.pVecindad)} a unos 30 km`, sinCorregir(q)]);
const evento = (e) => `más de ${e.replace(/^\D+24h>/, '').replace('mm', ' mm')}`;

/** Una zona, día por día hasta el séptimo. De ahí en adelante, solo la semana. */
export function detalleZona(z, dias) {
  return html`<p>El modelo mira una celda de unos 28 km de lado. «Hasta» es el valor más alto de las celdas vecinas: la lluvia puede caer unos kilómetros más allá. No es la probabilidad de toda la provincia.</p>
    <table class="tb-tabla"><thead><tr><th scope="col">Día</th><th scope="col">Probabilidad en 24 h</th><th scope="col">Lectura</th></tr></thead><tbody>
    ${dias.filter((d) => z.dias[d.en]).map((d) => html`<tr><th scope="row">${diaSemana(d.dia)}, 07:00 a 07:00</th><td>${z.dias[d.en].x.probabilidades.map((q) => html`<div>${porciento(q.p)} de ${evento(q.evento)}${cerca(q)}</div>`)}</td><td>${z.dias[d.en].x.lectura}</td></tr>`)}
    ${z.semana ? html`<tr><th scope="row">Días 8 a 14</th><td>Más de 20 mm: ${z.semana.rango}</td><td>${z.semana.palabra}. Es una tendencia, no un día exacto</td></tr>` : ''}</tbody></table>`;
}

const filaVerif = (v) => html`<tr><th scope="row">${evento(v.evento)}, días ${v.tramo.replace('-', ' a ')}</th><td>${v.casos}</td><td>${!comprobada(v) ? 'Aún sin comprobar' : `${v.brier.toFixed(3).replace('.', ',')} (sin modelo: ${v.brierClimatologia === null ? 's/d' : v.brierClimatologia.toFixed(3).replace('.', ',')})`}</td></tr>`;

/** Las cifras son las de docs/tablero/prueba-lluvia.json: test_tablero_prospectiva_correccion.py las compara. */
const correccion = (va) => (va ? html`<p>La de más de 20 mm va corregida: del 13 al 27 de diciembre de 2026, cuando el modelo dijo 60 % o más para los días 1 a 3 (75 % en promedio), pasó en el pluviómetro 31 de cada 100 veces. Por eso casi nunca verá más de 50 %: ni cuando todos los pronósticos coinciden llueve tanto en cada punto de la celda. Las de 50 y 100 mm van como las da el modelo, y también suelen dar de más: en esos días, cuando dijo 40 % o más de pasar de 50 mm, pasó 23 de cada 100 veces. No se corrigen porque ninguna corrección mejoró en todos los plazos y bajarlas podría callar un aviso.</p>`
  : html`<p>La de más de 20 mm va hoy sin corregir, y el modelo suele dar de más: del 13 al 27 de diciembre de 2026, cuando dijo 60 % o más para los días 1 a 3, pasó 31 de cada 100 veces.</p>`);

export const detalleVerificacion = (verificacion, corregida = false) => html`
  <p>${corregida ? 'En las de 50 y 100 mm, un' : 'Un'} 27 % quiere decir que unos 14 de los 51 pronósticos del modelo pasan de esa cantidad; ${verificacion.some(comprobada) ? 'cuánto acertó está abajo, en «¿Acierta?»' : 'aún no se sabe con qué frecuencia ocurre de verdad'}. No es un aviso oficial: los avisos los emite el SENAMHI.</p>
  ${correccion(corregida)}
  <p>El color de un departamento en los modelos de ríos y deslizamientos del SENAMHI es el más alto que alcanza al menos una de cada diez de sus cuencas. Ese corte es provisional y lo puso este tablero, no el SENAMHI.</p>
  <p>El 22 de diciembre de 2026 cayeron 130 mm en Piura y el modelo daba 27 % de pasar de 50 mm con 36 horas de anticipación. Un número bajo no es un «no».</p>
  <h3>¿Acierta?</h3>
  <p>Se compara cada pronóstico con lo que midió un pluviómetro del SENAMHI. El modelo habla de una celda de unos 28 km y el pluviómetro, de un punto: una parte de la diferencia es esa. El puntaje de Brier va de 0 (perfecto) a 1; tiene que ser menor que el de «sin modelo».</p>
  ${verificacion.length ? html`<table class="tb-tabla"><thead><tr><th scope="col">Pronóstico</th><th scope="col">Casos</th><th scope="col">Puntaje de Brier</th></tr></thead><tbody>${verificacion.map(filaVerif)}</tbody></table>` : html`<p>Aún sin comprobar: no hay casos.</p>`}`;
