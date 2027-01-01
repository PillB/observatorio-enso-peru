// La entrada a «Ruta de los alimentos»: se abre desde cada alimento que la tiene, en las tarjetas que dicen que llega menos, en la lista de «Alimentos» y en su ficha. Va
// aparte de la vista para que esa página no la cargue entera.
import { html } from '../../lib/dom.js';

/** Nombre en «Alimentos» → alimento de la ruta. */
const CON_RUTA = { Papa: 'papa', Limón: 'limon', Cebolla: 'cebolla', Zanahoria: 'zanahoria', Tomate: 'tomate' };
const enlace = (nombre, clase, texto) => (Object.hasOwn(CON_RUTA, nombre) ? html`<a class="${clase}" href="#/publico/cadenas/${CON_RUTA[nombre]}" aria-label="${texto}: ${nombre.toLowerCase()}" title="Ruta de los alimentos: de la chacra al puesto">${texto}</a>` : '');
/** En su ficha. */
export const aLaRuta = (nombre) => enlace(nombre, 'tb-btn ali-ruta', 'Ruta de los alimentos');
/** Debajo de su nombre en la lista, y donde se lee que llega menos. «Ruta» sola parecía un mapa de carreteras. */
export const suRuta = (nombre) => enlace(nombre, 'ali-su-ruta', 'De dónde viene');
