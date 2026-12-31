// Lo que el equipo anotó de afuera, dentro del detalle de un tema: qué pasó, dónde, desde cuándo, con qué daños, quién lo dijo y si está
// confirmado. Va aparte de lo oficial y dice que no suma. Si lo oficial ya trae algo parecido, lo nombra.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { cifra, nombreDe, PALABRA } from './cifras.js';
import { n } from './capas.js';
import { momento } from './cortes.js';
import { oficiales } from './parecidos.js';
import { chip, enlace, hora } from './piezas.js';
import { ms } from './tiempo.js';

const FUENTE = { institucion: 'institución oficial', medio: 'medio de prensa', campo: 'lo vio el equipo', otra: 'otra fuente' };
const DANOS = { fallecidos: ['fallecido', 'fallecidos'], desaparecidos: ['desaparecido', 'desaparecidos'], heridos: ['herido', 'heridos'], damnificados: ['damnificado', 'damnificados'],
  afectados: ['afectado', 'afectados'], viviendasDestruidas: ['vivienda destruida', 'viviendas destruidas'], viviendasAfectadas: ['vivienda afectada', 'viviendas afectadas'] };

/** «2 fallecidos, 12 viviendas afectadas». Lo que la fuente no dio no se escribe: no es un cero. */
export const danosDichos = (danos) => Object.entries(DANOS).filter(([k]) => Number.isInteger(danos?.[k])).map(([k, dice]) => n(danos[k], ...dice)).join(', ');

/** ``clase: 'manual'`` no basta: el documento oficial también trae fuentes que alguien copia a mano, y esas sí cuentan. */
export const esAnotado = (i) => Boolean(i.anotado);

const PARECIDOS = 2;
const deOficial = (i) => [nombreDe(i), i.ambito.nombre, cifra(i)].filter(Boolean).join(', ');

/** Con qué dato oficial se relaciona. Si nombraba uno que ya no llega, se dice: la fuente pudo cerrarlo o cambiar su código. */
function relacion(i, deAfuera) {
  const son = oficiales({ ...i.anotado, hecho: i.nombre, unidad: i.unidad, corte: i.datosHasta }, deAfuera), exacto = son.find((x) => x.exacto);
  if (exacto) return html`<p class="tb-anotado-of"><strong>Detalla un dato oficial:</strong> ${deOficial(exacto.i)}. Ya está contado ahí.</p>`;
  const perdido = i.anotado.referencia ? html`<p class="tb-anotado-of">El dato oficial que detallaba (${i.anotado.referencia}) ya no está en lo último que llegó.</p>` : '';
  if (!son.length) return perdido;
  const quedan = son.length - PARECIDOS;
  return html`${perdido}<p class="tb-anotado-of"><strong>Quizá ya está en lo oficial:</strong> ${son.slice(0, PARECIDOS).map((x) => deOficial(x.i)).join('; ')}${quedan > 0 ? `; y ${fmtNumber(quedan)} más` : ''}.</p>`;
}

function chips(i) {
  if (i.estado !== 'vigente') return chip('vencido', 'Venció');
  return html`${i.rango === null ? '' : chip(`r${i.rango}`, `${PALABRA[i.rango]}, según la fuente`)}${i.porConfirmar ? chip('sin_dato', 'Por confirmar') : chip('conteo', 'Confirmado')}${i.terminado ? chip('conteo', 'Ya terminó') : ''}`;
}

function uno(i, ahora, deAfuera) {
  const a = i.anotado, danos = danosDichos(a.danos);
  return html`<li class="tb-anotado" data-id="${i.id}"><p>${chips(i)} <strong>${i.nombre}</strong>${i.valor === null ? '' : html`: <b>${cifra(i)}</b>`}</p>
    <p class="tb-linea">${i.ambito.nombre}${a.inicio ? html`, desde ${hora(a.inicio, ahora)}` : ''}</p>
    ${danos ? html`<p>Daños: ${danos}.</p>` : ''}${a.detalle ? html`<p>${a.detalle}</p>` : ''}${relacion(i, deAfuera)}
    <p class="tb-fuente">${enlace(i.enlace, i.institucion) || i.institucion}${FUENTE[a.fuenteClase] ? ` (${FUENTE[a.fuenteClase]})` : ''}. Dato de ${hora(i.datosHasta, ahora)}; ${i.estado === 'vigente' ? 'vale hasta' : 'valió hasta'} ${momento(ms(a.vigenteHasta), ahora)}.</p></li>`;
}

/** Primero lo que sigue, después lo que terminó y al final lo vencido; en cada grupo, lo más nuevo. */
const turno = (i) => (i.estado !== 'vigente' ? 2 : i.terminado ? 1 : 0);
const enOrden = (a, b) => turno(a) - turno(b) || String(b.datosHasta).localeCompare(String(a.datosHasta));

/** La sección entera, o nada si no hay. ``deAfuera``: lo oficial con que se compara; ``faltan``: los que no cupieron en lo que mandó el servidor. */
export function seccionAnotados(lista, ahora, deAfuera, faltan = 0) {
  if (!lista.length) return '';
  return html`<section class="tb-anotados"><h3>Anotado por el equipo (${fmtNumber(lista.length)})</h3>
    <p class="tb-nota">No suma a las cifras oficiales.${faltan ? ` Aquí entran los más nuevos: hay ${fmtNumber(faltan)} más en la consola, de todos los temas.` : ''}</p>
    <ul>${[...lista].sort(enOrden).map((i) => uno(i, ahora, deAfuera))}</ul></section>`;
}

/** Los números que cuentan víctimas o daños de un peligro, y los temas donde se anotaría lo mismo. */
const DE_NUMERO = { 'victimas-huaicos': ['quebradas', 'impacto'], 'danos-huaicos': ['quebradas', 'impacto'], 'huaicos-vias': ['quebradas'], 'victimas-lluvias': ['lluvia', 'rios', 'impacto'] };
/** Los anotados que van con la lista de un número: los de su tema y, si cuenta víctimas, solo los que traen daños. */
export function anotadosDe(id, filas, depto = '') {
  const temas = DE_NUMERO[id] || [id], conDanos = /^(victimas|danos)-/.test(id);
  return filas.filter((f) => temas.includes(f.id)).flatMap((f) => f.lista).filter((i) => esAnotado(i) && (!conDanos || i.anotado.danos || i.dimension === 'impacto') && (!depto || i.ambito.codigo.startsWith(depto)));
}
