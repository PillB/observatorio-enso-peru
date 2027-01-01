// Cuánto texto lleva cada número en las tarjetas de «Cómo amaneció»: de solo la cifra, su título y su variación, a todo lo que se sabe de él.
// Quita o agrega texto, nunca un dato: las alertas en rojo, lo que falta, lo atrasado y «al menos» o «parcial» se dicen en todos. Funciones puras.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { giro } from './cifras.js';
import { esPersonalizado } from './pronostico-vista.js';
import { cifraDelCambio } from './tendencia-indicador.js';
import { fechaCorta } from './tiempo.js';
import { conSigno } from './variacion-vista.js';

export const ESENCIAL = 1;
export const BREVE = 2;
export const COMPLETO = 3;
export const DETALLE = 4;
export const DE_BASE_TEXTO = COMPLETO;
/** De menos a más, como en el control. */
export const TEXTOS = [
  { nivel: ESENCIAL, nombre: 'Esencial', nota: 'Las cifras, sus títulos, cuánto variaron, su fecha y su fuente.' },
  { nivel: BREVE, nombre: 'Breve', nota: 'Además, un renglón para leer cada mapa o gráfico, y los fallecidos.' },
  { nivel: COMPLETO, nombre: 'Completo', nota: 'Lo de siempre: además, el desglose de cada cifra, qué significa y cómo se calcula.' },
  { nivel: DETALLE, nombre: 'Con detalle', nota: 'Además, debajo de cada cifra, qué cuenta; debajo de cada mapa, qué muestra; y los métodos, abiertos.' },
];
export const textoDe = (nivel) => TEXTOS.find((x) => x.nivel === nivel) || TEXTOS.find((x) => x.nivel === DE_BASE_TEXTO);

const mayuscula = (s) => s[0].toUpperCase() + s.slice(1);
const junta = (...son) => son.filter(Boolean).join('; ');
/** Lo que cambia qué quiere decir la cifra, aunque empiece con otro número: «1 dejó de medir», «28 desaparecidos, al menos». */
const SALVEDAD = /al menos|parcial|sube|subir|atrasad|dej(?:ó|aron) de|falta|sin |^prom|desde |una falla|\d fallas|menos de 5/;
/** Lo único que se quita: otro conteo («de 131», «en 7 dep.», «ahora 12»), de quién es o de qué mes. Una frase que nadie previó se queda: mejor un renglón de más que un aviso de menos. */
const SOBRA = /^(?:(?:de|en|ahora|promedio|vs\.) )*[+−]?[\d.,]+(?:\s|$)|^acumulado$|^Contraloría|^(?:a )?(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|setiembre|octubre|noviembre|diciembre)\b/;
/** En rojo o en naranja, sin el total: «6 estaciones de río» no dice cuántas están en rojo. En un periodo, los ríos y los huaicos lo dicen como los anota el robot (periodo-temas.js). */
const COLORES = /^.*\ben (?:rojo|naranja)\b|^[\d.]+ llegaron a rojo y [\d.]+, a naranja|^[\d.]+ rojo, [\d.]+ naranja/;
const queda = (x) => COLORES.exec(x)?.[0] || (SOBRA.test(x) && !SALVEDAD.test(x) ? '' : x);
const salvedades = (extra = '') => junta(...extra.split('; ').map(queda));
/** El renglón de una fórmula dice de qué lugar es («lo más alto: Loreto»), y el de una semana, de cuál: sin él, el título ya no es cierto. */
const extraDe = (x) => (x.formula || x.deSemana ? x.extra : salvedades(x.extra));
/** De qué días es la suma de una enfermedad. Con un periodo elegido ya lo dice su botón, y queda «parcial»; en «Hoy» la cifra es de noviembre a hoy, y sin los días parecería de hoy. */
const sumaDe = (x) => (x.tramo ? junta(...(x.acumulado || '').split('; ').slice(1)) : x.desdeNov);

const enSignos = (s) => s.replace(/\bsubió (?=\d)/, '+').replace(/\bbajó (?=\d)/, '−');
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
  if (x.variacion) return `${conSigno(x.variacion.semana)} vs. sem. antes al ${fechaCorta(x.variacion.hasta)}`;
  if (x.velocidad) return enSignos(x.velocidad.replace(/^[^(;]+ \(([+−]?\d[\d.,]*\s?(?:%|puntos?))\)/, '$1'));
  return /\d %/.test(x.extra || '') && x.deSemana ? '' : porFlecha(x, ahora);
}

/** En un número que eligió la persona, la cifra del cambio va al lado de su flecha («▲ +5 % (vs semana anterior)»): en el texto saldría dos veces. */
const conFlecha = (x, ahora) => Boolean(esPersonalizado(x) && !x.viejo && giro(x.cambio, ahora) && cifraDelCambio(x.cambio));
const deLaFlecha = ({ variacion }) => (variacion ? { ...variacion, noviembre: null } : null); // hasta qué día llega
/** Quién no informó o dónde no queda nada («sin dato de Piura», «sin UCI libre: Loreto») va en el mismo renglón: aparte, una pantalla baja lo esconde (tb-aparte). */
function conAparte(x) {
  const donde = ['sinFalla', 'velocidad'].find((k) => x[k]) || 'extra'; // al final de lo último que la tarjeta escribe
  const columnas = x.columnas && { ...x.columnas, pie: junta(x.columnas.pie, x.aparte?.corto) }; // con dos columnas, lo último es su pie
  return { ...x, columnas, aparte: null, [donde]: junta(x[donde], x.aparte?.corto) };
}
/** Los fallecidos van con «al menos» y sin los desaparecidos ni las viviendas, que son otras cifras. */
const soloFallecidos = (x) => (x.victimas ? { ...x, corto: '', extra: junta(...x.extra.split('; ').filter((p) => !p.endsWith(', al menos'))) } : x);
/** La cifra, su título y su variación. Sin las clases de enfermedad: sus renglones son para lo que aquí no va. */
function esencial(de, ahora) {
  const x = soloFallecidos(de), flecha = conFlecha(x, ahora), varia = x.sinFalla || flecha ? '' : variacionDe(x, ahora);
  return { ...x, extra: junta(sumaDe(x), enSignos(extraDe(x)), varia), velocidad: '', acumulado: '', desdeNov: '', enSemana: '', variacion: flecha ? deLaFlecha(x) : null, fallecidos: null, boletin: false, tramo: x.boletin && x.variacion ? null : x.tramo, hora: x.viejo ? x.hora : null };
}
/** Una enfermedad ya va en corto: solo se le quita el segundo porcentaje. */
function breve(x, ahora) {
  const velocidad = conFlecha(x, ahora) && /\d (?:%|puntos?)/.test(x.velocidad) ? '' : x.velocidad;
  return x.boletin ? { ...x, velocidad, variacion: deLaFlecha(x) } : { ...x, velocidad, extra: extraDe(x) };
}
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
  if (nivel === DETALLE) return x.linea ? x : detalle(x); // un renglón no tiene dónde poner su detalle: sin su texto, quedaba «+38 %» sin contra qué
  if (!x.hay) return x; // qué falta se dice siempre
  if (x.linea) return enRenglon(x);
  return conAparte(nivel === ESENCIAL ? esencial(x, ahora) : breve(x, ahora));
}
/** Los números de un tema con ese texto. Con el de siempre, los mismos. */
export const conTexto = (numeros, nivel, ahora) => (nivel === COMPLETO ? numeros : numeros.map((x) => deUno(x, nivel, ahora)));

/** El control de «Personalizar». */
export function grupoTexto({ texto }) {
  const { nivel, nombre, nota } = textoDe(texto);
  return html`<section class="tb-grupo-p tb-cuanto"><h3 id="texto-titulo">Cuánto texto</h3>
    <input type="range" min="${ESENCIAL}" max="${DETALLE}" step="1" value="${nivel}" data-texto aria-labelledby="texto-titulo" aria-valuetext="${nombre}: ${nota}">
    <div class="tb-cuanto-n" aria-hidden="true">${TEXTOS.map((x) => html`<span${x.nivel === nivel ? html` class="tb-es"` : ''}>${x.nombre}</span>`)}</div>
    <p class="tb-nota" data-desde="1"><b>${nombre}.</b> ${nota}</p>
    <p class="tb-nota" data-desde="3">Vale en todo el Tablero: páginas, mapas, gráficos y ventanas. Lo que está en rojo, lo que falta y lo atrasado se dicen siempre. Con menos texto, cada ventana tiene «Ver todo el texto».</p></section>`;
}
