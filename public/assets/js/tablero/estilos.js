// El aspecto del Tablero: un estilo de la lista y el modo claro u oscuro. Solo cambia cómo se ve: los números, los colores del semáforo y lo que
// significan son los mismos. Los colores y las letras están en tablero-estilos.css, bajo ``data-estilo`` en ``<html>``.
export const ESTILO_BASE = 'actual';
export const ESTILOS = [
  { id: ESTILO_BASE, nombre: 'De siempre', nota: 'El del sitio, con la letra de este equipo.' },
  { id: 'informe', nombre: 'Informe', nota: 'Papel cálido y títulos de libro.' },
  { id: 'prensa', nombre: 'Prensa', nota: 'Página blanca, líneas negras y ninguna caja.' },
  { id: 'control', nombre: 'Panel de control', nota: 'Tonos de acero y cifras angostas y altas.' },
  { id: 'senal', nombre: 'Señal', nota: 'Títulos en banda negra y cifras gruesas.' },
  { id: 'fichas', nombre: 'Fichas', nota: 'Cada tema en su propia tarjeta.' },
];
export const estiloDe = (id) => ESTILOS.find((e) => e.id === id) || ESTILOS[0];

/** Vacío: nadie eligió aquí, y vale lo que se eligió en el resto del sitio. */
export const MODO_BASE = '';
export const MODOS = [{ id: 'equipo', nombre: 'Según el equipo' }, { id: 'light', nombre: 'Claro' }, { id: 'dark', nombre: 'Oscuro' }];
export const esModo = (x) => MODOS.some((m) => m.id === x);
/** El modo que está puesto. ``sitio``: lo que se eligió en el resto del sitio, o nada. */
export const modoDe = (modo, sitio) => modo || (esModo(sitio) ? sitio : 'equipo');

/** Lo que va en ``<html>``. En papel, siempre el de siempre y en claro: la hoja está medida así. Con un estilo elegido el modo va escrito
 * aunque sea el del equipo: sin eso se mezclarían los colores de los dos. */
export function atributos({ estilo, modo }, { sitio = null, noche = false, papel = false } = {}) {
  if (papel) return { estilo: null, theme: 'light' };
  const cual = modoDe(modo, sitio), otro = estiloDe(estilo).id !== ESTILO_BASE;
  return { estilo: otro ? estilo : null, theme: cual !== 'equipo' ? cual : otro ? (noche ? 'dark' : 'light') : null };
}

/** Escribe esos atributos; el que es nulo se quita. */
export function pon(raiz, son) {
  for (const [k, x] of Object.entries(son)) {
    if (x) raiz.dataset[k] = x;
    else delete raiz.dataset[k];
  }
}
