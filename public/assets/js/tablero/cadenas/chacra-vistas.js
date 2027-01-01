// «En la chacra», dibujado: un termómetro por provincia con una raya en lo que aguanta el cultivo; lo que pasa de ahí va en naranja. De la papa, a la salida del
// termómetro, el tubo de lo que rinde la hectárea según estudios. Todo es texto: no mide la página.
import { html } from '../../lib/dom.js';
import { fechaCorta, MES } from '../tiempo.js';
import { sePasa } from './chacra-modelo.js';
import { conMas, conZona, contraSuLimite, filaEnVoz, grados, mesDe, rinde, suLimite, titularDeMeses } from './chacra-dice.js';
import { meses as ejeDeMeses } from './origen-semanas.js';
import { enlace } from '../piezas.js';

const oculto = (x) => html`<span class="visually-hidden">${x}</span>`, pct = (v) => `${v.toFixed(2)}%`;
/** Un termómetro chico: marca el alimento o el lugar donde hace más calor del que aguanta. El triángulo es de las vías. */
export const CALOR = html`<svg class="cha-calor" viewBox="0 0 24 24" aria-hidden="true"><path class="cha-calor-v" d="M9 13V5a3 3 0 0 1 6 0v8a5 5 0 1 1-6 0Z"/><path class="cha-calor-l" d="M12 8v9"/></svg>`;

// --- Un termómetro ------------------------------------------------------------------------------------------------------------

const tramo = (clase, a, b) => (b > a ? html`<rect class="${clase}" x="${pct(a)}" y="6" width="${pct(b - a)}" height="10"/>` : '');
/** ``en``: de grados a por ciento del largo. Gris hasta el límite y naranja desde ahí; claro, lo que pasa también en un año normal. La raya de puntos es lo usual. */
function termometro(x, { limite }, en) {
  const hay = en(x.valor), tope = en(limite), cada = Math.min(hay, Math.max(tope, en(x.usual)));
  return html`<span class="cha-termo" aria-hidden="true"><svg><circle class="${x.sobre > 0 ? 'cha-bulbo cha-sobre' : 'cha-bulbo'}" cx="0" cy="11" r="9"/><rect class="cha-vidrio" x="0" y="4" width="100%" height="14" rx="7"/>${tramo('cha-hay', 0, Math.min(hay, tope))}${tramo('cha-sobre cha-cada', tope, cada)}${tramo('cha-sobre', Math.max(tope, cada), hay)}<line class="cha-usual" x1="${pct(en(x.usual))}" x2="${pct(en(x.usual))}" y1="2" y2="20"/><line class="cha-limite" x1="${pct(tope)}" x2="${pct(tope)}" y1="-40" y2="62"/></svg></span>`;
}
/** El tubo de la hectárea: lleno, lo que rinde en el peor caso del estudio; claro, hasta donde llega en el mejor; lo demás, lo que no da. Con más
 *  calor del que probó ningún estudio no hay peor caso. */
function cosecha({ menos, mas, alMenos }) {
  const peor = alMenos ? 0 : Math.max(0, 100 + mas), mejor = 100 + menos;
  return html`<svg class="cha-tubo" aria-hidden="true"><rect class="cha-vidrio" x="0" y="2" width="100%" height="18" rx="3"/><rect class="cha-da" x="0" y="4" width="${pct(peor)}" height="14"/><rect class="cha-puede" x="${pct(peor)}" y="4" width="${pct(mejor - peor)}" height="14"/></svg>`;
}

// --- Las filas ------------------------------------------------------------------------------------------------------------------

const estado = (x, puesto) => `cha-fila${x.vivo ? '' : ' cha-sin'}${x.lugar === puesto ? ' cha-puesta' : ''}`;
/** ``x``: las cifras del mes que se lee. ``d``: el dibujo, que entre dos meses va por el medio. */
function fila(f, x, d, puesto, en) {
  const con = Boolean(f.regla.pierde), dos = con ? html`<span class="cha-rinde">${cosecha(d)}<i>${x.vivo ? rinde(x) : ''}</i></span>` : html`<span class="cha-seguidas">${x.pasa && x.seguidas ? html`${x.seguidas}<span class="cha-corto"> ${x.seguidas === 1 ? 'semana' : 'semanas seguidas'}</span>` : ''}</span>`; // en una pantalla ancha lo dice la cabeza de la columna
  return html`<li><button type="button" class="${estado(x, puesto)}" data-lugar="${x.lugar}" aria-pressed="${String(x.lugar === puesto)}">${oculto(filaEnVoz(x, f.regla))}<span class="cha-nombre" aria-hidden="true"><b>${x.nombre}</b> <small>${x.zona === x.nombre ? '' : x.zona === 'Lima' ? 'región Lima' : x.zona}</small></span><span class="cha-grados" aria-hidden="true">${grados(x.valor)}</span>${termometro(d, f.regla, en)}<span class="cha-dos" aria-hidden="true">${dos}</span></button></li>`;
}
/** Los grados redondos del termómetro, lejos de la raya del límite y de la columna de al lado para no pisar sus letreros. */
function marcas([lo, hi], limite) {
  const l = [];
  for (let v = Math.ceil(lo / 5) * 5; v < hi - (hi - lo) * 0.05; v += 5) if (Math.abs(v - limite) > (hi - lo) * 0.2) l.push(v);
  return l;
}
/** ``m``: el mes que se lee; ``dibujo``: los lugares como van en el dibujo; ``puesto``: el que se mira. */
export function filas(f, m, dibujo, puesto) {
  const [lo, hi] = f.termometro, en = (v) => (100 * (v - lo)) / (hi - lo), { limite, pierde, etapa } = f.regla;
  return html`<div class="cha-filas${pierde ? ' cha-con-cosecha' : ''}"><div class="cha-cabeza" aria-hidden="true"><svg class="cha-eje">${marcas(f.termometro, limite).map((v) => html`<text x="${pct(en(v))}" y="13">${v}°</text>`)}<text class="cha-eje-limite" x="${pct(en(limite))}" y="13">aguanta ${grados(limite)}</text></svg><span>${pierde ? html`<b>La hectárea rinde</b>, según estudios` : html`<b>Semanas</b> que lo pasa`}</span></div>
    <ul aria-label="Provincias, de la que más se pasa de lo que aguanta a la que menos. ${etapa}">${m.sitios.map((x, k) => fila(f, x, dibujo[k], puesto, en))}</ul></div>`;
}
export const clave = (f) => html`<p class="cad-clave" data-desde="1"><span><i class="cha-c-sobre"></i>más de lo que aguanta</span>${f.momentos.some((m) => m.sitios.some((x) => x.usual > f.regla.limite)) ? html`<span data-desde="2"><i class="cha-c-cada"></i>lo pasa también en un año normal</span>` : ''}<span data-desde="2"><i class="cha-c-usual"></i>lo usual en esas semanas</span>${f.regla.pierde ? html`<span data-desde="2"><i class="cha-c-da"></i>según estudios, la hectárea rinde al menos esto</span><span data-desde="2"><i class="cha-c-puede"></i>o hasta aquí</span>` : ''}${f.momentos.some((m) => m.sitios.some((x) => !x.vivo)) ? html`<span data-desde="2">En gris claro, casi no hay cultivo en esa etapa.</span>` : ''}</p>`;

// --- Los meses de la cosecha ------------------------------------------------------------------------------------------------------

const ALTO = 46;
/** Un botón por mes, tan alto como lo que ese mes se cosecha ahí. En naranja, si sus noches pasaron lo que aguanta. */
export function meses(f, k, lugar) {
  const de = f.momentos.map((m) => m.sitios.find((x) => x.lugar === lugar)), tope = Math.max(...de.map((x) => x?.parte ?? 0), 1);
  const uno = (m, i) => { const x = de[i], alto = (ALTO * (x?.parte ?? 0)) / tope; return html`<button type="button" class="cha-mes" data-mes="${i}" aria-pressed="${String(i === k)}"><small aria-hidden="true">${Math.round(x?.parte ?? 0)}</small><svg height="${ALTO}" aria-hidden="true"><rect class="${x?.pasa ? 'cha-sobre' : 'cha-hay'}" x="0" y="${(ALTO - alto).toFixed(1)}" width="100%" height="${alto.toFixed(1)}"/></svg><b>${MES[Number(m.mes.slice(5)) - 1]}</b>${oculto(x ? `: ${Math.round(x.parte)} de cada 100; ${contraSuLimite(x)}` : '')}</button>`; };
  return html`<div class="cha-meses" role="group" aria-label="Mes en que se cosecha"><p class="cad-rotulo" data-desde="2"><small>${titularDeMeses(f, de.find(Boolean))}</small></p><div class="cha-columnas">${f.momentos.map(uno)}</div></div>`;
}

// --- Las 26 semanas ---------------------------------------------------------------------------------------------------------------

const TIRA = 60;
/** De dónde a dónde va la tira: caben todos los lugares, lo usual y el límite. No cambia al tocar otro lugar. */
function escala({ limite, lugares }) {
  const v = [limite, ...lugares.flatMap((x) => [...x.serie, ...x.usuales])].filter((q) => q !== null), lo = Math.min(...v) - 0.5, hi = Math.max(...v) + 0.5;
  return (q) => TIRA * (1 - (q - lo) / (hi - lo));
}
/** La línea se corta en la semana que no se pudo leer: no la salta. */
const linea = (v, y) => v.map((q, k) => (q === null ? '' : `${k > 0 && v[k - 1] !== null ? 'L' : 'M'}${((100 * (k + 0.5)) / v.length).toFixed(2)} ${y(q).toFixed(1)}`)).join('');
/** Desde cuándo hace ese calor: el promedio de cuatro semanas en cada domingo, contra lo usual y contra lo que aguanta. Sobre la raya no va en naranja: el calor de
 *  cuando el cultivo no estaba en esa etapa no le hizo nada. */
export function historia({ regla }, lugar) {
  const { semanas26: d, limite, lugares } = regla, x = lugares.find((z) => z.lugar === lugar);
  if (!d?.length || !x?.serie) return '';
  const y = escala(regla), en = (q) => pct((100 * y(q)) / TIRA), pasa = x.serie.filter((q) => q !== null && sePasa(q, limite)).length;
  return html`<div class="cha-historia"><p class="cad-rotulo" data-desde="1"><b>${x.nombre}, ${d.length} semanas</b><small>${grados(x.valor)} en las cuatro al ${fechaCorta(d.at(-1))}; suele ser ${grados(x.usual)}. <span data-desde="2">En gris, lo usual.</span></small></p>
    <div class="cha-tira"><svg class="cad-tira" role="img" aria-label="${x.nombre}, del ${fechaCorta(d[0])} al ${fechaCorta(d.at(-1))}: ${pasa} de ${d.length} semanas con más calor del que aguanta. Está en la tabla de semanas, más abajo."><svg viewBox="0 0 100 ${TIRA}" width="100%" height="100%" preserveAspectRatio="none"><path class="cad-usual cha-suele" d="${linea(x.usuales, y)}"/><path class="cad-linea" d="${linea(x.serie, y)}"/></svg><line class="cha-limite" x1="0" x2="100%" y1="${en(limite)}" y2="${en(limite)}"/><text class="cha-aguanta" x="0" y="${en(limite)}" dy="-4">aguanta ${grados(limite)}</text><circle class="cad-punto" cx="${pct((100 * (d.length - 0.5)) / d.length)}" cy="${en(x.valor)}" r="4.5"/></svg>${ejeDeMeses(d)}</div></div>`;
}
/** Las mismas semanas, en números. */
export function semanas({ regla }, lugar) {
  const { semanas26: d, lugares } = regla, x = lugares.find((z) => z.lugar === lugar);
  if (!d?.length || !x?.serie) return '';
  return html`<div class="tb-tabla-marco"><table class="tb-tabla"><caption>${conZona(x)}, semana por semana: promedio de las cuatro semanas que terminan ese día</caption><thead><tr><th scope="col">Al</th><th scope="col">°C</th><th scope="col">Lo usual</th></tr></thead><tbody>${d.map((f, k) => html`<tr><th scope="row">${fechaCorta(f)}</th><td>${x.serie[k] === null ? 's/d' : grados(x.serie[k])}</td><td>${grados(x.usuales[k])}</td></tr>`)}</tbody></table></div>`;
}

// --- El mapa ------------------------------------------------------------------------------------------------------------------------

/** Un punto por provincia: naranja, hace más calor del que aguanta; vacío, no, o ahí casi no hay cultivo en esa etapa. */
export function mapa(pais, { sitios }, puesto) {
  const van = sitios.map((x) => [x, pais.points?.[x.lugar]]).filter(([, p]) => p);
  return html`<svg class="cha-pais" viewBox="0 0 ${pais.width} ${pais.height}" role="img" aria-label="Mapa de las provincias. La lista de al lado dice lo mismo."><g class="cad-deptos">${pais.departments.map((d) => html`<path d="${d.d}"/>`)}</g>
    ${van.map(([x, [cx, cy]]) => html`<circle class="cha-punto${x.vivo && x.pasa ? ' cha-sobre' : ''}${x.lugar === puesto ? ' cha-punto-si' : ''}" cx="${cx}" cy="${cy}" r="${x.lugar === puesto ? 20 : 14}"/>`)}</svg>`;
}

// --- La tabla -----------------------------------------------------------------------------------------------------------------------

export function tabla(f, m) {
  const con = Boolean(f.regla.pierde);
  return html`<div class="tb-tabla-marco"><table class="tb-tabla"><caption>${f.nombre}: temperatura de cada provincia${m.mes ? `, para lo que se cosecha en ${mesDe(m.mes)}` : ', últimas cuatro semanas'}</caption><thead><tr><th scope="col">Provincia</th><th scope="col">°C</th><th scope="col">Lo usual</th><th scope="col">Aguanta</th><th scope="col">Diferencia</th><th scope="col">${con ? 'La hectárea rinde' : 'Semanas seguidas que lo pasa'}</th></tr></thead><tbody>${m.sitios.map((x) => html`<tr><th scope="row">${conZona(x)}</th><td>${grados(x.valor)}</td><td>${grados(x.usual)}</td><td>${grados(f.regla.limite)}</td><td>${conMas(x.sobre)}</td><td>${con ? rinde(x) : x.seguidas}</td></tr>`)}</tbody></table></div>`;
}
/** Las otras etapas del mismo cultivo: cuánto aguanta y qué pasa. */
export function etapas(f) {
  const l = [f.regla, ...f.otras];
  return html`<div class="tb-tabla-marco"><table class="tb-tabla"><caption>Cuánto aguanta ${f.nombre.toLowerCase()}, en cada etapa</caption><thead><tr><th scope="col">Etapa</th><th scope="col">Aguanta</th><th scope="col">Qué pasa</th><th scope="col">Estudio</th></tr></thead><tbody>${l.map((r) => html`<tr><th scope="row">${r.etapa}</th><td>${suLimite(r)}</td><td>${r.quePasa}</td><td>${enlace(r.estudio.url, r.estudio.cita)} (${r.estudio.lugar})</td></tr>`)}</tbody></table></div>`;
}
