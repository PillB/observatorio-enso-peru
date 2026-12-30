// Las piezas de «Alimentos y combustibles»: solo dibujan. Qué nivel tiene cada tema lo decide alimentos-modelo.js.
import { DEP_NAMES } from '../../lib/departamentos.js';
import { html } from '../../lib/dom.js';
import { fmtMonth, fmtNumber } from '../../lib/format.js';
import { mapaPais, MARCA } from '../mapa.js';
import { anchoDe, chip, enlace, luz } from '../piezas.js';
import { fechaConAno, fechaCorta } from '../tiempo.js';
import { capa, cuantos, dichaSuma, NIVEL, pct, TEMAS } from './alimentos-modelo.js';

const luzDe = (nivel) => luz(nivel, nivel === null ? 'Sin dato' : NIVEL[nivel], true);
const deCuando = (t) => html`${t.atrasado ? chip('atrasado', 'Atrasado') : ''} ${enlace(t.url, t.institucion)}, al ${fechaCorta(t.hasta)}`;

// --- Los temas ----------------------------------------------------------------------------------------------------------

/** «1 muy alto · 2 alto · 8 vigilar»: cuántos departamentos hay en cada nivel. */
function reparto(filas, id) {
  const van = [3, 2, 1].map((n) => [n, filas.filter((f) => f.temas[id].nivel === n).length]).filter(([, k]) => k);
  return van.length ? html`<span class="ali-reparto">${van.map(([n, k]) => html`<span>${luzDe(n)} ${k} ${NIVEL[n].toLowerCase()}</span>`)}</span>` : '';
}

/** Lo más alto de una lista de niveles; null si no hay ningún dato. */
function masAlto(niveles) {
  const son = niveles.filter((n) => n !== null);
  return son.length ? Math.max(...son) : null;
}
const peorDe = (filas, id) => masAlto(filas.map((f) => f.temas[id].nivel));
/** Lo peor de todos los temas. */
const delPais = (p) => masAlto(p.temas.map((t) => peorDe(p.filas, t.id)));
const deptos = (n) => (n === 1 ? 'departamento' : 'departamentos');

const tema = (p, elegido) => (t) => html`<li class="tb-tema" data-nivel="${peorDe(p.filas, t.id) ?? 0}"><div class="tb-tema-cab"><h3>${t.nombre}</h3>${reparto(p.filas, t.id)}</div>
  <div class="tb-kpi ${anchoDe([t])}"><button type="button" class="tb-num" data-tema="${t.id}" aria-pressed="${String(t.id === elegido)}"><b>${t.grande}</b><span>${t.que}<small>${t.nota}</small></span></button></div>
  <p class="tb-nota">${deCuando(t)}</p></li>`;

/** Para la vista de la persona solo es rojo el nivel más alto: ese tema no se puede quitar. */
const pesa = (nivel) => (nivel === null ? null : Math.max(0, nivel - 1));

function temas(p, elegido, visibles) {
  const { son, pie } = visibles('temas', p.temas.map((t) => ({ ...t, titulo: t.nombre, gravedad: pesa(peorDe(p.filas, t.id)) })));
  return {
    junto: html`<span class="tb-nota">toque uno para verlo en el mapa</span>`, cuerpo: html`<ul class="tb-temas">${son.map(tema(p, elegido))}</ul>${pie}`,
    rango: delPais(p), resumen: () => p.temas.map((t) => [t.grande, t.que, peorDe(p.filas, t.id) === 3]),
  };
}

// --- El mapa --------------------------------------------------------------------------------------------------------------

const muestra = (clase, texto) => html`<li><span><i class="${clase}"></i>${texto}</span></li>`;
const deNiveles = () => [3, 2, 1, 0].map((n) => muestra(`tb-m-${n}`, `${MARCA[n]} ${NIVEL[n]}`));
const deSumas = () => [5, 4, 3, 2, 1].map((t) => muestra(`tb-m-t${t}`, `hasta ${20 * t}\u00a0%`)).concat(muestra('tb-m-t0', '0'));

function mapa(p, elegido, geo) {
  const c = capa(p, elegido), t = p.temas.find((x) => x.id === elegido), viejos = p.temas.filter((x) => !x.suma).map((x) => x.nombre);
  const nota = t ? t.regla : html`El número es la suma de los temas al día, de 0 a ${p.maximo}; el tono, qué parte es del máximo posible con lo que se sabe. Con asterisco, falta algún tema. ${viejos.length ? html`<b>No se suma por atrasado: ${viejos.join(', ')}.</b> ` : ''}Borde grueso: sin ninguna entrada nacional abierta.`;
  const junto = html`<b class="ali-capa">${c.titulo}</b>${t ? html`<button type="button" class="tb-btn" data-tema="">Ver los temas juntos</button>` : html`<span class="tb-nota">toque un departamento</span>`}`;
  const cuerpo = html`<div class="tb-mapa-caja">${geo.pais ? mapaPais(c, geo.pais) : html`<p class="tb-vacio">${geo.falla ? `No llegó el mapa (${geo.falla}). La lista está completa.` : 'Cargando el mapa…'}</p>`}</div>
    <ul class="tb-leyenda-m" aria-label="Leyenda del mapa">${t ? deNiveles() : deSumas()}${muestra('tb-m-sd', 'Sin dato')}</ul>
    <p class="tb-nota">${nota} Criterio del equipo, no un nivel oficial.</p>`;
  return { junto, cuerpo, ...(t ? dichoDeTema(p, t) : dichoDeSuma(p)) };
}

/** Lo que dice el mapa plegado, según lo que mostraba. */
function dichoDeTema(p, t) {
  const n = p.filas.filter((f) => f.temas[t.id].nivel === 3).length, rango = peorDe(p.filas, t.id), de = t.nombre.toLowerCase();
  return { rango, resumen: () => [n ? [String(n), `${deptos(n)} en muy alto: ${de}`, true] : [rango === null ? 'Sin dato' : NIVEL[rango], `lo peor en ${de}`]] };
}
function dichoDeSuma(p) {
  const n = p.filas.filter((f) => f.aislado).length;
  return { rango: n ? 3 : delPais(p), resumen: () => [[String(n), `${deptos(n)} sin entrada nacional abierta`, n > 0]] };
}

// --- Dónde está peor --------------------------------------------------------------------------------------------------------

const renglon = (p, depto) => (f) => html`<tr class="${f.codigo === depto ? 'ali-elegido' : ''}"><th scope="row"><button type="button" class="tb-link" data-ver="${f.codigo}" aria-pressed="${String(f.codigo === depto)}">${f.nombre}</button></th>
  ${p.temas.map((t) => html`<td>${luzDe(f.temas[t.id].nivel)}</td>`)}<td class="ali-suma"><b>${f.suma}</b>${f.faltan.length ? html`<small> de ${f.de}*</small>` : ''}</td></tr>`;

const ranking = (p, depto) => html`<p class="tb-nota">Primero, lo que no tiene ninguna entrada nacional abierta; después, la parte alcanzada de lo que se sabe.</p>
  <div class="ali-corre" role="region" tabindex="0" aria-label="Los 25 departamentos, del peor al mejor"><table class="tb-tabla ali-tabla"><thead><tr><th scope="col">Departamento</th>${p.temas.map((t) => html`<th scope="col"><abbr title="${t.nombre}">${t.corto}</abbr>${t.atrasado ? html`<small>al ${fechaCorta(t.hasta)}</small>` : ''}</th>`)}<th scope="col">Suma</th></tr></thead><tbody>${p.filas.map(renglon(p, depto))}</tbody></table></div>
  <p class="tb-nota ali-clave">${[3, 2, 1, 0, null].map((n) => html`<span>${luzDe(n)} <span aria-hidden="true">${n === null ? 'Sin dato' : NIVEL[n]}</span></span>`)}${p.filas.some((f) => f.faltan.length) ? html`<span>* le falta un tema: la suma es sobre lo que se sabe</span>` : ''}</p>`;

const orden = (p, depto) => ({ junto: '', cuerpo: ranking(p, depto), rango: delPais(p), resumen: () => p.filas.slice(0, 3).map((f) => [f.nombre, `suma ${dichaSuma(f)}`, f.aislado]) });

/** Las tres secciones de arriba, como las pide la vista de la persona (docs/tablero/subpestanas.md). */
export const secciones = ({ p, tema: elegido, geo, depto }, visibles) => ({ 'ali-temas': temas(p, elegido, visibles), 'ali-mapa': mapa(p, elegido, geo), 'ali-orden': orden(p, depto) });

// --- Un departamento --------------------------------------------------------------------------------------------------------

const ESTADO = { cerrada: ['Cerrada', 3], restringida: ['Restringida', 1], abierta: ['Sin cierre', 0] };
const enlaces = (l) => l.map(([n, u], k) => html`${k ? ', ' : ''}${enlace(u, n)}`);
const viaMenor = (d) => (d.acceso.menor && d.acceso.entradas.every((e) => e.estado === 'cerrada') ? html`<p><b>Vía que queda:</b> ${d.acceso.menor.nombre}. ${d.acceso.menor.dice}</p>` : '');
const entrada = (e) => html`<li>${luz(ESTADO[e.estado][1], '', false)} <b>${ESTADO[e.estado][0]}</b> desde ${DEP_NAMES[e.desde]} por ${e.ruta} <small>(${e.tramo.join(' a ')})</small></li>`;

function hechos(doc, depto) {
  const suyos = doc.hechos.filter((h) => h.departamentos.includes(depto));
  return suyos.length ? html`<section class="ali-hechos"><h3>Lo último</h3><ul>${suyos.map((h) => html`<li><b>${fechaCorta(h.fecha)}</b> ${h.texto} ${enlaces(h.fuentes)}</li>`)}</ul></section>` : '';
}

/** La canasta en 25 meses, en una línea. Los números de los extremos van escritos: la línea sola no se lee. */
function serie({ serie: s, ciudad }, meses) {
  const min = Math.min(...s), max = Math.max(...s), alto = max - min || 1, xy = s.map((v, i) => `${(i / (s.length - 1)) * 300},${46 - ((v - min) / alto) * 40}`);
  return html`<svg class="ali-serie" viewBox="0 0 300 50" preserveAspectRatio="none" role="img" aria-label="Canasta de ${fmtMonth(meses[0])} a ${fmtMonth(meses.at(-1))}: de S/ ${fmtNumber(s[0])} a S/ ${fmtNumber(s.at(-1))}"><polyline points="${xy.join(' ')}"/></svg>
    <p class="tb-nota">De S/ ${fmtNumber(s[0])} en ${fmtMonth(meses[0])} a S/ ${fmtNumber(s.at(-1))} en ${fmtMonth(meses.at(-1))}. Con los precios de ${ciudad}.</p>`;
}

const PARTES = [['muyAlto', 'muy alto'], ['alto', 'alto'], ['medio', 'medio'], ['bajo', 'bajo']];
function cultivo(c) {
  let x = 0;
  const barras = PARTES.map(([k]) => { const r = html`<rect class="ali-r-${k}" x="${x}" y="0" width="${c[k]}" height="10"/>`; x += c[k]; return r; });
  return html`<li><span>${c.cultivo}</span><svg viewBox="0 0 100 10" preserveAspectRatio="none" role="img" aria-label="${c.cultivo}: ${PARTES.map(([k, n]) => `${fmtNumber(c[k], 1)} % ${n}`).join(', ')}">${barras}</svg><b>${fmtNumber(c.alto + c.muyAlto)}\u00a0%</b></li>`;
}

const PANELES = {
  acceso: (d) => (d.acceso.entradas.length ? html`<ul class="ali-lista">${d.acceso.entradas.map(entrada)}</ul>${viaMenor(d)}` : ''),
  alimentos: (d, doc) => (d.canasta.familia === null || d.canasta.serie.length !== doc.nacional.meses.length ? '' : html`<p>Canasta estimada con esa alza: <b>S/ ${fmtNumber(d.canasta.familia)}</b> al mes para cuatro personas; en el país, S/ ${fmtNumber(doc.nacional.canasta.familia)}.</p>${serie(d.canasta, doc.nacional.meses)}`),
  combustible: (d, doc) => html`<ul class="ali-lista">${[...d.emergencia, ...doc.nacional.emergencia].map((e) => html`<li><b>${fechaCorta(e.fecha)}</b> ${enlace(e.url, e.texto)}</li>`)}</ul><p class="tb-nota">No hay un dato público de cuánto combustible queda por provincia. <a href="#/publico/combustible">Ver el detalle de Combustible</a></p>`,
  produccion: (d) => (d.produccion ? html`<p>Valor de toda la producción agrícola, de enero a setiembre: <b>${pct(d.produccion.valor)}</b> frente al año anterior. El nivel no mira ese total, sino cada alimento básico.</p>${d.produccion.caidas.length ? html`<ul class="ali-lista">${d.produccion.caidas.map((c) => html`<li><b>${c.producto}</b> ${pct(c.variacion)}: ${fmtNumber(c.menosToneladas)} toneladas menos</li>`)}</ul>` : ''}` : ''),
  cultivos: (d) => (d.cultivos ? html`<ul class="ali-cultivos">${d.cultivos.map(cultivo)}</ul><p class="tb-nota ali-clave">${PARTES.map(([k, n]) => html`<span><i class="ali-r-${k}"></i>${n}</span>`)}<span>La cifra junta alto y muy alto.</span></p>` : html`<p>Los mapas del SENAMHI cubren arroz, cacao, café, frijol, maíz, palta, papa, pastos y quinua. En ${DEP_NAMES[d.codigo]} no trazan ninguno.</p>`),
};

const ficha = (p, f) => (t) => html`<section class="tb-panel ali-ficha"><h3>${luzDe(f.temas[t.id].nivel)} ${t.nombre}</h3><p>${f.temas[t.id].dice[0].toUpperCase()}${f.temas[t.id].dice.slice(1)}.</p>${PANELES[t.id](f.d, p.doc)}<p class="tb-pie">${deCuando(t)}</p></section>`;

export function departamento(p, depto) {
  const f = p.filas.find((x) => x.codigo === depto), lugar = p.filas.indexOf(f) + 1, orden = [...p.filas].sort((a, b) => a.nombre.localeCompare(b.nombre, 'es'));
  return html`<header class="ali-cab"><h2 tabindex="-1">${f.nombre}</h2><label>Departamento <select name="depto">${orden.map((x) => html`<option value="${x.codigo}" ${x === f ? html`selected` : ''}>${x.nombre}</option>`)}</select></label>
    <span class="tb-nota">puesto ${lugar} de ${p.filas.length}; suma ${dichaSuma(f)}</span></header>${hechos(p.doc, depto)}<div class="ali-fichas">${p.temas.map(ficha(p, f))}</div>`;
}

// --- Cómo se calcula ----------------------------------------------------------------------------------------------------------

export const metodo = (p) => html`<details class="ali-metodo"><summary>Cómo se calcula cada nivel y de dónde sale</summary><dl>${TEMAS.map((t) => html`<dt>${t.nombre}</dt><dd>${t.regla} ${p.doc.fuentes.filter((x) => t.fuentes.includes(x.id)).map((x) => html`${enlace(x.url, x.institucion)} (al ${fechaConAno(x.datosHasta, Date.now())}). `)}</dd>`)}</dl>
  <p>Las entradas se cuentan sobre el mapa de vías de Overture Maps, con datos de ${enlace('https://www.openstreetmap.org/copyright', '© colaboradores de OpenStreetMap')}. Solo rutas nacionales: una trocha o una vía departamental puede seguir abierta.</p>
  <p>Faltan aquí medicinas y precios de combustible: ${cuantos(2, 'tema', 'temas')} con página propia, <a href="#/publico/medicinas">Medicinas</a> y <a href="#/publico/combustible">Combustible</a>.</p></details>`;
