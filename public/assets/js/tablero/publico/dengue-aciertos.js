// «¿Cuánto acierta?»: la prueba con los años pasados y, desde que haya periodos terminados, lo dicho contra lo que pasó.
import { html } from '../../lib/dom.js';
import { fechaCorta } from '../tiempo.js';
import { brote } from './dengue-pie.js';
import { cien, deCien, enumera, menor, miles, parte, puntos } from './dengue-textos.js';

const QUIENES = [['modelo', 'Este modelo'], ['mapa', 'Mapa de casos de 4 semanas'], ['mapaDos', 'Mapa de casos de 2 semanas'], ['tope', 'Lo máximo posible']];
const MAS = 'Más casos: parte de los casos del país que cayó en los distritos de esa lista';
const cuenta = (n, uno, varios) => `${miles(n)} ${n === 1 ? uno : varios}`;

const barra = (n, clase) => html`<svg class="den-barra" viewBox="0 0 100 10" preserveAspectRatio="none" aria-hidden="true"><rect class="den-riel" width="100" height="10"/><rect class="${clase}" width="${n}" height="10"/></svg>`;

/** Una medida en barras que también es tabla. ``m``: {modelo, mapa, mapaDos, tope} entre 0 y 1; lo que sea null no sale. */
export function comparacion(titulo, m) {
  const van = QUIENES.filter(([k]) => cien(m[k]) !== null);
  return html`<table class="den-barras"><caption>${titulo}</caption><tbody>${van.map(([k, n]) => html`<tr class="den-de-${k}"><th scope="row">${n}</th>
    <td>${barra(100 * m[k], k === 'modelo' ? 'den-relleno' : 'den-relleno-otro')}</td><td class="den-num">${parte(m[k])}</td></tr>`)}</tbody></table>`;
}

const tabla = (nombre, columnas, filas, titulo = '') => html`<div class="den-marco" role="region" tabindex="0" aria-label="${nombre}"><table class="tb-tabla den-anios">
  ${titulo ? html`<caption>${titulo}</caption>` : ''}<thead><tr>${columnas.map((c) => html`<th scope="col">${c}</th>`)}</tr></thead>
  <tbody>${filas.map(([de, ...x]) => html`<tr><th scope="row">${de}</th>${x.map((c) => html`<td>${c}</td>`)}</tr>`)}</tbody></table></div>`;

const mapas = (m) => `${parte(m.mapa)} y ${parte(m.mapaDos)}`;

/** En qué años el modelo le ganó por 10 puntos o más al mejor de los dos mapas en «puede empezar», y en cuáles no le ganó. */
export function porAnioGana(porAnio) {
  const van = Object.entries(porAnio).map(([a, x]) => [a, x.publicada.modelo - Math.max(x.publicada.mapa, x.publicada.mapaDos)]);
  return { claro: van.filter(([, d]) => d >= 0.1).map(([a]) => a), no: van.filter(([, d]) => d <= 0).map(([a]) => a) };
}

function repartida(porAnio) {
  const { claro, no } = porAnioGana(porAnio);
  const dice = [claro.length && `Pasó de 10 puntos en ${enumera(claro)}`, no.length && `no hubo ventaja en ${enumera(no)}`].filter(Boolean).join('; ');
  return dice && html` No es pareja: ${dice[0].toLowerCase() + dice.slice(1)}.`;
}

function pasado(p) {
  const q = p.publicada;
  return html`<section class="tb-panel"><h2>En los años pasados</h2>
    <p class="den-intro">De ${p.desde} a ${p.hasta}, cada año se pronosticó solo con lo que se sabía antes: ${p.origenes} fechas, ${miles(p.casos)} casos y ${p.inicios} brotes que empezaron. Se compara con lo que haría cualquiera sin modelo: mirar los distritos con más casos. ${brote}</p>
    <div class="den-dos">${comparacion(MAS, p.alto['50'])}
    ${comparacion('Puede empezar: parte de los brotes que empezaron en esa lista', { modelo: q.parte[0], mapa: q.mapa[0], mapaDos: q.mapaDos[0] })}</div>
    <ul><li><b>Para saber dónde habrá más casos, un mapa de casos sirve casi igual.</b> La ventaja del modelo es de ${puntos(p.diferencia.alto50.mapa)} sobre el mapa de 4 semanas y de ${puntos(p.diferencia.alto50.mapaDos)} sobre el de 2. Los mapas se miden con tantos distritos como tuvo la lista ese día: entre ${p.alto50PorFecha.menos} y ${p.alto50PorFecha.mas}.</li>
    <li><b>Para saber dónde puede empezar un brote, el modelo ayuda más.</b> La ventaja es de ${puntos(q.ventaja.mapa)} sobre el mapa de 4 semanas y de ${puntos(q.ventaja.mapaDos)} sobre el de 2, marcando el mismo número de distritos.${repartida(p.porAnio)}</li>
    <li><b>Una marca no es una certeza.</b> Un brote empezó en ${deCien(q.empezaron)} marcados. La lista cambia de largo: la mitad de las fechas tuvo ${q.porFecha.mediana} distritos o menos, y la más larga, ${q.porFecha.mas}.</li>
    <li>Como pronóstico entero, su error es ${menor(p.error.contraRepetir)} que el de repetir los casos de las últimas cuatro semanas.</li>
    <li><b>Cuando un brote crece muy rápido, los números se quedan cortos.</b> Use el orden y el rango, no la cifra sola.</li>
    <li>En la realidad cabe esperar algo menos: la prueba simula el atraso con que llegan los casos, y la forma del modelo se eligió mirando esos mismos años.</li></ul></section>`;
}

const porAnio = (p) => html`<section class="tb-panel"><h2>Año por año</h2>${tabla('Aciertos año por año',
  ['Año', 'Casos en las fechas probadas', 'Más casos: modelo', 'Mapas de 4 y de 2 semanas', 'Brotes que empezaron', 'Puede empezar: modelo', 'Mapas de 4 y de 2 semanas'],
  Object.entries(p.porAnio).map(([a, x]) => [a, miles(x.casos), parte(x.alto['50'].modelo), mapas(x.alto['50']), x.inicios, parte(x.publicada.modelo), mapas(x.publicada)]))}</section>`;

/** ``i``: el lugar de la banda; llega hasta donde empieza la que sigue. */
const casos = (b, i, todas) => (i === todas.length - 1 ? `${miles(b.desde)} o más` : b.desde ? `De ${miles(b.desde)} a ${miles(todas[i + 1].desde - 1)}` : `Menos de ${miles(todas[1].desde)}`);

const banda = (b) => (b.hasta === 1 ? `${cien(b.desde)} % o más` : `De ${cien(b.desde)} a ${cien(b.hasta)} %`);

const probabilidades = (p) => html`<section class="tb-panel"><h2>Qué quiere decir cada número</h2><div class="den-dos">${tabla('Probabilidades y brotes que empezaron',
  ['El modelo decía', `Marcas en ${p.origenes} fechas`, 'Empezó un brote en'],
  p.probabilidad.filter((b) => b.desde >= p.publicada.desdeP).map((b) => [banda(b), miles(b.marcados), deCien([b.empezaron / b.marcados, ...b.intervalo])]),
  'Probabilidad de un brote. La página muestra lo que pasó, no lo que el modelo decía')}
  ${tabla('Rangos y casos que hubo', ['Casos esperados', 'Pronósticos', 'Lo que hubo cayó dentro del rango'],
    p.rango.map((r, i, x) => [casos(r, i, x), miles(r.n), deCien(r.cobertura)]), 'Rango de los casos esperados. Tendría que cumplirse en 80 de cada 100')}</div></section>`;

const renglon = (u) => [`Semana ${u.semana[1]} de ${u.semana[0]}`, miles(u.casos), parte(u.alto50.modelo), mapas(u.alto50), u.marcados, u.inicios, u.encontrados.modelo, `${u.encontrados.mapa} y ${u.encontrados.mapaDos}`];

/** Lo que hay que saber para no leer de más en pocas listas: se repiten los brotes, y los mapas del registro ven menos. */
const reparos = html`<p class="den-nota">Sale una lista por semana y cada una mira cuatro, así que un mismo brote se cuenta, en promedio, dos o tres veces. Los mapas de este registro no ven los conteos de 1 a 4 personas. En las pruebas, verlos les dio 1,2 puntos más de los brotes (el de 4 semanas) y 2,4 (el de 2): réstelos de la ventaja del modelo.</p>`;

const perdidas = (n) => (n ? ` ${cuenta(n, 'lista no se pudo comprobar', 'listas no se pudieron comprobar')}: faltó alguna de sus semanas.` : '');

function vivo(v) {
  if (!v.comprobadas) {
    const hay = v.emitidas === 1 ? 'Hay 1 lista guardada, que ya no se puede cambiar.' : `Hay ${v.emitidas} listas guardadas, que ya no se pueden cambiar.`;
    return html`<section class="tb-panel"><h2>Lo dicho contra lo que pasó</h2><p class="den-intro"><b>Aún sin comprobar.</b> ${hay}${v.proximaComprobacion ? ` La primera se podrá comprobar desde el ${fechaCorta(v.proximaComprobacion)}, cuando terminen sus cuatro semanas y lleguen los casos.` : ''}${perdidas(v.perdidas)}</p></section>`;
  }
  return html`<section class="tb-panel"><h2>Lo dicho contra lo que pasó</h2>
    <p class="den-intro">${cuenta(v.comprobadas, 'lista comprobada', 'listas comprobadas')} de ${v.emitidas}. En «Puede empezar» se marcaron ${cuenta(v.marcados, 'distrito', 'distritos')} y empezaron ${cuenta(v.inicios, 'brote', 'brotes')} en el país, contando los repetidos.${v.dentroDelRango === null ? '' : ` En ${cuenta(v.conRango, 'pronóstico', 'pronósticos')} con rango, lo ocurrido cayó dentro ${cien(v.dentroDelRango)} de cada 100 veces; se esperaban casi 80.`}${perdidas(v.perdidas)}</p>
    <div class="den-dos">${comparacion(MAS, v.alto50)}${v.inicios ? comparacion('Puede empezar: parte de los brotes que empezaron en esa lista', v.entra) : ''}</div>${reparos}
    ${tabla('Las últimas listas comprobadas', ['Lista de la', 'Casos que hubo', 'Más casos: modelo', 'Mapas de 4 y de 2 semanas', 'Distritos marcados', 'Brotes que empezaron', 'Encontró el modelo', 'Los mapas de 4 y de 2 semanas'], v.ultimas.map(renglon), 'Las últimas listas comprobadas')}</section>`;
}

export const aciertos = ({ pasado: p, vivo: v }) => html`${vivo(v)}${pasado(p)}${probabilidades(p)}${porAnio(p)}`;
