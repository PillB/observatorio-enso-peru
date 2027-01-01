// La entrada a «Ruta de los alimentos»: se abre desde cada alimento que la tiene, en la lista de «Alimentos» y en su ficha. Va aparte de la vista para que esa página no
// la cargue entera.
import { html } from '../../lib/dom.js';

/** Nombre en «Alimentos» → alimento de la ruta. */
const CON_RUTA = { Papa: 'papa', Limón: 'limon', Cebolla: 'cebolla', Zanahoria: 'zanahoria', Tomate: 'tomate' };
const enlace = (nombre, clase, texto) => (Object.hasOwn(CON_RUTA, nombre) ? html`<a class="${clase}" href="#/publico/cadenas/${CON_RUTA[nombre]}" aria-label="Ruta de los alimentos: ${nombre.toLowerCase()}" title="Ruta de los alimentos: de la chacra al puesto">${texto}</a>` : '');
/** En su ficha. */
export const aLaRuta = (nombre) => enlace(nombre, 'tb-btn ali-ruta', 'Ruta de los alimentos');
/** En su renglón de la lista, al lado del nombre. */
export const suRuta = (nombre) => enlace(nombre, 'ali-su-ruta', 'Ruta');
