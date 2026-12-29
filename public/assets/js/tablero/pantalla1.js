// Pantalla 1, «Cómo amaneció»: los cinco temas, el mapa y lo de adentro. Solo dibuja; qué dice cada cosa lo deciden temas.js,
// capas.js y modelo1.js.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { DEP_NAMES } from '../lib/departamentos.js';
import { cambioNivel, cifra, deBoletin, deModelo, nombreDe, PALABRA } from './cifras.js';
import { n } from './capas.js';
import { ademas, cortesDeAgua, sinPeru } from './cortes.js';
import { vistaCortes } from './cortes-vista.js';
import { EN_PROVINCIA, EN_REGION, enOrden } from './existencias.js';
import { leyenda } from './leyenda.js';
import { PROVINCIA } from './lugares-peru.js';
import { leyendaMapa } from './mapa.js';
import { mirar } from './mirar.js';
import { sinMedida } from './modelo1.js';
import { DISPOSICION, paneles, quitado, SIN_INTERNO, vencidos } from './paneles.js';
import { chip, chipResultado, enlace, hora } from './piezas.js';
import { colorPropio, esEvento, ordena, temaDe } from './reciente.js';
import { panelMapa, tarjeta, tiraMapa } from './temas-vista.js';
import { sinCierres, sinVias, viasDe } from './vias.js';
import { vistaVias } from './vias-vista.js';

export const evidencias = (x, ahora) => html`<dl class="tb-evid">${x.evidencias.map((e) => html`<div><dt>${e.lado}</dt><dd>${e.texto} <span class="tb-fuente">${e.fuente}${e.hora ? html`, ${hora(e.hora, ahora)}` : ''}</span></dd></div>`)}</dl>`;

const bloque = (b, ahora) => html`<li><button type="button" class="tb-bloque${b.nada ? ' tb-bloque-nada' : ''}" data-bloque="${b.id}">
  <span class="tb-bloque-cab"><strong>${b.titulo}</strong>${b.vencidos ? chip('vencido', vencidos(b.vencidos)) : ''}${b.nada ? '' : hora(b.hora, ahora)}</span>
  <span class="tb-bloque-num"><b>${b.grande}</b> <span>${b.texto}</span></span>
  ${b.ayer && b.ayer !== 'Igual que ayer' ? html`<span class="tb-linea tb-cifra">${b.ayer}</span>` : ''}</button></li>`;

/** Lo que dice «Frente interno» plegada: todos sus bloques, también los que la persona quitó. Plegada y sin ellos, un cierre no se vería en ninguna parte. */
const tiraAdentro = (bloques) => (!bloques.length ? SIN_INTERNO : bloques.map((b) => [b.grande, `${b.titulo}${b.vencidos ? `, ${vencidos(b.vencidos)}` : ''}`, b.vencidos > 0]));

const agravante = ({ titulo, i }) => `${titulo}: ${[i.nombre, cifra(i)].filter(Boolean).join(', ')}`;
/** Lo que no es de ninguno de los cinco: el estado de El Niño, un tema que esta página no conoce y lo que viene de antes. */
const alPie = (sueltas, viejos, fuera) => html`<div class="tb-contexto">${sueltas.map((f) => html`<button type="button" class="tb-corta" data-dimension="${f.id}">${/^r[1-3]$/.test(f.chip) ? chip(f.chip, f.palabra) : ''} <strong>${f.titulo}</strong> ${f.texto}</button>`)}
  ${viejos.length ? html`<span class="tb-agravan"><strong>Agravantes</strong> <span class="tb-nota">de antes</span> <a href="#/viene" title="${viejos.map(agravante).join('. ')}">${[...new Set(viejos.map((v) => v.titulo))].join(', ')}</a></span>` : ''}${fuera ? html`<ul class="tb-filas tb-fuera">${fuera}</ul>` : ''}</div>`;

/** El doble control entre lo de afuera y lo de adentro: no ocupa la pantalla, pero está a un clic. */
function porVerificar(contraste) {
  const n = contraste && !contraste.sinInterno ? contraste.lineas.flatMap((x) => x.incluye).length : 0;
  return n ? html`<button type="button" class="tb-verificar" data-todas title="Frente externo contra frente interno">Por verificar <b>${fmtNumber(n)}</b></button>` : '';
}

/** Con los departamentos de cada número, el mapa es más angosto y su lista, más corta. */
const LUGARES_ANGOSTO = 4;

const deAdentro = (bloques, fuera, ahora) => (bloques ? html`<ul class="tb-bloques">${bloques.map((b) => bloque(b, ahora))}${quitado(fuera, 'bloques')}</ul>` : html`<p class="tb-vacio">Sin datos internos. Ingrese para verlos.</p>`);
const botonDesglose = (puesto) => html`<button type="button" class="tb-link tb-desglosa" data-desglose aria-pressed="${String(puesto)}">${puesto ? 'Quitar departamentos' : 'Ver departamentos'}</button>`;
const queMuestra = ({ numero, capa, depto }) => html`<span class="tb-nota tb-clave">${numero ? numero.que : capa.titulo}${depto ? `, ${DEP_NAMES[depto]}` : ''}</span>`;
const enElMapa = (temas, kpi) => (kpi ? temas.flatMap((t) => [...t.numeros, ...t.despues]).find((x) => x.id === kpi) : null);

export function pantalla1({ temas, sueltas = [], agravantes = [], mapa: suyo, bloques, contraste, proximo, demo, desglose = null, caben = {}, quitado: fuera = {}, disposicion = DISPOSICION }, ahora) {
  const numero = enElMapa(temas, suyo.kpi), mapa = { ...suyo, numero };
  const son = {
    afuera: { junto: botonDesglose(Boolean(desglose)), demo: { externo: demo.externo },
      cuerpo: html`<ul class="tb-temas">${temas.map((t) => tarjeta(t, ahora, desglose, mapa.kpi))}</ul>${alPie(sueltas, agravantes, quitado(fuera.temas, 'tarjetas'))}` },
    mapa: { junto: queMuestra(mapa), demo: { externo: demo.externo }, resumen: () => tiraMapa(mapa),
      cuerpo: panelMapa(mapa, leyendaMapa(mapa.capa, numero), ahora, desglose ? LUGARES_ANGOSTO : caben.lugares) },
    adentro: {
      junto: '', demo: { interno: demo.interno }, resumen: () => tiraAdentro([...(bloques || []), ...(fuera.bloques?.fuera || [])]),
      cuerpo: deAdentro(bloques, fuera.bloques, ahora),
    },
  };
  return html`<div class="tb-p1${desglose ? ' tb-con-desglose' : ''}">${paneles(son, disposicion, 'amanecio')}
    <div class="tb-abajo"><a class="tb-banda" href="#/viene"><strong>Lo próximo</strong><span>${proximo ? `${proximo.texto} (modelo)` : 'Sin proyección de lluvia vigente'}</span><span aria-hidden="true">Ver lo que viene →</span></a>${porVerificar(contraste)}</div>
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

const ACUERDO = { luz: 'todo corte imprevisto aún sin retorno que afecta a 50 000 usuarios o más, o que pasa de 8 horas y cuyo retorno previsto no ha llegado; en naranja, los demás. Con un retorno anunciado que no ha llegado, el color sigue aunque pasen las 24 horas; sin hora de retorno, dura 24. No prueba que siga cortado: la empresa pudo no anotar el retorno', agua: 'todo corte de más de 8 horas seguidas, y todo imprevisto del que no se sepan las horas', transporte: 'toda vía nacional cerrada. En naranja, si se pasa por un carril, por horas o por un puente dañado; en amarillo, las demás restringidas', combustible: 'toda emergencia de suministro que declaró el MINEM. No quiere decir que ya no haya: el suministro está en riesgo y se prioriza a los hogares' };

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
  return html`${vistaVias({ ...vias, notas: fila.notas }, ahora, vista)}${comun({ ...fila, lista, antiguos: sinVias(antes) }, ahora, true)}`;
}

/** Cada corte de luz ya se lista con su lugar: las cuentas por departamento lo repetirían. Quedan si la lista no llegó. */
function detalleLuz(fila, ahora) {
  const uno = (i) => /^luz-(sin-retorno|otro)$/.test(i.familia), cuentas = (i) => /^luz-(cortes|abiertos)$/.test(i.familia);
  const copia = fila.lista.find((i) => cuentas(i) && i.estado === 'atrasado')?.motivo;
  return html`${copia ? html`<p class="tb-nota"><strong>${copia}.</strong> Pueden faltar los cortes de después.</p>` : ''}${comun(fila.lista.some(uno) ? { ...fila, lista: fila.lista.filter((i) => !cuentas(i)) } : { ...fila, lista: sinPeru(fila.lista) }, ahora)}`;
}

const conLeyenda = (fila, ahora) => html`${leyenda(fila.id)}${comun(fila, ahora)}`;
/** Las lagunas en verde van plegadas, pero cuántas se leyeron y cuáles faltan se ve siempre. */
function detalleLagunas(fila, ahora) {
  const suyas = fila.lista.filter((i) => i.familia === 'laguna'), leidas = suyas.filter((i) => i.estado === 'vigente').length; // si nunca respondió, hay una sola fila, de la fuente
  return html`<p class="tb-nota"><strong>${leidas ? `${fmtNumber(leidas)} de ${n(suyas.length, 'laguna leída', 'lagunas leídas')}` : 'No se leyó ninguna laguna'}.</strong> El color es el del INAIGEM. Un nivel crítico no es un desborde, y el Tablero no reemplaza a su alerta.</p>${comun(fila, ahora)}`;
}

const filaExistencia = (nombre) => (x) => html`<tr><th scope="row">${nombre(x.codigo)}</th><td>${x.dice}</td></tr>`;
const tablaExistencias = (titulo, { son }, nombre, calma) => html`<details class="tb-resto"><summary>${titulo}</summary><table class="tb-tabla"><tbody>${son.map(filaExistencia(nombre))}</tbody></table><p class="tb-nota">${calma}</p></details>`;
/** Dónde falta medicina: las notas de la Contraloría, que son de unos pocos sitios, y la foto mensual de DIGEMID, que es de casi todos. */
function detalleMedicinas(fila, ahora) {
  const { departamentos, provincias } = enOrden();
  return html`${comun(fila, ahora)}<h3>Existencias, según DIGEMID</h3><p class="tb-nota">Es una foto de cada mes, no de hoy, y no se actualiza sola. Son establecimientos del MINSA y de las regiones; EsSalud no está. Los dos meses se miden distinto y no se comparan.</p>
    ${tablaExistencias(`Por departamento, ${EN_REGION}: establecimientos con 80 % o menos de sus medicamentos esenciales`, departamentos, (c) => DEP_NAMES[c], `Sin ningún establecimiento en 80 % o menos: ${departamentos.cero.map((x) => DEP_NAMES[x.codigo]).join(', ') || 'ninguno'}.`)}
    ${tablaExistencias(`Por provincia, ${EN_PROVINCIA}: establecimientos con 60 % o menos de sus productos (${n(provincias.son.length, 'provincia', 'provincias')})`, provincias, (c) => `${PROVINCIA[c]} (${DEP_NAMES[c.slice(0, 2)]})`, `En ${n(provincias.cero.length, 'provincia', 'provincias')} más, ningún establecimiento está en 60 % o menos.`)}`;
}

const PROPIOS = { agua: detalleAgua, transporte: detalleVias, quebradas: conLeyenda, lagunas: detalleLagunas, luz: detalleLuz, medicinas: detalleMedicinas };
/** De una dimensión a sus lugares, su fuente y su enlace. ``vista``: la pestaña abierta y los límites del mapa. */
export const detalleDimension = (fila, ahora, vista) => (PROPIOS[fila.id] ? PROPIOS[fila.id](fila, ahora, vista) : comun(fila, ahora));

/** Un lugar en cero o sin aviso: no pide nada, y su fila tapa a los que sí. Lo que falta, el total del país y lo escrito a mano se
 * ven siempre; un cambio de 0 % no es un cero. Tampoco un corte de luz sin color: ya tiene su retorno anotado, era programado o es de hace más de un día. */
const enCalma = (i) => i.familia === 'luz-otro' || i.estado === 'vigente' && i.ambito.nivel !== 'nacional' && i.clase !== 'manual' && !colorPropio(i)
  && (i.rango === 0 || (i.rango === null && i.valor === 0 && !i.unidad.includes('%')));
const CALMA = { agua: 'sin cortes ni alertas', transporte: 'sin vías cerradas ni alertas' };

const pliegue = (dice, lista, ahora) => html`<details class="tb-resto tb-calma"><summary>${dice}</summary>${tablaLugares(ordena(lista, enElDia), ahora)}</details>`;

/** «3 en verde: 1 con su nivel y 2 sin nivel publicado». */
const enVerde = (l) => { const sin = l.filter(sinMedida).length; return `${fmtNumber(l.length)} en verde: ${[l.length - sin && `${fmtNumber(l.length - sin)} con su nivel`, sin && `${fmtNumber(sin)} sin nivel publicado`].filter(Boolean).join(' y ')}`; };

/** Los que están en calma, plegados en una línea que dice cuántos son. */
function calmados(id, lista, visibles, ahora) {
  if (!lista.length) return '';
  const cortes = new Set(lista.map((i) => i.id.replace(/-\d+$/, ''))).size; // uno va una vez por departamento
  if (id === 'luz') return pliegue(`${fmtNumber(cortes)} ${cortes === 1 ? 'corte' : 'cortes'} con retorno anotado, programados o de hace más de un día`, lista, ahora);
  if (id === 'lagunas') return pliegue(enVerde(lista), lista, ahora);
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
