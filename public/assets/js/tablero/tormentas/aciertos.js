// Cuánto acierta la proyección, dicho para decidir: de las lluvias fuertes que empiezan, cuántas se anuncian con 3 horas y
// cuántas marcas sobran. Primero las pruebas con días pasados, que son más; después lo comprobado en vivo, y se dice cuál es.
import { html } from '../../lib/dom.js';
import { fechaCorta } from '../tiempo.js';
import { tramo } from './lectura.js';

/** Con menos días de lluvia fuerte que estos, lo comprobado en vivo todavía no dice nada firme. */
export const DIAS_MINIMOS = 40;

/** «7 de cada 10». Por debajo de 10 y por encima de 90, «de cada 100»: «10 de cada 10» se leería como «siempre». */
export const de10 = (pct) => (pct === null ? 'sin casos' : pct < 10 || pct > 90 ? `${Math.round(pct)} de cada 100` : `${Math.round(pct / 10)} de cada 10`);

/** Si en la prueba casi nunca se llegó a ese porcentaje (0,0 % del tiempo), sus aciertos salen de una tarde o dos: «100 de cada 100» no diría nada. */
const seSabe = (x) => x.tiempoAvisadoPct > 0;

const cuanto = (x) => (seSabe(x) ? html`<td>${de10(x.vistasPct)} <span class="tb-nota">(${x.vistasRango[0]} a ${x.vistasRango[1]} %)</span></td><td>${de10(x.falsasPct)}</td><td>${x.tiempoAvisadoPct} %</td>`
  : html`<td colspan="2">No se sabe: en esos días casi nunca se llegó a ${x.desdePct} %</td><td>casi nada</td>`);

const fila = (umbral) => (x) => html`<tr class="${x.desdePct === umbral ? 'to-si' : ''}"><th scope="row">${x.desdePct} %</th>${cuanto(x)}</tr>`;

const tabla = (id, titulo, filas, umbral) => html`<div class="to-tabla" id="to-t-${id}" role="region" tabindex="0" aria-label="Aciertos en ${titulo}"><table class="tb-tabla"><caption>${titulo}: ${filas[0].empiezan} comienzos de lluvia fuerte en ${filas[0].diasConLluvia} días</caption>
  <thead><tr><th scope="col">Marcar desde</th><th scope="col">Lluvias fuertes anunciadas 3 h antes</th><th scope="col">Marcas sin lluvia fuerte</th><th scope="col">Tiempo marcado</th></tr></thead><tbody>${filas.map(fila(umbral))}</tbody></table></div>`;

/** Lo que cuesta el porcentaje elegido, para ponerlo al lado de donde se elige. */
export function costo(doc, umbral) {
  const { costa, peru } = doc.modelo.conTiempo;
  const zonas = [[costa, 'en la costa'], [peru, 'en todo el Perú']].map(([t, donde]) => ({ donde, ...t.find((x) => x.desdePct === umbral) }));
  if (zonas.some((z) => z.desdePct === undefined)) return '';
  const [saben, no] = [zonas.filter(seSabe), zonas.filter((z) => !seSabe(z))];
  const vistas = juntas(saben.map((z) => [z.vistasPct, 'lluvias fuertes', z.donde])), falsas = juntas(saben.map((z) => [z.falsasPct, 'marcas', z.donde]));
  return [vistas && `Con ${umbral} % se anuncian, 3 horas antes, ${vistas}.`, falsas && `En ${falsas} no llega lluvia fuerte.`,
    no.length && `Cuánto acierta ${no.map((z) => z.donde).join(' y ')} con ${umbral} % no se sabe: en la prueba casi nunca se llegó.`, cumplen(doc.modelo.fiabilidad)].filter(Boolean).join(' ');
}

/** De las veces que dijo 50 % o más en la ventana de 3 a 6 horas, en cuántas llovió fuerte. Va al lado de los porcentajes: es lo que se pregunta quien lee «60 %». */
function cumplen(filas) {
  const altos = filas.filter(([dicho]) => dicho >= 50), casos = altos.reduce((n, [, , c]) => n + c, 0);
  if (casos < 1000) return '';
  return `Cuando dijo 50 % o más de 3 a 6 horas antes, llovió fuerte ahí ${de10(altos.reduce((n, [, pct, c]) => n + pct * c, 0) / casos)} veces.`;
}

/** «7 de cada 10 marcas en la costa y 6 de cada 10 en todo el Perú». Donde no hubo casos no se dice nada. */
const juntas = (zonas) => zonas.filter(([pct]) => pct !== null).map(([pct, que, donde], i) => `${de10(pct)}${i ? '' : ` ${que}`} ${donde}`).join(' y ');

/** Un punto con menos casos que estos no se dibuja: movería la vista por azar. */
const CASOS_MINIMOS = 1000;
const LADO = 100, MARGEN = { izq: 13, abajo: 13, arriba: 3, der: 4 };
const enX = (pct) => MARGEN.izq + pct, enY = (pct) => MARGEN.arriba + LADO - pct;
const MARCAS = [0, 25, 50, 75, 100];
const veces = (n) => n.toLocaleString('es-PE');

const reticula = html`${MARCAS.map((m) => html`<path class="to-f-linea" d="M${enX(0)} ${enY(m)}h${LADO}"/><text x="${enX(0) - 1.5}" y="${enY(m) + 1.3}" text-anchor="end">${m}</text><text x="${enX(m)}" y="${enY(0) + 5}" text-anchor="middle">${m}</text>`)}
  <path class="to-f-justo" d="M${enX(0)} ${enY(0)}L${enX(100)} ${enY(100)}"/><text x="${enX(50)}" y="${enY(0) + 10.5}" text-anchor="middle">Lo que se dijo (%)</text>
  <text transform="translate(3.5 ${enY(50)}) rotate(-90)" text-anchor="middle">Lo que ocurrió (%)</text>`;

const dicePunto = ([dicho, ocurrio, casos]) => `Dijo ${Math.round(dicho)} %, ocurrió ${Math.round(ocurrio)} % (${veces(casos)} casos)`;

/** Lo que se dijo contra lo que ocurrió: un diagrama de confiabilidad. En la diagonal, se cumple justo;
 * por debajo, dijo de más. Los tramos con pocos casos se callan, y los mismos números van en una tabla. */
function fiabilidad(filas) {
  const hay = filas.filter(([, , casos]) => casos >= CASOS_MINIMOS);
  if (hay.length < 2) return '';
  const puntos = hay.map(([dicho, ocurrio]) => `${enX(dicho)} ${enY(ocurrio)}`);
  const peor = hay.reduce((a, b) => (Math.abs(b[0] - b[1]) > Math.abs(a[0] - a[1]) ? b : a));
  return html`<h3>¿Los porcentajes se cumplen?</h3>
    <figure class="to-fiable"><svg viewBox="0 0 ${MARGEN.izq + LADO + MARGEN.der} ${MARGEN.arriba + LADO + MARGEN.abajo}" role="img" aria-label="Lo que se dijo contra lo que ocurrió, de 3 a 6 horas antes. Los números están en la tabla de abajo.">
      ${reticula}<path class="to-f-serie" d="M${puntos.join('L')}"/>${hay.map((f) => html`<g><title>${dicePunto(f)}</title><circle class="to-f-toca" cx="${enX(f[0])}" cy="${enY(f[1])}" r="5"/><circle class="to-f-punto" cx="${enX(f[0])}" cy="${enY(f[1])}" r="1.7"/></g>`)}</svg>
    <figcaption>Cada punto junta las veces que dijo un porcentaje parecido, de 3 a 6 horas antes. Sobre la línea punteada, se cumple; por debajo, dijo de más. Donde más se aparta, dijo ${Math.round(peor[0])} % y ocurrió ${Math.round(peor[1])} %.</figcaption></figure>
    <details><summary>Ver los números</summary><div class="to-tabla" id="to-t-fiable" role="region" tabindex="0" aria-label="Lo que se dijo y lo que ocurrió"><table class="tb-tabla"><thead><tr><th scope="col">Dijo</th><th scope="col">Ocurrió</th><th scope="col">Casos</th></tr></thead>
      <tbody>${hay.map(([dicho, ocurrio, casos]) => html`<tr><th scope="row">${Math.round(dicho)} %</th><td>${Math.round(ocurrio)} %</td><td>${veces(casos)}</td></tr>`)}</tbody></table></div></details>`;
}

/** Lo mismo, medido con pluviómetros y no con el satélite. Sale de ``docs/tablero/prueba-tormentas.json`` («senamhiMezcla»): una prueba lo compara. */
export const PLUVIOMETROS = { estaciones: 546, desde: '2026-12-13', hasta: '2026-12-26', fuertes: 284, vioElSatelite: 79,
  marcadas: { 10: [99, 52], 15: [95, 34], 20: [93, 22], 30: [80, 11], 40: [64, 5], 50: [39, 2] } };

function conPluviometros(umbral) {
  const p = PLUVIOMETROS, [vistas, secos] = p.marcadas[umbral] ?? [];
  if (vistas === undefined) return '';
  return html`<h3>¿Y si lo mide un pluviómetro?</h3>
    <p>Del ${fechaCorta(p.desde)} al ${fechaCorta(p.hasta)}, ${p.estaciones} pluviómetros del SENAMHI midieron 20 mm o más en ${p.fuertes} casos (un pluviómetro en un día). Marcando desde ${umbral} %, en ${de10(vistas)} hubo una marca ahí 3 horas antes en algún momento del día. También la hubo en ${de10(secos)} casos sin lluvia. El satélite vio lluvia fuerte cerca en ${de10(p.vioElSatelite)}.</p>
    <p class="tb-nota">Son dos semanas de una sola temporada, con el modelo ajustado solo hasta octubre. El pluviómetro da la lluvia de todo el día: no dice si la hora de la marca fue la correcta.</p>`;
}

/** Un número negativo es peor, y se dice con esa palabra. */
const contra = (pct) => (pct === 0 ? 'igual que' : `${Math.abs(pct)} % ${pct > 0 ? 'mejor' : 'peor'} que`);

function enVivo(c, v) {
  if (!c) return html`<p>En vivo todavía no hay días comprobados.</p>`;
  const faltan = DIAS_MINIMOS - c.diasConLluvia, dias = `del ${fechaCorta(c.desde)} al ${fechaCorta(c.hasta)}`;
  const mejora = c.mejoraPct === null ? 'No hubo lluvia fuerte con que compararlos.'
    : `Donde no llovía al calcular, la ventana de 3 a 6 horas (como la de ${tramo(v)}) fue ${contra(c.mejoraPct)} decir lo habitual a esa hora (rango ${c.mejoraRango[0]} a ${c.mejoraRango[1]}).`;
  return html`<p>En vivo, ${dias}: llegaron ${c.emitidos} pronósticos de ${c.esperados} esperados. ${mejora}${faltan > 0 ? ` Faltan ${faltan} días con lluvia fuerte para darlo por firme.` : ''}</p>`;
}

const ZONAS = [['costa', 'Costa', 'la costa'], ['peru', 'Todo el Perú', 'todo el Perú']];
const igual = (a, b) => JSON.stringify(a) === JSON.stringify(b);

/** Si en una zona el examen salió peor que la validación, se publica el examen y se dice cuánto daba la otra. */
function peores(m, umbral) {
  const suyas = ZONAS.filter(([z]) => !igual(m.conTiempo[z], m.validacion[z]));
  if (!suyas.length) return '';
  const antes = juntas(suyas.map(([z, , donde]) => [m.validacion[z].find((x) => x.desdePct === umbral)?.vistasPct ?? null, 'lluvias fuertes', `en ${donde}`]));
  return html`<p>En ${suyas.map(([, , donde]) => donde).join(' y en ')} se publica el examen, hecho en ${m.diasExamen} días que no sirvieron para ajustar el modelo, porque salió peor.${antes ? ` En la prueba más larga, con ${umbral} % se anunciaban ${antes}.` : ''}</p>`;
}

export function aciertos(doc, umbral) {
  const m = doc.modelo;
  return html`<h2>¿Cuánto acierta?</h2>
    <p>Probado en ${m.dias} días pasados, cada uno sin que el modelo lo hubiera visto. «Anunciada» quiere decir que alguno de los cálculos de 3 a 5 horas antes llegó al porcentaje. Entre paréntesis, el rango en que puede estar el valor (90 %).</p>
    ${ZONAS.map(([z, nombre]) => tabla(z, nombre, m.conTiempo[z], umbral))}${peores(m, umbral)}
    ${fiabilidad(m.fiabilidad)}
    ${enVivo(doc.comprobacion, doc.ventanas[3])}
    ${conPluviometros(umbral)}
    <p class="tb-nota">«Lluvia fuerte» es ${doc.evento.mmH} mm por hora o más a menos de ${doc.evento.radioKm} km según el satélite: una definición de este observatorio, no del SENAMHI. El satélite no ve toda la lluvia fuerte, así que puede llover fuerte sin que aparezca aquí.</p>`;
}
