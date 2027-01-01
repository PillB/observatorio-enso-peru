// Las partes de «Personalizar» donde cada persona elige el diseño y los números de cada tema, y arma uno propio con una fórmula ya
// hecha. Solo dibuja y dice qué cambió: las cuentas están en formulas.js y lo que se guarda, en preferencias.js.
import { html } from '../lib/dom.js';
import { DEP_NAMES } from '../lib/departamentos.js';
import { DISENOS, disenoDe } from './disenos.js';
import { cabenEn, idsDe, opciones } from './elegidos.js';
import { filasDe } from './filas-explica.js';
import { calcula, condicionDe, CUANTAS, eligeDonde, FORMULAS, formulasDe, revisaFormula, tituloDe, opcionesDe, unDecimal } from './formulas.js';
import { medidaDe, medidasDe, POBLACIONES } from './medidas.js';
import { SEMANAS } from './serie.js';
import { cuando } from './tiempo.js';

const marca = (si) => (si ? html`selected` : '');
const opcion = (valor, texto, elegida) => html`<option value="${valor}" ${marca(valor === elegida)}>${texto}</option>`;
const mayuscula = (s) => s[0].toUpperCase() + s.slice(1);

// --- El diseño -----------------------------------------------------------------------------------------------------------

export const grupoDiseno = ({ diseno }) => html`<section class="tb-grupo-p"><h3>Diseño</h3><p class="tb-nota" data-desde="1"><button type="button" class="tb-link" data-compara>Compararlos en la pantalla</button></p>
  <div class="tb-disenos" role="radiogroup" aria-label="Diseño">${DISENOS.map((d) => html`<label class="tb-diseno"><input type="radio" name="diseno" data-diseno="${d.id}" ${d.id === diseno ? html`checked` : ''}> <span><strong>${d.nombre}</strong> <small data-desde="2">${d.nota}</small></span></label>`)}</div></section>`;

/** La barra para comparar: toma el lugar de «Lo próximo» y así la pantalla no cambia de alto. */
export function barraCompara(id) {
  const d = disenoDe(id);
  return html`<div class="tb-abajo tb-compara" role="group" aria-label="Comparar diseños"><button type="button" class="tb-btn" data-prueba="-1" aria-label="Diseño anterior">‹</button>
    <span role="status"><b>Diseño ${DISENOS.indexOf(d) + 1} de ${DISENOS.length}: ${d.nombre}.</b> ${d.nota}</span><button type="button" class="tb-btn" data-prueba="1" aria-label="Diseño siguiente">›</button>
    <button type="button" class="tb-btn tb-si" data-quedase>Quedarme con este</button><button type="button" class="tb-btn" data-vuelve>Volver al mío</button></div>`;
}

// --- Los números de cada tema ----------------------------------------------------------------------------------------------

const CLASES = [['siempre', 'De siempre'], ['listo', 'Otros, listos'], ['formula', 'Los que armó']];
const nombreDe = (x) => mayuscula(x.formula ? tituloDe(x.formula) : x.numero.que);
const conValor = (x) => `${nombreDe(x)}: ${x.numero.grande}`;

/** Un lugar de un tema con lo que se puede poner. También lo usan las pantallas aparte (mandos-suyos.js). */
export function puesto(t, son, ids, k) {
  const id = ids[k] || '', libres = son.filter((x) => x.id === id || !ids.includes(x.id));
  return html`<label class="tb-puesto"><span class="visually-hidden">${t.titulo}, número </span><span>${k + 1}</span><select data-numero="${t.id}:${k}">
    ${ids.length > 1 || !id ? opcion('', id ? 'Ninguno' : 'Agregar un número…', id) : ''}${CLASES.map(([clase, titulo]) => { const suyas = libres.filter((x) => x.clase === clase); return suyas.length ? html`<optgroup label="${titulo}">${suyas.map((x) => opcion(x.id, conValor(x), id))}</optgroup>` : ''; })}</select></label>`;
}
export const armada = (x) => html`<li><span>${conValor(x)}</span><button type="button" class="tb-btn" data-borra="${x.id}" aria-label="Borrar: ${nombreDe(x)}">Borrar</button></li>`;

function deTema(t, { filas, pref, borrador, ahora }) {
  const son = opciones(t, filas, pref.formulas), { ids, perdidos } = idsDe(t, son, pref.numeros[t.id]), suyas = son.filter((x) => x.clase === 'formula');
  const huecos = Math.min(cabenEn(t), ids.length + 1), arma = borrador?.tema === t.id;
  return html`<section class="tb-elige"><h4>${t.titulo}</h4>${Array.from({ length: huecos }, (_, k) => html`<div class="tb-numero-p">${puesto(t, son, ids, k)}${quitar(t, son, ids, k)}</div>`)}
    ${perdidos.length ? html`<p class="tb-porque" data-desde="1">${perdidos.length === 1 ? 'Un indicador que eligió ya no existe y se quitó.' : `${perdidos.length} indicadores que eligió ya no existen y se quitaron.`}</p>` : ''}
    ${suyas.length ? html`<ul class="tb-armadas" aria-label="Los que armó para ${t.titulo}">${suyas.map(armada)}</ul>` : ''}
    <button type="button" class="tb-link" data-arma="${t.id}" aria-expanded="${String(arma)}">${arma ? 'Cerrar la fórmula' : html`Crear uno con una fórmula<span class="visually-hidden"> para ${t.titulo}</span>`}</button>
    ${arma ? armador(borrador, { filas, ahora }, ids.length, cabenEn(t)) : ''}</section>`;
}

/** El botón que quita el número de al lado. «Ninguno», dentro de la lista, hace lo mismo y nadie lo hallaba. El último se queda: un tema sin números no dice nada. */
export function quitar(t, son, ids, k, minimo = 1) {
  if (!ids[k]) return '';
  const solo = ids.length <= minimo;
  return html`<button type="button" class="tb-btn" data-saca="${t.id}:${ids[k]}" aria-label="Quitar: ${nombreDe(son.find((x) => x.id === ids[k]))}" ${solo ? html`aria-disabled="true" title="${QUEDA_UNO}"` : ''}>Quitar</button>`;
}
/** Por qué no se puede quitar el último. */
export const QUEDA_UNO = 'Siempre queda al menos un número';

export const grupoNumeros = (temas, que) => html`<section class="tb-grupo-p"><h3>Indicadores</h3><p class="tb-nota" data-desde="3">Hasta ${Math.min(...temas.map(cabenEn))} números por tema${temas.some((t) => cabenEn(t) > cabenEn(temas[0])) ? ` (${temas.filter((t) => cabenEn(t) > cabenEn(temas[0])).map((t) => `${cabenEn(t)} en ${t.titulo}`).join(', ')})` : ''}, solo de ese tema. Con «Quitar» se ven menos, y queda al menos uno; con «Agregar un número…», más. Cambiarlos o quitarlos no quita ninguna alerta: lo que está en naranja o rojo se nombra igual, y también lo que el equipo puso en rojo.</p>${temas.map((t) => deTema(t, que))}</section>`;

// --- Armar uno ---------------------------------------------------------------------------------------------------------------

/** Las medidas que admiten alguna fórmula, para no ofrecer un camino sin salida. */
const paraFormula = (tema) => medidasDe(tema).filter((m) => formulasDe(m).length);
const LIMITE = { nivel: 2, porcentaje: 10, conteo: 10 };
const CRECE = 50; // el límite con que empieza «en cuántos creció tanto»
const limiteDe = (m, formula) => (formula === 'crecen' ? CRECE : m.pide ?? LIMITE[m.tipo]);
const limpio = (tema, m, formula) => ({ tema, medida: m.id, formula, op: 'min', limite: limiteDe(m, formula), semanas: 2, donde: [] });
export const nuevoBorrador = (tema) => { const [m] = paraFormula(tema); return limpio(tema, m, formulasDe(m)[0]); };

/** El borrador después de tocar un campo. Otra medida trae otras fórmulas y otras unidades: el límite empieza de nuevo. */
export function conCampo(b, campo, valor) {
  if (campo === 'medida') { const m = medidaDe(valor), son = formulasDe(m); return { ...limpio(b.tema, m, son.includes(b.formula) ? b.formula : son[0]), semanas: b.semanas, donde: b.donde }; }
  if (campo === 'formula' && [b.formula, valor].includes('crecen')) return { ...b, formula: valor, op: 'min', limite: limiteDe(medidaDe(b.medida), valor) }; // un porcentaje no sirve de cantidad
  if (campo === 'semanas') return { ...b, semanas: Number(valor) };
  if (campo === 'limite') return { ...b, limite: valor === '' ? null : Number(valor) };
  return { ...b, [campo]: valor };
}
export const conLugar = (b, codigo, va) => ({ ...b, donde: va ? [...b.donde, codigo] : b.donde.filter((c) => c !== codigo) });
/** El borrador como fórmula, o ``null`` si todavía le falta algo. */
export const deBorrador = (b, id = 'f0') => revisaFormula({ ...b, id, donde: eligeDonde(b.formula, medidaDe(b.medida)) ? b.donde : [] });

const campo = (rotulo, control) => html`<label class="tb-campo"><span>${rotulo}</span>${control}</label>`;
const elige = (nombre, son, elegida) => html`<select data-campo="${nombre}">${son.map(([v, texto]) => opcion(v, texto, elegida))}</select>`;
const NIVELES = [['1', 'Amarillo o más alto'], ['2', 'Naranja o rojo'], ['3', 'Solo rojo']];
const OPCION = { min: 'este valor o más', max: 'este valor o menos' };
const unidad = (m, { formula }) => (m.tipo === 'porcentaje' || formula === 'crecen' ? '%' : '');
const PERIODOS = SEMANAS.map((n) => [String(n), n === 1 ? 'La última semana contra la anterior' : `Las ${n} últimas contra las ${n} anteriores`]);
const periodo = (b) => (FORMULAS[b.formula].semanas ? campo('Semanas', elige('semanas', PERIODOS, String(b.semanas))) : '');
function condicion(b, m) {
  if (!FORMULAS[b.formula].condicion) return '';
  if (m.tipo === 'nivel') return campo('Con este nivel', elige('nivel', NIVELES, String(b.limite)));
  return html`${campo(b.formula === 'crecen' ? 'Que cambiaran' : 'Que tengan', elige('op', opcionesDe(m).map((op) => [op, OPCION[op]]), b.op))}${campo(`Valor ${unidad(m, b)}`, html`<input type="number" step="any" inputmode="decimal" data-campo="limite" value="${b.limite ?? ''}">`)}`;
}
const DEPTOS = Object.entries(DEP_NAMES).sort(([, a], [, b]) => a.localeCompare(b, 'es'));
function donde(b, m) {
  if (!eligeDonde(b.formula, m)) return '';
  const cuantos = b.donde.length ? `${b.donde.length} ${b.donde.length === 1 ? 'departamento' : 'departamentos'}` : FORMULAS[b.formula].elige ? 'elija al menos un departamento' : 'todo el Perú';
  return html`<details class="tb-donde"><summary>Dónde: ${cuantos}</summary><div class="tb-deptos-e">${DEPTOS.map(([c, n]) => html`<label><input type="checkbox" data-donde="${c}" ${b.donde.includes(c) ? html`checked` : ''}> ${n}</label>`)}</div></details>`;
}

/** Por qué todavía no hay resultado. */
export function queFalta(b, m = medidaDe(b.medida)) {
  if (FORMULAS[b.formula].elige && !b.donde.length) return 'Elija en «Dónde» los departamentos que quiere sumar.';
  if (b.limite === null || Number.isNaN(b.limite)) return 'Escriba el valor.';
  if (!unDecimal(b.limite)) return 'Escriba el valor con un decimal como máximo.';
  return m.signo ? 'Ese valor es demasiado grande.' : 'Con ese valor lo cumplirían todos: escriba uno mayor que cero.';
}
function armador(b, { filas, ahora }, puestos, caben) {
  const m = medidaDe(b.medida), f = deBorrador(b);
  return html`<div class="tb-armador" role="group" aria-label="Crear un indicador con una fórmula">
    ${campo('Dato', elige('medida', paraFormula(b.tema).map((x) => [x.id, `${mayuscula(x.que)}${x.lugar && !x.pais ? `, por ${x.lugar.uno}` : ''}`]), b.medida))}
    ${campo('Fórmula', elige('formula', formulasDe(m).map((id) => [id, FORMULAS[id].titulo]), b.formula))}
    <p class="tb-nota" data-desde="2">En Excel: ${FORMULAS[b.formula].excel}</p>
    ${periodo(b)}${condicion(b, m)}${donde(b, m)}
    ${f ? resultado(calcula(f, filas), ahora) : html`<p class="tb-porque" data-desde="1">${queFalta(b, m)}</p>`}
    <button type="button" class="tb-btn tb-si" data-agrega="${b.tema}" ${f ? '' : html`aria-disabled="true"`}>${puestos < caben ? 'Agregar al tema' : `Poner en lugar del número ${caben}`}</button></div>`;
}
const resultado = (x, ahora) => html`<div class="tb-resultado"><b>${x.grande}</b> <span>${x.que}</span><dl>${filasDe(lineas(x, ahora))}</dl></div>`;

// --- Qué quiere decir un número elegido ----------------------------------------------------------------------------------------

const DATO = (m) => `«${m.que}»`;
const enTramo = ({ semanas }) => (semanas === 1 ? 'última semana' : `${semanas} últimas semanas`), antesDe = ({ semanas }) => (semanas === 1 ? 'la anterior' : `las ${semanas} anteriores`);
const CUENTA = {
  contar: (m, f) => `cuántos de ${m.lugar.todos} están ${condicionDe(m, f)}`,
  parte: (m, f) => `${m.lugar.todos} ${condicionDe(m, f)} ÷ ${m.lugar.todos} con dato × 100`,
  total: (m) => `suma de ${DATO(m)} en los departamentos elegidos`,
  proporcion: (m) => `${DATO(m)} ÷ el total ${m.parte} × 100, con las dos cifras de la misma fuente`,
  tasa: (m) => `${DATO(m)} ÷ habitantes × 100 000. Población: ${POBLACIONES[m.habitantes]}`,
  tasaMaxima: (m) => `el mayor de ${DATO(m)} ÷ habitantes × 100 000, por departamento. Población: ${POBLACIONES[m.habitantes]}`,
  maximo: (m) => `el mayor de ${DATO(m)} por ${m.lugar.uno}`,
  minimo: (m) => `el menor de ${DATO(m)} por ${m.lugar.uno}`,
  mediana: (m) => `se ordenan ${m.lugar.todos} por ${DATO(m)} y se toma el valor del medio`,
  promedio: (m) => `suma de ${DATO(m)} ÷ ${m.lugar.todos} con dato`,
  crece: (m, f) => `(${enTramo(f)} − ${antesDe(f)}) ÷ ${antesDe(f)} × 100, sobre ${DATO(m)}`,
  crecen: (m, f) => `en cuántos departamentos (${enTramo(f)} − ${antesDe(f)}) ÷ ${antesDe(f)} × 100 es ${f.limite} % o ${f.op === 'min' ? 'más' : 'menos'}, sobre ${DATO(m)}`,
  creceMas: (m, f) => `el mayor de (${enTramo(f)} − ${antesDe(f)}) ÷ ${antesDe(f)} × 100 por departamento, sobre ${DATO(m)}`,
  anual: (m, f) => `(${enTramo(f)} − las mismas del año pasado) ÷ las mismas del año pasado × 100, sobre ${DATO(m)}`,
  temporada: (m) => `suma de ${DATO(m)} de todas las semanas que empezaron desde el 1 de noviembre`,
  cambio: (m) => `${DATO(m)} de hoy menos lo de ayer a las 7:00`,
};
const CERTEZA = { ocurre: 'Sí', aviso: 'No: es la proyección de un aviso', modelo: 'No: es la proyección de un modelo' };

const todaviaReciben = (n) => (n === 1 ? 'La última publicada todavía recibe casos' : `Las ${n} últimas publicadas todavía reciben casos`);
/** Qué semanas entraron. Cada fuente dice cuántas le faltan completar: unas ninguna, y de lo que se promedia no llegan casos. */
function deSemanas(m, f, { incompletos: n }) {
  if (m.serie === 'promedio') return 'Es el promedio de los días de cada semana.';
  if (f.formula === 'temporada') return n ? `Todas desde esa fecha. ${todaviaReciben(n)}: lo acumulado puede subir.` : 'Todas desde esa fecha.';
  return n ? `Solo las completas. ${todaviaReciben(n)}, y ${n === 1 ? 'contarla' : 'contarlas'} haría parecer que baja.` : 'Todas las que publicó: su fuente las da por completas.';
}
/** Lo que solo se dice de una fórmula. */
function deFormula(m, f, usa) {
  if (!f) return [['Fórmula', 'ninguna: es el total que publica la fuente']];
  return [
    ['Fórmula', CUENTA[f.formula](m, f)],
    ['Semanas', FORMULAS[f.formula].serie && usa.length > 0 && deSemanas(m, f, usa[0].serie)],
    ['Tenga en cuenta', FORMULAS[f.formula].ojo],
    ['Ojo', 'Lo armó usted. No es un aviso oficial, y por eso no lleva color.'],
  ];
}
function lineas(x, ahora) {
  const m = medidaDe(x.formula?.medida || x.id), [cuenta, ...avisos] = deFormula(m, x.formula, x.usa);
  return [
    cuenta,
    ['Salió de', x.hay ? x.extra || 'todos los lugares' : `Sin dato: ${x.motivo}`],
    ['Fuente', [x.quien, x.hora && `datos hasta ${cuando(x.hora, ahora)}`].filter(Boolean).join(', ')],
    ['¿Ya pasa?', x.hay && CERTEZA[x.certeza]],
    ['Qué incluye', m.nota],
    ...avisos,
  ].filter(([, dice]) => dice);
}
/** Lo mismo, entero, para encabezar la lista que abre su «i». */
export const detalleElegido = (x, ahora) => html`<dl class="tb-de-donde">${filasDe(lineas(x, ahora))}</dl>`;
export const explicaElegido = (x, ahora) => ({ titulo: mayuscula(x.que), lineas: lineas(x, ahora) });
