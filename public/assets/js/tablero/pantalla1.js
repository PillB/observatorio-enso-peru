// Pantalla 1, «Cómo amaneció»: afuera, no cuadra, adentro. Solo dibuja; qué dice cada fila lo decide modelo1.js.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { DEP_NAMES } from '../lib/departamentos.js';
import { PALABRA, cifra, delGrupo } from './modelo1.js';
import { mirar } from './mirar.js';
import { colorPropio, esEvento, ordena } from './reciente.js';
import { chip, chipResultado, enlace, hora } from './piezas.js';
import { temaOculto, temaProtegido } from './preferencias.js';

/** Cuántas líneas de «No cuadra» caben sin desplazarse; las demás se abren. */
export const CABEN = 4;

const une = (...partes) => partes.filter(Boolean).join(' · ');

const filaAfuera = (f, ahora, oculto) => html`<li class="${oculto ? 'tb-tema-oculto' : ''}"><button type="button" class="tb-fila" data-dimension="${f.id}">
  ${chip(f.chip, f.palabra)}
  <span class="tb-fila-txt"><strong>${f.titulo}</strong> <span class="tb-linea">${f.texto}${f.modelo && !f.texto.includes('modelo') ? ' (modelo)' : ''}${f.falta ? `; sin dato: ${f.falta}` : ''}${f.tambien ? `; además: ${f.tambien}` : ''}</span>
  ${f.cifra || f.cambio ? html`<span class="tb-linea tb-cifra">${une(f.cifra, f.cambio)}</span>` : ''}</span>
  ${hora(f.hora, ahora)}</button></li>`;

/** Cuántas filas se leen completas sin desplazarse; las menos graves van en una línea, con su nivel y su nombre. */
export const FILAS_AFUERA = 9;
const GRUPOS = [['crisis', 'Crisis activa', 'ya ocurre'], ['riesgo', 'En riesgo', 'puede agravarse']];

/** Una fila en una línea. Si su nivel dejó de llegar, dice cuál era: «Atrasado» solo parecería que ya pasó. */
const corta = (f, oculto) => html`<li class="${oculto ? 'tb-tema-oculto' : ''}"><button type="button" class="tb-corta" data-dimension="${f.id}" title="${f.texto}">${chip(f.chip, f.palabra)} <strong>${f.titulo}</strong>${f.estaba ? ` · ${f.texto}` : ''}</button></li>`;
const agravante = ({ titulo, i }) => `${titulo}: ${[i.nombre, cifra(i)].filter(Boolean).join(', ')}`;

// El grupo existe aunque ninguna de sus filas completas se vea. Distinguir selección, desborde y falta de datos.
const visibles = (filas, oculta) => filas.filter((f) => !oculta(f)).length;
const cuentaTemas = (n, singular, plural) => `${n} ${n === 1 ? 'tema ' + singular : 'temas ' + plural}`;

function resumenGrupo(id, filas, caben, oculta) {
  const total = visibles(filas, oculta), completos = visibles(caben, oculta);
  if (!filas.length || completos) return '';
  const mensajes = [];
  if (filas.length > total) mensajes.push(cuentaTemas(filas.length - total, 'oculto', 'ocultos') + ' por preferencia');
  if (total) mensajes.push(cuentaTemas(total, 'visible', 'visibles') + ' en «Además»');
  return html`<p class="tb-nota tb-grupo-resumen" data-resumen-grupo="${id}">${mensajes.join(' · ')}</p>`;
}

/** «Afuera» en tres partes: lo que ya ocurre, lo que puede agravarse y lo que viene de antes. En cada una, lo más grave
 * primero y, a igual gravedad, lo más reciente. */
function partes(filas, viejos, ahora, oculta) {
  let quedan = FILAS_AFUERA;
  const resto = [];
  const cuerpo = GRUPOS.map(([id, titulo, nota]) => {
    const suyas = delGrupo(filas, id), caben = suyas.slice(0, quedan);
    quedan -= caben.length;
    resto.push(...suyas.slice(caben.length));
    return html`<h3 class="tb-grupo tb-g-${id}">${titulo} <span class="tb-nota">${nota}</span></h3>
      ${suyas.length ? resumenGrupo(id, suyas, caben, oculta) : html`<p class="tb-nota">Nada en lo que se pudo leer.</p>`}
      ${suyas.length && !caben.length ? html`<p class="tb-nota tb-grupo-papel">${cuentaTemas(suyas.length, 'en «Además»', 'en «Además»')}</p>` : ''}
      ${caben.length ? html`<ul class="tb-filas" data-grupo-afuera="${id}" data-filas="${caben.length}" data-visibles="${visibles(caben, oculta)}">${caben.map((f) => filaAfuera(f, ahora, oculta(f)))}</ul>` : ''}`;
  });
  resto.push(...delGrupo(filas, 'calma'));
  // Si aparece un grupo nuevo, no queda fuera de la vista ni de la impresión.
  resto.push(...filas.filter((f) => !['crisis', 'riesgo', 'calma'].includes(f.grupo)));
  return html`${cuerpo}
    ${resto.length ? html`<h3 class="tb-grupo">Además <span class="tb-nota">lo que no entra arriba, sin novedad o sin dato</span></h3>${resumenGrupo('ademas', resto, resto, oculta)}<ul class="tb-cortas" data-visibles="${visibles(resto, oculta)}">${resto.map((f) => corta(f, oculta(f)))}</ul>` : ''}
    ${viejos.length ? html`<p class="tb-agravan"><strong>Agravantes</strong> <span class="tb-nota">ya venían de antes</span> <a href="#/viene" title="${viejos.map(agravante).join('. ')}">${[...new Set(viejos.map((v) => v.titulo))].join(', ')}</a></p>` : ''}`;
}

export const evidencias = (x, ahora) => html`<dl class="tb-evid">${x.evidencias.map((e) => html`<div><dt>${e.lado}</dt><dd>${e.texto} <span class="tb-fuente">${e.fuente}${e.hora ? html`, ${hora(e.hora, ahora)}` : ''}</span></dd></div>`)}</dl>`;

const nombre = (x) => (x.incluye.length > 1 ? `${x.titulo} en ${x.zona}` : x.titulo);

const tarjeta = (x, k, ahora) => html`<li class="tb-tarjeta tb-t-${x.resultado}"><h3>${chipResultado(x.resultado)} <span>${nombre(x)}</span></h3>
  ${evidencias(x, ahora)}
  <p class="tb-accion"><span>${x.accion}</span>${x.incluye.length > 1 ? html` <button type="button" class="tb-link" data-grupo="${k}">Ver los ${x.incluye.length}</button>` : ''}</p></li>`;

function centro(c, ahora) {
  if (c.sinInterno) return html`<p class="tb-vacio">Sin datos internos no hay con qué comparar. Lo de afuera sigue siendo válido con su hora.</p>`;
  const resto = c.lineas.length - CABEN;
  return html`<ol class="tb-tarjetas">${c.lineas.slice(0, CABEN).map((x, k) => tarjeta(x, k, ahora))}</ol>
    ${c.lineas.length ? '' : html`<p class="tb-vacio">Nada se contradice en lo que se pudo comparar.</p>`}
    <p class="tb-pie">${resto > 0 ? html`<button type="button" class="tb-link" data-todas>Ver ${resto} más</button> · ` : ''}${fmtNumber(c.cuadran)} ${c.cuadran === 1 ? 'comparación cuadra' : 'comparaciones cuadran'}${c.faltan ? `, ${fmtNumber(c.faltan)} sin dato para comparar` : ''}</p>`;
}

const bloque = (b, ahora) => html`<li><button type="button" class="tb-bloque" data-bloque="${b.id}">
  <span class="tb-bloque-cab"><strong>${b.titulo}</strong>${b.vencidos ? chip('vencido', b.vencidos === 1 ? '1 vencido' : `${b.vencidos} vencidos`) : ''}${hora(b.hora, ahora)}</span>
  <span class="tb-bloque-num"><b>${b.grande}</b> <span>${b.texto}</span></span>
  ${b.ayer ? html`<span class="tb-linea tb-cifra">${b.ayer}</span>` : ''}
  ${b.extra ? html`<span class="tb-linea">${b.extra}</span>` : ''}</button></li>`;

const ejemplo = (si) => (si ? html`<span class="tb-ejemplo">Datos de ejemplo</span>` : '');

const SIN_PREFERENCIAS = { plegado: false, ocultos: [] };

function panelAfuera(filas, viejos, ahora, pref, demo, prioridades) {
  const oculta = (f) => temaOculto(f, pref, prioridades);
  const ocultos = filas.filter(oculta).length;
  return html`<section class="tb-panel tb-afuera" aria-labelledby="t-afuera"><header><h2 id="t-afuera">Afuera</h2>
    <span class="tb-nota">Lo que dicen las instituciones</span>${ejemplo(demo)}
    <button type="button" class="tb-btn tb-personalizar" data-personalizar ${ocultos ? html`aria-describedby="tb-temas-ocultos"` : ''}>Personalizar temas</button></header>
    ${ocultos ? html`<p class="tb-temas-resumen" id="tb-temas-ocultos">${ocultos} de ${filas.length} temas ${ocultos === 1 ? 'oculto' : 'ocultos'} por preferencia. Los temas prioritarios siguen visibles.</p>` : ''}
    ${partes(filas, viejos, ahora, oculta)}
    ${ocultos === filas.length ? html`<p class="tb-vacio tb-temas-resumen">No seleccionó temas. Use «Personalizar temas» para volver a mostrarlos.</p>` : ''}
  </section>`;
}

export function opcionesTemas(filas, pref, prioridades) {
  return html`<p>Elija los temas visibles en «Afuera». Las alertas naranjas o rojas, incluso si el último dato quedó atrasado, y las crisis activas se muestran aunque desmarque el tema. También se conservan las prioridades de esta visita y los peligros físicos sin dato. Los temas pueden reaparecer al actualizarse los datos.
    El detalle, las comparaciones, el titular y la impresión no cambian. Se guarda en este navegador, no en su cuenta.</p>
    <fieldset class="tb-temas"><legend>Temas de afuera</legend>
      ${filas.map((f) => html`<label><input type="checkbox" name="tema" value="${f.id}" aria-label="${f.titulo}" ${temaProtegido(f, prioridades) ? html`aria-describedby="tb-protegido-${f.id}"` : ''} ${pref.ocultos.includes(f.id) ? '' : html`checked`}> <span>${f.titulo}${temaProtegido(f, prioridades) ? html` <small id="tb-protegido-${f.id}">Prioridad: sigue visible</small>` : ''}</span></label>`)}
    </fieldset>
    <div class="tb-temas-acciones"><button type="button" class="tb-btn tb-btn-1" data-aplicar-temas>Aplicar temas</button>
    <button type="button" class="tb-btn" data-restablecer-temas>Restablecer temas</button></div>`;
}

function resumenContraste(c) {
  return c.sinInterno ? html`<p class="tb-contraste-resumen">Sin datos internos para comparar</p>`
    : html`<dl class="tb-contraste-resumen"><div><dt>No cuadran</dt><dd>${fmtNumber(c.noCuadran)}</dd></div>
      <div><dt>Sin dato</dt><dd>${fmtNumber(c.faltan)}</dd></div><div><dt>Cuadran</dt><dd>${fmtNumber(c.cuadran)}</dd></div></dl>`;
}

function panelContraste(c, ahora, plegado) {
  const accion = plegado ? 'Desplegar' : 'Plegar';
  return html`<section class="tb-panel tb-centro" aria-labelledby="t-nocuadra"><header><h2 id="t-nocuadra">No cuadra</h2>
    <span class="tb-nota">Lo que hay que verificar</span>
    <button type="button" class="tb-btn tb-plegar" data-plegar aria-label="${accion} No cuadra" aria-expanded="${String(!plegado)}" aria-controls="tb-contraste">${accion}</button></header>
    ${plegado ? resumenContraste(c) : ''}<div id="tb-contraste" class="tb-contraste-cuerpo" ${plegado ? html`hidden` : ''}>${centro(c, ahora)}</div></section>`;
}

export function pantalla1({ filas, agravantes = [], contraste, bloques, proximo, demo }, ahora, pref = SIN_PREFERENCIAS, prioridades) {
  return html`<div class="tb-p1${pref.plegado ? ' tb-p1-plegada' : ''}">
    ${panelAfuera(filas, agravantes, ahora, pref, demo.externo, prioridades)}
    ${panelContraste(contraste, ahora, pref.plegado)}
    <section class="tb-panel" aria-labelledby="t-adentro"><header><h2 id="t-adentro">Adentro</h2><span class="tb-nota">Lo propio, por área</span>${ejemplo(demo.interno)}</header>
      ${bloques ? html`<ul class="tb-bloques">${bloques.map((b) => bloque(b, ahora))}</ul>` : html`<p class="tb-vacio">Sin datos internos. Ingrese para verlos.</p>`}</section>
    <a class="tb-banda" href="#/viene"><strong>Lo próximo</strong><span>${proximo ? `${proximo.texto} (modelo)` : 'Sin proyección de lluvia vigente'}</span><span aria-hidden="true">Ver lo que viene →</span></a>
  </div>`;
}

// --- Detalle ------------------------------------------------------------------------------------------------------

const ESTADO = { atrasado: 'Atrasado', sin_dato: 'Sin dato' };

/** Lambayeque es un departamento y una provincia: la fila dice cuál. */
const CLASE = { provincia: 'provincia', distrito: 'distrito' };

const HECHO = { protesta: 'Protesta', 'corte-programado': 'Programado', 'medicina-falta': 'Faltante' };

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
  const texto = [nivelDicho, cifra(i), i.motivo].filter(Boolean).join('. ');
  return html`<tr data-id="${i.id}"><td>${nivel}</td><th scope="row">${conDepartamento(i.ambito)}${CLASE[i.ambito.nivel] ? html` <span class="tb-fuente">${CLASE[i.ambito.nivel]}</span>` : ''}</th><td>${i.nombre}${i.clase === 'modelo' && !i.nombre.includes('modelo') ? ' (modelo)' : ''}. ${texto}</td><td>${esEvento(i) ? html`<span class="visually-hidden">Desde </span>` : ''}${hora(i.datosHasta, ahora)}</td><td>${enlace(i.enlace, i.institucion) || i.institucion}</td></tr>`;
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

/** Dentro de un mismo día: el nivel más alto, el lugar más amplio, la cifra mayor. */
const enElDia = (a, b) => peso(b) - peso(a) || finura(a) - finura(b) || (a.rango === null && b.rango === null ? (b.valor ?? 0) - (a.valor ?? 0) : 0) || a.ambito.nombre.localeCompare(b.ambito.nombre, 'es');

const ACUERDO = { agua: 'todo corte imprevisto', transporte: 'toda vía nacional cerrada. En naranja, si se pasa por un carril, por horas o por un puente dañado; en amarillo, las demás restringidas', combustible: 'toda emergencia de suministro que declaró el MINEM. No quiere decir que ya no haya: el suministro está en riesgo y se prioriza a los hogares' };

/** De una dimensión a sus lugares, su fuente y su enlace. */
export function detalleDimension(fila, ahora) {
  const { antiguos = [] } = fila;
  if (!fila.lista.length && !antiguos.length) return html`<p>${fila.texto}. Se puede registrar a mano en la consola de carga.</p>${mirar(fila.id)}`;
  const lista = ordena(fila.lista, enElDia), ausente = (i) => i.estado === 'sin_dato' && i.ambito.nivel === 'nacional';
  const faltan = lista.filter(ausente), hay = lista.filter((i) => !ausente(i)), resto = hay.slice(PRIMERAS);
  return html`${lista.some(colorPropio) ? html`<p class="tb-nota">Color puesto por acuerdo del equipo, no por un nivel oficial. En rojo, ${ACUERDO[fila.id]}.</p>` : ''}
    ${lista.length ? tablaLugares([...hay.slice(0, PRIMERAS), ...faltan], ahora) : html`<p>Sin dato nuevo.</p>`}
    ${resto.length ? html`<details class="tb-resto"><summary>Ver ${resto.length === 1 ? 'un lugar más' : `los otros ${fmtNumber(resto.length)} lugares`}: ${plegado(resto)}</summary>${tablaLugares(resto, ahora)}</details>` : ''}
    ${antiguos.length ? html`<h3>Agravantes: información anterior</h3>${tablaLugares(ordena(antiguos, enElDia), ahora)}` : ''}${mirar(fila.id)}`;
}

export const detalleGrupo = (lista, ahora) => html`<ol class="tb-tarjetas tb-suelta">${lista.map((x) => html`<li class="tb-tarjeta tb-t-${x.resultado}"><h3>${chipResultado(x.resultado)} <span>${x.titulo}</span></h3>${evidencias(x, ahora)}<p class="tb-accion">${x.accion}</p></li>`)}</ol>`;
