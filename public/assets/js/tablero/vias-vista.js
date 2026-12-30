// El detalle de «Transporte», en dos pestañas: el resumen por ruta y el mapa. Solo dibuja; qué dice lo decide vias.js.
import { enumera } from './modelo1.js';
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { separa } from './cortes-geo.js';
import { notasDeTramos } from './notas-mtc.js';
import { chip, enlace } from './piezas.js';
import { DIA, diaLima, fechaCorta, ms, sumaDias } from './tiempo.js';
import { resumenSutran, rombos, tablaSutran } from './sutran-vista.js';
import { PASO, puntos } from './vias.js';

const paso = (rango) => chip(`r${rango}`, PASO[rango]);
const n = (k, uno, varios) => `${fmtNumber(k)} ${k === 1 ? uno : varios}`;
const mayuscula = (x) => x.charAt(0).toUpperCase() + x.slice(1);
/** «hoy», «ayer», «8 dic» o, si ya casi pasó un año, «5 mar 2024». El reporte da el día del daño, no la hora. */
function dia(t, ahora) {
  if (t === null) return 'sin fecha';
  const d = diaLima(t), hoy = diaLima(ahora);
  return { [hoy]: 'hoy', [sumaDias(hoy, -1)]: 'ayer' }[d] || `${fechaCorta(d)}${ahora - t > 300 * DIA ? ` ${d.slice(0, 4)}` : ''}`;
}
const desde = (x, ahora) => (x.desde === null ? 'sin fecha en el reporte' : x.incierta ? `con daño del ${dia(x.desde, ahora)} (no se sabe si cambió después)` : `desde ${/^\d/.test(dia(x.desde, ahora)) ? 'el ' : ''}${dia(x.desde, ahora)}`);
const alterna = (x) => (x.alterna ? `Ruta alterna: ${x.alterna}` : x.rango === 3 ? 'El reporte no da ruta alterna' : '');

// --- Resumen ------------------------------------------------------------------------------------------------------

const dato = (grande, texto, nota) => html`<li class="tb-dato"><b>${fmtNumber(grande)}</b> <strong>${texto}</strong> <span>${nota}</span></li>`;

const datos = (v) => html`<ul class="tb-datos">
  ${dato(v.cerrados.length, v.cerrados.length === 1 ? 'tramo cerrado' : 'tramos cerrados', v.departamentos.length ? `en ${enumera(v.departamentos, 4)}` : 'en la red vial nacional')}
  ${dato(v.limitados.length, v.limitados.length === 1 ? 'tramo con límite' : 'tramos con límite', 'un carril, paso por horas o puente dañado')}
  ${v.cerrados.length ? dato(v.conAlterna, v.conAlterna === 1 ? 'cerrado con ruta alterna' : 'cerrados con ruta alterna', `de ${fmtNumber(v.cerrados.length)}, según el reporte`) : ''}
  ${dato(v.nuevos, v.nuevos === 1 ? 'tramo nuevo' : 'tramos nuevos', 'cerrados o dañados en los últimos 3 días')}</ul>`;

const linea = (ahora, conVia) => (x) => html`<li data-id="${x.id}">${paso(x.rango)}<span><strong>${x.nombre}</strong> · ${conVia ? `${x.via}, ` : ''}${x.km}<span class="tb-linea">${[`${mayuscula(x.que)}, ${desde(x, ahora)}`, x.entre && `Entre ${x.entre.replace(' - ', ' y ')}`, alterna(x)].filter(Boolean).join('. ')}</span></span></li>`;

const cuentas = (g) => [g.cerrados && n(g.cerrados, 'cerrado', 'cerrados'), g.limitados && `${fmtNumber(g.limitados)} con límite`, g.demoran && `${fmtNumber(g.demoran)} con demora`].filter(Boolean).join(' · ');

/** Lo que dice el propio MTC del plazo o de la ruta alterna, con sus palabras. Una nota habla de todo el tramo: va una vez. */
const nota = (ahora) => (x) => html`<li data-id="${x.id}">${enlace(x.enlace, x.titulo) || x.titulo}<span class="tb-linea">${x.resumen}</span><span class="tb-linea">Sobre ${x.tramo.replace(' - ', ' y ')}, ${dia(ms(x.dia), ahora)}</span></li>`;
/** Con un cierre de semanas las notas se juntan: las demás van plegadas para que no tapen los tramos. */
const NOTAS_A_LA_VISTA = 2;
/** Una nota puede decir que ya hay paso cuando el reporte dice que no: se dice de qué día es el reporte. */
const notas = (l, v, ahora) => (l.length ? html`<div class="tb-notas-mtc"><p><strong>Lo que dicen las notas del MTC</strong> <span class="tb-linea">El reporte del ${fechaCorta(diaLima(ms(v.hora)))} todavía da el tramo por cerrado. El resumen viene cortado: el detalle está en cada nota. Confirme la ruta antes de salir.${l[0].aviso ? ` ${l[0].aviso}.` : ''}</span></p>
  <ul>${l.slice(0, NOTAS_A_LA_VISTA).map(nota(ahora))}</ul>${l.length > NOTAS_A_LA_VISTA ? html`<details><summary>${l.length === NOTAS_A_LA_VISTA + 1 ? 'Ver una nota más' : `Ver otras ${fmtNumber(l.length - NOTAS_A_LA_VISTA)} notas`}</summary><ul>${l.slice(NOTAS_A_LA_VISTA).map(nota(ahora))}</ul></details>` : ''}</div>` : '');

const ruta = (v, ahora) => (g) => html`<section class="tb-zona"><h3>${g.nombre} <span class="tb-nota">${cuentas(g)}</span></h3>${g.une ? html`<p class="tb-nota">${g.une}</p>` : ''}${notas(notasDeTramos(v.notas || [], g.tramos), v, ahora)}<ul>${g.tramos.map(linea(ahora, !g.une))}</ul></section>`;

const resumen = (v, ahora) => html`${datos(v)}<div class="tb-zonas-agua">${v.rutas.map(ruta(v, ahora))}
  ${v.otros.cuantos ? html`<section class="tb-zona"><h3>Otras vías con límite <span class="tb-nota">${fmtNumber(v.otros.cuantos)}</span></h3><p>${v.otros.donde.map(([d, k]) => `${d} ${fmtNumber(k)}`).join(', ')}. <span class="tb-nota">Una por una, en el mapa.</span></p></section>` : ''}</div>${resumenSutran(v.sutran, ahora)}`;

// --- Mapa ---------------------------------------------------------------------------------------------------------

const LETRA = 17;
/** Espacio a la izquierda del país: los nombres van a ese lado de su punto, sobre el mar. */
const MARGEN = 70;
const RADIO = { 3: 8, 2: 5.5, 1: 4 };

function mapa(pais, v) {
  const marco = { x: -MARGEN, y: 0, ancho: pais.width + MARGEN, alto: pais.height }, todos = puntos(pais, v.tramos), rojos = todos.filter((p) => p.rango === 3);
  const nombres = separa(rojos.map((p) => ({ texto: p.cuantos > 1 ? `${p.lugar} (${p.cuantos})` : p.lugar, x: p.x, y: p.y })).map((t) => ({ ...t, x: t.x - RADIO[3] - 4 - t.texto.length * LETRA * 0.29 })), LETRA, marco);
  const con = new Set(v.cerrados.map((x) => x.codigo.slice(0, 2)));
  return html`<figure class="tb-pais"><svg viewBox="${marco.x} 0 ${marco.ancho} ${marco.alto}" role="img" aria-label="Vías cerradas en ${rojos.map((p) => p.lugar).join(', ') || 'ningún distrito'}">
    ${pais.departments.map((d) => html`<path d="${d.d}" class="${con.has(d.code) ? 'tb-z tb-con-cierre' : 'tb-z'}"/>`)}
    ${todos.map((p) => html`<circle class="tb-z${p.rango}" cx="${p.x}" cy="${p.y}" r="${RADIO[p.rango]}"/>`)}
    ${rombos(pais, v.sutran)}
    ${nombres.map((x) => html`<text x="${x.x}" y="${x.y}" font-size="${LETRA}" stroke-width="${LETRA / 5}">${x.texto}</text>`)}</svg></figure>`;
}

const fila = (ahora) => (x) => html`<tr data-id="${x.id}"><td>${paso(x.rango)}</td><th scope="row">${x.nombre}<span class="tb-linea">${x.via}, ${x.km}</span></th><td>${mayuscula(x.que)}${x.alterna ? html`<span class="tb-linea">${alterna(x)}</span>` : ''}</td><td>${dia(x.desde, ahora)}${x.incierta ? html`<span class="tb-linea">fecha del daño</span>` : ''}</td></tr>`;

const tabla = (l, ahora) => html`<table class="tb-tabla tb-vias-tabla"><thead><tr><th scope="col">Paso</th><th scope="col">Lugar</th><th scope="col">Qué pasó</th><th scope="col">Desde</th></tr></thead><tbody>${l.map(fila(ahora))}</tbody></table>`;

/** Los tramos que caben junto al mapa sin desplazarse; los demás van plegados, con su cuenta. */
const PRIMEROS = 12;
function cuantosMas(l) {
  const de = (rango, dicho) => { const k = l.filter((x) => x.rango === rango).length; return k ? `${fmtNumber(k)} ${dicho}` : ''; };
  return `Ver ${l.length === 1 ? 'uno más' : `los otros ${fmtNumber(l.length)}`}: ${[de(3, 'cerrados'), de(2, 'con límite'), de(1, 'con demora')].filter(Boolean).join(', ')}`;
}

const conMapa = (v, geo, ahora) => html`<div class="tb-mapa-hora"><div class="tb-mapas tb-uno">${geo.pais ? mapa(geo.pais, v) : html`<p>${geo.falla ? 'El mapa no llegó. Se vuelve a pedir en un minuto; la lista no depende de él.' : 'Cargando el mapa…'}</p>`}
  <ul class="tb-leyenda"><li>${paso(3)} no hay paso; su departamento va sombreado</li><li>${paso(2)} un carril, por horas o puente dañado</li><li>${paso(1)} restringida en los últimos 7 días</li>${v.sutran?.alertas.length ? html`<li><svg class="tb-rombo-leyenda" viewBox="-12 -12 24 24" aria-hidden="true"><path class="tb-rombo tb-rombo-3" d="M0-9 9 0 0 9-9 0Z"/></svg> rombo: alerta de la SUTRAN, rojo si está interrumpida y naranja si está restringida</li>` : ''}</ul></div>
  <div>${tabla(v.tramos.slice(0, PRIMEROS), ahora)}${v.tramos.length > PRIMEROS ? html`<details class="tb-resto"><summary>${cuantosMas(v.tramos.slice(PRIMEROS))}</summary>${tabla(v.tramos.slice(PRIMEROS), ahora)}</details>` : ''}${tablaSutran(v.sutran, ahora)}</div></div>`;

// --- Las dos pestañas ---------------------------------------------------------------------------------------------

const PESTANAS = [['resumen', 'Resumen'], ['mapa', 'Mapa']];

const frase = (v) => `${v.cerrados.length ? n(v.cerrados.length, 'tramo cerrado', 'tramos cerrados') : 'Ningún tramo cerrado'}${v.limitados.length ? ` y ${fmtNumber(v.limitados.length)} con límite` : ''} en las vías nacionales`;

/** También para las notas que no nombran el tramo y para el día en que no se pudo leer la lista. */
const pieDeNotas = (v) => (v.cerrados.length ? html` El plazo y la ruta alterna suelen salir en las ${enlace('https://www.gob.pe/institucion/mtc/noticias', 'notas del MTC')}${v.notas?.length ? '; las de estos cierres están en «Resumen»' : ''}.` : '');

export function vistaVias(v, ahora, { pestana = 'resumen', geo = {} } = {}) {
  return html`<div class="tb-agua tb-vias"><div class="tb-agua-cab"><p><strong>${frase(v)}</strong>${v.tarde ? html` <span class="tb-linea tb-tarde">${v.tarde}: el paso pudo cambiar desde entonces.</span>` : ''}</p>
    <div class="tb-pestanas" role="group" aria-label="Vista de las vías">${PESTANAS.map(([id, texto]) => html`<button type="button" class="tb-btn" data-transporte="${id}" aria-pressed="${String(id === pestana)}">${texto}</button>`)}</div></div>
    ${pestana === 'mapa' ? conMapa(v, geo, ahora) : resumen(v, ahora)}
    <p class="tb-nota">Fuente: ${enlace(v.enlace, 'reporte del centro de emergencias del MTC') || 'reporte del centro de emergencias del MTC'} del ${fechaCorta(diaLima(ms(v.hora)))}. Solo la red vial nacional.${pieDeNotas(v)}${v.demoran ? ` Otras ${fmtNumber(v.demoran)} vías solo demoran y no todas se listan.` : ''} El punto del mapa es el centro del distrito. El color es un acuerdo del equipo, no un nivel oficial.</p></div>`;
}
