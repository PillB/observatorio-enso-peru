// Pantalla 1, «Cómo amaneció»: afuera, no cuadra, adentro. Solo dibuja; qué dice cada fila lo decide modelo1.js.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { DEP_NAMES } from '../lib/departamentos.js';
import { cambioNivel, cifra, deBoletin, deModelo, nombreDe, PALABRA } from './cifras.js';
import { ademas, cortesDeAgua, sinPeru } from './cortes.js';
import { vistaCortes } from './cortes-vista.js';
import { masDatos } from './masdatos.js';
import { leyenda } from './leyenda.js';
import { mirar } from './mirar.js';
import { delGrupo, enumera } from './modelo1.js';
import { DISPOSICION, FILAS_AFUERA, paneles, quitado, SIN_INTERNO, vencidos } from './paneles.js';
import { chip, chipResultado, enlace, hora } from './piezas.js';
import { colorPropio, esEvento, ordena, temaDe } from './reciente.js';
import { sinCierres, sinVias, viasDe } from './vias.js';
import { vistaVias } from './vias-vista.js';

/** Cuántas líneas de «No cuadra» caben sin desplazarse; las demás se abren. */
export const CABEN = 4;

const une = (...partes) => partes.filter(Boolean).join(' · ');

/** Con ancho de sobra, la fila trae lo que sin él pide abrir su detalle. */
function mas(f, ahora) {
  const { niveles, hechos, fuente } = masDatos(f, ahora);
  // Quién y de cuándo, junto a su cifra y solo si no es lo de la fila.
  const suya = (x) => (x.quien || x.hora ? html` <span class="tb-fuente">(${x.quien}${x.quien && x.hora ? ', ' : ''}${x.hora ? hora(x.hora, ahora, x.boletin) : ''})</span>` : '');
  return html`<span class="${niveles.length || hechos.length ? 'tb-mas' : 'tb-mas tb-solo'}">${niveles.map((n) => html`<span>${chip(`r${n.rango}`, PALABRA[n.rango])} ${n.donde}${suya(n)}</span> `)}${hechos.map((h) => html`<span><span class="tb-que">${h.que}:</span> ${h.dice}${suya(h)}</span> `)}<span class="tb-fuente">${fuente}</span></span>`;
}

const filaAfuera = (f, ahora, holgada) => html`<li><button type="button" class="tb-fila" data-dimension="${f.id}">
  ${chip(f.chip, f.palabra)}
  <span class="tb-fila-txt"><strong>${f.titulo}</strong> ${f.propio ? html`<small class="tb-propio">criterio del tablero</small> ` : ''}<span class="tb-linea">${deModelo(f.texto, f.modelo)}${f.falta ? `; sin dato: ${f.falta}` : ''}${f.tambien ? `; además: ${f.tambien}` : ''}</span>
  ${f.nivelAntes || f.cifra || f.cambio ? html`<span class="tb-linea tb-cifra">${une(f.nivelAntes, f.cifra, f.nivelAntes ? '' : f.cambio)}</span>` : ''}</span>${holgada ? mas(f, ahora) : ''}
  ${hora(f.hora, ahora, f.boletin)}</button></li>`;

const GRUPOS = [['crisis', 'Crisis activa', 'ya ocurre'], ['riesgo', 'En riesgo', 'puede agravarse']];

/** Una fila en una línea. Si su nivel dejó de llegar, dice cuál era: «Atrasado» solo parecería que ya pasó. Un color dice de quién es,
 * y una lectura a medias, qué le falta: sin eso parecería un aviso oficial y completo. */
const deQuienEs = (f) => (f.propio ? html` <small class="tb-propio">criterio del tablero</small>` : f.modelo ? ' (modelo)' : '');
const corta = (f) => html`<li><button type="button" class="tb-corta" data-dimension="${f.id}" title="${f.texto}">${chip(f.chip, f.palabra)} <strong>${f.titulo}</strong>${deQuienEs(f)}${f.estaba ? ` · ${f.texto}` : ''}${f.falta ? `; sin dato: ${f.falta}` : ''}</button></li>`;
const agravante = ({ titulo, i }) => `${titulo}: ${[i.nombre, cifra(i)].filter(Boolean).join(', ')}`;

/** «Afuera» en tres partes: lo que ya ocurre, lo que puede agravarse y lo que viene de antes. En cada una, lo más grave
 * primero y, a igual gravedad, lo más reciente. */
function partes(filas, viejos, ahora, { holgada, temas, completas = FILAS_AFUERA }) {
  let quedan = completas;
  const resto = [];
  const cuerpo = GRUPOS.map(([id, titulo, nota]) => {
    const suyas = delGrupo(filas, id, temas), caben = suyas.slice(0, quedan);
    quedan -= caben.length;
    resto.push(...suyas.slice(caben.length));
    return html`<h3 class="tb-grupo tb-g-${id}">${titulo} <span class="tb-nota">${nota}</span></h3>
      ${suyas.length ? '' : html`<p class="tb-nota">Nada en lo que se pudo leer.</p>`}
      ${caben.length ? html`<ul class="tb-filas" data-grupo-afuera="${id}" data-filas="${caben.length}">${caben.map((f) => filaAfuera(f, ahora, holgada))}</ul>` : ''}`;
  });
  resto.push(...delGrupo(filas, 'calma', temas));
  return html`${cuerpo}
    ${resto.length ? html`<h3 class="tb-grupo">Además <span class="tb-nota">lo que no entra arriba, sin novedad o sin dato</span></h3><ul class="tb-cortas">${resto.map(corta)}</ul>` : ''}
    ${viejos.length ? html`<p class="tb-agravan"><strong>Agravantes</strong> <span class="tb-nota">de antes</span> <a href="#/viene" title="${viejos.map(agravante).join('. ')}">${[...new Set(viejos.map((v) => v.titulo))].join(', ')}</a></p>` : ''}`;
}

export const evidencias = (x, ahora) => html`<dl class="tb-evid">${x.evidencias.map((e) => html`<div><dt>${e.lado}</dt><dd>${e.texto} <span class="tb-fuente">${e.fuente}${e.hora ? html`, ${hora(e.hora, ahora)}` : ''}</span></dd></div>`)}</dl>`;

const nombre = (x) => (x.incluye.length > 1 ? `${x.titulo} en ${x.zona}` : x.titulo);

const tarjeta = (x, k, ahora) => html`<li class="tb-tarjeta tb-t-${x.resultado}"><h3>${chipResultado(x.resultado)} <span>${nombre(x)}</span></h3>
  ${evidencias(x, ahora)}
  <p class="tb-accion"><span>${x.accion}</span>${x.incluye.length > 1 ? html` <button type="button" class="tb-link" data-grupo="${k}">Ver los ${x.incluye.length}</button>` : ''}</p></li>`;

function centro(c, ahora) {
  if (c.sinInterno) return html`<p class="tb-vacio">Sin datos internos no hay con qué comparar. Lo de afuera sigue siendo válido con su hora.</p>`;
  const { caben = CABEN } = c, todas = c.lineas.length > caben ? c.lineas.flatMap((x) => x.incluye).length : 0;
  return html`<ol class="tb-tarjetas">${c.lineas.slice(0, caben).map((x, k) => tarjeta(x, k, ahora))}</ol>
    ${c.lineas.length ? '' : html`<p class="tb-vacio">Nada se contradice en lo que se pudo comparar.</p>`}
    <p class="tb-pie">${todas ? html`<button type="button" class="tb-link" data-todas>Ver todo (${todas})</button> · ` : ''}${fmtNumber(c.cuadran)} ${c.cuadran === 1 ? 'comparación cuadra' : 'comparaciones cuadran'}${c.faltan ? `, ${fmtNumber(c.faltan)} sin dato para comparar` : ''}</p>`;
}

const bloque = (b, ahora) => html`<li><button type="button" class="tb-bloque" data-bloque="${b.id}">
  <span class="tb-bloque-cab"><strong>${b.titulo}</strong>${b.vencidos ? chip('vencido', vencidos(b.vencidos)) : ''}${hora(b.hora, ahora)}</span>
  <span class="tb-bloque-num"><b>${b.grande}</b> <span>${b.texto}</span></span>
  ${b.ayer ? html`<span class="tb-linea tb-cifra">${b.ayer}</span>` : ''}
  ${b.extra ? html`<span class="tb-linea">${b.extra}</span>` : ''}</button></li>`;

/** Lo que queda de «No cuadra» plegada: cuántos casos y de quién son. */
function tiraCentro(c) {
  if (c.sinInterno) return SIN_INTERNO;
  const quienes = [...new Set(c.lineas.filter((x) => x.resultado === 'no_cuadra').map((x) => (x.incluye.length > 1 ? x.zona : x.titulo)))];
  if (!c.noCuadran && !c.cuadran) return [['s/d', c.faltan ? `${fmtNumber(c.faltan)} sin dato para comparar` : 'nada que comparar', true]]; // «0 no cuadran» diría que todo cuadra
  return [
    [fmtNumber(c.noCuadran), c.noCuadran === 1 ? 'no cuadra' : 'no cuadran', c.noCuadran > 0], ...(quienes.length ? [[enumera(quienes, CABEN), 'por verificar']] : []),
    [fmtNumber(c.faltan), 'sin dato para comparar'], [fmtNumber(c.cuadran), c.cuadran === 1 ? 'cuadra' : 'cuadran'],
  ];
}
/** Y de «Adentro»: todos sus bloques, también los que la persona quitó. Plegada y sin ellos, un cierre no se vería en ninguna parte. */
const tiraAdentro = (bloques) => (!bloques.length ? SIN_INTERNO : bloques.map((b) => [b.grande, `${b.titulo}${b.vencidos ? `, ${vencidos(b.vencidos)}` : ''}`, b.vencidos > 0]));

const pie = (l) => (l.length ? html`<ul class="tb-filas tb-fuera">${l}</ul>` : '');

export function pantalla1({ filas, otros, agravantes = [], contraste, bloques, proximo, demo, quitado: fuera = {}, disposicion = DISPOSICION }, ahora) {
  const son = {
    afuera: {
      junto: html`<span class="tb-nota">Lo que dicen las instituciones</span>`, demo: { externo: demo.externo },
      cuerpo: html`${partes(filas, agravantes, ahora, disposicion)}${pie([otros && html`<li class="tb-otros">${otros}</li>`, quitado(fuera.temas, 'temas')].filter(Boolean))}`,
    },
    nocuadra: { junto: html`<span class="tb-nota">Lo que hay que verificar</span>`, demo: { externo: demo.externo, interno: demo.interno }, cuerpo: centro(contraste, ahora), resumen: () => tiraCentro(contraste) },
    adentro: {
      junto: html`<span class="tb-nota">Lo propio, por área</span>`, demo: { interno: demo.interno }, resumen: () => tiraAdentro([...(bloques || []), ...(fuera.bloques?.fuera || [])]),
      cuerpo: bloques ? html`<ul class="tb-bloques">${bloques.map((b) => bloque(b, ahora))}${quitado(fuera.bloques, 'bloques')}</ul>` : html`<p class="tb-vacio">Sin datos internos. Ingrese para verlos.</p>`,
    },
  };
  return html`<div class="tb-p1${disposicion.holgada ? ' tb-holgada' : ''}">${paneles(son, disposicion, 'amanecio')}
    <a class="tb-banda" href="#/viene"><strong>Lo próximo</strong><span>${proximo ? `${proximo.texto} (modelo)` : 'Sin proyección de lluvia vigente'}</span><span aria-hidden="true">Ver lo que viene →</span></a>
  </div>`;
}

// --- Detalle ------------------------------------------------------------------------------------------------------

const ESTADO = { atrasado: 'Atrasado', sin_dato: 'Sin dato' };

/** Lambayeque es un departamento y una provincia: la fila dice cuál. */
const CLASE = { provincia: 'provincia', distrito: 'distrito' };

const HECHO = { protesta: 'Protesta', 'corte-programado': 'Programado', 'corte-desague': 'Desagüe', 'medicina-falta': 'Faltante', 'luz-otro': 'Sin nivel' };

function etiqueta(i) {
  if (i.estado !== 'vigente') return chip(i.estado, ESTADO[i.estado]);
  if (colorPropio(i)) return chip(`r${colorPropio(i)}`, PALABRA[colorPropio(i)]);
  return i.rango === null ? chip('conteo', HECHO[i.familia] || 'Conteo') : chip(`r${i.rango}`, PALABRA[i.rango]);
}

/** «Talara (Piura)»: un distrito o una provincia siempre va con su departamento. */
function conDepartamento({ nombre, nivel, codigo }) {
  const depto = CLASE[nivel] && DEP_NAMES[codigo.slice(0, 2)];
  return depto && !nombre.endsWith(')') ? `${nombre} (${depto})` : nombre;
}

function lugar(i, ahora) {
  const nivel = etiqueta(i);
  const nivelDicho = i.nivel ? `${i.estado === 'atrasado' ? 'Lo último: ' : ''}${i.nivel.texto}` : '';
  const texto = [nivelDicho, cambioNivel([i], ahora).texto, cifra(i), i.motivo].filter(Boolean).join('. ');
  return html`<tr data-id="${i.id}"><td>${nivel}</td><th scope="row">${conDepartamento(i.ambito)}${CLASE[i.ambito.nivel] ? html` <span class="tb-fuente">${CLASE[i.ambito.nivel]}</span>` : ''}</th><td>${deModelo(nombreDe(i), i.clase === 'modelo')}. ${texto}</td><td>${esEvento(i) ? html`<span class="visually-hidden">Desde </span>` : ''}${hora(i.datosHasta, ahora, deBoletin(i) && !esEvento(i) && i.familia !== 'medicinas')}</td><td>${enlace(i.enlace, i.institucion) || i.institucion}</td></tr>`;
}

/** Cuántas filas se ven de entrada: un aviso de lluvia nacional trae más de setecientos lugares. */
const PRIMERAS = 40;
const FINURA = ['nacional', 'departamento', 'provincia'];
const finura = (i) => (FINURA.includes(i.ambito.nivel) ? FINURA.indexOf(i.ambito.nivel) : FINURA.length);

/** Primero los niveles, del más alto al más bajo; después los totales del país, aunque falten: plegado entre cien lugares,
 * un boletín que no llegó no se vería. Al final los demás lugares sin nivel, los atrasados y los que no tienen dato. */
const peso = (i) => {
  if (i.estado === 'vigente' && i.rango !== null) return 10 + i.rango;
  if (i.ambito.nivel === 'nacional') return 9;
  if (i.estado === 'atrasado') return i.rango >= 2 ? 9.1 + i.rango / 10 : 1; // lo último que se supo de ahí era naranja o rojo
  return i.estado === 'vigente' ? 8 : 0;
};

const tablaLugares = (lista, ahora) => html`<table class="tb-tabla"><thead><tr><th scope="col">Nivel</th><th scope="col">Lugar</th><th scope="col">Qué dice</th><th scope="col">Hora</th><th scope="col">Fuente</th></tr></thead><tbody>${lista.map((i) => lugar(i, ahora))}</tbody></table>`;

/** Qué hay en lo plegado, por nivel: «20 en rojo, 5 sin dato». Sin esto, un rojo escondido se lee como «lo demás no importa». */
function plegado(resto) {
  const palabra = (i) => (i.estado === 'sin_dato' ? 'sin dato' : i.estado === 'atrasado' ? 'atrasados' : i.rango === null && !colorPropio(i) ? 'sin nivel' : i.rango === 0 ? 'sin peligro' : `en ${PALABRA[i.rango ?? colorPropio(i)].toLowerCase()}`);
  const cuenta = new Map();
  for (const p of resto.map(palabra)) cuenta.set(p, (cuenta.get(p) || 0) + 1);
  const estaban = resto.filter((i) => i.estado === 'atrasado' && i.rango === 3).length;
  const nota = (p) => (p === 'atrasados' && estaban ? ` (${fmtNumber(estaban)} ${estaban === 1 ? 'estaba' : 'estaban'} en rojo)` : '');
  return [...cuenta].map(([p, n]) => `${fmtNumber(n)} ${p}${nota(p)}`).join(', ');
}

const SEMANA = html`<p class="tb-nota">«SE 49» es la semana epidemiológica 49 del año, de domingo a sábado: así cuentan los casos el CDC y la OMS. «Corte» es hasta dónde llega la edición.</p>`;

/** Dentro de un mismo día: el nivel más alto, el lugar más amplio, la cifra mayor. */
const enElDia = (a, b) => peso(b) - peso(a) || finura(a) - finura(b) || (a.rango === null && b.rango === null ? (b.valor ?? 0) - (a.valor ?? 0) : 0) || a.ambito.nombre.localeCompare(b.ambito.nombre, 'es');

const ACUERDO = { luz: 'todo corte imprevisto aún sin retorno que afecta a 50 000 usuarios o más, o que pasa de 8 horas y cuyo retorno previsto no ha llegado; en naranja, los demás. Sin hora de retorno, el color dura 24 horas. No prueba que siga cortado: la empresa pudo no anotar el retorno', agua: 'todo corte de más de 8 horas seguidas, y todo imprevisto del que no se sepan las horas', transporte: 'toda vía nacional cerrada. En naranja, si se pasa por un carril, por horas o por un puente dañado; en amarillo, las demás restringidas', combustible: 'toda emergencia de suministro que declaró el MINEM. No quiere decir que ya no haya: el suministro está en riesgo y se prioriza a los hogares' };

/** «Agua» se lee por corte y no por departamento. Si hoy no se puede, la tabla común. */
function detalleAgua(fila, ahora, vista) {
  const cortes = cortesDeAgua(fila.lista, ahora), otros = (cortes ? ademas : sinPeru)(fila.lista);
  if (!cortes) return comun({ ...fila, lista: otros }, ahora);
  return html`${vistaCortes(cortes, ahora, vista)}${comun({ ...fila, lista: otros }, ahora, true)}`;
}

/** «Transporte» se lee por ruta. Una vía limitada hace meses es un agravante en «Lo que viene», pero hoy sigue limitada: aquí va. */
function detalleVias(fila, ahora, vista) {
  const antes = fila.antiguos || [], vias = viasDe([...fila.lista, ...antes], ahora);
  if (!vias) return comun({ ...fila, lista: sinPeru(fila.lista) }, ahora);
  const lista = sinPeru([...sinVias(fila.lista), ...sinCierres(fila.lista)]);
  return html`${vistaVias(vias, ahora, vista)}${comun({ ...fila, lista, antiguos: sinVias(antes) }, ahora, true)}`;
}

/** Cada corte de luz ya se lista con su lugar: las cuentas por departamento lo repetirían. Quedan si la lista no llegó. */
function detalleLuz(fila, ahora) {
  const uno = (i) => /^luz-(sin-retorno|otro)$/.test(i.familia), cuentas = (i) => /^luz-(cortes|abiertos)$/.test(i.familia);
  return comun(fila.lista.some(uno) ? { ...fila, lista: fila.lista.filter((i) => !cuentas(i)) } : { ...fila, lista: sinPeru(fila.lista) }, ahora);
}

const conLeyenda = (fila, ahora) => html`${leyenda(fila.id)}${comun(fila, ahora)}`;
const PROPIOS = { agua: detalleAgua, transporte: detalleVias, quebradas: conLeyenda, luz: detalleLuz };
/** De una dimensión a sus lugares, su fuente y su enlace. ``vista``: la pestaña abierta y los límites del mapa. */
export const detalleDimension = (fila, ahora, vista) => (PROPIOS[fila.id] ? PROPIOS[fila.id](fila, ahora, vista) : comun(fila, ahora));

/** Un lugar en cero o sin aviso: no pide nada, y su fila tapa a los que sí. Lo que falta, el total del país y lo escrito a mano se
 * ven siempre; un cambio de 0 % no es un cero. Tampoco un corte de luz sin color: ya tiene su retorno anotado, era programado o es de hace más de un día. */
const enCalma = (i) => i.familia === 'luz-otro' || i.estado === 'vigente' && i.ambito.nivel !== 'nacional' && i.clase !== 'manual' && !colorPropio(i)
  && (i.rango === 0 || (i.rango === null && i.valor === 0 && !i.unidad.includes('%')));
const CALMA = { agua: 'sin cortes ni alertas', transporte: 'sin vías cerradas ni alertas' };

const pliegue = (dice, lista, ahora) => html`<details class="tb-resto tb-calma"><summary>${dice}</summary>${tablaLugares(ordena(lista, enElDia), ahora)}</details>`;

/** Los que están en calma, plegados en una línea que dice cuántos son. */
function calmados(id, lista, visibles, ahora) {
  if (!lista.length) return '';
  const cortes = new Set(lista.map((i) => i.id.replace(/-\d+$/, ''))).size; // uno va una vez por departamento
  if (id === 'luz') return pliegue(`${fmtNumber(cortes)} ${cortes === 1 ? 'corte' : 'cortes'} con retorno anotado, programados o de hace más de un día`, lista, ahora);
  const arriba = new Set(visibles.map((i) => i.ambito.codigo)), n = new Set(lista.map((i) => i.ambito.codigo).filter((c) => !arriba.has(c))).size;
  const dice = n ? `${fmtNumber(n)} ${n === 1 ? 'lugar' : 'lugares'} ${CALMA[id] || 'sin alertas ni casos'}` : `${fmtNumber(lista.length)} ${lista.length === 1 ? 'dato' : 'datos'} en cero o sin aviso`;
  return pliegue(dice, lista, ahora);
}

/** La tabla de un tema. ``debajo``: va después de una vista propia, y entonces solo agrega lo que esa vista no dice. */
function comun(fila, ahora, debajo = false) {
  const todos = [...fila.lista, ...(fila.antiguos || [])], calma = todos.filter(enCalma), visibles = todos.filter((i) => !enCalma(i));
  const suyos = (l = []) => l.filter((i) => !enCalma(i));
  if (!todos.length && !debajo) return html`<p>${fila.texto}. Se puede registrar a mano en la consola de carga.</p>${mirar(fila.id)}`;
  return html`${debajo && visibles.length ? html`<h3>Además</h3>` : ''}${visibles.length ? lugares({ ...fila, lista: suyos(fila.lista), antiguos: suyos(fila.antiguos) }, ahora) : ''}
    ${visibles.length || debajo ? '' : html`<p>Ningún lugar con alertas ni casos.</p>`}${calmados(fila.id, calma, visibles, ahora)}${mirar(fila.id)}`;
}

function lugares(fila, ahora) {
  const { antiguos } = fila, lista = ordena(fila.lista, enElDia), ausente = (i) => i.estado === 'sin_dato' && i.ambito.nivel === 'nacional';
  const faltan = lista.filter(ausente), hay = lista.filter((i) => !ausente(i)), resto = hay.slice(PRIMERAS);
  return html`${lista.some((i) => /\bSE \d/.test(i.nombre)) ? SEMANA : ''}${lista.some(colorPropio) ? html`<p class="tb-nota">Color puesto por acuerdo del equipo, no por un nivel oficial. En rojo, ${ACUERDO[fila.id] || ACUERDO[temaDe(lista.find(colorPropio))]}.</p>` : ''}
    ${lista.length ? tablaLugares([...hay.slice(0, PRIMERAS), ...faltan], ahora) : html`<p>Sin dato nuevo.</p>`}
    ${resto.length ? html`<details class="tb-resto"><summary>Ver ${resto.length === 1 ? 'un lugar más' : `los otros ${fmtNumber(resto.length)} lugares`}: ${plegado(resto)}</summary>${tablaLugares(resto, ahora)}</details>` : ''}
    ${antiguos.length ? html`<h3>Agravantes: información anterior</h3>${tablaLugares(ordena(antiguos, enElDia), ahora)}` : ''}`;
}

export const detalleGrupo = (lista, ahora) => html`<ol class="tb-tarjetas tb-suelta">${lista.map((x) => html`<li class="tb-tarjeta tb-t-${x.resultado}"><h3>${chipResultado(x.resultado)} <span>${x.titulo}</span></h3>${evidencias(x, ahora)}<p class="tb-accion">${x.accion}</p></li>`)}</ol>`;
