// Los indicadores del frente interno que se escriben directamente en la consola: el último valor de cada uno, sin plazo, con su fecha y cuánto cambió.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { enSuOrden, TEMAS_INTERNOS } from './indicadores-base.js';
import { hora } from './piezas.js';
import { diaLima, DIA, fechaConAno, ms, reloj } from './tiempo.js';
import { conSigno } from './variacion-vista.js';

const cifra = (x) => `${fmtNumber(x.valor, 2)}${x.unidad ? ` ${x.unidad}` : ''}`;

/** Con qué se compara el último valor: el de una semana antes, si hay uno de entre 7 y 14 días; si no, el anterior. */
function referencia(serie) {
  const ultimo = ms(serie.at(-1).corte), antes = serie.slice(0, -1), dias = (p) => (ultimo - ms(p.corte)) / DIA;
  const semana = antes.findLast((p) => dias(p) >= 7 && dias(p) < 14);
  return semana ? { punto: semana, semana: true } : antes.length ? { punto: antes.at(-1), semana: false } : null;
}

const COLOR = { peor: ['mejor', 'peor'], mejor: ['peor', 'mejor'], neutro: ['', ''] };
/** Cuánto cambió y contra qué: {flecha, texto, contra, tono}; null con un solo valor. Desde cero no hay porcentaje: se dice de cuánto a cuánto. */
export function cambioDe({ serie, sentido }, ahora) {
  const ref = referencia(serie);
  if (!ref) return null;
  const { valor } = serie.at(-1), { punto } = ref, sube = valor > punto.valor;
  const mismoDia = diaLima(ms(punto.corte)) === diaLima(ms(serie.at(-1).corte));
  const contra = `vs ${ref.semana ? 'semana anterior' : mismoDia ? reloj(punto.corte) : fechaConAno(diaLima(ms(punto.corte)), ahora)}`;
  if (valor === punto.valor) return { flecha: '=', texto: 'Igual', contra, tono: '' };
  const texto = punto.valor > 0 ? conSigno(100 * (valor - punto.valor) / punto.valor) : `De ${fmtNumber(punto.valor, 2)} a ${fmtNumber(valor, 2)}`;
  return { flecha: sube ? '▲' : '▼', texto, contra, tono: COLOR[sentido][Number(sube)] };
}

/** Pone en su bloque los indicadores de cada tema. Reemplazan a la cuenta agencia por agencia de ese bloque: dos números de lo mismo se contradirían. */
export function conDirectos(bloques, doc) {
  if (!bloques || !doc) return bloques;
  return bloques.map((b) => {
    const directos = enSuOrden(doc.indicadores.filter((x) => x.tema === b.id)), { ilegibles = 0 } = doc;
    if (!directos.length) return ilegibles ? { ...b, ilegibles } : b;
    const [primero, ...resto] = directos, titulo = TEMAS_INTERNOS.find((t) => t.id === b.id).nombre;
    return {
      id: b.id, titulo, directos, ilegibles, grande: cifra(primero), texto: [primero.nombre, ...resto.map((x) => `${x.nombre}: ${cifra(x)}`)].join('. '), cifras: directos.map(cifra).join(' · '),
      vencidos: 0, quienes: [], hora: directos.map((x) => x.corte).sort()[0], hay: true, nada: false, extra: '',
    };
  });
}

const vistaCambio = (c) => (c ? html`<span class="tb-cambio${c.tono ? ` tb-cambio-${c.tono}` : ''}"><span aria-hidden="true">${c.flecha}</span> ${c.texto} <small>(${c.contra})</small></span>` : '');
const unaCifra = (x, ahora, comun) => html`<span class="tb-directo" data-directo="${x.id}"><b>${cifra(x)}</b> <span>${x.nombre} ${vistaCambio(cambioDe(x, ahora))}${x.corte === comun ? '' : html` ${hora(x.corte, ahora)}`}${x.comentario ? html`<span class="tb-directo-nota">${x.comentario}</span>` : ''}</span></span>`;
/** Un bloque con sus indicadores. La hora va arriba si es la de todos; si no, cada uno lleva la suya. */
export function vistaDirecto(b, ahora) {
  const comun = b.directos.every((x) => x.corte === b.hora) ? b.hora : null;
  return html`<li><button type="button" class="tb-bloque tb-bloque-directo" data-bloque="${b.id}"><span class="tb-bloque-cab"><strong>${b.titulo}</strong>${comun ? hora(comun, ahora) : ''}</span>${b.directos.map((x) => unaCifra(x, ahora, comun))}</button></li>`;
}

export const deTira = (b) => b.directos.map((x) => [cifra(x), x.nombre, false]);

/** Con algún indicador cargado, los temas que nadie reportó caben en una línea; sin ninguno, cada bloque dice que no tiene datos. */
const seJuntan = (bloques) => bloques.some((b) => b.directos || b.ilegibles);
const callado = (b) => b.nada && !b.hay;
export const conCifras = (bloques) => (seJuntan(bloques) ? bloques.filter((b) => !callado(b)) : bloques);
const sinLeer = (n) => html`<li class="tb-otros" data-ilegibles="${n}"><strong>${n === 1 ? 'Hay un indicador guardado que no se puede leer' : `Hay ${n} indicadores guardados que no se pueden leer`}.</strong> Avise a quien administra el Tablero.</li>`;
/** Con alguno que no se puede leer no se dice «sin datos»: podría ser de cualquiera de esos temas. */
export function sinCifras(bloques) {
  const mal = bloques.find((b) => b.ilegibles);
  if (mal) return sinLeer(mal.ilegibles);
  const son = seJuntan(bloques) ? bloques.filter(callado) : [];
  return son.length ? html`<li class="tb-otros">Sin datos todavía: ${son.map((b) => b.titulo).join(', ')}.</li>` : '';
}

const conHora = (iso, ahora) => `${fechaConAno(diaLima(ms(iso)), ahora)}, ${reloj(iso)}`;
/** Todos los valores de cada indicador, del más nuevo al más viejo. */
export const tablaDirectos = (directos, ahora) => html`${directos.map((x) => html`<h3>${x.nombre}</h3><p><b>${cifra(x)}</b> ${vistaCambio(cambioDe(x, ahora))}</p>
  <table class="tb-tabla"><thead><tr><th scope="col">Fecha</th><th scope="col">Valor</th><th scope="col">Comentario</th></tr></thead><tbody>${[...x.serie].reverse().map((p) => html`<tr><th scope="row">${conHora(p.corte, ahora)}</th><td>${cifra({ ...x, valor: p.valor })}</td><td>${p.comentario ?? ''}</td></tr>`)}</tbody></table>`)}`;
