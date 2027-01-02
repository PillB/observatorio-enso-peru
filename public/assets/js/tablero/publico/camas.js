// Camas de hospital (#/publico/camas): cuántas hay, cuántas quedan y dónde se están llenando, por zona del país, en el mapa y por departamento.
// Sale del mismo dato que «Camas ocupadas» de «Cómo amaneció» (capas.js), con los mismos cortes. Son los hospitales del MINSA y de los gobiernos
// regionales. EsSalud publica el promedio de un mes, no las camas de hoy, y de las clínicas solo se sabe cuántas camas tienen: cada una va en su propio
// renglón, con su mes, y no se suma con las demás.
import { $, html } from '../../lib/dom.js';
import { DEP_NAMES } from '../../lib/departamentos.js';
import { fmtNumber } from '../../lib/format.js';
import { HORAS_SIN_ROBOT } from '../afuera.js';
import { leeCapas } from '../capas.js';
import { mapaPais, leyendaMapa } from '../mapa.js';
import { zoom } from '../zoom.js';
import { conNombre } from '../zoom-ventana.js';
import { dondeDe } from '../donde.js';
import { camasOcupadas } from '../medidas.js';
import { afuera } from '../modelo1.js';
import { enlace, hora } from '../piezas.js';
import { sinSubir } from '../cifras.js';
import { horasDesde } from '../tiempo.js';
import { pide } from './dengue-geo.js';
import { revisaMapa } from './alimentos-documento.js';

const API = '/api/tablero/publico', PACIENCIA = 20e3, CADA = 5 * 60e3;
/** Las cinco zonas. Son del equipo, no una división oficial: cada tarjeta nombra sus departamentos. */
export const ZONAS = [
  { id: 'norte', nombre: 'Norte', deptos: ['24', '20', '14', '13', '06', '02'] },
  { id: 'centro', nombre: 'Centro', deptos: ['10', '19', '12', '09', '05', '11'] },
  { id: 'capital', nombre: 'Lima y Callao', deptos: ['15', '07'] },
  { id: 'sur', nombre: 'Sur', deptos: ['04', '18', '23', '21', '08', '03'] },
  { id: 'oriente', nombre: 'Oriente', deptos: ['16', '25', '22', '01', '17'] },
];
/** Los tres tipos de cama. ``familia``: la del documento, que trae las libres y, de denominador, todas. */
export const TIPOS = [
  { id: 'camas', nombre: 'Hospitalización', familia: 'camas-disponibles' },
  { id: 'uci', nombre: 'Cuidados intensivos', familia: 'camas-uci-disponibles' },
  { id: 'uviclin', nombre: 'Solo para dengue', familia: 'camas-uviclin-libres' },
];

// --- Las cuentas ------------------------------------------------------------------------------------------------------------

const suma = (l) => l.reduce((a, x) => ({ libres: a.libres + x.libres, todas: a.todas + x.todas }), { libres: 0, todas: 0 });
const conPct = (x) => ({ ...x, pct: camasOcupadas(x.libres, x.todas) });
/** De una zona o del país: libres, todas, ``pct`` ocupadas y los departamentos que ese día no informaron. ``pct`` es ``null`` si no informó ninguno. */
export function juntas(deptos, codigos) {
  const hay = codigos.filter((c) => deptos.has(c));
  return { ...conPct(suma(hay.map((c) => deptos.get(c)))), faltan: codigos.filter((c) => !deptos.has(c)) };
}
/** Un tipo de cama por departamento: ``Map(código → { libres, todas, pct })``. Un dato imposible (más libres que camas) queda fuera. */
function porDepto(lista, familia) {
  const suyos = lista.filter((i) => i.familia === familia && i.ambito.nivel === 'departamento' && camasOcupadas(i.valor, i.denominador) !== null);
  return new Map(suyos.map((i) => [i.ambito.codigo, conPct({ libres: i.valor, todas: i.denominador })]));
}
const deCodigo = (i) => i.ambito.codigo, MES = /\b(?:(?:ene|febr)ero|marzo|abril|mayo|ju[nl]io|agosto|(?:sep?t|nov|dic)iembre|octubre) de \d{4}$/;
/** EsSalud: cuántas camas estuvieron ocupadas, en promedio, en el último mes publicado. ``null`` si no llegó; ``deptos`` y ``pais``, como los del MINSA. */
function deEsSalud(lista) {
  const suyos = lista.filter((i) => i.familia === 'essalud-camas-ocupadas' && i.valor !== null && i.valor <= i.denominador && i.denominador > 0), pais = suyos.find((i) => deCodigo(i) === 'PE'), mes = pais?.nombre.match(MES)?.[0];
  if (!mes) return null;
  const fila = (i) => conPct({ libres: i.denominador - i.valor, todas: i.denominador });
  return { mes, pais: fila(pais), deptos: new Map(suyos.filter((i) => i !== pais).map((i) => [deCodigo(i), fila(i)])) };
}
const pagina = (doc, id) => doc.fuentes.find((f) => f.id === id)?.url;
/** Clínicas y otros establecimientos privados: cuántas camas tienen, no cuántas están libres. ``null`` si no llegó. ``donde``: en cuántos, como lo escribe el robot. */
function deClinicas(lista) {
  const suyos = lista.filter((i) => i.familia === 'clinicas-camas' && i.valor > 0), pais = suyos.find((i) => deCodigo(i) === 'PE'), mes = pais?.nombre.match(MES)?.[0];
  return mes ? { mes, pais: pais.valor, donde: pais.nombre.match(/en \d+ establecimientos? privados?/)?.[0] ?? '', deptos: new Map(suyos.filter((i) => i !== pais).map((i) => [deCodigo(i), i.valor])) } : null;
}
/** Lo que la página necesita del documento público. ``viejo``: el robot lleva un día sin escribir, y no se sabe cómo están hoy. */
export function lee(doc, ahora) {
  const filas = afuera({ externo: doc, interno: null, prospectiva: null }, ahora), capas = leeCapas(filas), { lista, antiguos } = filas.find((f) => f.id === 'salud');
  const fuente = doc.fuentes.find((f) => f.id === 'minsa-camas-dengue');
  const pais = (familia) => { const i = lista.find((x) => x.familia === familia && x.ambito.codigo === 'PE'); return i && camasOcupadas(i.valor, i.denominador) !== null ? conPct({ libres: i.valor, todas: i.denominador }) : null; };
  const viejo = !fuente || !(horasDesde(doc.generadoEn, ahora) <= HORAS_SIN_ROBOT) || !(horasDesde(fuente.datosHasta, ahora) <= fuente.maxAtrasoHoras);
  return {
    capas: Object.fromEntries(TIPOS.map((t) => [t.id, { ...capas[t.id], viejo }])), fuente, demo: doc.demo, viejo, essalud: deEsSalud([...lista, ...antiguos]), clinicas: deClinicas([...lista, ...antiguos]),
    paginaEsSalud: pagina(doc, 'essalud-camas'), paginaClinicas: pagina(doc, 'clinicas-camas'),
    hospitales: dondeDe({ id: 'camas-dengue' }, [{ lista }]).lugares.map(conNombre),
    tipos: Object.fromEntries(TIPOS.map((t) => [t.id, { deptos: porDepto(lista, t.familia), pais: pais(t.familia) }])),
  };
}
const tramo = (cortes, v) => cortes.filter((c) => v >= c).length;
/** El color de lo más lleno, como lo pide la sección plegada: 3 rojo, 2 naranja o ámbar, 1 amarillo, 0 gris, ``null`` sin dato o con uno vencido. */
const rango = (capa, x) => (x?.pct == null || capa.viejo ? null : [0, 1, 2, 2, 3][tramo(capa.niveles, x.pct)]);
const resume = (capa, x, lugar) => (x?.pct == null ? [['Sin dato', '']] : [[PCT(x.pct), `ocupadas en ${lugar}`, rango(capa, x) === 3]]);

// --- Las piezas -------------------------------------------------------------------------------------------------------------

const PCT = (v) => (v === null || v === undefined ? 's/d' : `${sinSubir(v, 0)}\u00a0%`);
/** Una cifra vencida dice lo último que se supo, sin color: el color sería de hoy. */
const tono = (capa, x) => (capa.viejo ? 'cam-vieja' : `tb-m-t${tramo(capa.niveles, x.pct)}`);
const cifra = (capa, x) => html`<b class="tb-cuenta ${x?.pct == null ? 'tb-m-sd' : tono(capa, x)}">${PCT(x?.pct)}</b>`;
const quedan = (x) => (x?.pct == null ? 'ningún hospital informó' : `${x.libres === 1 ? 'queda' : 'quedan'} ${fmtNumber(x.libres)} de ${fmtNumber(x.todas)}`);
const ocupadasDe = (x) => html`<b>${PCT(x.pct)}</b> <span>${fmtNumber(x.todas - x.libres)} de ${fmtNumber(x.todas)}</span>`;
const nombres = (l) => l.map((c) => DEP_NAMES[c]).join(', ');

const deZona = (e, z) => { const x = e && juntas(e.deptos, z.deptos); return x?.todas ? html`<div><dt>EsSalud, ${e.mes}</dt><dd>${ocupadasDe(x)}</dd></div>` : ''; };
const camasDe = (n) => html`${fmtNumber(n)} ${n === 1 ? 'cama' : 'camas'}`;
const deZonaClinicas = (k, z) => { const n = k ? z.deptos.reduce((a, c) => a + (k.deptos.get(c) ?? 0), 0) : 0; return n ? html`<div><dt>Clínicas</dt><dd><b>${camasDe(n)}</b></dd></div>` : ''; };
function zona(z, d) {
  const de = Object.fromEntries(TIPOS.map((t) => [t.id, juntas(d.tipos[t.id].deptos, z.deptos)])), faltan = de.camas.faltan;
  return html`<li class="cam-zona"><h3>${z.nombre}</h3><p class="cam-grande">${cifra(d.capas.camas, de.camas)} <span>ocupadas; ${quedan(de.camas)}</span></p>
    <dl>${TIPOS.slice(1).map((t) => html`<div><dt>${t.nombre}</dt><dd>${cifra(d.capas[t.id], de[t.id])} <span>${quedan(de[t.id])}</span></dd></div>`)}${deZona(d.essalud, z)}${deZonaClinicas(d.clinicas, z)}</dl>
    <p class="tb-nota" data-desde="1">${nombres(z.deptos)}.${faltan.length ? html` <strong>Sin dato: ${nombres(faltan)}.</strong>` : ''}</p></li>`;
}
const peorZona = (d) => ZONAS.map((z) => [z, juntas(d.tipos.camas.deptos, z.deptos)]).filter(([, x]) => x.pct !== null).sort((a, b) => b[1].pct - a[1].pct)[0];
const gravedad = (d, z) => { const x = juntas(d.tipos.camas.deptos, z.deptos); return x.pct === null || d.viejo ? null : [0, 0, 0, 1, 2][tramo(d.capas.camas.niveles, x.pct)]; };
function porZona({ d }, visibles) {
  const { son, pie } = visibles('zonas', ZONAS.map((z) => ({ ...z, titulo: z.nombre, gravedad: gravedad(d, z) })));
  const [peor, x] = peorZona(d) || [];
  return { cuerpo: html`<ul class="cam-zonas">${son.map((z) => zona(z, d))}</ul>${pie}`, rango: rango(d.capas.camas, x), resumen: () => resume(d.capas.camas, x, peor?.nombre) };
}

const selector = (tipo) => html`<label class="cam-elige">Camas de <select name="tipo">${TIPOS.map((t) => html`<option value="${t.id}" ${t.id === tipo ? html`selected` : ''}>${t.nombre}</option>`)}</select></label>`;
/** El mapa escribe el porcentaje, redondeado como en la tabla, donde la ocupación pasa de 70 %. */
const conCifras = (capa) => ({ ...capa, cifras: true, deptos: new Map([...capa.deptos].map(([c, v]) => [c, { ...v, valor: sinSubir(v.valor, 0) }])) });
function mapa({ d, geo, tipo }) {
  const capa = d.capas[tipo], dibujo = geo.pais ? mapaPais(conCifras(capa), geo.pais) : html`<p class="tb-vacio">${geo.falla ? `No llegó el mapa (${geo.falla}). La tabla está completa.` : 'Cargando el mapa…'}</p>`;
  return { junto: selector(tipo), cuerpo: html`${zoom('camas', { capas: [{ capa: conCifras(capa), pais: dibujo, lugares: d.hospitales }] })}${leyendaMapa(capa)}`, ...masLleno(d, tipo) };
}

/** Los departamentos, del más lleno al menos; al final, los que no informaron. */
export function enOrden(deptos) {
  const con = Object.keys(DEP_NAMES).filter((c) => deptos.has(c)).sort((a, b) => deptos.get(b).pct - deptos.get(a).pct || DEP_NAMES[a].localeCompare(DEP_NAMES[b], 'es'));
  return [...con, ...Object.keys(DEP_NAMES).filter((c) => !deptos.has(c)).sort((a, b) => DEP_NAMES[a].localeCompare(DEP_NAMES[b], 'es'))];
}
const masLleno = (d, tipo) => { const { deptos } = d.tipos[tipo], [c] = enOrden(deptos), x = deptos.get(c), capa = d.capas[tipo]; return { rango: rango(capa, x), resumen: () => resume(capa, x, DEP_NAMES[c]) }; };
function tabla({ d, marcado }) {
  const suya = (c) => { const x = d.essalud?.deptos.get(c); return d.essalud ? html`<td>${x ? html`<b>${PCT(x.pct)}</b><small>${fmtNumber(x.todas - x.libres)} de ${fmtNumber(x.todas)}</small>` : 's/d'}</td>` : ''; };
  const clinica = (c) => (d.clinicas ? html`<td>${d.clinicas.deptos.has(c) ? html`<b>${fmtNumber(d.clinicas.deptos.get(c))}</b>` : 's/d'}</td>` : '');
  const fila = (c) => html`<tr ${c === marcado ? html`class="cam-marcada"` : ''} data-fila="${c}"><th scope="row">${DEP_NAMES[c]}</th>${TIPOS.map((t) => { const x = d.tipos[t.id].deptos.get(c); return html`<td>${cifra(d.capas[t.id], x)}<small>${x ? `${fmtNumber(x.libres)} de ${fmtNumber(x.todas)}` : ''}</small></td>`; })}${suya(c)}${clinica(c)}</tr>`;
  return {
    cuerpo: html`<div class="cam-corre" tabindex="0" role="region" aria-label="Camas por departamento, primero los más llenos"><table class="tb-tabla cam-tabla"><thead><tr><th scope="col">Departamento</th>${TIPOS.map((t) => html`<th scope="col">${t.nombre}<small>libres de todas</small></th>`)}${d.essalud ? html`<th scope="col">EsSalud<small>${d.essalud.mes}: ocupadas de todas</small></th>` : ''}${d.clinicas ? html`<th scope="col">Clínicas<small>${d.clinicas.mes}: todas</small></th>` : ''}</tr></thead>
      <tbody>${enOrden(d.tipos.camas.deptos).map(fila)}</tbody></table></div>`,
    ...masLleno(d, 'camas'),
  };
}

/** Las tres secciones, como las pide la vista de la persona (docs/tablero/subpestanas.md). */
export const secciones = (e, visibles) => ({ 'cam-zonas': porZona(e, visibles), 'cam-mapa': mapa(e), 'cam-deptos': tabla(e) });

const DE = 'Hospitales del MINSA y de los gobiernos regionales; no incluye EsSalud, clínicas ni hospitales militares o policiales.';
const lineaEsSalud = ({ essalud: e, paginaEsSalud }) => (e ? html`<span class="cam-essalud"><b>EsSalud:</b> ${ocupadasDe(e.pais)} camas ocupadas, en promedio en ${e.mes}.${paginaEsSalud ? html` ${enlace(paginaEsSalud, 'EsSalud')}.` : ''}</span>` : '');
const lineaClinicas = ({ clinicas: k, paginaClinicas }) => (k ? html`<span class="cam-clinicas"><b>Clínicas:</b> <b>${camasDe(k.pais)}</b> en total ${k.donde}, ${k.mes}.${paginaClinicas ? html` ${enlace(paginaClinicas, 'SUSALUD')}.` : ''}</span>` : '');
/** Una sola cifra para todo el país, y qué cuenta. */
export function titular({ d, ahora }) {
  const { pais } = d.tipos.camas;
  return html`${d.demo ? html`<p class="tb-demo">Datos de ejemplo: no describen la situación real.</p>` : ''}${d.viejo ? html`<p class="tb-falta" role="status">Dato atrasado: hoy puede haber cambiado.</p>` : ''}
    <p class="cam-pais">${cifra(d.capas.camas, pais)} <span><b>de las camas de hospital del país están ocupadas</b>; ${quedan(pais)}.</span>${lineaEsSalud(d)}</p>
    <p class="tb-nota" data-desde="1">${DE} ${d.fuente ? html`${enlace(d.fuente.url, 'MINSA')}, ${hora(d.fuente.datosHasta, ahora)}.` : ''} ${lineaClinicas(d)}</p>`;
}

// --- La página --------------------------------------------------------------------------------------------------------------

async function pideDoc() {
  const r = await fetch(API, { signal: AbortSignal.timeout(PACIENCIA) });
  if (!r.ok) throw new Error(`los datos públicos: HTTP ${r.status}`);
  return r.json();
}
/** Tocar un departamento lo acerca en el mapa y marca su fila en la tabla. La página no se mueve: el mapa quedaría fuera de la vista. */
function marca(e, codigo) {
  e.marcado = codigo;
  e.vista.otraVez();
}
function escucha(e) {
  e.caja.addEventListener('click', (ev) => {
    const depto = ev.target.closest('path[data-depto]');
    if (!depto) return;
    ev.stopPropagation(); // las pantallas con cuenta usan la misma marca y no deben moverse
    marca(e, depto.dataset.depto);
  });
  e.caja.addEventListener('change', (ev) => {
    if (ev.target.name !== 'tipo') return;
    e.tipo = ev.target.value;
    e.vista.otraVez();
    $('[name=tipo]', e.caja).focus({ preventScroll: true });
  });
}
function vigila(e) {
  const cada = setInterval(async () => {
    if (!e.caja.isConnected) { clearInterval(cada); return; }
    try { e.doc = await pideDoc(); } catch { /* sigue lo anterior; si envejece, la página lo dice */ }
    if (e.caja.isConnected) e.vista.otraVez();
  }, CADA);
}

export async function montar(caja, { vista }) {
  const geo = { pais: null, falla: '' }, llegaElMapa = pide('assets/peru-map.json').then((m) => { geo.pais = revisaMapa(m); }).catch((x) => { geo.falla = x.message; });
  const doc = await pideDoc();
  if (!caja.isConnected) return;
  const e = { caja, doc, geo, vista, tipo: 'camas', marcado: '' };
  caja.innerHTML = '<header class="cam-titulo"></header><div class="cam-arriba"></div>';
  vista.dibuja($('.cam-arriba', caja), (suya) => {
    Object.assign(e, { ahora: Date.now() });
    e.d = lee(e.doc, e.ahora);
    $('.cam-titulo', caja).innerHTML = String(titular(e));
    return secciones(e, suya.visibles);
  });
  escucha(e);
  vigila(e);
  llegaElMapa.then(() => { if (caja.isConnected) vista.otraVez(); });
}
