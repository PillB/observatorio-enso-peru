// Las piezas de «Alimentos y cosechas»: solo dibujan. Qué tono lleva cada departamento lo decide alimentos-modelo.js.
import { DEP_NAMES } from '../../lib/departamentos.js';
import { html } from '../../lib/dom.js';
import { fmtNumber } from '../../lib/format.js';
import { mapaPais } from '../mapa.js';
import { chip, enlace } from '../piezas.js';
import { fechaConAno, fechaCorta } from '../tiempo.js';
import { capa, conjuntoDe, CRITICO, cuesta, DICHO, enConjunto, frase, lista, lugar, motivo, nivelConjunto, partes, pct, porCiudad, precio, primero, puntos, semanaDicha, sinColor, soles, titulo, TONO_CONJUNTO, VIGILA, vigente, vistaDe, vistas } from './alimentos-modelo.js';

const fuente = (doc, id) => doc.fuentes.find((f) => f.id === id);
const deCuando = (doc, id, ahora) => { const f = fuente(doc, id); return html`${vigente(f, ahora) ? '' : chip('atrasado', 'Atrasado')} ${enlace(f.url, f.institucion)}, al ${fechaCorta(f.datosHasta)}`; };
const SIN = html`<small>sin dato</small>`;
/** Una flecha además del color: el sentido no depende de distinguir tonos. ``malo``: hacia dónde aprieta, 1 si es al subir. */
function cambio(v, malo = 1) {
  if (v === null || v === undefined) return SIN;
  const r = Math.round(v);
  if (!r) return html`<span>sin cambio</span>`;
  return html`<span class="${r * malo > 0 ? 'ali-aprieta' : 'ali-alivia'}"><span aria-hidden="true">${r > 0 ? '▲' : '▼'}</span> ${pct(v)}</span>`;
}

// --- Variaciones críticas -------------------------------------------------------------------------------------------------

const comparar = (vista, depto, texto) => html`<button type="button" class="tb-link" data-vista="${vista}" data-de="${depto}" title="Comparar en el mapa">${texto}</button>`;
const nombres = (vista, l, cifra = true) => l.map((o, k) => html`${k ? (k === l.length - 1 ? ' y ' : ', ') : ''}${comparar(vista, o.departamento, DEP_NAMES[o.departamento])}${cifra ? ` (${pct(o.cambio)})` : ''}`);
const otros = (c) => nombres(vistaDe(c), c.otros);
/** Un alimento que se dispara no vuelve crítico a todo el departamento: cada tarjeta dice las dos cosas. */
function juicio(doc, codigo) {
  const x = conjuntoDe(doc, codigo);
  return x ? html` <b>Comer lo básico en ${DEP_NAMES[codigo]}: ${pct(x.cambio)}, ${DICHO[nivelConjunto(x)]}.</b>` : '';
}
function enLugar(c) {
  const [antes, depto, luego] = lugar(c);
  return html`${c.alimento} en ${antes}${comparar(vistaDe(c), depto, DEP_NAMES[depto])}${luego}: precio al consumidor, cambio en un mes`;
}
const paso = (c) => html`De ${soles(c.de)} a ${soles(c.a)} el kilo, promedio de lo reportado en diciembre frente a noviembre`;
const encarece = (x) => (x.empuja.length ? ` Lo que más lo encarece: ${lista(x.empuja.slice(0, 2).map(([n, v]) => `${n.toLowerCase()} (${pct(v)})`))}.` : '');
/** Si ninguno llega, se dice, con el que más se acerca. */
function enTotal(l) {
  const de = (n) => l.filter(([, x]) => nivelConjunto(x) === n).map(([departamento, x]) => ({ departamento, cambio: x.cambio })), criticos = de(2), vigilancia = de(1), [codigo, x] = l[0];
  const cuantos = ['ningún departamento crítico', 'un departamento crítico'][criticos.length] ?? `${criticos.length} departamentos críticos`;
  const tambien = criticos.length > 1 ? html` También críticos, desde ${CRITICO}\u00a0%: ${nombres('conjunto', criticos.slice(1))}.` : ` Crítico: desde ${CRITICO}\u00a0%.`;
  const vigila = vigilancia.length > 4 ? `otros ${vigilancia.length}, en el mapa` : nombres('conjunto', vigilancia);
  return [html`Comer lo básico: ${cuantos}. El mayor cambio en un mes, en ${comparar('conjunto', codigo, DEP_NAMES[codigo])}`, html`Cuesta ${cuesta(x)}.${encarece(x)}${tambien}${vigilancia.length ? html` En vigilancia, desde ${VIGILA}\u00a0%: ${vigila}.` : ''}`];
}
/** Lo que casi todos comen, sube y además llega menos a Lima; y lo básico que una ciudad dejó de reportar. */
const callan = (l) => (l.length ? `Básicos sin precio en diciembre, por verificar: ${lista(l.map((x) => `${lista(x.alimentos.map((n) => n.toLowerCase()))} en ${x.ciudad || DEP_NAMES[x.departamento]}`))}.` : 'Ninguna ciudad con precios de diciembre dejó de reportar un alimento básico.');
function enRiesgo({ alimentos: [a, ...mas], callan: l }) {
  const tambien = mas.length ? ` También ${lista(mas.map((x) => `${x.alimento.toLowerCase()} (precio ${pct(x.mes)}, llegada a Lima ${pct(x.ingreso)})`))}.` : '';
  return [html`Básico en riesgo: ${comparar(vistaDe(a), '', a.alimento)}. Precio al consumidor, cambio en un mes`, `Lo come el ${Math.round(a.hogares)}\u00a0% de los hogares del Perú y a Lima llegó ${pct(-a.ingreso).slice(1)} menos que en noviembre.${tambien} ${callan(l)}`];
}
const DICE = {
  conjunto: (c, doc) => enTotal(enConjunto(doc)),
  riesgo: (c, doc) => enRiesgo(doc.riesgo),
  precio: (c, doc) => [enLugar(c), html`${paso(c)}. Al por mayor subió ${pct(c.mayorista).slice(1)}.${juicio(doc, c.departamento)}`],
  carne: (c, doc) => [enLugar(c), html`Pasó de ${soles(c.desde[1])} el ${fechaCorta(c.desde[0])} a ${soles(c.hasta[1])} el ${fechaCorta(c.hasta[0])}. El cambio compara promedios de diciembre y del 18 al 30 de noviembre.${c.otros.length ? html` También sube en ${otros(c)}.` : ''}${juicio(doc, c.departamento)}`],
  envio: (c, doc) => [html`${c.alimento} que entra a los mercados mayoristas de Lima, cambio en un año`, html`${fmtNumber(c.toneladas)}\u00a0t del 1 al ${fechaCorta(fuente(doc, 'lima').datosHasta)}: ${fmtNumber(c.menos)} menos que en los mismos días del año anterior.${c.otros.length ? html` Envían menos ${otros(c)}.` : ''} Entrar menos a Lima no prueba que falte.`],
};
/** El sitio de cada una lo da su regla y no el alimento: así lo que la persona ordenó sigue valiendo cuando cambia el alimento. */
const LUGAR = { conjunto: 'Costo de comer lo básico', riesgo: 'Alimento básico en riesgo', 'alza-1': 'La mayor alza de precio', 'alza-2': 'La segunda mayor alza', carne: 'La carne que más sube', lima: 'Lo que más deja de llegar a Lima' };

function critica(c, doc) {
  const [que, nota] = DICE[c.tipo](c, doc);
  return html`<li class="tb-tema ali-critica"><h3>${que}</h3><b class="ali-cifra">${cambio(c.cambio, c.tipo === 'envio' ? -1 : 1)}</b><p>${nota}</p></li>`;
}
/** Plegada, la tira dice en una sola línea quién está crítico: con ocho departamentos no cabría uno por línea. */
function loCritico(doc) {
  const l = enConjunto(doc).filter(([, x]) => nivelConjunto(x) === 2);
  return l.length ? [[pct(l[0][1].cambio), `comer lo básico en ${DEP_NAMES[l[0][0]]}. Críticos: ${lista(l.map(([k]) => DEP_NAMES[k]))}`, true]] : [];
}
const tarjetas = (doc) => [...enConjunto(doc).slice(0, 1).map(([, x]) => ({ id: 'conjunto', tipo: 'conjunto', cambio: x.cambio })), ...doc.riesgo.alimentos.slice(0, 1).map((x) => ({ id: 'riesgo', tipo: 'riesgo', cambio: x.mes })), ...doc.criticas];
function criticas(e, visibles) {
  const { doc } = e, { son, pie } = visibles('criticas', tarjetas(doc).map((c) => ({ ...c, titulo: LUGAR[c.id] ?? c.id, gravedad: 1 })));
  const vacio = doc.criticas.length ? '' : html`<p class="tb-vacio">Ningún alimento pasó los umbrales.</p>`;
  return {
    junto: html`<span class="tb-nota">toque un departamento para comparar ese alimento en el mapa</span>`,
    cuerpo: html`${vacio}<ul class="tb-temas">${son.map((c) => critica(c, doc))}</ul>${pie}<p class="tb-nota">${deCuando(doc, 'precio', e.ahora)}</p>`,
    resumen: () => [...loCritico(doc), ...doc.riesgo.alimentos.map((x) => [pct(x.mes), `${x.alimento.toLowerCase()}, básico en riesgo`, true]), ...doc.criticas.map((c) => [pct(c.cambio), `${c.alimento.toLowerCase()}${c.tipo === 'envio' ? ' que entra a Lima' : ` en ${c.ciudad || DEP_NAMES[c.departamento]}`}`, true])],
  };
}

// --- El mapa --------------------------------------------------------------------------------------------------------------

const TONOS = {
  presion: ['0', '1 a 20', '21 a 40', '41 a 60', '61 a 80', '81 a 100'],
  conjunto: ['No subió', 'Hasta 5\u00a0%, sin alerta', '5 a 10\u00a0%, en vigilancia', '10\u00a0% o más, crítico'],
  precio: ['No subió', 'Hasta 10\u00a0%', '10 a 20\u00a0%', '20 a 30\u00a0%', '30 a 50\u00a0%', 'Más de 50\u00a0%'],
  envio: ['No envió menos', 'Hasta 500 t menos', '500 a 1 000', '1 000 a 2 000', 'Más de 2 000 t menos'],
};
const muestra = (clase, texto) => html`<li><span><i class="${clase}"></i>${texto}</span></li>`;
const leyenda = (v) => html`<ul class="tb-leyenda-m" aria-label="Leyenda del mapa">${TONOS[v.tipo].map((t, k) => muestra(`tb-m-t${v.tipo === 'conjunto' ? TONO_CONJUNTO[k] : k}`, t)).reverse()}${muestra('tb-m-sd', 'Sin dato')}</ul>`;

function regla(doc) {
  const d = doc.departamentos.find((x) => x.codigo === primero(doc)), [p, q] = partes(d) ?? [0, 0];
  const caso = partes(d) ? ` ${DEP_NAMES[d.codigo]}: precio ${pct(d.anual, 1)} (${fmtNumber(p, 1)}) y producción ${pct(d.produccion.cambio, 1)} (${fmtNumber(q, 1)}) = ${puntos(d)}.` : '';
  return `Puntos = alza del precio + baja de la producción de alimentos, en un año. Cada 1\u00a0% suma 2,5, hasta 50 por lado; si el precio baja o la producción sube, suma 0.${caso} Criterio del equipo, no un nivel oficial.`;
}
const NOTA = {
  presion: (doc) => regla(doc),
  conjunto: () => 'Suma lo que cuestan los alimentos que come al menos la mitad de los hogares del departamento, con los kilos por persona que ahí se comen (INEI, Enaho 2025): lo que más se come pesa más. No incluye pan, porque no hay precio publicado, ni comida fuera de casa. Criterio del equipo, no un nivel oficial.',
  precio: (doc, v) => [`Mercados minoristas de ${doc.ciudades} ciudades. La cifra es el cambio en %.`, ...porCiudad(doc, v), hayNoviembreCorto(doc, v) ? 'Noviembre se cuenta desde el 18; en Lima, completo.' : ''].filter(Boolean).join(' '),
  envio: (doc, v) => `Mercados mayoristas de Lima, del 1 al ${fechaCorta(fuente(doc, 'lima').datosHasta)}. Sin color: no figura ${v.alimento.toLowerCase()} entre lo que más envía a Lima. No es toda su producción ni lo que se vende en otros lugares.`,
};
const hayNoviembreCorto = (doc, v) => doc.departamentos.some((d) => d.alimentos.some((x) => x.n === v.alimento && x.nota === 'nov18'));
const porque = (l) => (l.length ? html`<details class="ali-porque"><summary>Por qué ${l.length} departamentos no tienen color</summary><ul>${l.map(([n, m]) => html`<li><b>${n}:</b> ${m}</li>`)}</ul><p>No se estiman: con menos de 3 días de precio, el promedio del mes no es confiable.</p></details>` : '');
const selector = (doc, v) => html`<label class="ali-elige">Ver en el mapa <select name="vista">${vistas(doc).map((x) => html`<option value="${x.id}" ${x.id === v.id ? html`selected` : ''}>${x.nombre}</option>`)}</select></label>`;

function mapa(e) {
  const { doc, geo } = e, v = vistas(doc).find((x) => x.id === e.elegida) ?? vistas(doc)[0], c = capa(doc, v, e.marcado), [que, unidad] = titulo(v);
  const dibujo = geo.pais ? mapaPais(c, geo.pais) : html`<p class="tb-vacio">${geo.falla ? `No llegó el mapa (${geo.falla}). Las tablas están completas.` : 'Cargando el mapa…'}</p>`;
  const alto = [...c.deptos].sort((a, b) => b[1].tramo - a[1].tramo)[0];
  return {
    junto: html`<span class="ali-mandos">${selector(doc, v)}${v.id ? html`<button type="button" class="tb-btn" data-vista="">Mapa general</button>` : ''}</span>`,
    cuerpo: html`<h3 class="ali-capa">${que}</h3><p class="tb-nota">${unidad}</p><div class="tb-mapa-caja">${dibujo}</div>${leyenda(v)}<p class="tb-nota">${NOTA[v.tipo](doc, v)}</p>${porque(sinColor(doc, v))}`,
    resumen: () => (alto ? [[DEP_NAMES[alto[0]], alto[1].dice]] : [['Sin dato', que]]),
  };
}

// --- Alimentos que más subieron ----------------------------------------------------------------------------------------------

/** «+1 %, sube en 9 de 16»; «mixto, sube en 6, baja en 5». */
function semana(s) {
  if (!s) return SIN;
  const [palabra, cuantos] = semanaDicha(s);
  return html`${palabra ? html`<span>${palabra}</span>` : cambio(s.cambio)}<small>${cuantos}</small>`;
}
/** Cómo se llega a cada columna, con un alimento de verdad: «mediana» sola no la entiende todo el mundo. */
function comoLeer({ ejemplo: j, alimentos: l }) {
  const x = j && l.find((a) => a.n === j.alimento);
  if (!x) return '';
  const [barata, mitad, cara] = j.extremos;
  return html`<details class="ali-porque"><summary>Cómo se calcula, con el ejemplo de ${x.n.toLowerCase()}</summary>
    <p><b>Precio:</b> se promedia el kilo en cada ciudad y se ordenan las ${j.ciudades}, de ${barata[0]} (${soles(barata[1])}) a ${cara[0]} (${soles(cara[1])}). Se muestra la que queda en la mitad: ${mitad[0]}, ${soles(x.precio)}.</p>
    <p><b>Mes y año:</b> se calcula cuánto cambió cada ciudad y se muestra el cambio que queda en la mitad: ${lista([x.mes, x.anual].filter((v) => v !== null).map((v) => pct(v)))}. No es la resta entre dos precios de esta tabla.</p>
    <p><b>Semana:</b> lo mismo por departamento, solo con los que reportaron en las dos semanas. «Mixto»: más de la mitad cambió, pero unos subieron y otros bajaron.</p></details>`;
}
const ast = (x) => (x.nota === 'nov18' ? html`<span title="Frente al 18 al 30 de noviembre">*</span>` : '');
function alimentos({ doc, ahora }) {
  const van = new Set(vistas(doc).map((v) => v.alimento)), nombre = (x) => (van.has(x.n) ? comparar(vistaDe({ alimento: x.n }), '', x.n) : x.n);
  const fila = (x) => html`<tr><th scope="row">${nombre(x)}</th><td>${semana(x.semana)}</td><td><b>${cambio(x.mes)}</b>${ast(x)}</td><td>${cambio(x.anual)}</td><td>${x.precio === null ? SIN : precio(x.precio)}</td></tr>`;
  return {
    junto: '', resumen: () => doc.alimentos.slice(0, 3).map((x) => [x.n, x.mes === null ? 'sin dato' : `${pct(x.mes)} en el mes`]),
    cuerpo: html`<p class="tb-nota">Mercados minoristas de ${doc.ciudades} ciudades, hasta el ${fechaCorta(fuente(doc, 'precio').datosHasta)}. No es un promedio de todo el Perú. Del mayor al menor aumento del mes.</p>${comoLeer(doc)}
      <div class="ali-corre" role="region" tabindex="0" aria-label="Alimentos, del que más subió al que menos"><table class="tb-tabla ali-tabla"><thead><tr><th scope="col">Alimento</th><th scope="col">Semana<small>frente a la anterior</small></th><th scope="col">Mes<small>dic frente a nov</small></th><th scope="col">Año<small>frente a dic anterior</small></th><th scope="col">Precio<small>S/ por kg</small></th></tr></thead><tbody>${doc.alimentos.map(fila)}</tbody></table></div>
      <p class="tb-nota">* Frente al 18 al 30 de noviembre: la serie empieza ahí. ${deCuando(doc, 'carnes', ahora)}</p>`,
  };
}

/** Las tres secciones, como las pide la vista de la persona (docs/tablero/subpestanas.md). */
export const secciones = (e, visibles) => ({ 'ali-criticas': criticas(e, visibles), 'ali-mapa': mapa(e), 'ali-alimentos': alimentos(e) });
export const titular = ({ doc, ahora }) => { const f = fuente(doc, 'precio'); return html`${frase(doc)}${vigente(f, ahora) ? '' : html` <span class="ali-viejo">Al ${fechaCorta(f.datosHasta)}, sin actualizar desde entonces.</span>`}`; };

// --- Un departamento --------------------------------------------------------------------------------------------------------

const NOTAS = { pocos: 'pocos días' };
const delMes = (x) => (NOTAS[x.nota] ? html`<small>${NOTAS[x.nota]}</small>` : html`${cambio(x.mes)}${ast(x)}`);
const filaDe = (x) => html`<tr><th scope="row">${x.n}</th><td>${delMes(x)}</td><td>${cambio(x.anual)}</td><td>${x.precio === null ? SIN : precio(x.precio)}</td></tr>`;
const precios = (d) => (d.alimentos.length ? html`<div class="ali-corre" role="region" tabindex="0" aria-label="Precios de ${DEP_NAMES[d.codigo]}"><table class="tb-tabla ali-tabla"><thead><tr><th scope="col">Alimento</th><th scope="col">Mes<small>dic frente a nov</small></th><th scope="col">Año<small>frente a dic anterior</small></th><th scope="col">Precio<small>S/ por kg</small></th></tr></thead><tbody>${d.alimentos.map(filaDe)}</tbody></table></div>` : html`<p>${motivo(d)[0].toUpperCase()}${motivo(d).slice(1)}.</p>`);
const cultivos = (l) => html`<ul class="ali-lista">${l.map(([n, v]) => html`<li><b>${n}</b> ${cambio(v, -1)}</li>`)}</ul>`;
const produccion = (p) => (p ? html`<p>En conjunto, <b>${cambio(p.cambio, -1)}</b> frente a los mismos meses del año anterior, a precios constantes. Preliminar.</p><div class="ali-dos"><div><h4>Los que más restaron</h4>${cultivos(p.baja)}</div><div><h4>Los que más sumaron</h4>${cultivos(p.sube)}</div></div>` : html`<p>El MIDAGRI no trae su producción.</p>`);

export function departamento({ doc, depto, ahora }) {
  const d = doc.departamentos.find((x) => x.codigo === depto), p = puntos(d), orden = [...doc.departamentos].sort((a, b) => DEP_NAMES[a.codigo].localeCompare(DEP_NAMES[b.codigo], 'es'));
  return html`<header class="ali-cab"><h2 tabindex="-1">${DEP_NAMES[depto]}</h2><label>Departamento <select name="depto">${orden.map((x) => html`<option value="${x.codigo}" ${x === d ? html`selected` : ''}>${DEP_NAMES[x.codigo]}</option>`)}</select></label>
    <span class="tb-nota">${p === null ? `sin puntaje: ${d.falta ? motivo(d) : 'falta el precio de un año atrás o su producción'}` : `${p} puntos de 100 en el mapa general`}</span></header>
    <div class="ali-fichas"><section class="tb-panel ali-ficha"><h3>Precio al consumidor de los alimentos</h3>${precios(d)}<p class="tb-pie">${deCuando(doc, 'precio', ahora)}</p></section>
    <section class="tb-panel ali-ficha"><h3>Producción agrícola de alimentos</h3>${produccion(d.produccion)}<p class="tb-pie">${deCuando(doc, 'produccion', ahora)}</p></section></div>`;
}

// --- Cómo se calcula ----------------------------------------------------------------------------------------------------------

export const metodo = (doc) => html`<details class="ali-metodo"><summary>Cómo se elige y se calcula, y de dónde sale</summary><dl>
  <dt>Variaciones críticas</dt><dd>Precio: las dos mayores alzas del mes, de ciudades y alimentos distintos, desde 30\u00a0%, con 5 registros o más en cada mes y confirmadas al por mayor con 20\u00a0% o más. Carne: la mayor alza del mes, desde 20\u00a0% y con 5 días o más en cada mes. Lima: el alimento de 10 000 toneladas o más que más cayó en un año, desde 15\u00a0%. Si nada llega, la tarjeta no sale.</dd>
  <dt>Costo de comer lo básico</dt><dd>Básico es lo que comió en 15 días al menos la mitad de los hogares del departamento. Los kilos por persona al mes de cada uno, por su precio, se suman y se comparan con noviembre usando los mismos kilos. Hace falta el precio de al menos 4 de cada 5. Crítico desde ${CRITICO}\u00a0%, en vigilancia desde ${VIGILA}\u00a0%. El Programa Mundial de Alimentos llama «alto» a un alza de 10\u00a0% o más de un mes a otro en el costo de una canasta. Los soles suponen que se come en casa lo mismo que en 2025. No es la canasta básica del INEI.</dd>
  <dt>Básico en riesgo y básico sin reporte</dt><dd>En riesgo: lo come la mitad de los hogares del Perú o más, sube 10\u00a0% o más en el mes y a Lima llega 5\u00a0% menos o peor. Sin reporte: tuvo precio en noviembre y ninguno en diciembre, en una ciudad que sí reporta otros alimentos; avisa para verificar y no prueba que falte.</dd>
  <dt>Mapa general</dt><dd>${regla(doc)}</dd>
  <dt>Mapa de un alimento</dt><dd>El cambio del mes en cada departamento; si tiene varias ciudades con precio, la que queda en la mitad. Entran los alimentos con ese dato en cinco departamentos o más.</dd>
  <dt>Producción</dt><dd>Solo cultivos para comer: sin los de exportación o industria (aceituna, arándano, café, cacao, espárrago, algodón), sin pastos y sin crianza.</dd>
  <dt>Fuentes</dt><dd>${doc.fuentes.map((f) => html`${enlace(f.url, f.institucion)} (al ${fechaConAno(f.datosHasta, Date.now())}). `)}</dd></dl>
  <p>Es una foto extraída el ${fechaCorta(doc.extraido)}: diciembre sigue abierto y sus promedios pueden cambiar.</p></details>`;
