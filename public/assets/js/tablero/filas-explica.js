// Las filas «pregunta y respuesta» de las explicaciones, en el globo y en la ventana, y desde qué nivel de «Cuánto texto» se ve cada una. Quién lo dice, su
// fecha, el color, la cifra y «sin dato» se ven siempre; qué quiere decir, desde «Breve»; cómo se calcula, desde «Completo».
import { html } from '../lib/dom.js';

const BREVE = ['¿Ya pasa?', 'Cómo leerlo', 'Ahora', 'Detalle', 'Corte', 'Corte para el rojo', 'Corte para el ámbar', 'En otros departamentos', 'De dónde falta', 'Lo que falta', 'Qué es', 'Resultado', 'Ayuda en alimentos', 'Efecto en el hogar', 'De dónde llegó menos', 'De más a menos'];
const COMPLETO = ['¿Qué tan probable?', 'Cómo se calcula', 'Cómo se suma', 'Qué no suma', 'Por provincia', 'Si empatan', 'Ojo', 'Tenga en cuenta', 'Qué incluye',
  'Qué alimentos incluye', 'Qué lleva', 'Qué lo explica', 'Por qué aparece', 'Por qué importa', 'Para qué sirve', 'La cuenta', 'Mejora', 'Qué hacer según el nivel'];
/** Las que llevan dentro el nombre de un lugar: «Otras ciudades de Piura». */
const DE_LUGAR = /^(?:Otras ciudades de|Otros plazos en) /;
const DESDE = new Map([...BREVE.map((que) => [que, 2]), ...COMPLETO.map((que) => [que, 3])]);

export const nivelDeFila = (que) => DESDE.get(que) ?? (DE_LUGAR.test(que) ? 2 : 1);

/** Lo nuestro se distingue de un aviso oficial con cualquier nivel: la fila que lo dice se ve siempre, tenga la pregunta que tenga. */
const NO_OFICIAL = /\bno (?:es |son |un |una )*(?:avisos? |nivel )?oficial/i;

/** Las filas con su nivel. Una explicación nunca sale vacía: si todas esperan un nivel más alto, la primera se ve en cualquiera. */
export function conNivel(lineas) {
  const son = lineas.map(([que, dice]) => [que, dice, NO_OFICIAL.test(String(dice)) ? 1 : nivelDeFila(que)]);
  return son.some(([, , desde]) => desde === 1) ? son : son.map(([que, dice, desde], k) => [que, dice, k ? desde : 1]);
}

export const filasDe = (lineas) => conNivel(lineas).map(([que, dice, desde]) => html`<div data-desde="${desde}"><dt>${que}</dt><dd>${dice}</dd></div>`);
