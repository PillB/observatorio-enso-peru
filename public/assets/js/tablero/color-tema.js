// Qué lleva dentro el color de un tema: el nivel de sus filas y la bandera de sus números, puestos en una sola forma. Cómo se juntan lo decide
// nivel-tema.js. Aparte del nivel oficial (``nivel``, en temas.js), que sigue mandando en el titular y en la franja de avisos. Funciones puras.
import { rangoDe } from './modelo1.js';
import { nivelTema } from './nivel-tema.js';

const RANGO = { rojo: 3, ambar: 2, verde: 0 };
const conColor = (x) => Object.hasOwn(RANGO, x.semaforo?.color ?? '');

/** La bandera que ya cuenta lo que contaba la regla propia de una fila. Solo la de un número de siempre, para que elegir otro no baje el color, y solo si
 * tiene color: sin él vuelve la regla de la fila, porque callarla justo cuando falla la serie escondería un corte largo. */
const banderaDe = (f, numeros) => (f.propio ? numeros.find((x) => x.de === f.id && !x.elegido && conColor(x)) : null);
/** Cómo se nombra una fila en el botón de su tema. */
const CORTO = { quebradas: 'avisos', lagunas: 'lagunas', lluvia: 'lluvia', rios: 'ríos', impacto: 'daños', combustible: 'energía' };
const quienDe = (f) => (f.propio ? '' : f.modelo ? 'Color: un modelo, no un aviso oficial' : `Lo pone ${f.de?.institucion || f.peores?.[0]?.institucion || 'la institución que lo informa'}`);
const deFila = (f, { titulo, id } = f) => ({ id, titulo, corto: CORTO[id] || titulo.toLowerCase(), rango: rangoDe(f), oficial: !f.propio, motivo: '', dice: f.texto, corte: '', hora: f.hora, quien: quienDe(f), regla: f.propio ? 'criterio del Tablero' : '' });

const SIN_LEER = ['sin_dato', 'atrasado'];
/** Lo que aporta una fila: su nivel y, si es una regla propia, también el que puso la institución, porque a la regla se le puede quitar peso y a la institución no;
 * solo el de la institución, si una bandera ya cuenta la regla propia; o que le falta el dato. */
function deLaFila(f, numeros) {
  const son = [!banderaDe(f, numeros) && f, f.propio && f.oficial].filter((x) => x && rangoDe(x));
  if (son.length) return son.map((x) => deFila(x, f));
  return SIN_LEER.includes(f.chip) && (!['impacto', 'luz', 'lagunas'].includes(f.id) || f.lista.length > 0) ? [{ ...deFila(f), rango: null, motivo: 'dato' }] : [];
}
/** Una regla propia más alta que la bandera: hay un lugar en rojo aunque el país no lo esté, y se dice. */
const enAlgunLugar = (f) => (rangoDe(f) ? `. En ${f.palabra.toLowerCase()} en algún lugar: ${f.texto}` : '');
/** ``corto(x)``: el nombre breve de un número. */
const deNumero = (filas, numeros, corto) => (x) => {
  const base = { id: x.id, titulo: x.que, corto: corto(x), rango: null, oficial: false, motivo: 'dato', rumbo: null, cambio: x.cambio || null, tramo: x.tramo || null, dice: '', corte: '', hora: x.hora, turno: Boolean(x.turno), quien: '' };
  if (!conColor(x)) return { ...base, motivo: x.sinColor === 'corte' ? 'corte' : 'dato' };
  const s = x.semaforo, rango = RANGO[s.color], suya = filas.find((f) => banderaDe(f, numeros) === x);
  return { ...base, rango, parcial: Boolean(s.parcial), motivo: '', rumbo: s.rumbo || null, dice: `${s.dice}${suya && rangoDe(suya) > rango ? enAlgunLugar(suya) : ''}`, corte: s.corte, quien: `Lo informa ${x.quien || 'su fuente'}`, regla: `${s.propuesta ? 'propuesta' : 'criterio'} del equipo` };
};
/** Su institución ya le puso un nivel, aunque sea «sin aviso»: que además le falte la bandera no deja un hueco. */
const conNivel = (x, filas) => x.hay && !x.viejo && filas.some((f) => f.id === x.de && !f.propio && /^r\d$/.test(f.chip));
/** ¿Dice algo del color? Uno que falta, está vencido o no tiene corte, también: dice por qué no lo tiene. */
const opina = (filas) => (x) => conColor(x) || (!conNivel(x, filas) && (x.sinColor || !x.hay || x.viejo || x.semaforo));

/** La leptospirosis, la neumonía, la diarrea y las camas de dengue van solo en el detalle, a pedido de nuestro equipo: su color se ve ahí y no cuenta en el del tema, porque nada en la tarjeta lo explicaría.
 * También con el nombre que llevan si alguien las elige: poner o quitar un número no cambia el color. */
const EN_DETALLE = new Set(['leptospirosis', 'neumonias', 'diarreas', 'leptospirosis-se', 'leptospirosis-hospital-se', 'neumonias-se', 'diarreas-se', 'uviclin', 'camas-dengue', 'camas-uviclin-libres', 'camas-dengue-ocupadas']);
export const soloEnDetalle = (x) => EN_DETALLE.has(x.id);

/** Todo lo que puede dar color a un tema, también lo que la persona quitó de su vista: [componente] (nivel-tema.js). */
export function componentesDe(t, corto = (x) => x.que) {
  const numeros = [...t.numeros, ...t.despues];
  return [...t.filas.flatMap((f) => deLaFila(f, numeros)), ...numeros.filter((x) => !soloEnDetalle(x)).filter(opina(t.filas)).map(deNumero(t.filas, numeros, corto))];
}
/** ``como``: el método y los pesos de la persona, si eligió otros. */
export const colorDe = (t, corto, como) => nivelTema(componentesDe(t, corto), t.nivel, como);
