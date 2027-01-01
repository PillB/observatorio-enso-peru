// La lista de alimentos de «Alimentos»: qué subió más, qué deja de llegar y las columnas que cada persona elige. Solo dibuja.
import { html } from '../../lib/dom.js';
import { suRuta } from '../cadenas/entrada.js';
import { fmtNumber } from '../../lib/format.js';
import { fechaCorta } from '../tiempo.js';
import { ENVASE } from './alimentos-costo.js';
import { cambio, comparar, deCuando, enMercados, fuente, SIN } from './alimentos-ficha.js';
import { clave, diaDe, lista, pct, precio, soles, vistaDe, vistas } from './alimentos-modelo.js';
import { dice, esDelMes } from './alimentos-periodos.js';

/** Un promedio de ciudades (de departamentos si solo está la foto), con un decimal porque en una semana se mueve poco. Cuántos suben y bajan sale al pasar el puntero. */
function semana(s, x) {
  if (!s) return SIN;
  const cuantos = `Sube en ${s.suben} ${s.donde ?? (enMercados(x) ? 'mercados' : 'departamentos')}, baja en ${s.bajan} e igual en ${s.de - s.suben - s.bajan}, de ${s.de} con dato en las dos semanas`;
  return html`<span title="${cuantos}">${cambio(s.cambio, 1, 1)}</span>`;
}
/** Cómo se llega a cada columna, con un alimento de verdad: «mediana» sola no la entiende todo el mundo. */
function comoLeer({ ejemplo: j, alimentos: l }) {
  const x = j && l.find((a) => a.n === j.alimento);
  if (!x) return '';
  const [barata, mitad, cara] = j.extremos;
  return html`<details class="ali-porque" data-metodo><summary>Cómo se calcula, con el ejemplo de ${x.n.toLowerCase()}</summary>
    <p data-desde="3"><b>Precio:</b> se promedia el kilo en cada ciudad y se ordenan las ${j.ciudades}, de ${barata[0]} (${soles(barata[1])}) a ${cara[0]} (${soles(cara[1])}). Se muestra la mediana, la ciudad que queda en la mitad: ${mitad[0]}, ${soles(x.precio)}.</p>
    <p data-desde="3"><b>Mes y año:</b> se calcula la variación de cada ciudad y se muestra la mediana, el valor que queda en la mitad: ${lista([x.mes, x.anual].filter((v) => v !== null).map((v) => pct(v)))}. No es la resta entre dos precios de esta tabla.</p>
    ${x.semana ? html`<p data-desde="3"><b>Semana:</b> promedio simple de la variación de ${x.semana.donde === 'ciudades' ? 'las' : 'los'} ${x.semana.de} ${x.semana.donde ?? 'departamentos'} con precio en las dos semanas: ${pct(x.semana.cambio, 1)}. Sube en ${x.semana.suben} y baja en ${x.semana.bajan}.</p>` : ''}</details>`;
}
export const envase = (x) => (ENVASE[x.n] ? html` <small>(${ENVASE[x.n].corto})</small>` : '');
const AST = { nov18: ['*', 'Frente al 18 al 30 de noviembre'], mercados: ['†', 'Los mismos mercados de Lima y Callao en las dos fechas; el año, solo Lima'] };
export const ast = (x) => (AST[x.nota] && x.mes !== null ? html`<span title="${AST[x.nota][1]}">${AST[x.nota][0]}</span>` : '');
/** Dos rankings de la misma lista: lo que más subió de precio y lo que menos está llegando. Lo que no tiene dato va al final, y no como un cero. */
const alFinal = (v, signo) => (v === null || v === undefined ? Infinity : signo * v);
export const ORDENES = { precio: ['Lo que más subió de precio', (x) => alFinal(x.mes, -1)], lima: ['Lo que menos llega a Lima', (x) => alFinal(x.lima?.mes, 1)], anual: ['Lo que más subió en un año', (x) => alFinal(x.anual, -1)], mayor: ['Lo que más subió al por mayor en Lima', (x) => alFinal(x.mayor?.cambio, -1)] };
const ordena = (l, por) => l.map((x) => [ORDENES[por][1](x), x]).sort((a, b) => (a[0] === b[0] ? 0 : a[0] - b[0])).map(([, x]) => x);
/** Sube de precio y llega menos: las dos señales juntas, con los cortes de «básico en riesgo». */
const SUBE = 10, CAE = -5;
const aprieta = (x) => x.mes >= SUBE && x.lima?.mes <= CAE;
const elOrden = (por) => html`<label class="ali-elige">Ordenar por <select name="orden">${Object.entries(ORDENES).map(([id, [dice]]) => html`<option value="${id}" ${id === por ? html`selected` : ''}>${dice}</option>`)}</select></label>`;

const alPorMayor = (doc) => (doc.mayorHasta ? `al ${fechaCorta(doc.mayorHasta)}` : 'sin dato');
/** Las columnas que hay. ``titulo`` y ``bajo``: su cabecera; ``celda``: lo que va en cada fila; ``explica``: qué nota sale al pasar por ella (alimentos-notas.js). */
export const COLUMNAS = {
  semana: { titulo: () => 'Semana', bajo: () => 'frente a la anterior (promedio)', celda: (x) => semana(x.semana, x) },
  mes: { titulo: (doc) => dice(doc).columna, bajo: (doc) => `al ${diaDe(doc, 'precio')}, ${dice(doc).contra}${dice(doc).promedia ? ' (promedio)' : ''}`, explica: 'precio', celda: (x, doc) => html`<b>${cambio(x.mes, 1, dice(doc).promedia ? 1 : 0)}</b>${ast(x)}` },
  anual: { titulo: () => 'Año', bajo: () => 'frente a dic anterior', explica: 'precio', celda: (x) => cambio(x.anual) },
  precio: { titulo: () => 'Precio', bajo: () => 'S/ por kg o envase', explica: 'precio', celda: (x) => (x.precio === null ? SIN : precio(x.precio)) },
  lima: { titulo: () => 'Llega a Lima', bajo: (doc) => `al ${diaDe(doc, 'lima')}, ${dice(doc).id === 'hoy' ? 'frente al mismo día de la semana anterior' : dice(doc).contra}`, explica: 'lima', celda: (x) => cambio(x.lima?.mes, -1) },
  mayor: { titulo: () => 'Al por mayor, Lima', bajo: (doc) => `${alPorMayor(doc)}, ${esDelMes(doc) ? 'frente a 4 sem. antes' : dice(doc).contra}`, explica: 'mayor', celda: (x) => cambio(x.mayor?.cambio) },
  'mayor-precio': { titulo: () => 'Precio al por mayor', bajo: (doc) => `S/ por kg en Lima, ${alPorMayor(doc)}`, explica: 'mayor', celda: (x) => (x.mayor ? precio(x.mayor.precio) : SIN) },
  'lima-anual': { titulo: () => 'Llega a Lima, en un año', bajo: () => 'frente a los mismos días', explica: 'lima', celda: (x) => cambio(x.lima?.anual, -1) },
  toneladas: { titulo: () => 'Toneladas', bajo: (doc) => `que llegaron a Lima, ${esDelMes(doc) ? 'del 1 ' : dice(doc).id === 'hoy' ? '' : '7 días '}al ${diaDe(doc, 'lima')}`, explica: 'lima', celda: (x) => (x.lima ? fmtNumber(x.lima.toneladas) : SIN) },
  suben: { titulo: () => 'Dónde sube', bajo: () => 'ciudades con alza, de las que tienen precio', explica: 'precio', celda: (x) => (cuantas(x) ? html`${cuantas(x).suben} de ${cuantas(x).de}` : SIN) },
  produccion: { titulo: () => 'Producción', bajo: () => 'ene a oct, frente al año anterior', celda: (x) => cambio(x.produccion?.cambio, -1) },
};
const cuantas = (x) => x.mueve ?? x.semana;
/** Las de siempre. En un periodo de días, «Semana» repetiría la del periodo: ahí va el precio al por mayor en Lima, que llega casi a diario. */
export const deSiempre = (doc) => [dice(doc).promedia ? 'mayor' : 'semana', 'mes', 'anual', 'precio', 'lima'];
export const CABEN_COLUMNAS = 7;
const TOPE_CORTO = 3;

function alPie(doc, ahora) {
  const pescado = `† Pescado: solo Lima y Callao publican precio${esDelMes(doc) ? '; el año, solo Lima' : ''}. `;
  return html`${esDelMes(doc) ? html`* Frente al 18 al 30 de noviembre: la serie empieza ahí. ${deCuando(doc, 'carnes', ahora)}. ` : ''}${pescado}${deCuando(doc, 'pescado', ahora)}`;
}
const limaFrente = (doc) => (esDelMes(doc) ? `toneladas del 1 al ${fechaCorta(fuente(doc, 'lima').datosHasta)}, frente a los mismos días de noviembre` : `toneladas ${dice(doc).id === 'hoy' ? 'del' : 'de los 7 días al'} ${fechaCorta(fuente(doc, 'lima').datosHasta)}, ${dice(doc).id === 'hoy' ? 'frente al mismo día de la semana anterior' : dice(doc).frente}`);
export function alimentos({ doc, ahora, orden = 'precio', columnas = null }) {
  const van = new Set(vistas(doc).map((v) => v.alimento)), nombre = (x) => (van.has(x.n) ? comparar(vistaDe({ alimento: x.n }), '', x.n) : x.n), l = ordena(doc.alimentos, orden), cols = (columnas ?? deSiempre(doc)).map((id) => COLUMNAS[id]);
  const fila = (x) => html`<tr><th scope="row">${nombre(x)}${envase(x)}${suRuta(x.n)}${enMercados(x) ? html` <small>Lima y Callao</small>` : ''}${aprieta(x) ? html` <small class="ali-aprieta">sube y llega menos</small>` : ''}</th>${cols.map((c) => html`<td ${c.explica ? html`data-explica="alimentos:${c.explica}-${clave(x.n)}"` : ''}>${c.celda(x, doc)}</td>`)}</tr>`;
  const deLinea = { precio: (x) => (x.mes === null ? 'sin dato' : `${pct(x.mes)} ${dice(doc).enEl}`), lima: (x) => (x.lima ? `${pct(x.lima.mes)} de ingreso a Lima` : 'sin dato'), anual: (x) => (x.anual === null ? 'sin dato' : `${pct(x.anual)} en un año`), mayor: (x) => (x.mayor ? `${pct(x.mayor.cambio)} al por mayor en Lima` : 'sin dato') }[orden];
  return {
    junto: elOrden(orden), resumen: () => l.slice(0, TOPE_CORTO).map((x) => [x.n, deLinea(x)]),
    cuerpo: html`<p class="tb-nota" data-desde="1">Precio: mercados minoristas de ${doc.ciudades} ciudades, hasta el ${fechaCorta(fuente(doc, 'precio').datosHasta)}. Llega a Lima: ${limaFrente(doc)}. <button type="button" class="tb-link" data-personalizar="columnas">Elegir columnas</button></p>${comoLeer(doc)}
      <div class="ali-corre" role="region" tabindex="0" aria-label="Alimentos. ${ORDENES[orden][0]}, primero"><table class="tb-tabla ali-tabla"><thead><tr><th scope="col">Alimento</th>${cols.map((c) => html`<th scope="col">${c.titulo(doc)}<small>${c.bajo(doc)}</small></th>`)}</tr></thead><tbody>${l.map(fila)}</tbody></table></div>
      <p class="tb-nota" data-desde="1">${alPie(doc, ahora)}</p>`,
  };
}
