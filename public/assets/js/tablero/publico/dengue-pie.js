// Lo que rodea a las listas de dengue y a sus aciertos: si todavía sirven, quién las hace, qué quieren decir y de dónde salen.
import { html } from '../../lib/dom.js';
import { enlace } from '../piezas.js';
import { fechaCorta } from '../tiempo.js';
import { caduca, cien } from './dengue-textos.js';

const NORMA = 'https://cdn.www.gob.pe/uploads/document/file/8371925/6965655-nts-n-230-minsa-cdc-2025.pdf';

/** Las advertencias, antes que nada: si ya venció y lo que avisó el programa. */
export const cabeza = (doc, ahora) => html`${caduca(doc, ahora) ? html`<p class="den-aviso"><b>No use la lista para decidir hoy.</b> ${caduca(doc, ahora)}</p>` : ''}
  ${doc.avisos.map((a) => html`<p class="den-aviso">${a.texto}</p>`)}`;

export const autoria = (doc) => html`<b>Es un pronóstico del Observatorio ENSO Perú, no un aviso oficial del MINSA.</b> Usa los casos que el CDC Perú había recibido hasta el ${fechaCorta(doc.corte)}.`;

export const brote = html`<b>Aquí, «brote» es llegar a 30 casos o más en cuatro semanas</b> donde había menos de 10. Es la medida de esta página. El MINSA lo define sin esa cifra: el incremento o la aparición inusual de casos en un área y un periodo (${enlace(NORMA, 'NTS 230, numeral 5.1.5; PDF de 21 MB')}).`;

const fuentes = (doc) => html`<h3>Fuentes</h3><ul class="den-fuentes">${doc.fuentes.map((f) => html`<li>${enlace(f.url, f.nombre)}. ${f.que}${f.id === 'censo' ? ' Los porcentajes son un cálculo propio.' : ''}</li>`)}
  <li>Límites de los distritos: INDECI (GEOSINPAD).</li></ul>
  <p>Modelo ${doc.modelo.id}, ajustado con las ${doc.modelo.ajustadoCon}.</p>`;

export const pieDeAciertos = (doc) => html`<footer class="den-pie">${fuentes(doc)}</footer>`;

export function pie(doc) {
  const { publicada, rango } = doc.acierto.pasado, cumple = rango.map((r) => cien(r.cobertura[0]));
  return html`<footer class="den-pie"><h3>Lo que hay que saber antes de usarla</h3><ul>
  <li><b>Los casos son los confirmados y probables.</b> Los de las dos últimas semanas siguen llegando; el modelo lo compensa.</li>
  <li><b>El distrito es donde probablemente se contagió la persona</b>, no donde vive ni donde se atendió.</li>
  <li><b>Mire el rango, no la cifra sola.</b> En las pruebas, lo ocurrido cayó dentro entre ${Math.min(...cumple)} y ${Math.max(...cumple)} de cada 100 veces. Cuando un brote crece muy rápido, el modelo se queda corto.</li>
  <li>${brote}</li>
  <li><b>Estar fuera de las listas no es estar libre de dengue.</b> En las pruebas, ${100 - cien(publicada.parte[0])} de cada 100 brotes empezaron en un distrito que no estaba en «Puede empezar un brote».</li>
  <li><b>El agua no ordena las listas.</b> Se probó y no mejoró el pronóstico por distrito. Sale para saber qué revisar al llegar. «Tienen que guardar agua» son las viviendas sin red ni pilón, con cisterna, o con un servicio que no es diario o dura seis horas o menos, según el censo de 2025.</li>
  <li><b>No está probado que ordenar distritos evite casos.</b> Lo probado es dónde caen.</li>
  <li>Aquí no hay muertes, y los conteos de 1 a 4 personas no se muestran: «12 o más» quiere decir que alguna semana tuvo tan pocos.</li></ul>
  ${fuentes(doc)}</footer>`;
}
