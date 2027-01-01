// Qué más pasa donde sube un alimento: vía nacional cerrada, emergencia de combustible, huaico o río en rojo y cosecha en riesgo. Un ícono por
// cada una en el mapa y la lista entera en el departamento. Coinciden con el alza; no prueban que la causen, y eso se dice siempre.
// Usa las mismas cuentas que el mapa de «Cómo amaneció» (capas.js) y que la portada del sitio (avisos-hoy.js): no asigna niveles propios.
import { DEP_NAMES } from '../../lib/departamentos.js';
import { html } from '../../lib/dom.js';
import { fmtNumber } from '../../lib/format.js';
import { prepare, rankNow } from '../../alertmap.js';
import { HORAS_VIEJA, motivoDe, nivelesHoy } from '../../avisos-hoy.js';
import { HORAS_SIN_ROBOT } from '../afuera.js';
import { leeCapas } from '../capas.js';
import { afuera } from '../modelo1.js';
import { hora } from '../piezas.js';
import { horasDesde } from '../tiempo.js';
import { conjuntoDe, pct } from './alimentos-modelo.js';

const PACIENCIA = 20e3, CADA = 5 * 60e3;
/** Desde qué parte del cultivo en riesgo alto o muy alto se marca. Es del Tablero y provisional. */
export const DESDE_COSECHA = 50;
/** Los cultivos que cuentan en el mapa del costo: con la quinua, el ícono saldría en media sierra. En el mapa de un alimento va solo el suyo. */
const BASICOS = ['Arroz', 'Papa', 'Maíz'];
const DE_AGUA = ['Huaicos', 'Ríos e inundaciones'], SUS_FUENTES = ['senamhi-quebradas', 'senamhi-hidrologicos'];

/** Un dibujo distinto por señal, de 20 × 20 y centrado en 0: se distinguen sin color. */
const DIBUJO = {
  via: 'M0 -9 L10 9 H-10 Z',
  combustible: 'M-8 -8 H8 V8 H-8 Z',
  agua: 'M0 -10 C5 -3 8 1 8 4 A8 7 0 0 1 -8 4 C-8 1 -5 -3 0 -10 Z',
  cosecha: 'M0 -10 L9 0 L0 10 L-9 0 Z',
};
export const SENALES = [
  { id: 'via', nombre: 'Vía nacional cerrada', corto: 'vía cerrada', quien: 'MTC' },
  { id: 'combustible', nombre: 'Emergencia de combustible', corto: 'emergencia de combustible', quien: 'MINEM' },
  { id: 'agua', nombre: 'Huaico o río en rojo', corto: 'huaico o río en rojo', quien: 'SENAMHI' },
  { id: 'cosecha', nombre: 'Media cosecha o más en riesgo', corto: 'cosecha en riesgo', quien: 'SENAMHI' },
];

// --- Qué se sabe de cada departamento ---------------------------------------------------------------------------------------

const deCapa = (capa) => (codigo) => { const v = capa.deptos.get(codigo); return v ? { hay: v.rango === 3, dice: v.dice } : null; };
/** Vías y combustible, del documento público. Si el robot se detuvo no se muestran: una vía de hace dos días puede estar abierta. */
function delRobot(doc, ahora) {
  if (!doc || !(horasDesde(doc.generadoEn, ahora) <= HORAS_SIN_ROBOT)) return {};
  const { transporte, combustible } = leeCapas(afuera({ externo: doc, interno: null, prospectiva: null }, ahora));
  return { via: { de: deCapa(transporte), hasta: doc.corte }, combustible: { de: deCapa(combustible), hasta: doc.corte } };
}
/** ¿Respondieron las dos fuentes de esos avisos? Si falta una, que no haya rojo no quiere decir nada. */
function completas(feed, ahora) {
  const { faltan, viejas } = nivelesHoy(feed, ahora).fuentes, sin = [...faltan, ...viejas].map((s) => s.id), estan = feed.groups.find((g) => g.id === 'alertas').sources.map((s) => s.id);
  return SUS_FUENTES.every((id) => estan.includes(id) && !sin.includes(id));
}
/** El aviso más alto de huaicos o de ríos que rige hoy en el departamento. */
function deAvisos(feed, ahora) {
  if (!feed || !(horasDesde(feed.generatedAt, ahora) <= HORAS_VIEJA)) return {};
  const avisos = prepare(feed, ahora).alerts.filter((a) => DE_AGUA.includes(motivoDe(a)));
  const todas = completas(feed, ahora), de = (codigo) => {
    const rigen = avisos.filter((a) => a.deps.includes(codigo) && rankNow(a, codigo) >= 2), rojos = rigen.filter((a) => rankNow(a, codigo) === 3);
    const cuales = [...new Set((rojos.length ? rojos : rigen).map((a) => motivoDe(a).toLowerCase()))].join(' y ');
    if (!todas && !rojos.length) return null;
    return { hay: rojos.length > 0, dice: cuales ? `aviso de ${cuales} en ${rojos.length ? 'rojo' : 'naranja'}` : 'ningún aviso de huaicos ni de ríos en naranja o rojo' };
  };
  return { agua: { de, hasta: feed.generatedAt } };
}
/** Lo del cultivo depende del mapa que se mira: el del costo mira los básicos; el de un alimento, solo el suyo. */
export function cosechaDe(cosechas, codigo, cultivos = BASICOS) {
  if (!cosechas) return null;
  const son = cultivos.map((n) => [n, cosechas[n]?.[codigo]]).filter(([, v]) => Number.isFinite(v)).sort((a, b) => b[1] - a[1]), mal = son.filter(([, v]) => v >= DESDE_COSECHA);
  if (!son.length) return null;
  return { hay: mal.length > 0, dice: (mal.length || son.length === 1 ? '' : 'el más alto: ') + (mal.length ? mal : son.slice(0, 1)).map(([n, v]) => `${n.toLowerCase()}, ${fmtNumber(Math.round(v))}\u00a0% del cultivo en riesgo alto o muy alto`).join('; ') };
}

/** ``{ via, combustible, agua }``: de cada una, qué se sabe por departamento y hasta cuándo. La que falta no se pudo leer. */
export const leeSenales = ({ doc, feed }, ahora) => ({ ...delRobot(doc, ahora), ...deAvisos(feed, ahora) });
const cultivosDe = (v) => (v?.cultivo || v?.alimento ? [v.cultivo || v.alimento] : BASICOS);
/** Lo que se sabe de una señal en un departamento, o ``null``. */
export const enDepto = (leidas, cosechas, codigo, v) => (id) => (id === 'cosecha' ? cosechaDe(cosechas, codigo, cultivosDe(v)) : leidas[id]?.de(codigo) ?? null);
const lasDe = (leidas, cosechas, codigo, v) => SENALES.filter((s) => enDepto(leidas, cosechas, codigo, v)(s.id)?.hay);

// --- El mapa ----------------------------------------------------------------------------------------------------------------

const icono = (id) => html`<path class="ali-senal ali-senal-${id}" d="${DIBUJO[id]}"/>`;
const PASO = 24, ABAJO = 24;
/** Los íconos van debajo del número de cada departamento, o encima si abajo se acaba el mapa (Tacna). No se tocan: lo que se toca sigue siendo el departamento. */
export function enMapa(pais, leidas, cosechas, v) {
  return html`<g class="ali-senales" aria-hidden="true">${pais.departments.map(({ code, label: [x, y] }) => {
    const hay = lasDe(leidas, cosechas, code, v);
    return html`${hay.map((s, k) => html`<g transform="translate(${x + (k - (hay.length - 1) / 2) * PASO} ${y + (y + ABAJO + 12 > pais.height ? -ABAJO - 6 : ABAJO)})">${icono(s.id)}</g>`)}`;
  })}</g>`;
}
const muestra = (id) => html`<svg class="ali-muestra" viewBox="-12 -12 24 24" aria-hidden="true">${icono(id)}</svg>`;
const mediana = (l) => { const o = [...l].sort((a, b) => a - b), m = Math.floor(o.length / 2); return o.length % 2 ? o[m] : (o[m - 1] + o[m]) / 2; };
/** ¿Se sabe de las tres señales? Donde falta una, que no haya ícono no quiere decir que no pase nada. */
const seSabe = (leidas, codigo) => SENALES.every((s) => s.id === 'cosecha' || leidas[s.id]?.de(codigo));
/** Cuánto subió el costo donde hay al menos una señal y donde se sabe que no hay ninguna, si son tres departamentos o más de cada lado. */
export function frenteAlResto(doc, leidas) {
  const con = [], sin = [];
  for (const { codigo } of doc.departamentos) {
    const x = conjuntoDe(doc, codigo);
    const hay = lasDe(leidas, doc.cosechas, codigo).length > 0;
    if (x && (hay || seSabe(leidas, codigo))) (hay ? con : sin).push(x.cambio);
  }
  return con.length >= 3 && sin.length >= 3 ? { con: mediana(con), sin: mediana(sin), cuantos: con.length } : null;
}
const COSTO = 'el costo de los alimentos básicos';
function comparado(doc, leidas, v) {
  const x = v.tipo === 'conjunto' && SENALES.every((s) => s.id === 'cosecha' || leidas[s.id]) && frenteAlResto(doc, leidas);
  return x ? html`<p class="tb-nota" data-desde="2">En los ${x.cuantos} departamentos con algún ícono, ${COSTO} varió ${pct(x.con)}; en los demás, ${pct(x.sin)} (mediana).</p>` : '';
}
/** La leyenda de los íconos, con cuántos departamentos tiene cada uno, lo que no se pudo leer y la casilla para quitarlos. */
export function leyendaSenales(e, v) {
  const { doc, senales = {}, sinSenales } = e, codigos = Object.keys(DEP_NAMES), sabe = (s) => codigos.some((c) => enDepto(senales, doc.cosechas, c, v)(s.id));
  const van = SENALES.filter(sabe), faltan = SENALES.filter((s) => s.id !== 'cosecha' && !sabe(s));
  const casilla = html`<label class="tb-ver ali-ver"><input type="checkbox" name="senales" ${sinSenales ? '' : html`checked`}> <span>Marcar qué más pasa en cada departamento</span></label>`;
  if (sinSenales) return casilla;
  return html`${casilla}<ul class="tb-leyenda-m ali-leyenda" aria-label="Íconos del mapa">${van.map((s) => html`<li><span>${muestra(s.id)}${s.nombre}: ${codigos.filter((c) => enDepto(senales, doc.cosechas, c, v)(s.id)?.hay).length}</span></li>`)}</ul>
    ${faltan.length ? html`<p class="tb-falta">Sin dato ahora: ${faltan.map((s) => s.corto).join(', ')}.</p>` : ''}${comparado(doc, senales, v)}`;
}

// --- El departamento --------------------------------------------------------------------------------------------------------

/** Las cuatro, también las que no hay y las que no se pudieron leer: un silencio se tomaría por «no pasa nada». */
export function enSuDepto({ doc, depto, senales, ahora }) {
  const de = enDepto(senales, doc.cosechas, depto, null);
  return html`<section class="tb-panel ali-ficha ali-que-mas"><h3>Qué más pasa en ${DEP_NAMES[depto]}</h3><ul class="ali-lista">${SENALES.map((s) => {
    const x = de(s.id), hasta = senales[s.id]?.hasta;
    return html`<li class="${x?.hay ? 'ali-hay' : ''}">${muestra(s.id)}<span><b>${s.nombre}:</b> ${x ? `${x.hay ? 'sí' : 'no'}; ${x.dice}` : 's/d'} <small>${s.quien}${hasta ? html`, ${hora(hasta, ahora)}` : ''}</small></span></li>`;
  })}</ul><p class="tb-pie" data-desde="2">Puede influir en el precio: por una vía cerrada entra menos y sin combustible cuesta más llevarlo.</p></section>`;
}

// --- La lectura -------------------------------------------------------------------------------------------------------------

async function trae(url) {
  const r = await fetch(url, { signal: AbortSignal.timeout(PACIENCIA), cache: 'no-cache' });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
}
/** Pide las dos lecturas y otra vez cada cinco minutos. Una que falla conserva la anterior, que deja de mostrarse sola cuando envejece. */
export function sigueSenales(caja, avisa) {
  const tiene = { doc: null, feed: null }, DE = { doc: '/api/tablero/publico', feed: new URL('../../../../data/feed.json', import.meta.url) };
  const mira = async () => {
    if (!caja.isConnected) { clearInterval(cada); return; }
    const son = await Promise.allSettled(Object.values(DE).map(trae));
    Object.keys(DE).forEach((k, i) => { if (son[i].status === 'fulfilled') tiene[k] = son[i].value; });
    if (caja.isConnected) avisa();
  };
  const cada = setInterval(mira, CADA);
  mira();
  return (ahora) => leeSenales(tiene, ahora);
}
