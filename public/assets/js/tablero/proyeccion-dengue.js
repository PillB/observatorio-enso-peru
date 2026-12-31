// La proyección de los casos de dengue del país, en la ventana de su número. Primero el rango, porque es lo que se probó; el valor central va después. Se prende y se
// apaga con su botón, y el navegador lo recuerda. Cómo se calcula y con qué se probó: docs/tablero/dengue.md, «La proyección del país».
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { caduca } from './publico/dengue-textos.js';
import { rangoDeDias } from './tiempo.js';

/** Los números que la llevan: el dengue desde noviembre y el del año. */
const LA_LLEVAN = ['dengue', 'dengue-anio'];
const n = (x) => fmtNumber(x);

/** Por qué hoy no hay; ``null`` si la hay. Nunca falta en silencio. */
function falta(doc, ahora) {
  if (doc === undefined) return 'Cargando…';
  if (!doc) return 'No llegó el documento del pronóstico.';
  if (caduca(doc, ahora)) return 'El pronóstico no se ha actualizado y sus semanas ya no sirven.';
  if (doc.pais?.proyeccion) return null;
  return doc.pais?.sinProyeccion ? `Hoy no se puede dar: ${doc.pais.sinProyeccion}.` : 'La última corrida del pronóstico todavía no la trae.';
}

const enCien = (parte) => Math.round(100 * parte);
/** Lo que se dice de ella, en orden de lo que cambia una decisión. */
function dice({ pais, periodo, avisos }) {
  const { esperado, rango, prueba, segundoMes, sinPrecedente } = pais.proyeccion, fallo = avisos.find((a) => a.codigo === 'den-proyeccion-fuera');
  return html`<p class="tb-proyecta-rango"><b>Entre ${n(rango[0])} y ${n(rango[1])} casos</b> del ${rangoDeDias(periodo).replace('–', ' al ')}. El valor central es ${n(esperado)}.</p>
    ${fallo ? html`<p class="tb-alerta">${fallo.texto}</p>` : ''}
    <p>En las últimas cuatro semanas cerradas se estiman ${n(pais.estimado4)}, contando los que faltan notificar.</p>
    ${sinPrecedente ? html`<p>El país nunca tuvo tantos casos por semana como ahora, y la cuenta no tiene un año igual con que compararse: puede fallar más.</p>` : ''}
    <p class="tb-nota">Es una estimación de este sitio, no un pronóstico oficial del MINSA. Combina lo que cambia el dengue en esta época con su ritmo reciente. En ${prueba.temporadas} temporadas anteriores, los casos cayeron dentro del rango ${enCien(prueba.dentro)} de cada 100 veces.</p>
    ${segundoMes.seDa ? '' : html`<p class="tb-nota">No se da un segundo mes: su máximo sería ${n(Math.round(segundoMes.veces))} veces su mínimo, y con eso no se puede decidir.</p>`}`;
}

/** Lo de adentro, que se vuelve a dibujar al prenderla o apagarla. */
export function cuerpoProyeccion(doc, prendida, ahora) {
  const sin = prendida ? falta(doc, ahora) : null;
  return html`<h3 id="t-proyeccion">Cuántos casos habría en las próximas semanas</h3>
    <button type="button" class="tb-btn tb-prende" data-proyeccion role="switch" aria-checked="${String(prendida)}">Ver la proyección<span aria-hidden="true">: ${prendida ? 'sí' : 'no'}</span></button>
    ${prendida ? sin ? html`<p>${sin}</p>` : dice(doc) : ''}`;
}

/** Se vuelve a dibujar sola al tocar su botón o al llegar su documento, sin mover el foco; lo demás de la ventana no cambia. */
export function repintaProyeccion(ventana, doc, prendida, ahora) {
  const caja = ventana.querySelector('[data-caja="proyeccion"]');
  if (!caja) return;
  const enfocado = caja.contains(caja.ownerDocument.activeElement);
  caja.innerHTML = cuerpoProyeccion(doc, prendida, ahora).toString();
  if (enfocado) caja.querySelector('[data-proyeccion]').focus();
}

export const detalleProyeccion = (x, doc, prendida, ahora) => (LA_LLEVAN.includes(x.id) ? html`<section class="tb-proyecta" data-caja="proyeccion" aria-labelledby="t-proyeccion">${cuerpoProyeccion(doc, prendida, ahora)}</section>` : '');
