// La vista única: las diez dimensiones, el mapa y lo que no cuadra, a la vez y sin desplazarse en una pantalla ancha.
//
// Cada fila con dato por departamento es un botón que la lleva al mapa. Al elegir un departamento, en el mapa o en la
// lista, las mismas filas pasan a decir lo de ese departamento. La elección se conserva al ir al detalle y volver.
import { html, raw, $ } from '../../../lib/dom.js';
import * as F from '../../../lib/format.js';
import { edad, estadoHoy, ext, sinDato, textoCifra } from './comun.js';
import { CAPA, cuales, primerosEnPeligro } from './prioridad.js';
import { dibujo, leyenda, ordenados, textoValor, valoresDe } from './mapa.js';

const COLUMNAS = [['lluvia', 'rios', 'quebradas', 'enfen'], ['agua', 'transporte', 'salud', 'impacto'], ['social', 'alimentos']];
const NOMBRE = {
  lluvia: 'Lluvia', rios: 'Ríos y embalses', quebradas: 'Quebradas', agua: 'Agua potable y sequía', transporte: 'Vías',
  salud: 'Salud', impacto: 'Daños a personas', social: 'Conflictos y hogares', alimentos: 'Alimentos y precios', enfen: 'Pronóstico ENFEN',
};
const PRIMEROS = 6;

const elegido = { capa: CAPA, dep: '' };

/** El indicador que una fila lleva al mapa: el suyo, o el que diga ``capa``. Null si no hay dato por departamento. */
export function capaDe(i, inds) {
  const c = i.capa ? inds.find((x) => x.id === i.capa) : i;
  return c && valoresDe(c) ? c : null;
}

const FALTA = new Set(['sin dato', 'sin registros', 'solo país', 'otro lugar']);

/** Lo que dice una cifra sin capa cuando hay un departamento elegido: es del país o de un solo lugar (un embalse). */
function sinCapa(i, dep) {
  if (sinDato(i)) return 'sin dato';
  if (!i.lugar) return 'solo país';
  return i.lugar === dep ? textoCifra(i) : 'otro lugar';
}

/** Lo que dice una fila: la cifra del país o la del departamento elegido, nunca una por la otra. */
export function cifraDe(i, inds, dep) {
  if (!dep) return textoCifra(i);
  const capa = capaDe(i, inds);
  if (!capa) return sinCapa(i, dep);
  const v = valoresDe(capa)[dep];
  return v === undefined ? 'sin registros' : textoValor(capa, v);
}

/** «24 dic» si es del año en que se mira; si no, solo el año: un dato anual no gana nada con su día. */
export function diaCorto(corte, hoy) {
  const [anio] = corte.split('-');
  return anio === hoy.slice(0, 4) ? F.fmtDateShort(corte.slice(0, 10)).replace(/ (de )?\d{4}$/, '') : anio;
}

/** La fecha de una fila; si el dato ya pasó su plazo, cuántos días tiene. */
function fecha(i, hoy) {
  if (i.estado === 'sin_dato') return '';
  const { n, atrasado } = edad(i, hoy);
  if (atrasado) return html`<span class="fen-viejo" title="${estadoHoy(i, hoy)[1]}">${n} d<span class="visually-hidden">, atrasado</span></span>`;
  return html`<span class="fen-dia">${diaCorto(i.corte, hoy)}</span>`;
}

/** Rótulo, aclaración y dato del que sale la fecha: por departamento, una fila puede contar otra cosa y a otro corte. */
function rotulo(i, capa) {
  if (elegido.dep && capa) return { que: i.cortoDepartamento || i.corto, extra: '', de: capa };
  return { que: i.corto, extra: elegido.dep ? '' : i.cambio, de: i };
}

/** Una falta va en recuadro; una frase, en letra de texto para que quepa. */
function claseCifra(i, cifra) {
  if (FALTA.has(cifra)) return 'fen-falta';
  return cifra === i.texto ? 'fen-frase' : '';
}

function fila(i, { inds, hoy }) {
  const cifra = cifraDe(i, inds, elegido.dep);
  const capa = capaDe(i, inds);
  const { que, extra, de } = rotulo(i, capa);
  const dentro = html`<span class="fen-que">${que}${extra ? html` <small>${extra}</small>` : ''}</span><b class="${claseCifra(i, cifra)}">${cifra}</b>${fecha(de, hoy)}`;
  if (!capa) return html`<li data-ind="${i.id}"><span class="fen-fila" title="${i.motivo || i.nota || i.unidad}">${dentro}</span></li>`;
  return html`<li data-ind="${i.id}"><button type="button" class="fen-fila" data-capa="${capa.id}" aria-pressed="${String(capa.id === elegido.capa)}">${dentro}</button></li>`;
}

/** El nivel que dio la institución para el país, con su palabra. Solo lleva color si está en la escala común (rango). */
const nivel = (i) => (i.nivelFuente && !elegido.dep ? html`<span class="tb-chip ${i.rango === null ? 'tb-conteo' : `tb-r${i.rango}`}">${i.nivelFuente}</span>` : '');

/** «; sin dato en Arequipa y Piura»: sin esto, el que va primero parecería serlo entre todos. Si pasan de dos, cuántos son.
 *  En los ríos, null es «no pasa su umbral»: hay lectura, y quien pasa el suyo sí va primero. */
export function sinDatoEn(capa, nombre) {
  const deps = Object.entries(capa.porDepartamento || {}).filter(([, v]) => v === null).map(([dep]) => nombre[dep]).sort((a, b) => a.localeCompare(b, 'es'));
  if (!deps.length) return '';
  return `; sin dato en ${deps.length > 2 ? deps.length : deps.join(' y ')}`;
}

/** Quién va primero y con cuánto. Si hay empate se nombran los dos; si son más, se dice cuántos son. */
export function primeros(capa, nombre) {
  const filas = ordenados(capa);
  const v = filas[0][1];
  const deps = filas.filter(([, otro]) => otro === v).map(([dep]) => nombre[dep]);
  const quienes = deps.length > 2 ? `${deps.length} departamentos` : deps.sort((a, b) => a.localeCompare(b, 'es')).join(' y ');
  return `${quienes}: ${textoValor(capa, v)}`;
}

function peor(i, x) {
  const capa = capaDe(i, x.inds);
  if (!capa || elegido.dep) return '';
  return html`<span class="fen-peor">más en ${primeros(capa, x.nombre)}${sinDatoEn(capa, x.nombre)}</span>`;
}

function panel(dim, x) {
  const filas = x.porDim[dim].filter((i) => i.corto);
  return html`<section class="fen-panel" data-dim="${dim}"><header><h3><a href="${x.ruta(dim)}">${NOMBRE[dim]}</a></h3>${nivel(filas[0])}${peor(filas[0], x)}</header>
    <ul>${filas.map((i) => fila(i, x))}</ul></section>`;
}

function lista(capa, x) {
  const filas = ordenados(capa);
  const li = ([c, v]) => html`<li${c === elegido.dep ? raw(' class="fen-este"') : ''}><span>${x.nombre[c]}</span><b>${textoValor(capa, v)}</b></li>`;
  const visibles = filas.slice(0, PRIMEROS);
  const este = filas.slice(PRIMEROS).find(([c]) => c === elegido.dep);
  return html`<ol>${visibles.map(li)}${este ? li(este) : ''}</ol>
    ${filas.length > PRIMEROS ? html`<p><a href="${x.ruta(x.dimDe[capa.id])}">Ver los ${filas.length}</a></p>` : ''}`;
}

/** La clave del mapa en una línea; el texto completo está en «Cómo leer este mapa». */
export function clave(i) {
  if (i.id === CAPA) return 'Más color: más alertas a la vez. No mide qué tan grave es cada una.';
  const color = i.sentido === 'baja' ? 'más baja la cifra' : 'más alta la cifra';
  const nulos = Object.values(valoresDe(i)).includes(null);
  return `Más color: ${color}. ${nulos ? 'Rayado: sin dato. ' : ''}Gris: sin registros, no es cero.${i.puntos?.length ? ' Puntos: centro del distrito o provincia.' : ''}${i.salvedad ? ` ${i.salvedad}` : ''}`;
}

/** Para qué decisión sirve lo que está en el mapa. Un detalle (la inflación) toma la de la fila que lo lleva. */
export function paraDecidir(capa, { inds, ruta, dimDe, doc }) {
  if (capa.id === CAPA) return cuales(doc.peligro, elegido.dep);
  const { decide, contraste, contrasteUrl } = capa.decide ? capa : inds.find((i) => i.capa === capa.id) || {};
  return decide ? html`<strong>Sirve para decidir</strong> ${decide} ${contraste ? ext(contrasteUrl, contraste) : ''} <a href="${ruta(dimDe[capa.id])}">Ver las demás</a>` : '';
}

function pintaMapa(root, x) {
  const capa = x.inds.find((i) => i.id === elegido.capa);
  $('#fen-v-dibujo', root).innerHTML = String(dibujo(capa, x.geo, elegido.dep));
  $('#fen-v-lista', root).innerHTML = String(html`<p class="fen-v-uni">${capa.cortoDepartamento || capa.corto || capa.titulo}</p>${lista(capa, x)}`);
  $('#fen-v-clave', root).textContent = clave(capa);
  $('#fen-v-decide', root).innerHTML = String(paraDecidir(capa, x));
  $('#fen-v-ley', root).innerHTML = String(html`<p>${leyenda(capa, x.geo)}</p><p>Fuente: ${ext(capa.url, capa.fuente || 'varias, en la tabla')}. ${capa.nota}</p>`);
  $('#fen-v-capa', root).value = capa.id;
  $('#fen-v-dep', root).value = elegido.dep;
}

function pintaPaneles(root, x) {
  $('.fen-paneles', root).innerHTML = String(html`${COLUMNAS.map((dims) => html`<div>${dims.map((d) => panel(d, x))}</div>`)}`);
  $('.fen-prio', root).innerHTML = String(primerosEnPeligro(x.doc.peligro, x.ruta(), elegido.dep));
  $('#fen-v-de', root).textContent = elegido.dep ? x.nombre[elegido.dep] : 'Todo el país';
}

function selector(id, rotulo, opciones) {
  return html`<label for="${id}">${rotulo}</label><select class="input" id="${id}">${opciones.map(([v, t]) => html`<option value="${v}">${t}</option>`)}</select>`;
}

/** Cuántas de las cifras que se muestran están al día, en la fecha en que se mira. */
export function alDia(inds, hoy) {
  const con = inds.filter((i) => i.corto);
  return { bien: con.filter((i) => estadoHoy(i, hoy)[0] === 'ok').length, total: con.length };
}

function capas(x) {
  return x.inds.filter(valoresDe).map((i) => [i.id, i.id === CAPA ? i.titulo : `${NOMBRE[x.dimDe[i.id]]}: ${i.titulo}`]);
}

/** El armazón. ``x``: {doc, inds, geo, hoy, ruta(dimensión)}. */
export function vista(x) {
  const { bien, total } = alDia(x.inds, x.hoy);
  return html`<div class="fen-v" aria-labelledby="fen-v-h">
    <div class="fen-v-cab"><h2 id="fen-v-h">Todo en una vista: <span id="fen-v-de" role="status"></span></h2><p>${bien} de ${total} cifras al día. Subrayado, «54 d»: pasó su plazo. Toque una fila: va al mapa.</p><div class="fen-prio" role="group" aria-label="Departamentos con más alertas"></div></div>
    <div class="fen-paneles"></div>
    <section class="fen-v-mapa" aria-label="Mapa"><div class="fen-v-sel">${selector('fen-v-capa', 'En el mapa', capas(x))}${selector('fen-v-dep', 'Departamento', [['', 'Todo el país'], ...x.geo.departments.map((d) => [d.code, d.name]).sort((a, b) => a[1].localeCompare(b[1], 'es'))])}</div>
      <div class="fen-v-geo"><div id="fen-v-dibujo"></div><div id="fen-v-lista"></div></div>
      <p id="fen-v-decide"></p><p id="fen-v-clave"></p>
      <details class="fen-v-como"><summary>Cómo leer este mapa y sus cautelas</summary><div id="fen-v-ley"></div></details></section>
    <section class="fen-v-no" aria-labelledby="fen-v-no-h"><h3 id="fen-v-no-h">No cuadra</h3><ul>${x.doc.noCuadra.map((n) => html`<li>${n.texto}</li>`)}</ul></section></div>`;
}

/** Une la vista con sus datos y sus controles. */
export function conectarVista(root, datos) {
  const x = { ...datos, nombre: Object.fromEntries(datos.geo.departments.map((d) => [d.code, d.name])) };
  const pinta = () => { pintaPaneles(root, x); pintaMapa(root, x); };
  const foco = (capa) => $(`.fen-fila[aria-pressed="true"][data-capa="${capa}"]`, root)?.focus({ preventScroll: true });
  $('.fen-paneles', root).addEventListener('click', (e) => {
    const b = e.target.closest('button[data-capa]');
    if (!b) return;
    elegido.capa = b.dataset.capa;
    pinta();
    $('.fen-v-mapa', root).scrollIntoView({ block: 'nearest' }); // en el teléfono, el mapa está más abajo
    foco(elegido.capa); // la fila se volvió a pintar: sin esto, el teclado vuelve al principio de la página
  });
  $('.fen-prio', root).addEventListener('click', (e) => {
    const dep = e.target.closest('button[data-prio]')?.dataset.prio;
    if (!dep) return;
    Object.assign(elegido, { capa: CAPA, dep: elegido.dep === dep ? '' : dep });
    pinta();
    $(`[data-prio="${dep}"]`, root).focus({ preventScroll: true });
  });
  $('#fen-v-dibujo', root).addEventListener('click', (e) => {
    const dep = e.target.closest('[data-dep]')?.dataset.dep;
    if (!dep) return;
    elegido.dep = elegido.dep === dep ? '' : dep;
    pinta();
  });
  $('#fen-v-capa', root).addEventListener('change', (e) => { elegido.capa = e.target.value; pinta(); });
  $('#fen-v-dep', root).addEventListener('change', (e) => { elegido.dep = e.target.value; pinta(); });
  pinta();
}
