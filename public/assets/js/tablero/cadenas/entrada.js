// La entrada a «Ruta de los alimentos»: se abre desde cada alimento que la tiene, en las tarjetas que dicen que llega menos, en la lista de «Alimentos» y en su ficha. Va
// aparte de la vista para que esa página no la cargue entera.
import { html } from '../../lib/dom.js';

/** Nombre en «Alimentos» → alimento de la ruta y cómo se nombra. */
const CON_RUTA = { Papa: ['papa', 'la papa'], Limón: ['limon', 'el limón'], Cebolla: ['cebolla', 'la cebolla'], Zanahoria: ['zanahoria', 'la zanahoria'], Tomate: ['tomate', 'el tomate'] };
const enlace = (nombre, clase, texto) => (Object.hasOwn(CON_RUTA, nombre) ? html`<a class="${clase}" href="#/publico/cadenas/${CON_RUTA[nombre][0]}" aria-label="${texto}${texto.endsWith(CON_RUTA[nombre][1]) ? '' : `: ${nombre.toLowerCase()}`}" title="Ruta de los alimentos: de la chacra al puesto">${texto}</a>` : '');
/** En su ficha. */
export const aLaRuta = (nombre) => enlace(nombre, 'tb-btn ali-ruta', 'Ruta de los alimentos');
/** Debajo de su nombre en la lista. «Ruta» sola parecía un mapa de carreteras. */
export const suRuta = (nombre) => enlace(nombre, 'ali-su-ruta', 'De dónde viene');
/** Donde se lee que llega menos: la frase nombra a más de un alimento, y el enlace dice de cuál es. */
export const deDondeViene = (nombre) => enlace(nombre, 'ali-su-ruta', `De dónde viene ${CON_RUTA[nombre]?.[1]}`);
