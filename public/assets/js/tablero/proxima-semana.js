// La próxima semana de los mismos números de «Cómo amaneció», para «Lo que viene»: lo que ya pasó va en una pantalla y lo que puede pasar, en la otra.
// El cálculo es el de pronostico-indicador.js, el mismo que lleva la ventana de cada número. El que todavía no se puede pronosticar no se nombra.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { enSoles } from './cifras.js';
import { pronosticoSemanal, serieParaPronostico } from './pronostico-indicador.js';
import { cifraPronostico } from './pronostico-vista.js';
import { deLejos } from './temas.js';
import { fechaCorta } from './tiempo.js';

/** El pronóstico es de una semana: «en 2026», «en una semana» o «en el país» ya no van en el nombre. */
const nombre = (x) => deLejos(x).replace(/ en (?:\d{4}|una semana|el país)$/, '');
/** En la tarjeta, una cifra redonda y sin su rango, que está en la ventana. */
function corta({ valor, unidad, promedio }) {
  if (unidad === 'S/') return `≈ ${enSoles(valor)}`;
  const n = fmtNumber(valor, valor < 10 && promedio ? 1 : 0);
  return unidad === '%' ? `≈ ${n} %` : `≈ ${n}${promedio ? ' por día' : ''}`;
}
function unaSemana(x, filas, ahora) {
  const s = serieParaPronostico(x, filas), p = s && pronosticoSemanal(s, ahora);
  return p && !p.falta ? [{ id: x.id, que: nombre(x), entero: x.que.replace(/ en (?:\d{4}|una semana|el país)$/, ''), corto: corta(p), dice: cifraPronostico(p), promedio: p.promedio, desde: p.desde, hasta: p.hasta }] : [];
}
/** Las camas libres son lo mismo que las ocupadas, mirado al revés. */
const REPETIDAS = /^camas-(?:uci-)?disponibles$/;
/** Por tema, lo que se espera de cada número que tiene historia: ``Map(tema → [{id, que, dice, …}])``. Uno elegido que repite a otro va una vez. */
export function proximaSemana(temas, filas, ahora) {
  const de = (t) => [...t.numeros, ...t.despues].filter((x) => !REPETIDAS.test(x.id)).flatMap((x) => unaSemana(x.deHoy || x, filas, ahora));
  return new Map(temas.map((t) => [t.id, [...new Map(de(t).map((x) => [x.entero, x])).values()]]));
}
const CABEN = 2;
/** El renglón de la tarjeta. Los demás van en su ventana. */
export const enTarjeta = (l = []) => (l.length ? [{ titulo: 'Próxima semana', texto: l.slice(0, CABEN).map((x) => `${x.que} ${x.corto}`).join('; ') }] : []);
export const enVentana = (l = []) => (l.length ? html`<h3>La próxima semana</h3><div class="tb-corre-x"><table class="tb-tabla"><thead><tr><th scope="col">Qué</th><th scope="col">Cuánto se espera</th><th scope="col">Qué días</th></tr></thead>
  <tbody>${l.map((x) => html`<tr><th scope="row">${x.entero}</th><td>${x.dice}${x.promedio ? ', en promedio por día' : ''}</td><td>${fechaCorta(x.desde)} a ${fechaCorta(x.hasta)}</td></tr>`)}</tbody></table></div>` : '');
