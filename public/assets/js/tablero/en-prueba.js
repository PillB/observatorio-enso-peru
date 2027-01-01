// Lo que se muestra a prueba lleva una «t» pequeña junto a su nombre, como un superíndice, y no un rótulo escrito (AGENT.md). Al
// tocarla, enfocarla o pasar el puntero sale qué es y cómo leerlo (explica.js); un lector de pantalla oye «en prueba». Qué no ve y cuándo se revisa van en docs/tablero/limites-y-pendientes.md.
// Va en el nombre y nunca en una cifra: ahí se leería como toneladas. Para otra cosa a prueba: su fila en PRUEBAS y ``conPrueba``.
import { html } from '../lib/dom.js';

/** Qué dice la explicación de cada cosa a prueba: {id: [[qué, dice]]}. */
export const PRUEBAS = {
  glp: [
    ['Qué es', 'Una señal propia de este observatorio, no oficial. Sale si en una provincia menos grifos de lo habitual registraron su precio dos días seguidos.'],
    ['Qué incluye', 'Solo GLP para vehículos: los balones, la gasolina y el diésel no entran.'],
    ['Cómo se calcula', 'Compara cada provincia con el resto del país. Entran las que tienen 12 grifos habituales o más.'],
    ['La carretera', 'Va aparte y no cambia la cuenta de los grifos. Figura cerrada cuando el MTC la da así en dos reportes seguidos. Un paso restringido no cuenta como cierre.'],
  ],
};

export const explicaPrueba = (id) => (Object.hasOwn(PRUEBAS, id) ? { titulo: 'En prueba', lineas: PRUEBAS[id] } : null);

const marca = (id) => html`<button type="button" class="tb-prueba" data-explica="prueba:${id}"><span aria-hidden="true">t</span><span class="visually-hidden">en prueba: qué significa</span></button>`;

/** El nombre con su marca. La última palabra y la «t» no se separan: sola en otro renglón no se sabría de qué es. */
export function conPrueba(nombre, id) {
  if (!Object.hasOwn(PRUEBAS, id)) throw new Error(`«${id}» no tiene su explicación en PRUEBAS`);
  const corte = nombre.lastIndexOf(' ') + 1;
  return html`${nombre.slice(0, corte)}<span class="tb-con-prueba">${nombre.slice(corte)} ${marca(id)}</span>`;
}
