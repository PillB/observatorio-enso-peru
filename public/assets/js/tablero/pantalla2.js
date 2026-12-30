// Pantalla 2, «Lo que viene». Solo dibuja; las lecturas y el orden los decide modelo2.js.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { cifra } from './cifras.js';
import { AREA, comprobada, enumera, MEDIDA, PLAZO, porciento, porDecidir } from './modelo2.js';
import { DISPOSICION, paneles, SIN_INTERNO } from './paneles.js';
import { chip, hora } from './piezas.js';
import { laSemana } from './porvenir.js';
import { mapaPrevisto, tarjetaPrevista, tiraPrevista, tituloPrevisto } from './porvenir-vista.js';
import { diaLima, diaSemana, fechaCorta, ms } from './tiempo.js';

/** Cuántas medidas caben sin desplazarse. En la sala caben menos: ``v.caben``. */
export const CABEN = { medidas: 3 };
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

const filaZona = (z) => html`<tr><th scope="row"><button type="button" class="tb-link" data-zona="${z.codigo}">${z.nombre}</button></th><td>${z.viene}</td><td>${z.expuesto}</td><td>${z.capacidad}</td><td>${z.recuperar}</td></tr>`;

/** ``modelos``: el peor nivel de cada uno, y qué le falta si no llegó entero: en la fila de una zona sin nivel se leería como que no hay peligro. */
export const tablaZonas = (zonas, modelos = []) => html`<table class="tb-tabla tb-zonas"><thead><tr><th scope="col">Zona</th><th scope="col">Qué viene</th><th scope="col">Qué está expuesto</th><th scope="col">Capacidad hoy</th><th scope="col">Falta recuperar</th></tr></thead><tbody>${zonas.map(filaZona)}</tbody></table><dl class="tb-senales tb-modelos">${modelos.map((m) => html`<div><dt>${m.titulo}</dt><dd>${m.texto}${m.falta && !m.texto.includes(m.falta.replace(' del modelo', '')) ? `. Ojo: ${m.falta}` : ''}</dd></div>`)}</dl>`;

export const filaMedida = (m) => html`<li>${m.vencida ? chip('vencida', 'Vencida') : chip('conteo', m.fecha)}
  <span><b>${m.titulo}</b> <span class="tb-linea">${MEDIDA[m.estado]}<span class="tb-menos"> · ${PLAZO[m.plazo].toLowerCase()} · ${AREA[m.area]}${m.vencida ? ` · ${m.fecha}` : ''}</span></span></span></li>`;

/** Cuántas esperan una decisión y el botón que las abre todas. Va en el título: debajo de la lista quitaba un renglón. */
function abreMedidas(medidas, caben) {
  const n = medidas.length, faltan = porDecidir(medidas);
  if (!faltan && n <= caben) return '';
  return html`<button type="button" class="tb-link" data-medidas>${faltan ? `Por decidir: ${faltan} de ${n}` : `Ver las ${n}`}<span class="visually-hidden"> medidas</span></button>`;
}

const avance = (a) => html`<div><dt>${a.titulo}</dt><dd class="${a.hay ? '' : 'tb-falta'}">${a.texto}${a.enlace ? html` <a href="${a.enlace}">Ver detalle<span class="visually-hidden">: ${a.titulo}</span></a>` : ''}</dd></div>`;
const propias = (l) => (l.length ? html`<dl class="tb-senales tb-avances">${l.map(avance)}</dl>` : '');

const dia = (iso, ahora) => fechaCorta(diaLima(ms(iso) || ahora));
const agravante = (ahora) => ({ tema, titulo, i }) => html`<div><dt>${titulo}</dt><dd><a href="#/detalle/${tema}">${i.nombre}</a>${cifra(i) ? `: ${cifra(i)}` : ''}, al ${dia(i.datosHasta, ahora)}</dd></div>`;
/** En la sala no caben sus renglones: solo se nombran, en vez de dejar el título sin nada debajo. */
const agravantesDe = (l, ahora) => (l.length ? html`<h3 class="tb-agrava">Agravantes: ya venían de antes</h3><dl class="tb-senales">${l.map(agravante(ahora))}</dl><p class="tb-solo-sala tb-agrava-sala"><strong>Agravantes de antes:</strong> ${enumera([...new Set(l.map((x) => x.titulo))], l.length)}</p>` : '');

const cuantas = (n, una, varias) => [fmtNumber(n), n === 1 ? una : varias];

const seguidas = (l) => enumera(l.map((s) => s.titulo.toLowerCase()), l.length);
/** De qué señales hay dato y de cuáles no. Sus frases no van: en una tira angosta la hacían más alta que la pantalla. */
function cualesSenales(senales) {
  const hay = senales.filter((s) => s.hay), faltan = senales.filter((s) => !s.hay);
  return [hay.length && [fmtNumber(hay.length), `${hay.length === 1 ? 'señal' : 'señales'} con dato: ${seguidas(hay)}`], faltan.length && ['s/d', seguidas(faltan)]].filter(Boolean);
}

/** Y de «Medidas y señales»: las cuentas, que sin sesión no son cero. */
function tiraMedidas({ medidas, senales, hayInterno, sinInterno }) {
  const vencidas = medidas.filter((m) => m.vencida).length, faltan = porDecidir(medidas), suyas = cualesSenales(senales);
  if (sinInterno) return suyas;
  if (!hayInterno) return [...SIN_INTERNO, ...suyas];
  return [[...cuantas(vencidas, 'medida vencida', 'medidas vencidas'), vencidas > 0], [fmtNumber(faltan), 'por decidir', faltan > 0], cuantas(medidas.length, 'medida abierta', 'medidas abiertas'), ...suyas];
}

const sinMedidas = ({ hayInterno, sinInterno }) => (sinInterno ? 'Su cuenta no incluye las medidas.' : hayInterno ? 'Ninguna medida abierta.' : 'Sin datos internos.');
const cuerpoMedidas = ({ medidas, senales, ...v }, caben, ahora) => html`${medidas.length ? html`<ul class="tb-medidas">${medidas.slice(0, caben).map(filaMedida)}</ul>` : html`<p class="tb-vacio">${sinMedidas(v)}</p>`}
      <dl class="tb-senales">${senales.map((s) => html`<div><dt>${s.titulo}</dt><dd class="${s.hay ? '' : 'tb-falta'}">${s.texto}${s.hay ? html` <span class="tb-fuente">(${s.quien}, ${hora(s.hora, ahora, s.boletin)})</span>` : ''}</dd></div>`)}</dl>`;

export function pantalla2(v, ahora) {
  const { medidas, demo, viene, geo, docs: { prospectiva }, agravantes = [], disposicion = DISPOSICION } = v, caben = { ...CABEN, ...v.caben };
  // Las líneas de otros equipos no se van con la sección que alguien plegó.
  const suyas = propias(v.avances), sinMedidas = disposicion.plegadas.includes('medidas');
  const modelo = { prospectiva: demo.prospectiva };
  const son = {
    previstos: { junto: html`<span class="tb-nota tb-clave">Lo que puede pasar, por tema</span>`, demo: modelo, cuerpo: html`<ul class="tb-temas">${viene.temas.map((t) => tarjetaPrevista(t, viene.capa.id))}</ul>${agravantesDe(agravantes, ahora)}${sinMedidas ? suyas : ''}` },
    'mapa-viene': { junto: html`<span class="tb-nota tb-clave">${tituloPrevisto(viene.capa)}</span>`, demo: modelo, cuerpo: mapaPrevisto(viene.capa, geo, prospectiva, ahora, caben.lugares), resumen: () => tiraPrevista(viene.capa) },
    medidas: { junto: abreMedidas(medidas, caben.medidas), demo: { externo: demo.externo, interno: demo.interno }, cuerpo: html`${cuerpoMedidas(v, caben.medidas, ahora)}${suyas}`, resumen: () => tiraMedidas(v) },
  };
  return html`<div class="tb-p1 tb-p2">${paneles(son, disposicion, 'viene')}</div>`;
}

// --- Detalle ------------------------------------------------------------------------------------------------------

export const detalleTabla = (tabla, dias) => tablaTodas(tabla, dias);
const tablaTodas = (tabla, dias) => html`<table class="tb-lluvia"><thead><tr><th scope="col">Zona</th>${dias.map((d) => html`<th scope="col">${nombreDia(d)}</th>`)}<th scope="col">Cada día, ${laSemana(tabla, dias[0].dia)}</th></tr></thead><tbody>${tabla.map((z) => filaLluvia(z, dias))}</tbody></table>`;

const sinCorregir = (q) => (typeof q.pModelo === 'number' ? `el modelo dio ${porciento(q.pModelo)}` : '');
const entreParentesis = (partes) => (partes.some(Boolean) ? ` (${partes.filter(Boolean).join('; ')})` : '');
const cerca = (q) => entreParentesis([q.pVecindad === null || q.pVecindad <= q.p ? '' : `hasta ${porciento(q.pVecindad)} a unos 30 km`, sinCorregir(q)]);
const evento = (e) => `más de ${e.replace(/^\D+24h>/, '').replace('mm', ' mm')}`;

/** Una zona, día por día hasta el séptimo. De ahí en adelante, solo la semana. */
export function detalleZona(z, dias) {
  return html`<p>El modelo mira una celda de unos 28 km de lado. «Hasta» es el valor más alto de las celdas vecinas: la lluvia puede caer unos kilómetros más allá. No es la probabilidad de toda la provincia.</p>
    <table class="tb-tabla"><thead><tr><th scope="col">Día</th><th scope="col">Probabilidad en 24 h</th><th scope="col">Lectura</th></tr></thead><tbody>
    ${dias.filter((d) => z.dias[d.en]).map((d) => html`<tr><th scope="row">${diaSemana(d.dia)}, 07:00 a 07:00</th><td>${z.dias[d.en].x.probabilidades.map((q) => html`<div>${porciento(q.p)} de ${evento(q.evento)}${cerca(q)}</div>`)}</td><td>${z.dias[d.en].x.lectura}</td></tr>`)}
    ${z.semana ? html`<tr><th scope="row">${laSemana([z], dias[0].dia)}</th><td>Más de 20 mm: ${z.semana.rango} cada día</td><td>${z.semana.palabra}. Es una tendencia, no un día exacto</td></tr>` : ''}</tbody></table>`;
}

const filaVerif = (v) => html`<tr><th scope="row">${evento(v.evento)}, días ${v.tramo.replace('-', ' a ')}</th><td>${v.casos}</td><td>${!comprobada(v) ? 'Aún sin comprobar' : `${v.brier.toFixed(3).replace('.', ',')} (sin modelo: ${v.brierClimatologia === null ? 's/d' : v.brierClimatologia.toFixed(3).replace('.', ',')})`}</td></tr>`;

/** Las cifras son las de docs/tablero/prueba-lluvia.json: test_tablero_prospectiva_correccion.py las compara. */
const correccion = (va) => (va ? html`<p>La de más de 20 mm va corregida: del 13 al 27 de diciembre de 2026, cuando el modelo dijo 60 % o más para los días 1 a 3 (75 % en promedio), pasó en el pluviómetro 31 de cada 100 veces. Por eso casi nunca verá más de 50 %: ni cuando todos los pronósticos coinciden llueve tanto en cada punto de la celda. Las de 50 y 100 mm van como las da el modelo, y también suelen dar de más: en esos días, cuando dijo 40 % o más de pasar de 50 mm, pasó 23 de cada 100 veces. No se corrigen porque ninguna corrección mejoró en todos los plazos y bajarlas podría callar un aviso.</p>`
  : html`<p>La de más de 20 mm va hoy sin corregir, y el modelo suele dar de más: del 13 al 27 de diciembre de 2026, cuando dijo 60 % o más para los días 1 a 3, pasó 31 de cada 100 veces.</p>`);

export const detalleVerificacion = (verificacion, corregida = false) => html`
  <p>${corregida ? 'En las de 50 y 100 mm, un' : 'Un'} 27 % quiere decir que unos 14 de los 51 pronósticos del modelo pasan de esa cantidad; ${verificacion.some(comprobada) ? 'cuánto acertó está abajo, en «¿Acierta?»' : 'aún no se sabe con qué frecuencia ocurre de verdad'}. No es un aviso oficial: los avisos los emite el SENAMHI.</p>
  ${correccion(corregida)}
  <p>El color de un departamento lo pone este tablero, no el SENAMHI, y es provisional. En deslizamientos, es el más alto que alcanza al menos una de cada diez de sus cuencas. En ríos, el más alto junto a algún centro de salud o tramo de vía nacional: con uno solo en rojo, todo el departamento va en rojo.</p>
  <p>El 22 de diciembre de 2026 cayeron 130 mm en Piura y el modelo daba 27 % de pasar de 50 mm con 36 horas de anticipación. Un número bajo no es un «no».</p>
  <h3>¿Acierta?</h3>
  <p>Se compara cada pronóstico con lo que midió un pluviómetro del SENAMHI. El modelo habla de una celda de unos 28 km y el pluviómetro, de un punto: una parte de la diferencia es esa. El puntaje de Brier va de 0 (perfecto) a 1; tiene que ser menor que el de «sin modelo».</p>
  ${verificacion.length ? html`<table class="tb-tabla"><thead><tr><th scope="col">Pronóstico</th><th scope="col">Casos</th><th scope="col">Puntaje de Brier</th></tr></thead><tbody>${verificacion.map(filaVerif)}</tbody></table>` : html`<p>Aún sin comprobar: no hay casos.</p>`}`;
