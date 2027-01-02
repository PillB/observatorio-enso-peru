// Cuánto puede medir el dibujo para que la primera pantalla entre entera en la ventana, sin bajar. Son cuentas: no toca la página.
import { MEDIDA } from './visores-escenario.js';

const AIRE = 10; // lo que queda entre el dibujo y el borde de abajo
const MENOS = 260; // más bajo que esto, un dibujo no se lee: se usa cuando la ventana casi no deja lugar, como un teléfono echado
const BAJO = 400; // hasta dónde se puede achatar el dibujo del teléfono sin que sus rótulos se pisen
const CASI = 0.8; // una sección que se ve hasta aquí, o más, tiene que verse entera

/** El alto que queda libre. ``alto``: el de la ventana. ``tope``: dónde empieza el dibujo, contado desde arriba de la página. */
export const libre = ({ alto, tope }) => Math.max(alto - tope - AIRE, Math.min(MENOS, alto - AIRE));

/** Si la sección de abajo se ve casi entera, el dibujo cede lo que le falta a ella. Si se ve poco, se deja para después de bajar. */
export function cede({ alto, desde, mide }) {
  const falta = desde + mide - alto;
  return falta > 0 && (alto - desde) / mide > CASI ? Math.ceil(falta) : 0;
}

/** El alto en pantalla del dibujo más bajo que todavía ocupa todo el ancho. */
export const bajo = ({ tel, ancho }) => (tel ? (ancho * BAJO) / MEDIDA.tel.W : (ancho * MEDIDA.ancho.H) / MEDIDA.ancho.W);

/** La medida del dibujo. El del teléfono se achata antes que angostarse, para que la letra no se achique. */
export function medida({ tel, ancho, queda }) {
  if (!tel) return MEDIDA.ancho;
  const { W, H } = MEDIDA.tel;
  return { W, H: Math.round(Math.min(H, Math.max(BAJO, (queda * W) / ancho))) };
}
