// Las piezas de «Alimentos y cosechas»: solo dibujan. Qué tono lleva cada departamento lo decide alimentos-modelo.js.
import { DEP_NAMES } from '../../lib/departamentos.js';
import { html } from '../../lib/dom.js';
import { fmtNumber } from '../../lib/format.js';
import { mapaPais } from '../mapa.js';
import { enlace } from '../piezas.js';
import { fechaConAno, fechaCorta } from '../tiempo.js';
import { ENVASE } from './alimentos-costo.js';
import { dice, esDelMes } from './alimentos-periodos.js';
import { cambio, comparar, deCuando, fuente, motivoDe, SIN } from './alimentos-ficha.js';
import { idsPuestos, numerosEn } from './alimentos-generales.js';
import { alimentos, ast, envase } from './alimentos-tabla.js';
import { capa, conjuntoDe, conRango, COSTO, CRITICO, cuesta, deCuanto, deQuienDepende, diaDe, DICHO, enConjunto, enCuantos, enLimite, laVista, lista, losDelLimite, lugar, MEDIDAS, medioDe, motivo, nivelConjunto, NOMBRE_COSTO, pct, porCiudad, precio, primeros, sinColor, sinCosto, soles, titulo, TONO_CONJUNTO, ultimoPrecio, vigente, VIGILA, vistaDe, vistas } from './alimentos-modelo.js';
import { enMapa, enSuDepto, leyendaSenales } from './alimentos-senales.js';

// --- Variaciones críticas -------------------------------------------------------------------------------------------------

const nombres = (vista, l, cifra = true) => l.map((o, k) => html`${k ? (k === l.length - 1 ? ' y ' : ', ') : ''}${comparar(vista, o.departamento, DEP_NAMES[o.departamento])}${cifra ? ` (${deCuanto(o)})` : ''}`);
const otros = (c) => nombres(vistaDe(c), c.otros);
/** Un alimento que se dispara no vuelve crítico a todo el departamento: cada tarjeta dice las dos cosas. */
function juicio(doc, codigo) {
  const x = conjuntoDe(doc, codigo);
  return x ? html` <b>Costo de alimentos básicos en ${DEP_NAMES[codigo]}: ${pct(x.cambio)}, ${DICHO[nivelConjunto(x)]}.</b>` : '';
}
function enLugar(c, doc) {
  const [antes, depto, luego] = lugar(c);
  return html`${c.alimento} en ${antes}${comparar(vistaDe(c), depto, DEP_NAMES[depto])}${luego}: precio al consumidor, ${dice(doc).variacion}`;
}
const delDia = (doc, codigo) => { const dia = ultimoPrecio(doc.departamentos.find((x) => x.codigo === codigo)); return dia && ` En ${DEP_NAMES[codigo]}, ${dia}.`; };
const paso = (c, doc) => html`De ${soles(c.de)} a ${soles(c.a)} por kilo, ${esDelMes(doc) ? 'promedio de lo reportado en diciembre frente a noviembre' : dice(doc).frente}`;
const encarece = (x) => (x.empuja.length ? ` Mayor incidencia en el alza: ${lista(x.empuja.slice(0, 2).map(([n, v]) => `${n.toLowerCase()} (${pct(v)})`))}.` : '');
/** Si ninguno llega, se dice, con el que más se acerca. */
function enTotal(doc) {
  const l = enConjunto(doc), de = (n) => l.filter(([, x]) => nivelConjunto(x) === n).map(([departamento, x]) => ({ departamento, cambio: x.cambio })), criticos = de(2), vigilancia = de(1), juntos = primeros(doc), [[, x]] = juntos, resto = criticos.slice(juntos.length);
  const cuantos = ['ningún departamento', 'un departamento'][criticos.length] ?? `${criticos.length} departamentos`, callados = sinCosto(doc);
  const tambien = resto.length ? html` También en nivel crítico, desde ${CRITICO}\u00a0%: ${nombres(COSTO, resto)}.` : ` Nivel crítico: desde ${CRITICO}\u00a0%.`;
  const vigila = vigilancia.length > 4 ? `otros ${vigilancia.length}, en el mapa` : nombres(COSTO, vigilancia);
  return [html`${NOMBRE_COSTO}: ${cuantos} en nivel crítico. ${esDelMes(doc) ? 'Mayor variación mensual' : `Mayor ${dice(doc).variacion}`}: ${nombres(COSTO, juntos.map(([departamento]) => ({ departamento })), false)}`, html`${juntos.length > 1 ? '' : `${cuesta(x, dice(doc))}.${encarece(x)}`}${tambien} ${deQuienDepende(doc)} ${losDelLimite(doc)}${vigilancia.length ? html` En vigilancia, desde ${VIGILA}\u00a0%: ${vigila}.` : ''}${callados.length ? html` <b>Son ${enCuantos(doc)} departamentos con dato. Sin precio suficiente: ${lista(callados)}.</b>` : ''}`];
}
/** Lo que casi todos comen, sube y además llega menos a Lima; y lo básico que una ciudad dejó de reportar. */
const callan = (l) => (l.length ? `Alimentos básicos sin precio reportado en diciembre, por verificar: ${lista(l.map((x) => `${lista(x.alimentos.map((n) => n.toLowerCase()))} en ${x.ciudad || DEP_NAMES[x.departamento]}`))}.` : '');
function enRiesgo(doc) {
  const { alimentos: [a, ...mas], callan: l } = doc.riesgo;
  const tambien = mas.length ? ` También ${lista(mas.map((x) => `${x.alimento.toLowerCase()} (precio ${pct(x.mes)}, ingreso a Lima ${pct(x.ingreso)})`))}.` : '';
  return [html`Alimento básico en riesgo: ${comparar(vistaDe(a), '', a.alimento)}. Precio al consumidor, ${dice(doc).variacion}`, `Llega a Lima ${pct(-a.ingreso).slice(1)} menos ${dice(doc).que}.${tambien} ${callan(l)}`];
}
const DICE = {
  conjunto: (c, doc) => enTotal(doc),
  riesgo: (c, doc) => enRiesgo(doc),
  precio: (c, doc) => [enLugar(c, doc), html`${paso(c, doc)}. El precio mayorista subió ${pct(c.mayorista).slice(1)}.${delDia(doc, c.departamento)}${juicio(doc, c.departamento)}`],
  carne: (c, doc) => [enLugar(c, doc), html`${esDelMes(doc) ? html`De ${soles(c.de)} a ${soles(c.a)} por kilo, promedio de diciembre frente al 18 al 30 de noviembre. El ${fechaCorta(c.hasta[0])} costaba ${soles(c.hasta[1])}` : paso(c, doc)}.${c.otros.length ? html` También sube ${esDelMes(doc) ? 20 : 10}\u00a0% o más en ${otros(c)}.` : ''}${juicio(doc, c.departamento)}`],
  mayor: (c, doc) => [html`${comparar(vistaDe(c), '', c.alimento)} al por mayor en Lima: ${dice(doc).variacion}`, html`De ${soles(c.de)} a ${soles(c.a)} por kilo, al ${fechaCorta(doc.mayorHasta)}. Lima al por mayor se mueve antes que los mercados de las otras ciudades: lo que sube aquí puede llegar a ellas en los días siguientes.`],
  envio: (c, doc) => [html`${c.alimento}: ingreso a los mercados mayoristas de Lima, variación anual`, html`${fmtNumber(c.toneladas)}\u00a0t ${esDelMes(doc) ? html`del 1 al ${fechaCorta(fuente(doc, 'lima').datosHasta)}: ${fmtNumber(c.menos)} menos que en los mismos días del año anterior` : html`en los 7 días al ${fechaCorta(fuente(doc, 'lima').datosHasta)}, frente a los mismos días del año anterior; ${pct(c.mes)} ${dice(doc).frente}`}.${c.otros.length ? html` Menor envío desde ${otros(c)}.` : ''} Un menor ingreso no demuestra escasez.`],
};
/** Con un departamento en nivel crítico, su tarjeta no se quita. Va con su motivo y no con ``gravedad: 2``, que en «Personalizar» diría «está en rojo». */
const fijo = (c, doc) => (c.tipo === 'conjunto' && enConjunto(doc).some(([, x]) => nivelConjunto(x) === 2) ? 'hay departamentos en nivel crítico' : '');
/** El sitio de cada una lo da su regla y no el alimento: así lo que la persona ordenó sigue valiendo cuando cambia el alimento. */
const LUGAR = { conjunto: 'Costo de alimentos básicos', riesgo: 'Alimento básico en riesgo', 'alza-1': 'La mayor alza de precio', 'alza-2': 'La segunda mayor alza', carne: 'La carne que más sube', mayor: 'La mayor alza al por mayor en Lima', lima: 'Lo que más deja de llegar a Lima' };

function critica(c, doc) {
  const [que, nota] = DICE[c.tipo](c, doc);
  return html`<li class="tb-tema ali-critica"><h3>${que} <button type="button" class="tb-i" data-explica="alimentos:${c.id}" aria-label="Nota: cómo leer la cifra">i</button></h3><b class="ali-cifra">${cambio(c.cambio, c.tipo === 'envio' ? -1 : 1)}</b><p>${nota} ${motivoDe(c)}</p></li>`;
}
/** Plegada, la tira dice en una sola línea quién está crítico: con ocho departamentos no cabría uno por línea. */
function loCritico(doc) {
  const l = enConjunto(doc).filter(([, x]) => nivelConjunto(x) === 2);
  return l.length ? [[pct(l[0][1].cambio), `costo de alimentos básicos en ${lista(primeros(doc).map(([k]) => DEP_NAMES[k]))}. En nivel crítico: ${lista(l.map(([k]) => DEP_NAMES[k]))}`, true]] : [];
}
const LEJOS = { envio: ' que entra a Lima', mayor: ' al por mayor en Lima' };
const tarjetas = (doc) => [...enConjunto(doc).slice(0, 1).map(([, x]) => ({ id: 'conjunto', tipo: 'conjunto', cambio: x.cambio })), ...doc.riesgo.alimentos.slice(0, 1).map((x) => ({ id: 'riesgo', tipo: 'riesgo', cambio: x.mes })), ...doc.criticas];
function criticas(e, visibles) {
  const { doc } = e, { son, pie } = visibles('criticas', tarjetas(doc).map((c) => ({ ...c, titulo: LUGAR[c.id] ?? c.id, gravedad: 1, fijo: fijo(c, doc) })));
  const vacio = doc.criticas.length ? '' : html`<p class="tb-vacio">Ningún alimento pasó los umbrales.</p>`;
  return {
    junto: html`<span class="tb-nota">seleccione un departamento para compararlo en el mapa; «i» explica cómo leer la cifra</span>`,
    cuerpo: html`${vacio}<ul class="tb-temas">${son.map((c) => critica(c, doc))}</ul>${numerosEn(e, 'criticas')}${pie}<p class="tb-nota">${deCuando(doc, 'precio', e.ahora)}</p>`,
    resumen: () => [...loCritico(doc), ...doc.riesgo.alimentos.map((x) => [pct(x.mes), `${x.alimento.toLowerCase()}, básico en riesgo`, true]), ...doc.criticas.map((c) => [pct(c.cambio), `${c.alimento.toLowerCase()}${LEJOS[c.tipo] ?? ` en ${c.ciudad || DEP_NAMES[c.departamento]}`}`, true])],
  };
}

// --- El mapa --------------------------------------------------------------------------------------------------------------

const TONOS = {
  conjunto: ['No subió', 'Hasta 5\u00a0%, sin alerta', '5 a 10\u00a0%, en vigilancia', '10\u00a0% o más, crítico'],
  precio: ['Estable o bajó', 'Hasta 10\u00a0%', '10 a 20\u00a0%', '20 a 30\u00a0%', '30 a 50\u00a0%', 'Más de 50\u00a0%'],
  soles: ['Lo del medio o menos', 'Hasta 5\u00a0% más caro', '5 a 10\u00a0% más', '10 a 25\u00a0% más', '25 a 50\u00a0% más', 'Más de 50\u00a0% más'],
  cosecha: ['Nada en riesgo alto', 'Hasta 10\u00a0% del cultivo', '10 a 25\u00a0%', '25 a 50\u00a0%', '50 a 75\u00a0%', 'Más de 75\u00a0%'],
  envio: ['No envió menos', 'Hasta 500 t menos', '500 a 1 000', '1 000 a 2 000', 'Más de 2 000 t menos'],
};
const muestra = (clase, texto) => html`<li><span><i class="${clase}"></i>${texto}</span></li>`;
/** Las medidas de cinco cortes llevan un amarillo más en el mapa y en su leyenda. */
const deCinco = (v) => ((TONOS[v.tipo] ?? TONOS.precio).length === 6 ? ' tb-de-5' : '');
const leyenda = (v) => html`<ul class="tb-leyenda-m${deCinco(v)}" aria-label="Leyenda del mapa">${(TONOS[v.tipo] ?? TONOS.precio).map((t, k) => muestra(`tb-m-t${v.tipo === 'conjunto' ? TONO_CONJUNTO[k] : k}`, t)).reverse()}${muestra('tb-m-sd', 'Sin dato')}</ul>`;

const NOTA = {
  conjunto: () => 'Criterio del equipo, no un nivel oficial.',
  precio: (doc, v) => [`Mercados minoristas de ${doc.ciudades} ciudades. La cifra es el cambio en %.`, ...porCiudad(doc, v), hayNoviembreCorto(doc, v) ? 'Noviembre se cuenta desde el 18; en Lima, completo.' : ''].filter(Boolean).join(' '),
  envio: (doc, v) => `Mercados mayoristas de Lima, del 1 al ${fechaCorta(fuente(doc, 'lima').datosHasta)}. Sin color: no figura ${v.alimento.toLowerCase()} entre lo que más envía a Lima. No es toda su producción ni lo que se vende en otros lugares.`,
};
NOTA.anual = (doc) => `Mercados minoristas de ${doc.ciudades} ciudades. Frente a los mismos días del año anterior: quita lo que sube todos los años por la estación.`;
NOTA.soles = (doc, v) => `Precio al consumidor. El color compara con el departamento que queda en la mitad, S/\u00a0${precio(medioDe(doc, v.alimento))}; no dice si subió.`;
NOTA.cosecha = () => 'Pronóstico del SENAMHI para el mes, no un daño medido. Sin color: el SENAMHI no trae ese cultivo ahí. No cambia con el periodo.';
const hayNoviembreCorto = (doc, v) => doc.departamentos.some((d) => d.alimentos.some((x) => x.n === v.alimento && x.nota === 'nov18'));
const porque = (doc, l) => (l.length ? html`<details class="ali-porque"><summary>Sin dato en ${l.length} departamentos: ${lista(l.map(([n]) => n))}. Ver por qué</summary><ul>${l.map(([n, m]) => html`<li><b>${n}:</b> ${m}</li>`)}</ul><p>${esDelMes(doc) ? 'No se estiman: con menos de 3 días de precio, el promedio del mes no es confiable.' : 'No se estiman: hace falta precio de las mismas variedades en los dos tramos.'}</p></details>` : '');
/** «papa-soles» se elige como «papa» y su medida. */
const deBase = (v) => (v.medida ? v.id.slice(0, -v.medida.length - 1) : v.id);
const selector = (doc, v) => html`<label class="ali-elige">Ver en el mapa <select name="vista">${vistas(doc).filter((x) => !x.medida).map((x) => html`<option value="${x.id}" ${x.id === deBase(v) ? html`selected` : ''}>${x.nombre}</option>`)}</select></label>${v.alimento && v.tipo !== 'envio' ? html`<label class="ali-elige">Medida <select name="medida">${Object.entries(MEDIDAS).map(([id, nombre]) => html`<option value="${id}" ${id === (v.medida ?? 'cambio') ? html`selected` : ''}>${nombre}</option>`)}</select></label>` : ''}`;

function mapa(e) {
  const { doc, geo } = e, v = laVista(doc, e.elegida), c = capa(doc, v, e.marcado), [que, unidad] = titulo(doc, v);
  const dibujo = geo.pais ? mapaPais(c, geo.pais, '', e.sinSenales ? '' : enMapa(geo.pais, e.senales ?? {}, doc.cosechas, v)) : html`<p class="tb-vacio">${geo.falla ? `No llegó el mapa (${geo.falla}). Las tablas están completas.` : 'Cargando el mapa…'}</p>`;
  const alto = [...c.deptos].sort((a, b) => b[1].tramo - a[1].tramo)[0];
  return {
    junto: html`<span class="ali-mandos">${selector(doc, v)}${v.tipo === 'conjunto' && !e.marcado ? '' : html`<button type="button" class="tb-btn" data-vista="${COSTO}">Costo general</button>`}</span>`,
    cuerpo: html`<h3 class="ali-capa">${que}</h3><p class="tb-nota">${unidad}</p><div class="tb-mapa-caja${deCinco(v)}">${dibujo}</div>${leyenda(v)}${leyendaSenales(e, v)}<p class="tb-nota">${NOTA[v.tipo](doc, v)}</p>${porque(doc, sinColor(doc, v))}`,
    resumen: () => (alto ? [[DEP_NAMES[alto[0]], alto[1].dice]] : [['Sin dato', que]]),
  };
}

/** Las tres secciones, como las pide la vista de la persona (docs/tablero/subpestanas.md). */
export const secciones = (e, visibles) => ({ 'ali-criticas': criticas(e, visibles), 'ali-mapa': mapa(e), 'ali-alimentos': alimentos({ ...e, columnas: idsPuestos(e, 'columnas') }) });

// --- Un departamento --------------------------------------------------------------------------------------------------------

const NOTAS = { pocos: 'pocos días' };
const delMes = (x) => (NOTAS[x.nota] ? html`<small>${NOTAS[x.nota]}</small>` : html`${cambio(x.mes)}${ast(x)}`);
const filaDe = (x) => html`<tr><th scope="row">${x.n}${envase(x)}</th><td>${delMes(x)}</td><td>${cambio(x.anual)}</td><td>${x.precio === null ? SIN : precio(x.precio)}</td></tr>`;
const precios = (doc, d) => (d.alimentos.length ? html`<div class="ali-corre" role="region" tabindex="0" aria-label="Precios de ${DEP_NAMES[d.codigo]}"><table class="tb-tabla ali-tabla"><thead><tr><th scope="col">Alimento</th><th scope="col">${dice(doc).columna}<small>al ${diaDe(doc, 'precio')}, ${dice(doc).contra}</small></th><th scope="col">Año<small>frente a dic anterior</small></th><th scope="col">Precio<small>S/ por kg o envase</small></th></tr></thead><tbody>${d.alimentos.map(filaDe)}</tbody></table></div>` : html`<p>${motivo(d)[0].toUpperCase()}${motivo(d).slice(1)}.</p>`);
/** Condimentos que no son la comida de todos los días: se decidió que no salgan en esta pantalla. */
const CONDIMENTO = /^(aj[ií]|rocoto|pimiento|p[aá]prika)(\s|$)/i;
/** Un cultivo que se triplica en un año casi siempre parte de muy poco o de un registro cambiado: se muestra y se dice que falta verificarlo. */
const SALTO = 200;
const cultivos = (l) => html`<ul class="ali-lista">${l.filter(([n]) => !CONDIMENTO.test(n)).map(([n, v]) => html`<li><b>${n}</b> ${cambio(v, -1)}${Math.round(v) >= SALTO ? html` <small>salto atípico, por verificar</small>` : ''}</li>`)}</ul>`;
const produccion = (p) => (p ? html`<p>En conjunto, <b>${cambio(p.cambio, -1)}</b> frente a los mismos meses del año anterior, a precios constantes. Preliminar.</p><div class="ali-dos"><div><h4>Los que más restaron</h4>${cultivos(p.baja)}</div><div><h4>Los que más sumaron</h4>${cultivos(p.sube)}</div></div>` : html`<p>El MIDAGRI no trae su producción.</p>`);

/** Lo primero que se lee de un departamento: si comer lo básico cuesta más, y en qué nivel está. */
const resumenDe = (d, doc) => (d.conjunto ? `Costo de alimentos básicos: ${pct(d.conjunto.cambio)} ${dice(doc).enEl}, ${DICHO[nivelConjunto(d.conjunto)]}${enLimite(d.conjunto) ? `, en el límite: ${pct(d.conjunto.otraFuente, 1)} con los precios diarios del SISAP` : ''}. ${cuesta(d.conjunto, dice(doc))}.` : `Sin nivel: ${motivo(d)}. No significa que esté estable.`);
export function departamento({ doc, depto, ahora, senales = {} }) {
  const d = doc.departamentos.find((x) => x.codigo === depto), orden = [...doc.departamentos].sort((a, b) => DEP_NAMES[a.codigo].localeCompare(DEP_NAMES[b.codigo], 'es'));
  return html`<header class="ali-cab"><h2 tabindex="-1">${DEP_NAMES[depto]}</h2><label>Departamento <select name="depto">${orden.map((x) => html`<option value="${x.codigo}" ${x === d ? html`selected` : ''}>${DEP_NAMES[x.codigo]}</option>`)}</select></label>
    <span class="tb-nota">${resumenDe(d, doc)}</span></header>
    <div class="ali-fichas"><section class="tb-panel ali-ficha"><h3>Precio al consumidor de los alimentos</h3>${precios(doc, d)}<p class="tb-pie">${deCuando(doc, 'precio', ahora)}. Carnes y leche: ${deCuando(doc, 'carnes', ahora)}${d.hasta ? html`. <b>En ${DEP_NAMES[depto]}, ${ultimoPrecio(d)}</b>` : ''}</p></section>
    <section class="tb-panel ali-ficha"><h3>Producción agrícola de alimentos</h3>${produccion(d.produccion)}<p class="tb-pie">${deCuando(doc, 'produccion', ahora)}</p></section>
    ${enSuDepto({ doc, depto, senales, ahora })}</div>`;
}

// --- Cómo se calcula ----------------------------------------------------------------------------------------------------------

/** Los otros periodos y los indicadores: de dónde salen y qué cambia. */
const otrosPeriodos = (doc) => (doc.mayorHasta ? html`<dt>Los cuatro periodos</dt><dd>Desde el 1 de noviembre: los últimos 7 días frente al 1 al 7 de noviembre. Último mes: diciembre frente a noviembre, con el promedio de cada mes; en «Personalizar» se puede comparar con cuatro semanas antes. Última semana: 7 días frente a los 7 anteriores. Hoy: el último precio de cada ciudad frente al que dio antes. En los tres que no son el mes se comparan solo las mismas variedades, y las alzas se avisan desde 30\u00a0% (desde noviembre y en cuatro semanas) o desde 10\u00a0% (en la semana y hoy). Los cortes de vigilancia y crítico son los mismos en todos: con menos días es más difícil llegar. Los precios al por mayor de Lima llegan al ${fechaCorta(doc.mayorHasta)}.</dd>` : '');
export const metodo = (doc) => html`<details class="ali-metodo"><summary>Cómo se elige y se calcula, y de dónde sale</summary><dl>
  <dt>Variaciones críticas, en el último mes</dt><dd>Precio: las dos mayores alzas del mes, de ciudades y alimentos distintos, desde 30\u00a0%, con 5 registros o más en cada mes y confirmadas al por mayor con 20\u00a0% o más. Carne: la mayor alza del mes, desde 20\u00a0% y con 5 días o más en cada mes. Lima: el alimento de 10 000 toneladas o más que más cayó en un año, desde 15\u00a0%. Si ninguno alcanza el umbral, la tarjeta no se muestra.</dd>
  <dt>${NOMBRE_COSTO}</dt><dd>Cuánto cuesta comprar en diciembre los mismos kilos de alimentos básicos que en noviembre. Son los que la mayoría de familias compra de forma habitual, como papa, arroz, cebolla, huevos y pollo; la lista cambia en cada departamento. Se siguen porque su alza llega a muchos hogares, que dejan de comprarlos poco y gastan más. Crítico desde ${CRITICO}\u00a0% en un mes, el corte que el Programa Mundial de Alimentos llama «alto»; en vigilancia desde ${VIGILA}\u00a0%. Entra a la lista lo que consumió al menos la mitad de los hogares en los 15 días que registra la encuesta, y se exige el precio de 4 de cada 5: suman ${conRango(doc)} alimentos según el departamento (INEI, Enaho 2025), sin pan ni comidas fuera del hogar. Los precios son del SIEA y, para las carnes y la lata de leche, del SISAP. Si se usan solo los precios diarios del SISAP, Apurímac, Huancavelica, Junín y Piura también son críticos, con un alza algo menor, de 13 a 14\u00a0%; de La Libertad y Tacna falta ese contraste. No es la canasta básica del INEI.</dd>
  ${otrosPeriodos(doc)}
  <dt>Alimento básico en riesgo y sin reporte</dt><dd>En riesgo: alimento de consumo habitual que se encarece y a la vez llega menos a Lima, señal de una posible menor oferta. Aparece si el precio sube 10\u00a0% o más en el mes y el ingreso cae 5\u00a0% o más. Sin reporte: dejó de tener precio en una ciudad que sí reporta otros alimentos; hay que verificar si falta el producto o solo el dato.</dd>
  <dt>Mapa de un alimento</dt><dd>El cambio del mes en cada departamento; si tiene varias ciudades con precio, la que queda en la mitad. Entran los alimentos con ese dato en cinco departamentos o más.</dd>
  <dt>Producción</dt><dd>Cultivos que se comen: sin aceituna, arándano, café, cacao, espárrago, algodón, pastos ni crianza. Sí cuentan otros que también se exportan o van a la industria, como uva, palta, mango y caña de azúcar.</dd>
  <dt>Fuentes</dt><dd>${doc.fuentes.map((f) => html`${enlace(f.url, f.institucion)} (al ${fechaConAno(f.datosHasta, Date.now())}). `)}</dd></dl>
  <p>Es una foto extraída el ${fechaCorta(doc.extraido)}: diciembre sigue abierto y sus promedios pueden cambiar.</p></details>`;
