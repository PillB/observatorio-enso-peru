// Qué hay detrás de «Fuentes al día 19 de 20» y de «Datos internos vencidos 26»: cuáles son, cuál fue su último dato, cuánto
// valía y qué afecta. Un número que no se puede abrir no dice a quién llamar.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { alDia, DIMENSIONES, fuentesAlDia, vencidos } from './modelo1.js';
import { chip, enlace, hora } from './piezas.js';
import { cuando } from './tiempo.js';

/** Un plazo como se dice: «3 h», «36 h», «21 días». */
export const plazo = (horas) => (horas <= 48 ? `${fmtNumber(horas)} h` : `${fmtNumber(Math.round(horas / 24))} días`);

/** Las fuentes que lee el robot, las atrasadas primero, con los temas que alimentan. */
export function estadoFuentes(externo, ahora) {
  const temas = new Map(DIMENSIONES);
  const afecta = (id) => [...new Set(externo.indicadores.filter((i) => i.fuente === id).map((i) => temas.get(i.dimension)))];
  return externo.fuentes.filter((f) => f.clase !== 'manual').map((f) => ({ ...f, alDia: alDia(f, ahora), afecta: afecta(f.id) }))
    .sort((a, b) => a.alDia - b.alDia);
}

const tabla = (columnas, filas) => html`<table class="tb-tabla"><thead><tr>${columnas.map((c) => html`<th scope="col">${c}</th>`)}</tr></thead><tbody>${filas}</tbody></table>`;

const filaFuente = (f, ahora) => html`<tr><td>${f.alDia ? chip('conteo', 'Al día') : f.datosHasta ? chip('atrasado', 'Atrasada') : chip('sin_dato', 'Sin dato')}</td><th scope="row">${enlace(f.url, f.institucion)}: ${f.producto}</th>
  <td>${hora(f.datosHasta, ahora)}</td><td>${plazo(f.maxAtrasoHoras)}</td><td>${f.afecta.join(', ') || '—'}</td></tr>`;

export function detalleFuentes(externo, ahora) {
  const mano = externo.fuentes.filter((f) => f.clase === 'manual').map((f) => f.institucion);
  return html`${tabla(['Estado', 'Fuente', 'Último dato', 'Vale por', 'Qué afecta'], estadoFuentes(externo, ahora).map((f) => filaFuente(f, ahora)))}
    ${mano.length ? html`<p class="tb-nota">Se anotan a mano y no cuentan aquí: ${mano.join('; ')}.</p>` : ''}`;
}

/** ``nombra(tipo, ambito)`` da el nombre de la sede o del departamento. */
export const detalleVencidos = (bloques, ahora, nombra) => tabla(['Bloque', 'Dónde', 'Último reporte', 'Vale por'],
  bloques.flatMap((b) => b.quienes.map((x) => html`<tr><td>${b.titulo}</td><th scope="row">${nombra(b.id, x.ambito)}</th><td>${x.ultimo ? hora(x.ultimo, ahora) : 'Nunca reportó'}</td><td>${plazo(x.maxHoras)}</td></tr>`)));

/** Los tres datos de la franja: qué son, cuánto y qué botón los abre (vacío si no hay qué abrir). */
export function franja({ docs: { externo }, bloques, t }) {
  const f = fuentesAlDia(externo, t), venc = vencidos(bloques);
  return [
    { que: 'Corte de afuera', cuanto: externo ? cuando(externo.corte, t) : 'sin dato', abre: '' },
    { que: 'Fuentes al día', cuanto: f ? `${f.bien} de ${f.total}` : 'sin dato', abre: f ? 'fuentes' : '' },
    { que: 'Datos internos vencidos', cuanto: venc === null ? 'sin dato' : fmtNumber(venc), abre: venc ? 'vencidos' : '' },
  ];
}
