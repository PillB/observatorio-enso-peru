// La señal de posible desabastecimiento de GLP vehicular por provincia, a prueba (docs/tablero/glp-senal.md). Solo dibuja el documento
// que arma ``python -m enso.tablero.glp``. No es un nivel: no lleva color y no entra a ningún aviso, mensaje ni resumen. Sin señal se dice
// qué se comparó, nunca «hay gas» ni «ninguna señal», y lo que falta o quedó viejo se dice con su motivo. Lo que no ve va en docs/tablero/limites-y-pendientes.md.
import { html } from '../lib/dom.js';
import { n } from './capas.js';
import { conPrueba } from './en-prueba.js';
import { PROVINCIA } from './lugares-peru.js';
import { enlace } from './piezas.js';
import { DIA, diaLima, fechaConAno, fechaCorta, ms, reloj, sumaDias } from './tiempo.js';

export const LECTURA_GLP = { id: 'glp', documento: 'glp/senal.json', minutos: 60 };
const ESQUEMA = 'glp-senal/1', FUENTE = 'https://www.osinergmin.gob.pe/empresas/hidrocarburos/scop/documentos-scop';
/** Los datos llegan uno o dos días tarde. Con más de cuatro ya no dicen nada de hoy (``VIGENCIA`` en glp.py). */
export const VIGENCIA = 4;

const OCULTO = {
  formato: 'la lista de OSINERGMIN cambió de formato',
  cortado: 'la lista de OSINERGMIN llegó incompleta',
  atras: 'OSINERGMIN publicó una lista más vieja que la anterior',
  pocos: 'la lista de OSINERGMIN trae muchos menos grifos que lo habitual',
  pais: 'en todo el país muchos grifos no registraron precio y no hay con qué comparar',
  discrepan: 'dos lecturas de la misma lista de OSINERGMIN no coinciden',
};
const FALLO = { negado: 'OSINERGMIN no dejó leer la lista', mudado: 'la lista de OSINERGMIN no está donde siempre', red: 'OSINERGMIN no entregó la lista', plazo: 'la lista de OSINERGMIN no alcanzó a llegar' };
/** Quién leyó. Desde el Perú es lo de siempre; si leyó GitHub, se dice por qué (``relevo``): un lector nunca cambia callado. */
const LECTOR = { peru: 'desde el Perú', github: 'desde GitHub' };
const RELEVO = {
  sin_llegar: 'esta vez no llegó la lectura del Perú',
  ilegible: 'la lectura del Perú llegó dañada',
  turno: 'esta vez no le tocaba al Perú',
  espera: 'OSINERGMIN no dejó leer la lista desde el Perú',
  plazo: 'desde el Perú la lista no alcanzó a llegar',
  peso: 'la lista pesa más de lo que puede bajar el equipo del Perú',
  mudado: 'la lectura desde el Perú falló',
  red: 'la lectura desde el Perú falló',
};

const nombre = (ubigeo) => PROVINCIA[ubigeo] ?? `Provincia ${ubigeo}`;
/** «Arequipa e Ica», «Lima, Pisco y Tacna». */
function juntos(nombres) {
  const ultimo = nombres.at(-1);
  return nombres.length < 2 ? nombres.join('') : `${nombres.slice(0, -1).join(', ')} ${/^h?i/i.test(ultimo) ? 'e' : 'y'} ${ultimo}`;
}
/** «Hasta el 29 dic 2026»: con su año siempre, que en enero «29 dic» podía ser de hace un año. */
const elDia = (dia) => `${fechaCorta(dia)} ${dia.slice(0, 4)}`;
const cuandoLeyo = (iso, ahora) => `${fechaConAno(diaLima(ms(iso)), ahora)}, ${reloj(iso)}`;

/** Cuántos días tienen los datos; sin fecha, NaN, que nunca está vigente. */
const edad = (doc, ahora) => Math.round((ms(diaLima(ahora)) - ms(doc.datosHasta)) / DIA);
const vigente = (doc, ahora) => edad(doc, ahora) <= VIGENCIA;

const uno = (p) => html`<li><strong>${nombre(p.ubigeo)}:</strong> ${p.sin2} de ${n(p.habituales, 'grifo habitual', 'grifos habituales')} no registraron precio dos días seguidos.</li>`;

function dice(doc) {
  const alarma = doc.provincias.filter((p) => p.posible), hasta = doc.datosHasta, dos = `${fechaCorta(sumaDias(hasta, -1))} y ${fechaCorta(hasta)}`;
  if (!alarma.length) return html`<p class="tb-glp-dice" data-desde="1"><strong>Ninguna provincia revisada se aparta del resto del país</strong> (${dos}).</p>`;
  return html`<p class="tb-glp-dice" data-desde="1"><strong>Posible desabastecimiento en ${juntos(alarma.map((p) => nombre(p.ubigeo)))}</strong> (${dos}).</p><ul>${alarma.map(uno)}</ul>`;
}

/** Los días con señal de las últimas dos semanas, y cuántos no se pudieron revisar: un hueco no es un día sin señal. */
function historia(dias) {
  const con = dias.filter((d) => d.posibles.length).reverse(), sin = dias.filter((d) => d.juzgadas === null).length;
  return html`<details class="tb-resto"><summary>Últimos ${dias.length} días: ${con.length ? n(con.length, 'con señal', 'con señal') : 'ninguna provincia se apartó'}${sin ? `, ${n(sin, 'día', 'días')} sin datos` : ''}</summary>
    <ul>${con.map((d) => html`<li>${elDia(d.dia)}: ${juntos(d.posibles.map(nombre))}</li>`)}${sin ? html`<li>Sin datos: ${n(sin, 'día', 'días')}</li>` : ''}</ul></details>`;
}

const revisadas = (doc) => html`<details class="tb-resto"><summary>${n(doc.provincias.length, 'provincia revisada', 'provincias revisadas')} de ${Object.keys(PROVINCIA).length}</summary>
  <p>${juntos(doc.provincias.map((p) => nombre(p.ubigeo)).sort((a, b) => a.localeCompare(b, 'es')))}. En las demás hay muy pocos grifos con GLP para comparar.</p></details>`;

const intentoFallido = (doc, ahora) => (FALLO[doc.intento?.motivo] ? html`<p data-desde="1">La última lectura falló (${cuandoLeyo(doc.intento.en, ahora)}): ${FALLO[doc.intento.motivo]}.</p>` : '');

const relevo = (doc) => (Object.hasOwn(RELEVO, doc.relevo) ? html`<p data-desde="1">Se leyó desde GitHub: ${RELEVO[doc.relevo]}.</p>` : '');
/** Las dos lecturas del mismo día no señalan las mismas provincias: vale la última, y se dice en cuáles. */
const difieren = (d) => (d ? html`<p data-desde="1">Las dos lecturas del ${fechaCorta(d.dia)} no coinciden en ${juntos(d.provincias.map(nombre))}. Se muestra la última.</p>` : '');

const conDatos = (doc, ahora) => html`${dice(doc)}
  <p data-desde="1">Señal nuestra, no oficial. Cuenta qué grifos registraron su precio, no cuánto GLP queda.</p>
  <p data-desde="1">Datos hasta el <time datetime="${doc.datosHasta}">${elDia(doc.datosHasta)}</time>, de ${enlace(FUENTE, 'OSINERGMIN')}<span data-desde="2">: llegan uno o dos días tarde${Object.hasOwn(LECTOR, doc.lector) ? `, y se leyeron ${LECTOR[doc.lector]}` : ''}</span>.</p>${relevo(doc)}${difieren(doc.difieren)}${intentoFallido(doc, ahora)}
  ${historia(doc.dias)}${revisadas(doc)}`;

const falta = (porque) => html`<p class="tb-glp-dice" data-desde="1"><strong>Sin datos de GLP vehicular:</strong> ${porque}.</p>`;

const VISTAS = {
  bien: (doc, ahora) => (vigente(doc, ahora) ? conDatos(doc, ahora) : html`${falta(`los últimos son del ${elDia(doc.datosHasta)}`)}${intentoFallido(doc, ahora)}`),
  oculto: (doc, ahora) => falta(`${OCULTO[doc.motivo] ?? 'la última lectura no se pudo usar'} (${cuandoLeyo(doc.leidoEn, ahora)})`),
  sin_historia: (doc) => html`<p class="tb-glp-dice" data-desde="1"><strong>Aún faltan datos de GLP vehicular:</strong> la señal sale desde el ${elDia(doc.desde)}.</p>
  <p data-desde="2">Cada día se compara con los 28 anteriores, y la lista de OSINERGMIN empezó de nuevo.</p>`,
};

const seEntiende = (doc) => doc?.schema === ESQUEMA && Object.hasOwn(VISTAS, doc.estado);

function cuerpo(doc, ahora) {
  if (doc === undefined) return html`<p>Cargando…</p>`;
  if (!seEntiende(doc)) return falta('no llegó la última lectura');
  try {
    return VISTAS[doc.estado](doc, ahora);
  } catch (x) { // un documento mal armado no puede llevarse el resto del tema
    console.error('Tablero, señal de GLP:', x);
    return falta('la última lectura no se entiende');
  }
}

/** ``doc``: undefined mientras se lee, null si no llegó. Apagada en ``config/senal-glp.json`` no dibuja nada. */
export const senalGlp = (doc, ahora) => (doc?.estado === 'apagado' ? '' : html`<section class="tb-glp" aria-labelledby="tb-h-glp"><h3 id="tb-h-glp">${conPrueba('GLP vehicular', 'glp')}</h3>${cuerpo(doc, ahora)}</section>`);
