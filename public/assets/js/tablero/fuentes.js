// Qué hay detrás de «Fuentes al día 19 de 20» y de «Datos internos vencidos 26»: cuáles son, cuál fue su último dato, cuánto
// valía y qué afecta. Un número que no se puede abrir no dice a quién llamar.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { alDia, DIMENSIONES, fuentesAlDia, vencidos } from './modelo1.js';
import { enCabecera } from './oficiales.js';
import { chip, enlace, hora } from './piezas.js';
import { cuando, horasDesde } from './tiempo.js';

/** Con un corte más viejo que esto, su hora dice más que «avisos oficiales sin dato»: nada de afuera está al día. */
const CORTE_VIEJO = 3;

/** Un plazo como se dice: «3 h», «36 h», «21 días». */
export const plazo = (horas) => (horas <= 48 ? `${fmtNumber(horas)} h` : `${fmtNumber(Math.round(horas / 24))} días`);

/** Con más horas que estas sin un documento nuevo, lo que falla es nuestro robot y no cada fuente. */
const ROBOT_CALLADO = 3;

const frase = (s) => s.charAt(0).toUpperCase() + s.slice(1);

/** Por qué una fuente no está al día. La que venció con el tablero ya leído no trae motivo: se dice a la hora de mirar. */
const porque = (f, externo, ahora) => (f.estado === 'ok' && f.datosHasta ? `Venció después de nuestra última lectura, ${cuando(externo.generadoEn, ahora)}` : frase(f.detalle ?? ''));

/** Las fuentes que lee el robot, las atrasadas primero, con los temas que alimentan. */
export function estadoFuentes(externo, ahora) {
  const temas = new Map(DIMENSIONES);
  const afecta = (id) => [...new Set(externo.indicadores.filter((i) => i.fuente === id).map((i) => temas.get(i.dimension)))];
  return externo.fuentes.filter((f) => f.clase !== 'manual').map((f) => ({ ...f, alDia: alDia(f, ahora), afecta: afecta(f.id) }))
    .map((f) => ({ ...f, porque: f.alDia ? '' : porque(f, externo, ahora) }))
    .sort((a, b) => a.alDia - b.alDia);
}

/** Las que comparten institución, estado, fecha, plazo, tema y motivo van en una fila: cinco capas del mismo aviso son un solo
 * atraso. Si una se queda atrás, tiene su propia fila. */
export function agrupa(fuentes) {
  const filas = new Map();
  for (const f of fuentes) {
    const clave = JSON.stringify([f.institucion, f.alDia, f.datosHasta, f.maxAtrasoHoras, f.afecta, f.porque]);
    filas.set(clave, [...(filas.get(clave) ?? []), f]);
  }
  return [...filas.values()];
}

const tabla = (columnas, filas) => html`<table class="tb-tabla"><thead><tr>${columnas.map((c) => html`<th scope="col">${c}</th>`)}</tr></thead><tbody>${filas}</tbody></table>`;

const nombre = (g) => (g.length === 1 ? html`${enlace(g[0].url, g[0].institucion)}: ${g[0].producto}`
  : html`${g[0].institucion}, ${g.length} fuentes: ${g.map((f, i) => html`${i ? '; ' : ''}${enlace(f.url, f.producto)}`)}`);

const filaFuente = (g, ahora) => {
  const [f] = g;
  return html`<tr><td>${f.alDia ? chip('conteo', 'Al día') : f.datosHasta ? chip('atrasado', 'Atrasada') : chip('sin_dato', 'Sin dato')}</td><th scope="row">${nombre(g)}${f.porque ? html`<p class="tb-nota">${f.porque}.</p>` : ''}</th>
  <td>${hora(f.datosHasta, ahora)}</td><td>${plazo(f.maxAtrasoHoras)}</td><td>${f.afecta.join(', ') || '—'}</td></tr>`;
};

export function detalleFuentes(externo, ahora) {
  const mano = externo.fuentes.filter((f) => f.clase === 'manual').map((f) => f.institucion);
  const callado = horasDesde(externo.generadoEn, ahora) > ROBOT_CALLADO;
  return html`<p>Corte de afuera: ${hora(externo.corte, ahora)}.${callado ? ' Desde entonces nuestro robot no trajo datos nuevos: puede haber algo más reciente en cada fuente.' : ''}</p>${tabla(['Estado', 'Fuente', 'Último dato', 'Vale por', 'Qué afecta'], agrupa(estadoFuentes(externo, ahora)).map((g) => filaFuente(g, ahora)))}
    ${mano.length ? html`<p class="tb-nota">Se anotan a mano y no cuentan aquí: ${mano.join('; ')}.</p>` : ''}`;
}

/** ``nombra(tipo, ambito)`` da el nombre de la sede o del departamento. */
export const detalleVencidos = (bloques, ahora, nombra) => tabla(['Bloque', 'Dónde', 'Último reporte', 'Vale por'],
  bloques.flatMap((b) => b.quienes.map((x) => html`<tr><td>${b.titulo}</td><th scope="row">${nombra(b.id, x.ambito)}</th><td>${x.ultimo ? hora(x.ultimo, ahora) : 'Nunca reportó'}</td><td>${plazo(x.maxHoras)}</td></tr>`)));

const mandaElCorte = (aviso, externo, t) => aviso.cuanto === 'sin dato' && Boolean(externo) && horasDesde(externo.corte, t) > CORTE_VIEJO;

/** Lo de afuera en la franja: un aviso oficial que ninguna fila dice ocupa el lugar del corte. Los cuatro datos no caben a
 * 1366 × 768, y el corte también está en «Fuentes al día». En papel van los dos: ahí no se puede abrir nada. */
function deAfuera({ externo, t, oficiales, filas = [], demo = {} }, enPapel) {
  const corte = { que: 'Corte de afuera', cuanto: externo ? cuando(externo.corte, t) : 'sin dato', abre: '' };
  const aviso = enCabecera(oficiales, demo.externo ? [] : filas);
  if (!aviso || mandaElCorte(aviso, externo, t)) return [corte];
  return enPapel ? [aviso, corte] : [aviso];
}

/** El doble control entre lo de afuera y lo de adentro: no ocupa la pantalla, pero está a un clic. */
function porVerificar(contraste) {
  if (!contraste || contraste.sinInterno) return [];
  const n = contraste.lineas.flatMap((x) => x.incluye).length;
  return n ? [{ que: 'Por verificar', cuanto: fmtNumber(n), abre: 'todas' }] : [];
}

/** Los datos de la franja: qué son, cuánto y qué botón los abre (vacío si no hay qué abrir). */
export function franja(vista, enPapel = false) {
  const { docs: { externo }, bloques, t } = vista, f = fuentesAlDia(externo, t), venc = vencidos(bloques);
  return [
    ...deAfuera({ ...vista, externo }, enPapel),
    { que: 'Fuentes al día', cuanto: f ? `${f.bien} de ${f.total}` : 'sin dato', abre: f ? 'fuentes' : '' },
    { que: 'Datos internos vencidos', cuanto: venc === null ? 'sin dato' : fmtNumber(venc), abre: venc ? 'vencidos' : '' },
    ...porVerificar(vista.contraste),
  ];
}
