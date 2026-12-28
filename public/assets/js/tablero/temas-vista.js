// Las tarjetas de los cinco temas, el orden de los departamentos y sus ventanas de detalle. Solo dibuja; qué dice cada número lo
// deciden temas.js y capas.js.
import { DEP_NAMES } from '../lib/departamentos.js';
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { CAPAS, enLugar, n, provinciasDe, ranking, TEMAS_CON_LUGAR } from './capas.js';
import { PALABRA } from './cifras.js';
import { desglosa } from './desglose.js';
import { cuerpoExplica, textoDe } from './explica.js';
import { delGrupo } from './modelo1.js';
import { chip, hora } from './piezas.js';
import { CERTEZA, deLejos, TEMAS } from './temas.js';

const CORTO = Object.fromEntries(TEMAS.map((t) => [t.id, t.corto]));

// --- Las tarjetas ---------------------------------------------------------------------------------------------------------

/** Qué capa explica cada número. */
const EXPLICA = { rios: 'rios', lluvia: 'lluvia', quebradas: 'quebradas', agua: 'agua', transporte: 'transporte', 'huaicos-vias': 'transporte', dengue: 'dengue', diarreas: 'diarreas', medicinas: 'medicinas' };
const claveDe = (x) => (EXPLICA[x.id] ? `${EXPLICA[x.id]}${x.rango ? `:${x.rango}` : ''}` : '');

/** Un número grande: primero la cifra, después qué cuenta, si ya pasa, y de cuándo es. */
const numero = (x, ahora) => html`<div class="tb-num${x.hay ? '' : ' tb-num-sd'}${x.viejo ? ' tb-num-viejo' : ''}" ${claveDe(x) ? html`data-explica="${claveDe(x)}"` : ''}><b${String(x.grande).length > 5 ? html` class="tb-ancho"` : ''}>${x.grande}</b>
  <span>${x.hay ? html`<em class="tb-certeza tb-c-${x.certeza}">${CERTEZA[x.certeza]}</em> ` : ''}<span class="tb-que">${x.que}</span><span class="tb-lejos">${deLejos(x)}</span> <small>${x.extra}${x.hora && !x.deSemana ? html` · ${hora(x.hora, ahora, x.boletin)}` : ''}</small></span></div>`;

/** Cuántos departamentos nombra cada número en la versión con desglose. */
const TOPES = 3;
/** Debajo de un número, los departamentos que más pesan en él; si no hay reparto, lo dice. */
function subfila(x, filas) {
  if (!filas) return '';
  const { hay, que, lugares } = desglosa(x, filas), quedan = lugares.length - TOPES;
  if (!hay) return html`<p class="tb-desglose tb-falta">Por departamento: sin dato</p>`;
  if (!lugares.length) return x.hay ? html`<p class="tb-desglose">Ningún departamento</p>` : '';
  return html`<p class="tb-desglose">${que ? html`<span>${que}:</span> ` : ''}${lugares.slice(0, TOPES).map((l) => html`<button type="button" data-lugar="${l.codigo}">${l.nombre} <b>${fmtNumber(l.valor)}</b></button> `)}${quedan > 0 ? html`<span>y ${fmtNumber(quedan)} más</span>` : ''}</p>`;
}
const conSubfila = (x, ahora, filas) => (filas ? html`<div class="tb-con-sub">${numero(x, ahora)}${subfila(x, filas)}</div>` : numero(x, ahora));

const aparte = (x) => html`<span class="${x.falta ? 'tb-falta' : ''}"><span class="tb-junto">${x.rango ? html`${chip(`r${x.rango}`, x.palabra)} ` : ''}<strong>${x.titulo}</strong></span><span class="tb-mas-texto">: ${x.texto}</span></span> `;
/** La etiqueta explica el nivel de la capa que lo dio. */
function etiqueta(t) {
  const { rango, chip: tipo, palabra } = t.nivel, peor = t.filas.find((f) => f.chip === `r${rango}`);
  return rango && CAPAS[peor?.id] ? html`<button type="button" class="tb-chip tb-${tipo}" data-explica="${peor.id}:${rango}">${palabra}<span class="visually-hidden">: qué significa</span></button>` : chip(tipo, palabra);
}

/** ``filas``: las de modelo1.js, si la persona pidió ver los departamentos de cada número. */
export const tarjeta = (t, ahora, filas = null) => html`<li class="tb-tema" data-nivel="${t.nivel.rango ?? ''}"><div class="tb-tema-cab"><h3><button type="button" data-tema="${t.id}">${t.titulo}</button></h3>${t.nivel.propio ? html`<small class="tb-propio">criterio del tablero</small>` : ''}${etiqueta(t)}</div>
  <div class="tb-nums${t.numeros.length > 2 ? ' tb-nums-3' : ''}">${t.numeros.map((x) => conSubfila(x, ahora, filas))}</div>${t.mas.length ? html`<p class="tb-tema-mas">${t.mas.map(aparte)}</p>` : ''}</li>`;

// --- El mapa y su lista ------------------------------------------------------------------------------------------------------

const elige = (id, texto, puesta, clase = '') => html`<button type="button" class="tb-capa ${clase}" data-capa="${id}" aria-pressed="${String(puesta)}">${texto}</button>`;
/** Los temas con una sola capa se eligen directo; los demás abren la primera suya, y el segundo renglón muestra todas. */
function temasDelMapa(m) {
  const actual = CAPAS[m.capa.id]?.tema;
  return html`<div class="tb-capas" role="group" aria-label="Qué muestra el mapa">${elige('coinciden', 'Dónde coinciden', m.capa.id === 'coinciden')}${elige('grave', 'Lo más grave', m.capa.id === 'grave')}${TEMAS.map((t) => elige(t.capas[0], t.corto, t.id === actual))}</div>`;
}
const casilla = (id, puesta) => html`<button type="button" class="tb-capa tb-suma" data-cuenta="${id}" aria-pressed="${String(puesta)}">${CORTO[id]}</button>`;
const SOLA = { coinciden: '', grave: 'El nivel oficial más alto entre lluvia, posible huaico y ríos.' };
function segundoRenglon(m) {
  const { id } = m.capa;
  if (id === 'coinciden') return html`<div class="tb-capas tb-sub-capas" role="group" aria-label="Qué temas se cuentan"><span>Contar:</span>${TEMAS.filter((t) => TEMAS_CON_LUGAR.includes(t.id)).map((t) => casilla(t.id, m.activos.includes(t.id)))}</div>`;
  const suyas = TEMAS.find((t) => t.id === CAPAS[id]?.tema)?.capas || [];
  if (suyas.length < 2) return html`<p class="tb-capas tb-sub-capas">${SOLA[id] ?? m.capa.unidad ?? ''}</p>`;
  return html`<div class="tb-capas tb-sub-capas" role="group" aria-label="Capas de este tema"><span>Capa:</span>${suyas.map((c) => elige(c, CAPAS[c].titulo, c === id, 'tb-chica'))}</div>`;
}

const POSICION = { temas: (x) => html`<b class="tb-cuenta tb-m-t${x.tramo}">${n(x.tramo, 'tema', 'temas')}</b>` };
const enTramo = (x) => html`<i class="tb-cuadro tb-m-t${x.tramo}"></i>`;
const nivel = (capa, x) => (x.rango === undefined ? (POSICION[capa.niveles] || enTramo)(x) : chip(`r${x.rango}`, x.rango ? PALABRA[x.rango] : 'Sin aviso'));
/** «Inundación pluvial, Movimiento en masa»: cuáles son, porque el número solo no dice qué hacer. */
const cuales = (x, yaDicho = []) => {
  if (!x.temas) return x.dice || '';
  const faltan = x.faltan.filter((t) => !yaDicho.includes(t));
  return html`${x.temas.map((t) => CORTO[t]).join(', ') || 'ninguno'}${x.rojos ? html` · <b>${x.rojos} en rojo</b>` : ''}${faltan.length ? html` <span class="tb-falta">sin dato: ${faltan.map((t) => CORTO[t]).join(', ')}</span>` : ''}`;
};
/** Los temas que no se pudieron leer en ningún departamento: se dicen una vez, y no en cada renglón. */
const enNinguno = (capa) => (capa.niveles === 'temas' ? capa.activos.filter((t) => [...capa.deptos.values()].every((v) => v.faltan.includes(t))) : []);

export const CABEN_LUGARES = 7;
const lugarDepto = (capa, dichos) => (x) => html`<li><button type="button" data-depto="${x.codigo}">${nivel(capa, x)} <strong>${x.nombre}</strong> <small>${cuales(x, dichos)}</small></button></li>`;
const lugarProvincia = (capa) => (x) => html`<li><span>${nivel(capa, x)} <strong>${x.nombre}</strong> <small>${cuales(x)}</small></span></li>`;

function listaPais(m, caben) {
  const todos = ranking(m.capa), sinLeer = enNinguno(m.capa), quedan = todos.length - caben;
  return html`<h3>${m.capa.id === 'coinciden' ? 'Lo más crítico' : 'Dónde está peor'}</h3>${todos.length ? html`<ol class="tb-lugares">${todos.slice(0, caben).map(lugarDepto(m.capa, sinLeer))}</ol>${sinLeer.length ? html`<p class="tb-falta">Sin dato en todo el país: ${sinLeer.map((t) => CORTO[t]).join(', ')}</p>` : ''}` : html`<p class="tb-vacio">${m.capa.falta ? 'Sin dato' : 'Ningún departamento con alerta'}</p>`}
    <button type="button" class="tb-link" data-lugares>${quedan > 0 ? `Ver los ${fmtNumber(todos.length)} por tema` : 'Ver todos por tema'}</button>`;
}
function listaDepto(m) {
  const suyas = provinciasDe(m.capa, m.depto), v = enLugar(m.capa, m.depto);
  return html`<h3>${DEP_NAMES[m.depto]}</h3><p class="tb-linea">${v ? cuales(v) : 'Sin dato'}</p>
    ${suyas.length ? html`<ol class="tb-lugares tb-corre" tabindex="0" aria-label="Provincias de ${DEP_NAMES[m.depto]}">${suyas.map(lugarProvincia(m.capa))}</ol>` : html`<p class="tb-nota">Esta capa solo se sabe por departamento.</p>`}
    <button type="button" class="tb-link" data-lugar="${m.depto}">Todo lo de ${DEP_NAMES[m.depto]}</button>`;
}

/** El panel del mapa. El dibujo entra aparte (mapa-vivo.js). ``leyenda``: la de mapa.js. */
export const panelMapa = (m, leyenda, ahora, caben = CABEN_LUGARES) => html`${temasDelMapa(m)}${segundoRenglon(m)}
  <div class="tb-mapa-y"><div class="tb-mapa-c"><div class="tb-mapa-caja" data-aparte="mapa"></div>
    <div class="tb-mapa-pie">${m.depto ? html`<button type="button" class="tb-btn" data-pais>← Todo el Perú</button>` : ''}${!m.depto && m.capa.finos.size ? html`<button type="button" class="tb-btn" data-corte aria-pressed="${String(m.porDepto)}">Por departamento</button>` : ''}
      <span class="tb-nota">${[m.capa.quien, m.capa.atrasada && 'dato atrasado'].filter(Boolean).join(', ')} ${m.capa.id === 'coinciden' ? html`<button type="button" class="tb-link" data-explica="coinciden">Cómo se cuenta</button>` : hora(m.capa.hora, ahora)} ${[m.capa.nota, m.falta].filter(Boolean).join(' ')}</span></div></div>
    <div class="tb-mapa-l">${m.depto ? listaDepto(m) : listaPais(m, caben)}</div></div>${leyenda}`;

/** Lo que dice el mapa plegado. */
export function tiraMapa({ capas: { coinciden } }) {
  if (coinciden.falta) return [['s/d', 'no llegó ninguna capa']];
  const peores = ranking(coinciden).filter((x) => x.tramo).slice(0, 3);
  return peores.length ? peores.map((x) => [x.nombre, x.dice, x.tramo > 2]) : [['0', 'departamentos con un tema en alerta']];
}

// --- Las ventanas --------------------------------------------------------------------------------------------------------

const GRUPOS = [['crisis', 'Ya ocurre'], ['riesgo', 'Puede agravarse'], ['calma', 'Sin novedad o sin dato']];
const cifrasDe = (f) => [f.nivelAntes, f.cifra, f.nivelAntes ? '' : f.cambio].filter(Boolean).join(' · ');
const filaDe = (f, ahora) => html`<li><button type="button" class="tb-fila" data-dimension="${f.id}">${chip(f.chip, f.palabra)}<span class="tb-fila-txt"><strong>${f.titulo}</strong> ${f.propio ? html`<small class="tb-propio">criterio del tablero</small> ` : ''}<span class="tb-linea">${f.texto}${f.falta ? `; sin dato: ${f.falta}` : ''}${f.tambien ? `; además: ${f.tambien}` : ''}</span>${cifrasDe(f) ? html`<span class="tb-linea tb-cifra">${cifrasDe(f)}</span>` : ''}</span>${hora(f.hora, ahora, f.boletin)}</button></li>`;

const PALABRAS = { propio: 'criterio del Tablero' };
/** Los departamentos de una capa, con sus provincias al abrirlos: del tema, al departamento y a la provincia. */
function deCapa(capa) {
  const con = ranking(capa);
  const provincias = (x) => provinciasDe(capa, x.codigo).filter((p) => (p.rango ?? p.tramo) > 0);
  const uno = (x) => { const suyas = provincias(x), dice = html`${nivel(capa, x)} <strong>${x.nombre}</strong> <span class="tb-linea">${cuales(x)}</span>`;
    return suyas.length ? html`<li><details><summary>${dice}</summary><ul>${suyas.map((p) => html`<li>${nivel(capa, p)} ${p.nombre}${p.dice ? html` <span class="tb-linea">${p.dice}</span>` : ''}</li>`)}</ul></details></li>` : html`<li>${dice}</li>`; };
  return html`<section class="tb-de-capa"><h3>${capa.titulo} <span class="tb-nota">${[capa.quien, PALABRAS[capa.niveles], capa.atrasada && 'dato atrasado'].filter(Boolean).join(', ')}</span></h3>
    ${capa.falta ? html`<p class="tb-falta">Sin dato: ${capa.motivo}.</p>` : con.length ? html`<ul class="tb-deptos">${con.map(uno)}</ul>` : html`<p>Ningún departamento con alerta.</p>`}</section>`;
}

/** Un tema: sus números con lo que significan, de qué se compone y dónde. */
export function detalleTema(t, capas, ahora) {
  const claves = [...new Set(t.numeros.map(claveDe).filter(Boolean))];
  return html`<div class="tb-tema tb-tema-solo"><div class="tb-nums">${t.numeros.map((x) => numero(x, ahora))}</div>${t.mas.length ? html`<p class="tb-tema-mas">${t.mas.map(aparte)}</p>` : ''}</div>
    <div class="tb-que-es">${claves.map((c) => html`<section>${cuerpoExplica(textoDe(c))}</section>`)}</div>
    ${GRUPOS.map(([id, titulo]) => { const suyas = delGrupo(t.filas, id); return suyas.length ? html`<h3>${titulo}</h3><ul class="tb-filas">${suyas.map((f) => filaDe(f, ahora))}</ul>` : ''; })}
    <h3>Dónde</h3><div class="tb-de-capas">${t.capas.map((c) => deCapa(capas[c]))}</div>`;
}

const peorCapa = (t, capas, codigo) => t.capas.map((c) => ({ capa: capas[c], v: capas[c].deptos.get(codigo) })).filter((x) => x.v)
  .sort((a, b) => (b.v.rango ?? b.v.tramo) - (a.v.rango ?? a.v.tramo))[0];
function celda(t, capas, codigo) {
  const x = peorCapa(t, capas, codigo);
  if (!x) return html`<td class="tb-sin_dato">sin dato</td>`;
  if (x.v.rango === undefined) return html`<td class="tb-m-t${x.v.tramo}">${x.capa.niveles === 'nota' ? x.v.dice : html`${x.capa.titulo} ${fmtNumber(x.v.valor, x.v.valor < 10 ? 1 : 0)}`}<span class="visually-hidden"> ${x.capa.unidad || ''}</span></td>`;
  return x.v.rango ? html`<td class="tb-r${x.v.rango}">${PALABRA[x.v.rango]}</td>` : html`<td>—</td>`;
}
/** Todos los departamentos con algún dato, en el mismo orden que «Lo más crítico»; al final, los que no tienen ninguno en alerta. */
function todosEnOrden(coinciden) {
  const con = ranking(coinciden), ya = new Set(con.map((x) => x.codigo));
  return [...con, ...[...coinciden.deptos].filter(([c]) => !ya.has(c)).map(([codigo, v]) => ({ codigo, ...v })).sort((a, b) => DEP_NAMES[a.codigo].localeCompare(DEP_NAMES[b.codigo], 'es'))];
}
/** Los departamentos por tema, los que más temas juntan primero. */
export const tablaLugares = (capas) => html`<p class="tb-nota">En color, el nivel más alto de cada tema. En azul, casos por habitantes: ${CAPAS.diarreas.unidad.toLowerCase()} y ${CAPAS.dengue.unidad.toLowerCase()}. Toque un departamento para ver sus provincias.</p>
  <table class="tb-tabla tb-cruce"><thead><tr><th scope="col">Departamento</th><th scope="col">Temas en alerta</th>${TEMAS.map((t) => html`<th scope="col">${t.titulo}</th>`)}</tr></thead>
  <tbody>${todosEnOrden(capas.coinciden).map((x) => html`<tr><th scope="row"><button type="button" class="tb-link" data-lugar="${x.codigo}">${DEP_NAMES[x.codigo]}</button></th><td><b>${x.tramo}</b></td>${TEMAS.map((t) => celda(t, capas, x.codigo))}</tr>`)}</tbody></table>`;

/** Un departamento: qué pasa en cada tema y en qué provincias. */
export function detalleLugar(codigo, capas) {
  const deTema = (t) => html`<section class="tb-de-capa"><h3>${t.titulo}</h3>${t.capas.map((c) => {
    const capa = capas[c], v = enLugar(capa, codigo), suyas = provinciasDe(capa, codigo).filter((p) => (p.rango ?? p.tramo) > 0);
    return html`<p>${v ? nivel(capa, v) : chip('sin_dato', 'Sin dato')} <strong>${capa.titulo}</strong> <span class="tb-linea">${v ? v.dice || 'Sin aviso' : capa.motivo}</span></p>${suyas.length ? html`<ul class="tb-provincias">${suyas.map((p) => html`<li>${nivel(capa, p)} ${p.nombre}</li>`)}</ul>` : ''}`;
  })}</section>`;
  const v = capas.coinciden.deptos.get(codigo);
  return html`${v ? html`<p><b>${v.dice}</b>${v.temas.length ? html`: ${v.temas.map((t) => CORTO[t]).join(', ')}` : ''}.</p>` : ''}<div class="tb-de-capas">${TEMAS.map(deTema)}</div>`;
}
