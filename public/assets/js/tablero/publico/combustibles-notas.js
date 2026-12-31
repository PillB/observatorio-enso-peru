// La nota de cada tarjeta de «Combustibles»: cómo leer la cifra y con qué cuidado usarla. Sale en el globo del Tablero (explica.js). Solo textos, sin HTML.
import { DEP_NAMES } from '../../lib/departamentos.js';
import { fechaCorta } from '../tiempo.js';
import { pct, soles } from './alimentos-modelo.js';
import { PRODUCTOS } from './combustibles-documento.js';
import { baseDe, cambioDe, conteoQueFalta, corteDe, DICE, lapso, MIN_TITULAR, NOMBRE, precioDe, primero } from './combustibles-modelo.js';

const comoLeer = (doc, q, periodo, x) => (x?.v > 0 ? `En ${DEP_NAMES[x.c]}, la mitad de los establecimientos cobraba ${soles(x.de)} o menos el ${fechaCorta(baseDe(doc, periodo))}, y ${soles(x.a)} el ${fechaCorta(corteDe(doc))}. Es la mayor alza entre departamentos.` : `Ningún departamento con ${MIN_TITULAR} establecimientos o más tiene un precio mayor que el ${fechaCorta(baseDe(doc, periodo))}.`);
const OTROS = ['hoy', 'semana', 'mes', 'temporada'];
const enOtros = (doc, q, periodo, x) => OTROS.filter((p) => p !== periodo).map((p) => [p, cambioDe(doc, q, x.c, p)]).filter(([, y]) => y).map(([p, y]) => `${DICE[p]}, ${pct(y.v, 1)}`).join('; ');

/** ``id``: «tipo-glp». Devuelve lo que dibuja el globo, { titulo, lineas }, o null si no es una de estas. */
export function nota(doc, id, periodo) {
  const q = id.replace(/^tipo-/, '');
  if (!PRODUCTOS.includes(q)) return null;
  const x = primero(doc, q, periodo), pais = precioDe(doc, q, 'PE');
  return { titulo: `${NOMBRE[q]}, ${lapso(doc, periodo)}`, lineas: [
    ['Cómo leerlo', comoLeer(doc, q, periodo, x)],
    ...(x ? [[`Otros plazos en ${DEP_NAMES[x.c]}`, `${enOtros(doc, q, periodo, x)}.`]] : []),
    ['Con qué cuidado usarlo', 'Es lo que declara cada establecimiento. Un cambio pequeño puede venir de que otros lo declararon.'],
    ...(conteoQueFalta(doc, periodo) ? [['Lo que falta', conteoQueFalta(doc, periodo)]] : []),
    ['Sustento', `${pais?.n ? `${pais.n.toLocaleString('es')} establecimientos en el país. ` : ''}OSINERGMIN, registro de precios de 2026, al ${fechaCorta(corteDe(doc))}.`]] };
}
