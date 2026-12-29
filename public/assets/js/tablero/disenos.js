// Los diseños de «Cómo amaneció» que cada persona puede comparar y elegir. Todos muestran los mismos datos con las mismas reglas: solo
// cambia dónde va cada cosa. El primero es el de siempre, y el único del Modo sala y de la hoja impresa.

/** ``lista``: qué acompaña al mapa: los departamentos peores, nada, o la tabla de todos por tema. ``caben``: cuántos peores, si el
 * mapa es más angosto que en el de siempre. ``arriba``: los cinco temas van en
 * una tira y no a un lado. ``normal``: cuánto ancho lleva cada sección si no es el de siempre (anchos.js); ``fijo``: no se cambia, porque su tabla lo necesita todo. ``partido``: los números de cada tema, separados entre lo que ya ocurre y lo que puede pasar. */
export const DISENOS = [
  { id: 'temas', nombre: 'Temas, mapa y lista', nota: 'El de siempre.', lista: 'peores' },
  { id: 'desglose', nombre: 'Con departamentos', nota: 'Debajo de cada número, los departamentos que más pesan en él.', lista: 'peores', caben: 4, desglose: true, normal: { afuera: 50, mapa: 30, adentro: 20 } },
  { id: 'certeza', nombre: 'Ya ocurre y puede pasar', nota: 'Los números de cada tema en dos columnas.', lista: 'peores', caben: 5, partido: true },
  { id: 'tira', nombre: 'Números arriba', nota: 'Los cinco temas en una tira y el mapa más ancho.', lista: 'peores', arriba: true, normal: { afuera: 46, mapa: 37.8, adentro: 16.2 } },
  { id: 'columnas', nombre: 'Sin lista', nota: 'Solo el mapa: al tocar un departamento se abre el suyo.', lista: 'no' },
  { id: 'matriz', nombre: 'Tabla por departamento', nota: 'Los 25 departamentos por tema, al lado del mapa.', lista: 'tabla', arriba: true, fijo: true },
];
export const DE_BASE = DISENOS[0].id;
export const disenoDe = (id) => DISENOS.find((d) => d.id === id) || DISENOS[0];
/** El siguiente o el anterior, dando la vuelta. */
export const vecino = (id, paso) => DISENOS[(DISENOS.indexOf(disenoDe(id)) + paso + DISENOS.length) % DISENOS.length].id;

/** Los renglones de la pantalla: con los temas arriba, ellos solos en el primero y lo demás en el orden de la persona. */
export const renglonesDe = ({ arriba }, [ids]) => (arriba ? [['afuera'], ids.filter((id) => id !== 'afuera')] : [ids]);
