// Cuánto texto lleva cada número en las tarjetas de «Cómo amaneció»: de solo la cifra, su título y su variación, a todo lo que se sabe de él.
// Quita o agrega texto, nunca un dato: las alertas en rojo, lo que falta, lo atrasado y «al menos» o «parcial» se dicen en todos. Funciones puras.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { giro } from './cifras.js';
import { fechaCorta } from './tiempo.js';
import { conSigno } from './variacion-vista.js';

export const ESENCIAL = 1;
export const BREVE = 2;
export const COMPLETO = 3;
export const DETALLE = 4;
export const DE_BASE_TEXTO = COMPLETO;
/** De menos a más, como en el control. */
export const TEXTOS = [
  { nivel: ESENCIAL, nombre: 'Esencial', nota: 'La cifra, su título y cuánto varió.' },
  { nivel: BREVE, nombre: 'Breve', nota: 'Además, de cuándo es y los fallecidos.' },
  { nivel: COMPLETO, nombre: 'Completo', nota: 'Lo de siempre: además, el desglose de cada cifra.' },
  { nivel: DETALLE, nombre: 'Con detalle', nota: 'Además, debajo de cada cifra, su nombre completo, qué cuenta y su fuente.' },
];
export const textoDe = (nivel) => TEXTOS.find((x) => x.nivel === nivel) || TEXTOS.find((x) => x.nivel === DE_BASE_TEXTO);

const mayuscula = (s) => s[0].toUpperCase() + s.slice(1);
const junta = (...son) => son.filter(Boolean).join('; ');
/** Lo que cambia qué quiere decir la cifra. Sin esto, «al menos 4» se leería como 4, y una suma a medias, como el total. */
const SALVEDAD = /al menos|parcial|sube|subir|atrasad|^sin |^prom|desde |^hasta \d|una falla|\d fallas|menos de 5/;
const salvedades = (extra = '') => extra.split('; ').filter((x) => SALVEDAD.test(x)).join('; ');
/** El renglón de una fórmula dice de qué lugar es («lo más alto: Loreto»), y el de una semana, de cuál: sin él, el título ya no es cierto. */
const extraDe = (x) => (x.formula || x.deSemana ? x.extra : salvedades(x.extra));

const CONTRA = [[/^la semana anterior/, 'sem. antes'], [/^(?:el )?mismo día de la semana anterior/, 'mismo día, sem. antes'], [/^las mismas semanas del año pasado/, 'año pasado']];
/** «+2 vs. ayer», de lo mismo que dice la flecha. Contra otra hora del día no se compara. */
function porFlecha(x, ahora) {
  const g = giro(x.cambio, ahora), { delta, unidad = '' } = x.cambio || {};
  if (!g || g.tono === 'igual') return '';
  const frente = g.dice.replace(/^.*? (?:frente a|frente al) /, '').replace(/: (?:empeoró|mejoró)$/, '');
  return `${delta > 0 ? '+' : '−'}${fmtNumber(Math.abs(delta), 1)}${unidad.split(',')[0]} vs. ${CONTRA.reduce((s, [largo, corto]) => s.replace(largo, corto), frente)}`;
}
/** Cuánto varió: en % si la cifra lo tiene, y si no, en lo que se cuenta. Vacío si no hay con qué comparar: nunca se inventa. */
export function variacionDe(x, ahora) {
  if (x.variacion) return `${conSigno(x.variacion.semana)} en 1 sem al ${fechaCorta(x.variacion.hasta)}`;
  if (x.velocidad) return x.velocidad.replace(/^\S+ \(([+−]?\d[\d.,]*\s?(?:%|puntos?))\)/, '$1').replace(/^subió (?=\d)/, '+').replace(/^bajó (?=\d)/, '−');
  return /\d %/.test(x.extra || '') && x.deSemana ? '' : porFlecha(x, ahora);
}

/** La cifra, su título, su variación y lo que falta o ya no queda (``aparte``: «sin dato de Piura», «sin UCI libre: Loreto»). Sin las clases de enfermedad: sus renglones son para lo que aquí no va. */
const esencial = (x, ahora) => ({ ...x, extra: junta(extraDe(x), x.sinFalla ? '' : variacionDe(x, ahora)), velocidad: '', acumulado: '', desdeNov: '', enSemana: '', variacion: null, fallecidos: null, boletin: false, tramo: x.boletin ? null : x.tramo, hora: x.viejo ? x.hora : null });
/** Una enfermedad ya va en corto: solo se le quita el segundo porcentaje. */
const breve = (x) => (x.boletin ? { ...x, ...(x.variacion && { variacion: { ...x.variacion, noviembre: null } }) } : { ...x, extra: extraDe(x) });
/** En un renglón, lo breve también donde cabe lo entero. */
const enRenglon = (x) => ({ ...x, corto: '', que: '', extra: x.breve, velocidad: '', hora: null, tramo: null, viejo: x.viejo || x.tramo?.atraso > 1 });
/** Los pedazos de ``dice`` que ``ya`` no trae: lo mismo dos veces no es más detalle. */
const sinRepetir = (dice, ya) => (dice || '').split('; ').filter((p, k, l) => l.indexOf(p) === k).filter((p) => p && !ya.includes(p.replace(/\.$/, ''))).join('; ');
/** Lo entero de un número, para debajo de él. Un boletín ya trae a la vista sus días y su última semana. */
function entero(x) {
  if (!x.hay) return x.motivo === x.extra ? '' : x.motivo;
  return x.boletin ? sinRepetir(x.largo, junta(x.extra, x.acumulado, x.desdeNov, x.velocidad)).split('; ').filter((p) => !p.startsWith('van ')).join('; ') : x.largo;
}
const detalle = (x) => ({
  ...x, ...(x.hay && !x.boletin && x.largo && { extra: sinRepetir(x.extra, x.largo), velocidad: sinRepetir(x.velocidad, x.largo) }),
  alDetalle: [x.corto && x.que, entero(x), x.quien && `Fuente: ${x.quien}`].filter(Boolean).map((s) => mayuscula(s.replace(/\.$/, ''))).join('. '),
});

function deUno(x, nivel, ahora) {
  if (nivel === DETALLE) return detalle(x);
  if (!x.hay) return x; // qué falta se dice siempre
  if (x.linea) return enRenglon(x);
  return nivel === ESENCIAL ? esencial(x, ahora) : breve(x);
}
/** Los números de un tema con ese texto. Con el de siempre, los mismos. */
export const conTexto = (numeros, nivel, ahora) => (nivel === COMPLETO ? numeros : numeros.map((x) => deUno(x, nivel, ahora)));

/** El control de «Personalizar». */
export function grupoTexto({ texto }) {
  const { nivel, nombre, nota } = textoDe(texto);
  return html`<section class="tb-grupo-p tb-cuanto"><h3 id="texto-titulo">Cuánto texto</h3>
    <input type="range" min="${ESENCIAL}" max="${DETALLE}" step="1" value="${nivel}" data-texto aria-labelledby="texto-titulo" aria-valuetext="${nombre}: ${nota}">
    <div class="tb-cuanto-n" aria-hidden="true">${TEXTOS.map((x) => html`<span${x.nivel === nivel ? html` class="tb-es"` : ''}>${x.nombre}</span>`)}</div>
    <p class="tb-nota"><b>${nombre}.</b> ${nota}</p>
    <p class="tb-nota">Vale en las tarjetas de los temas de «Cómo amaneció». Lo que está en rojo, lo que falta y lo atrasado se dicen siempre; lo demás sigue en la «i» de cada número.</p></section>`;
}
