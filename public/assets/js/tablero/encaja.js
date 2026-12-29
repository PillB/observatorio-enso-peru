// Que la primera pantalla entre sin desplazarse también el día en que los textos son más largos que los de cualquier prueba. Cuántas
// filas van completas es una cuenta hecha con días conocidos; aquí se mide lo dibujado y, si no entra, se dibuja con una menos.

/** Hasta cuántas filas completas se quitan de la cuenta. Las que salen siguen en una línea, con su nivel. */
export const TOPE = 5;

/** ``mide()``: cuántos px sobran por debajo, o 0 si no hay que hacer nada. La función que devuelve recibe la ``clave`` de lo que se
 * dibuja (con otra clave se vuelve a empezar por todas las filas) y ``dibuja(menos)``. Si quitar una fila no baja el alto, lo que
 * sobra es de otra sección: la fila vuelve. */
export function encajador(mide) {
  let menos = 0, antes = null;
  return (clave, dibuja) => {
    if (clave !== antes) menos = 0;
    antes = clave;
    dibuja(menos);
    for (let sobra = mide(); sobra > 0 && menos < TOPE;) {
      dibuja(menos + 1);
      const queda = mide();
      if (queda >= sobra) { dibuja(menos); break; }
      menos += 1;
      sobra = queda;
    }
    return menos;
  };
}
