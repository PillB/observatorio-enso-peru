// Los indicadores que salen de los documentos públicos del sitio (lecturas.js): estado de la NOAA, señales del equipo de
// gestión del riesgo, escenario del CENEPRED, emergencias del INDECI, series del océano y memoria de desastres. Cada
// función da filas de «Indicadores» (indicadores.js). Un documento que no llegó da una fila «Sin dato», no desaparece.
import { html } from '../lib/dom.js';
import { DEP_NAMES } from '../lib/departamentos.js';
import { fmtDate, fmtMonth, fmtNumber, fmtSeason, fmtValue, isNum } from '../lib/format.js';
import { enlace, hora } from './piezas.js';
import { diaLima, HORA, horasDesde, ms } from './tiempo.js';

/** El sitio se actualiza varias veces al día: pasado este plazo, su robot se detuvo. */
const PLAZO_SITIO = 36;
const REPORTES = 72;

export const tabla = (columnas, filas) => html`<table class="tb-tabla"><thead><tr>${columnas.map((c) => html`<th scope="col">${c}</th>`)}</tr></thead><tbody>${filas}</tbody></table>`;

/** Lo que se dice cuando falta el documento entero. */
export const falta = (doc, id, clase, titulo) => ({
  id, clase, titulo, chip: ['sin_dato', 'Sin dato'], hora: null, texto: doc === undefined ? 'Leyendo…' : 'No se pudo leer el documento del sitio',
  cuerpo: () => html`<p>${doc === undefined ? 'Todavía se está leyendo.' : 'No llegó el documento. Se vuelve a pedir cada cinco minutos.'} No se sabe cuánto vale ahora.</p>`,
});

/** La etiqueta de un dato sin nivel oficial: lo viejo se marca siempre. */
export const estado = (viejo, palabra) => (viejo ? ['atrasado', 'Atrasado'] : ['conteo', palabra]);
const viejo = (doc, ahora) => !(horasDesde(doc.generatedAt, ahora) <= PLAZO_SITIO);

// --- Boletín ------------------------------------------------------------------------------------------------------

function escenario(doc, ahora) {
  const e = doc.scenario;
  if (!e) return falta(null, 'escenario', 'riesgo', 'Distritos en riesgo por lluvias');
  const vencido = diaLima(ahora).slice(0, 7) > e.until;
  return {
    id: 'escenario', clase: 'riesgo', titulo: 'Distritos en riesgo por lluvias', chip: estado(vencido || viejo(doc, ahora), 'Escenario'), hora: null, origen: 'CENEPRED',
    texto: `${fmtNumber(e.muyAlto)} en riesgo muy alto y ${fmtNumber(e.alto)} en alto, de ${fmtNumber(e.districts)}. De ${fmtMonth(e.from)} a ${fmtMonth(e.until)}`,
    ir: { href: '../#/boletin', texto: 'Boletín' },
    cuerpo: () => html`<p>Es un escenario para la temporada, no un aviso para hoy. Lo preparó el CENEPRED en ${fmtMonth(e.prepared)}. ${enlace(e.url, 'Ver el escenario')}</p>
      <h3>Dónde hay más distritos en riesgo muy alto</h3>${tabla(['Departamento', 'Distritos'], e.top.map((d) => html`<tr><th scope="row">${d.name}</th><td>${fmtNumber(d.muyAlto)}</td></tr>`))}`,
  };
}

function emergencias(doc, ahora) {
  const l = doc.reports.filter((r) => (r.fact || 'reciente') === 'reciente' && ahora - ms(r.occurred || r.date) <= REPORTES * HORA);
  const sinFecha = doc.reports.filter((r) => r.fact === 'sin-fecha').length, mas = sinFecha ? `. Hay ${sinFecha} sin fecha legible del hecho` : '';
  return {
    id: 'emergencias', clase: 'riesgo', titulo: 'Emergencias ocurridas en 72 horas', chip: estado(viejo(doc, ahora), 'Conteo'), hora: l[0]?.date || doc.generatedAt, origen: 'INDECI',
    texto: l.length ? `${fmtNumber(l.length)} ${l.length === 1 ? 'reporte' : 'reportes'}. El último: ${l[0].title}${mas}` : `Este sitio no leyó ningún reporte con fecha de ese plazo${mas}`,
    ir: { href: '../#/boletin', texto: 'Boletín' },
    cuerpo: () => html`<p>Son los reportes de lluvias, huaicos, inundaciones y oleaje que publicó el INDECI y leyó este sitio. Se cuentan por la fecha del hecho; los reportes de hechos anteriores, de peligro inminente o sin fecha legible están en el Boletín. No son todas las emergencias del país. Lectura: ${hora(doc.generatedAt, ahora)}.</p>
      ${tabla(['Reportado', 'Qué', 'Dónde'], l.map((r) => html`<tr><td>${hora(r.date, ahora)}</td><th scope="row">${enlace(r.url, r.title)}</th><td>${r.deps.map((d) => DEP_NAMES[d]).join(', ')}</td></tr>`))}`,
  };
}

function lecturaSitio(doc, ahora) {
  const s = doc.sources;
  return {
    id: 'fuentes-sitio', clase: 'desempeno', titulo: 'Fuentes de avisos que respondieron', chip: estado(viejo(doc, ahora), 'Conteo'), hora: doc.generatedAt, origen: 'Este sitio',
    texto: `${fmtNumber(s.ok)} de ${fmtNumber(s.total)}`, ir: { href: '../#/metodologia', texto: 'Método' },
    cuerpo: () => html`<p>${s.failed.length ? `No respondieron: ${s.failed.map((f) => f.name || f.id || f).join('; ')}. Puede haber avisos que este sitio no leyó.` : 'Todas respondieron en la última lectura.'}</p>`,
  };
}

export function delBoletin(doc, ahora) {
  if (!doc) return [falta(doc, 'escenario', 'riesgo', 'Distritos en riesgo por lluvias'), falta(doc, 'emergencias', 'riesgo', 'Emergencias ocurridas en 72 horas')];
  return [emergencias(doc, ahora), escenario(doc, ahora), lecturaSitio(doc, ahora)];
}

// --- Series y señales ----------------------------------------------------------------------------------------------

function noaa(doc, ahora) {
  const n = doc.official.noaa;
  return {
    id: 'noaa', clase: 'alerta', titulo: 'Estado de El Niño según la NOAA', chip: estado(n.stale || viejo(doc, ahora), 'Estado'), hora: `${n.issued}T17:00:00Z`, boletin: true, origen: n.institution,
    texto: n.statusEs || n.status, ir: { href: '../#/pacifico', texto: 'Pacífico' },
    cuerpo: () => html`<p><b>${n.statusEs || n.status}</b>. Emitido el ${fmtDate(n.issued)}; el próximo, el ${fmtDate(n.nextIssue)}. ${enlace(n.url, 'Ver el comunicado')}</p><p>Es del Pacífico central. El de la costa del Perú lo da el ENFEN.</p>`,
  };
}

/** Las señales del equipo de gestión del riesgo son su criterio: no llevan el color de un nivel oficial. Que la tabla sigue en borrador, y qué le falta confirmar, va en el
 * documento de la política (config/) y no aquí. */
const LECTURA = { ok: 'Normal', watch: 'Amarillo', alert: 'Rojo', unclassified: 'Sin color: no quiere decir normal', na: 'Sin dato' };
const reglaDe = (basis) => basis.replace(/^Regla(?: sin aplicar)?: /, '');
function senal(doc, ahora) {
  const { signals } = doc.grd;
  const rojas = signals.filter((s) => s.level === 'alert'), sinRegla = signals.filter((s) => s.level === 'unclassified');
  return {
    id: 'senales-grd', clase: 'riesgo', titulo: 'Señales del océano y la atmósfera', chip: estado(viejo(doc, ahora), 'Del equipo'), hora: null, origen: 'Criterio del equipo',
    texto: `${rojas.length} de ${signals.length} en rojo según la tabla del equipo; ${sinRegla.length} sin color`, ir: { href: '../#/oceano', texto: 'Océano' },
    cuerpo: () => html`<p>Es la lectura del equipo de gestión del riesgo, no un nivel oficial del ENFEN ni de la NOAA.</p>${tabla(['Señal', 'Dónde', 'Valor', 'Lectura del equipo', 'Regla'], signals.map((s) => html`<tr><th scope="row">${s.name}</th><td>${s.region}</td><td>${fmtValue(s.value, s.units)} <span class="tb-fuente">${fmtMonth(s.period)}</span></td><td>${LECTURA[s.level] || s.label}${s.stale ? ' (dato atrasado)' : ''}</td><td>${reglaDe(s.basis)}</td></tr>`))}`,
  };
}

/** La sección del sitio donde está su gráfico. */
function seccion(s) {
  if (s.scope === 'coastal') return ['../#/costero', 'Costa'];
  return /^(nino|r?oni$)/.test(s.id) ? ['../#/pacifico', 'Pacífico'] : ['../#/oceano', 'Océano'];
}

function serie(s, puntos, institucion, doc, ahora) {
  const u = s.latest, antes = u.previous, [href, texto] = seccion(s), cuando = s.periodKind === 'season' ? fmtSeason : fmtMonth;
  return {
    id: `serie-${s.id}`, clase: 'metrica', grupo: 'Océano y atmósfera', titulo: s.label, chip: estado(u.stale || viejo(doc, ahora), 'Medida'), hora: null, origen: institucion,
    texto: [`${fmtValue(u.value, s.units)} en ${cuando(u.period)}`, antes && `antes ${fmtValue(antes.value, s.units)}`, u.category?.label].filter(Boolean).join('; '), ir: { href, texto },
    cuerpo: () => html`<p>${s.description}${s.climatology ? ` Base: ${s.climatology}.` : ''}</p>
      ${tabla(['Periodo', 'Valor'], puntos.slice(-12).reverse().map(([p, v]) => html`<tr><th scope="row">${cuando(p)}</th><td>${fmtValue(v, s.units)}</td></tr>`))}`,
  };
}

export function deSeries(doc, ahora) {
  if (!doc) return [falta(doc, 'noaa', 'alerta', 'Estado de El Niño según la NOAA'), falta(doc, 'senales-grd', 'riesgo', 'Señales del océano y la atmósfera'), { ...falta(doc, 'series', 'metrica', 'Índices del océano y la atmósfera'), grupo: 'Océano y atmósfera' }];
  const series = Object.values(doc.series).filter((s) => s.latest);
  return [noaa(doc, ahora), senal(doc, ahora), ...series.map((s) => serie(s, doc.spark[s.id] || [], doc.sources[s.source]?.institution || '', doc, ahora))];
}

// --- Memoria -------------------------------------------------------------------------------------------------------

export function deMemoria(doc) {
  const comun = { clase: 'metrica', grupo: 'Memoria de desastres' };
  if (!doc) return [{ ...falta(doc, 'memoria', 'metrica', 'Desastres registrados'), ...comun }];
  return [{
    ...comun, id: 'memoria', titulo: 'Desastres registrados', chip: ['conteo', 'Historia'], hora: doc.generatedAt, boletin: true, origen: `${doc.fuentes.length} fuentes`,
    texto: `${fmtNumber(doc.registros)} registros por distrito`, ir: { href: '../#/memoria', texto: 'Memoria' },
    cuerpo: () => html`<p>${doc.cobertura.nota}</p>${tabla(['Fuente', 'Registros', 'Cubre'], doc.fuentes.map((f) => html`<tr><th scope="row">${enlace(f.pagina || f.url, f.nombre) || f.nombre}</th><td>${isNum(f.registros) ? fmtNumber(f.registros) : '—'}</td><td>${f.cobertura}</td></tr>`))}`,
  }];
}
