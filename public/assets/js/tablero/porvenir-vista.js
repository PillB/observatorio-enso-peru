// Las tarjetas y el mapa de «Lo que viene». Solo dibuja: qué dice cada número y cada lugar lo decide porvenir.js.
import { DEP_NAMES } from '../lib/departamentos.js';
import { html } from '../lib/dom.js';
import { corregida } from './acierto.js';
import { PALABRA } from './cifras.js';
import { mapaPais, MARCA } from './mapa.js';
import { comprobado, corridaDe } from './modelo2.js';
import { capasEnPartes } from './partes.js';
import { anchoDe, chip, luz, sinPartir } from './piezas.js';
import { capaPrevista, enOrdenDe, PREVISTAS } from './porvenir.js';
import { cuando } from './tiempo.js';

// --- Las tarjetas ------------------------------------------------------------------------------------------------------

/** Al tocar un número, el mapa muestra dónde. */
const numero = (x, puesta) => html`<div class="tb-kpi"><button type="button" class="tb-num${x.hay ? '' : ' tb-num-sd'}" data-previsto="${x.capa}" aria-pressed="${String(x.capa === puesta)}"><b>${x.grande}</b>
  <span><span class="tb-que">${x.que}</span><span class="tb-lejos">${x.lejos || x.que}</span> <small>${sinPartir(x.extra)}</small>${x.sala ? html`<span class="tb-solo-sala tb-cuando">${x.sala}</span>` : ''}</span></button></div>`;
const nivel = (t) => (t.rango === null ? '' : html`<small class="tb-propio">modelo</small>${luz(t.rango, t.rango ? PALABRA[t.rango] : 'Sin peligro')}`);
/** La lluvia y los ríos, cada uno con su nombre, también en lo que se espera. */
function numerosPrevistos(t, puesta) {
  const partes = capasEnPartes(t.id, [...new Set(t.numeros.map((x) => x.capa))], 'previstas');
  if (partes.length < 2) return html`<div class="tb-nums ${anchoDe(t.numeros)}">${t.numeros.map((x) => numero(x, puesta))}</div>`;
  return html`<div class="tb-partido tb-partes ${anchoDe(t.numeros)}">${partes.map((p) => html`<div class="tb-lado-n" data-parte="${p.id}"><h4>${p.titulo} <small>${p.quien}</small></h4>${t.numeros.filter((x) => p.son.includes(x.capa)).map((x) => numero(x, puesta))}</div>`)}</div>`;
}
export const tarjetaPrevista = (t, puesta) => html`<li class="tb-tema" data-nivel="${t.rango ?? ''}"><div class="tb-tema-cab"><h3><button type="button" data-previstos="${t.id}">${t.titulo}</button></h3>${nivel(t)}</div>
  ${numerosPrevistos(t, puesta)}${t.mas.length ? html`<p class="tb-tema-mas">${t.mas.map((x) => html`<span><strong>${x.titulo}</strong>: ${x.texto}</span> `)}</p>` : ''}</li>`;

// --- El mapa -------------------------------------------------------------------------------------------------------------

const elige = (accion, id, texto, puesta) => html`<button type="button" class="tb-capa" data-${accion}="${id}" aria-pressed="${String(puesta)}">${texto}</button>`;
const capas = (capa) => html`<div class="tb-capas" role="group" aria-label="Qué muestra el mapa">${Object.entries(PREVISTAS).map(([id, c]) => elige('previsto', id, c.titulo, id === capa.id))}</div>`;
const dias = (capa) => (capa.dias.length ? html`<div class="tb-capas tb-sub-capas" role="group" aria-label="Qué día">${capa.dias.map(([id, texto]) => elige('dia', id, texto, id === capa.pedido))}</div>` : html`<p class="tb-capas tb-sub-capas">${capa.periodo}</p>`);

const cuadro = (clase, texto) => html`<li><span><i class="${clase}"></i>${texto}</span></li>`;
const deTramos = (cortes) => [...cortes.map((c, k) => [k + 1, k === cortes.length - 1 ? `${c} o más` : `${c} a ${cortes[k + 1] - 1}`]).reverse(), [0, `menos de ${cortes[0]}`]].map(([k, t]) => cuadro(`tb-m-t${k}`, t));
const deNiveles = () => [3, 2, 1].map((r) => cuadro(`tb-m-${r}`, `${MARCA[r]} ${PALABRA[r]}`)).concat(cuadro('tb-m-0', 'Sin peligro'));
const leyenda = (capa) => html`<ul class="tb-leyenda-m" aria-label="Leyenda del mapa"><li class="tb-unidad"><strong>Leyenda</strong> ${capa.unidad || ''}</li>${Array.isArray(capa.niveles) ? deTramos(capa.niveles) : deNiveles()}${cuadro('tb-m-sd', 'Sin dato')}</ul>`;

const marca = (capa, x) => (x.rango === undefined ? html`<b class="tb-cuenta tb-m-t${x.tramo}">${x.valor}${capa.id === 'lluvia-viene' ? ' %' : ''}</b>` : x.aMedias ? luz(null, 'Sin dato') : luz(x.rango, PALABRA[x.rango]));
const lugar = (capa) => (x) => html`<li><button type="button" data-depto="${x.codigo}">${marca(capa, x)} <strong>${x.nombre}</strong> <small>${x.donde || x.dice}</small></button></li>`;
const A_ZONAS = html`<button type="button" class="tb-link" data-zonas>Riesgo y capacidad por zona</button>`;
function lista(capa, caben) {
  const todos = enOrdenDe(capa);
  if (!todos.length) return html`<h3>Dónde</h3><p class="tb-vacio">${capa.falta ? 'Sin dato' : [...capa.deptos.values()].some((v) => v.aMedias) ? 'Ninguno en los días leídos' : 'Ningún departamento'}</p>${A_ZONAS}`;
  return html`<h3>${capa.niveles === 'oficial' ? 'Dónde está peor' : 'Dónde es más probable'}</h3><ol class="tb-lugares">${todos.slice(0, caben).map(lugar(capa))}</ol>${A_ZONAS}`;
}

const CABEN = 6;
/** Quién lo dice y de qué corrida. Cuánto acertó va solo si ya se midió. */
function origen(capa, doc, ahora) {
  const c = capa.fuente && corridaDe(doc, capa.fuente, ahora);
  return [capa.quien, c && `corrida: ${cuando(c.corrida, ahora)}`, capa.tarde.startsWith('modelo del') ? '' : capa.tarde, capa.id === 'lluvia-viene' && comprobado(doc) && 'ya se comparó con lo que llovió'].filter(Boolean).join(', ');
}
export function mapaPrevisto(capa, { pais, falla }, doc, ahora, caben = CABEN) {
  const dibujo = capa.falta ? html`<p class="tb-vacio">Sin dato: no llegó este pronóstico.</p>` : pais ? mapaPais(capa, pais) : html`<p class="tb-vacio" role="status">${falla ? 'El mapa no cargó; se vuelve a pedir cada minuto. La lista dice lo mismo.' : 'Cargando el mapa…'}</p>`;
  return html`${capas(capa)}${dias(capa)}<div class="tb-mapa-y"><div class="tb-mapa-c"><div class="tb-mapa-caja">${dibujo}</div>
    <div class="tb-mapa-pie"><span class="tb-nota">${origen(capa, doc, ahora)}</span> <button type="button" class="tb-link" data-verificacion>Qué significa</button>${capa.id === 'lluvia-viene' && !capa.falta ? html` <button type="button" class="tb-link" data-tabla>Las 35 ciudades, día por día</button>` : ''}</div>${leyenda(capa)}</div>
    <div class="tb-mapa-l">${lista(capa, caben)}</div></div>`;
}
/** «Deslizamientos» y, si no trae el día elegido, qué días se ven en su lugar. */
export const tituloPrevisto = ({ titulo, sinEse, seVe, falta }) => (falta ? `${titulo}, sin dato` : sinEse ? `${titulo}, ${seVe}; ${sinEse}` : titulo);
/** Lo que dice el mapa plegado. */
export function tiraPrevista(capa) {
  if (capa.falta) return [['s/d', capa.titulo.toLowerCase()]];
  const peores = enOrdenDe(capa).slice(0, 3).map((x) => [x.nombre, x.dice, x.rango === 3 || x.tramo === 4]);
  // Sin ninguno se dice que son cero, y si al modelo le faltan días, también: una tira vacía parece calma.
  return [...(peores.length ? peores : [['0', `departamentos con ${capa.titulo.toLowerCase()} en lo que llegó`]]), ...[capa.sinEse, capa.tarde].filter(Boolean).map((x) => ['Ojo', x])];
}

// --- Las ventanas --------------------------------------------------------------------------------------------------------

/** Qué es cada pronóstico y hasta dónde llega, con las palabras de docs/tablero/prospectiva.md. */
const QUE_ES = {
  'lluvia-viene': 'Un modelo europeo corre 51 pronósticos a la vez. «94 %» es que 48 de los 51 dan más de 20 mm en un día en esa ciudad. Mira celdas de unos 28 km. Desde 60 % se cuenta como probable.',
  'lluvia-corregida': 'Un modelo europeo corre 51 pronósticos a la vez y mira celdas de unos 28 km. Suele dar de más, así que su probabilidad sale corregida con lo que midieron los pluviómetros: «49 %» es que se espera más de 20 mm en cerca de la mitad de los días así. Casi nunca pasa de 50 %, y por eso 40 % ya es alto.',
  'rios-viene': 'El SENAMHI pronostica el nivel de los ríos que pasan junto a centros de salud o carreteras. Rojo es el más alto de sus tres niveles. Es un modelo, y no el aviso oficial de ríos.',
  'masa-viene': 'El SENAMHI pronostica en qué cuencas puede haber deslizamientos. El departamento lleva el nivel más alto que alcanza al menos una de cada diez de sus cuencas: ese corte lo puso el Tablero.',
  'dengue-viene': 'Brote es llegar a 30 casos o más en cuatro semanas donde había menos de 10. La lista completa, con cuánto acertó, está en «Dengue por distrito».',
};
const queEs = (capa, doc) => QUE_ES[capa.id === 'lluvia-viene' && corregida(doc) ? 'lluvia-corregida' : capa.id];
const parte = (capa, doc) => html`<section class="tb-de-capa"><h3>${capa.titulo} <span class="tb-nota">${[capa.quien, capa.tarde].filter(Boolean).join(', ')}</span></h3><p>${queEs(capa, doc)}</p>
  ${capa.falta ? html`<p class="tb-falta">Sin dato: no llegó su pronóstico.</p>` : html`<ul class="tb-deptos">${enOrdenDe(capa).map((x) => html`<li>${marca(capa, x)} <strong>${x.nombre}</strong> <span class="tb-linea">${x.donde || x.dice}</span></li>`)}</ul>`}</section>`;
/** Un tema: qué se espera, qué significa cada número y en qué departamentos. */
export function detallePrevisto(t, leido) {
  const suyas = [...new Set(t.numeros.map((x) => x.capa))].filter(Boolean);
  return html`<ul class="tb-espera">${t.numeros.map((x) => html`<li><b>${x.grande}</b> ${x.que}. <span class="tb-linea">${x.extra}</span></li>`)}</ul>${t.id === 'dengue' || suyas.includes('dengue-viene') ? html`<p><a href="#/publico/dengue">Dengue por distrito</a></p>` : ''}
    <div class="tb-de-capas">${suyas.map((id) => parte(capaPrevista(id, 'cerca', leido), leido.doc))}</div>`;
}
/** El día que la persona eligió en el mapa: si no, el mapa diría rojo y su ventana, sin peligro. */
const enElDia = ({ capa, v, cuando }) => html` <span class="tb-elegido">${cuando}, elegido en el mapa: ${v ? html`${marca(capa, v)} ${v.donde || v.dice}` : 'sin dato'}</span>`;
/** Un departamento: qué se espera en cada capa, qué hay expuesto y sus ciudades día por día. */
export const detalleDepto = (codigo, { ciudades, capas: suyas }, zona, tablaCiudades) => html`<h3>Qué viene en ${DEP_NAMES[codigo]}</h3><ul class="tb-espera">${suyas.map(({ capa, v, elegido }) => html`<li>${v ? marca(capa, v) : chip('sin_dato', 'Sin dato')} <strong>${capa.titulo}</strong> <span class="tb-linea">${v ? v.donde || v.dice : 'No llegó su pronóstico'}</span>${elegido ? enElDia(elegido) : ''}</li>`)}</ul>
  ${zona ? html`<dl class="tb-evid"><div><dt>Qué está expuesto</dt><dd>${zona.expuesto}</dd></div><div><dt>Capacidad hoy</dt><dd>${zona.capacidad}</dd></div><div><dt>Falta recuperar</dt><dd>${zona.recuperar}</dd></div></dl>` : ''}${ciudades.length ? html`<h3>Probabilidad de más de 20 mm, día por día</h3>${tablaCiudades(ciudades)}` : ''}`;
